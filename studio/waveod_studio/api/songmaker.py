"""The song maker (specs/013-song-maker): the assistant plans a song or a loop (assistant/songs.py), the band add-on plays it on
this computer (backing/band, backing/band_setup.py) and it becomes a Backing track song with its parts. Off until the
person turns it on. Nothing here reads or writes the pedal."""
import array
import json
import operator
import os
import secrets
import shutil
import struct
import sys
import threading

from waveod_studio.api.backing import run_worker
from waveod_studio.api.base import Host
from waveod_studio.api.files import file_types
from waveod_studio.assistant import local as LM
from waveod_studio.backing import band_setup as BS
from waveod_studio.backing import library as LB
from waveod_studio.backing import setup as SU
from waveod_studio.backing.band import plan as P
from waveod_studio.i18n import tr

SPARE = 200 << 20                       # bytes kept free beyond the song's files
TAIL = 10                               # seconds a song goes on after its last bar, at most
BAND_KEY, MAKE_KEY = 'py.band_', 'py.song_make_'        # + the code of what went wrong


def loop_wav(sound):
    """16-bit stereo as a WAV file whose `smpl` chunk says it repeats from its first frame to its last"""
    frames = len(sound) // LB.FRAME
    mark = struct.pack('<4sI9I6I', b'smpl', 60, 0, 0, round(1e9 / LB.RATE), 60, 0, 0, 0, 1, 0, 0, 0, 0, frames - 1, 0, 0)
    head = bytearray(LB.wav_header(frames) + sound + mark)
    struct.pack_into('<I', head, 4, len(head) - 8)
    return bytes(head)


class SongMakerOps(Host):
    def _maker_init(self, folder):
        self._band = BS.Band(os.path.join(folder, 'band'))
        self._band_job = None                   # dict(step, done, total, state, error)
        self._band_thread = None
        self._band_cancel = threading.Event()
        self._make_job = None                   # dict(title, kind, progress, part, state, error, id)
        self._make_thread = None
        self._make_cancel = threading.Event()
        self._make_proc = None

    # ------------------------------------------------------------------ the option
    def song_maker(self, on=None):
        """whether the assistant can make songs and loops (off until turned on); given a value, sets it. Turning it off stops
        what is under way and keeps the songs and the add-on"""
        if on is not None:
            if not on:
                self._maker_stop()
            self.set_prefs(dict(song_maker=bool(on)))
        return self._maker_on()

    def _maker_on(self):
        return self.prefs().get('song_maker') is True

    def _maker_needed(self):
        if not self._maker_on():
            raise RuntimeError(tr('py.song_off'))

    # ------------------------------------------------------------------ the band add-on
    def band_info(self):
        """the add-on that plays the songs: dict(reason ('' when it runs here, else 'platform' or 'macos'), min_macos,
        installed, present (it takes disk space), free (bytes), source (the address), download (bytes still to fetch),
        disk (bytes it takes), accept (what band_install must be given), credits=[dict(title, author, licence, url)],
        job (the install under way or last ended: dict(step ('uv', 'python', 'packages', 'check', 'instruments'), done,
        total (bytes, 0 = unknown), state ('running', 'done', 'failed', 'cancelled'), error) or None))"""
        return dict(self._band.info(), job=dict(self._band_job) if self._band_job else None)

    def _band_running(self):
        return self._band_job is not None and self._band_job['state'] == 'running'

    def band_install(self, accept):
        """download and install the add-on in the background; band_info() follows it. Refused unless `accept` is the
        one band_info() gives, whose size, source and credits the person was shown"""
        self._maker_needed()
        with self._song_lock:
            if accept != self._band.accept_token():
                raise RuntimeError(tr('py.band_accept'))
            reason = self._band.unsupported()
            if reason:
                raise RuntimeError(tr(BAND_KEY + reason))
            if not self._band_running():
                self._band_cancel.clear()
                self._band_job = dict(step=BS.STEPS[0], done=0, total=0, state='running', error='')
                self._band_thread = threading.Thread(target=self._band_setup, args=(self._band_job, accept), daemon=True)
                self._band_thread.start()
        return self.band_info()

    def _band_setup(self, job, accept):
        def step(name):
            job.update(step=name, done=0, total=0)

        def progress(done, total):
            job.update(done=done, total=total)
        try:
            self._band.install(accept, step, progress, self._band_cancel.is_set)
            job['state'] = 'done'
        except LM.Cancelled:
            job['state'] = 'cancelled'
        except SU.SetupError as e:
            job.update(state='failed', error=tr(BAND_KEY + e.code, error=e.detail))
        except Exception as e:                      # a surprise still has to end the job
            job.update(state='failed', error=str(e)[:300])

    def band_cancel(self):
        """stops the install; what was downloaded stays and is taken up next time: band_info()"""
        self._band_cancel.set()
        if self._band_thread is not None:
            self._band_thread.join(20)
        return self.band_info()

    def band_remove(self):
        """deletes the add-on. The songs it made stay: band_info()"""
        self._maker_needed()
        self._maker_stop()
        if self._band_running() or self._make_running():
            raise RuntimeError(tr('py.song_busy'))
        try:
            self._band.remove()
        except OSError as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        self._band_job = None
        return self.band_info()

    # ------------------------------------------------------------------ the plan
    def _plan(self, plan):
        try:
            return P.check(plan)
        except P.Invalid as e:
            raise RuntimeError(tr('py.song_plan', error=str(e)[:300])) from None

    def _plan_view(self, plan):
        frames = P.loop_frames(plan, LB.RATE) if P.is_loop(plan) else int((P.seconds(plan) + TAIL) * LB.RATE)
        return dict(plan=plan, seconds=round(P.seconds(plan), 1 if P.is_loop(plan) else None), bytes=(len(plan['parts']) + 1) * frames * LB.FRAME)

    def song_plan_check(self, plan, tonic=None):
        """a plan as it can be played: dict(plan, seconds, bytes (on disk, about)), or why it cannot. tonic: the key
        to move it to, chords and all"""
        self._maker_needed()
        plan = self._plan(plan)
        if tonic is not None:
            try:
                plan = P.transpose(plan, str(tonic))
            except P.Invalid as e:
                raise RuntimeError(tr('py.song_plan', error=str(e))) from None
        return self._plan_view(plan)

    # ------------------------------------------------------------------ the song
    def _make_running(self):
        return self._make_job is not None and self._make_job['state'] == 'running'

    def _make_state(self):
        return dict(make=dict(self._make_job) if self._make_job else None) if self._maker_on() else {}

    def song_make(self, plan):
        """the band plays the plan (song_plan_check()'s) of a song or a loop, in the background, and it joins the
        songs with its parts; a loop is set to repeat. song_state().make follows it: dict(title, kind ('song', 'loop'),
        progress 0..1, part (being played), state ('running', 'done', 'failed', 'cancelled'), error, id (of the new song, once done)). song_state()"""
        self._maker_needed()
        plan = self._plan(plan)
        with self._song_lock:
            if not self._band.installed():
                raise RuntimeError(tr('py.song_no_band'))
            if self._make_running() or self._split_running() or self._setup_running() or self._band_running():
                raise RuntimeError(tr('py.song_busy'))
            need = self._plan_view(plan)['bytes'] + SPARE
            os.makedirs(self._songs.folder, exist_ok=True)
            if shutil.disk_usage(self._songs.folder).free < need:
                raise RuntimeError(tr('py.band_disk', error='%.1f GB' % (need / 1e9)))
            self._make_cancel = threading.Event()
            self._make_job = dict(title=plan['title'], kind=plan['kind'], progress=0.0, part='', state='running', error='', id='')
            self._make_thread = threading.Thread(target=self._make, args=(self._make_job, plan, self._make_cancel),
                                                 daemon=True)
            self._make_thread.start()
        return self.song_state()

    def _make(self, job, plan, cancel):
        folder = work = None
        end = dict(state='cancelled')
        try:
            work = os.path.join(self._songs.folder, LB.TMP + 'make-' + secrets.token_hex(6))
            os.makedirs(work)
            song_id, folder = self._songs.new()
            self._make_worker(job, plan, work, folder, cancel)
            self._make_check(plan, folder)
            with self._song_lock:
                kept = not cancel.is_set()
                if kept:
                    self._make_keep(song_id, plan, folder)
            if kept:
                end = dict(state='done', progress=1.0, id=song_id)
        except Exception as e:                      # nothing is left of the song, and the job has to end
            if not cancel.is_set():
                end = dict(state='failed', error=str(e)[:300])
        finally:
            for d in (work, folder):                # the song's folder was moved in when it was kept
                if d:
                    shutil.rmtree(d, ignore_errors=True)
            with self._song_lock:
                self._song_rev += 1
                job.update(end)                     # last: another can be made from here on

    def _make_worker(self, job, plan, work, folder, cancel):
        def heard(said):
            if 'progress' in said:
                part = said.get('part')
                job.update(progress=min(max(float(said['progress']), 0.0), 1.0), part=part if part in P.PARTS else '')

        def started(p):
            self._make_proc = p
            if p is not None and cancel.is_set():
                p.kill()
        path = os.path.join(work, 'plan.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(plan, f)
        run_worker(self._make_command(path, folder), work, heard, started, MAKE_KEY)

    def _make_command(self, plan, out):
        """the worker, run by the band's own Python"""
        return self._band.command(plan, out)

    def _make_check(self, plan, folder):
        """every file whole and as long as the others, and the waveform"""
        size = os.path.getsize(os.path.join(folder, 'original.wav'))
        frames = (size - LB.HEADER) // LB.FRAME
        for n in range(len(plan['parts'])):
            LB.Pcm(os.path.join(folder, 'part-%d.wav' % n), frames).close()
        original = LB.Pcm(os.path.join(folder, 'original.wav'), frames)
        try:
            wave = LB.overview(original.samples)
        finally:
            original.close()
        with open(os.path.join(folder, 'overview.json'), 'w', encoding='utf-8') as f:
            json.dump(wave, f)

    def _version_name(self, title):
        """the title, numbered when a song of the list has it: "Late Bus Home 2" """
        names, n = {s['name'] for s in self._songs.songs()}, 1
        while (title if n == 1 else '%s %d' % (title, n)) in names:
            n += 1
        return title if n == 1 else '%s %d' % (title, n)

    def _make_keep(self, song_id, plan, folder):
        frames = (os.path.getsize(os.path.join(folder, 'original.wav')) - LB.HEADER) // LB.FRAME
        self._songs.commit(song_id, folder, dict(
            version=1, name=self._version_name(plan['title']), frames=frames, gain_db=LB.START_DB,
            region=[0, frames], repeat=P.is_loop(plan),
            parts=[dict(key=p, name='', out=False, gain_db=0.0) for p in plan['parts']], model='', clipped=False,
            plan=plan))

    def song_export(self, id):
        """a loop the band made, as it is now heard (parts left out and their levels; not the song's level), into a
        WAV file chosen in a dialog: 16-bit stereo at 44.1 kHz, exactly its bars long, marked to repeat for samplers
        that read it. The path, None when cancelled"""
        data = self._songs.read(id)
        plan = data.get('plan') or {}
        if not P.is_loop(plan):
            raise RuntimeError(tr('py.loop_only'))
        name = '%s %s %s bpm' % (data['name'], '' if set(plan.get('parts') or ()) <= {'drums', 'percussion'} else
                                 '%s%s' % (plan.get('tonic'), 'm' if plan.get('mode') == 'minor' else ''), plan.get('bpm'))
        name = ' '.join(''.join(c for c in name if c not in '\\/:*?"<>|').split())
        path = self._ask_path(True, file_types('wav'), 'loop', name + '.wav')
        if not path:
            return None
        if not path.lower().endswith('.wav'):
            path += '.wav'
        try:
            sound = self._loop_heard(id, data)
            with open(path, 'wb') as f:
                f.write(loop_wav(sound))
        except OSError as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        return path

    def _loop_heard(self, song_id, data):
        """16-bit stereo: the mix as it was made, or its parts as they are set"""
        gains = [0.0 if p['out'] else 10 ** (p['gain_db'] / 20) for p in data['parts']]
        names = ['original.wav'] if all(g == 1.0 for g in gains) else \
            ['part-%d.wav' % n for n, g in enumerate(gains) if g]
        gains, mix = [1.0] if names == ['original.wav'] else [g for g in gains if g], None
        for name, g in zip(names, gains):
            pcm = LB.Pcm(self._songs.path(song_id, name), data['frames'])
            try:
                if names == ['original.wav']:
                    return pcm.samples.tobytes()
                x = [v * g for v in pcm.samples.tolist()]
            finally:
                pcm.close()
            mix = x if mix is None else list(map(operator.add, mix, x))
        mix = mix or [0] * (2 * data['frames'])
        top = max(max(mix), -min(mix))
        g = min(1.0, 32767 / top) if top else 1.0               # turned down, never clipped
        out = array.array('h', [round(v * g) for v in mix])
        if sys.byteorder == 'big':
            out.byteswap()
        return out.tobytes()

    def song_make_cancel(self):
        """stops the song being made and leaves nothing of it: song_state()"""
        self._make_cancel.set()
        p = self._make_proc
        if p is not None:
            try:
                p.kill()
            except OSError:
                pass
        if self._make_thread is not None:
            self._make_thread.join(20)
        return self.song_state()

    def _maker_stop(self):
        self._band_cancel.set()
        self.song_make_cancel()
        if self._band_thread is not None:
            self._band_thread.join(5)

    def _maker_close(self):
        self._maker_stop()

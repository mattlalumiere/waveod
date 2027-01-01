"""The backing track: a song played on the pedal's USB playback 1 / 2, outside the effects (specs/012-backing-track,
backing/). The page decodes a song and sends it in pieces; Studio keeps it and plays it. Every action of the overlay
is one of these operations, and other programs on this computer may call a fixed list of them (client.py) while the
person has that switched on. None of them reads or writes the pedal."""
import base64
import binascii
import json
import os
import secrets
import shutil
import subprocess
import threading
import zipfile

from waveod_studio.api.base import Host
from waveod_studio.assistant import bridge as BR
from waveod_studio.assistant import local as LM
from waveod_studio.backing import demos as DM
from waveod_studio.backing import library as LB
from waveod_studio.backing import player as PL
from waveod_studio.backing import setup as SU
from waveod_studio.i18n import tr

# what other programs may call: never delete songs, never install or remove anything, never accept terms
OUTSIDE = ('songs', 'song_open', 'song_info', 'song_import', 'song_split', 'song_split_cancel', 'song_parts',
           'song_settings', 'song_state', 'song_play', 'song_stop', 'song_seek')
DOOR = 'backing.json'                   # the port and token of their door (assistant/bridge.py)
AUDIO = ('.wav', '.mp3', '.flac', '.ogg', '.opus', '.m4a', '.aac', '.aif', '.aiff')
MAX_FILE = 500 << 20                    # bytes of a file asked for by path
PIECE = 3 << 17                         # bytes read per song_import_read (a multiple of 3: whole base64)
IMPORT_S = 300                          # how long song_import waits for the window
WORKER = os.path.join(SU.HERE, 'worker.py')
SPARE = 200 << 20                       # bytes kept free beyond the parts a split writes
SETUP_KEY, SPLIT_KEY, DEMO_KEY = 'py.backing_setup_', 'py.backing_split_', 'py.backing_demo_'     # + the code of what went wrong


def run_worker(command, work, heard, started, key, codes=('memory', 'disk')):
    """an add-on's worker run to its end in the folder `work`. heard(dict) gets every line it says, started() the
    process and then None. RuntimeError in the person's language (key + one of `codes`, or 'failed') when it did not
    write every part"""
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON')}
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
    said = {}
    with open(os.path.join(work, 'worker.log'), 'wb') as log:
        p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log, env=env, cwd=work, creationflags=flags)
        try:
            started(p)
            for line in p.stdout:
                try:
                    said = json.loads(line)
                    heard(said)
                except (ValueError, TypeError):
                    pass                            # something a library printed
            p.wait()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()
            started(None)
    said = said if isinstance(said, dict) else {}
    if p.returncode == 0 and 'parts' in said:
        return
    code = said.get('code') or ('memory' if p.returncode == -9 else 'failed')     # -9: the system took it
    detail = said.get('error') or LM._tail(os.path.join(work, 'worker.log'), 200)
    raise RuntimeError(tr(key + (code if code in codes else 'failed'), error=detail))


class BackingOps(Host):
    _window = None

    def _backing_init(self, folder):
        self._songs = LB.Library(folder)
        self._songs.clean()
        self._song = PL.Player()
        self._song_lock = threading.RLock()     # the song loaded, its settings, an upload
        self._song_rev = 0                      # bumped by every change: the page reads again
        self._song_solo = set()                 # keys heard alone (not kept: data-model.md)
        self._song_upload = None
        self._song_wanted = None                # the file song_import() asked the window for
        self._song_bridge = None
        self._addon = SU.Addon(os.path.join(folder, 'addon'))
        self._setup_job = None                  # dict(model, step, done, total, state, error)
        self._setup_thread = None
        self._setup_cancel = threading.Event()
        self._split_job = None                  # dict(id, model, progress, state, error)
        self._split_thread = None
        self._split_cancel = threading.Event()
        self._split_proc = None
        self._demos = DM.Demos(os.path.join(folder, 'demos'))
        self._demo_job = None                   # dict(id, done, total, state, error)
        self._demo_thread = None
        self._demo_cancel = threading.Event()

    # ------------------------------------------------------------------ the songs
    def songs(self):
        """the songs kept, dict(songs=[dict(id, name, frames, parts, bytes, demo (the demo song it is, or ''))],
        total (bytes))"""
        songs = self._songs.songs()
        return dict(songs=songs, total=sum(s['bytes'] for s in songs))

    def song_open(self, id):
        """one song with its parts and waveform, loaded in the player (another one playing stops): dict(id, name,
        frames, rate, gain_db, region, repeat, parts=[dict(key, name, out, gain_db, solo)], model, bytes, overview, plan
        (of a song the band made: song_make(); else None))"""
        with self._song_lock:
            data = self._songs.read(id)
            if self._song.id != id:
                try:
                    self._song.load(id, data, lambda name: self._songs.path(id, name))
                except (OSError, ValueError):
                    raise RuntimeError(tr('py.backing_no_song')) from None
                self._song_solo = set()
                self._song_rev += 1
            return self._song_view(id, data)

    def song_info(self):
        """the song loaded, as song_open() gives it, without loading anything: None when there is none"""
        with self._song_lock:
            if not self._song.id:
                return None
            return self._song_view(self._song.id, self._songs.read(self._song.id))

    def _song_view(self, song_id, data):
        parts = [dict(p, solo=p['key'] in self._song_solo) for p in data['parts']]
        return dict(id=song_id, name=data['name'], frames=data['frames'], rate=LB.RATE, gain_db=data['gain_db'],
                    region=data['region'], repeat=data['repeat'], parts=parts, model=data['model'],
                    bytes=self._songs.size(song_id), overview=self._songs.overview(song_id), plan=data.get('plan'))

    def _song_loaded(self):
        if not self._song.id:
            raise RuntimeError(tr('py.backing_empty'))
        return self._song.id, self._songs.read(self._song.id)

    def song_delete(self, ids):
        """the songs' folders removed (never the files they were opened from): songs() afterwards"""
        ids = [str(i) for i in ids]
        if self._split_running() and self._split_job['id'] in ids:
            self.song_split_cancel()                # outside the lock: the split takes it to finish
        with self._song_lock:
            if self._song.id in ids:
                self._song.unload()
            try:
                self._songs.delete(ids)
            except OSError as e:
                raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
            finally:
                self._song_rev += 1
        return self.songs()

    # ------------------------------------------------------------------ a decoded file arriving
    def song_begin(self, name, frames, part_of=None):
        """a decoded file on its way: `frames` frames of 16-bit stereo at 44.1 kHz follow in song_chunk(). Several
        files make one song with a part each: part_of=dict(name (the song's), files=[dict(name, frames)], pad), and
        one song_begin .. song_end per file, in that order. part_of.demo: the files are that demo song's parts.
        dict(differ): the files' names when their lengths differ and pad is not set, and then nothing was started"""
        with self._song_lock:
            up, self._song_upload = self._song_upload, None
            if up is not None:
                if part_of is not None and up.expects(name, frames):
                    self._song_upload = up
                    self._song_disk(up, up.resume)
                    return dict(differ=[])
                up.abort()
            if part_of is not None:
                files = part_of['files']
                longest = max((int(f['frames']) for f in files), default=0)
                differ = [str(f['name']) for f in files if int(f['frames']) != longest]
                if differ and not part_of.get('pad'):
                    return dict(differ=differ)
            demo = self._demo_call(lambda: DM.find(part_of['demo'])) if part_of and part_of.get('demo') else None
            if demo and len(part_of['files']) != len(demo['parts']):
                raise RuntimeError(tr('py.backing_bad_data'))
            try:
                self._song_upload = LB.Upload(self._songs, name, frames, part_of, demo)
            except OSError as e:
                raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
            return dict(differ=[])

    def song_chunk(self, data):
        """the next samples of the file song_begin() announced, base64 of little-endian 16-bit, left and right in
        turn"""
        with self._song_lock:
            up = self._song_upload
            if up is None:
                raise RuntimeError(tr('py.backing_bad_data'))
            try:
                raw = base64.b64decode(data, validate=True)
            except (binascii.Error, ValueError, TypeError):
                self._song_abort()
                raise RuntimeError(tr('py.backing_bad_data')) from None
            self._song_disk(up, lambda: up.chunk(raw))

    def song_end(self):
        """the file is complete: None while more files of the song are to come, else dict(id) of the new song"""
        with self._song_lock:
            up = self._song_upload
            if up is None:
                raise RuntimeError(tr('py.backing_bad_data'))
            song_id = self._song_disk(up, up.end)
            if song_id is None:
                return None
            self._song_upload = None
            self._song_rev += 1
            return dict(id=song_id)

    def _song_disk(self, up, fn):
        """fn(), the upload given up when it fails"""
        try:
            return fn()
        except OSError as e:
            self._song_abort()
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        except RuntimeError:
            self._song_abort()
            raise

    def _song_abort(self):
        up, self._song_upload = self._song_upload, None
        if up is not None:
            up.abort()

    # ------------------------------------------------------------------ a file asked for by path
    def song_import(self, path):
        """the Studio window reads and decodes the audio file at `path` (absolute): the new song's id"""
        p = str(path)
        if not os.path.isabs(p) or not os.path.isfile(p):
            raise RuntimeError(tr('py.backing_bad_path'))
        if not p.lower().endswith(AUDIO):
            raise RuntimeError(tr('py.backing_not_audio'))
        size = os.path.getsize(p)
        if size > MAX_FILE:
            raise RuntimeError(tr('py.backing_file_big', mb=MAX_FILE >> 20))
        if self._window is None:
            raise RuntimeError(tr('py.no_window'))
        with self._song_lock:
            if self._song_wanted is not None:
                raise RuntimeError(tr('py.backing_import_busy'))
            want = self._song_wanted = dict(token=secrets.token_hex(8), path=p, name=os.path.basename(p),
                                            size=size, done=threading.Event(), id='', error='')
        done = want['done'].wait(IMPORT_S)
        with self._song_lock:
            self._song_wanted = None
        if not done:
            raise RuntimeError(tr('py.backing_import_timeout'))
        if not want['id']:
            raise RuntimeError(tr('py.backing_import_failed', name=want['name'], error=want['error']))
        return want['id']

    def _song_asked(self, token):
        want = self._song_wanted
        if want is None or want['token'] != token:
            raise RuntimeError(tr('py.backing_bad_data'))
        return want

    def song_import_read(self, token, offset):
        """for the window: the file song_state() says is wanted, from `offset`: dict(data (base64), more)"""
        want = self._song_asked(token)
        try:
            with open(want['path'], 'rb') as f:
                f.seek(int(offset))
                data = f.read(PIECE)
        except OSError as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        return dict(data=base64.b64encode(data).decode(), more=int(offset) + len(data) < want['size'])

    def song_import_done(self, token, id='', error=''):
        """for the window: the wanted file became song `id`, or could not be read (error)"""
        want = self._song_asked(token)
        want['id'], want['error'] = str(id), str(error)[:300]
        want['done'].set()

    # ------------------------------------------------------------------ the demo songs (backing/demos.py)
    def _demo_call(self, fn):
        try:
            return fn()
        except DM.DemoError as e:
            raise RuntimeError(tr(DEMO_KEY + e.code, error=e.detail)) from None

    def song_demos(self):
        """the songs made for waveod that can be downloaded: [dict(id, name, bpm, seconds, parts (their keys), size (of
        the download), disk (bytes once added), song (the id it has among the songs kept, '' when it is not there))]"""
        have = {s['demo']: s['id'] for s in self._songs.songs() if s['demo']}
        return [dict(id=d['id'], name=d['name'], bpm=d['bpm'], seconds=d['seconds'], parts=d['parts'], size=d['size'],
                     disk=DM.disk(d), song=have.get(d['id'], '')) for d in DM.manifest()['songs']]

    def _demo_busy(self):
        job = self._demo_job
        return job is not None and job['state'] in ('running', 'ready')

    def song_demo_get(self, id):
        """downloads the demo song in the background, one at a time; the window then adds it to the songs.
        song_state().demo follows it: dict(id, done, total (bytes), state ('running', 'ready' (the window is reading
        it), 'done', 'failed', 'cancelled'), error). song_state()"""
        with self._song_lock:
            d = self._demo_call(lambda: DM.find(str(id)))
            if self._demo_busy() or (self._demo_thread is not None and self._demo_thread.is_alive()):
                raise RuntimeError(tr('py.backing_demo_busy'))
            self._demo_cancel = threading.Event()
            self._demo_job = dict(id=d['id'], done=0, total=d['size'], state='running', error='')
            self._demo_thread = threading.Thread(target=self._demo, args=(self._demo_job, self._demo_cancel), daemon=True)
            self._demo_thread.start()
        return self.song_state()

    def _demo(self, job, cancel):
        def progress(done, total):
            job['done'] = done
        try:
            self._demos.fetch(job['id'], progress, cancel.is_set)
            state = dict(state='ready')
        except LM.Cancelled:
            state = dict(state='cancelled')
        except DM.DemoError as e:
            state = dict(state='failed', error=tr(DEMO_KEY + e.code, error=e.detail))
        except Exception as e:                      # a surprise still has to end the job
            state = dict(state='failed', error=str(e)[:300])
        with self._song_lock:
            if job['state'] == 'running':
                job.update(state)

    def song_demo_cancel(self):
        """stops the download; what came stays and is taken up next time: song_state()"""
        self._demo_cancel.set()
        if self._demo_thread is not None:
            self._demo_thread.join(5)
        with self._song_lock:
            if self._demo_busy():
                self._demo_job['state'] = 'cancelled'
        return self.song_state()

    def _demo_ready(self, demo_id):
        job = self._demo_job
        if job is None or job['id'] != demo_id or job['state'] != 'ready':
            raise RuntimeError(tr('py.backing_bad_data'))
        return job

    def song_demo_read(self, id, part):
        """for the window: the sound file of the downloaded demo song's part number `part`, in base64"""
        self._demo_ready(id)
        try:
            return base64.b64encode(self._demos.part(id, int(part))).decode()
        except (OSError, ValueError, KeyError, IndexError, zipfile.BadZipFile) as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None

    def song_demo_done(self, id, error=''):
        """for the window: the demo song was added, or could not be (error); the download is deleted"""
        with self._song_lock:
            job = self._demo_ready(id)
            job.update(state='failed' if error else 'done', error=str(error)[:300])
            self._demos.drop(id)

    # ------------------------------------------------------------------ playing
    def song_state(self):
        """read while playing: dict(available, id (the song loaded), status ('stopped', 'playing', 'paused'),
        playing, pos (frames), peak (0..1), reason (why it stopped by itself), rev (changes with the songs and their
        settings), access (other programs may call), wanted (a file for the window to read, or None), split (as
        song_split() says), demo (as song_demo_get() says), make (as song_make() says; only while the song maker is on))"""
        with self._song_lock:
            want = self._song_wanted
            if want is not None and not want['done'].is_set():
                want = dict(token=want['token'], name=want['name'], size=want['size'])
            else:
                want = None
            return dict(self._song.state(), rev=self._song_rev, access=self._song_bridge is not None, wanted=want,
                        split=dict(self._split_job) if self._split_job else None,
                        demo=dict(self._demo_job) if self._demo_job else None, **self._make_state())

    def song_play(self, on):
        """starts or pauses the loaded song; re-amping or a level measurement under way is stopped first (the answer's
        `notice` says so): song_state() and notice"""
        notice = ''
        if not on:
            self._song.pause()
        elif not self._song.playing:
            if not self._song.id:
                raise RuntimeError(tr('py.backing_empty'))
            notice = self._play_alone(self._song.play)
        return dict(self.song_state(), notice=notice)

    def _play_alone(self, play):
        """play() with nothing else sending sound to the pedal; what was stopped, in words (webapp.py)"""
        play()
        return ''

    def song_stop(self):
        """stops and returns to the passage's start: song_state()"""
        self._song.stop()
        return self.song_state()

    def song_seek(self, pos):
        """moves within the passage (the whole song when none is marked): song_state()"""
        self._song.seek(pos)
        return self.song_state()

    def song_settings(self, gain_db=None, region=None, repeat=None):
        """the loaded song's level (-40..0 dB), marked passage ([start, end] in frames, at least 1 s; the whole song
        unmarks it) and whether the passage repeats, kept with the song: song_open()'s answer"""
        with self._song_lock:
            song_id, data = self._song_loaded()
            if gain_db is not None:
                data['gain_db'] = LB.clamp(gain_db, LB.GAIN_DB)
            if region is not None:
                n = data['frames']
                start = min(max(int(region[0]), 0), n - LB.RATE)
                data['region'] = [start, min(max(int(region[1]), start + LB.RATE), n)]
            if repeat is not None:
                data['repeat'] = bool(repeat)
            self._song_save(song_id, data)
            self._song.settings(data)
            return self._song_view(song_id, data)

    def song_parts(self, changes):
        """which parts of the loaded song are left out, their levels (-40..6 dB) and which are heard alone, heard
        at once: changes=[dict(key, out?, gain_db?, solo?)]. song_open()'s answer"""
        with self._song_lock:
            song_id, data = self._song_loaded()
            by_key = {p['key']: p for p in data['parts']}
            solo = set(self._song_solo)
            for c in changes:
                p = by_key.get(c.get('key'))
                if p is None:
                    raise RuntimeError(tr('py.backing_bad_part'))
                if 'out' in c:
                    p['out'] = bool(c['out'])
                if 'gain_db' in c:
                    p['gain_db'] = LB.clamp(c['gain_db'], LB.PART_DB)
                if 'solo' in c:
                    solo = solo | {p['key']} if c['solo'] else solo - {p['key']}
            self._song_save(song_id, data)
            self._song_solo = solo
            self._song.parts(data['parts'], {n for n, p in enumerate(data['parts']) if p['key'] in solo})
            return self._song_view(song_id, data)

    def _song_save(self, song_id, data):
        try:
            self._songs.write(song_id, data)
        except OSError as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        self._song_rev += 1

    # ------------------------------------------------------------------ the separation add-on (backing/setup.py)
    def separator_info(self):
        """the add-on that splits songs: dict(reason ('' when it runs here, else 'platform' or 'macos'), engine (its
        name), runtime (installed), present (it takes disk space), free (bytes), min_macos, terms (the publisher's own
        statement), models=[dict(id, parts, size (of the model file), revision, publisher, download, disk (bytes still
        to take), accept (what separator_install must be given), installed)], job (the install under way or last
        ended: dict(model, step ('uv', 'python', 'packages', 'model', 'check'), done, total (bytes, 0 = unknown), state
        ('running', 'done', 'failed', 'cancelled'), error) or None))"""
        return dict(self._addon.info(), job=dict(self._setup_job) if self._setup_job else None)

    def separator_terms(self, model=''):
        """opens in the computer's browser the publisher's statement on the models' licence, or `model`'s own page"""
        url = SU.manifest()['notice']
        if model:
            url = 'https://huggingface.co/' + self._setup_call(lambda: self._addon.model(str(model)))['repo']
        import webbrowser
        webbrowser.open(url)

    def _setup_running(self):
        return self._setup_thread is not None and self._setup_thread.is_alive()

    def separator_install(self, model, accept):
        """download and install what `model` needs, in the background; separator_info() follows it. Refused unless
        `accept` is the one separator_info() gives for that model, whose terms the person was shown"""
        with self._song_lock:
            m = self._setup_call(lambda: self._addon.model(str(model)))
            if accept != self._addon.accept_token(m):
                raise RuntimeError(tr('py.backing_setup_accept'))
            reason = self._addon.unsupported()
            if reason:
                raise RuntimeError(tr(SETUP_KEY + reason))
            if self._split_running():
                raise RuntimeError(tr('py.backing_split_busy'))
            if not self._setup_running():
                self._setup_cancel.clear()
                self._setup_job = dict(model=m['id'], step=SU.STEPS[0], done=0, total=0, state='running', error='')
                self.set_prefs(dict(backing_accepted=dict(self.prefs().get('backing_accepted') or {},
                                                          **{m['id']: m['revision']})))
                self._setup_thread = threading.Thread(target=self._setup, args=(m['id'], accept), daemon=True)
                self._setup_thread.start()
        return self.separator_info()

    def _setup_call(self, fn):
        try:
            return fn()
        except SU.SetupError as e:
            raise RuntimeError(tr(SETUP_KEY + e.code, error=e.detail)) from None

    def _setup(self, model, accept):
        job = self._setup_job

        def step(name):
            job.update(step=name, done=0, total=0)

        def progress(done, total):
            job.update(done=done, total=total)
        try:
            self._addon.install(model, accept, step, progress, self._setup_cancel.is_set)
            job['state'] = 'done'
        except LM.Cancelled:
            job['state'] = 'cancelled'
        except SU.SetupError as e:
            job.update(state='failed', error=tr(SETUP_KEY + e.code, error=e.detail))
        except Exception as e:                      # a surprise still has to end the job
            job.update(state='failed', error=str(e)[:300])

    def separator_cancel(self):
        """stops the install; what was downloaded stays and is taken up next time: separator_info()"""
        self._setup_cancel.set()
        if self._setup_thread is not None:
            self._setup_thread.join(20)
        return self.separator_info()

    def separator_remove(self, keep_songs=True):
        """deletes what Studio installed for splitting. Songs and their parts stay, unless keep_songs is false, which
        deletes the songs that were split: separator_info()"""
        self.separator_cancel()
        self.song_split_cancel()
        if self._setup_running() or self._split_running():
            raise RuntimeError(tr('py.backing_split_busy'))
        try:
            self._addon.remove()
        except OSError as e:
            raise RuntimeError(tr('py.backing_disk', error=str(e))) from None
        self._setup_job = None
        if not keep_songs:
            self.song_delete([s['id'] for s in self._songs.songs() if self._songs.read(s['id'])['model']])
        return self.separator_info()

    # ------------------------------------------------------------------ splitting a song
    def _make_state(self):
        """what the song maker adds to song_state() (songmaker.py)"""
        return {}

    def _split_running(self):
        return self._split_thread is not None and self._split_thread.is_alive()

    def song_split(self, id, model=None):
        """split the song into parts with `model` (the preferred installed one when not given), in the background:
        song_state().split follows it (dict(id, model, progress 0..1, state ('running', 'done', 'failed',
        'cancelled'), error)). The song is as before until every part is there. song_state()"""
        with self._song_lock:
            data = self._songs.read(id)
            have = self._addon.installed()
            model = str(model) if model else (have[0] if have else '')
            if model not in have:
                raise RuntimeError(tr('py.backing_split_missing'))
            if data['parts'] and not data['model']:
                raise RuntimeError(tr('py.backing_split_files'))    # its parts are the files it came from
            if self._split_running() or self._setup_running():
                raise RuntimeError(tr('py.backing_split_busy'))
            spec = self._addon.model(model)
            need = len(spec['parts']) * (LB.HEADER + data['frames'] * LB.FRAME) + SPARE
            if shutil.disk_usage(self._songs.folder).free < need:
                raise RuntimeError(tr('py.backing_disk', error='%.1f GB' % (need / 1e9)))
            self._split_cancel.clear()
            self._split_job = dict(id=id, model=model, progress=0.0, state='running', error='')
            self._split_thread = threading.Thread(target=self._split, args=(id, spec), daemon=True)
            self._split_thread.start()
        return self.song_state()

    def _split(self, song_id, spec):
        job = self._split_job
        work = os.path.join(self._songs.folder, LB.TMP + 'split-' + secrets.token_hex(6))
        try:
            os.makedirs(work)
            self._split_worker(job, spec, self._songs.path(song_id, 'original.wav'), work)
            with self._song_lock:
                kept = not self._split_cancel.is_set()
                if kept:
                    self._split_keep(song_id, spec, work)
            job['state'] = 'done' if kept else 'cancelled'    # a cancel that came too late changed nothing
        except Exception as e:                      # the song stays as it was, and the job has to end
            if self._split_cancel.is_set():
                job['state'] = 'cancelled'
            else:
                job.update(state='failed', error=str(e)[:300])
        finally:
            shutil.rmtree(work, ignore_errors=True)
            with self._song_lock:
                self._song_rev += 1

    def _split_command(self, spec, song, work):
        """the worker, run by the add-on's own Python"""
        return [self._addon.python(), '-I', WORKER, self._addon.engine, self._addon.model_file(spec['id']), song, work]

    def _split_worker(self, job, spec, song, work):
        """runs the worker to its end; RuntimeError in the person's language when it did not write every part"""
        def heard(said):
            if 'progress' in said:
                job['progress'] = min(max(float(said['progress']), 0.0), 1.0)

        def started(p):
            self._split_proc = p
            if p is not None and self._split_cancel.is_set():
                p.kill()
        run_worker(self._split_command(spec, song, work), work, heard, started, SPLIT_KEY)

    def _split_keep(self, song_id, spec, work):
        """the parts moved into the song, all of them written (under the lock)"""
        data = self._songs.read(song_id)
        names = [n for n in spec['parts']]
        for name in names:
            if os.path.getsize(os.path.join(work, name + '.wav')) != LB.HEADER + data['frames'] * LB.FRAME:
                raise RuntimeError(tr('py.backing_split_failed', error=name))
        was = self._song.state() if self._song.id == song_id else None
        if was:
            self._song.unload()                     # a file that is mapped cannot be replaced on Windows
        try:
            old = len(data['parts'])
            for n, name in enumerate(names):
                os.replace(os.path.join(work, name + '.wav'), self._songs.path(song_id, 'part-%d.wav' % n))
            data.update(parts=[dict(key=name, name='', out=False, gain_db=0.0) for name in names], model=spec['id'],
                        clipped=False)
            self._songs.write(song_id, data)
            for n in range(len(names), old):
                os.remove(self._songs.path(song_id, 'part-%d.wav' % n))
            self._song_solo = set()
        finally:
            if was:
                self._split_reload(song_id, was)

    def _split_reload(self, song_id, was):
        """the loaded song read again, at its place, playing on when it was"""
        self._song.load(song_id, self._songs.read(song_id), lambda name: self._songs.path(song_id, name))
        self._song.seek(was['pos'])
        if was['playing']:
            try:
                self._song.play()
            except RuntimeError:
                pass                                # the pedal went meanwhile: it stays stopped

    def song_split_cancel(self):
        """stops the split under way, leaving the song as it was: song_state()"""
        self._split_cancel.set()
        p = self._split_proc
        if p is not None:
            try:
                p.kill()
            except OSError:
                pass
        if self._split_thread is not None:
            self._split_thread.join(20)
        return self.song_state()

    # ------------------------------------------------------------------ other programs (client.py)
    def song_access(self, on):
        """lets other programs on this computer, run by the same user, list, load, play and set up songs; off until
        switched on, and kept: whether it is on"""
        self._song_door(on)
        self.set_prefs(dict(backing_access=bool(on)))
        return self._song_bridge is not None

    def _song_resume(self):
        """the door open again when Studio opens, if it was left open"""
        if self.prefs().get('backing_access'):
            try:
                self._song_door(True)
            except OSError:
                pass

    def _song_door(self, on):
        with self._song_lock:
            if on and self._song_bridge is None:
                self._song_bridge = BR.Bridge(self._song_request, DOOR)
            elif not on and self._song_bridge is not None:
                self._song_bridge.close()
                self._song_bridge = None

    def _song_request(self, method, params):
        """a call from another program: only the operations of OUTSIDE"""
        if method not in OUTSIDE:
            raise RuntimeError(tr('py.backing_refused'))
        r = getattr(self, method)(**params)
        if isinstance(r, dict):
            r.pop('wanted', None)                   # the window's business
        return r

    def _maker_close(self):
        pass

    def _song_close(self):
        self._song_door(False)
        self._setup_cancel.set()
        self._demo_cancel.set()
        self.song_split_cancel()
        self._maker_close()
        for job in (self._setup_thread, self._demo_thread):
            if job is not None:
                job.join(5)
        want = self._song_wanted
        if want is not None:
            want['done'].set()
        with self._song_lock:
            self._song_abort()
            self._song.close()

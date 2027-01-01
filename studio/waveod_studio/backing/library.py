"""The songs of the backing track, one folder each in backing/ beside Studio's other data (data-model.md):

    <id>/song.json      what is known of the song: name, length, level, marked passage, its parts
    <id>/original.wav   16-bit stereo, 44.1 kHz
    <id>/part-<n>.wav   one per part, the same length

A song is put together in a .tmp- folder and moved in when it is whole, so a half-made one is never listed. The
files the person opened are never touched: the page decodes them and sends the samples (Upload).
"""
import array
import json
import mmap
import os
import re
import secrets
import shutil
import struct
import sys

from waveod_studio.i18n import tr

RATE = 44100
FRAME = 4                                   # bytes: two 16-bit channels
HEADER = 44                                 # of the WAV files written here
MIN_FRAMES = RATE                           # 1 s: the shortest passage
MAX_MINUTES = 15
MAX_FRAMES = MAX_MINUTES * 60 * RATE
MAX_PARTS = 16
NAME_MAX = 120
BINS = 800                                  # the waveform's overview
GAIN_DB = (-40.0, 0.0)                      # the song's level
START_DB = -12.0
PART_DB = (-40.0, 6.0)
PART_KEYS = ('drums', 'bass', 'vocals', 'guitar', 'piano', 'other', 'percussion', 'organ', 'strings', 'melody')
ID = re.compile(r'^[0-9a-f]{16}$')
TMP = '.tmp-'
STEP = 1 << 20                              # bytes handled at a time


def clamp(v, limits):
    return min(max(float(v), limits[0]), limits[1])


def wav_header(frames):
    data = frames * FRAME
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + data, b'WAVE', b'fmt ', 16, 1, 2, RATE, RATE * FRAME,
                       FRAME, 16, b'data', data)


class Pcm:
    """a WAV file written here, mapped into memory: .samples is its interleaved 16-bit values"""

    def __init__(self, path, frames):
        with open(path, 'rb') as f:
            if f.read(HEADER) != wav_header(frames):
                raise ValueError('not a song file: %s' % path)
            self._map = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        if len(self._map) != HEADER + frames * FRAME:
            self._map.close()
            raise ValueError('a song file cut short: %s' % path)
        self._view = memoryview(self._map)
        self._data = self._view[HEADER:]
        self.samples = self._data.cast('h')     # little-endian, as every computer Studio runs on

    def close(self):
        for v in (self.samples, self._data, self._view):
            v.release()
        self._map.close()


def overview(samples, bins=BINS):
    """[[min, max] x bins] of interleaved 16-bit samples, both channels together, -1..1"""
    frames = len(samples) // 2
    step = max(1, -(-frames // bins)) * 2
    out = []
    for a in range(0, len(samples), step):
        seg = samples[a:a + step].tolist()
        out.append([round(min(seg) / 32768, 3), round(max(seg) / 32768, 3)])
    return out


def _part(d, n):
    key = str(d['key'])
    if key not in PART_KEYS and not re.match(r'^file[0-9]+$', key):
        raise ValueError('part %d' % n)
    return dict(key=key, name=str(d.get('name', ''))[:NAME_MAX], out=bool(d.get('out', False)),
                gain_db=clamp(d.get('gain_db', 0.0), PART_DB))


class Library:
    def __init__(self, folder):
        self.folder = folder

    # ------------------------------------------------------------------ reading
    def path(self, song_id, name=''):
        """the song's folder, or a file in it; an id that is not one of ours is refused"""
        if not isinstance(song_id, str) or not ID.match(song_id):
            raise RuntimeError(tr('py.backing_no_song'))
        return os.path.join(self.folder, song_id, name) if name else os.path.join(self.folder, song_id)

    def read(self, song_id):
        """the song's song.json, checked, or raises: the message for a song that is not there or not whole"""
        try:
            folder = self.path(song_id)
            if os.path.islink(folder):
                raise ValueError('a link')
            with open(os.path.join(folder, 'song.json'), encoding='utf-8') as f:
                d = json.load(f)
            if d['version'] != 1:
                raise ValueError('version')
            frames = int(d['frames'])
            if not MIN_FRAMES <= frames <= MAX_FRAMES:
                raise ValueError('frames')
            parts = [_part(p, n) for n, p in enumerate(d.get('parts') or [])]
            if len(parts) > MAX_PARTS:
                raise ValueError('parts')
            for name in ['original.wav'] + ['part-%d.wav' % n for n in range(len(parts))]:
                if os.path.getsize(os.path.join(folder, name)) != HEADER + frames * FRAME:
                    raise ValueError(name)
            a, b = (int(v) for v in d.get('region') or (0, frames))
            if not (0 <= a <= b - RATE and b <= frames):
                a, b = 0, frames
            made = dict(plan=d['plan']) if isinstance(d.get('plan'), dict) else {}      # by the song maker
            return dict(made, version=1, name=str(d['name'])[:NAME_MAX], frames=frames,
                        gain_db=clamp(d.get('gain_db', START_DB), GAIN_DB), region=[a, b],
                        repeat=bool(d.get('repeat', False)), parts=parts, model=str(d.get('model', '')), demo=str(d.get('demo', ''))[:NAME_MAX],
                        clipped=bool(d.get('clipped', False)))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise RuntimeError(tr('py.backing_no_song')) from None

    def size(self, song_id):
        total = 0
        try:
            with os.scandir(self.path(song_id)) as it:
                for e in it:
                    if e.is_file(follow_symlinks=False):
                        total += e.stat(follow_symlinks=False).st_size
        except OSError:
            pass
        return total

    def overview(self, song_id):
        """the waveform, computed at import and kept (overview.json)"""
        try:
            with open(self.path(song_id, 'overview.json'), encoding='utf-8') as f:
                d = json.load(f)
            if isinstance(d, list):
                return d
        except (OSError, ValueError):
            pass
        return []

    def songs(self):
        """[dict(id, name, frames, parts (their number), bytes, demo)] of the songs that are whole, by name"""
        try:
            names = os.listdir(self.folder)
        except OSError:
            return []
        out = []
        for name in names:
            if not ID.match(name):
                continue
            try:
                d = self.read(name)
            except RuntimeError:
                continue
            out.append(dict(id=name, name=d['name'], frames=d['frames'], parts=len(d['parts']), bytes=self.size(name),
                            demo=d['demo']))
        out.sort(key=lambda s: (s['name'].casefold(), s['id']))
        return out

    # ------------------------------------------------------------------ writing
    def write(self, song_id, data, folder=None):
        """song.json, replaced whole"""
        folder = folder or self.path(song_id)
        path = os.path.join(folder, 'song.json')
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(path + '.tmp', path)

    def new(self):
        """(id, a folder to put the song together in): commit() or discard() it"""
        song_id = secrets.token_hex(8)
        folder = os.path.join(self.folder, TMP + song_id)
        os.makedirs(folder)
        return song_id, folder

    def commit(self, song_id, folder, data):
        self.write(song_id, data, folder)
        os.rename(folder, self.path(song_id))

    def discard(self, folder):
        shutil.rmtree(folder, ignore_errors=True)

    def clean(self):
        """the folders of imports cut off (Studio closed in the middle of one)"""
        try:
            names = os.listdir(self.folder)
        except OSError:
            return
        for name in names:
            if name.startswith(TMP):
                self.discard(os.path.join(self.folder, name))

    def delete(self, ids):
        """the songs' folders removed; nothing outside them. The number removed."""
        done = 0
        for song_id in ids:
            folder = self.path(song_id)
            if os.path.isdir(folder) and not os.path.islink(folder):
                shutil.rmtree(folder)
                done += 1
        return done


def _stem(name):
    return os.path.splitext(os.path.basename(str(name)))[0][:NAME_MAX] or str(name)[:NAME_MAX]


class Upload:
    """one song on its way from the page: a file, or several that are its parts. The samples arrive in pieces,
    16-bit interleaved stereo, and go straight to disk."""

    def __init__(self, library, name, frames, part_of=None, demo=None):
        """demo: the entry of demos.json the files are the parts of, in its order"""
        files = [(str(name), int(frames))]
        self.name = _stem(name)
        self.group = None
        self.demo = demo
        if part_of is not None:
            files = [(str(f['name']), int(f['frames'])) for f in part_of['files']]
            self.name = str(part_of.get('name') or '')[:NAME_MAX] or _stem(files[0][0])
            self.group = files
            if not 1 < len(files) <= MAX_PARTS:
                raise RuntimeError(tr('py.backing_too_many', max=MAX_PARTS))
        for _, n in files:
            if n > MAX_FRAMES:
                raise RuntimeError(tr('py.backing_too_long', minutes=MAX_MINUTES))
            if n < MIN_FRAMES and part_of is None:
                raise RuntimeError(tr('py.backing_too_short'))
        self.files = files
        self.frames = max(n for _, n in files)          # the shorter parts are padded with silence
        if self.frames < MIN_FRAMES:
            raise RuntimeError(tr('py.backing_too_short'))
        self.library = library
        self.index = 0                                  # the file arriving
        self.got = 0                                    # its bytes so far
        self._file = None
        self.id, self.folder = library.new()
        try:
            self._open()
        except OSError:
            self.abort()
            raise

    def _target(self, n):
        return os.path.join(self.folder, 'part-%d.wav' % n if self.group else 'original.wav')

    def _open(self):
        self._file = open(self._target(self.index), 'wb')
        self._file.write(wav_header(self.frames))
        self.got = 0

    def expects(self, name, frames):
        """whether the next begin() is this group's next file"""
        return self.group is not None and self._file is None and self.index < len(self.files) \
            and self.files[self.index] == (str(name), int(frames))

    def resume(self):
        self._open()

    def chunk(self, data):
        if self._file is None:
            raise RuntimeError(tr('py.backing_bad_data'))
        if self.got + len(data) > self.files[self.index][1] * FRAME:
            raise RuntimeError(tr('py.backing_bad_data'))
        if sys.byteorder != 'little':
            a = array.array('h', data)
            a.byteswap()
            data = a.tobytes()
        self._file.write(data)
        self.got += len(data)

    def end(self):
        """the file is complete: None while others are still to come, else the new song's id"""
        if self._file is None or self.got != self.files[self.index][1] * FRAME:
            raise RuntimeError(tr('py.backing_bad_data'))
        pad = (self.frames - self.files[self.index][1]) * FRAME
        while pad > 0:
            self._file.write(bytes(min(pad, STEP)))
            pad -= STEP
        self._file.close()
        self._file = None
        self.index += 1
        if self.index < len(self.files):
            return None
        return self._finish()

    def _finish(self):
        parts, clipped = [], False
        if self.group:
            parts = [dict(key='file%d' % (n + 1), name=_stem(name), out=False, gain_db=0.0)
                     for n, (name, _) in enumerate(self.files)]
            if self.demo:                           # named in the person's language
                parts = [dict(p, key=key, name='') for p, key in zip(parts, self.demo['parts'])]
            clipped = self._sum()
        original = Pcm(os.path.join(self.folder, 'original.wav'), self.frames)
        try:
            wave = overview(original.samples)
        finally:
            original.close()
        with open(os.path.join(self.folder, 'overview.json'), 'w', encoding='utf-8') as f:
            json.dump(wave, f)
        self.library.commit(self.id, self.folder, dict(
            version=1, name=self.name, frames=self.frames, gain_db=START_DB, region=[0, self.frames], repeat=False,
            parts=parts, model='', clipped=clipped, demo=self.demo['id'] if self.demo else ''))
        return self.id

    def _sum(self):
        """original.wav as the parts added together; True when the sum went past full scale (then the player mixes
        the parts, which its limiter keeps below distortion, rather than play this file)"""
        pcm = [Pcm(self._target(n), self.frames) for n in range(len(self.files))]
        clipped = False
        try:
            with open(os.path.join(self.folder, 'original.wav'), 'wb') as f:
                f.write(wav_header(self.frames))
                for a in range(0, self.frames * 2, STEP // 2):
                    total = list(map(sum, zip(*(p.samples[a:a + STEP // 2].tolist() for p in pcm))))
                    if max(total) > 32767 or min(total) < -32768:
                        clipped = True
                        total = [32767 if v > 32767 else -32768 if v < -32768 else v for v in total]
                    out = array.array('h', total)
                    if sys.byteorder != 'little':
                        out.byteswap()
                    out.tofile(f)
        finally:
            for p in pcm:
                p.close()
        return clipped

    def abort(self):
        if self._file is not None:
            self._file.close()
            self._file = None
        self.library.discard(self.folder)

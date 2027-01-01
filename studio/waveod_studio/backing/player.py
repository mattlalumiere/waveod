"""Plays a song of the library on the pedal's USB playback 1 and 2, which reach its outputs after the effects, the
looper, the output EQ and the drums (src/engine/audio_engine.c); playbacks 3 and 4 stay silent. It only opens the
pedal's own device (audio.py) and sends nothing but sound: no setting of the pedal is read or changed.

The callback mixes the song live from the mapped WAV files: every part at its level (the original file instead
when nothing is changed, which is exact), the passage repeated with a short fade where it starts over
(none in a loop the band made: it follows itself), the song's
level, and one limiter for the whole mix so that the balance between parts does not change (research.md R5, R6).
Changes of level are ramped over one block: no click.
"""
import array
import operator
import threading
import time

from waveod_studio import audio
from waveod_studio.backing.library import RATE, Pcm
from waveod_studio.i18n import tr

BLOCK = 1024                    # frames per callback (23 ms: a change is heard that soon after the device's buffer)
FADE = 220                      # 5 ms in and out at the passage's ends
LIMIT = 0.999                   # of USB full scale
RECOVER = 1.0                   # seconds for the limiter to let go
DECAY = 0.85                    # the level meter's fall per block
SILENT_S = 2.0                  # no callback for this long while playing: the device is gone
DRAIN_S = 0.1                   # how long a pause waits for its last block to ramp out


def db_gain(db):
    return 10 ** (db / 20)


class Player:
    def __init__(self, clock=time.monotonic):
        self._lock = threading.RLock()
        self._clock = clock
        self.id = ''                    # the song loaded
        self.frames = 0
        self._original = None
        self._parts = []                # [Pcm]
        self._clipped = False
        self._pos = 0
        self._region = (0, 0)
        self._repeat = False
        self._loop = False              # it is made to follow itself: no fade where it starts over
        self._master = 1.0              # the song's level, linear
        self._want = []                 # each part's gain, linear (0: left out, or another is solo)
        self._applied = []              # as last sent out
        self._out_master = 0.0
        self._limit = 1.0
        self._stream = None
        self._sd = None
        self._beat = 0.0
        self._drained = None            # an Event while a pause waits for its ramp out
        self._ended = False
        self._paused = False
        self._peak = 0.0
        self.reason = ''                # why it stopped by itself ('' when it did not)

    # ------------------------------------------------------------------ the song
    def load(self, song_id, song, path):
        """song: library.read()'s; path(name): the song's files"""
        original = Pcm(path('original.wav'), song['frames'])
        parts = []
        try:
            for n in range(len(song['parts'])):
                parts.append(Pcm(path('part-%d.wav' % n), song['frames']))
        except (OSError, ValueError):
            for p in [original] + parts:
                p.close()
            raise
        self.unload()
        with self._lock:
            self.id, self.frames = song_id, song['frames']
            self._original, self._parts, self._clipped = original, parts, song['clipped']
            self._pos, self.reason = 0, ''
            self.settings(song)
            self.parts(song['parts'], ())
            self._applied = list(self._want)

    def unload(self):
        self._close_stream()
        with self._lock:
            original, self._original = self._original, None
            parts, self._parts = self._parts, []
            self.id, self.frames, self._pos, self._paused = '', 0, 0, False
            self._want, self._applied = [], []
            for p in ([original] if original else []) + parts:
                p.close()

    def settings(self, song):
        """the song's level, passage and repeat, kept in song.json"""
        with self._lock:
            self._master = db_gain(song['gain_db'])
            self._region = tuple(song['region'])
            self._repeat = song['repeat']
            self._loop = (song.get('plan') or {}).get('kind') == 'loop'
            a, b = self._region
            if not a <= self._pos < b:
                self._pos = a

    def parts(self, parts, solo):
        """the parts' levels and which are left out; solo: the indexes heard alone (empty: all)"""
        with self._lock:
            self._want = [0.0 if p['out'] or (solo and n not in solo) else db_gain(p['gain_db'])
                          for n, p in enumerate(parts)]

    # ------------------------------------------------------------------ what is read while it plays
    def state(self):
        """dict(id, status: 'stopped'|'playing'|'paused', playing, pos, peak, reason, available)"""
        with self._lock:
            s, ended = self._stream, self._ended
            lost = s is not None and not ended and (not s.active or self._clock() - self._beat > SILENT_S)
        if ended and s is not None:
            self._close_stream()
            with self._lock:
                self._pos = self._region[0]
        elif lost:
            self.stop_with(tr('py.backing_lost'))
        with self._lock:
            status = 'playing' if self._stream is not None else 'paused' if self._paused else 'stopped'
            return dict(id=self.id, status=status, playing=status == 'playing', pos=self._pos,
                        peak=round(self._peak, 4), reason=self.reason, available=audio.module() is not None)

    @property
    def playing(self):
        return self._stream is not None and not self._ended

    # ------------------------------------------------------------------ the transport
    def play(self):
        if self.playing:
            return
        self._close_stream()
        with self._lock:
            if self._original is None:
                raise RuntimeError(tr('py.backing_empty'))
        sd = audio.module()
        if sd is None:
            raise RuntimeError(tr('py.backing_no_audio'))
        dev = audio.output(sd)
        if dev is None:
            raise RuntimeError(tr('py.backing_no_port'))
        with self._lock:
            a, b = self._region
            if not a <= self._pos < b:
                self._pos = a
            self._sd, self.reason, self._ended, self._paused = sd, '', False, False
            self._peak, self._out_master, self._limit = 0.0, 0.0, 1.0
            self._applied = list(self._want)
            self._beat = self._clock()
        try:
            s = sd.RawOutputStream(samplerate=RATE, blocksize=BLOCK, device=dev, channels=audio.CHANNELS,
                                   dtype='float32', latency='high', callback=self._callback)
            s.start()
        except Exception as e:                      # noqa: BLE001 - PortAudio's errors, for the user
            raise RuntimeError(tr('py.backing_open', error=str(e))) from None
        with self._lock:
            self._stream = s

    def pause(self):
        """stop sending, keeping the place"""
        with self._lock:
            if self._stream is None:
                return
            drained = self._drained = threading.Event() if not self._ended else None
        if drained is not None:
            drained.wait(DRAIN_S)
        with self._lock:
            self._drained = None
            self._paused = True
        self._close_stream()

    def stop(self):
        """stop and go back to the passage's start"""
        self.pause()
        with self._lock:
            self._paused = False
            self._pos = self._region[0]
            self.reason = ''

    def stop_with(self, reason):
        """stopped by something else (the device gone, re-amping started...): the place is kept, the reason told"""
        with self._lock:
            if self._stream is None:
                return False
            self._paused = False
            self.reason = reason
        self._close_stream()
        return True

    def seek(self, pos):
        with self._lock:
            if self._original is not None:
                a, b = self._region
                self._pos = min(max(int(pos), a), b - 1)
                self._out_master = 0.0              # fades in from the new place

    def close(self):
        self.unload()

    def _close_stream(self):
        """never call this holding the lock: closing waits for the callback, and the callback takes it"""
        with self._lock:
            s, self._stream = self._stream, None
            self._peak = 0.0
        if s is not None:
            try:
                s.close(ignore_errors=True)         # not under the lock: it waits for the callback to return
            except Exception:                       # noqa: BLE001 - gone with the device
                pass

    # ------------------------------------------------------------------ the callback
    def _callback(self, outdata, frames, time_info, status):
        st = self._take(frames)
        out = array.array('f', bytes(frames * audio.CHANNELS * 4))
        out[0::audio.CHANNELS] = st[0::2]
        out[1::audio.CHANNELS] = st[1::2]
        outdata[:] = out.tobytes()
        if self._ended:
            raise self._sd.CallbackStop

    def _take(self, frames):
        """the next `frames` frames, interleaved stereo floats"""
        with self._lock:
            self._beat = self._clock()
            drained = self._drained
            if self._original is None or self._ended:
                return array.array('f', bytes(frames * 8))
            a, b = self._region
            pos, segs, n = self._pos, [], frames
            while n > 0:
                k = min(n, b - pos)
                segs.append((pos, k))
                pos += k
                n -= k
                if pos >= b:
                    pos = a
                    if not self._repeat:
                        self._ended = True
                        break
            self._pos = pos
            mix = self._mix(segs, frames)
            self._faded(mix, segs, a, b)
            out = self._level(mix, frames, 0.0 if drained else self._master)
            if len(out) < frames * 2:
                out.extend(array.array('f', bytes((frames * 2 - len(out)) * 4)))
        if drained is not None:
            drained.set()
        return out

    def _mix(self, segs, frames):
        """the parts at their gains (ramped from the last block's), or the original when they are all as they came"""
        want, was = self._want, self._applied
        if not self._parts or (not self._clipped and all(g == 1.0 for g in want) and all(g == 1.0 for g in was)):
            sources = [(self._original, 1.0, 1.0)]
        else:
            sources = list(zip(self._parts, was, want))
        self._applied = list(want)
        mix = None
        for pcm, g0, g1 in sources:
            if g0 == 0.0 and g1 == 0.0:
                continue
            x = []
            for p, k in segs:
                x += pcm.samples[2 * p:2 * (p + k)].tolist()
            if g0 != g1:
                step = (g1 - g0) / frames
                x = [v * (g0 + step * ((i >> 1) + 1)) for i, v in enumerate(x)]
            elif g1 != 1.0:
                x = list(map(float(g1).__mul__, x))
            mix = x if mix is None else list(map(operator.add, mix, x))
        return mix if mix is not None else [0] * (2 * sum(k for _, k in segs))

    def _faded(self, mix, segs, a, b):
        """fades at the passage's ends: where it repeats, and where the song starts and ends. None in a loop that
        goes round whole"""
        if self._loop and self._repeat and (a, b) == (0, self.frames):
            return
        at = 0
        for p, k in segs:
            if p < a + FADE or p + k > b - FADE:
                for i in range(k):
                    g = min(1.0, (p + i - a + 1) / FADE, (b - p - i) / FADE)
                    if g < 1.0:
                        mix[at + 2 * i] *= g
                        mix[at + 2 * i + 1] *= g
            at += 2 * k

    def _level(self, mix, frames, master):
        """the song's level and the limiter: down at once when the block would clip, back over RECOVER"""
        m0, m1 = self._out_master, master
        self._out_master = m1
        top = (max(max(mix), -min(mix)) if mix else 0) / 32768
        peak = top * max(m0, m1)
        need = min(1.0, LIMIT / peak) if peak > 0 else 1.0
        if need < self._limit:
            l0 = l1 = need
        else:
            l0 = self._limit
            l1 = min(need, l0 + frames / RATE / RECOVER)
        self._limit = l1
        s0, s1 = m0 * l0 / 32768, m1 * l1 / 32768
        if s0 == s1:
            out = array.array('f', map(float(s1).__mul__, mix))
        else:
            step = (s1 - s0) / frames
            out = array.array('f', [v * (s0 + step * ((i >> 1) + 1)) for i, v in enumerate(mix)])
        self._peak = max(min(LIMIT, top * max(m0 * l0, m1 * l1)), self._peak * DECAY)
        return out

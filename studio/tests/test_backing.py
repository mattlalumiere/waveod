"""The backing track without a pedal (waveod_studio/backing, api/backing.py, client.py): the songs on disk, what the
audio callback writes (with a fake sounddevice, so nothing ever plays on a connected pedal), the passage, the parts,
one thing at a time with re-amping and level measurement, and other programs' access. python tests/test_backing.py"""
import array
import base64
import json
import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HOME = tempfile.mkdtemp()                                   # no user data read or written, also when run alone
os.environ.update(HOME=HOME, USERPROFILE=HOME, APPDATA=HOME, LOCALAPPDATA=HOME)

from waveod_studio import audio                             # noqa: E402
from waveod_studio.usb import htmidi                        # noqa: E402


def no_port(*a, **k):
    raise htmidi.PortError('no MIDI ports while testing')


htmidi.list_ports, htmidi.Port = lambda: ([], []), no_port


class FakeStream:
    def __init__(self, sd, **kw):
        self.kw, self.active, self.sd = kw, False, sd

    def start(self):
        if self.sd.fail:
            raise OSError('busy')
        self.active = True

    def close(self, ignore_errors=False):
        self.active = False

    def block(self, frames=1024):
        """what the callback writes: (4 interleaved channels, whether it ended the stream)"""
        out = bytearray(frames * 4 * 4)
        ended = False
        try:
            self.kw['callback'](memoryview(out), frames, None, None)
        except self.sd.CallbackStop:
            ended, self.active = True, False
        a = array.array('f')
        a.frombytes(bytes(out))
        return a, ended


class FakeSD:
    CallbackStop = type('CallbackStop', (Exception,), {})

    def __init__(self):
        self.devices = [dict(name='Speakers', max_output_channels=8, hostapi=0),
                        dict(name='Matribox II Pro', max_output_channels=4, hostapi=0)]
        self.streams, self.fail = [], False

    def query_hostapis(self):
        return [dict(name=audio.host_api() or 'ALSA')]

    def query_devices(self):
        return self.devices

    def RawOutputStream(self, **kw):
        self.streams.append(FakeStream(self, **kw))
        return self.streams[-1]

    def _terminate(self):
        pass

    def _initialize(self):
        pass


SD = FakeSD()
audio.module = lambda: SD

from waveod_studio import client, webapp                    # noqa: E402
from waveod_studio.assistant import bridge                  # noqa: E402
from waveod_studio.backing import library as LB             # noqa: E402
from waveod_studio.backing import player as PL              # noqa: E402

PL.DRAIN_S = 0.0
R = LB.RATE
failed = 0


def check(cond, what):
    global failed
    print('%s  %s' % ('ok  ' if cond else 'FAIL', what))
    failed += not cond


def raises(fn, what):
    try:
        fn()
        check(False, what)
    except RuntimeError:
        check(True, what)


def tone(frames, left, right=None):
    """16-bit stereo, a constant on each side (exact to compare)"""
    x = array.array('h', [left, left if right is None else right]) * frames
    return x.tobytes()


def ramp(frames, step=1, top=20000):
    x = array.array('h', bytes(frames * 4))
    x[0::2] = array.array('h', [(i * step) % top for i in range(frames)])
    x[1::2] = array.array('h', [-((i * step) % top) for i in range(frames)])
    return x.tobytes()


def send(begin, chunk, end, pcm):
    for k in range(0, len(pcm), 1 << 18):
        chunk(base64.b64encode(pcm[k:k + (1 << 18)]).decode())
    return end()


def add(api, name, pcm):
    api.song_begin(name, len(pcm) // 4)
    return send(None, api.song_chunk, api.song_end, pcm)['id']


def add_parts(api, song, files, pad=False):
    """files: [(name, pcm)] as one song with parts; the new id"""
    group = dict(name=song, files=[dict(name=n, frames=len(x) // 4) for n, x in files], pad=pad)
    r = None
    for name, pcm in files:
        d = api.song_begin(name, len(pcm) // 4, group)
        if d['differ']:
            return d
        r = send(None, api.song_chunk, api.song_end, pcm)
    return r['id']


def left(out):
    return out[0::4]


def near(a, b, tol=2e-4):
    return abs(a - b) <= tol


api = webapp.Api()
lib = api._songs

# ---------------------------------------------------------------- the library (FR-015)
print('library')
a = add(api, 'My Song.mp3', ramp(2 * R))
info = api.song_open(a)
check(info['name'] == 'My Song' and info['frames'] == 2 * R and info['gain_db'] == -12, 'kept, starting 12 dB down')
check(info['region'] == [0, 2 * R] and info['parts'] == [] and info['repeat'] is False, 'the whole song, no parts')
check(0 < len(info['overview']) <= LB.BINS and info['bytes'] > 2 * R * 4, 'its waveform and size')
check(api.songs()['total'] == sum(s['bytes'] for s in api.songs()['songs']) > 0, 'the total size')

bad = add(api, 'broken.wav', ramp(2 * R))
with open(lib.path(bad, 'song.json'), 'w') as f:
    f.write('{"version": 1, "name": "half')
half = add(api, 'short.wav', ramp(2 * R))
with open(lib.path(half, 'original.wav'), 'r+b') as f:
    f.truncate(100)
check([s['id'] for s in api.songs()['songs']] == [a], 'a half-written song.json or a cut file is not listed')
outside = os.path.join(HOME, 'keep')
os.makedirs(outside)
for wrong in ('../keep', outside, '..', 'ABCDEF', ''):
    raises(lambda: api.song_delete([wrong]), 'an id that is not one is refused: %r' % wrong)
check(os.path.isdir(outside), 'nothing outside was touched')
raises(lambda: api.song_open('0' * 16), 'a song that is not there')
if hasattr(os, 'symlink'):
    link = os.path.join(lib.folder, 'f' * 16)
    try:
        os.symlink(outside, link)
        api.song_delete(['f' * 16])
        check(os.path.isdir(outside), 'a link is not followed')
        os.remove(link)
    except OSError:
        print('skip  no links here')

raises(lambda: api.song_begin('long', LB.MAX_FRAMES + 1), 'longer than 15 minutes refused')
raises(lambda: api.song_begin('tiny', 10), 'shorter than 1 s refused')
api.song_begin('cut.wav', R)
api.song_chunk(base64.b64encode(tone(100, 1)).decode())
raises(api.song_end, 'a file that did not arrive whole is refused')
api.song_begin('over.wav', R)
raises(lambda: api.song_chunk(base64.b64encode(tone(R + 1, 1)).decode()), 'and one with more than announced')
api.song_begin('left.wav', R)
check(any(n.startswith(LB.TMP) for n in os.listdir(lib.folder)), 'an upload is put together apart')
LB.Library(lib.folder).clean()
check(not any(n.startswith(LB.TMP) for n in os.listdir(lib.folder)), 'and cleaned away when it was cut off')
api._song_abort()
api.song_delete([bad, half])
check(len(os.listdir(lib.folder)) == 1, 'delete removes the folders')

# ---------------------------------------------------------------- playing (FR-001 to FR-006)
print('playing')
calls = []
api._call = lambda fn: calls.append(fn)
c = add(api, 'const.wav', tone(3 * R, 16000, -8000))
api.song_open(c)
st = api.song_play(True)
s = SD.streams[-1]
check(st['playing'] and s.kw['device'] == 1 and s.kw['channels'] == 4 and s.kw['samplerate'] == R,
      'opened on the pedal, four channels at 44.1 kHz')
out, _ = s.block()
check(max(map(abs, out[2::4])) == 0 and max(map(abs, out[3::4])) == 0, 'nothing on playback 3 and 4')
check(out[0] < 0.01 and abs(out[1]) < 0.01, 'it starts faded in')
out, _ = s.block()
g = 10 ** (-12 / 20)
check(near(out[0], 16000 / 32768 * g) and near(out[1], -8000 / 32768 * g), 'playback 1 and 2, 12 dB down')
check(api.song_state()['pos'] == 2048 and api.song_state()['peak'] > 0.1, 'position and meter follow')
api.song_settings(gain_db=0)
a0 = s.block()[0]
a1 = s.block()[0]
check(a0[0] < a0[-4] and near(a1[0], 16000 / 32768), 'a new level ramps over one block')
check(api.song_settings(gain_db=12)['gain_db'] == 0, 'the level stays in its range')

st = api.song_play(False)
check(st['status'] == 'paused' and not s.active and st['pos'] == 4096, 'pause keeps the place')
api.song_play(True)
check(api.song_state()['pos'] == 4096, 'and goes on from there')
api.song_seek(R)
out, _ = SD.streams[-1].block()
check(api.song_state()['pos'] == R + 1024 and out[0] < 0.01, 'seek, faded in')
st = api.song_stop()
check(st['status'] == 'stopped' and st['pos'] == 0 and st['reason'] == '', 'stop goes back to the start')

api.song_play(True)
api.song_seek(3 * R - 1500)
s = SD.streams[-1]
s.block()
out, ended = s.block()
check(ended and abs(left(out)[475]) < 0.01 and max(map(abs, left(out)[476:])) == 0,
      'the end of the song: faded out, silence, the stream ended')
st = api.song_state()
check(st['status'] == 'stopped' and st['pos'] == 0 and st['reason'] == '', 'back at the start, no error')

# a lost device: the stream inactive, or no callback any more (FR: it never starts again by itself)
api.song_play(True)
SD.streams[-1].block()
SD.streams[-1].active = False
st = api.song_state()
check(st['status'] == 'stopped' and st['reason'] and st['pos'] == 1024, 'lost: stopped, told, the place kept')
n = len(SD.streams)
check(api.song_state()['status'] == 'stopped' and len(SD.streams) == n, 'and not started again')
now = [0.0]
api._song._clock = lambda: now[0]
api.song_play(True)
now[0] = 10.0
check(api.song_state()['reason'] != '', 'silent for too long counts as lost too')
api._song._clock = time.monotonic
api.song_play(True)
api._lost(webapp.LOST)
check(api.song_state()['status'] == 'stopped' and api.song_state()['reason'], 'the pedal gone from USB stops it')

devices, SD.devices = SD.devices, SD.devices[:1]
raises(lambda: api.song_play(True), 'no pedal: refused')
check(api.song_state()['status'] == 'stopped' and len(SD.streams) == n + 2, 'and no other device instead')
SD.devices = devices
SD.fail = True
raises(lambda: api.song_play(True), 'the pedal in use elsewhere: an error')
SD.fail = False
audio.module = lambda: None
raises(lambda: api.song_play(True), 'without sounddevice: an error')
check(api.song_state()['available'] is False, 'and said so')
audio.module = lambda: SD
check(not calls, 'no call to the pedal in all this (FR-003)')
del api._call

# closing a real stream waits for its callback to return: no lock may be held meanwhile
def waits(self, ignore_errors=False):
    t = threading.Thread(target=self.block, daemon=True)
    t.start()
    t.join(2)
    stuck.append(t.is_alive())
    self.active = False


stuck, plain_close, FakeStream.close = [], FakeStream.close, waits
for stop in (lambda: api._song.stop_with('x'), lambda: setattr(SD.streams[-1], 'active', False), api.song_stop,
             lambda: api.song_play(False)):
    api.song_play(True)
    stop()
    api.song_state()
now[0] = 0.0
api._song._clock = lambda: now[0]
api.song_play(True)
now[0] = 10.0
api.song_state()
api._song._clock = time.monotonic
FakeStream.close = plain_close
check(len(stuck) >= 5 and not any(stuck), 'the stream is closed without the lock the callback needs')
check(api.song_info()['id'] == c, 'song_info reads the loaded song')

# ---------------------------------------------------------------- the passage (story 4)
print('passage')
p = add(api, 'ramp.wav', ramp(10 * R))
api.song_open(p)
api.song_settings(gain_db=0)
v = api.song_settings(region=[R, R + 100])
check(v['region'] == [R, 2 * R], 'a passage is at least 1 s')
v = api.song_settings(region=[10 * R, 12 * R])
check(v['region'] == [9 * R, 10 * R], 'inside the song')
api.song_settings(region=[R, 2 * R], repeat=True)
check(api.song_state()['pos'] == R, 'marking a passage moves the place into it')
api.song_play(True)
s = SD.streams[-1]
s.block()                                                   # the fade in of the start
got = array.array('f')
for _ in range(48):
    got += left(s.block()[0])
end = R - 1024                                              # where the passage ends in `got`
check(abs(got[end - 1]) < 0.01 and abs(got[end]) < 0.01, 'faded at the end and where it starts over: no click')
check(near(got[end + 1000], (R + 1000) % 20000 / 32768), 'it repeats from the passage start, with no gap')
check(R <= api.song_state()['pos'] < 2 * R and s.active, 'and stays inside it')
api.song_seek(0)
check(api.song_state()['pos'] == R, 'seek stays inside the passage')
api.song_stop()
check(api.song_state()['pos'] == R, 'stop returns to its start')
data = lib.read(p)
lib.write(p, dict(data, region=[0, 10 * R], plan=dict(kind='loop')))
api.song_open(c)
api.song_open(p)
api.song_seek(10 * R - 3000)
api.song_play(True)
s = SD.streams[-1]
got = array.array('f')
for _ in range(6):
    got += left(s.block()[0])
check(all(near(got[i], (10 * R - 3000 + i) % (10 * R) % 20000 / 32768) for i in range(1100, len(got))),
      'a loop the band made goes round without a fade or a gap')
api.song_settings(region=[R, 2 * R])
api.song_seek(2 * R - 2000)
api.song_play(True)
got = array.array('f')
for _ in range(3):
    got += left(SD.streams[-1].block()[0])
check(abs(got[1999]) < 0.01, 'a passage of it is faded like any other')
api.song_stop()
lib.write(p, data)
api.song_open(c)
v = api.song_open(p)
check(v['region'] == [R, 2 * R] and v['repeat'] is True and v['gain_db'] == 0, 'kept for another day')

# ---------------------------------------------------------------- parts (story 5, FR-005)
print('parts')
files = [('Drums.wav', tone(2 * R, 1000)), ('Bass.wav', tone(2 * R, 2000)), ('Vocals.wav', tone(2 * R, 4000)),
         ('Guitar.wav', tone(2 * R, 8000))]
m = add_parts(api, 'Multi', files)
v = api.song_open(m)
check(v['name'] == 'Multi' and [q['name'] for q in v['parts']] == ['Drums', 'Bass', 'Vocals', 'Guitar'],
      'one song, a part per file, named after them')
check([q['key'] for q in v['parts']] == ['file1', 'file2', 'file3', 'file4'] and not any(q['out'] for q in v['parts']),
      'nothing left out until chosen')
api.song_settings(gain_db=0)
api.song_play(True)
s = SD.streams[-1]
s.block()


def level():
    s.block()                       # the ramp
    return left(s.block()[0])[500] * 32768


real = api._song._parts
check(near(level(), 15000, 1), 'all in: their sum')
api._song._parts = [None] * 4                               # reading a part now would fail
check(near(level(), 15000, 1), 'and played from original.wav')
api._song._parts = real
api.song_parts([dict(key='file4', out=True)])
x = left(s.block()[0])
check(x[0] > x[-1] and near(x[-1] * 32768, 7000, 2), 'left out: ramped away over one block')
check(near(level(), 7000, 1), 'the others stay')
api.song_parts([dict(key='file3', out=True)])
check(near(level(), 3000, 1), 'two left out')
api.song_parts([dict(key='file4', out=False), dict(key='file3', out=False), dict(key='file2', gain_db=-6.0)])
check(near(level(), 1000 + 2000 * 10 ** -0.3 + 12000, 1), 'a part at its own level')
api.song_parts([dict(key='file2', gain_db=0.0), dict(key='file1', solo=True)])
check(near(level(), 1000, 1), 'solo: heard alone')
api.song_parts([dict(key='file3', solo=True)])
check(near(level(), 5000, 1), 'two solos')
api.song_parts([dict(key='file1', solo=False), dict(key='file3', solo=False)])
api.song_parts([dict(key='file%d' % n, out=True) for n in range(1, 5)])
check(level() == 0 and api.song_state()['playing'], 'every part out: silence, not an error')
raises(lambda: api.song_parts([dict(key='piano', out=True)]), 'a part the song does not have')

# the parts stay in time to the sample
api.song_stop()
r = add_parts(api, 'Time', [('a', ramp(2 * R, 3, 5000)), ('b', ramp(2 * R, 7, 5000))])
api.song_open(r)
api.song_settings(gain_db=0)
api.song_parts([dict(key='file1', gain_db=0.0), dict(key='file2', gain_db=-40.0)])
api.song_parts([dict(key='file2', gain_db=6.0)])
api.song_play(True)
s = SD.streams[-1]
s.block()
for _ in range(20):
    out = left(s.block()[0])
pos = api.song_state()['pos'] - 1024
want = [((pos + i) * 3 % 5000 + 10 ** 0.3 * ((pos + i) * 7 % 5000)) / 32768 for i in range(1024)]
check(all(near(out[i], want[i], 1e-6) for i in range(1024)), 'every part from the same frame, after 20 blocks')
check(max(map(abs, out)) <= PL.LIMIT + 1e-6, 'below full scale')

# kept with the song; solo is not
api.song_stop()
api.song_open(m)
api.song_parts([dict(key='file4', out=True, gain_db=-3.0, solo=True)])
api.song_open(r)
v = api.song_open(m)
check(v['parts'][3]['out'] and v['parts'][3]['gain_db'] == -3 and not v['parts'][3]['solo'], 'kept: out and level')

# too loud added together: one gain for the whole mix
loud = add_parts(api, 'Loud', [('a', tone(2 * R, 30000, 100)), ('b', tone(2 * R, 30000, 100))])
with open(lib.path(loud, 'song.json')) as f:
    check(json.load(f)['clipped'], 'a sum past full scale is noted')
api.song_open(loud)
api.song_settings(gain_db=0)
api.song_play(True)
s = SD.streams[-1]
s.block()
out = s.block()[0]
check(near(max(map(abs, out)), PL.LIMIT, 1e-3), 'held below distortion')
check(near(out[1] / out[0], 200 / 60000, 1e-5), 'the balance does not change')
api.song_stop()

# files of different lengths
before = len(api.songs()['songs'])
d = add_parts(api, 'Uneven', [('long', tone(2 * R, 1)), ('short', tone(R, 1))])
check(d == dict(differ=['short']) and len(api.songs()['songs']) == before
      and not any(n.startswith(LB.TMP) for n in os.listdir(lib.folder)), 'different lengths: said, nothing started')
u = add_parts(api, 'Uneven', [('long', tone(2 * R, 1)), ('short', tone(R, 100))], pad=True)
pcm = LB.Pcm(lib.path(u, 'part-1.wav'), 2 * R)
check(pcm.samples[0] == 100 and pcm.samples[-1] == 0, 'padded with silence after a yes')
pcm.close()
raises(lambda: add_parts(api, 'one', [('a', tone(R, 1))]), 'parts need two files')

# one block of six parts well within its 23 ms
six = add_parts(api, 'Six', [('p%d' % n, ramp(4 * R, n + 1)) for n in range(6)])
api.song_open(six)
api.song_parts([dict(key='file%d' % n, gain_db=-n) for n in range(1, 7)])
api.song_play(True)
s = SD.streams[-1]
times = []
for k in range(30):
    if k % 2:
        api.song_parts([dict(key='file1', gain_db=-1 - k % 5)])     # with a ramp
    t = time.perf_counter()
    s.block()
    times.append(time.perf_counter() - t)
times.sort()
check(times[len(times) // 2] < 0.005, 'a block of six parts mixed in %.1f ms' % (1000 * times[len(times) // 2]))
api.song_stop()

# ---------------------------------------------------------------- one at a time (FR-007)
print('one at a time')
api._reamp.begin('di.wav', R)
api._reamp.chunk(base64.b64encode((array.array('f', [0.1]) * R).tobytes()).decode())
api._reamp.end()
api._capture.start = lambda: None
api.reamp_play(True)
st = api.song_play(True)
check(st['playing'] and st['notice'] and not api._reamp.state()['playing'], 'a song stops re-amping, and says so')
api.reamp_play(True)
st = api.song_state()
check(st['status'] == 'stopped' and st['reason'] and api._reamp.state()['playing'], 'and re-amping stops the song')
api.reamp_play(False)

# a level measurement under way is given up for a song, and does not restart the loop
started, result = threading.Event(), {}


def measure(*a, **k):
    started.set()
    while not api._cancel_task:
        time.sleep(0.01)
    return dict(cancelled=True)


api._call = lambda fn: fn(None)
real_measure, webapp.LV.measure = webapp.LV.measure, measure
api.reamp_play(True)
t = threading.Thread(target=lambda: result.update(api.level_measure([0])))
t.start()
started.wait(5)
st = api.song_play(True)
t.join(5)
check(st['playing'] and st['notice'] and result.get('cancelled') and not api._reamp.state()['playing'],
      'a song gives up the measurement, and re-amping does not come back')
webapp.LV.measure = lambda *a, **k: dict(rows=[])
api.level_measure([0])
check(api.song_state()['status'] == 'stopped' and api.song_state()['reason'], 'and a measurement stops the song')
webapp.LV.measure = real_measure
del api._call
api._updating = True
raises(lambda: api.song_play(True), 'not while the firmware is written')
api._updating = False
api.song_delete([six])
check(api.song_state()['id'] == '', 'deleting the loaded song unloads it')

# ---------------------------------------------------------------- splitting, with a fake worker (FR-013, FR-014)
print('splitting')
from waveod_studio.backing import setup as SU              # noqa: E402
from waveod_studio.backing import worker as WK             # noqa: E402

spans = WK.blocks(15 * 60 * R)
check(spans[0][0] == 0 and spans[-1][1] == 15 * 60 * R and all(b - c == WK.OVERLAP for (_, b), (c, _) in
      zip(spans, spans[1:])) and max(b - a for a, b in spans) < WK.BLOCK + WK.TAIL, 'a long song in blocks that overlap')
check(WK.blocks(4 * R) == [(0, 4 * R)], 'a short one in one')
check(WK.wav_header(R) == LB.wav_header(R), 'the worker writes the files Studio reads')

FAKE = """import json, sys, time
mode, song, out, names = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(',')
data = open(song, 'rb').read()
print('a library saying something', flush=True)
print(json.dumps(dict(progress=0.5)), flush=True)
if mode == 'slow':
    open(out + '/' + names[0] + '.wav', 'wb').write(data[:100])
    time.sleep(60)
if mode in ('memory', 'disk', 'failed'):
    print(json.dumps(dict(error='boom', code=mode)), flush=True)
    sys.exit(1)
for name in names[:-1] if mode == 'short' else names:
    open(out + '/' + name + '.wav', 'wb').write(data)
print(json.dumps(dict(parts=names)), flush=True)
"""
fake = os.path.join(HOME, 'fake_worker.py')
with open(fake, 'w') as f:
    f.write(FAKE)
mode = ['good']
api._split_command = lambda spec, song, work: [sys.executable, fake, mode[0], song, work, ','.join(spec['parts'])]
s = add(api, 'split me.wav', ramp(2 * R))
api.song_open(s)
raises(lambda: api.song_split(s), 'without the add-on nothing is split')
have = []
api._addon.installed = lambda: list(have)


def split(how, model=None):
    mode[0] = how
    api.song_split(s, model)
    api._split_thread.join(20)
    return api.song_state()['split']


def unchanged():
    d = lib.read(s)
    return d['parts'] == [] and d['model'] == '' and sorted(os.listdir(lib.path(s))) == \
        ['original.wav', 'overview.json', 'song.json'] and not [n for n in os.listdir(lib.folder) if n.startswith(LB.TMP)]


have += ['htdemucs_6s', 'htdemucs']
for how, what in (('memory', 'out of memory'), ('disk', 'a full disk'), ('failed', 'a failure'),
                  ('short', 'a missing part')):
    job = split(how)
    check(job['state'] == 'failed' and job['error'] and unchanged(), '%s leaves the song as it was' % what)

mode[0] = 'slow'
api.song_split(s)
for _ in range(100):
    if api.song_state()['split']['progress']:
        break
    time.sleep(0.05)
check(api.song_state()['split']['progress'] == 0.5, 'its progress is read')
raises(lambda: api.song_split(s), 'one split at a time')
began = time.time()
check(api.song_split_cancel()['split']['state'] == 'cancelled' and time.time() - began < 10 and unchanged(),
      'cancel stops it and leaves nothing')

api.song_play(True)
api.song_seek(R)
job = split('good')
info = api.song_info()
check(job['state'] == 'done' and [p['key'] for p in info['parts']] == SU.manifest()['models'][0]['parts'],
      'split: the model\'s own parts')
check(info['model'] == 'htdemucs_6s' and api.song_state()['playing'] and api.song_state()['pos'] >= R,
      'and the song plays on from where it was')
api.song_stop()
api.song_parts([dict(key='guitar', out=True)])
check([p['key'] for p in api.song_open(s)['parts'] if p['out']] == ['guitar'], 'what is left out is kept')
job = split('good', 'htdemucs')
check(job['state'] == 'done' and len(api.song_info()['parts']) == 4
      and len([n for n in os.listdir(lib.path(s)) if n.startswith('part-')]) == 4, 'split again with another model')
two = add_parts(api, 'files', [('a.wav', ramp(2 * R)), ('b.wav', ramp(2 * R))])
raises(lambda: api.song_split(two), 'a song made of files is not split')
mode[0] = 'slow'
s2 = add(api, 'going.wav', ramp(2 * R))
api.song_split(s2)
api.song_delete([s2])
check(api.song_state()['split']['state'] == 'cancelled' and s2 not in os.listdir(lib.folder),
      'deleting the song stops its split')
api.song_delete([s, two])

# ---------------------------------------------------------------- other programs (story 7, FR-023, FR-024)
print('other programs')
try:
    client.connect()
    check(False, 'off by default')
except ConnectionError:
    check(True, 'off by default')
check(api.song_state()['access'] is False and not os.path.exists(bridge.state_file(client.DOOR)), 'no door at all')
check(api.song_access(True) is True and api.prefs()['backing_access'] is True, 'switched on, and kept')
studio = client.connect()
check(not os.path.exists(bridge.state_file()), 'the assistant door stays closed')


class Window:
    pass


api._window = Window()                  # song_import needs a window: the page's part is played here


def page():
    for _ in range(500):
        want = api.song_state()['wanted']
        if want:
            break
        time.sleep(0.01)
    data, off = b'', 0
    while True:
        r = api.song_import_read(want['token'], off)
        x = base64.b64decode(r['data'])
        data += x
        off += len(x)
        if not r['more']:
            break
    if data.startswith(b'bad'):
        api.song_import_done(want['token'], error='not sound')
    else:
        api.song_import_done(want['token'], add(api, want['name'], data[:len(data) // 4 * 4]))


path = os.path.join(HOME, 'Asked For.wav')
with open(path, 'wb') as f:
    f.write(ramp(2 * R))
t = threading.Thread(target=page)
t.start()
got = studio.song_import(path)
t.join(5)
v = studio.song_open(got)
check(v['name'] == 'Asked For' and v['frames'] == 2 * R, 'a file asked for by path, read by the window')
check(studio.song_play()['playing'] and studio.song_state()['id'] == got, 'and played')
check(studio.song_seek(R)['pos'] == R and studio.song_settings(gain_db=-20)['gain_db'] == -20, 'seek, level')
check(studio.song_stop()['status'] == 'stopped' and any(s['id'] == got for s in studio.songs()['songs']), 'stop, list')
check(studio.song_play(False)['status'] == 'stopped' and 'wanted' not in studio.song_state(), 'pause')
studio.song_open(m)
check(studio.song_parts([dict(key='file1', out=True)])['parts'][0]['out'], 'leaves a part out')
with open(path, 'wb') as f:
    f.write(b'bad' * 100)
t = threading.Thread(target=page)
t.start()
raises(lambda: studio.song_import(path), 'a file that is not sound: said')
t.join(5)
raises(lambda: studio.song_import(os.path.join(HOME, 'nothing.wav')), 'a file that is not there')
other = os.path.join(HOME, 'secret.txt')
open(other, 'w').close()
raises(lambda: studio.song_import(other), 'only audio files')
for method in ('song_delete', 'song_access', 'song_import_read', 'song_begin', 'set_prefs', 'songs.__class__',
               '_song_door', 'update_firmware', 'separator_install',
               'separator_remove', 'separator_cancel'):
    raises(lambda: studio._call(method, dict()), 'refused: %s' % method)
with open(bridge.state_file(client.DOOR)) as f:
    st = json.load(f)
if os.name == 'posix':
    check(os.stat(bridge.state_file(client.DOOR)).st_mode & 0o77 == 0, 'its token readable by this user only')
with open(bridge.state_file(client.DOOR), 'w') as f:
    json.dump(dict(st, token='wrong'), f)
try:
    client.connect()
    check(False, 'a wrong token is refused')
except ConnectionError:
    check(True, 'a wrong token is refused')
api.song_access(False)
try:
    studio.songs()
    check(False, 'switched off: nothing answers')
except ConnectionError:
    check(True, 'switched off: nothing answers')
api.set_prefs(dict(backing_access=True))
api._song_resume()
check(api.song_state()['access'], 'left on: open again when Studio starts')
api._close()
check(not os.path.exists(bridge.state_file(client.DOOR)), 'closed with Studio')

print('%d failed' % failed)
sys.exit(1 if failed else 0)

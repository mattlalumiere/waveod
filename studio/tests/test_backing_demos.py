"""The backing track's demo songs without a network (waveod_studio/backing/demos.py, api/backing.py): downloaded when
asked, checked, handed to the window part by part, kept as a song with named parts. The songs are small fakes.
python tests/test_backing_demos.py"""
import base64
import hashlib
import io
import os
import sys
import tempfile
import threading
import time
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HOME = tempfile.mkdtemp()                                   # no user data read or written, also when run alone
os.environ.update(HOME=HOME, USERPROFILE=HOME, APPDATA=HOME, LOCALAPPDATA=HOME)

from waveod_studio.usb import htmidi                        # noqa: E402


def no_port(*a, **k):
    raise htmidi.PortError('no MIDI ports while testing')


htmidi.list_ports, htmidi.Port = lambda: ([], []), no_port
from waveod_studio import webapp                            # noqa: E402
from waveod_studio.assistant import local as LM             # noqa: E402
from waveod_studio.backing import demos as DM               # noqa: E402
from waveod_studio.backing import library as LB             # noqa: E402

failed = 0


def check(cond, what):
    global failed
    if not cond:
        failed += 1
    print('%s %s' % ('ok  ' if cond else 'FAIL', what))


def raises(fn, what):
    try:
        fn()
    except RuntimeError:
        return check(True, what)
    check(False, what)


# ---------------------------------------------------------------- what is published
real = DM.manifest()
ids = [d['id'] for d in real['songs']]
check(len(set(ids)) == len(ids) and real['url'].startswith('https://') and '{id}' in real['url'], 'songs with ids, over https')
for d in real['songs']:
    check(len(d['sha256']) == 64 and d['size'] > 0 and 1 < len(set(d['parts'])) == len(d['parts']) <= LB.MAX_PARTS
          and set(d['parts']) <= set(LB.PART_KEYS) and d['seconds'] < LB.MAX_MINUTES * 60, 'well described: %s' % d['id'])

# ---------------------------------------------------------------- two made-up songs
PARTS = ['drums', 'organ', 'melody']


def made(seed):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for p in PARTS:
            z.writestr(p + '.mp3', ('%s %s ' % (seed, p)).encode() * 30000)
    return b.getvalue()


FILES = {'one': made('a'), 'two': made('b')}
FAKE = dict(url='https://example.invalid/{id}.zip', songs=[
    dict(id=k, name='Song ' + k, bpm=100, seconds=2, parts=PARTS, size=len(v), sha256=hashlib.sha256(v).hexdigest())
    for k, v in FILES.items()])
DM.manifest = lambda: FAKE
asked, slow = [], threading.Event()
slow.set()


class Answer(io.BytesIO):
    status = 200

    def read(self, n=-1):
        slow.wait(5)
        return super().read(min(n, 100000) if n > 0 else n)


def fake_open(url, headers=None, timeout=60):
    asked.append((url, headers))
    data = FILES[url.rsplit('/', 1)[1][:-4]]
    if headers:
        a = Answer(data[int(headers['range'][6:-1]):])
        a.status = 206
        return a
    return Answer(data)


LM._open = fake_open
api = webapp.Api()


def wait(state, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if api.song_state()['demo']['state'] == state:
            return True
        time.sleep(.01)
    return False


raises(lambda: api.song_demo_get('nothing'), 'a song that is not one of ours')
raises(lambda: api.song_demo_get('../one'), 'nor a path')
check(not asked and api.song_state()['demo'] is None, 'listing and refusing fetch nothing')
listed = api.song_demos()
check([d['id'] for d in listed] == ['one', 'two'] and not any(d['song'] for d in listed), 'listed, none added')
check(listed[0]['disk'] == 2 * 44100 * 4 * 4, 'and what it takes on disk: the parts and their sum')

api.song_demo_get('one')
check(wait('ready') and asked == [('https://example.invalid/one.zip', None)], 'downloaded from its address')
raises(lambda: api.song_demo_get('two'), 'one at a time')
raises(lambda: api.song_demo_read('two', 0), 'only the one downloaded is read')
got = [base64.b64decode(api.song_demo_read('one', n)) for n in range(3)]
check([g.split()[1] for g in got] == [b'drums', b'organ', b'melody'], 'its parts, in their order')
raises(lambda: api.song_demo_read('one', 3), 'and no more')
frames = 2 * 44100


def add(demo):
    group = dict(name='Song ' + demo, files=[dict(name=p, frames=frames) for p in PARTS], pad=True, demo=demo)
    for p in PARTS:
        api.song_begin(p, frames, group)
        for _ in range(2):
            api.song_chunk(base64.b64encode(b'\x10\x00' * frames).decode())
        done = api.song_end()
    return done['id']


raises(lambda: api.song_begin('x', frames, dict(name='x', files=[dict(name='x', frames=frames)] * 2, demo='one')),
       'a demo song with other parts than its own')
song = add('one')
api.song_demo_done('one')
view = api.song_open(song)
check([(p['key'], p['name']) for p in view['parts']] == [(p, '') for p in PARTS], 'its parts are named by what they are')
check(api.song_state()['demo']['state'] == 'done' and not os.path.exists(api._demos.file('one')), 'the download deleted')
check(api.songs()['songs'][0]['demo'] == 'one' and api.song_demos()[0]['song'] == song, 'known as added')
api.song_parts([dict(key='organ', out=True)])
check(api.song_open(song)['parts'][1]['out'] and api.song_demos()[0]['song'] == song, 'a part left out; still known')
api.song_delete([song])
check(api.song_demos()[0]['song'] == '', 'deleted: it can be downloaded again')

# ---------------------------------------------------------------- what goes wrong
slow.clear()
api.song_demo_get('two')
threading.Timer(.2, slow.set).start()
st = api.song_demo_cancel()['demo']
check(st['state'] == 'cancelled', 'cancelled: %s' % st)
raises(lambda: api.song_demo_read('two', 0), 'a cancelled song is not read')
part = api._demos.file('two') + '.part'
with open(part, 'wb') as f:
    f.write(FILES['two'][:200000])
asked.clear()
api.song_demo_get('two')
check(wait('ready') and asked[0][1] == {'range': 'bytes=200000-'}, 'taken up where it stopped')
api.song_demo_done('two', 'cannot decode')
st = api.song_state()['demo']
check((st['state'], st['error']) == ('failed', 'cannot decode'), 'what the window could not read is said')
FILES['two'] = FILES['two'][:-1] + b'?'
api.song_demo_get('two')
check(wait('failed') and api.song_state()['demo']['error'], 'a file that is not the pinned one is refused')
check(not os.path.exists(api._demos.file('two')) and not os.path.exists(part), 'and not kept')


def offline(url, headers=None, timeout=60):
    raise OSError('no network')


LM._open = offline
api.song_demo_get('two')
check(wait('failed') and 'no network' in api.song_state()['demo']['error'], 'no network: said')
usage = DM.shutil.disk_usage
DM.shutil.disk_usage = lambda p: usage(p)._replace(free=1000)
api.song_demo_get('two')
check(wait('failed') and 'MB' in api.song_state()['demo']['error'], 'a full disk: said before downloading')
DM.shutil.disk_usage = usage
check(not {m for m in dir(api) if m.startswith('song_demo')} & set(webapp.BackingOps._song_request.__globals__['OUTSIDE']),
      'other programs cannot download')
api._close()
print('%d failed' % failed)
sys.exit(1 if failed else 0)

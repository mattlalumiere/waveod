"""The separation add-on of the backing track without a network or the tool (waveod_studio/backing/setup.py): nothing
is fetched without the accepted notice, every file is checked, an interrupted one is taken up, and removing takes
only the add-on. The downloads are small fakes and nothing is run. python tests/test_backing_setup.py"""
import copy
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HOME = tempfile.mkdtemp()
os.environ.update(HOME=HOME, USERPROFILE=HOME, APPDATA=HOME, LOCALAPPDATA=HOME)

from waveod_studio import webapp                            # noqa: E402
from waveod_studio.assistant import local as LM             # noqa: E402
from waveod_studio.backing import setup as SU               # noqa: E402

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


# ---------------------------------------------------------------- what is pinned (FR-011)
print('the pinned list')
REAL = SU.manifest()
for key, entry in REAL['engines']['torch']['platforms'].items():
    with open(os.path.join(SU.HERE, 'locks', entry['lock']), encoding='utf-8') as f:
        text = f.read().replace(' \\\n', ' ')
    packages = [line for line in text.splitlines() if line and not line.startswith(('#', ' '))]
    check(packages and all('==' in line and '--hash=sha256:' in line for line in packages)
          and all(any(line.startswith(n + '==') for line in packages) for n in ('demucs', 'torch', 'numpy')),
          '%s: every package pinned with its hash' % key)
    check(len(REAL['uv']['assets'][key]['sha256']) == 64, '%s: uv too' % key)
check(all(len(m['file']['sha256']) == 64 and len(m['revision']) == 40 for m in REAL['models']), 'and the models')

# ---------------------------------------------------------------- fake downloads
tar = io.BytesIO()
with tarfile.open(fileobj=tar, mode='w:gz') as t:
    info = tarfile.TarInfo('uv-x/uv.exe' if sys.platform == 'win32' else 'uv-x/uv')
    info.size = 2
    t.addfile(info, io.BytesIO(b'uv'))
UV = tar.getvalue()
MODEL = b'weights ' * 100000
FILES = {'https://fake/uv.tar.gz': UV}


def pinned(data):
    return dict(size=len(data), sha256=hashlib.sha256(data).hexdigest())


fake = copy.deepcopy(REAL)
fake['uv']['assets'] = {k: dict(url='https://fake/uv.tar.gz', **pinned(UV)) for k in fake['uv']['assets']}
for m in fake['models']:
    m['file'].update(pinned(MODEL))
    FILES['https://huggingface.co/%s/resolve/%s/%s' % (m['repo'], m['revision'], m['file']['name'])] = MODEL
SU.manifest = lambda: fake
SU.computer = lambda: 'darwin-arm64'
SU._macos = lambda: 27

asked = []


class Reply(io.BytesIO):
    status = 200


def fake_open(url, headers=None, timeout=60):
    asked.append((url, dict(headers or {})))
    if url not in FILES:
        raise urllib.error.URLError('no such file')
    data = FILES[url]
    start = int(headers['range'][6:-1]) if headers and 'range' in headers else 0
    r = Reply(data[start:])
    r.status = 206 if start else 200
    return r


LM._open = fake_open
ran = []


def fake_run(self, args, cancelled):
    ran.append([os.path.basename(args[0])] + args[1:3])
    if args[1] == 'venv':
        os.makedirs(os.path.dirname(self.python()), exist_ok=True)
        open(self.python(), 'w').close()


SU.Addon._run = fake_run

api = webapp.Api()
addon = api._addon


def install(model, accept):
    api.separator_install(model, accept)
    api._setup_thread.join(20)
    return api.separator_info()


def model(info, i):
    return next(m for m in info['models'] if m['id'] == i)


# ---------------------------------------------------------------- nothing without the notice (FR-010)
print('accepting')
info = api.separator_info()
m = model(info, 'htdemucs_6s')
check(info['reason'] == '' and not info['runtime'] and not info['present'] and info['terms'].startswith('https://'),
      'absent: what it would take and whose terms')
check(m['download'] > m['size'] and m['disk'] > m['size'] and m['publisher'].startswith('https://huggingface.co/')
      and m['accept'] == 'htdemucs_6s@' + m['revision'], 'source, size, disk and what to accept')
for wrong in ('', None, True, 'htdemucs_6s', model(info, 'htdemucs')['accept']):
    raises(lambda: api.separator_install('htdemucs_6s', wrong), 'refused: %r' % (wrong,))
raises(lambda: api.separator_install('other', 'other@1'), 'a model that is not on the list')
check(not asked and not ran and not os.path.exists(addon.root), 'nothing was fetched, run or written')

SU._macos = lambda: 12
check(api.separator_info()['reason'] == 'macos', 'an older macOS is said')
raises(lambda: api.separator_install('htdemucs_6s', m['accept']), 'and refused')
SU._macos = lambda: 27
SU.computer = lambda: None
check(api.separator_info()['reason'] == 'platform', 'a computer it does not run on')
raises(lambda: api.separator_install('htdemucs_6s', m['accept']), 'and refused too')
SU.computer = lambda: 'darwin-arm64'
check(not asked, 'still nothing fetched')

# ---------------------------------------------------------------- checked, resumed (FR-011)
print('downloading')
good = FILES['https://fake/uv.tar.gz']
FILES['https://fake/uv.tar.gz'] = good[:-1] + bytes([good[-1] ^ 1])
info = install('htdemucs_6s', m['accept'])
check(info['job']['state'] == 'failed' and info['job']['error'] and not info['runtime'] and not ran,
      'a wrong checksum: not used')
check(api.prefs().get('backing_accepted') == {'htdemucs_6s': m['revision']}, 'the accepted notice is kept')
FILES['https://fake/uv.tar.gz'] = good
url = next(u for u in FILES if '5c90dfd2' in u)
asked.clear()


def cut_model(u, headers=None, timeout=60):
    r = fake_open(u, headers, timeout)
    if u == url:
        data = r.getvalue()
        r = Reply(data[:len(data) // 2])
    return r


LM._open = cut_model
info = install('htdemucs_6s', m['accept'])
part = addon.model_file('htdemucs_6s') + '.part'
check(info['job']['state'] == 'failed' and info['runtime'] and os.path.getsize(part) == len(MODEL) // 2
      and not model(info, 'htdemucs_6s')['installed'], 'cut short: not installed, what came is kept')
check([r[1:] for r in ran[:2]] == [['python', 'install'], ['venv', '--python']] and ran[2][1:] == ['pip', 'sync'],
      'Python, its environment, the locked packages')
LM._open = fake_open
asked.clear()
ran.clear()
info = install('htdemucs_6s', m['accept'])
check(info['job']['state'] == 'done' and model(info, 'htdemucs_6s')['installed'] and addon.installed() ==
      ['htdemucs_6s'], 'installed')
check(asked == [(url, {'range': 'bytes=%d-' % (len(MODEL) // 2)})] and not ran, 'only the rest was asked for')
check(model(info, 'htdemucs')['download'] == model(info, 'htdemucs')['size'], 'another model: only its file')
with open(addon.model_file('htdemucs'), 'wb') as f:
    f.write(b'x' * len(MODEL))
info = install('htdemucs', model(info, 'htdemucs')['accept'])
with open(addon.model_file('htdemucs'), 'rb') as f:
    check(f.read() == MODEL, 'a file of the right size and wrong content is fetched again')
check(addon.installed() == ['htdemucs_6s', 'htdemucs'], 'both models')
lock = addon._lock_id
addon._lock_id = lambda: 'another'
check(not addon.runtime() and addon.installed() == [], 'a new version of the list: to be installed again')
addon._lock_id = lock

# ---------------------------------------------------------------- removing (FR-009)
print('removing')
song = os.path.join(api._songs.folder, 'a' * 16)
os.makedirs(song)
open(os.path.join(song, 'original.wav'), 'w').close()
info = api.separator_remove()
check(not os.path.exists(addon.root) and not info['runtime'] and info['job'] is None, 'only the add-on is gone')
check(os.path.isfile(os.path.join(song, 'original.wav')), 'the songs stay')
api._close()

print('%d failed' % failed)
sys.exit(1 if failed else 0)

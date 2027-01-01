"""The separation add-on of the backing track (FR-009 to FR-012): what this computer can take, and installing,
checking and removing it. Everything lives in backing/addon/ in Studio's data folder and everything downloaded is
pinned in separate.json and locks/ (tools/gen_separator.py). Nothing is fetched unless the person accepted the model
and revision the screen showed.

    addon/uv/             the program that installs the rest
    addon/python/         its own Python
    addon/<engine>/       that engine's packages (today: torch)
    addon/models/         the model files, as published
    addon/installed.json  which lock is installed

An engine is an entry of separate.json with a lock per computer and a way for worker.py to run it, so another one
(for Apple silicon, say: research R9) is added without touching the rest."""
import contextlib
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time

from waveod_studio.assistant import local as LM

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = 'torch'
STEPS = ('uv', 'python', 'packages', 'model', 'check')
MARGIN = 800_000_000            # bytes free beyond what stays: the packages while they are installed
INDEX = 'https://pypi.org/simple'


class SetupError(RuntimeError):
    """code (py.backing_setup_<code> in the person's language) and a detail"""
    def __init__(self, code, detail=''):
        super().__init__(code, detail)
        self.code, self.detail = code, detail


def manifest():
    with open(os.path.join(HERE, 'separate.json'), encoding='utf-8') as f:
        return json.load(f)


def computer():
    """'darwin-arm64', 'darwin-x64', 'win32-x64' or None"""
    machine = platform.machine().lower()
    if sys.platform == 'darwin':
        return 'darwin-arm64' if machine == 'arm64' else 'darwin-x64' if machine == 'x86_64' else None
    if sys.platform == 'win32' and machine in ('amd64', 'x86_64'):
        return 'win32-x64'
    return None


def _macos():
    try:
        return int(platform.mac_ver()[0].split('.')[0])
    except ValueError:
        return 0


class Runtime:
    """a Python of its own with the pinned packages of one engine, in a folder of its own. Both add-ons are one: the
    splitting tool (Addon) and the band (band_setup.py)"""
    check = ''                      # what has to run in it once installed

    def __init__(self, root, engine):
        self.root, self.engine = root, engine

    @staticmethod
    def data():
        """what is pinned: uv, python and engines, as in separate.json"""
        raise NotImplementedError

    def path(self, *names):
        return os.path.join(self.root, *names)

    # ------------------------------------------------------------------ what is there
    def target(self):
        """(computer, its entry of the engine) or (None, None)"""
        key = computer()
        entry = self.data()['engines'][self.engine]['platforms'].get(key) if key else None
        return (key, entry) if entry else (None, None)

    def unsupported(self):
        """'' when the add-on runs here, else 'platform' or 'macos'"""
        key, entry = self.target()
        if not entry:
            return 'platform'
        if key.startswith('darwin') and _macos() < entry['min_macos']:
            return 'macos'
        return ''

    def python(self):
        venv = self.path(self.engine, 'venv')
        return os.path.join(venv, 'Scripts', 'python.exe') if sys.platform == 'win32' \
            else os.path.join(venv, 'bin', 'python')

    def _lock(self):
        _, entry = self.target()
        return os.path.join(HERE, 'locks', entry['lock'])

    def _lock_id(self):
        with open(self._lock(), 'rb') as f:
            return hashlib.sha256(f.read().replace(b'\r\n', b'\n')).hexdigest()

    def runtime(self):
        """the packages of this version of Studio are installed and were checked"""
        if self.unsupported():
            return False
        try:
            with open(self.path('installed.json'), encoding='utf-8') as f:
                done = json.load(f)
            return done[self.engine] == self._lock_id() and os.path.isfile(self.python())
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def free(self):
        """bytes free on the disk that holds the add-on, or will"""
        at = self.root
        while not os.path.isdir(at) and os.path.dirname(at) != at:
            at = os.path.dirname(at)
        return shutil.disk_usage(at).free

    @contextlib.contextmanager
    def _told(self):
        """what goes wrong while installing, as a SetupError"""
        try:
            yield
        except LM.Cancelled:
            raise
        except LM.LocalError as e:                  # from the shared download code
            raise SetupError(e.code if e.code in ('download', 'checksum') else 'install', e.detail) from None
        except OSError as e:
            raise SetupError('install', str(e)[:300]) from None

    # ------------------------------------------------------------------ installing
    def _fetch(self, url, path, f, progress, cancelled):
        done = [0]

        def count(n):
            done[0] += n
            progress(done[0], f['size'])
        if os.path.isfile(path) and os.path.getsize(path) == f['size'] and _sha256(path) != f['sha256']:
            os.remove(path)                         # the right length and the wrong content: fetch it again
        LM.fetch(url, path, f, count, cancelled)

    def _install_runtime(self, step, progress, cancelled):
        key, entry = self.target()
        data = self.data()
        step('uv')
        asset = data['uv']['assets'][key]
        archive = self.path('downloads', 'uv.zip' if asset['url'].endswith('.zip') else 'uv.tar.gz')
        self._fetch(asset['url'], archive, asset, progress, cancelled)
        shutil.rmtree(self.path('uv'), ignore_errors=True)
        LM._unpack(archive, self.path('uv'))
        uv = self._uv()
        venv = self.path(self.engine, 'venv')
        shutil.rmtree(self.path(self.engine), ignore_errors=True)
        step('python')
        progress(0, 0)
        self._run([uv, 'python', 'install', '--no-bin', data['python']], cancelled)
        self._run([uv, 'venv', '--python', data['python'], venv], cancelled)
        step('packages')
        progress(0, 0)                              # uv says nothing we could count
        self._run([uv, 'pip', 'sync', '--python', self.python(), '--require-hashes', '--only-binary', ':all:',
                   '--default-index', INDEX, self._lock()], cancelled)
        step('check')
        self._run([self.python(), '-I', '-c', self.check], cancelled)
        with open(self.path('installed.json'), 'w', encoding='utf-8') as f:
            json.dump({self.engine: self._lock_id()}, f)
        for name in ('cache', 'downloads'):         # only needed while installing
            shutil.rmtree(self.path(name), ignore_errors=True)

    def _uv(self):
        name = 'uv.exe' if sys.platform == 'win32' else 'uv'
        for base, _dirs, files in os.walk(self.path('uv')):
            if name in files:
                return os.path.join(base, name)
        raise SetupError('install', 'uv')

    def _env(self):
        """uv kept to the add-on's folder, whatever the person's own settings for it are"""
        env = {k: v for k, v in os.environ.items() if not k.startswith(('UV_', 'PIP_', 'PYTHON'))}
        env.update(UV_NO_CONFIG='1', UV_CACHE_DIR=self.path('cache'), UV_PYTHON_INSTALL_DIR=self.path('python'),
                   UV_PYTHON_PREFERENCE='only-managed', UV_PYTHON_INSTALL_BIN='0', UV_PYTHON_INSTALL_REGISTRY='0')
        return env

    def _run(self, args, cancelled):
        log = self.path('install.log')
        with open(log, 'ab') as out:
            p = subprocess.Popen(args, stdout=out, stderr=subprocess.STDOUT, env=self._env(), cwd=self.root,
                                 creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                while p.poll() is None:
                    if cancelled():
                        raise LM.Cancelled()
                    time.sleep(0.2)
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
        if p.returncode:
            raise SetupError('install', LM._tail(log))

    # ------------------------------------------------------------------ removing
    def remove(self):
        """only the add-on's folder, never what a link in it points at"""
        if os.path.islink(self.root):
            os.remove(self.root)
        elif os.path.isdir(self.root):
            shutil.rmtree(self.root)


class Addon(Runtime):
    """the splitting tool: the runtime and the models"""
    check = 'import torch, demucs.apply, demucs.hf'

    def __init__(self, root, engine=ENGINE):
        super().__init__(root, engine)

    @staticmethod
    def data():
        return manifest()

    def model(self, model_id):
        for m in manifest()['models']:
            if m['id'] == model_id:
                return m
        raise SetupError('model', str(model_id)[:40])

    def model_file(self, model_id):
        return self.path('models', self.model(model_id)['file']['name'])

    def installed(self):
        """the ids of the models that can split now, the preferred first"""
        if not self.runtime():
            return []
        return [m['id'] for m in manifest()['models']
                if os.path.isfile(self.model_file(m['id']))
                and os.path.getsize(self.model_file(m['id'])) == m['file']['size']]

    @staticmethod
    def accept_token(m):
        """what an install must be given: the model and revision whose terms were shown"""
        return '%s@%s' % (m['id'], m['revision'])

    def info(self):
        key, entry = self.target()
        have, runtime = self.installed(), self.runtime()
        models = []
        for m in manifest()['models']:
            download = m['file']['size'] + (0 if runtime or not entry else entry['download'])
            disk = m['file']['size'] + (0 if runtime or not entry else entry['disk'])
            models.append(dict(id=m['id'], parts=m['parts'], size=m['file']['size'], revision=m['revision'],
                               publisher='https://huggingface.co/' + m['repo'], download=download, disk=disk,
                               accept=self.accept_token(m), installed=m['id'] in have))
        return dict(reason=self.unsupported(), engine=manifest()['engines'][self.engine]['name'], runtime=runtime,
                    present=os.path.isdir(self.root), free=self.free(),
                    min_macos=entry['min_macos'] if entry else 0, terms=manifest()['notice'], models=models)

    def install(self, model_id, accept, step, progress, cancelled):
        """the runtime when it is missing, then the model's file. step(name), progress(done, total) (0: unknown)"""
        m = self.model(model_id)
        if accept != self.accept_token(m):
            raise SetupError('accept')
        reason = self.unsupported()
        if reason:
            raise SetupError(reason)
        os.makedirs(self.root, exist_ok=True)
        need = m['file']['size'] if self.runtime() else m['file']['size'] + self.target()[1]['disk'] + MARGIN
        if shutil.disk_usage(self.root).free < need:
            raise SetupError('disk', '%.1f GB' % (need / 1e9))
        with self._told():
            if not self.runtime():
                self._install_runtime(step, progress, cancelled)
            step('model')
            self._fetch('https://huggingface.co/%s/resolve/%s/%s' % (m['repo'], m['revision'], m['file']['name']),
                        self.model_file(model_id), m['file'], progress, cancelled)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()

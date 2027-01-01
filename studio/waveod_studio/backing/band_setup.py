"""The band add-on (FR-014): the Python that plays songs and the instrument samples, pinned in band.json and locks/
(tools/gen_band.py). It lives in backing/band/ in Studio's data folder and is fetched only when the person asks.

    band/uv/ band/python/ band/band/    as in setup.py
    band/instruments-<version>/         the recordings and index.json, moved in when whole
"""
import json
import os
import shutil

from waveod_studio.assistant import local as LM
from waveod_studio.backing import setup as SU

STEPS = ('uv', 'python', 'packages', 'check', 'instruments')
WORKER = os.path.join(SU.HERE, 'band', 'worker.py')


def manifest():
    with open(os.path.join(SU.HERE, 'band.json'), encoding='utf-8') as f:
        return json.load(f)


class Band(SU.Runtime):
    check = 'import numpy, scipy.signal, scipy.ndimage, soundfile'

    def __init__(self, root):
        super().__init__(root, 'band')

    @staticmethod
    def data():
        return manifest()

    def instruments(self):
        return self.path('instruments-%d' % self.data()['instruments']['version'])

    def installed(self):
        return self.runtime() and os.path.isfile(os.path.join(self.instruments(), 'index.json'))

    def accept_token(self):
        """what an install must be given: the set whose size, source and credits were shown"""
        i = self.data()['instruments']
        return 'band-%d@%s' % (i['version'], i['sha256'][:12])

    def info(self):
        data, (_, entry) = self.data(), self.target()
        have, runtime, i = self.installed(), self.runtime(), data['instruments']
        left = runtime or not entry
        return dict(reason=self.unsupported(), min_macos=entry['min_macos'] if entry else 0, installed=have,
                    present=os.path.isdir(self.root), free=self.free(), source=i['url'],
                    download=0 if have else i['size'] + (0 if left else entry['download']),
                    disk=i['disk'] + (entry['disk'] if entry else 0), accept=self.accept_token(),
                    credits=data['credits'])

    def install(self, accept, step, progress, cancelled):
        """the runtime when it is missing, then the instruments. step(name), progress(done, total) (0: unknown)"""
        if accept != self.accept_token():
            raise SU.SetupError('accept')
        reason = self.unsupported()
        if reason:
            raise SU.SetupError(reason)
        i = self.data()['instruments']
        os.makedirs(self.root, exist_ok=True)
        need = i['size'] + i['disk'] + (0 if self.runtime() else self.target()[1]['disk']) + SU.MARGIN
        if self.free() < need:
            raise SU.SetupError('disk', '%.1f GB' % (need / 1e9))
        with self._told():
            if not self.runtime():
                self._install_runtime(step, progress, cancelled)
            step('instruments')
            if not self.installed():
                self._install_instruments(i, progress, cancelled)

    def _install_instruments(self, i, progress, cancelled):
        archive, new = self.path('instruments.zip'), self.path('instruments.new')
        self._fetch(i['url'], archive, i, progress, cancelled)
        shutil.rmtree(new, ignore_errors=True)
        LM._unpack(archive, new)
        for name in os.listdir(self.root):              # those of an earlier version
            if name.startswith('instruments-'):
                shutil.rmtree(self.path(name))
        os.rename(new, self.instruments())
        os.remove(archive)

    def command(self, plan, out):
        return [self.python(), '-I', WORKER, plan, self.instruments(), out]

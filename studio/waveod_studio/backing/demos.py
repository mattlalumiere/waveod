"""The demo songs: made for waveod, each with its parts, fetched one at a time when the person asks. demos.json pins
them (address, size, sha256). A song is a .zip of one .mp3 per part; the page decodes them, as any file it opens
(api/backing.py), and the .zip is deleted afterwards."""
import json
import os
import shutil
import zipfile

from waveod_studio.assistant import local as LM

HERE = os.path.dirname(os.path.abspath(__file__))
SPARE = 200 << 20                       # bytes kept free beyond the song


class DemoError(RuntimeError):
    """code (py.backing_demo_<code> in the person's language) and a detail"""
    def __init__(self, code, detail=''):
        super().__init__(code, detail)
        self.code, self.detail = code, detail


def manifest():
    with open(os.path.join(HERE, 'demos.json'), encoding='utf-8') as f:
        return json.load(f)


def find(demo_id):
    for d in manifest()['songs']:
        if d['id'] == demo_id:
            return d
    raise DemoError('none')


def disk(d):
    """bytes the song takes once added: every part and their sum, 16-bit stereo"""
    return d['seconds'] * 44100 * 4 * (len(d['parts']) + 1)


class Demos:
    def __init__(self, root):
        self.root = root

    def file(self, demo_id):
        return os.path.join(self.root, find(demo_id)['id'] + '.zip')

    def fetch(self, demo_id, progress, cancelled):
        """the song's .zip, checked; progress(done, total). LM.Cancelled when given up: what came stays for the next
        try"""
        d = find(demo_id)
        done = [0]

        def count(n):
            done[0] += n
            progress(done[0], d['size'])
        try:
            os.makedirs(self.root, exist_ok=True)
            if shutil.disk_usage(self.root).free < d['size'] + disk(d) + SPARE:
                raise DemoError('disk', '%d MB' % ((d['size'] + disk(d) + SPARE) >> 20))
            path = self.file(demo_id)
            if os.path.isfile(path):                # left by a Studio that closed before the page read it
                os.remove(path)
            LM.fetch(manifest()['url'].format(id=d['id']), path, d, count, cancelled)
        except LM.Cancelled:                        # a LocalError too
            raise
        except LM.LocalError as e:
            raise DemoError(e.code if e.code in ('download', 'checksum') else 'download', e.detail) from None
        except OSError as e:
            raise DemoError('download', str(e)[:200]) from None

    def part(self, demo_id, n):
        """the .mp3 of the song's part `n`"""
        with zipfile.ZipFile(self.file(demo_id)) as z:
            return z.read(find(demo_id)['parts'][n] + '.mp3')

    def drop(self, demo_id):
        try:
            os.remove(self.file(demo_id))
        except OSError:
            pass

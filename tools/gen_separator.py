#!/usr/bin/env python3
"""What the backing track's separation add-on may download, pinned: studio/waveod_studio/backing/separate.json (uv,
Python, the model files) and one lock of packages with their hashes per engine and computer in backing/locks/.
Reads GitHub, Hugging Face and PyPI, and runs `uv` (which must be installed) to resolve; no package is downloaded.
Run it to move to newer releases, then review the diff and try a split.  python tools/gen_separator.py"""
import json
import os
import subprocess
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'studio', 'waveod_studio', 'backing')
UV_VERSION = '0.14.0'
UV = {'darwin-arm64': 'uv-aarch64-apple-darwin.tar.gz', 'darwin-x64': 'uv-x86_64-apple-darwin.tar.gz',
      'win32-x64': 'uv-x86_64-pc-windows-msvc.zip'}
PYTHON = '3.12.16'
BEFORE = '2026-12-29T00:00:00Z'          # nothing published later is resolved: move it to move the packages
TARGETS = {'darwin-arm64': 'aarch64-apple-darwin', 'darwin-x64': 'x86_64-apple-darwin',
           'win32-x64': 'x86_64-pc-windows-msvc'}
# engine -> computer -> (requirements, overrides, oldest macOS, disk taken once installed, without the models)
ENGINES = {
    'torch': dict(name='PyTorch', platforms={
        'darwin-arm64': (['demucs==4.1.0', 'torch==2.16.0', 'numpy==2.6.0'], [], 14, 800e6),
        # demucs declares sphn, which has no Intel macOS wheel and which splitting never imports (research R2)
        'darwin-x64': (['demucs==4.1.0', 'torch==2.2.2', 'numpy==1.26.4'], ["sphn ; sys_platform == 'never'"], 11,
                       1000e6),
        'win32-x64': (['demucs==4.1.0', 'torch==2.16.0', 'numpy==2.6.0'], [], 0, 1000e6),
    }),
}
# id, parts in the order they are listed, repository, revision, file
MODELS = [
    ('htdemucs_6s', ['vocals', 'drums', 'bass', 'guitar', 'piano', 'other'], 'adefossez/HTDemucs-6s',
     '3c5ee475be622df764938de97e4281a7b07ffa58', '5c90dfd2.safetensors'),
    ('htdemucs', ['vocals', 'drums', 'bass', 'other'], 'adefossez/HTDemucs',
     'cbc8a9b1a87023b7fd74e7b3412e6321c0eab003', '955717e8.safetensors'),
]
NOTICE_URL = 'https://github.com/adefossez/demucs#license'


def get(url):
    req = urllib.request.Request(url, headers={'user-agent': 'waveod-studio-build'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def uv_assets():
    d = get('https://api.github.com/repos/astral-sh/uv/releases/tags/' + UV_VERSION)
    out = {}
    for key, name in UV.items():
        a = next(a for a in d['assets'] if a['name'] == name)
        out[key] = dict(url=a['browser_download_url'], size=a['size'], sha256=a['digest'].split(':')[1])
    return out


def model(id_, parts, repo, revision, name):
    d = get('https://huggingface.co/api/models/%s/revision/%s?blobs=true' % (repo, revision))
    f = next(f for f in d['siblings'] if f['rfilename'] == name)
    assert d['sha'] == revision and not d.get('gated'), repo
    return dict(id=id_, parts=parts, repo=repo, revision=revision,
                file=dict(name=name, size=f['size'], sha256=f['lfs']['sha256']))


def lock(platform, requirements, overrides, macos):
    """the requirements file of that computer, every package with its hashes"""
    with tempfile.TemporaryDirectory() as tmp:
        for name, lines in (('in', requirements), ('over', overrides)):
            with open(os.path.join(tmp, name), 'w', encoding='utf-8') as f:
                f.write(''.join(line + '\n' for line in lines))
        env = dict(os.environ, UV_NO_CONFIG='1')
        if macos:
            env['MACOSX_DEPLOYMENT_TARGET'] = '%d.0' % macos
        r = subprocess.run(['uv', 'pip', 'compile', os.path.join(tmp, 'in'), '--overrides', os.path.join(tmp, 'over'),
                            '--python-version', PYTHON, '--python-platform', TARGETS[platform], '--generate-hashes',
                            '--only-binary', ':all:', '--exclude-newer', BEFORE, '--no-header', '--no-annotate',
                            '--default-index', 'https://pypi.org/simple'],
                           env=env, capture_output=True, text=True, check=True)
    return r.stdout


def wheel_size(name, version, platform):
    """bytes of the wheel of name==version this computer takes"""
    files = get('https://pypi.org/pypi/%s/%s/json' % (name, version))['urls']
    system = dict([('darwin-arm64', ('macosx', 'arm64')), ('darwin-x64', ('macosx', 'x86_64')),
                   ('win32-x64', ('win', 'amd64'))])[platform]
    best = []
    for f in files:
        n = f['filename']
        if not n.endswith('.whl'):
            continue
        python, abi, tag = n[:-4].split('-')[-3:]
        if not ('cp312' in python or 'py3' in python or (abi == 'abi3' and python.startswith('cp') and int(python[3:]) <= 12)):
            continue
        if tag == 'any' or (system[0] in tag and (system[1] in tag or 'universal2' in tag)):
            best.append(f['size'])
    assert best, (name, version, platform)
    return min(best)


def main():
    assets = uv_assets()
    os.makedirs(os.path.join(OUT, 'locks'), exist_ok=True)
    engines = {}
    for engine, e in ENGINES.items():
        platforms = {}
        for platform, (requirements, overrides, macos, disk) in e['platforms'].items():
            text = lock(platform, requirements, overrides, macos)
            name = '%s-%s.txt' % (engine, platform)
            with open(os.path.join(OUT, 'locks', name), 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
            wheels = sum(wheel_size(*line.split(' ')[0].split('=='), platform)
                         for line in text.splitlines() if line[:1].isalnum())
            download = assets[platform]['size'] + 20_000_000 + wheels      # 20 MB: the Python uv fetches
            platforms[platform] = dict(lock=name, min_macos=macos, download=int(download), disk=int(disk))
            print(engine, platform, 'download %d MB' % (download / 1e6))
        engines[engine] = dict(name=e['name'], platforms=platforms)
    data = dict(uv=dict(version=UV_VERSION, assets=assets), python=PYTHON, notice=NOTICE_URL, engines=engines,
                models=[model(*m) for m in MODELS])
    with open(os.path.join(OUT, 'separate.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    main()

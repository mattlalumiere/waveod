#!/usr/bin/env python3
"""The song maker's instruments and what its add-on may download (specs/013-song-maker, research R4 and R5):

    uv run --with numpy --with scipy --with soundfile python tools/gen_band.py samples CACHE OUT
    python tools/gen_band.py lock ZIP

`samples` reads the published sample sets at the commits below (into CACHE, each file checked against its git hash),
keeps what the band plays, trims it, measures each note's level and tuning, and writes OUT/ and OUT.zip. `lock` pins
that file, uv, Python and the packages in studio/waveod_studio/backing/band.json and locks/ (it needs `uv`; nothing is
installed). Publish the .zip at the address in band.json, then review the diff and make a song."""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from concurrent import futures

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = 1
URL = 'https://github.com/mattlalumiere/waveod/releases/download/band-%d/waveod-band-%d.zip' % (VERSION, VERSION)
SR = 44100
QUIET = -60                             # dB under a sample's peak: what comes after is cut

DRUMS, GUITARS = 'sfzinstruments/karoryfer.big-rusty-drums', 'sfzinstruments/karoryfer.black-and-green-guitars'
ACOUSTIC, BASS = 'sfzinstruments/karoryfer.shinyguitar', 'sfzinstruments/karoryfer.pastabass'
UPRIGHT, PIANO = 'sfzinstruments/karoryfer.meatbass', 'sfzinstruments/SalamanderGrandPiano'
HAND, STRINGS = 'sgossner/VCSL', 'sgossner/VSCO-2-CE'
SOURCES = {                             # repository: (commit, title, author, licence)
    DRUMS: ('f07ce00df34a46b6b08375be56fe116cf15782bc', 'Big Rusty Drums', 'Karoryfer Samples', 'CC0 1.0'),
    GUITARS: ('b3b3249d37dc977a1a297bd2dc053e6d9b6b805c', 'Black And Green Guitars', 'Karoryfer Samples', 'CC0 1.0'),
    ACOUSTIC: ('57243cca85277dbcc120ce17c6178032f93c80f3', 'Shinyguitar', 'Karoryfer Samples', 'CC0 1.0'),
    BASS: ('90135cd026db5d4fa0fe538240b4203f085f5244', 'Pastabass', 'Karoryfer Samples', 'CC0 1.0'),
    UPRIGHT: ('ac9e859564bda286ab5ec672d00ff1aa2fef2895', 'Meatbass', 'Karoryfer Samples', 'CC0 1.0'),
    PIANO: ('3382bf9496bba2486f5ab0de55a264d1dfc38404', 'Salamander Grand Piano V3', 'Alexander Holm', 'CC BY 3.0'),
    HAND: ('7f9e4b50cf48d03092cbcb8091c77bc67cd81409', 'Versilian Community Sample Library', 'Versilian Studios',
           'CC0 1.0'),
    STRINGS: ('52ceb8232052f43e60090dbdccc6eff7d0252ac2', 'VSCO 2 Community Edition', 'Versilian Studios', 'CC0 1.0'),
}
SOFT = ['p', 'mf', 'f']
TWANG = r'twang_(?P<n>[a-g]b?\d)_(?P<v>p|mf|f)_rr'
STACCATO = r'staccato_(?P<n>[a-g]b?\d)_rr'
PLAIN = r'^(?P<n>[a-g]b?\d)_vl(?P<v>%s)_rr'
BOWED = r'_(?P<n>[A-G]#?\d)_v(?P<v>\d)'
# kind: repository, folder, file name, semitones to the sounding note, seconds kept, takes, lowest and highest note,
# semitones between the notes kept, mono, tuned and levelled by measuring, how much its notes are evened out
NOTES = dict(
    green=(GUITARS, 'Samples/green/ord', TWANG, -12, 5, 2, 38, 84, 2, True, True, .6),
    black=(GUITARS, 'Samples/black/ord', TWANG, -12, 5, 2, 38, 84, 2, True, True, .6),
    greenm=(GUITARS, 'Samples/green/stac', STACCATO, -12, .8, 2, 38, 72, 2, True, True, .6),
    blackm=(GUITARS, 'Samples/black/stac', STACCATO, -12, .8, 2, 38, 72, 2, True, True, .6),
    ac=(ACOUSTIC, 'Samples/acoustic', PLAIN % r'\d', 0, 5, 2, 38, 84, 2, True, True, .6),
    bass=(BASS, 'samples/fetuccine', PLAIN % '[123]', -12, 4, 2, 23, 60, 2, True, True, .6),
    up=(UPRIGHT, 'Samples/pizz', PLAIN % r'\d', 0, 3, 2, 23, 60, 2, True, True, .6),
    piano=(PIANO, 'Samples', r'^(?P<n>[A-G]#?\d)v(?P<v>3|6|9|12|15)\.', 0, 7, 1, 27, 100, 1, False, False, 0),
    vln=(STRINGS, 'Strings/Violin Section/susVib', BOWED, 12, 4.8, 1, 0, 127, 1, False, True, .6),
    vla=(STRINGS, 'Strings/Viola Section/susvib', BOWED, 12, 4.8, 1, 0, 127, 1, False, True, .6),
    vc=(STRINGS, 'Strings/Cello Section/susvib', BOWED, 12, 4.8, 1, 0, 127, 1, False, True, .6),
)
KIT = {                                 # recording: (microphones, seconds kept, takes)
    'kick_24/kick': (('kick', 'oh', 'sn'), 1.6, 3), 'snare_14/center': (('top', 'btm', 'oh'), 1.6, 3),
    'snare_14/rimshot': (('top', 'btm', 'oh'), 1.6, 2), 'snare_14/sidestick': (('top', 'btm', 'oh'), 1.6, 2),
    'snare_14/brush': (('top', 'btm', 'oh'), 1.6, 2), 'hihat_14/tc_s': (('cl', 'oh'), 1.6, 3),
    'hihat_14/lc_s': (('cl', 'oh'), 1.6, 2), 'hihat_14/qo_s': (('cl', 'oh'), 1.6, 2),
    'hihat_14/chik': (('cl', 'oh'), 1.6, 2), 'tom_14/center': (('cl', 'oh'), 1.6, 2),
    'tom_15/center': (('cl', 'oh'), 1.6, 2), 'tom_18/center': (('cl', 'oh'), 1.6, 2),
    'crash_17/cr': (('cl', 'oh'), 5, 2), 'crash_sizzle_17/cr': (('cl', 'oh'), 5, 2),
    'ride_22/rd': (('cl', 'oh'), 3.5, 2), 'ride_22/bl': (('cl', 'oh'), 3.5, 2)}
STRENGTHS = 6                           # of each drum
IDIO, MEMB = 'Idiophones/Struck Idiophones/', 'Membranophones/Struck Membranophones/'
PERCUSSION = dict(
    quinto=(MEMB + 'Conga', r'^Quinto_HitN_v(?P<v>\d)'), quinto_slap=(MEMB + 'Conga', r'^Quinto_HitFM1_v(?P<v>\d)'),
    conga=(MEMB + 'Conga', r'^Conga_HitN_v(?P<v>\d)'), conga_mute=(MEMB + 'Conga', r'^Conga_HitFM_v(?P<v>\d)'),
    tumba=(MEMB + 'Conga', r'^Tumba_HitN_v(?P<v>\d)'), claves=(IDIO + 'Claves', r'^Claves1_Hit_v(?P<v>\d)'),
    guiro_slow=(IDIO + 'Guiro', r'^Guiro_Slow'), guiro=(IDIO + 'Guiro', r'^Guiro_Hit'),
    cowbell=(IDIO + 'Cowbells', r'^Cowbell1_Normal_v(?P<v>\d)'),
    shaker_down=(IDIO + 'Shaker, Small', r'^Mid_ShakerHighFaster_Down'),
    shaker_up=(IDIO + 'Shaker, Small', r'^Mid_ShakerHighFaster_Up'),
    soft_down=(IDIO + 'Shaker, Small', r'^Mid_ShakerLowFaster_Down'),
    soft_up=(IDIO + 'Shaker, Small', r'^Mid_ShakerLowFaster_Up'),
    tambourine=(IDIO + 'Tambourine 1', r'^Tamb1_Hit_v(?P<v>\d)'),
    bells=(IDIO + 'Sleigh Bells', r'^Sleighbells_Hit'), bells_soft=(IDIO + 'Sleigh Bells', r'^sleighbell2_hit_2'))
NAMES = {n: i for i, n in enumerate(['c', 'db', 'd', 'eb', 'e', 'f', 'gb', 'g', 'ab', 'a', 'bb', 'b'])}
NAMES.update({'c#': 1, 'd#': 3, 'f#': 6, 'g#': 8, 'a#': 10})


def get(url):
    req = urllib.request.Request(url, headers={'user-agent': 'waveod-studio-build'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


# ------------------------------------------------------------------ the published files
def listing(repo, cache):
    """{path: git hash} of the repository at its commit"""
    path = os.path.join(cache, repo.split('/')[1] + '.json')
    if not os.path.isfile(path):
        d = json.loads(get('https://api.github.com/repos/%s/git/trees/%s?recursive=1' % (repo, SOURCES[repo][0])))
        assert not d['truncated'], repo
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({x['path']: x['sha'] for x in d['tree'] if x['type'] == 'blob'}, f)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def fetch(job):
    """the file, from the cache or the network, and what its git hash says about it"""
    repo, path, sha, cache = job
    at = os.path.join(cache, repo.split('/')[1], *path.split('/'))
    for again in (False, True):
        if again or not os.path.isfile(at):
            data = get('https://raw.githubusercontent.com/%s/%s/%s' % (repo, SOURCES[repo][0], urllib.parse.quote(path)))
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, 'wb') as f:
                f.write(data)
        with open(at, 'rb') as f:
            data = f.read()
        if hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest() == sha:
            return at
    raise SystemExit('not the published file: %s %s' % (repo, path))


def midi(name):
    m = re.fullmatch(r'([a-g][b#]?)(-?\d)', name.lower())
    return NAMES[m[1]] + 12 * (int(m[2]) + 1)


def spread(items, n):
    """n of them, evenly, with the first and the last"""
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)] if len(items) > n else items


def chosen(trees):
    """[(out name, repository, path, treatment)] and the index that names them"""
    jobs, index = [], dict(version=VERSION, notes={}, drums={}, hand={}, gain={})

    def files(repo, folder):
        return sorted(p for p in trees[repo] if os.path.dirname(p) == folder and p.endswith(('.wav', '.flac')))
    for kind, (repo, folder, rx, shift, secs, takes, lo, hi, step, mono, measure, even) in NOTES.items():
        found = {}
        for p in files(repo, folder):
            m = re.search(rx, os.path.basename(p))
            if m:
                v = m.groupdict().get('v') or '1'
                v = SOFT.index(v) if v in SOFT else int(v)
                found.setdefault(v, {}).setdefault(midi(m['n']) + shift, []).append(p)
        layers = {}
        for v in sorted(found):
            kept = []
            for note in sorted(found[v]):
                if lo <= note <= hi and (not kept or note - kept[-1] >= step):
                    kept.append(note)
            for note in kept:
                for k, p in enumerate(found[v][note][:takes]):
                    name = '%s/%d_%d_%d.flac' % (kind, note, v, k)
                    jobs.append((name, repo, p, dict(secs=secs, mono=mono, note=note, tune=measure,
                                                     trim=repo != STRINGS, measure=True)))
                    layers.setdefault(str(v), {}).setdefault(str(note), []).append([name, 0, 0])
        assert layers, kind
        index['notes'][kind] = dict(even=even, layers=layers)
    for folder, (mics, secs, takes) in KIT.items():
        for mic in mics:
            found = {}
            for p in files(DRUMS, 'Samples/%s/%s' % (folder, mic)):
                m = re.search(r'_vl(\d+)_rr', p)
                if m:
                    found.setdefault(int(m[1]), []).append(p)
            assert found, (folder, mic)
            rows = []
            for i, v in enumerate(spread(sorted(found), STRENGTHS)):
                rows.append(['drums/%s/%s/%d_%d.flac' % (folder, mic, i, k) for k in range(len(found[v][:takes]))])
                jobs += [(n, DRUMS, p, dict(secs=secs)) for n, p in zip(rows[-1], found[v])]
            index['drums'].setdefault(folder, {})[mic] = rows
    for name, (folder, rx) in PERCUSSION.items():
        found = {}
        for p in files(HAND, folder):
            m = re.search(rx, os.path.basename(p))
            if m:
                found.setdefault(int(m.groupdict().get('v') or 1), []).append(p)
        assert found, name
        rows = []
        for i, v in enumerate(sorted(found)):
            rows.append(['hand/%s_%d_%d.flac' % (name, i, k) for k in range(len(found[v]))])
            jobs += [(n, HAND, p, dict(secs=2.5, start=True)) for n, p in zip(rows[-1], found[v])]
        index['hand'][name] = rows
    return jobs, index


# ------------------------------------------------------------------ one sample
def read(path):
    import numpy as np
    import soundfile as sf
    from scipy import signal
    x, rate = sf.read(path, dtype='float32', always_2d=True)
    if rate != SR:
        g = np.gcd(rate, SR)
        x = signal.resample_poly(x, SR // g, rate // g, axis=0).astype('f4')
    return x[:, :2]


def start(x, part):
    """where the sound begins: a moment before it reaches `part` of its peak"""
    import numpy as np
    a = np.abs(x).max(1)
    return max(0, int(np.argmax(a > a.max() * part)) - int(.0015 * SR))


def cents(x, note):
    """how far a sound is from its note, by its first six harmonics; 0 when it cannot be told"""
    import numpy as np
    y = x.mean(1)
    hop = SR // 50
    loud = np.sqrt((y[:len(y) // hop * hop].reshape(-1, hop) ** 2).mean(1))
    ends = (np.nonzero(loud > loud.max() * 10 ** (-25 / 20))[0][-1] + 1) * hop
    # a muted string is gone in a fifth of a second: only what is heard of it says its pitch
    y = y[int(.02 * SR):ends] if ends < .6 * SR else y[int(.12 * SR):int(1.4 * SR)]
    if len(y) < SR // 12:
        return 0.
    size = 1 << 19
    spectrum = np.abs(np.fft.rfft(y * np.hanning(len(y)), size))
    c = np.arange(-70, 71, 1.)
    f = 440 * 2 ** ((note - 69) / 12) * 2 ** (c / 1200)
    total = sum(spectrum[np.minimum((f * k * size / SR).round().astype(int), len(spectrum) - 1)] / k ** .3
                for k in range(1, 7))
    best = float(c[np.argmax(total)])
    return best if abs(best) < 60 else 0.


def make(job):
    """(name, level, cents, gain) of a sample written to the set"""
    import numpy as np
    import soundfile as sf
    name, path, how, out = job
    x = read(path)
    level = off = 0.
    if how.get('trim'):
        x = x[start(x, .06):]
    if how.get('start'):
        x = x[start(x, .05):]
    if how.get('measure'):
        level = float(np.sqrt((x[:SR // 2] ** 2).mean() + 1e-12))
        off = cents(x, how['note']) if how['tune'] else 0.
    whole = len(x)
    x = x[:int(how['secs'] * SR)]
    if how.get('mono') or np.abs(x[:, 0] - x[:, -1]).max() < 1e-6:
        x = x.mean(1, keepdims=True)
    a = np.abs(x).max(1)
    x = x[:np.nonzero(a > a.max() * 10 ** (QUIET / 20))[0][-1] + 1].copy()
    tail = min(len(x) // 3, SR if len(x) + SR // 10 < whole else 2000)      # cut while it still rang: a longer fade
    x[len(x) - tail:] *= (np.cos(np.linspace(0, np.pi, tail)) * .5 + .5)[:, None]
    gain = float(np.abs(x).max()) / .98
    rnd = np.random.default_rng(len(x))
    pcm = x / gain * 32767 + rnd.uniform(-.5, .5, x.shape) + rnd.uniform(-.5, .5, x.shape)
    at = os.path.join(out, *name.split('/'))
    os.makedirs(os.path.dirname(at), exist_ok=True)
    sf.write(at, np.clip(np.round(pcm), -32768, 32767).astype('i2'), SR, format='FLAC', subtype='PCM_16',
             compression_level=1.0)
    return name, round(level, 7), off, round(gain, 7)


CREDITS = """The instruments of waveod Studio's song maker, version %d

Made from the sample sets below by tools/gen_band.py of waveod: some of their notes and takes were chosen, trimmed,
faded, some mixed to mono, and stored as 16-bit 44.1 kHz FLAC. Their authors did not make or endorse this set.

%s
CC BY 3.0: https://creativecommons.org/licenses/by/3.0/ (full text in licences/)
CC0 1.0: https://creativecommons.org/publicdomain/zero/1.0/
"""


def samples(cache, out):
    trees = {repo: listing(repo, cache) for repo in SOURCES}
    jobs, index = chosen(trees)
    licences = [(repo, 'LICENSE') for repo in SOURCES]
    with futures.ThreadPoolExecutor(12) as ex:
        paths = list(ex.map(fetch, [(r, p, trees[r][p], cache) for _, r, p, _ in jobs]))
        texts = list(ex.map(fetch, [(r, p, trees[r][p], cache) for r, p in licences]))
    print(len(jobs), 'samples read and checked', flush=True)
    with futures.ProcessPoolExecutor() as ex:
        done = list(ex.map(make, [(n, path, how, out) for (n, _, _, how), path in zip(jobs, paths)], chunksize=8))
    measured = {name: (level, off) for name, level, off, _ in done}
    index['gain'] = {name: gain for name, _, _, gain in done}
    for kind in index['notes'].values():
        for layer in kind['layers'].values():
            for takes in layer.values():
                for t in takes:
                    t[1:] = measured[t[0]]
    os.makedirs(os.path.join(out, 'licences'), exist_ok=True)
    for (repo, _), path in zip(licences, texts):
        with open(path, 'rb') as f, open(os.path.join(out, 'licences', repo.split('/')[1] + '.txt'), 'wb') as g:
            g.write(f.read())
    with open(os.path.join(out, 'CREDITS.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(CREDITS % (VERSION, ''.join('%s, by %s. %s\n  https://github.com/%s\n' % (t, a, c, r)
                                            for r, (_, t, a, c) in SOURCES.items())))
    with open(os.path.join(out, 'index.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(index, f, separators=(',', ':'), sort_keys=True)
    names = ['CREDITS.txt', 'index.json'] + ['licences/%s.txt' % r.split('/')[1] for r in SOURCES] + \
        [n for n, *_ in done]
    with zipfile.ZipFile(out + '.zip', 'w', zipfile.ZIP_STORED) as z:
        for n in sorted(names):
            info = zipfile.ZipInfo(n, (2026, 12, 30, 0, 0, 0))
            info.external_attr = 0o644 << 16
            with open(os.path.join(out, *n.split('/')), 'rb') as f:
                z.writestr(info, f.read())
    sizes = {}
    for n in names:
        k = n.split('/')[0]
        sizes[k] = sizes.get(k, 0) + os.path.getsize(os.path.join(out, *n.split('/')))
    print(', '.join('%s %.1f' % (k, v / 1e6) for k, v in sorted(sizes.items())), 'MB')
    print('%s.zip %.1f MB' % (out, os.path.getsize(out + '.zip') / 1e6))


# ------------------------------------------------------------------ what the add-on downloads
def lock(archive):
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import gen_separator as G
    needs = ['numpy==2.6.0', 'scipy==1.18.1', 'soundfile==0.14.0']
    computers = {'darwin-arm64': 12, 'darwin-x64': 11, 'win32-x64': 0}      # and the oldest macOS
    assets, platforms = G.uv_assets(), {}
    with zipfile.ZipFile(archive) as z:
        unpacked = sum(i.file_size for i in z.infolist())
    h = hashlib.sha256()
    with open(archive, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    os.makedirs(os.path.join(G.OUT, 'locks'), exist_ok=True)
    for computer, macos in computers.items():
        text = G.lock(computer, needs, [], macos)
        name = 'band-%s.txt' % computer
        with open(os.path.join(G.OUT, 'locks', name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        wheels = sum(G.wheel_size(*line.split(' ')[0].split('=='), computer) for line in text.splitlines()
                     if line[:1].isalnum())
        platforms[computer] = dict(lock=name, min_macos=macos,
                                   download=int(assets[computer]['size'] + 20_000_000 + wheels), disk=200_000_000)
        print(computer, 'program %d MB' % (platforms[computer]['download'] / 1e6))
    data = dict(uv=dict(version=G.UV_VERSION, assets=assets), python=G.PYTHON,
                engines=dict(band=dict(name='waveod band', platforms=platforms)),
                instruments=dict(version=VERSION, url=URL, size=os.path.getsize(archive), sha256=h.hexdigest(),
                                 disk=unpacked),
                credits=[dict(title=t, author=a, licence=c, url='https://github.com/' + r)
                         for r, (_, t, a, c) in SOURCES.items()])
    with open(os.path.join(G.OUT, 'band.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'samples':
        samples(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == 'lock':
        lock(sys.argv[2])
    else:
        sys.exit(__doc__)

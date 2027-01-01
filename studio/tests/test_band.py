"""The band (waveod_studio/backing/band): every guitar shape it can ask for, and, where NumPy, SciPy and the instruments
are at hand, its tuning in every key and whole songs. python tests/test_band.py [INSTRUMENTS]

Without an instruments folder (tools/gen_band.py samples, or the add-on's instruments-1) only the shapes are checked."""
import json
import os
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BAND = os.path.join(HERE, '..', 'waveod_studio', 'backing', 'band')
sys.path.insert(0, BAND)
import plan as P                                            # noqa: E402
import shapes                                               # noqa: E402

CENTS = 20
failed = 0


def check(cond, what):
    global failed
    print('%s  %s' % ('ok  ' if cond else 'FAIL', what), flush=True)
    failed += not cond


# ---------------------------------------------------------------- guitar shapes (FR-009)
print('shapes')
wrong, count = [], 0
for kind in list(shapes.KINDS) + ['power']:
    for quality, notes in P.QUALITIES.items():
        for root in range(12):
            for bass in {root, (root + 4) % 12, (root + 7) % 12}:
                for capo in range(0, 8) if kind == 'open' else (0,):
                    s = shapes.shape(root, quality, bass, kind, capo)
                    count += 1
                    name = '%s %s%s/%s capo %d: %s' % (kind, P.SHARP[root], quality, P.SHARP[bass], capo, s)
                    if s is None:
                        wrong.append(name)
                        continue
                    frets = [m - o - capo for m, o in zip(s, shapes.OPEN) if m is not None]
                    held = [f for f in frets if f]
                    if {m % 12 for m in s if m is not None} - {(root + n) % 12 for n in notes} - {bass}:
                        wrong.append(name + ' has another note')
                    if len(frets) < 2 or min(frets) < 0 or held and max(held) - min(held) > shapes.SPAN + 1:
                        wrong.append(name + ' cannot be held')
check(not wrong, '%d shapes: only notes of their chord, all within a hand %s' % (count, wrong[:4]))

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('WAVEOD_BAND', '')
try:
    import numpy as np
    import engine as E
except ImportError:
    ROOT = ''
if not ROOT:
    print('skipped: tuning and whole songs (they need NumPy, SciPy, SoundFile and the instruments)')
    sys.exit(1 if failed else 0)

# ---------------------------------------------------------------- tuning (FR-009)
print('tuning')
E.open_set(ROOT)
# the lowest and highest note each instrument is given (players.py, styles.py)
RANGE = dict(green=(40, 76), black=(40, 76), greenm=(40, 64), blackm=(40, 64), ac=(40, 76), bass=(28, 52), up=(28, 52),
             piano=(31, 88), vln=(60, 88), vla=(52, 76), vc=(40, 60))


def cents_off(y, m, muted=False):
    """how far from the note a sound is: where the comb of its first partials is strongest"""
    y = y.mean(1)[int(.02 * E.SR):int(.22 * E.SR)] if muted else y.mean(1)[int(.08 * E.SR):int(.9 * E.SR)]
    n = 1 << 18
    spec = np.abs(np.fft.rfft(y * np.hanning(len(y)), n))
    f0, at = E.hz(m), np.arange(-60, 60.5, 1)
    partials = [k for k in range(1, 7) if f0 * k < 5000]
    score = sum(np.sqrt(np.interp(f0 * k * 2 ** (at / 1200) * n / E.SR, np.arange(len(spec)), spec)) for k in partials)
    return at[int(np.argmax(score))]


for kind, (lowest, highest) in RANGE.items():
    off = {}
    for m in range(lowest, highest + 1):
        for vel in (.45, .85):
            off[(m, vel)] = cents_off(E.sampled(kind, 1).note(m, vel, 1.), m, kind in ('greenm', 'blackm'))
    worst = max(off, key=lambda k: abs(off[k]))
    check(abs(off[worst]) <= CENTS, '%s: %d notes, the worst %+.0f cents (note %d), half within %.0f' % (
        kind, len(off), off[worst], worst[0], np.median(np.abs(list(off.values())))))
    E.forget()

# ---------------------------------------------------------------- whole songs (FR-002, FR-008, FR-012)
print('songs')
LINES = dict(major='I IV V vi', minor='i bVI iv V7')
DEGREE = dict(I=0, IV=5, V=7, vi=9, i=0, bVI=8, iv=5, V7=7)


def song(style, tonic, mode, parts, seed=0):
    line = [P.spell(P.PC[tonic] + DEGREE[d], tonic, mode) + ('m' if d.islower() else '7' if d == 'V7' else '')
            for d in LINES[mode].split()]
    bar = P.STYLES[style]['beats'] * 60 / P.STYLES[style]['usual']
    times = int(34 / (bar * 12)) + 1                        # a little over the shortest song
    sections = [dict(name=n, energy=e, bars=line) for n, e in (('intro', 'low'), ('verse', 'medium'), ('chorus', 'high'))]
    return P.check(dict(title=style, style=style, tonic=tonic, mode=mode, bpm=P.STYLES[style]['usual'], parts=parts,
                        sections=sections, order=['intro'] + ['verse', 'chorus'] * times, seed=seed))


def play(plan, out):
    path = out + '.json'
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(plan, f)
    r = subprocess.run([sys.executable, '-I', os.path.join(BAND, 'worker.py'), path, ROOT, out], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout.splitlines()[-1]) if r.stdout else r.stderr[-400:]


def read(path):
    with wave.open(path) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (E.SR, 2, 2)
        return np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2) / 32768


KEYS = ('A', 'Eb', 'F#', 'C', 'Bb', 'E', 'G', 'B')
with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as pool:
    jobs = []
    for n, style in enumerate(P.STYLES):
        plan = song(style, KEYS[n], P.MODES[n % 2], list(P.PARTS))
        jobs.append((style, plan, os.path.join(tmp, style)))
    first = jobs[0][1]
    jobs.append(('again', first, os.path.join(tmp, 'again')))
    jobs.append(('without', dict(first, parts=['bass', 'guitar']), os.path.join(tmp, 'without')))
    jobs.append(('another', dict(first, seed=1), os.path.join(tmp, 'another')))
    ends = list(pool.map(lambda j: play(j[1], j[2]), jobs))
    for (name, plan, out), (code, said) in zip(jobs, ends):
        if code:
            check(False, '%s: %s' % (name, said))
            continue
        mix = read(os.path.join(out, 'original.wav'))
        parts = [read(os.path.join(out, 'part-%d.wav' % n)) for n in range(len(plan['parts']))]
        gap = 10 * np.log10(((sum(parts) - mix) ** 2).mean() / (mix ** 2).mean() + 1e-20)
        loud, top = E.lufs(mix.astype('f4')), max(np.abs(x).max() for x in parts + [mix])
        quiet = [p for p, x in zip(plan['parts'], parts) if E.lufs(x.astype('f4')) < loud - 24]
        check(gap < -60 and top < .999 and -19 < loud < -14 and not quiet and
              abs(len(mix) / E.SR - P.seconds(plan)) < 10,
              '%s in %s %s: parts add up to %.0f dB, highest %.2f, %.1f LUFS %s' % (
                  name, plan['tonic'], plan['mode'], gap, top, loud, quiet or ''))

    def same(a, b, part='original.wav'):
        x, y = (open(os.path.join(tmp, d, part), 'rb').read() for d in (a, b))
        return x == y
    check(same('slow_rock', 'again'), 'the same plan, the same song')
    check(not same('slow_rock', 'another'), 'another version is another performance')
    a, b = read(os.path.join(tmp, 'slow_rock', 'part-2.wav')), read(os.path.join(tmp, 'without', 'part-0.wav'))
    near = min(len(a), len(b))
    alike = (a[:near] * b[:near]).sum() / np.sqrt((a[:near] ** 2).sum() * (b[:near] ** 2).sum())
    check(alike > .98, 'without some parts, the others play the same (%.3f)' % alike)
    # ------------------------------------------------------------ loops (FR-021, FR-022)
    print('loops')
    jobs = []
    for n, style in enumerate(P.STYLES):
        for bars, parts, energy in ((P.LOOP_BARS[n % 4], list(P.PARTS), P.ENERGY[n % 3]), (P.LOOP_BARS[(n + 2) % 4], ['drums'], 'high'),
                                    (2, [P.PARTS[1 + n % 6]], 'low')):
            jobs.append((P.check(dict(kind='loop', title=style, style=style, tonic=KEYS[n], mode='major', bpm=P.STYLES[style]['usual'] + 3,
                                      parts=parts, order=['loop'], sections=[dict(name='loop', energy=energy, bars=(
                                          [KEYS[n], P.spell(P.PC[KEYS[n]] + 5, KEYS[n], 'major')] * 4)[:bars])])),
                         os.path.join(tmp, 'loop%d' % len(jobs))))
    ends = list(pool.map(lambda j: play(*j), jobs))
    for (plan, out), (code, said) in zip(jobs, ends):
        name = '%s, %d bars, %s' % (plan['title'], len(plan['sections'][0]['bars']), plan['parts'][0] if len(plan['parts']) == 1 else 'all')
        if code:
            check(False, '%s: %s' % (name, said))
            continue
        mix = read(os.path.join(out, 'original.wav'))
        parts = [read(os.path.join(out, 'part-%d.wav' % k)) for k in range(len(plan['parts']))]
        gap = 10 * np.log10(((sum(parts) - mix) ** 2).mean() / (mix ** 2).mean() + 1e-20)
        size = round(P.seconds(plan) * E.SR)
        # the step over the seam beside the steps just before and after it: a click is many times larger
        round_ = np.concatenate([mix[-2000:], mix[:2000]])
        steps = np.abs(np.diff(round_, 2, axis=0)).max(1)
        seam, near_ = steps[1996:2001].max(), np.percentile(steps, 99.5)
        check(len(mix) == size and gap < -60 and seam < near_ * 1.5 + 2e-4 and all(np.abs(x).max() > .01 for x in parts) and
              max(np.abs(x).max() for x in parts + [mix]) < .999,
              '%s: %d samples, parts add up to %.0f dB, seam %.5f beside %.5f' % (name, len(mix), gap, seam, near_))

    code, said = play(dict(first, bpm=1), os.path.join(tmp, 'bad'))
    check(code and said['code'] == 'plan', 'a plan that is not right is refused by the band too')

print('%d failed' % failed if failed else 'all ok')
sys.exit(1 if failed else 0)

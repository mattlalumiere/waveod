"""Guitar shapes, worked out rather than written down: for a chord, the frets a hand can hold that sound only its
notes, from its bass note up. A shape is six midi notes, low string first, None for a string that is not played.
tests/test_band.py checks every one the band can ask for."""
from functools import lru_cache
from itertools import product

from plan import QUALITIES

OPEN = (40, 45, 50, 55, 59, 64)                 # E A D G B E
TOP, SPAN, FINGERS = 12, 3, 4                   # the highest fret; what a hand reaches; what holds it down
PLAINER = {'m9': 'm7', '9': '7', 'add9': '', 'maj7': '', 'm7b5': 'dim7'}     # when no hand reaches the whole chord
CAPO = dict(major=(0, 7, 2, 9, 4), minor=(9, 4, 2))     # the keys whose shapes ring: C G D A E, Am Em Dm
# kind: the strings it may use, how many it wants, open strings allowed, the fret it likes to be near, whether the
# lowest string has the chord's bass note, and the cost of a muted string after the lowest
KINDS = dict(
    open=dict(strings=(0, 1, 2, 3, 4, 5), want=(4, 6), open=True, near=0, bass=True, gap=3),
    full=dict(strings=(0, 1, 2, 3, 4, 5), want=(5, 6), open=False, near=3, bass=True, gap=3),
    chop=dict(strings=(0, 1, 2, 3, 4), want=(4, 4), open=False, near=5, bass=True, gap=-1),
    stab=dict(strings=(2, 3, 4, 5), want=(4, 4), open=False, near=7, bass=False, gap=3),
    ring=dict(strings=(2, 3, 4, 5), want=(4, 4), open=False, near=6, bass=False, gap=3))


def _needed(quality):
    """the notes that make the chord what it is: the fifth may go when there are four or more, unless it is altered"""
    notes = QUALITIES[quality]
    return {n for n in notes if n not in (0, 7)} or set(notes)


def _fingers(frets):
    """how many fingers it takes: one may lie across its lowest fret when no open string has to ring"""
    held = [f for f in frets if f]
    if not held:
        return 0
    if 0 in frets:
        return len(held)
    return 1 + sum(f > min(held) for f in held)


@lru_cache(None)
def frets(root, quality, bass, kind):
    k = KINDS[kind]
    if quality == '5':
        if k['bass']:
            return power(root, quality)
        k = dict(k, want=(3, 4))
    notes = {(root + n) % 12 for n in QUALITIES[quality]}
    need = {(root + n) % 12 for n in _needed(quality)}
    best = None
    for at in range(1, TOP - SPAN + 1):
        choice = []
        for s in range(6):
            can = [None]
            if s in k['strings']:
                can += [f for f in ([0] if k['open'] else []) + list(range(at, at + SPAN + 1))
                        if (OPEN[s] + f) % 12 in notes or (OPEN[s] + f) % 12 == bass]
            choice.append(can)
        for shape in product(*choice):
            cost = _cost(shape, root, bass, notes, need, k)
            if cost is not None and (best is None or cost < best[0]):
                best = cost, shape
    if best is None and bass != root:               # a bass note no hand reaches with the rest: the bass player has it
        return frets(root, quality, root, kind)
    if best is None:
        return frets(root, PLAINER[quality], root, kind)
    return best[1]


def _cost(shape, root, bass, notes, need, k):
    used = [s for s in range(6) if shape[s] is not None]
    if not k['want'][0] <= len(used) <= k['want'][1]:
        return None
    gaps = used[-1] - used[0] + 1 - len(used)
    if gaps > 1 or (gaps and shape[used[0] + 1] is not None):   # only the string after the bass may be skipped
        return None
    pitch = [OPEN[s] + shape[s] for s in used]
    if k['bass'] and pitch[0] % 12 != bass:
        return None
    if any(p % 12 not in notes for p in pitch[1 if k['bass'] else 0:]) or not need <= {p % 12 for p in pitch}:
        return None
    fingers = _fingers([shape[s] for s in used])
    if fingers > FINGERS:
        return None
    held = [shape[s] for s in used if shape[s]]
    low = min(held) if held else 0
    cost = abs(low - k['near']) + k['gap'] * gaps - 1.5 * len(used) + .3 * fingers
    if k['open']:
        cost -= sum(1.2 for s in used if shape[s] == 0)
    cost += 0 if (root + 7) % 12 in {p % 12 for p in pitch} else 1.5
    cost += 0 if root in {p % 12 for p in pitch} else 3
    if len(pitch) > 1 and pitch[1] - pitch[0] < 5 and pitch[0] < 52:
        cost += 3                                                # two low notes close together are mud
    cost += 2 * sum(b <= a for a, b in zip(pitch, pitch[1:]))    # a higher string below its neighbour
    third = {(root + n) % 12 for n in (3, 4)}
    cost += .8 * max(0, sum(p % 12 in third for p in pitch) - 1)
    return cost


@lru_cache(None)
def shape(root, quality, bass, kind, capo=0):
    """the six strings' notes; with a capo the hand plays the shape of a lower chord"""
    root, bass = (root - capo) % 12, (bass - capo) % 12
    f = power(root, quality) if kind == 'power' else frets(root, quality, bass, kind)
    return tuple(None if x is None else OPEN[s] + x + capo for s, x in enumerate(f))


def capo(tonic, mode):
    """the fret a capo goes on for open strings to ring in that key"""
    return min((tonic - k) % 12 for k in CAPO[mode])


def power(root, quality):
    """root, fifth and octave on the low strings, for a driven amp"""
    fifth = 6 if 6 in QUALITIES[quality] else 7
    s = 0 if (root - OPEN[0]) % 12 <= 7 and (root - OPEN[1]) % 12 != 0 else 1
    at = (root - OPEN[s]) % 12
    out = [None] * 6
    out[s], out[s + 1], out[s + 2] = at, at + fifth - 5, at + 2
    return tuple(out)

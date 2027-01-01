"""The band's sound: the sampled instruments, amps, effects and mastering. Everything is 44.1 kHz float, stereo
(n, 2) unless it says mono. Run by the band's own Python (worker.py): NumPy, SciPy and SoundFile, never Studio's."""
import json
import os
from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy import signal as S
from scipy.ndimage import minimum_filter1d

SR = 44100
SET = dict(root='', index=None)             # the instrument set in use (open_set)
LOOP = dict(frames=0, end=0., plain=False)  # the loop being played, frames 0 for a song (styles.Song)


def open_set(root):
    """the instruments to play with: a folder tools/gen_band.py made"""
    with open(os.path.join(root, 'index.json'), encoding='utf-8') as f:
        SET.update(root=root, index=json.load(f))
    forget()
    _kinds.clear()


@lru_cache(None)
def load(name):
    """a sample at its own level, as stereo or mono (n, channels)"""
    x = sf.read(os.path.join(SET['root'], name), dtype='float32', always_2d=True)[0]
    return x * np.float32(SET['index']['gain'][name])


def forget():
    """the samples read so far are let go: each part has its own"""
    load.cache_clear()


def looped(x):
    """in a loop, what the instruments played as it is heard when it goes round and round: everything that rings past
    the end is added to the start, and the result repeated as long as x. In a song, x as it is"""
    n = LOOP['frames']
    if not n:
        return x
    once = np.zeros((n,) + x.shape[1:], 'f4')
    for i in range(0, len(x), n):
        once[:len(x) - i] += x[i:i + n]
    return np.resize(once, x.shape)                             # (time first, so whole frames are repeated)


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def db(g):
    return 10 ** (g / 20)


def both(y):
    """stereo from mono (n, 1), stereo as it is"""
    return y if y.shape[1] == 2 else np.repeat(y, 2, 1)


# ------------------------------------------------------------------ sampled instruments
class Sampled:
    """an instrument recorded note by note. In the index: {strength: {note: [[file, level, cents out of tune]]}}.
    Neighbouring notes are played by changing the speed; takes alternate so that no note repeats itself."""
    def __init__(self, kind, seed):
        d = SET['index']['notes'][kind]
        self.zones = [{int(n): takes for n, takes in d['layers'][k].items()} for k in sorted(d['layers'], key=int)]
        self.even = d['even']               # 0..1: how much the notes' own differences in level are evened out
        self.usual = [float(np.median([t[0][1] for t in z.values()])) for z in self.zones]
        self.rnd = np.random.default_rng(seed)
        self.last = {}

    def note(self, m, vel, dur, rel=.06, detune=0, slide=0):
        """one note; vel 0..1, `slide` semitones below or above that it starts from"""
        layer = min(len(self.zones) - 1, int(vel * len(self.zones)))
        zone = self.zones[layer]
        root = min(zone, key=lambda q: (abs(q - m), q))
        takes = zone[root]
        k = self.last.get((layer, root), -1)
        k = (k + 1 + (self.rnd.integers(0, len(takes) - 1) if len(takes) > 2 else 0)) % len(takes)
        self.last[(layer, root)] = k
        name, level, cents = takes[k]
        x = load(name)
        n = int((dur + rel) * SR)
        ratio = 2 ** ((m - root - cents / 100 + detune / 100) / 12)
        if slide:
            at = np.cumsum(ratio * 2 ** (slide * np.clip(1 - np.arange(n) / SR / .07, 0, 1) / 12))
        else:
            at = np.arange(n) * ratio
        at = at[at < len(x) - 3]
        i = at.astype(int)
        f = (at - i)[:, None].astype('f4')
        a, b, c, d = x[np.maximum(i - 1, 0)], x[i], x[i + 1], x[i + 2]          # Catmull-Rom
        y = b + .5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)))
        y = y * np.float32(.12 * vel ** 1.5 / (self.usual[layer] ** (1 - self.even) * level ** self.even))
        tail = min(int(rel * SR), len(y))
        s = min(len(y) - tail, int(dur * SR))
        y = y[:s + tail]
        y[s:] *= (np.cos(np.linspace(0, np.pi, tail)) * .5 + .5)[:, None].astype('f4')
        for q, ramp in ((min(44, len(y)), slice(None)), (min(64, len(y)), slice(None, None, -1))):
            if q:
                edge = np.linspace(0, 1, q)[:, None].astype('f4')
                if ramp.step is None:
                    y[:q] *= edge
                else:
                    y[-q:] *= edge[::-1]
        return y


_kinds = {}


def sampled(kind, seed=1):
    if (kind, seed) not in _kinds:
        _kinds[(kind, seed)] = Sampled(kind, seed)
    return _kinds[(kind, seed)]


class Track:
    def __init__(self, secs):
        self.x = np.zeros((int(secs * SR), 2), 'f4')

    def add(self, t, y, gain=1, pan=0):
        i = int(round(t * SR))
        if i < 0:
            y, i = y[-i:], 0
        n = min(len(y), len(self.x) - i)
        if n > 0:
            g = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)], 'f4') * 1.4142 * gain
            self.x[i:i + n] += y[:n] * g


# ------------------------------------------------------------------ drums
# a letter of the patterns: (recording, {microphone: level}, place from left to right)
KIT = dict(
    k=('kick_24/kick', dict(kick=1.0, oh=.55, sn=.12), 0),
    s=('snare_14/center', dict(top=1.0, btm=.45, oh=.8), 0),
    r=('snare_14/rimshot', dict(top=1.0, btm=.45, oh=.8), 0),
    x=('snare_14/sidestick', dict(top=1.0, btm=.2, oh=.9), 0),
    b=('snare_14/brush', dict(top=1.0, btm=.4, oh=.9), 0),
    hs=('hihat_14/tc_s', dict(cl=1, oh=.7), .3), hl=('hihat_14/lc_s', dict(cl=.9, oh=.7), .3),
    hq=('hihat_14/qo_s', dict(cl=.6, oh=.42), .3), hf=('hihat_14/chik', dict(cl=1, oh=.7), .3),
    t1=('tom_14/center', dict(cl=1, oh=.6), -.35), t2=('tom_15/center', dict(cl=1, oh=.6), .05),
    t3=('tom_18/center', dict(cl=1, oh=.6), .45),
    c=('crash_17/cr', dict(cl=.5, oh=.9), -.45), c2=('crash_sizzle_17/cr', dict(cl=.5, oh=.9), .45),
    d=('ride_22/rd', dict(cl=.8, oh=.8), .4), db=('ride_22/bl', dict(cl=.7, oh=.7), .4))
HATS = {'hs', 'hl', 'hq', 'hf'}


class Drums:
    """hits heard by every microphone at once; a bus each for the close kick, snare, toms, cymbals and overheads"""
    def __init__(self, secs, seed):
        self.bus = {b: Track(secs) for b in ('kick', 'snare', 'toms', 'cym', 'oh')}
        self.rnd = np.random.default_rng(seed)
        self.hits = []

    def hit(self, t, what, vel):
        self.hits.append((t, what, float(np.clip(vel, .03, 1))))

    @staticmethod
    def _bus(what, mic):
        if mic == 'oh':
            return 'oh'
        if what == 'k':
            return 'kick' if mic == 'kick' else 'toms'
        return 'snare' if what in ('s', 'r', 'x', 'b') else 'toms' if what[0] == 't' else 'cym'

    def render(self):
        hats = sorted(t for t, w, _ in self.hits if w in HATS)
        hats = np.array(hats + [hats[0] + LOOP['frames'] / SR] if hats and LOOP['frames'] else hats)
        for t, what, vel in sorted(self.hits):
            folder, mics, pan = KIT[what]
            take = self.rnd.integers(0, 64)
            cut = None
            if what in HATS:                                    # one pair of cymbals: the next hit stops this one
                later = hats[np.searchsorted(hats, t + .01, 'right'):]
                cut = int((later[0] - t) * SR) + 260 if len(later) else None
            for mic, gain in mics.items():
                layers = SET['index']['drums'][folder][mic]
                at = vel * (len(layers) - 1)
                k = int(round(at))
                y = load(layers[k][take % len(layers[k])])
                if cut is not None and cut < len(y):
                    y = y[:cut].copy()
                    m = min(300, len(y))
                    y[-m:] *= np.linspace(1, 0, m)[:, None]
                self.bus[self._bus(what, mic)].add(t, both(y), gain * db((at - k) * 3), 0 if mic == 'oh' else pan)
        return {k: looped(b.x) for k, b in self.bus.items()}


def hand(name, vel, turn, cut=None):
    """a hit of hand percussion"""
    layers = SET['index']['hand'][name]
    takes = layers[min(len(layers) - 1, int(vel * len(layers)))]
    x = both(load(takes[turn % len(takes)]))
    y = x / (np.abs(x).max() + 1e-9) * vel ** 1.4 * .5
    if cut and cut * SR < len(y):
        y = y[:int(cut * SR)].copy()
        m = min(600, len(y))
        y[-m:] *= np.linspace(1, 0, m)[:, None]
    return y


# ------------------------------------------------------------------ filters and dynamics
BLOCK, LEAD = 20 * SR, SR // 2           # worked on at a time, and before it for the filters to settle


def in_blocks(fn, x):
    """fn(x) a block at a time, so that the memory it takes does not grow with the song"""
    if len(x) <= BLOCK:
        return fn(x)
    out = None
    for a in range(0, len(x), BLOCK):
        lead, after = min(a, LEAD), min(64, max(0, len(x) - a - BLOCK))
        y = fn(x[a - lead:a + BLOCK + after])[lead:]
        if out is None:
            out = np.empty((len(x),) + y.shape[1:], 'f4')
        out[a:a + BLOCK] = y[:BLOCK]
    return out


def bq(x, kind, f, g=0, q=.707):
    """one band: hp, lp, pk (peak), ls, hs (shelves); g in dB"""
    a = 10 ** (g / 40)
    w = 2 * np.pi * f / SR
    c, s = np.cos(w), np.sin(w)
    al = s / (2 * q)
    r = 2 * np.sqrt(a) * al
    if kind == 'hp':
        num, den = [(1 + c) / 2, -(1 + c), (1 + c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == 'lp':
        num, den = [(1 - c) / 2, 1 - c, (1 - c) / 2], [1 + al, -2 * c, 1 - al]
    elif kind == 'pk':
        num, den = [1 + al * a, -2 * c, 1 - al * a], [1 + al / a, -2 * c, 1 - al / a]
    elif kind == 'ls':
        num = [a * ((a + 1) - (a - 1) * c + r), 2 * a * ((a - 1) - (a + 1) * c), a * ((a + 1) - (a - 1) * c - r)]
        den = [(a + 1) + (a - 1) * c + r, -2 * ((a - 1) + (a + 1) * c), (a + 1) + (a - 1) * c - r]
    else:
        num = [a * ((a + 1) + (a - 1) * c + r), -2 * a * ((a - 1) + (a + 1) * c), a * ((a + 1) + (a - 1) * c - r)]
        den = [(a + 1) - (a - 1) * c + r, 2 * ((a - 1) - (a + 1) * c), (a + 1) - (a - 1) * c - r]
    num, den, out = np.array(num) / den[0], np.array(den) / den[0], np.empty(x.shape, 'f4')
    held = np.zeros((2,) + x.shape[1:])
    for i in range(0, len(x), BLOCK):
        out[i:i + BLOCK], held = S.lfilter(num, den, x[i:i + BLOCK], axis=0, zi=held)
    return out


def eq(x, *bands):
    for b in bands:
        x = bq(x, *b)
    return x


def _follow(over, att, rel, hop):
    a, r = np.exp(-hop / SR / att), np.exp(-hop / SR / rel)
    out, e = np.empty(len(over)), 0.
    for i, d in enumerate(over.tolist()):
        k = a if d > e else r
        e = k * e + (1 - k) * d
        out[i] = e
    return out


def drawn(at, values, n):
    """the line through points, for each of n samples"""
    out = np.empty(n, 'f4')
    for i in range(0, n, BLOCK):
        out[i:i + BLOCK] = np.interp(np.arange(i, min(n, i + BLOCK)), at, values)
    return out


def comp_gain(x, thr, ratio, att=.01, rel=.12, hop=32, knee=6):
    n = len(x) // hop + 1
    p = np.pad(np.maximum(np.abs(x).max(1), 0), (0, n * hop - len(x))).reshape(n, hop)
    p = np.einsum('ij,ij->i', p, p, dtype='f8') / hop
    d = 10 * np.log10(p + 1e-10) - thr
    soft = np.where(d <= -knee / 2, 0, np.where(d >= knee / 2, d, (d + knee / 2) ** 2 / (2 * knee)))
    g = 10 ** (-_follow(soft * (1 - 1 / ratio), att, rel, hop) / 20)
    return drawn(np.arange(n) * hop + hop / 2, g, len(x))[:, None]


def comp(x, thr, ratio, att=.01, rel=.12, makeup=0):
    g = comp_gain(x, thr, ratio, att, rel)
    g *= np.float32(db(makeup))
    return x * g


# ------------------------------------------------------------------ amp and cabinet
@lru_cache(None)
def cab(bright=0, seed=0, n=2048):
    """a 4x12 under a close microphone, with the small irregularities of a real one; minimum phase"""
    r = np.random.default_rng(seed)
    f = np.array([0, 45, 75, 100, 130, 200, 330, 480, 700, 1000, 1500, 2100, 2700, 3400, 4100, 4800, 5600, 6800, 9000,
                  14000, 22050])
    g = np.array([-60, -30, -9, 1, 3, 1, -2, -4, -3, -1.5, 0, 2.5, 4.5, 4 + bright, 2 + bright, -3 + bright,
                  -14 + bright, -26, -40, -55, -70.])
    w = np.fft.rfftfreq(16384, 1 / SR)
    at = np.interp(np.log(w + 20), np.log(f + 20), g)
    octave = np.log2(w + 20)
    for _ in range(26):
        c = r.uniform(np.log2(150), np.log2(6000))
        at = at + r.normal(0, 1.5) * np.exp(-((octave - c) / r.uniform(.04, .16)) ** 2)
    ceps = np.fft.irfft(at * np.log(10) / 20)
    ceps[1:8192] *= 2
    ceps[8193:] = 0
    return np.fft.irfft(np.exp(np.fft.rfft(ceps)))[:n] * np.hanning(2 * n)[n:]


def amp(x, gain, bass=0, mid=0, treble=0, bright=0, seed=0, asym=.12, tight=110):
    """preamp, two clipping stages, tone, power stage and cabinet; mono (n,)"""
    return in_blocks(lambda y: _amp(y, gain, bass, mid, treble, bright, seed, asym, tight), x)


def _amp(x, gain, bass, mid, treble, bright, seed, asym, tight):
    x = bq(bq(bq(x, 'hp', tight), 'pk', 750, 4, .6), 'hs', 2500, 3)
    y = S.resample_poly(x, 4, 1).astype('f4') * np.float32(gain)
    bias = S.lfilter([.002], [1, -.998], np.abs(y)).astype('f4')        # it moves with the level: bloom
    y = np.tanh(y + np.float32(asym) + np.float32(.10) * bias) - np.float32(np.tanh(asym))
    del bias
    y = S.lfilter([1, -1], [1, -.9985], y)
    y = S.lfilter(*S.butter(1, 9000 / (2 * SR)), y).astype('f4')
    y = np.tanh(1.4 * y - .5 * asym) + np.tanh(.5 * asym)
    y = S.resample_poly(y, 1, 4).astype('f4')
    y = eq(y, ('ls', 160, bass), ('pk', 650, mid, .8), ('hs', 2600, treble), ('hp', 60))
    return S.fftconvolve(np.tanh(1.1 * y) / 1.1, cab(bright, seed))[:len(y)].astype('f4')


# ------------------------------------------------------------------ space
@lru_cache(None)
def room(secs, pre=.012, dark=5000, seed=7, early=.5, low=180):
    """the response of a room that dies away in `secs`"""
    r = np.random.default_rng(seed)
    n = int(secs * 1.25 * SR)
    t = np.arange(n) / SR
    out = np.zeros((n + int(pre * SR), 2))
    for ch in range(2):
        noise, y = r.normal(size=n), 0
        for lo, hi, k in ((low, 700, 1.1), (700, 2500, 1.0), (2500, dark, .62), (dark, min(dark * 2, 20000), .33)):
            y = y + S.sosfilt(S.butter(2, [lo, hi], 'band', fs=SR, output='sos'), noise) * np.exp(-6.9 * t / (secs * k))
        y *= 1 - np.exp(-t / .012)
        for _ in range(14):
            i = int(r.uniform(.004, .06) * SR)
            y[i] += early * r.choice([-1, 1]) * r.uniform(1, 3) * np.exp(-i / SR / .03)
        out[int(pre * SR):, ch] = y
    return out / np.sqrt((out ** 2).sum() / 2)


def rev(x, secs=1.6, **k):
    h, out = room(secs, **k).astype('f4'), np.empty_like(x)
    for c in (0, 1):
        out[:, c] = S.oaconvolve(x[:, c], h[:, c])[:len(x)]
    return out


def wet(x, amount, secs=1.6, **k):
    return x + rev(eq(x, ('hp', 200)), secs, **k) * np.float32(amount)


def echo(x, t, fb=.35, mix=.2, lp=3500):
    out, d, y = x.copy(), int(t * SR), x
    for k in range(1, 6):
        y = bq(np.pad(y, ((d, 0), (0, 0)))[:len(x)], 'lp', lp) * np.float32(1 if k == 1 else fb)
        y = y[:, ::-1]
        out += y * np.float32(mix)
    return out


def chorus(x, depth=.0022, rate=.7, mix=.4):
    out = x * np.float32(1 - mix * .3)
    for i in range(0, len(x), BLOCK):
        near = max(0, i - 1000)
        n, seen = np.arange(i, min(len(x), i + BLOCK)), np.arange(near, min(len(x), i + BLOCK))
        for c, ph in ((0, 0), (1, np.pi / 2)):
            at = np.maximum(n - (.009 + depth * np.sin(2 * np.pi * rate * n / SR + ph)) * SR, 0)
            out[i:i + BLOCK, c] += (mix * np.interp(at, seen, x[near:i + BLOCK, c])).astype('f4')
    return out


def wah(x, sweep, lo=450, hi=1900, q=3.5):
    """a pedal moved by sweep(t), 0..1: neighbouring filters crossfaded"""
    at = np.clip(sweep(np.arange(len(x)) / SR), 0, 1) * 7
    out = np.zeros_like(x)
    for k in range(8):
        w = np.clip(1 - np.abs(at - k), 0, 1)
        out += (bq(x, 'pk', lo * (hi / lo) ** (k / 7), 15, q) * db(-9) * w[:, None]).astype('f4')
    return out


# ------------------------------------------------------------------ tonewheel organ with a rotating speaker
def organ(notes, secs, bars, fast, drive=1.6, perc=0.):
    """notes: (t, dur, midi, vel). bars: the nine drawbars, 0..8. fast(t): 0..1, the speaker's speed"""
    n = int(secs * SR)
    x = np.zeros(n, 'f4')
    semi = (-12, 7, 0, 12, 19, 24, 28, 31, 36)
    rnd = np.random.default_rng(5)
    phase = rnd.uniform(0, 6.28, 160)
    for t, d, m, v in notes:
        i = int(t * SR)
        k = min(int((d + .012) * SR), n - i)
        if k <= 0 or i < 0:
            continue
        tt = (np.arange(k) + i) / SR
        y = np.zeros(k)
        for b, s in zip(bars, semi):
            w = m + s
            while w > 114:
                w -= 12
            if b:
                y += 10 ** (-3 * (8 - b) / 20) * np.sin(2 * np.pi * hz(w) * tt + phase[w])
        if perc:
            y += perc * np.sin(2 * np.pi * hz(m + 12) * tt + 1) * np.exp(-(tt - tt[0]) / .18)
        edge = np.minimum(1, np.arange(k) / (.004 * SR)) * np.minimum(1, np.arange(k)[::-1] / (.010 * SR))
        c = int(.003 * SR)
        if k >= c:
            y[:c] += rnd.normal(0, .5, c)                                       # key click
        x[i:i + k] += (y * edge * v * .05).astype('f4')
    x = eq(steady(looped(x), .3), ('hs', 900, 5))
    x = np.tanh(x * drive * 1.7 + .15) - np.tanh(.15)
    x = eq(x, ('hp', 60))
    f = np.clip(fast(np.arange(n) / SR), 0, 1)
    lo = S.sosfilt(S.butter(2, 800, fs=SR, output='sos'), x).astype('f4')
    hi = x - lo
    a = np.exp(-1 / (SR * .55))
    f = S.lfilter([1 - a], [1, -a], f).astype('f4')
    turned, out = np.zeros(2), np.zeros((n, 2), 'f4')           # the horn's and the drum's angles, a block at a time
    for i in range(0, n, BLOCK):
        g = f[i:i + BLOCK]
        p1 = turned[0] + 2 * np.pi * np.cumsum(.8 + 5.9 * g) / SR
        p2 = turned[1] + 2 * np.pi * np.cumsum(.7 + 5.0 * g) / SR
        turned = p1[-1], p2[-1]
        near = max(0, i - 200)
        at, seen = np.arange(i, i + len(g)), np.arange(near, i + len(g))
        for c, off in ((0, -.9), (1, .9)):
            q = np.interp(np.maximum(at - (.0012 + .00045 * np.sin(p1 + off)) * SR, 0), seen, hi[near:i + BLOCK])
            w = np.interp(np.maximum(at - (.001 + .0002 * np.sin(p2 - off)) * SR, 0), seen, lo[near:i + BLOCK])
            out[i:i + BLOCK, c] = q * (1 + .32 * np.cos(p1 + off)) * .9 + w * (1 + .18 * np.cos(p2 - off))
    return eq(out, ('pk', 450, -3, .8), ('pk', 2000, 8, .7), ('lp', 6500))


# ------------------------------------------------------------------ measures and mastering
def steady(x, target):
    """brought to an average level, counting only where there is sound"""
    loud = x[np.abs(x) > 1e-4]
    return x * np.float32(target / (np.sqrt((loud ** 2).mean()) + 1e-9)) if len(loud) else x


def weighted(x):
    return bq(bq(x, 'hs', 1500, 4, .707), 'hp', 38, 0, .5)


def lufs(x):
    """integrated loudness, gated (BS.1770)"""
    y = weighted(x)
    b = int(.4 * SR)
    p = np.array([(y[i:i + b] ** 2).mean(0).sum() for i in range(0, len(y) - b, b // 4)])
    each = -.691 + 10 * np.log10(p + 1e-12)
    heard = p[each > -70]
    if not len(heard):
        return -70.
    gate = -.691 + 10 * np.log10(heard.mean()) - 10
    return -.691 + 10 * np.log10(p[each > max(gate, -70)].mean())


def level(x, target):
    """a part brought to a loudness, measured while it plays"""
    p = weighted(x)
    b = SR // 5
    e = np.array([(p[i:i + b] ** 2).mean(0).sum() for i in range(0, len(p) - b, b)])
    if e.max() < 1e-10:
        return x
    return x * np.float32(db(target - (-.691 + 10 * np.log10(e[e > e.max() * .003].mean()))))


def limiter_gain(x, ceil=-1.2, look=.004, rel=.09):
    pk = in_blocks(lambda y: np.abs(S.resample_poly(y, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1), x)
    ahead, hop = int(look * SR), 16
    need = -20 * np.log10(minimum_filter1d(np.minimum(1, np.float32(db(ceil)) / np.maximum(pk, 1e-9)), 2 * ahead + 1)
                          [::hop].astype('f8'))
    r, out, e = np.exp(-hop / SR / rel), np.empty(len(need)), 0.
    for i, d in enumerate(need.tolist()):
        e = d if d > e else max(d, e * r)
        out[i] = e
    g = drawn(np.arange(len(out)) * hop, 10 ** (-out / 20), len(x))
    w = np.hanning(ahead + 2)[1:-1].astype('f4')
    return np.minimum(S.oaconvolve(g, w / w.sum(), 'same'), 1)[:, None]


def master(parts, target=-16.5):
    """one gain curve for all the parts: together they are the mastered song, alone each keeps its place. The parts
    are changed where they are; the mix is returned"""
    def mixed():
        out = np.zeros_like(next(iter(parts.values())))
        for v in parts.values():
            out += v
        return out

    def by(g):
        for v in parts.values():
            v *= g
    for k in parts:
        parts[k] = eq(parts[k], ('hp', 28), ('hs', 9000, 1.2, .6))
    by(np.float32(db(-20 - lufs(mixed()))))
    mix = mixed()
    by(comp_gain(eq(mix, ('hp', 90)), -20, 1.8, .03, .18))
    mix = mixed()
    g = db(target - lufs(mix))
    mix *= np.float32(g)
    more = db(target - lufs(mix * limiter_gain(mix)))
    mix *= np.float32(more)
    by(np.float32(g * more) * limiter_gain(mix))
    del mix
    top = max(np.abs(v).max() for v in parts.values())
    by(np.float32(min(1, db(-.8) / top)))                       # no part clips by itself
    return mixed()


def fade_out(x, secs=2.5):
    """the end of the song brought to silence"""
    n = min(len(x), int(secs * SR))
    x[-n:] *= (np.linspace(1, 0, n) ** 1.5)[:, None].astype('f4')
    return x

"""The band's players: they take chords and patterns, play them with a person's timing, and give back sound."""
import engine as E
import numpy as np
import plan as P
import shapes
from engine import SR, Track, both, comp, db, eq, level, limiter_gain, rev, sampled


class Chord:
    def __init__(self, text):
        self.root, self.quality, self.bass = P.chord(text)
        self.has = P.QUALITIES[self.quality]
        self.notes = [(self.root + n) % 12 for n in self.has]
        self.minor, self.dim = 3 in self.has, 6 in self.has
        self.third = 3 if self.minor else 5 if self.quality == 'sus4' else 2 if self.quality == 'sus2' else \
            0 if self.quality == '5' else 4
        self.fifth = 6 if self.dim else 7
        self.seventh = 10 if 10 in self.has else 11 if 11 in self.has else 9
        self.dominant = self.quality in ('7', '9')

    def colour(self, rich=True):
        """what keys play over a bass: without the root when the chord has enough of its own"""
        if self.dominant:
            return [(self.root + n) % 12 for n in ((4, 9, 10, 2) if rich else (4, 7, 10))]
        if self.quality in ('m7', 'm9', 'maj7'):
            return [(self.root + n) % 12 for n in (self.third, 7, self.seventh)]
        return self.notes[:4]

    def walk(self):
        """the steps a walking bass goes up by, over the root"""
        if self.quality == '5':
            return 0, 7, 12, 7
        return 0, self.third, self.fifth, self.seventh if self.seventh != 11 else 9


def low(pc, bottom):
    """the first such note at or above `bottom`"""
    return bottom + (pc - bottom) % 12


def voice(notes, last, lo, hi):
    """the notes as a chord between lo and hi, in the order closest to the last one"""
    notes, best = list(dict.fromkeys(notes)), None
    for s in range(lo, hi):
        if s % 12 in notes:
            v = [s]
            for p in sorted(notes, key=lambda p: (p - s) % 12)[1:]:
                v.append(low(p, v[-1] + 1))
            if v[-1] <= hi:
                cost = abs(np.mean(v) - (np.mean(last) if last else (lo + hi) / 2))
                if best is None or cost < best[0]:
                    best = cost, v
    return best[1]


class Human:
    """a slow drift around the beat with a little scatter, and touch that is never quite the same"""
    def __init__(self, seed):
        self.r, self.d = np.random.default_rng(seed), 0

    def t(self, s=.004):
        self.d = .9 * self.d + self.r.normal(0, s * .5)
        return self.d + self.r.normal(0, s * .6)

    def v(self, v, s=.05):
        return float(np.clip(v * (1 + self.r.normal(0, s)), .04, 1))


def until(events):
    """in a loop, only what is played before it starts again: not the last chord an arrangement ends a song with"""
    return [e for e in events if e[0] < E.LOOP['end']] if E.LOOP['frames'] else events


def after(events, a):
    """when the next note of one that plays a note at a time begins; in a loop the first follows the last"""
    if a + 1 < len(events):
        return events[a + 1][0]
    return events[0][0] + E.LOOP['frames'] / SR if E.LOOP['frames'] else float('inf')


class Guitar:
    """six strings, each one note at a time"""
    def __init__(self, kind, seed, mute=None):
        self.kind, self.mute, self.h, self.seed = kind, mute, Human(seed), seed
        self.s = [[] for _ in range(6)]

    def strum(self, t, shape, vel, dur, up=False, spread=.016, mute=False, only=None):
        notes = [(i, m) for i, m in enumerate(shape) if m is not None and (only is None or i in only)]
        if up:
            notes = notes[::-1][:4]
        t += self.h.t(.0045)
        n, w = max(1, len(notes) - 1), spread * self.h.r.uniform(.8, 1.25)
        for j, (i, m) in enumerate(notes):
            v = vel * (.9 if up else 1 - .12 * j / n)
            self.s[i].append((t + w * (j / n) ** .85, dur, m, self.h.v(v), mute))

    def pick(self, t, shape, string, vel, dur):
        """one string; the nearest that sounds when the shape does not use it"""
        i = min((i for i in range(6) if shape[i] is not None), key=lambda i: (abs(i - string), -i))
        self.s[i].append((t + self.h.t(.004), dur, shape[i], self.h.v(vel), False))

    def stop(self, t):
        for s in self.s:
            s.append((t, 0, None, 0, False))

    def render(self, secs):
        out = np.zeros(int(secs * SR), 'f4')
        for s in self.s:
            s = sorted(until(s), key=lambda e: e[0])
            for a, (t, dur, m, v, mute) in enumerate(s):
                if m is None:
                    continue
                d = min(dur, after(s, a) - t)
                if d < .01:
                    continue
                kind = self.mute if mute and self.mute else self.kind
                y = sampled(kind, self.seed).note(m, v, d, .02 if mute else .035, detune=self.h.r.normal(0, 1.5))
                i = int(t * SR)
                n = min(len(y), len(out) - i)
                if i >= 0 and n > 0:
                    out[i:i + n] += y[:n].mean(1)
        return E.looped(out)


class Bass:
    """one note at a time, with slides and dead notes"""
    def __init__(self, kind, seed):
        self.kind, self.h, self.seed, self.e = kind, Human(seed), seed, []

    def n(self, t, m, vel, dur, slide=0, dead=False):
        self.e.append((t + self.h.t(.003), dur, m, self.h.v(vel), slide, dead))

    def render(self, secs):
        out, e = Track(secs), sorted(until(self.e))
        for a, (t, d, m, v, slide, dead) in enumerate(e):
            d = min(d, after(e, a) - t)
            if d >= .015:
                y = sampled(self.kind, self.seed).note(m, v, min(d, .07) if dead else d, .03, slide=slide)
                out.add(t, both(y.mean(1, keepdims=True)), .5 if dead else 1)
        return E.looped(out.x)


class Keys:
    def __init__(self, seed):
        self.h, self.seed, self.e = Human(seed), seed, []

    def chord(self, t, notes, vel, dur, roll=.006):
        t += self.h.t(.004)
        for j, m in enumerate(sorted(notes)):
            self.e.append((t + abs(self.h.r.normal(0, roll)), dur, m,
                           self.h.v(vel * (1.06 if j == len(notes) - 1 else .95))))

    def n(self, t, m, vel, dur):
        self.e.append((t + self.h.t(.004), dur, m, self.h.v(vel)))

    def render(self, secs, width=.5, rel=.18):
        out = Track(secs)
        for t, d, m, v in until(self.e):
            y = sampled('piano', self.seed).note(m, v, d, rel)
            out.add(t, both(y), 1, np.clip((m - 62) / 40, -1, 1) * width)
        return E.looped(out.x)


class Organ:
    def __init__(self, seed):
        self.h, self.e = Human(seed), []

    def chord(self, t, notes, vel, dur):
        for m in notes:
            self.e.append((t + self.h.t(), dur, m, vel))

    def render(self, secs, bars, fast, drive=1.6, perc=0.):
        """fast: [(from, to)] in seconds, when the speaker spins"""
        def speed(t):
            return sum(((t >= a) & (t < b)).astype(float) for a, b in fast) if fast else 0 * t
        return E.organ(until(self.e), secs, bars, speed, drive, perc)


class Strings:
    LONG, OVER = 4.3, .5                        # a bow stroke is changed under the next one

    def __init__(self, seed):
        self.e, self.h, self.seed = [], Human(seed), seed

    def chord(self, t, notes, vel, dur):
        for m in notes:
            at, left = t, dur
            while left > self.LONG:
                self.e.append((at, self.LONG, m, vel))
                at, left = at + self.LONG - self.OVER, left - self.LONG + self.OVER
            self.e.append((at, left, m, vel))

    def render(self, secs):
        out = Track(secs)
        for t, d, m, v in until(self.e):
            for kind, pan, lo, hi, g in (('vc', .45, 36, 60, 1), ('vla', .15, 55, 72, .9), ('vln', -.45, 60, 88, 1)):
                if lo <= m <= hi:
                    y = sampled(kind, self.seed).note(m, v, d, .45, detune=self.h.r.normal(0, 3))
                    a = min(int(.12 * SR), len(y))
                    y[:a] *= (np.linspace(0, 1, a)[:, None] ** .7).astype('f4')
                    out.add(t - .13 + self.h.t(.01), both(y), g, pan)
        return E.looped(out.x)


class Hands:
    """hand percussion"""
    def __init__(self, seed):
        self.h, self.e = Human(seed), []

    def hit(self, t, name, vel, pan=0, cut=None, gain=1):
        self.e.append((t + self.h.t(.004), name, self.h.v(vel, .08), pan, cut, gain))

    def render(self, secs):
        out, turn = Track(secs), {}
        for t, name, v, pan, cut, g in sorted(until(self.e), key=lambda e: e[0]):
            turn[name] = turn.get(name, 0) + 1
            out.add(t, E.hand(name, v, turn[name], cut), g, pan)
        return E.looped(out.x)


class Kit(E.Drums):
    def __init__(self, secs, seed, lay=.005):
        super().__init__(secs, seed)
        self.h, self.lay = Human(seed + 50), lay            # lay: how late the backbeat falls

    def p(self, t0, step, **rows):
        """rows of a pattern: a digit is a hit 1..9, anything else a rest; `step` seconds apart, or a function"""
        at = step if callable(step) else (lambda i: i * step)
        for what, row in rows.items():
            for i, c in enumerate(row):
                if c.isdigit():
                    late = self.lay if what in ('s', 'r', 'x', 'b') else 0
                    self.hit(t0 + at(i) + late + self.h.t(.003), what, self.h.v(int(c) / 9, .06))

    def mix(self, room=.12, secs=.7, kick=1, snare=1, oh=.8, cym=.35, squash=.35):
        self.hits = [h for h in until(self.hits) if not (E.LOOP['plain'] and h[1] in ('c', 'c2'))]
        b, f4 = self.render(), np.float32
        o = eq(b.pop('oh'), ('hp', 130), ('pk', 420, -3, .8), ('hs', 7500, -4.5))
        far = o * f4(.35)                                    # what the room hears
        o *= f4(oh)
        for bus, bands, press, near, away in (
                ('kick', (('hp', 32), ('pk', 62, 5, 1.1), ('pk', 330, -7, .9), ('pk', 3600, 6, .9), ('lp', 11000)),
                 (-24, 4, .012, .09, 3), kick * 1.5, .25),
                ('snare', (('hp', 95), ('pk', 190, 3.5, 1), ('pk', 480, -3.5, 1), ('pk', 4800, 4, .8)),
                 (-26, 3.5, .010, .10, 4), snare * 1.5, 1.5 * snare),
                ('toms', (('hp', 60), ('pk', 105, 4, 1), ('pk', 420, -5, .9), ('pk', 4200, 4, .9)), None, 1, 1),
                ('cym', (('hp', 420), ('hs', 7000, -5)), None, cym, 0)):
            y = eq(b.pop(bus), *bands)
            if press:
                y = comp(y, *press)
            if away:
                far += y * f4(away)
            y *= f4(near)
            o += y
            del y
        d = o
        d += rev(eq(far, ('hp', 170)), secs, pre=.008, dark=6500, seed=11, early=1.2) * f4(room)
        del far, o
        d += f4(squash) * comp(d, -30, 6, .004, .11, 7)
        d *= np.float32(db(-16 - E.lufs(d)))
        return d * limiter_gain(d, -2.5, .0015, .05)            # the loudest hits rounded off, as tape would


# ------------------------------------------------------------------ rigs
def placed(mono, pan=0):
    t = Track(len(mono) / SR)
    t.add(0, both(mono[:, None]), 1, pan)
    return t.x


def crunch(g, secs, drive=6, pan=0, seed=0, **k):
    """a driven amp"""
    return placed(E.amp(E.steady(g.render(secs), .09), drive, seed=seed, **k), pan)


def clean(g, secs, pan=0, seed=3, drive=1.6):
    return placed(E.amp(E.steady(g.render(secs), .09), drive, bass=1, mid=-2, treble=3, bright=4, seed=seed, tight=70),
                  pan)


def acoustic(g, secs, pan):
    """two microphones on an acoustic guitar"""
    a = eq(both(g.render(secs)[:, None]), ('hp', 85), ('pk', 210, -3, .9), ('pk', 800, -5, .7), ('pk', 2600, .5, .9),
           ('hs', 7000, 2))
    a = comp(a * np.float32(.08 / (np.sqrt((a ** 2).mean()) + 1e-9)), -24, 2.5, .015, .15, 2)
    t = Track(secs)
    t.add(0, a, 1, pan)
    t.add(.011, eq(a, ('lp', 5000)), .35, -pan)
    return t.x


def bass_amp(b, secs, drive=1.5, top=0):
    """a round bass: gentle levelling, a little warmth, no fuzz"""
    x = E.steady(b.render(secs), .16)
    x = comp(eq(x, ('hp', 45), ('pk', 55, -4, .9), ('pk', 120, 2, .8), ('pk', 750, 1.5 + top, .8)), -20, 2.5, .02, .2,
             2)
    w = 1 + .25 * drive
    return eq(np.tanh(x * w) / w, ('lp', 3000)).astype('f4')


def upright(b, secs):
    return comp(eq(b.render(secs), ('hp', 42), ('pk', 55, -2, .9), ('pk', 110, 2, .8), ('pk', 280, -2, .9),
                   ('pk', 900, -1, .8), ('lp', 4000)), -24, 3.5, .008, .12, 4)


def bowed(s, secs, room=.28, die=2.4):
    return E.wet(eq(s.render(secs), ('hp', 100), ('pk', 2500, -1.5, .8)), room, die)


def grand(k, secs, room=.1, die=1.4, hp=85, air=4):
    return E.wet(eq(k.render(secs), ('hp', hp), ('pk', 300, -3, .8), ('hs', 3500, air)), room, die)


class Clock:
    """seconds from bars and beats. swing: where the second eighth falls in its beat"""
    def __init__(self, bpm, beats=4, swing=.5, lead=.14):
        self.b, self.n, self.swing, self.lead = 60 / bpm, beats, swing, lead

    def __call__(self, bar, beat=0.):
        k = np.floor(beat + 1e-9)
        f = beat - k
        f = f / .5 * self.swing if f <= .5 else self.swing + (f - .5) / .5 * (1 - self.swing)
        return self.lead + (bar * self.n + k + f) * self.b


def shape(c, kind, capo=0):
    return shapes.shape(c.root, c.quality, c.bass, kind, capo)


__all__ = ['Bass', 'Chord', 'Clock', 'Guitar', 'Hands', 'Human', 'Keys', 'Kit', 'Organ', 'Strings', 'acoustic', 'bass_amp',
           'bowed', 'clean', 'crunch', 'grand', 'level', 'low', 'placed', 'shape', 'upright', 'voice']

"""How the band plays each style: from a checked plan (plan.py) to its parts. An arrangement writes down what every
player does, bar by bar, in whatever key, tempo and chords the plan has, and gives back a way to render each part.
They come from the eight demo songs, whose sound was judged by ear: change a pattern only after listening to it."""
import engine as E
import numpy as np
import plan as P
from engine import SR, echo, eq, level, wet
from players import (Bass, Chord, Clock, Guitar, Hands, Keys, Kit, Organ, Strings, acoustic, bass_amp, bowed,
                     clean, crunch, grand, low, placed, shape, upright, voice)
from shapes import capo

LOW, MEDIUM, HIGH = range(3)
KINDS = ('intro', 'verse', 'chorus', 'bridge', 'solo', 'outro')
TAIL = 7                                        # seconds for the last chord
SETTLE = 8                                      # seconds a loop goes round before it is taken: rooms and compressors
BEFORE = .008                                   # it is taken from just before its first beat, which is played by hand
SEAM = .06                                      # its end becomes, over this long, what came before its start


class Bar:
    """one bar: which, of what section, its one or two chords and what comes after"""
    def __init__(self, section, kind, energy, i, n, again, chords):
        self.section, self.kind, self.energy, self.i, self.n, self.again = section, kind, energy, i, n, again
        self.chords, self.next, self.b = chords, None, 0
        self.last = i == n - 1
        self.high, self.low = energy == HIGH, energy == LOW

    def at(self, beat, beats=4):
        """the chord sounding on a beat"""
        return self.chords[0] if len(self.chords) == 1 or beat < beats / 2 else self.chords[1]

    def halves(self, beats=4):
        """[(chord, its first beat, its beats, the chord after it)]"""
        if len(self.chords) == 1:
            return [(self.chords[0], 0, beats, self.next)]
        a, b = self.chords
        return [(a, 0, beats // 2, b), (b, beats // 2, beats // 2, self.next)]


class Song:
    def __init__(self, plan, stronger=None):
        self.plan, self.loop = plan, P.is_loop(plan)
        minor = plan['mode'] == 'minor'
        self.home = Chord(plan['tonic'] + ('m7' if minor else '7') if plan['style'] in P.BLUES
                          else plan['tonic'] + ('m' if minor else ''))
        by_name = {s['name']: s for s in plan['sections']}
        self.bars, seen = [], {}
        for k, name in enumerate(plan['order']):
            s = by_name[name]
            energy = P.ENERGY.index(stronger or s['energy'])
            kind = next((x for x in KINDS if x in name.lower()), 'chorus' if energy == HIGH else 'verse')
            for i, text in enumerate(s['bars']):
                self.bars.append(Bar(k, kind, energy, i, len(s['bars']), seen.get(name, 0),
                                     [Chord(c) for c in text.split()]))
            seen[name] = seen.get(name, 0) + 1
        for b, bar in enumerate(self.bars):
            bar.b = b
            bar.next = self.bars[b + 1].chords[0] if b + 1 < len(self.bars) else \
                self.bars[0].chords[0] if self.loop else self.home
            if self.loop and len(self.bars) < 8:
                bar.last = False                        # no fill in what comes round every few seconds
        self.n = len(self.bars)
        E.LOOP.update(frames=P.loop_frames(plan, SR) if self.loop else 0, end=0., plain=self.n < 8)
        self.capo = capo(P.PC[plan['tonic']], plan['mode'])

    def length(self, clock, tail=TAIL):
        """seconds of sound to make: the song and its last chord, or a loop until it has settled and once more"""
        if not self.loop:
            return clock(self.n) + tail
        E.LOOP['end'], once = clock(self.n) - .03, E.LOOP['frames']
        self.start = int((clock(0) - BEFORE) * SR) + int(np.ceil(SETTLE * SR / once)) * once
        return (self.start + once + SR // 2) / SR

    def over(self, bar):
        """nothing comes after this bar"""
        return bar.b + 1 == self.n and not self.loop

    def once_round(self, x):
        """the loop itself, from a sound made of many: it can follow itself"""
        a, n, m = self.start, E.LOOP['frames'], min(int(SEAM * SR), E.LOOP['frames'] // 8)
        out, w = x[a:a + n].copy(), np.linspace(0, 1, m, dtype='f4')[:, None]
        out[-m:] = out[-m:] * (1 - w) + x[a - m:a] * w
        return out

    def seed(self, k):
        return k + 101 * self.plan['seed']

    def has(self, part):
        return part in self.plan['parts']

    def loud(self, clock, early=1.):
        """[(from, to)] in seconds of the sections played strongly: when the organ's speaker spins"""
        if self.loop:
            return [(-1, 1e9)] if self.bars[0].high else []
        out = []
        for bar in self.bars:
            if bar.high and bar.i == 0:
                out.append((clock(bar.b) - early, clock(bar.b + bar.n) - early))
        return out


def scaled(bars, high, medium=None, lowest=None):
    medium = high * .85 if medium is None else medium
    return (medium * .85 if lowest is None else lowest, medium, high)[bars.energy]


# ------------------------------------------------------------------ players any style can call on
def organ_holds(o, s, C, vel=(.4, .55, .9), lo=57, bass=True):
    last = None
    for bar in s.bars:
        if bar.kind == 'intro' and bar.low:
            continue
        for c, at, beats, _ in bar.halves(C.n):
            last = voice(c.notes, last, lo, lo + 15)
            o.chord(C(bar.b, at), last, vel[bar.energy], beats * C.b - .03)
            if bass:
                o.chord(C(bar.b, at), [low(c.root, 45)], vel[bar.energy] * .66, beats * C.b - .03)


def strings_hold(st, s, C, vel=(.4, .5, .78), quiet=False):
    last = None
    for bar in s.bars:
        if bar.low and not quiet and bar.kind != 'outro':
            continue
        for c, at, beats, _ in bar.halves(C.n):
            last = voice(c.notes[:3], last, 60, 76)
            st.chord(C(bar.b, at), [low(c.bass, 40)] + last, vel[bar.energy], beats * C.b * 1.02)


def shaker(h, s, C):
    for bar in s.bars:
        if bar.kind == 'intro' and bar.low:
            continue
        for e in range(8):
            h.hit(C(bar.b, e / 2), 'soft_down' if e % 2 == 0 else 'soft_up',
                  (.62 if e in (2, 6) else .42) * (1.1 if bar.high else 1), -.4, gain=.7)
        if bar.high:
            for x in (1, 3):
                h.hit(C(bar.b, x), 'tambourine', .5, .45, gain=.5)


def ends(s, C, kit=None, bass=None, bottom=28, keys=None, o=None, st=None):
    """the last chord, left to ring"""
    t, c = C(s.n), s.home
    if kit:
        kit.p(t, C.b, k='9', c='8')
    if bass:
        bass.n(t, low(c.root, bottom), .8, 5)
    if keys:
        keys.chord(t, [low(c.root, 31), low(c.root, 43)] + voice(c.colour(), None, 60, 76), .6, 6, .018)
    if o:
        o.chord(t, voice(c.colour(), None, 57, 72), .6, 4.4)
    if st:
        st.chord(t, [low(c.root, 40)] + voice(c.notes[:3], None, 60, 76), .5, 5)
    return t


def step_to(a, b):
    """a note that leads from a to b"""
    if a == b:
        return a
    return b - 1 if b > a else b + 1


# ------------------------------------------------------------------ slow rock
def slow_rock(s):
    C = Clock(s.plan['bpm'])
    B, secs = C.b, s.length(C)
    kit, bass = Kit(secs, s.seed(3), .009), Bass('bass', s.seed(4))
    pick, g1, g2 = Guitar('green', s.seed(1)), Guitar('black', s.seed(2), 'blackm'), Guitar('green', s.seed(3), 'greenm')
    keys, o, st, hands = Keys(s.seed(6)), Organ(s.seed(9)), Strings(s.seed(31)), Hands(s.seed(8))
    last = None
    for bar in s.bars:
        b, i = bar.b, bar.i
        t, odd = C(b), i % 2
        soft_intro = bar.kind == 'intro' and not bar.high
        for e, k in enumerate((-1, 3, 4, 5, 4, 3, 4, 3)):                       # the chord, a string at a time
            sh = shape(bar.at(e / 2), 'open', s.capo)
            string = k if k > 0 else next(j for j in range(6) if sh[j] is not None)
            if len(bar.chords) == 2 and e == 4:
                string = next(j for j in range(6) if sh[j] is not None)
            pick.pick(C(b, e / 2), sh, string, (.62 if e == 0 else .5 if e % 4 == 0 else .42) + .08 * bar.high, B * 2.6)
        if soft_intro:
            if i >= bar.n - 2:
                kit.p(t, B / 2, hf='..4...4.')
            if bar.last:
                kit.p(t, B / 4, t1='............67..', t3='..............78', s='..........4.....')
        elif not bar.high:
            hat = '6.3.5.3.6.3.....' if bar.last else '6.3.5.3.6.3.5.3.'
            kit.p(t, B / 4, k='8......57.......' if odd else '8.......7.6.....', hs=hat)
            kit.p(t, B / 4, **{'x' if bar.low else 's': '....7.......7.56' if bar.last else '....7.......7...'})
            if bar.last:
                kit.p(t, B / 4, t1='.............7..', t2='..............7.', t3='...............8')
        else:
            ride = bar.again and bar.section >= s.bars[-1].section - 2
            kit.p(t, B / 4, k='9.....6.8......6' if odd else '9.....6.8.6.....',
                  r='....9.......8.89' if bar.last else '....9.......9...')
            if ride:
                kit.p(t, B / 4, db='6...6...6...6...', d='..4...4...4...4.')
            else:
                kit.p(t, B / 4, hq='6...5...6...5...', hl='..4...4...4...4.')
            if bar.last:
                kit.p(t, B / 4, t1='........88......', t2='..........88....', t3='............8888')
        if i == 0 and bar.kind != 'intro':
            kit.p(t, B, c='9' if not bar.low else '6')
        if bar.high and i == 4:
            kit.p(t, B, c2='8')
        for c, at, beats, after in bar.halves():
            root, then = low(c.bass, 28), low(after.bass, 28)
            up = (then + (-2 if then > root else 2)) if abs(then - root) > 2 else (root + then) // 2
            if soft_intro:
                if i >= bar.n - 2:
                    bass.n(C(b, at), root, .6, B * beats * .97)
            elif not bar.high:
                bass.n(C(b, at), root, .72, B * 1.4)
                bass.n(C(b, at + 1.5), root if beats == 4 else up, .5, B * .45)
                if beats == 4:
                    bass.n(C(b, 2), root, .66, B * 1.3)
                    bass.n(C(b, 3.5), up, .55, B * .45)
            else:
                for e in range(beats * 2):
                    m = up if e == beats * 2 - 1 else root + 7 if e == 6 and root + c.fifth < 45 and not c.dim else root
                    bass.n(C(b, at + e / 2), m, .85 if e % 2 == 0 else .7, B * .47)
        if bar.high:
            for g, v in ((g1, .8), (g2, .82)):
                for x, up, a, d in ((0, 0, 1, 1.45), (1.5, 1, .8, .45), (2, 0, .92, 1.4), (3.5, 1, .75, .5)):
                    g.strum(C(b, x), shape(bar.at(x), 'full'), v * a, B * d, up=bool(up))
        elif bar.energy == MEDIUM and not soft_intro and (bar.again or bar.kind in ('solo', 'bridge')):
            for g in (g1, g2):
                for e in range(8):
                    g.strum(C(b, e / 2), shape(bar.at(e / 2), 'power'), .62 if e % 4 == 0 else .5, B * .4, mute=True,
                            spread=.006)
        for c, at, beats, _ in bar.halves():
            last = voice(c.notes, last, 60, 76)
            if bar.high:
                for x in range(beats):
                    keys.chord(C(b, at + x), last + ([low(c.root, 36)] if x == 0 else []), .62 if x % 2 else .72,
                               B * 1.02)
            elif bar.again or bar.kind in ('outro', 'bridge', 'solo') or not s.has('organ'):
                keys.chord(C(b, at), [low(c.root, 43)] + last, .42, B * beats * .97, .012)
    organ_holds(o, s, C, (.45, .55, .9))
    strings_hold(st, s, C)
    shaker(hands, s, C)
    t = ends(s, C, kit, bass, keys=keys, o=o, st=st)
    pick.strum(t, shape(s.home, 'open', s.capo), .6, 6, spread=.09)
    for g in (g1, g2):
        g.stop(t)

    def guitars():
        out = level(echo(E.chorus(clean(pick, secs)), B * .75, .3, .16), -22)
        if any(g1.s):
            out += level(crunch(g1, secs, 7, -.75, 1), -20.5)
            out += level(crunch(g2, secs, 6, .75, 2, mid=1), -20.5)
        return wet(out, .10, 1.8)
    return dict(
        drums=lambda: level(kit.mix(room=.20, secs=1.3), -15),
        percussion=lambda: level(wet(hands.render(secs), .12, 1.2), -28),
        bass=lambda: level(bass_amp(bass, secs), -18),
        guitar=guitars,
        organ=lambda: level(wet(o.render(secs, (8, 6, 8, 4, 0, 0, 0, 0, 1), s.loud(C)), .18, 2.0), -25),
        piano=lambda: level(grand(keys, secs, .16, 2.0, 90, 2), -23),
        strings=lambda: level(bowed(st, secs), -24))


# ------------------------------------------------------------------ rock
def rock(s):
    C = Clock(s.plan['bpm'])
    B, secs = C.b, s.length(C)
    kit, bass = Kit(secs, s.seed(13), .004), Bass('bass', s.seed(4))
    g1, g2, g3 = Guitar('black', s.seed(5), 'blackm'), Guitar('green', s.seed(6), 'greenm'), Guitar('green', s.seed(7))
    keys, o, st, hands = Keys(s.seed(6)), Organ(s.seed(10)), Strings(s.seed(31)), Hands(s.seed(8))
    last = None
    build = '6.5.6.5.6.5.6.5.', '7.6.7.6.7.6.7.6.'
    for bar in s.bars:
        b, i = bar.b, bar.i
        t, odd, intro = C(b), i % 2, bar.kind == 'intro'
        rising = bar.kind == 'bridge' and i >= bar.n // 2 and bar.n >= 4 and not bar.high
        if intro:
            if i >= bar.n // 2:
                kit.p(t, B / 4, k='8...8...8...8...', hs='5.4.5.4.5.4.5.4.')
            if bar.last:
                kit.p(t, B / 4, s='........67788899')
        elif rising:
            kit.p(t, B / 4, k='8...8...8...8...', t3=build[i >= bar.n - 2] if not bar.last else '7.6.7.6.........',
                  s='........66778899' if bar.last else '................')
        elif bar.kind == 'bridge' and not bar.high or bar.low:
            kit.p(t, B / 4, k='8.......8.......', x='....7.......7...', d='6...5...6...5...', hf='....4.......4...')
        elif not bar.high:
            kit.p(t, B / 4, k='9.....8.8.....7.' if odd else '9...3...8.8.....',
                  r='....8.......8.88' if bar.last else '....8.......8...',
                  hs='7.5.6.5.7.......' if bar.last else '7.5.6.5.7.5.6.5.')
            if bar.last:
                kit.p(t, B / 4, t1='..............8.', t3='...............8')
        else:
            kit.p(t, B / 4, k='9.....8.8...3...' if odd else '9...3.8.8.....8.',
                  r='....9...8.8.9988' if bar.last else '....9.......9...')
            if bar.again > 1 or bar.kind == 'solo':
                kit.p(t, B / 4, d='7.4.7.4.7.4.7.4.')
            else:
                kit.p(t, B / 4, hq='6...5...6...5...', hl='..4...4...4...4.')
            if bar.last:
                kit.p(t, B / 4, t1='........8.......', t2='..........8.....')
        if i == 0 and not intro and not bar.low:
            kit.p(t, B, c='9')
        if bar.high and i == 4:
            kit.p(t, B, c2='8')
        if not intro or i >= bar.n // 2:
            soft = .85 if bar.low else 1
            for c, at, beats, after in bar.halves():
                root, then = low(c.bass, 28), low(after.bass, 28)
                for e in range(beats * 2):
                    m = root
                    if e == beats * 2 - 1 and then != root and then - 1 >= 28:
                        m = then - 1
                    elif e == 5 and bar.high and root + 7 <= 43 and not c.dim:
                        m = root + 7
                    bass.n(C(b, at + e / 2), m, (.86 if e % 2 == 0 else .72) * soft, B * .46)
        for g, a in ((g1, 1), (g2, 1.03)):
            if bar.high:
                for x, up, v, d in ((0, 0, .9, 1.4), (1.5, 1, .7, .45), (2, 0, .85, .9), (3, 0, .8, .45),
                                    (3.5, 1, .72, .45)):
                    g.strum(C(b, x), shape(bar.at(x), 'full'), v * a, B * d, up=bool(up), spread=.012)
            elif rising:
                for e in range(8):
                    g.strum(C(b, e / 2), shape(bar.at(e / 2), 'power'), min(.9, .5 + .045 * (i + 1)) * a, B * .35,
                            mute=not bar.last, spread=.005)
            elif bar.kind == 'bridge' or bar.low and not intro:
                for c, at, beats, _ in bar.halves():
                    g.strum(C(b, at), shape(c, 'full'), .6 * a, B * beats * .97, spread=.03)
            else:                                       # the riff: palm mutes, accents pushed off the beat
                row = 'X.mXmXXm' if i % 4 == 3 else 'X.mXm.Xm'
                for e, x in enumerate(row):
                    sh = shape(bar.at(e / 2), 'power')
                    if x == 'X':
                        g.strum(C(b, e / 2), sh, .86 * a, B * (.95 if row[(e + 1) % 8] == '.' else .47), spread=.007)
                    elif x == 'm':
                        first = next(j for j in range(6) if sh[j] is not None)
                        g.strum(C(b, e / 2), sh, .6 * a, B * .3, mute=True, spread=.005, only=(first, first + 1))
        if not intro and not bar.high and (bar.again or bar.kind == 'bridge') or bar.high and bar.again > 1:
            for e, string in enumerate((3, 5, 4, 5, 3, 5, 4, 5)):               # a cleaner guitar rings above
                g3.pick(C(b, e / 2), shape(bar.at(e / 2), 'ring'), string, .5 if e % 4 else .62, B * 1.6)
        for c, at, beats, _ in bar.halves():
            last = voice(c.notes, last, 60, 76)
            if bar.high or bar.kind in ('bridge', 'solo'):
                o.chord(C(b, at), last, .8 if bar.high else .55, B * beats * .985)
            if not intro:
                step = .5 if bar.high else 1
                for x in np.arange(0, beats, step):
                    keys.chord(C(b, at + x), last + ([low(c.root, 36)] if x == 0 else []),
                               scaled(bar, .72, .58) * (1 if x % 1 == 0 else .85), B * step * .92)
    strings_hold(st, s, C)
    shaker(hands, s, C)
    t = ends(s, C, kit, bass, keys=keys, o=o, st=st)
    for g in (g1, g2):
        g.strum(t, shape(s.home, 'full'), .95, 4.5, spread=.02)
    g3.stop(t - .02)

    def guitars():
        out = level(crunch(g1, secs, 9, -.8, 1, mid=1), -20)
        out += level(crunch(g2, secs, 8, .8, 2, treble=1), -20)
        if any(len(x) > 1 for x in g3.s):
            out += level(echo(clean(g3, secs, .1, drive=2.5), B * .75, .25, .2), -27)
        return wet(out, .06, 1.1)
    return dict(
        drums=lambda: level(kit.mix(room=.12, secs=.9), -14.5),
        percussion=lambda: level(wet(hands.render(secs), .1, .9), -29),
        bass=lambda: level(bass_amp(bass, secs, 1, -4), -17.5),
        guitar=guitars,
        organ=lambda: level(wet(o.render(secs, (8, 8, 8, 5, 0, 3, 0, 0, 3), s.loud(C, .5), 2.2), .12, 1.4), -25.5),
        piano=lambda: level(grand(keys, secs, .08, 1.1, 110, 5), -24),
        strings=lambda: level(bowed(st, secs, .2, 1.8), -25))


# ------------------------------------------------------------------ slow blues, in twelve
def slow_blues(s):
    C = Clock(s.plan['bpm'])
    B, secs = C.b, s.length(C)
    kit, bass, g = Kit(secs, s.seed(23), .014), Bass('bass', s.seed(4)), Guitar('green', s.seed(8))
    keys, o, st, hands = Keys(s.seed(6)), Organ(s.seed(12)), Strings(s.seed(31)), Hands(s.seed(8))
    lp = lo = None

    def at(b, k):                                       # k: a third of a beat
        return C(b) + k * B / 3
    for bar in s.bars:
        b, i, odd = bar.b, bar.i, bar.i % 2
        intro, turn = bar.kind == 'intro', i % 12 == 11 or bar.last
        strong = scaled(bar, .85, .62, .5)
        if intro and not bar.high and bar.n <= 4:
            if bar.last:
                kit.p(at(b, 0), B / 3, s='.........467', k='7..5........', hs='5.45.45.4...')
        else:
            row = dict(d='6.46.46.46.4' if odd else '644644644644') if bar.high else dict(hs='645545645545')
            kit.p(at(b, 0), B / 3, k='8.....7....5' if odd else '8....57.....',
                  s='...9..2..9.2' if bar.high else '...7.....7.2', **row)
            if bar.high:
                kit.p(at(b, 0), B / 3, hf='...4.....4..')
            if i % 12 == 3 or turn:
                kit.p(at(b, 0), B / 3, t1='.........67.', t3='...........8',
                      s='.....2...667' if turn else '............')
            if i == 0:
                kit.p(at(b, 0), B, c='9' if bar.high else '7')
            if i == 4 and bar.high:
                kit.p(at(b, 0), B, c2='7')
        for h, (c, beat, beats, after) in enumerate(bar.halves()):
            o0, steps = beat * 3, beats * 3
            root, then = low(c.bass, 28), low(after.bass, 28)
            third, fifth = root + c.third, root + c.fifth if root < 38 else root + c.fifth - 12
            if not intro or bar.last or bar.n > 4:          # dotted quarters, with a pick-up into the next bar
                near = then + 1 if then + 1 != fifth else then - 1
                if beats == 4:
                    walk = [root, third, fifth, near]
                    if i % 4 == 2:
                        walk = [root, root + 12 if root < 33 else fifth, root + 10 if root < 34 else third, then + 1]
                else:
                    walk = [root, near]
                for j, m in enumerate(walk):
                    bass.n(at(b, o0 + 3 * j), m, .7 if j % 2 else .8, B * .93)
                if beats == 4:
                    bass.n(at(b, 11), then - 1 if then > 28 else then + 2, .5, B * .28)
            lo = voice(c.colour(), lo, 57, 73)
            if not intro:
                o.chord(at(b, o0), lo, strong * (1.1 if i % 12 in (4, 8, 9) else 1), beats * B - .05)
                for k in (3, 9) if beats == 4 else (3,):
                    g.strum(at(b, o0 + k), shape(c, 'chop'), .62 if bar.low else .72, B * (.5 if bar.high else .20),
                            spread=.012)
                    if not bar.low:
                        g.strum(at(b, o0 + k) + B * 2 / 3, shape(c, 'chop'), .4, B * .18, up=True)
            elif not s.has('piano'):
                g.strum(at(b, o0), shape(c, 'chop'), .6, B * beats * .9, spread=.03)
            lp = voice(c.colour(), lp, 60, 77)
            if intro or not bar.low:                    # triplets, or chords held under the first chorus
                for k in range(steps):
                    if bar.energy != MEDIUM or intro or k % 3 != 1:
                        keys.chord(at(b, o0 + k), lp, (.46 if k % 3 else .62) * (1.1 if bar.high else 1), B / 3 * .95,
                                   .004)
                keys.chord(at(b, o0), [low(c.root, 36), low(c.root, 48)], .55, beats * B * .95)
            else:
                keys.chord(at(b, o0), [low(c.root, 43)] + lp, .45, beats * B * .9, .012)
                if h == 0 and i % 12 in (3, 7) and beats == 4:      # an answer at the end of a phrase
                    top = low(s.home.root, 69)
                    for k, m, v in ((6, 12, .5), (7, 10, .45), (8, 7, .5), (9, 5 if s.home.minor else 6, .4),
                                    (10, 7, .5), (11, s.home.third, .55)):
                        keys.n(at(b, k), top + m if top + m < 86 else top + m - 12, v, B * .4)
    strings_hold(st, s, C)
    shaker(hands, s, C)
    t = ends(s, C, None, bass, keys=keys, o=o, st=st)
    kit.p(t - B, B / 3, s='667')
    kit.p(t, B, k='9', c='9')
    g.strum(t, shape(s.home, 'chop'), .7, 5, spread=.05)
    return dict(
        drums=lambda: level(kit.mix(room=.22, secs=1.2, kick=.8, snare=.9), -17),
        percussion=lambda: level(wet(hands.render(secs), .12, 1.2), -31),
        bass=lambda: level(bass_amp(bass, secs, .8), -18),
        guitar=lambda: level(wet(clean(g, secs, -.45, drive=2.6), .14, 1.7), -24),
        organ=lambda: level(wet(o.render(secs, (8, 8, 8, 3, 0, 1, 0, 2, 4), s.loud(C, 1.5), 1.8, .25), .16, 1.8), -22.5),
        piano=lambda: level(grand(keys, secs, .13, 1.6, 80, 4), -20.5),
        strings=lambda: level(bowed(st, secs), -26))


# ------------------------------------------------------------------ shuffle
def boogie(c, up):
    """root and fifth, then root and sixth, on two low strings"""
    string = 0 if (c.root - 40) % 12 <= 4 else 1
    root = low(c.root, 40 if string == 0 else 45)
    out = [None] * 6
    out[string], out[string + 1] = root, root + (c.fifth if not up else 10 if c.minor else 9)
    return tuple(out)


ANSWERS = (((1, 0), (1.5, 3), (2, 4), (2.5, 7), (3, 10), (3.5, 7)), ((1, 12), (1.5, 10), (2, 7), (2.5, 6), (3, 5), (3.5, 3)),
           ((1, 0), (1.5, 3), (2, 4), (2.5, 0), (3, -2), (3.5, -5)), ((1, -8), (1.5, -5), (2, -2), (2.5, 0), (3, 3), (3.5, 4)))


def answer(keys, s, C, bar, vel):
    """the piano alone while the band stops"""
    top = low(s.home.root, 70)
    for q, m in ANSWERS[bar.i % 4]:
        if s.home.minor and m in (4, -8):
            m -= 1
        keys.n(C(bar.b, q), top + m, vel, C.b * .5)


def stops(s, bar):
    """the band hits the first beat only, four bars into a twelve-bar bridge"""
    return bar.kind == 'bridge' and bar.i < 4 and bar.n >= 8 and s.has('piano')


def shuffle_blues(s):
    C = Clock(s.plan['bpm'], swing=.655)
    B, secs = C.b, s.length(C)
    kit, bass = Kit(secs, s.seed(33), .007), Bass('bass', s.seed(4))
    g1, g2 = Guitar('black', s.seed(9), 'blackm'), Guitar('green', s.seed(11))
    keys, o, st, hands = Keys(s.seed(6)), Organ(s.seed(14)), Strings(s.seed(31)), Hands(s.seed(8))
    lp = lo = None

    def e8(i):
        return C(0, i / 2) - C(0)
    for bar in s.bars:
        b, i, t, stop = bar.b, bar.i, C(bar.b), stops(s, bar)
        if stop:
            kit.p(t, e8, k='9.......', r='9.......', c='7.......' if i == 0 else '........', hf='..4.4.4.')
        else:
            kit.p(t, e8, k='8...8..5' if i % 2 else '8..58..5', r='..8..788' if bar.last else '..8...8.', s='.1...1..',
                  **{'d' if bar.high else 'hs': '7.647.64'})
            if bar.high:
                kit.p(t, e8, hf='..4...4.')
            if i == 0:
                kit.p(t, B, c='8' if not bar.low else '6')
            if bar.last:
                kit.p(t, e8, t1='....6...', t3='.....7..')
        for c, at, beats, after in bar.halves():
            root, then = low(c.bass, 28), low(after.bass, 28)
            if stop:
                bass.n(t, root, .9, B * .6)
            else:
                box = [root + n for n in c.walk()]
                if beats == 2:
                    box = [root, root + c.third if at == 0 else step_to(root, then)]
                elif then != root:
                    box[3] = then + 1 if abs(then + 1 - box[2]) < 8 else then - 1
                elif b % 2:
                    box = [root + 12 if root + 12 <= 45 else root + 10, box[3], box[2], box[1]]
                for j, m in enumerate(box):
                    bass.n(C(b, at + j), m, .84, B * (.62 if j % 2 else .9))
                    if j % 2 == 0:
                        bass.n(C(b, at + j + .5), m, .5, B * .22, dead=j == 2)
            for j in range(1 if stop else beats * 2):
                g1.strum(C(b, at + j / 2), boogie(c, (j // 2) % 2), .55 if j % 2 else .74, B * (.28 if j % 2 else .56),
                         spread=.005)
            if not stop and (not bar.low or bar.again):
                for q in (1, 3) if beats == 4 else (1,):
                    g2.strum(C(b, at + q), shape(c, 'chop'), .7, B * .16, spread=.008)
            lp, lo = voice(c.colour(b % 2 == 0), lp, 60, 76), voice(c.colour(), lo, 59, 74)
            if stop:
                keys.chord(t, lp + [low(c.root, 36)], .85, B * .4)
            elif bar.high or bar.kind == 'solo':
                for q in range(beats * 2):
                    keys.chord(C(b, at + q / 2), lp, .5 if q % 2 else .66, B * .24)
                keys.chord(C(b, at), [low(c.root, 36), low(c.root, 48)], .6, B * .8)
            else:
                for q in np.arange(.5, beats, 1):
                    keys.chord(C(b, at + q), lp, .55 if not bar.low else .46, B * .2)
            if not stop and (bar.high or not s.has('piano')):
                o.chord(C(b, at), lo, scaled(bar, .7, .55), B * beats - .04)
        if stop:
            answer(keys, s, C, bar, .72)
    strings_hold(st, s, C)
    shaker(hands, s, C)
    t = ends(s, C, kit, bass, keys=keys, o=o, st=st)
    for g in (g1, g2):
        g.strum(t, shape(s.home, 'chop'), .85, 4, spread=.02)
    return dict(
        drums=lambda: level(kit.mix(room=.12, secs=.7), -15.5),
        percussion=lambda: level(wet(hands.render(secs), .1, .9), -30),
        bass=lambda: level(bass_amp(bass, secs, .8, -4), -17.5),
        guitar=lambda: wet(level(crunch(g1, secs, 3.2, -.6, 4, mid=1), -20.5) +
                           level(clean(g2, secs, .65, drive=2.8), -25), .07, 1.0),
        organ=lambda: level(wet(o.render(secs, (8, 8, 8, 2, 0, 0, 0, 2, 4), s.loud(C), 2, .2), .1, 1.2), -26),
        piano=lambda: level(grand(keys, secs, .08, 1.0, 85, 5), -21.5),
        strings=lambda: level(bowed(st, secs, .2, 1.6), -27))


# ------------------------------------------------------------------ jump blues
def jump_blues(s):
    C = Clock(s.plan['bpm'], swing=.635)
    B, secs = C.b, s.length(C)
    kit, bass = Kit(secs, s.seed(43), .002), Bass('up', s.seed(4))
    g, g1 = Guitar('green', s.seed(12), 'greenm'), Guitar('black', s.seed(13), 'blackm')
    keys, o, st, hands = Keys(s.seed(6)), Organ(s.seed(16)), Strings(s.seed(31)), Hands(s.seed(8))
    rnd, lp = np.random.default_rng(s.seed(8)), None

    def e8(i):
        return C(0, i / 2) - C(0)

    def deep(pc):
        m = low(pc, 31)
        return m if m <= 40 else m - 12
    for bar in s.bars:
        b, i, t, stop = bar.b, bar.i, C(bar.b), stops(s, bar)
        if stop:
            kit.p(t, e8, k='9.......', r='9.......', hf='..4...4.')
        else:
            kit.p(t, e8, hf='..5...5.', k='5...5..6' if i % 4 == 3 else '5...5...', s='.1...1..' if bar.high else '..7...7.',
                  **{'hs' if bar.low else 'd': '7.746.74'})
            if bar.high:
                kit.p(t, e8, r='..8...8.')
            if i == 0 and bar.kind != 'intro':
                kit.p(t, B, c='8')
            if bar.last:
                kit.p(t, e8, r='....7788' if bar.high else '....6.78', t1='.....7..')
            if i % 12 == 7:
                kit.p(t, e8, t1='.....6..', t3='......7.')
        turn = (b + int(rnd.integers(0, 2))) % 4
        for c, at, beats, after in bar.halves():
            root, then = deep(c.bass), deep(after.bass)
            if stop:
                bass.n(t, root, .9, B * .5)
            else:                                       # four to the bar, with a note that leads on
                up = [root + n for n in c.walk()]
                walk = (up, [root, up[2], up[1], root + 2], [root + 12 if root + 12 <= 45 else root, up[3], up[2], up[1]],
                        [root, up[1], root + 5, root + (6 if not c.minor else 7)])[turn][:beats]
                if then != root:
                    walk[-1] = then + 1 if abs(then + 1 - walk[-2]) <= abs(then - 1 - walk[-2]) else then - 1
                for j, m in enumerate(walk):
                    bass.n(C(b, at + j), m, .88 if j % 2 else .82, B * .92)
            chop, stab = shape(c, 'chop'), shape(c, 'stab')
            if stop:
                g.strum(t, chop, .8, B * .3)
                g1.strum(t, stab, .85, B * .3)
            else:
                for j in range(beats):
                    g.strum(C(b, at + j), chop, .6 if j % 2 else .45, B * (.30 if j % 2 else .22), spread=.008)
                if bar.energy and i % 2 == 0 and at == 0:
                    g1.strum(t, stab, .75, B * .8, spread=.006)
                    g1.strum(C(b, 1.5), stab, .82, B * .3, spread=.006)
                elif bar.high and at + beats == 4:
                    g1.strum(C(b, 3.5), stab, .7, B * .3, spread=.006)
            lp = voice(c.colour(False), lp, 60, 76)
            if stop:
                keys.chord(t, [low(c.root, 31), low(c.root, 43)] + lp, .85, B * .4)
            else:
                if bar.high or bar.kind == 'solo':
                    line = (0, c.third, c.fifth, 9 if not c.minor else 10, 10, 9 if not c.minor else 10, c.fifth, c.third)
                    for j in range(beats * 2):
                        keys.n(C(b, at + j / 2), low(c.root, 36) + line[j], .58, B * .42)
                for q in (0, 1.5, 2.5, 3.5) if i % 2 == 0 else (.5, 1.5, 3):
                    if at <= q < at + beats:
                        keys.chord(C(b, q), lp, .7 if bar.energy else .58, B * .28)
                o.chord(C(b, at), lp, scaled(bar, .7), B * beats * .6)
        if stop:
            answer(keys, s, C, bar, .75)
    strings_hold(st, s, C)
    shaker(hands, s, C)
    t = ends(s, C, kit, bass, 31, keys=keys, o=o, st=st)
    for x in (g, g1):
        x.strum(t, shape(s.home, 'chop'), .85, 4, spread=.012)
    return dict(
        drums=lambda: level(kit.mix(room=.14, secs=.6, kick=.45, oh=.95), -17),
        percussion=lambda: level(wet(hands.render(secs), .1, .8), -31),
        bass=lambda: level(upright(bass, secs), -17),
        guitar=lambda: wet(echo(level(clean(g, secs, -.55, drive=2.0), -23) +
                                (level(clean(g1, secs, .55, seed=6, drive=3.4), -23) if any(g1.s) else 0), .115, .1, .18),
                           .08, .9),
        organ=lambda: level(wet(o.render(secs, (8, 8, 8, 0, 0, 0, 0, 0, 2), s.loud(C), 1.8, .3), .1, 1.0), -25),
        piano=lambda: level(grand(keys, secs, .08, .9, 70, 5), -19.5),
        strings=lambda: level(bowed(st, secs, .2, 1.4), -27))


# ------------------------------------------------------------------ latin rock
def latin_rock(s):
    C = Clock(s.plan['bpm'])
    B, secs = C.b, s.length(C)
    kit, bass = Kit(secs, s.seed(53), 0), Bass('bass', s.seed(4))
    g1, g2, big = Guitar('black', s.seed(15), 'blackm'), Guitar('green', s.seed(16), 'greenm'), Guitar('green', s.seed(17))
    keys, o, st, h = Keys(s.seed(6)), Organ(s.seed(18)), Strings(s.seed(31)), Hands(s.seed(8))
    lp = lo = None
    for bar in s.bars:
        b, i, t = bar.b, bar.i, C(bar.b)
        two, sparse = b % 2 == 0, bar.kind == 'intro' or bar.kind == 'bridge' and bar.low
        # the tumbao: open tones on four and its and, the low drum every other bar
        for e, (x, v) in enumerate((('conga_mute', .42), ('conga_mute', .3), ('quinto_slap', .8), ('conga_mute', .32),
                                    ('conga_mute', .42), ('conga_mute', .3), ('conga', .78), ('conga', .84))):
            if not two and e in (3, 4):
                x, v = 'tumba', .7
            h.hit(t + e * B / 2, x, v * (1.05 if sparse else 1), .4 if x == 'tumba' else .28)
        if bar.last or bar.kind == 'bridge' and bar.low:
            talk = ((0, .7), (1, .5), (3, .8), (4, .6), (6, .85), (7, .6), (9, .7), (10, .8), (12, .9), (14, .8), (15, .7)) \
                if i % 2 else ((2, .7), (3, .6), (6, .85), (8, .6), (11, .8), (12, .7), (14, .9))
            for e, v in talk:
                h.hit(t + e * B / 4, 'quinto' if e % 3 else 'quinto_slap', v, .12)
        for x in (1, 2) if two else (0, 1.5, 3):
            h.hit(C(b, x), 'claves', .75, -.5, gain=.55)
        if not sparse or i > 1:
            for x, name, v in ((0, 'guiro_slow', .7), (1, 'guiro', .55), (1.5, 'guiro', .5), (2, 'guiro_slow', .65),
                               (3, 'guiro', .55), (3.5, 'guiro', .5)):
                h.hit(C(b, x), name, v, -.35, cut=B * .7 if name == 'guiro_slow' else None, gain=.42)
        if bar.high:
            for x in range(4):
                h.hit(C(b, x), 'cowbell', .6 if x % 2 else .8, .55, gain=.5)
        for e in range(8):
            h.hit(t + e * B / 2, 'shaker_up' if e % 2 else 'shaker_down', .42 if e % 2 else .6, -.7, gain=.35)
        if sparse:
            kit.p(t, B / 2, hf='4.4.4.4.', k='6..5..6.' if bar.kind == 'bridge' else '........')
        elif bar.high:
            kit.p(t, B / 2, k='8..78..7', r='..8..778' if bar.last else '..8...8.', d='7.6.7.6.')
        else:
            kit.p(t, B / 2, k='7..6..7.', x='......7.' if two else '..6...7.', d='7.757.75' if two else '7.75.775',
                  hf='..4...4.')
        if bar.last:
            kit.p(t, B / 4, r='....7.7.7.778899' if sparse else '........7.77.889', t1='............6...',
                  t2='..............7.')
        if i == 0 and not sparse:
            kit.p(t, B, c='8')
        halves = bar.halves()
        if not sparse or i > 1:                                 # the bass plays the next chord a beat early
            c, _, _, after = halves[0]
            root = low(c.bass, 28)
            end, onward = halves[-1][0], halves[-1][3]
            then, five = low(onward.bass, 28), root + c.fifth if root < 38 else root + c.fifth - 12
            if bar.high:
                bass.n(t, root, .85, B * 1.4)
                bass.n(C(b, 1.5), five, .75, B * .9)
                if len(halves) == 2:
                    bass.n(C(b, 2), low(end.bass, 28), .8, B * .9)
                else:
                    bass.n(C(b, 2.5), root + 12 if root < 34 else root, .7, B * .4)
                bass.n(C(b, 3), then, .85, B * .95)
            else:
                if i == 0:
                    bass.n(t, root, .8, B * 1.3)
                bass.n(C(b, 1.5), five if len(halves) == 1 else low(end.bass, 28), .78, B * 1.3)
                bass.n(C(b, 3), then, .84, B * 2.3 if not s.over(bar) else B * .95)
        row = ((0, 2, 1), (1, 1, 0), (2, 0, 1), (3, 2, 1), (5, 1, 0), (6, 0, 0), (7, 2, 1)) if two else \
            ((1, 1, 0), (3, 2, 1), (4, 0, 0), (5, 1, 0), (7, 2, 1))
        voices = []
        for c, at, beats, _ in halves:                          # the montuno, in octaves, two bars long
            lp = voice([(c.root + n) % 12 for n in ((0, 3, 7, 10) if c.minor and not c.dim else c.has[:4])], lp, 64, 77)
            voices.append((at, lp))
            lo = voice(c.colour(), lo, 57, 73)
            if bar.high or bar.kind == 'outro':
                o.chord(C(b, at), lo, .95, B * beats * .985)
            elif not sparse:
                for x, d in ((1.5, .4), (3, .35)) if two else ((.5, .3), (1.5, .6)):
                    if at <= x < at + beats:
                        o.chord(C(b, x), lo, .75, B * d)
        if not sparse:
            for e, k, strong in row:
                v = voices[-1][1] if e / 2 >= voices[-1][0] else voices[0][1]
                m = (v[0], v[len(v) // 2], v[-1])[k]
                keys.n(C(b, e / 2), m, .72 if strong else .55, B * .42)
                keys.n(C(b, e / 2), m - 12, .62 if strong else .5, B * .42)
                if strong:
                    keys.n(C(b, e / 2), m + 12 if m < 76 else m - 24, .6, B * .42)
        if bar.high:
            for g, a in ((g1, .88), (big, .9)):
                for x, up, v, d in ((0, 0, 1, 1.45), (1.5, 0, .85, .95), (2.5, 1, .7, .45), (3, 0, .9, .95)):
                    g.strum(C(b, x), shape(bar.at(x), 'full'), a * v, B * d, up=bool(up), spread=.011)
        elif not sparse:
            for e, x in enumerate('..X.xX.x..X.x.Xx' if two else 'X..xX.x...X.xXx.'):
                if x != '.':
                    g2.strum(t + e * B / 4, shape(bar.at(e / 4), 'full'), .75 if x == 'X' else .42,
                             B * .2 if x == 'X' else .035, spread=.007, up=e % 4 >= 2)
    strings_hold(st, s, C)
    t = ends(s, C, kit, bass, keys=keys, o=o, st=st)
    for g in (g1, big):
        g.strum(t, shape(s.home, 'full'), .9, 4)
    for x in ('quinto', 'conga', 'tumba'):
        h.hit(t, x, .9, .2)

    def sweep(x):
        return .45 + .4 * np.sin(2 * np.pi * x / (B * 4) - 1.2) + .12 * np.sin(2 * np.pi * x / B)

    def guitars():
        out = level(crunch(g1, secs, 8, -.78, 1, mid=1), -21) + level(crunch(big, secs, 7, .78, 2, mid=1), -21)
        if any(g2.s):
            chop = E.amp(E.steady(g2.render(secs), .09), 2.6, treble=2, bright=3, seed=3)
            out += level(placed(E.wah(chop[:, None], sweep)[:, 0], .5), -23)
        return wet(echo(out, B * .75, .2, .10), .08, 1.3)

    def percussion():
        x = eq(h.render(secs), ('hp', 90), ('hs', 7000, 2))
        return level(wet(x + np.float32(.25) * E.comp(x, -32, 5, .005, .1, 6), .12, .9), -18.5)
    return dict(
        drums=lambda: level(kit.mix(room=.12, secs=.8, kick=.85), -17.5),
        percussion=percussion,
        bass=lambda: level(bass_amp(bass, secs, 1.2), -17.5),
        guitar=guitars,
        organ=lambda: level(wet(o.render(secs, (8, 8, 8, 6, 0, 4, 0, 0, 4), s.loud(C, .6), 2.4, .3), .12, 1.4), -23.5),
        piano=lambda: level(grand(keys, secs, .10, 1.2, 130, 5), -22.5),
        strings=lambda: level(bowed(st, secs, .2, 1.6), -26))


# ------------------------------------------------------------------ folk
def folk(s):
    C = Clock(s.plan['bpm'], swing=.53)
    B, secs = C.b, s.length(C)
    f, g = Guitar('ac', s.seed(21)), Guitar('ac', s.seed(22))
    kit, bass = Kit(secs, s.seed(63), .006), Bass('up', s.seed(4))
    keys, o, st, h = Keys(s.seed(6)), Organ(s.seed(24)), Strings(s.seed(31)), Hands(s.seed(8))
    lp = ls = None

    def deep(pc):
        m = low(pc, 31)
        return m if m <= 40 else m - 12
    for bar in s.bars:
        b, i, t, sparse = bar.b, bar.i, C(bar.b), bar.kind == 'intro' and not bar.high
        for j in range(4):                                      # the thumb alternates, the fingers fill between
            sh = shape(bar.at(j), 'open', s.capo)
            used = [k for k in range(6) if sh[k] is not None]
            middle = 3 if used[0] >= 2 else 2
            string = used[0] if j == 0 or j == 2 and (len(bar.chords) == 2 or used[1] >= middle) else \
                used[1] if j == 2 else middle
            f.pick(C(b, j), sh, string, (.62, .42, .5, .42)[j], B * 1.8)
        for x, string, v in ((0, 4, .5), (1.5, 5, .5), (2.5, 4, .55), (3.5, 3, .4)) if i % 2 == 0 else \
                ((.5, 5, .46), (1.5, 4, .55), (2, 5, .5), (2.5, 3, .38), (3.5, 4, .48)):
            f.pick(C(b, x), shape(bar.at(x), 'open', s.capo), string, v, B * 2)
        if bar.energy and not sparse:
            for x, up, v, d in ((0, 0, .6, .95), (1, 0, .5, .45), (1.5, 1, .42, .9), (2.5, 1, .42, .45), (3, 0, .55, .45),
                                (3.5, 1, .42, .45)):
                g.strum(C(b, x), shape(bar.at(x), 'open', s.capo), v * (1.1 if bar.high else 1), B * d, up=bool(up),
                        spread=.02)
        for c, at, beats, after in bar.halves():
            root, then = deep(c.bass), deep(after.bass)
            if not sparse and (bar.section > 1 or bar.energy or i >= bar.n // 2):
                bass.n(C(b, at), root, .74, B * 1.85)
                if beats == 4:
                    five = root + c.fifth if c.bass == c.root and root < 36 else root + c.fifth - 12 \
                        if c.bass == c.root and root + c.fifth - 12 >= 28 else root
                    bass.n(C(b, 2), five, .66, B * (1.4 if then != root else 1.8))
                    if then != root:
                        bass.n(C(b, 3.5), step_to(root, then) if abs(then - root) > 1 else root, .5, B * .42)
            ls, lp = voice(c.notes[:3], ls, 60, 76), voice(c.notes, lp, 60, 76)
            if bar.energy or bar.kind == 'outro':
                st.chord(C(b, at), [low(c.bass, 43)] + ls, scaled(bar, .7, .45, .42), B * beats * 1.01)
            if not sparse:
                keys.chord(C(b, at), [low(c.bass, 43)] + lp, scaled(bar, .6, .48), B * beats * .97, .012)
                o.chord(C(b, at), lp, scaled(bar, .6, .45), B * beats * .985)
        if not sparse:
            for e in range(8):
                h.hit(C(b, e / 2), 'soft_up' if e % 2 else 'soft_down', .62 if e in (2, 6) else .42, -.4, gain=.7)
        if bar.energy and not sparse:
            kit.p(t, B / 2, k='6...5..4' if i % 2 else '6...5...', b='.262.263' if bar.high else '..5...5.')
            if bar.high:
                for x in (1, 3):
                    h.hit(C(b, x), 'tambourine', .5, .45, gain=.5)
            if bar.last:
                kit.p(t, B / 2, b='....4567')
    t = ends(s, C, None, bass, 31, keys=keys, o=o, st=st)
    kit.p(t, B, k='5')
    f.strum(t, shape(s.home, 'open', s.capo), .55, 6.5, spread=.16)
    g.strum(t + .02, shape(s.home, 'open', s.capo), .4, 6, spread=.12)

    def drums():
        out = level(kit.mix(room=.16, secs=1.0, kick=.5, snare=.8, squash=.2), -23)
        if not s.has('percussion'):                             # the kit's player has the shaker too
            out += level(wet(eq(h.render(secs), ('hp', 300)), .1, 1.0), -31)
        return out
    return dict(
        drums=drums,
        percussion=lambda: level(wet(eq(h.render(secs), ('hp', 300)), .1, 1.0), -28),
        bass=lambda: level(upright(bass, secs), -22),
        guitar=lambda: wet(level(acoustic(f, secs, -.35), -20) + level(acoustic(g, secs, .6), -24), .13, 1.7),
        organ=lambda: level(wet(o.render(secs, (0, 0, 8, 5, 0, 0, 0, 0, 0), [], 1.1), .2, 2.0), -29),
        piano=lambda: level(grand(keys, secs, .16, 2.0, 90, 2), -25),
        strings=lambda: level(wet(eq(st.render(secs), ('hp', 110), ('pk', 2500, -2, .8)), .3, 2.4), -25.5))


# ------------------------------------------------------------------ ballad, in six
def ballad(s):
    C = Clock(s.plan['bpm'], beats=2)
    B, secs = C.b, s.length(C, TAIL + 1)
    x8 = B / 3
    kit, bass = Kit(secs, s.seed(73), .010), Bass('bass', s.seed(4))
    g1, g2, pick = Guitar('black', s.seed(25)), Guitar('green', s.seed(26)), Guitar('green', s.seed(27))
    keys, o, st, h = Keys(s.seed(6)), Organ(s.seed(28)), Strings(s.seed(31)), Hands(s.seed(8))
    lp = ls = lo = None

    def at(b, e=0):
        return C(b) + e * x8
    for bar in s.bars:
        b, i, t = bar.b, bar.i, C(bar.b)
        hot = bar.high and (bar.again or bar.kind in ('solo', 'outro'))
        opening = bar.kind == 'intro' and not bar.high
        if bar.low and not opening:
            if i >= bar.n // 2:
                kit.p(t, x8, hf='3..3..')
        elif bar.energy:
            row = dict(d='7.56.5') if hot else dict(hs='645545')
            v = '...988' if bar.last else '...9..' if bar.high else '...7..'
            if not opening:
                kit.p(t, x8, k='9.7..7' if i % 2 else '9....7', r=v if bar.high else '......',
                      s='......' if bar.high else v.replace('9', '7'), **row)
            if i == 0 and not opening:
                kit.p(t, 1, c='9' if bar.high else '6')
            if i in (4, 8) and bar.high:
                kit.p(t, 1, c2='7')
        if bar.last and not s.over(bar):
            if bar.high:
                kit.p(t, x8 / 2, t1='........77..', t2='..........8.', t3='...........8')
            else:
                kit.p(t, x8, t1='..5...' if not opening else '......', t2='...66.', t3='.....8', s='.....7')
        for c, beat, beats, after in bar.halves(2):
            e0, ln, tt = beat * 3, beats * 3, C(b, beat)
            root, then = low(c.bass, 28), low(after.bass, 28)
            if bar.energy and not opening:
                bass.n(tt, root, .84 if bar.high else .7, x8 * (2.7 if ln == 6 else 1.9))
                if ln == 6:
                    bass.n(at(b, 3), root, .72 if bar.high else .6, x8 * 1.9)
                    lead = root + 7 if then == root and root < 36 and not c.dim else then + (-2 if then > root else 2) \
                        if then != root else root
                    bass.n(at(b, 5), lead, .62, x8 * .95)
            elif not opening and (i >= bar.n // 2 or bar.kind == 'outro' or bar.again):
                bass.n(tt, root, .55, x8 * (ln - .2))
            if bar.high:
                for g, a in ((g1, .86), (g2, .88)):
                    g.strum(tt, shape(c, 'full'), a, x8 * (2.9 if ln == 3 or hot else 5.8), spread=.022)
                    if ln == 6 and hot:
                        g.strum(at(b, 3), shape(c, 'full'), a * .85, x8 * 1.9, spread=.016)
                        g.strum(at(b, 5), shape(c, 'full'), a * .65, x8 * .95, up=True)
            if not hot and (not opening or not s.has('piano')):     # a clean guitar rolls the chord
                sh = shape(c, 'open', s.capo)
                first = next(k for k in range(6) if sh[k] is not None)
                for e in range(ln):
                    pick.pick(at(b, e0 + e), sh, (first, 3, 4, 5, 4, 3)[e], .5 if e else .6, x8 * 4)
            lp = voice(c.notes[:3], lp, 52, 67)
            deep = low(c.bass, 31)
            if bar.low or opening:
                roll = [deep, lp[0], lp[-1], lp[1] + 12, lp[-1], lp[1]] if opening else \
                    [deep, lp[0], lp[1], lp[-1], lp[1], lp[0]]
                for e in range(ln):
                    keys.n(at(b, e0 + e), roll[e], .46 if e else .52, x8 * (ln - e) * .98)
            elif bar.kind == 'outro' and not bar.high:
                keys.chord(tt, [deep, low(c.root, 43)] + [m + 12 for m in lp], .42, x8 * ln * .98, .012)
            else:
                every = 1 if hot else 3
                for e in range(0, ln, every):
                    keys.chord(at(b, e0 + e), [m + 12 for m in lp], .48 if e % 3 else .66, x8 * (every - .05))
                keys.chord(tt, [deep, low(c.root, 43)], .62, x8 * ln * .97)
            if not opening and (bar.energy or i >= bar.n // 2):
                ls = voice(c.notes[:3], ls, 60, 76)
                st.chord(tt, [low(c.bass, 40)] + ls, scaled(bar, .8, .58, .45), x8 * ln * 1.02)
                if bar.high:                                    # the top note climbs an octave above
                    st.chord(tt, [ls[-1] + 12], .7, x8 * ln * 1.02)
                lo = voice(c.notes[:3], lo, 57, 72)
                if bar.high or not s.has('strings'):
                    o.chord(tt, lo, scaled(bar, .8, .5), x8 * ln - .03)
        if bar.energy and not opening:
            for e in range(6):
                h.hit(at(b, e), 'soft_up' if e % 3 else 'soft_down', .42 if e % 3 else .6, -.4, gain=.7)
            if bar.high:
                h.hit(at(b, 3), 'tambourine', .5, .45, gain=.5)
    t = ends(s, C, None, bass, keys=keys, o=o, st=st)
    kit.p(t, 1, k='8', c='7', c2='6')
    pick.strum(t, shape(s.home, 'open', s.capo), .6, 7, spread=.12)
    if s.bars[-1].high:
        for g in (g1, g2):
            g.strum(t, shape(s.home, 'full'), .7, 6, spread=.03)
    for g in (g1, g2):
        g.stop(t + 6)

    def guitars():
        out = level(echo(E.chorus(clean(pick, secs)), x8 * 3, .3, .18), -23.5)
        if any(len(x) > 1 for x in g1.s):
            out += level(crunch(g1, secs, 7, -.8, 1), -21) + level(crunch(g2, secs, 6, .8, 2, mid=1), -21)
        return wet(out, .13, 2.0)
    return dict(
        drums=lambda: level(kit.mix(room=.26, secs=1.7), -15.5),
        percussion=lambda: level(wet(eq(h.render(secs), ('hp', 300)), .15, 1.6), -30),
        bass=lambda: level(bass_amp(bass, secs, 1), -18.5),
        guitar=guitars,
        organ=lambda: level(wet(o.render(secs, (8, 6, 8, 4, 0, 0, 0, 0, 1), s.loud(C)), .18, 2.2), -28),
        piano=lambda: level(grand(keys, secs, .18, 2.2, 75, 4), -21.5),
        strings=lambda: level(bowed(st, secs, .28, 2.6), -22.5))


ARRANGEMENTS = dict(slow_rock=slow_rock, rock=rock, slow_blues=slow_blues, shuffle_blues=shuffle_blues,
                    jump_blues=jump_blues, latin_rock=latin_rock, folk=folk, ballad=ballad)


def play(plan, tell=lambda done, part: None):
    """({part: sound}, the mix) of a checked plan. tell(0..1, the part being played)"""
    s = Song(plan)
    ways, parts = ARRANGEMENTS[plan['style']](s), {}
    for k, part in enumerate(plan['parts']):
        tell(k / (len(plan['parts']) + 1), part)
        parts[part] = _heard(plan, part, ways[part]().astype('f4')) if s.loop else ways[part]().astype('f4')
        E.forget()                                              # the next part has samples of its own
    tell(len(parts) / (len(parts) + 1), '')
    size = min(len(p) for p in parts.values())
    if s.loop:
        mix = E.master(parts)
        parts = {k: s.once_round(p) for k, p in parts.items()}
        return parts, s.once_round(mix)
    parts = {k: E.fade_out(p[:size].copy()) for k, p in parts.items()}
    return parts, E.master(parts)


def _heard(plan, part, x):
    """a loop's part; one that rests while the style is played softly, played as strongly as it needs to be heard"""
    for energy in ('medium', 'high'):
        if np.abs(x).max() > 1e-3:
            break
        x = ARRANGEMENTS[plan['style']](Song(plan, energy))[part]().astype('f4')
    return x


assert set(ARRANGEMENTS) == set(P.STYLES) and SR == 44100

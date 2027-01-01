"""The plan of a song or a loop (specs/013-song-maker/data-model.md): what it may say, and the check it goes through. Studio
checks a plan before it is shown and the band checks it again before it plays, so this file is used by both and needs
the standard library only."""
import math
import re

VERSION = 1
PARTS = ('drums', 'percussion', 'bass', 'guitar', 'organ', 'piano', 'strings')      # as they are listed
CHORDAL = ('guitar', 'organ', 'piano', 'strings')       # at least one has to play the chords
# beats: of a bar. bpm: the usual lowest and highest. usual: its own tempo. parts: the ones it has unless told
STYLES = {
    'slow_rock': dict(beats=4, bpm=(55, 95), usual=72, parts=('drums', 'bass', 'guitar', 'organ', 'piano')),
    'rock': dict(beats=4, bpm=(96, 170), usual=126, parts=('drums', 'bass', 'guitar', 'organ')),
    'slow_blues': dict(beats=4, bpm=(40, 80), usual=56, parts=('drums', 'bass', 'guitar', 'organ', 'piano')),
    'shuffle_blues': dict(beats=4, bpm=(81, 150), usual=112, parts=('drums', 'bass', 'guitar', 'organ', 'piano')),
    'jump_blues': dict(beats=4, bpm=(140, 220), usual=176, parts=('drums', 'bass', 'guitar', 'piano')),
    'latin_rock': dict(beats=4, bpm=(90, 145), usual=124,
                       parts=('drums', 'percussion', 'bass', 'guitar', 'organ', 'piano')),
    'folk': dict(beats=4, bpm=(70, 135), usual=104, parts=('drums', 'bass', 'guitar', 'strings')),
    'ballad': dict(beats=2, bpm=(40, 70), usual=46, parts=('drums', 'bass', 'guitar', 'piano', 'strings')),     # 6/8
}
BLUES = ('slow_blues', 'shuffle_blues', 'jump_blues')
MODES = ('major', 'minor')
ENERGY = ('low', 'medium', 'high')
BPM = (40, 220)
SECONDS = (30, 360)
LOOP_BARS = (1, 2, 4, 8)
LOOP_SECONDS = 1                        # a shorter one is not a song the player can hold
TITLE_MAX, NAME_MAX, BARS_MAX, SECTIONS_MAX, ORDER_MAX = 40, 24, 32, 12, 40
SEED_MAX = 1 << 16

FLAT = ('C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B')
SHARP = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
TONICS = dict(major=('C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'),
              minor=('C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'G#', 'A', 'Bb', 'B'))
FLAT_KEYS = dict(major=(1, 3, 5, 8, 10), minor=(0, 2, 3, 5, 7, 10))      # the keys written with flats
PC = {n: i for names in (FLAT, SHARP) for i, n in enumerate(names)}
PC.update({'Cb': 11, 'B#': 0, 'Fb': 4, 'E#': 5})
QUALITIES = {                                           # semitones over the root
    '': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'm7': (0, 3, 7, 10), 'maj7': (0, 4, 7, 11), '6': (0, 4, 7, 9),
    '9': (0, 4, 7, 10, 2), 'm9': (0, 3, 7, 10, 2), '5': (0, 7), 'sus2': (0, 2, 7), 'sus4': (0, 5, 7),
    'add9': (0, 4, 7, 2), 'dim7': (0, 3, 6, 9), 'm7b5': (0, 3, 6, 10)}
CHORD = re.compile(r'([A-G][b#]?)(%s)(?:/([A-G][b#]?))?' % '|'.join(sorted(QUALITIES, key=len, reverse=True)))


class Invalid(ValueError):
    """what is wrong with a plan, in English: it may go back to the model"""


def chord(text):
    """(root, quality, bass) of a chord's name, notes as 0..11; None when it is not one"""
    m = CHORD.fullmatch(str(text))
    if not m:
        return None
    root = PC[m[1]]
    return root, m[2], PC[m[3]] if m[3] else root


def tonic(name, mode):
    """the key's usual name for a note, or None"""
    return TONICS[mode][PC[name]] if mode in MODES and name in PC else None


def spell(note, key, mode):
    """a note's name in that key: with flats or with sharps"""
    return (FLAT if PC[key] in FLAT_KEYS[mode] else SHARP)[note % 12]


def moved(text, by, key, mode):
    """a chord's name `by` semitones higher, spelled for the key it goes to"""
    root, quality, bass = chord(text)
    out = spell(root + by, key, mode) + quality
    return out if bass == root else out + '/' + spell(bass + by, key, mode)


def transpose(plan, key):
    """the plan in another key of the same mode: every chord moves with it"""
    key = tonic(key, plan['mode'])
    if key is None:
        raise Invalid('no such key')
    by = PC[key] - PC[plan['tonic']]
    sections = [dict(s, bars=[' '.join(moved(c, by, key, plan['mode']) for c in b.split()) for b in s['bars']])
                for s in plan['sections']]
    return dict(plan, tonic=key, sections=sections)


def bars(plan):
    size = {s['name']: len(s['bars']) for s in plan['sections']}
    return sum(size[n] for n in plan['order'])


def seconds(plan):
    """how long the song plays, without the last chord dying away"""
    return bars(plan) * STYLES[plan['style']]['beats'] * 60 / plan['bpm']


def is_loop(plan):
    """a short piece that repeats without a gap, not a song with a beginning and an end"""
    return plan.get('kind') == 'loop'


def loop_frames(plan, rate):
    """how long a loop is: its bars, to the nearest sample"""
    return round(seconds(plan) * rate)


def _whole(v, low, high):
    return isinstance(v, int) and not isinstance(v, bool) and low <= v <= high


def check(plan):
    """the plan with only the fields it may have, or Invalid with everything that is wrong"""
    if not isinstance(plan, dict):
        raise Invalid('the plan is not an object')
    bad, kind = [], plan.get('kind', 'song')
    if kind not in ('song', 'loop'):
        bad.append('kind must be song or loop')
    title = ' '.join(str(plan.get('title') or '').split())
    if not 0 < len(title) <= TITLE_MAX or not title.isprintable():
        bad.append('title: 1 to %d characters' % TITLE_MAX)
    style, mode = plan.get('style'), plan.get('mode')
    if not isinstance(style, str) or style not in STYLES:
        bad.append('style must be one of: ' + ', '.join(STYLES))
        style = None
    key = tonic(plan.get('tonic'), mode) if isinstance(plan.get('tonic'), str) and isinstance(mode, str) else None
    if key is None:
        bad.append('tonic and mode must name a key, such as A and minor')
    bpm = plan.get('bpm')
    if not _whole(bpm, *BPM):
        bad.append('bpm must be a whole number from %d to %d' % BPM)
        bpm = None
    asked = plan.get('parts')
    if not isinstance(asked, list) or any(p not in PARTS for p in asked):
        bad.append('parts must be a list of: ' + ', '.join(PARTS))
        asked = []
    parts = [p for p in PARTS if p in asked]
    if kind == 'loop' and not parts:
        bad.append('parts: at least one')
    if kind != 'loop' and asked and (len(parts) < 2 or not set(parts) & set(CHORDAL)):
        bad.append('parts: at least two, and one of ' + ', '.join(CHORDAL))
    sections, order = _sections(plan.get('sections'), bad), plan.get('order')
    names = [s['name'] for s in sections]
    if not isinstance(order, list) or not 0 < len(order) <= ORDER_MAX:
        bad.append('order: 1 to %d names of sections' % ORDER_MAX)
        order = []
    unknown = [str(n)[:NAME_MAX] for n in order if n not in names]
    if unknown:
        bad.append('order: no section named ' + ', '.join(sorted(set(unknown))))
    if kind == 'loop' and (len(sections) != 1 or len(order) != 1 or len(sections[0]['bars']) not in LOOP_BARS):
        bad.append('a loop has one section, played once, of 1, 2, 4 or 8 bars')
    seed = plan.get('seed', 0)
    if not _whole(seed, 0, SEED_MAX):
        bad.append('seed')
    if bad:
        raise Invalid('; '.join(bad[:20]))
    out = dict(version=VERSION, kind=kind, title=title, style=style, tonic=key, mode=mode, bpm=bpm, parts=parts,
               sections=[s for s in sections if s['name'] in order], order=list(order), seed=seed)
    length = seconds(out)
    if kind == 'loop':
        if length < LOOP_SECONDS:
            raise Invalid('the loop is shorter than a second: give it more bars')
        return out
    if not SECONDS[0] <= length <= SECONDS[1]:
        raise Invalid('the song would last %d seconds: it must last %d to %d. Change `order`' % ((length,) + SECONDS))
    return out


def _sections(given, bad):
    out = []
    if not isinstance(given, list) or not 0 < len(given) <= SECTIONS_MAX:
        bad.append('sections: 1 to %d of them' % SECTIONS_MAX)
        return out
    for n, s in enumerate(given, 1):
        if not isinstance(s, dict) or not isinstance(s.get('bars'), list):
            bad.append('section %d: needs name, energy, bars' % n)
            continue
        name = ' '.join(str(s.get('name') or '').split())
        if not 0 < len(name) <= NAME_MAX or not name.isprintable() or name in [x['name'] for x in out]:
            bad.append('section %d: a name of its own, 1 to %d characters' % (n, NAME_MAX))
        if s.get('energy') not in ENERGY:
            bad.append('section %s: energy must be low, medium or high' % name)
        if not 0 < len(s['bars']) <= BARS_MAX:
            bad.append('section %s: 1 to %d bars' % (name, BARS_MAX))
        lines = []
        for i, b in enumerate(s['bars'][:BARS_MAX], 1):
            found = str(b).split()
            wrong = [c[:16] for c in found if chord(c) is None]
            if not 0 < len(found) <= 2 or wrong:
                bad.append('section %s, bar %d: %s' % (name, i, 'one or two chords' if not wrong
                                                       else 'not a chord: ' + ', '.join(wrong)))
            lines.append(' '.join(found))
        out.append(dict(name=name, energy=s.get('energy'), bars=lines))
    return out


def seconds_text(plan):
    t = math.ceil(seconds(plan))
    return '%d:%02d' % (t // 60, t % 60)

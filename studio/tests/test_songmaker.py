"""The song maker (specs/013-song-maker) without its add-on, a network or a pedal: what a plan may say, the key and tempo
read from a request, answers turned into plans, the option off and on, a fake install, and a fake band whose song joins
the library whole or not at all. python tests/test_songmaker.py"""
import copy
import hashlib
import io
import json
import os
import struct
import sys
import tarfile
import tempfile
import time
import urllib.error
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
HOME = tempfile.mkdtemp()
os.environ.update(HOME=HOME, USERPROFILE=HOME, APPDATA=HOME, LOCALAPPDATA=HOME)

from waveod_studio import webapp                            # noqa: E402
from waveod_studio.assistant import local as LM             # noqa: E402
from waveod_studio.assistant import mcp                     # noqa: E402
from waveod_studio.assistant import providers as PR         # noqa: E402
from waveod_studio.assistant import songs as S              # noqa: E402
from waveod_studio.backing import band_setup as BS          # noqa: E402
from waveod_studio.backing import library as LB             # noqa: E402
from waveod_studio.backing import setup as SU               # noqa: E402
from waveod_studio.backing.band import plan as P            # noqa: E402

LM.SERVERS = tuple((i, n, 1, on, u) for i, n, _, on, u in LM.SERVERS)    # never a server running on this computer
failed = 0


def check(cond, what):
    global failed
    print('%s  %s' % ('ok  ' if cond else 'FAIL', what))
    failed += not cond


def raises(fn, what, kind=RuntimeError):
    try:
        fn()
        check(False, what)
    except kind as e:
        check(True, what)
        return str(e)
    return ''


def wait(cond, secs=20):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(.02)
    return False


BLUES = 'A7,D7,A7,A7,D7,D7,A7,A7,E7,D7,A7 D7,A7 E7'.split(',')
PLAN = dict(title='Late Bus', style='slow_blues', tonic='A', mode='major', bpm=70, parts=['bass', 'drums', 'guitar'],
            sections=[dict(name='verse', energy='low', bars=BLUES), dict(name='chorus', energy='high', bars=BLUES)],
            order=['verse', 'chorus', 'verse'])

# ---------------------------------------------------------------- the plan (FR-001, FR-002)
print('the plan')
good = P.check(PLAN)
check(good['parts'] == ['drums', 'bass', 'guitar'] and good['seed'] == 0 and good['version'] == 1, 'a good plan')
check(round(P.seconds(good)) == round(36 * 4 * 60 / 70), 'its length')
check(P.check(dict(good, extra='x', path='/etc')).keys() == good.keys(), 'nothing it may not have is kept')
for over, what in ((dict(style='polka'), 'a style'), (dict(tonic='X'), 'a key'), (dict(mode='dorian'), 'a mode'),
                   (dict(bpm=500), 'a tempo'), (dict(bpm='70'), 'a tempo that is text'), (dict(parts=['drums', 'bass']),
                   'nobody to play the chords'), (dict(parts=['kazoo', 'guitar']), 'a part'), (dict(order=['nowhere']),
                   'a section'), (dict(title=''), 'no title'), (dict(title='x' * 41), 'a long title'),
                   (dict(order=['verse'] * 30), 'a song of 20 minutes'), (dict(seed=-1), 'a seed'),
                   (dict(sections=[dict(name='verse', energy='low', bars=['A7', 'Hm'])]), 'a chord'),
                   (dict(sections='A7'), 'sections that are text')):
    raises(lambda: P.check(dict(PLAN, **over)), 'refused: %s' % what, P.Invalid)
for junk in (None, [], 'x', {}, dict(sections=[1], order=[{}], parts=[[]], style=[], mode={}, tonic=3)):
    raises(lambda: P.check(junk), 'refused: %s' % str(junk)[:30], (P.Invalid,))
LOOP = dict(PLAN, kind='loop', title='Corner', style='rock', bpm=120, parts=['drums'], order=['loop'],
            sections=[dict(name='loop', energy='medium', bars=['A', 'D', 'E', 'A'])])
loop = P.check(LOOP)
check(good['kind'] == 'song' and loop['kind'] == 'loop' and loop['parts'] == ['drums'] and P.seconds(loop) == 8,
      'a loop: a few bars, one part alone')
check(P.loop_frames(dict(loop, bpm=97), 44100) == round(4 * 4 * 60 / 97 * 44100), 'its bars to the nearest sample')
for over, what in ((dict(kind='jingle'), 'a kind'), (dict(parts=[]), 'a loop of nobody'), (dict(order=['loop', 'loop']), 'a loop '
                   'played twice'), (dict(sections=[dict(name='loop', energy='low', bars=['A'] * 3)]), 'three bars'),
                   (dict(style='ballad', bpm=200, sections=[dict(name='loop', energy='low', bars=['A'])]), 'under a second')):
    raises(lambda: P.check(dict(LOOP, **over)), 'refused: %s' % what, P.Invalid)
up = P.transpose(good, 'Bb')
check(up['sections'][0]['bars'][:2] == ['Bb7', 'Eb7'] and up['tonic'] == 'Bb', 'moved to another key, chords and all')
check(P.transpose(up, 'A') == good, 'and back')
check(P.moved('D/F#', 1, 'Ab', 'major') == 'Eb/G', 'with its bass note')

# ---------------------------------------------------------------- the request's own key and tempo (FR-003)
print('what a request says')
for text, key, bpm in (
        ('a slow blues in A at 70 bpm', (9, None), 70), ('key of F sharp minor, rock 130bpm', (6, 'minor'), 130),
        ('santana style groove in G minor 120 bpm', (7, 'minor'), 120), ('blues in E flat', (3, None), None),
        ('fast jump blues in Bb with piano', (10, None), None), ('C#m ballad', (1, 'minor'), None),
        ('in a minor at 100 bpm', (9, 'minor'), 100), ('Am rock groove tempo 110', (9, 'minor'), 110),
        ('algo en mi menor, tranquilo, estilo folk', (4, 'minor'), None), ('un blues lento en la a 70 bpm', (9, None), 70),
        ('rock em ré maior', (2, 'major'), None), ('balada em dó sustenido menor a 50 bpm', (1, 'minor'), 50),
        ('blues in sol maggiore a 60 bpm', (7, 'major'), 60), ('ballata in si bemolle minore', (10, 'minor'), None),
        ('Slow Blues in B-Dur, 60 BPM', (10, 'major'), 60), ('Rock in h-Moll mit Tempo 120', (11, 'minor'), 120),
        ('ballade in fis-moll', (6, 'minor'), None), ('As-Dur bitte', (8, 'major'), None),
        ('Rock in E Minor, 130 BPM', (4, 'minor'), 130), ('Bb Major shuffle', (10, 'major'), None),
        ('something like Hotel California', None, None), ('a rock song in a minor key', None, None),
        ('A blues for practising', None, None), ('una canción para mi madre', None, None),
        ('quiero algo para la playa', None, None), ('something in the style of AC/DC', None, None)):
    check((S.key_asked(text), S.bpm_asked(text)) == (key, bpm), text)
check(S.key_asked('ein Blues in H', german=True) == (11, None) and S.key_asked('Blues in B', german=True) == (10, None),
      'the German H and B')
check(S.seconds_asked('3 minutes of folk') == 180 and S.seconds_asked('folk') is None, 'and its length')

for text, wanted, unwanted in (
        ('jump blues in Ab at 170 bpm no guitar', '', 'guitar'), ('a jump blues in F with piano', 'piano', ''),
        ('folk in G, no drums or bass, with strings', 'strings', 'drums bass'), ('rock without keyboards', '', 'piano organ'),
        ('rock sem bateria e com órgão', 'organ', 'drums'), ('balada sin batería ni bajo', '', 'drums bass'),
        ('blues senza chitarra e basso, con pianoforte', 'piano', 'guitar bass'), ('Rock ohne Schlagzeug und Bass', '', 'drums bass'),
        ('Blues mit Orgel, keine Gitarre', 'organ', 'guitar'), ('a slow blues in A at 70 bpm', '', ''),
        ('no singing, piano and drums', 'piano drums', '')):
    check(S.parts_asked(text) == (set(wanted.split()), set(unwanted.split())), '%s: %s' % (text, S.parts_asked(text)))
check(S.parts_asked('um blues no piano', 'pt-BR') == ({'piano'}, set()), 'in Portuguese "no piano" is on the piano')

for text, bars in (('a 2 bar drum loop', 2), ('four-bar groove', 4), ('um loop de 8 compassos', 8), ('un loop de un compás', 1),
                   ('ein Loop mit 4 Takten', 4), ('un loop di due battute', 2), ('a 16 bar loop', 8), ('3 bars of rock', 4),
                   ('a rock loop at 120 bpm', None), ('loop de batería de dos compases', 2), ('zwei Takte Schlagzeug', 2)):
    check(S.bars_asked(text) == bars, '%s: %s' % (text, S.bars_asked(text)))
for text, wanted in (('a drum loop to play guitar over', 'drums'), ('drum loop for practising my guitar', 'drums'),
                     ('drums and guitar, 4 bars', 'drums guitar'), ('um loop de bateria para tocar guitarra', 'drums')):
    check(S.parts_asked(text)[0] == set(wanted.split()), '%s: %s' % (text, S.parts_asked(text)[0]))

# ---------------------------------------------------------------- answers (FR-004)
print('answers')
answer = dict(note='Slow and sad.', **{k: PLAN[k] for k in ('title', 'style', 'tonic', 'mode', 'bpm', 'parts',
                                                            'sections', 'order')})
got = S.written(answer, 'a slow blues in C at 62 bpm')
check(got['plan']['tonic'] == 'C' and got['plan']['bpm'] == 62 and got['plan']['sections'][0]['bars'][1] == 'F7'
      and got['note'] == 'Slow and sad.', "written chords go to the request's key and tempo")
raises(lambda: S.written(answer, 'in C minor', last=False), 'the wrong mode is asked for again', P.Invalid)
check(S.written(answer, 'in C minor')['plan']['mode'] == 'minor', 'and put right the second time')
got = S.written(dict(answer, note='Slow and sad. The key of F# minor suits it. It runs at 200 bpm! Nothing is copied.'), 'in A major')
check(got['note'] == 'Slow and sad. Nothing is copied.', 'a note that names another key or tempo than the plan is not shown')
got = S.written(answer, 'in C, no drums, no guitar, with strings')['plan']['parts']
check('strings' in got and not {'drums', 'guitar'} & set(got) and set(got) & set(P.CHORDAL), 'the instruments asked for: %s' % got)
check(len(S.written(answer, 'only a mood, no guitar, no piano, no organ, no strings')['plan']['parts']) > 1, 'never too few to play')
picks = dict(title='Uno', style='folk', key='A minor', bpm=300, parts=['kazoo'], sections=[
    dict(name=n, energy=e, progression=p) for n, e, p in (('intro', 'low', 'I7 IV7'), ('verse', 'medium', 'I V vi IV'),
                                                          ('chorus', 'high', 'bVI bVII i i'), ('outro', 'low', ''))])
plan = S.picked(picks, 'algo en mi menor')['plan']
check(plan['tonic'] == 'E' and plan['mode'] == 'minor' and plan['bpm'] == P.STYLES['folk']['usual'] and
      plan['parts'] == list(P.STYLES['folk']['parts']), 'a small model: key, tempo and parts put right')
check(all(P.chord(c)[1] in ('m', '') for s in plan['sections'] for b in s['bars'] for c in b.split()) and
      plan['sections'][1]['bars'][0] == 'Em' and 100 < P.seconds(plan) < 260, 'and progressions of its key, long enough')
blues = S.picked(dict(picks, style='slow_blues', key='A minor', sections=[dict(name='verse', energy='low',
                                                                             progression='i bVII iv i')]), 'slow blues in A')
check(blues['plan']['mode'] == 'major' and blues['plan']['sections'][0]['bars'][0] == 'A7' and
      len(blues['plan']['sections'][0]['bars']) == 12, '"blues in A" is a twelve bar blues in A major')
for style in P.STYLES:
    for mode in P.MODES:
        for tonic in P.TONICS['major']:
            for known in S.progressions(style, mode):
                line = [S.degree(d, tonic, mode) for d in known.split()]
                if any(P.chord(c) is None for c in line):
                    check(False, '%s %s %s: %s' % (style, tonic, mode, line))
said = dict(note='Dry and tight.', title='Corner', style='rock', tonic='E', mode='minor', bpm=100, parts=['drums', 'bass'],
            energy='high', bars=['Em', 'D', 'C', 'B7'])
got = S.loop_written(said, 'a 2 bar drum loop at 93 bpm')
check(got['plan']['kind'] == 'loop' and got['plan']['parts'] == ['drums'] and got['plan']['bpm'] == 93 and
      got['plan']['sections'][0]['bars'] == ['Em', 'D'] and got['note'] == 'Dry and tight.', 'a loop: what the request says is kept')
got = S.loop_written(said, 'an 8 bar groove in G minor, no bass, with organ')['plan']
check(got['parts'] == ['organ'] and len(got['sections'][0]['bars']) == 8 and got['sections'][0]['bars'][0] == 'Gm',
      'its instruments, its bars and its key')
raises(lambda: S.loop_written(dict(said, bars=[]), 'a loop'), 'a loop without bars', P.Invalid)
little = dict(title='', style='slow_blues', key='A major', bpm=70, parts=[], energy='low', bars=3, progression='i iv')
got = S.loop_picked(little, 'loop de blues lento en la')['plan']
check(got['sections'][0]['bars'] == ['A7', 'D7', 'A7', 'E7'] and len(got['parts']) == 3 and got['title'], 'a small model: put right')
check(S.loop_picked(dict(little, title='E Minor Blues'), 'blues in E')['plan']['title'] == 'E slow blues' and
      S.loop_picked(dict(little, title='Late E Blues'), 'blues in E')['plan']['title'] == 'Late E Blues',
      'a title that names another key than the plan is replaced')
for style in P.STYLES:
    for mode in P.MODES:
        for known in S.BLUES_LOOPS[mode] if style in P.BLUES else S.progressions(style, mode):
            for n in P.LOOP_BARS:
                S.loop_picked(dict(little, style=style, key='F# ' + mode, progression=known, bars=n), '')
check(True, 'every progression makes a loop in every length')
check(all(set(d) <= {'type', 'properties', 'required', 'additionalProperties'} for d in (S.SCHEMA, S.PICK, S.LOOP, S.PICK_LOOP)) and
      max(len(S.told(t, 'English')) for t in (S.PROMPT, S.LOOP_PROMPT, S.PICK_LOOP_PROMPT)) < 6000, 'schemas a strict provider takes, a prompt of a few thousand characters')

# ---------------------------------------------------------------- off (FR-013)
print('the option off')
api = webapp.Api()
asked = []


def complete(answers):
    def fn(secret, model, system, user, schema=None, **_):
        asked.append(dict(system=system, user=user, schema=schema))
        return json.dumps(answers.pop(0))
    return fn


fake_song = [answer]
PR.PROVIDERS['claude'].complete = complete(fake_song)
api._ai_secret = lambda provider: 'x'
check(api.song_maker() is False and 'make' not in api.song_state(), 'off until turned on')
for what, fn in (('a loop', lambda: api.assistant_start('loop', 'claude', 'm', 'a drum loop')), ('a loop offered',
                  lambda: api._ai_request('propose_loop', said)), ('a plan', lambda: api.assistant_start('song', 'claude', 'm', 'a blues')),
                 ('a check', lambda: api.song_plan_check(PLAN)), ('a song', lambda: api.song_make(PLAN)),
                 ('an install', lambda: api.band_install('x')), ('an offer', lambda: api._ai_request('propose_song', answer))):
    raises(fn, 'refused: ' + what)
mcp.ask = lambda method, params=None, timeout=0: api._ai_request(method, params)
listed = mcp.answer(dict(id=1, method='tools/list'))['result']['tools']
check([t['name'] for t in listed] == ['get_catalog', 'get_preset', 'propose_patches'], 'the app service offers no song')
check(not asked and not os.path.exists(api._band.root), 'nothing was asked, nothing written')


def closed(*_a, **_k):
    raise ConnectionError('closed')


# ---------------------------------------------------------------- the add-on (FR-014)
print('the band')
REAL = BS.manifest()
check(len(REAL['instruments']['sha256']) == 64 and REAL['instruments']['url'].startswith('https://github.com/'),
      'one pinned instrument set')
check(any(c['author'] == 'Alexander Holm' and c['licence'] == 'CC BY 3.0' for c in REAL['credits']), 'the piano credited')
for key, entry in REAL['engines']['band']['platforms'].items():
    with open(os.path.join(SU.HERE, 'locks', entry['lock']), encoding='utf-8') as f:
        text = f.read().replace(' \\\n', ' ')
    lines = [x for x in text.splitlines() if x and not x.startswith(('#', ' '))]
    check(all('==' in x and '--hash=sha256:' in x for x in lines) and
          all(any(x.startswith(n + '==') for x in lines) for n in ('numpy', 'scipy', 'soundfile')),
          '%s: every package pinned with its hash' % key)
tar = io.BytesIO()
with tarfile.open(fileobj=tar, mode='w:gz') as t:
    info = tarfile.TarInfo('uv-x/uv.exe' if sys.platform == 'win32' else 'uv-x/uv')
    info.size = 2
    t.addfile(info, io.BytesIO(b'uv'))
UV = tar.getvalue()
z = io.BytesIO()
with zipfile.ZipFile(z, 'w') as f:
    f.writestr('index.json', '{}')
    f.writestr('piano/60.flac', b'x' * 400000)
SET = z.getvalue()
FILES = {'https://fake/uv.tar.gz': UV, 'https://fake/band.zip': SET}
fake = copy.deepcopy(REAL)
fake['uv']['assets']['darwin-arm64'] = dict(url='https://fake/uv.tar.gz', size=len(UV),
                                            sha256=hashlib.sha256(UV).hexdigest())
fake['instruments'].update(url='https://fake/band.zip', size=len(SET), sha256=hashlib.sha256(SET).hexdigest())
BS.manifest = lambda: fake
SU.computer, SU._macos = (lambda: 'darwin-arm64'), (lambda: 27)
fetched, runs, broken = [], [], [False]


class Reply(io.BytesIO):
    status = 200


def fake_open(url, headers=None, timeout=0):
    fetched.append(url)
    if broken[0]:
        raise urllib.error.URLError('no network')
    return Reply(FILES[url])


def fake_run(self, args, cancelled):
    runs.append(args)
    if 'venv' in args:
        os.makedirs(os.path.dirname(self.python()), exist_ok=True)
        open(self.python(), 'w').close()


LM._open, SU.Runtime._run = fake_open, fake_run
check(api.song_maker(True) is True and api.prefs()['song_maker'] is True, 'turned on, and kept')
info = api.band_info()
check(not info['installed'] and info['download'] > len(SET) and info['credits'] and info['job'] is None, 'what it takes')
raises(lambda: api.band_install('band-0@x'), 'refused without what was shown')
check(not fetched, 'nothing fetched before the person asked')
raises(lambda: api.song_make(PLAN), 'no song without the band')


def installed(state):
    return wait(lambda: api.band_info()['job']['state'] != 'running') and api.band_info()['job']['state'] == state


broken[0] = True
api.band_install(info['accept'])
check(installed('failed') and 'no network' in api.band_info()['job']['error'], 'no network: said so')
broken[0] = False
api.band_install(info['accept'])
check(installed('done') and api.band_info()['installed'], 'installed')
check(any('scipy.signal' in a for r in runs for a in r) and not any('torch' in a for r in runs for a in r),
      "checked with the band's own packages")
check(sorted(os.listdir(api._band.root)) == ['band', 'installed.json', 'instruments-1', 'uv'], 'only what stays')
good_set = fake['instruments']['sha256']
fake['instruments'].update(version=2, sha256='0' * 64)
check(not api._band.installed(), 'a newer set: to be installed again')
api.band_install(api.band_info()['accept'])
check(installed('failed') and not os.path.exists(api._band.instruments()), 'a file that is not the expected one is refused')
fake['instruments'].update(version=1, sha256=good_set)

# ---------------------------------------------------------------- a plan from the assistant (FR-005, FR-006)
print('asking')
fake_song[:] = [answer]
api.assistant_start('song', 'claude', 'm', 'a slow blues in A at 66 bpm')
check(wait(lambda: api.assistant_progress()['state'] != 'running'), 'answered')
job = api.assistant_progress()
check(job['state'] == 'done' and job['kind'] == 'song' and job['result']['plan']['bpm'] == 66 and job['result']['bytes'] > 1e7,
      'the plan, its length and size')
check('CATALOG' not in asked[-1]['system'] and asked[-1]['user'] == 'a slow blues in A at 66 bpm' and
      asked[-1]['schema'] is S.SCHEMA, "only the request and Studio's instructions are sent")
fake_song[:] = [dict(answer, bpm=9), dict(answer, style='polka')]
api.assistant_start('song', 'claude', 'm', 'a blues')
wait(lambda: api.assistant_progress()['state'] != 'running')
check(api.assistant_progress()['state'] == 'failed' and 'bpm' in asked[-1]['user'], 'asked once more, then given up')
PR.PROVIDERS['local'].complete = complete([picks])
api.assistant_start('song', 'local', 'm', 'folk in E minor')
wait(lambda: api.assistant_progress()['state'] != 'running')
check(api.assistant_progress()['state'] == 'done' and asked[-1]['schema'] is S.PICK, 'a model here only chooses')
PR.PROVIDERS['claude'].complete = complete([said])
api.assistant_start('loop', 'claude', 'm', 'a drum loop at 90 bpm')
wait(lambda: api.assistant_progress()['state'] != 'running')
job = api.assistant_progress()
check(job['kind'] == 'loop' and job['result']['plan']['parts'] == ['drums'] and job['result']['seconds'] == 10.7 and
      asked[-1]['schema'] is S.LOOP, 'a loop, the same way')
view = api.song_plan_check(PLAN, 'C')
check(view['plan']['tonic'] == 'C' and view['plan']['sections'][0]['bars'][0] == 'C7', 'the key changed by the person')
raises(lambda: api.song_plan_check(dict(PLAN, bpm=1)), 'a plan that cannot be played')
names = [t['name'] for t in mcp.answer(dict(id=1, method='tools/list'))['result']['tools']]
check(names[3:] == ['propose_song', 'propose_loop'], 'the app service offers songs and loops while it is on')
r = mcp.answer(dict(id=2, method='tools/call', params=dict(name='propose_song', arguments=answer)))['result']
offer = api.assistant_offered(0)
check(not r['isError'] and offer['plan']['title'] == 'Late Bus' and offer['options'] == [] and not api._songs.songs(),
      'its plan is shown and nothing is made')
r = mcp.answer(dict(id=2, method='tools/call', params=dict(name='propose_loop', arguments=said)))['result']
check(not r['isError'] and api.assistant_offered(offer['serial'])['plan']['kind'] == 'loop', 'and a loop')
bad = mcp.answer(dict(id=2, method='tools/call', params=dict(name='propose_song', arguments={})))['result']
check(bad['isError'] and 'style' in bad['content'][0]['text'], 'a wrong one is explained to it')
real_ask, mcp.ask = mcp.ask, closed
check(len(mcp.answer(dict(id=1, method='tools/list'))['result']['tools']) == 3, 'with Studio closed, the usual tools')
mcp.ask = real_ask

# ---------------------------------------------------------------- the song (FR-010 to FR-012)
print('making it')
PLAYER = os.path.join(HOME, 'player.py')
with open(PLAYER, 'w', encoding='utf-8') as f:
    f.write('''import json, os, struct, sys, time
plan, out, how = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
print(json.dumps(dict(progress=.5, part="bass")), flush=True)
if how == "slow":
    time.sleep(60)
if how == "bad":
    print(json.dumps(dict(error="x", code="memory")), flush=True); sys.exit(1)
n = 88200
names = ["original.wav"] + ["part-%d.wav" % i for i in range(len(plan["parts"]))]
for name in names[:-1] if how == "short" else names:
    with open(os.path.join(out, name), "wb") as f:
        f.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + n * 4, b"WAVE", b"fmt ", 16, 1, 2, 44100, 176400, 4, 16,
                            b"data", n * 4) + b"\\1\\0" * n * 2)
print(json.dumps(dict(parts=plan["parts"], frames=n)), flush=True)
''')
how = ['fine']
api._make_command = lambda plan, out: [sys.executable, '-I', PLAYER, plan, out, how[0]]


def made(state):
    return wait(lambda: api.song_state()['make']['state'] != 'running') and api.song_state()['make']['state'] == state


def left():
    return [n for n in os.listdir(api._songs.folder) if n.startswith(LB.TMP)]


api.song_make(PLAN)
check(made('done') and not left(), 'made')
job = api.song_state()['make']
song = api.song_open(job['id'])
check([p['key'] for p in song['parts']] == ['drums', 'bass', 'guitar'] and song['name'] == 'Late Bus' and song['overview'],
      'a song like any other, with its parts named')
check(song['plan'] == P.check(PLAN), 'and the plan it was made from')
api.song_parts([dict(key='bass', out=True)])
check(api.song_info()['plan'] == P.check(PLAN), 'which changes to the song keep')
raises(lambda: api.song_split(job['id'], 'htdemucs'), 'nothing to split')
check([api._version_name(n) for n in ('Late Bus', 'Another')] == ['Late Bus 2', 'Another'], 'another version of it has a number')
check(song['repeat'] is False and api._make_job['kind'] == 'song', 'a song plays once')
raises(lambda: api.song_export(job['id']), 'a song is not saved as a loop')
api.song_make(dict(LOOP, parts=['drums', 'bass'], title='Corner: 1/2'))
check(made('done') and api._make_job['kind'] == 'loop', 'a loop made')
loop_id = api.song_state()['make']['id']
song = api.song_open(loop_id)
check(song['repeat'] is True and song['region'] == [0, song['frames']] and song['plan']['kind'] == 'loop', 'set to repeat, whole')
where, asked_name = [None], []
api._ask_path = lambda save, types, kind, name='', many=False: asked_name.append(name) or where[0]
check(api.song_export(loop_id) is None and asked_name == ['Corner 12 A 120 bpm.wav'], 'saving it cancelled: %s' % asked_name)
where[0] = os.path.join(HOME, 'mine')


def saved():
    with open(api.song_export(loop_id), 'rb') as f:
        return f.read()


x = saved()
n = song['frames']
check(x[44:44 + n * 4] == open(api._songs.path(loop_id, 'original.wav'), 'rb').read()[44:] and
      struct.unpack_from('<I', x, 4)[0] == len(x) - 8, 'saved as WAV, the mix to the last bit')
at = x.index(b'smpl', 44 + n * 4)
check(struct.unpack_from('<I', x, at + 36)[0] == 1 and struct.unpack_from('<II', x, at + 52) == (0, n - 1), 'marked to repeat whole')
api.song_parts([dict(key='bass', out=True), dict(key='drums', gain_db=6)])
check(struct.unpack_from('<h', saved(), 44)[0] == 2, 'or as its parts are set')
api.song_delete([loop_id])
for mode, state in (('bad', 'failed'), ('short', 'failed')):
    how[0] = mode
    api.song_make(PLAN)
    check(made(state) and api.song_state()['make']['error'] and not left() and len(api.songs()['songs']) == 1,
          'a band that fails (%s) leaves nothing' % mode)
how[0] = 'slow'
api.song_make(PLAN)
check(wait(lambda: api.song_state()['make']['part'] == 'bass'), 'its progress')
raises(lambda: api.song_make(PLAN), 'one at a time')
api.song_make_cancel()
check(made('cancelled') and not left() and len(api.songs()['songs']) == 1, 'cancelled: nothing of it is left')
api.song_make(PLAN)
check(api.song_maker(False) is False and wait(lambda: not api._make_running()) and not left(), 'turning it off stops it')
check(len(api.songs()['songs']) == 1 and api.band_info()['installed'], 'and keeps the songs and the band')
api.song_maker(True)
api.band_remove()
check(not os.path.exists(api._band.root) and len(api.songs()['songs']) == 1, 'removing the band keeps the songs')
for name in ('song_maker', 'band_install', 'band_remove', 'song_make', 'song_plan_check', 'song_export'):
    raises(lambda: api._song_request(name, {}), 'other programs may not call %s' % name)
api._song_close()

print('%d failed' % failed if failed else 'all ok')
sys.exit(1 if failed else 0)

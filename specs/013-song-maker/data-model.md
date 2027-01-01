# Data model: song maker

## Plan (JSON; what the model gives, once checked, and what the band plays)

| Field | Values |
|---|---|
| `version` | 1 |
| `kind` | `song` or `loop`; `song` when absent |
| `title` | 1 to 40 characters |
| `style` | `slow_rock`, `rock`, `slow_blues`, `shuffle_blues`, `jump_blues`, `latin_rock`, `folk`, `ballad` |
| `tonic`, `mode` | one of 12 notes; `major` or `minor` |
| `bpm` | within the style's range |
| `parts` | 2 or more of `drums`, `percussion`, `bass`, `guitar`, `organ`, `piano`, `strings` |
| `sections` | `[{name, energy: low / medium / high, bars: ["A7", "D7 E7"]}]`, 1 to 32 bars each, one or two chords a bar |
| `order` | names of sections, in the order they are played |
| `seed` | a whole number: the performance (FR-012) |

A chord is a note name, a quality (none, `m`, `7`, `m7`, `maj7`, `6`, `9`, `m9`, `5`, `sus2`, `sus4`, `add9`, `dim7`,
`m7b5`) and an optional bass note. The whole song lasts 30 s to 6 minutes.

A `loop` has 1 or more parts of any kind, one section of 1, 2, 4 or 8 bars and an `order` that plays it once, and lasts
at least a second. It is `round(bars x beats x 60 / bpm x 44100)` frames long. Models give its `bars` and `energy`
without sections (`propose_loop`); the narrow form has the number of `bars` and one `progression`.

The narrow form for local models has `key`, and in place of `bars` a `progression` from the style's list, in degrees.
Studio turns it into a Plan.

## Song (spec 012), new optional fields

`plan`: the Plan it was made from. One whose `kind` is `loop` is repeated without a fade while its passage is the
whole of it, and can be saved as WAV. Parts have the keys above. An older Studio ignores `plan`.

## Band (add-on)

`backing/band/` in the data folder: `uv/`, `python/`, `venv/`, `instruments/` (the set and its `index.json`: file, note,
strength, level, cents) and `installed.json`. Preferences: `song_maker` (the option, off when absent).

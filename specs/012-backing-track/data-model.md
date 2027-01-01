# Data model: backing track

## Song

A folder `backing/<id>/` in Studio's data folder. `id` is made by Studio, never from the file's name.

| Field in `song.json` | Meaning | Rule |
|---|---|---|
| `version` | format of this file | 1 |
| `name` | what is shown | from the file name, at most 120 characters |
| `frames` | length at 44.1 kHz | 1 second to 15 minutes |
| `gain_db` | the song's level | -40 to 0, starts at -12 (FR-006) |
| `region` | marked passage `[start, end]` | at least 1 second; the whole song when unmarked |
| `repeat` | the passage repeats | true or false |
| `parts` | list of Part | empty before a split |
| `model` | the model that split it | empty for loaded files or no split |
| `clipped` | the parts added together pass full scale | then the parts are always mixed (and limited), never `original.wav` |

Files: `overview.json` (the waveform, computed once), `original.wav`, and one `part-<n>.wav` per part, all 16-bit stereo 44.1 kHz.

## Part

| Field | Meaning |
|---|---|
| `key` | `drums`, `bass`, `vocals`, `guitar`, `piano`, `other`, or `file<n>` for a loaded file |
| `name` | the file's name for loaded files; translated by the page otherwise |
| `out` | left out |
| `gain_db` | -40 to +6, starts at 0 |

`solo` is not stored: it is heard only while the screen is open. Every part of a song has the same `frames`.

## States

- Song: `importing` → `ready` → `splitting` → `ready` (with parts). A cancelled or failed split returns to `ready`
  unchanged: parts are written to a temporary folder and moved in only when all are complete.
- Add-on: `absent` → `installing` → `installed` → `removing` → `absent`. A failed install stays `absent` and keeps
  the partial downloads for the next try.
- Player: `stopped`, `playing`, `paused`. A lost device goes to `stopped` with a reason and keeps the position.

## Add-on

`backing/addon/` holds `uv`, Python, one folder per engine, the model files and `installed.json` (which lock is
installed: a newer list asks for a new install). `separate.json` in the source pins versions, addresses,
sizes and SHA-256. Which notice was accepted (model and revision) is kept in Studio's preferences.

## Demo songs

`backing/demos.json` in the source pins each: id, name, tempo, length, parts, size and SHA-256, and the address they
are published at. A download is a .zip with one .mp3 per part, kept in `backing/demos/` only until the window has read
it. The song it becomes is like any other, with the demo song's id in `song.json` (`demo`) and its parts named by key.

# Implementation Plan: Song maker

**Branch**: `assistant-song-maker` | **Date**: 2026-12-30 | **Spec**: [spec.md](./spec.md)

## Summary

The Assistant asks a model for the plan of a song, against a schema. Studio checks and repairs it and shows it. An
optional add-on, run as a separate process by its own Python, plays it with sampled instruments and writes one file per
part and the mix, which join the Backing track list. Off by default.

## Technical Context

**Language/Version**: Python (core: standard library only), TypeScript and Svelte 5 (the page)

**Primary Dependencies**: core: none new. Add-on: NumPy, SciPy, SoundFile, in an environment of its own

**Storage**: the song folders of spec 012; the add-on in `backing/band/` in Studio's data folder

**Testing**: `studio/run_tests.py`, with a fake band and recorded answers. The band's own checks (tuning, shapes, parts
adding up) run where the add-on or its packages are present, and skip with a message elsewhere

**Target Platform**: Windows x64 and macOS (Apple silicon and Intel)

**Performance Goals**: 3 minutes of song in under 1 minute, under 2 GB of memory

**Constraints**: works offline once installed; Studio's download grows by under 1 MB

## Constitution Check

| Principle | How the design meets it | Result |
|---|---|---|
| I. Every platform keeps working | One code path; the lock files differ by computer, as for splitting | Pass |
| II. Platform code is isolated | It stays in the shared add-on installer | Pass |
| III. Tests run without hardware | Fake band, recorded answers, no pedal | Pass |
| IV. User data and the pedal come first | Nothing is written to the pedal; `song.json` gains optional fields only | Pass |
| V. Small dependencies | Core adds none. The add-on is optional and listed in `THIRD_PARTY.md` | Pass |

## How it fits together

1. **Assistant**: `assistant/songs.py` holds the prompt, two schemas (full, and narrow for local models), the reading of
   key and tempo from the request, the repairs and the check. `api/assistant.py` gets the kind `song` beside `patches`
   and `themes`, so progress, cancel and the second attempt are the ones that exist.
2. **Page**: with the option on, the Assistant shows **Patches | Song** above the request. The plan is a card with its
   sections and chords, with title, key, tempo and parts to change, and **Make the song**.
3. **Band**: `backing/band/` in the source is run by the add-on's Python with `-I`: `worker.py PLAN.json SAMPLES OUT`. It
   reports progress by line, as the splitting worker does, with the network switched off.
4. **Library**: Studio moves the finished files into a new song at once, all or nothing.
5. **Switch**: on the band's page, in the Backing track panel. The Assistant screen does not mention it while it is off.

## Source Code

```text
studio/waveod_studio/
├── assistant/songs.py       NEW  prompt, schemas, key and tempo of the request, repair, check
├── assistant/mcp.py              propose_song, listed only with the option on
├── api/assistant.py              the kind 'song'; offered plans
├── api/songmaker.py         NEW  band_* and song_make* (contracts/operations.md)
├── backing/setup.py              the installer, shared by the two add-ons
├── backing/band.json, locks/band-*.txt   NEW  what is downloaded, pinned
└── backing/band/            NEW  engine.py, players.py, shapes.py, styles.py, worker.py
studio/ui/src/
├── components/SongPlan.svelte, BandSetup.svelte   NEW
└── lib/songmaker.svelte.ts  NEW
studio/tests/test_songmaker.py, test_band.py       NEW
tools/gen_band.py            NEW  builds the instrument set from pinned sources, and band.json
```

## Order of delivery

1. The band: engine, shapes and the eight styles for any key, with their checks. The owner listens before going on.
2. The installer and the instrument set.
3. The Assistant's side and the page.
4. Translations, manual, own-app tool.

**Dependency**: the demo songs' work on `backing-track-tool` is not committed yet. It adds part names and the panel's
pages (`backing.view`), which this feature uses. It is merged in here once committed, before step 3.

## Risks

| Risk | Answer |
|---|---|
| A style sounds right in the demo song's key only | Checks of range and tuning in 12 keys, and listening by the owner in two keys each |
| Two features change the same panel | Merge `backing-track-tool` first |
| A model invents a chord or a style | Fixed lists, checked twice |
| The published file moves or changes | SHA-256 in the source; the address is one line |

## Complexity Tracking

None.

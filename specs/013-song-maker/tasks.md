# Tasks: Song maker

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/operations.md](./contracts/operations.md), [quickstart.md](./quickstart.md)

`[P]` can be done at the same time as the other `[P]` tasks beside it.

## Phase 1: Foundation

- [x] T001 Measure the reduced instrument set, render time and a small local model (research R2, R4, R6)
- [x] T002 The owner's answers to C1 to C4, written in spec.md
- [ ] T003 Merge `backing-track-tool` once the demo songs are committed

## Phase 2: The band (story 1)

- [x] T004 `backing/band/engine.py` and `players.py` from the demo songs' code, reading the reduced set and its index,
  one part in memory at a time
- [x] T005 `backing/band/shapes.py`: guitar shapes for every chord in every key, with the check in `test_band.py` (FR-009)
- [x] T006 `backing/band/styles.py`: the eight styles for any key, tempo, form and set of parts
- [x] T007 `backing/band/worker.py`: the plan checked again, progress, parts and mix as 16-bit WAV (FR-002, FR-008)
- [x] T008 `test_band.py`: tuning in 12 keys, parts adding up, no clipping, same plan same song
- [ ] T009 The owner listens to each style in two keys (SC-003)

## Phase 3: The add-on (story 2)

- [x] T010 `tools/gen_band.py`: the instrument set from pinned sources, with its licences, `band.json` and the locks
- [x] T011 `backing/setup.py`: one installer for both add-ons; `test_backing_setup.py` passes unchanged
- [x] T012 `api/songmaker.py`: the option, `band_*`; `api/registry.py`; tests with fake downloads
- [x] T013 `BandSetup.svelte` in the Backing track panel, with the credits

## Phase 4: The assistant (stories 1 and 3)

- [x] T014 `assistant/songs.py`: prompts, schemas, key and tempo read from the request in five languages, repair, check
- [x] T015 The kind `song` in `api/assistant.py`; tests with recorded answers, and that nothing changes while it is off
- [x] T016 `song_plan_check`, `song_make`, `song_make_cancel`; the song put in the library all or nothing
- [x] T017 `SongPlan.svelte`, `songmaker.svelte.ts`, the **Patches | Song** choice, the demonstration backend
- [x] T018 Twenty requests that name a key and a tempo, with the smallest local model (SC-002)

## Phase 5: Own app, texts, manual

- [x] T019 `propose_song` in `assistant/mcp.py` and the service, only while the option is on (story 4)
- [x] T020 [P] Texts in five languages; `tools/i18n.py gen`, `check --strict`
- [x] T021 [P] Manual in English and Brazilian Portuguese, with pictures; `studio/README.md`; `THIRD_PARTY.md`
- [x] T022 [P] `docs/studio_api.md` by `python -m waveod_studio.api.reference`
- [x] T023 Packaging: the band's files in the macOS and Windows downloads; size within 1 MB (FR-014)

## Phase 6: Checks

- [x] T024 The whole flow in the Studio window on macOS (quickstart 1 to 7)
- [ ] T025 Publish the instrument set, after the owner approves the text, and install from the address
- [ ] T026 One request with each online provider, with the owner's account
- [ ] T027 Windows and Intel macOS (quickstart 8)

## Phase 7: Found at once, and loops (2026-12-31)

- [x] T028 **Patches | Song | Loop** always on the Assistant screen, the switch and the band's download there (FR-013)
- [x] T029 `kind` in the plan; loops in `engine.py`, `players.py`, `styles.py`; the seam measured in `test_band.py`
- [x] T030 Loops asked of the providers and the assistant app (`propose_loop`); bars and single instruments read from
  the request
- [x] T031 Saved set to repeat; repeated without a fade in `backing/player.py`; `song_export`
- [x] T032 [P] Texts, manual, API reference
- [ ] T033 The owner listens to loops going round

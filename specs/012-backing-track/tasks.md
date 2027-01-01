# Tasks: Backing track

**Input**: [spec.md](./spec.md), [plan.md](./plan.md), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/operations.md](./contracts/operations.md), [quickstart.md](./quickstart.md)

Tests are included: the constitution asks that they run without hardware, and FR-019 requires it. Paths are from the
repository's root. `[P]` means it can be done at the same time as the other `[P]` tasks beside it.

## Phase 1: Setup

- [x] T001 Create the package `studio/waveod_studio/backing/__init__.py` and `studio/waveod_studio/api/backing.py` with
  an empty `BackingOps(Host)`, added to `Api` in `studio/waveod_studio/webapp.py`
- [x] T002 [P] Add a button to the status bar that opens an empty overlay
  `studio/ui/src/components/BackingPanel.svelte`, as `ReampPanel.svelte` does

## Phase 2: Foundation (needed by every story)

- [x] T003 Move the search for the pedal's sound device from `studio/waveod_studio/reamp.py` to
  `studio/waveod_studio/audio.py`; `studio/tests/test_reamp.py` passes unchanged
- [x] T004 Add `studio/waveod_studio/backing/library.py`: create, list, read and delete song folders and `song.json`
  (data-model.md: `Song.version`, `Song.name`, `Song.frames`), written atomically
- [x] T005 Test the library in `studio/tests/test_backing.py`: a bad or half-written `song.json` is skipped, an id
  cannot leave the folder, delete touches nothing outside it (FR-015)

## Phase 3: Story 1, play a song through the pedal (P1, first pull request)

**Goal**: a song is heard from the pedal's outputs, outside the effects. **Independent test**: quickstart.md 1 to 5.

- [x] T006 [US1] Tests in `studio/tests/test_backing.py` with a fake `sounddevice`: samples only on channels 1 and 2
  (FR-001), no fallback device (FR-004), lost device stops and keeps the position, no call to the pedal (FR-003)
- [x] T007 [US1] `studio/waveod_studio/backing/player.py`: play, pause, stop, seek and level on `audio.py`'s device,
  from a memory-mapped `original.wav`, with a one-block ramp and the limiter of research R6 (data-model.md:
  `Song.gain_db`)
- [x] T008 [US1] Operations `songs`, `song_open`, `song_begin`, `song_chunk`, `song_end`, `song_delete`, `song_state`,
  `song_play`, `song_stop`, `song_seek`, `song_settings` in `studio/waveod_studio/api/backing.py`, with their effects
  in `studio/waveod_studio/api/registry.py`; length limit checked in `song_begin` (FR-002)
- [x] T009 [US1] One at a time (FR-007): playing a song stops re-amping and level measurement, and the reverse, with a
  message, in `studio/waveod_studio/webapp.py`; also stop before a firmware update and on close
- [x] T010 [US1] `studio/ui/src/lib/backing.svelte.ts`: decode at 44.1 kHz stereo, send 16-bit pieces, poll state
- [x] T011 [US1] `studio/ui/src/components/BackingPanel.svelte`: open a file, song list with sizes, waveform,
  transport, level, delete, and the notes on `Computer's sound`, MASTER and amplifiers

**Checkpoint**: usable on its own.

## Phase 4: Story 4, practise one passage (P2, first pull request)

**Independent test**: a 10 second passage repeats for 5 minutes without a click.

- [x] T012 [US4] Tests in `studio/tests/test_backing.py` for the passage's bounds, the faded repeat and reopening
- [x] T013 [US4] Passage and repeat in `studio/waveod_studio/backing/player.py` (data-model.md: `Song.region`,
  `Song.repeat`)
- [x] T014 [US4] Mark and repeat on the waveform in `studio/ui/src/components/BackingPanel.svelte`

## Phase 5: Story 5, use parts I already have (P3, first pull request)

It comes before stories 2 and 3 because it builds the part controls without the add-on.

**Independent test**: load four files of one song and leave one out.

- [x] T015 [US5] Tests in `studio/tests/test_backing.py`: parts in time to the sample (FR-005), left out, solo, levels,
  every part out is silence, all parts in at 0 dB plays `original.wav`
- [x] T016 [US5] Mix parts in `studio/waveod_studio/backing/player.py` (data-model.md: `Part.out`, `Part.gain_db`),
  with ramps; time one block in the test and fail above 5 ms
- [x] T017 [US5] `song_begin(part_of=)` and `song_parts` in `studio/waveod_studio/api/backing.py`: several files make
  one song (data-model.md: `Part.key`, `Part.name`); different lengths are reported and padded only after a yes; the
  sum is written as `original.wav`
- [x] T018 [US5] Part rows (leave out, solo, level) in `studio/ui/src/components/BackingPanel.svelte` (FR-013a)

## Phase 6: Story 6, the overlay (P1, first pull request)

**Independent test**: from each screen, load, pick, leave out a part, play and close.

- [x] T019 [US6] Song picker in `studio/ui/src/components/BackingPanel.svelte`: file button, drop a file on the overlay,
  and the list of loaded songs; everything goes through the API operations (FR-020, FR-022)
- [x] T020 [US6] Keep playing when the overlay is closed; playing state and stop in the status bar (FR-021)

## Phase 7: Story 7, use it from another program (P2, first pull request)

**Independent test**: with access on, a short program loads a file, leaves out a part and plays.

- [x] T021 [US7] Tests in `studio/tests/test_backing.py`: off by default, wrong token refused, only the listed
  operations, delete and add-on changes refused (FR-023, FR-024)
- [x] T022 [US7] `song_import(path)`: the window reads the file in pieces and decodes it, in
  `studio/waveod_studio/api/backing.py` and `studio/ui/src/lib/backing.svelte.ts`; audio file types only
- [x] T023 [US7] Serve the allowed operations on `studio/waveod_studio/assistant/bridge.py` behind a setting of their
  own, switched in the overlay, off by default
- [x] T024 [US7] `studio/waveod_studio/client.py` with one method per allowed operation, an example in
  `studio/README.md`, and its test against the bridge

## Phase 8: Finish the first pull request

- [x] T025 [P] Demo mode data for the overlay, beside the screens' in `studio/ui/src/lib/`
- [x] T026 [P] Texts in the translation catalogue for every language; `python3 tools/i18n.py gen` and `check --strict`
  (FR-018)
- [x] T027 [P] Regenerate `docs/studio_api.md`; describe the overlay in `studio/README.md` and `docs/manual/`
- [x] T028 Run `studio/run_tests.py` and `npm run check` in `studio/ui`; build the app with `tools/package_studio.py`
- [ ] T029 quickstart.md 1 to 5, 7 and 8 with a real pedal on macOS, then Windows (SC-001, SC-003, SC-004)

## Phase 9: Story 3, install the separation tool (P1, second pull request)

**Independent test**: on a computer without it, finish the setup with only what the screen says.

- [ ] T030 [US3] Trial before any code (research R7): install by hand on this computer; record size, time, memory,
  guitar quality, MPS or processor, and whether the lock installs on Intel macOS and Windows, in `research.md`. Stop
  and revise the spec if SC-002 cannot be met
- [x] T031 [US3] `studio/waveod_studio/backing/separate.json` and a generator `tools/gen_separator.py`: `uv`, Python,
  packages with hashes, model files (research R3) (FR-011)
- [x] T032 [US3] Tests in `studio/tests/test_backing_setup.py` with local fake downloads: nothing without `accept`,
  wrong checksum refused, resume, remove deletes only its folder
- [x] T033 [US3] `studio/waveod_studio/backing/setup.py`: check the computer and disk, install, verify, remove,
  reusing `fetch` from `studio/waveod_studio/assistant/local.py` (FR-009)
- [x] T034 [US3] `separator_info`, `separator_install`, `separator_remove` in `studio/waveod_studio/api/backing.py` and
  `registry.py`; keep the accepted model and revision in the preferences
- [x] T035 [US3] `studio/ui/src/components/BackingSetup.svelte`: source, size, disk, the notice of FR-012a with the
  publisher's link, accept, progress, cancel, remove; the notice readable afterwards (FR-010, FR-012b)
- [x] T036 [P] [US3] List Demucs, PyTorch and the model files with their terms in `THIRD_PARTY.md`

## Phase 10: Story 2, choose which parts to leave out (P1, second pull request)

**Independent test**: split a song, leave out each part, then two together.

- [x] T037 [US2] Tests in `studio/tests/test_backing.py` with a fake worker: progress, cancel, failure and full disk
  leave the song as it was (FR-013)
- [x] T038 [US2] `studio/waveod_studio/backing/worker.py`: load the local model file, `apply_model` with its callback,
  write the parts, report as in contracts/operations.md, network off (FR-008)
- [x] T039 [US2] `song_split` in `studio/waveod_studio/api/backing.py`: run the worker, move the parts in only when
  all are written (data-model.md: `Song.parts`, `Song.model`), kill it on cancel and on close (FR-014)
- [x] T040 [US2] Split button, model choice with the parts each gives, progress and "approximation" note in
  `studio/ui/src/components/BackingPanel.svelte` (FR-013b)

## Phase 11: Finish the second pull request

- [x] T041 Texts, demo, reference and manual as T025 to T027; keep the songs out of backups and logs (FR-016)
- [ ] T042 quickstart.md 6 and 9 on macOS and Windows with the packaged app (SC-002, SC-005, SC-006)
- [ ] T043 Ask someone new to it to leave out a part without help (SC-007), and compare Studio's size (SC-008)

## Phase 12: Demo songs (FR-025)

- [x] T044 `backing/demos.json`, `backing/demos.py` and the `song_demo*` operations, tests in
  `studio/tests/test_backing_demos.py`
- [x] T045 `BackingDemos.svelte`, texts, demonstration, manual, credits in `THIRD_PARTY.md`
- [x] T046 Publish the eight files at the address in `demos.json` and download each from there with `demos.py`
- [ ] T047 Download a demo song from the packaged app

## Order and parallel work

T001 → T003 to T005 → story 1 → stories 4, 5, 6 and 7 → first pull request. Story 3 needs T030 first; story 2 needs
story 3 and the part controls of story 5. In parallel: T002 with T001; T025 to T027; T036 with T033.

**Smallest useful result**: T001 to T011, playing a song through the pedal.

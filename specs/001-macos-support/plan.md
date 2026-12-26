# Implementation Plan: Studio tests on Windows and macOS

**Spec**: [spec.md](spec.md), User Story 1 (FR-001, FR-002, FR-003). Stories 2 and 3 are not planned yet.

## Approach

- **One runner**, `studio/run_tests.py` (standard library), used both locally and in CI. It runs each
  `studio/tests/test_*.py` in its own process, with a temporary home folder and the real MIDI ports hidden, so a
  run cannot touch the user's settings or a connected pedal.
- **No build needed**: `test_update.py` uses the built `out/QME-200_waveod.bin` when there is one, else the stock
  image in `blobs/`. `test_pack.py` expects the module to be missing when it cannot be built.
- **Skipped**: `test_emulator.py` needs a built firmware and an ELF; the runner says so.
- **Workflow**, `.github/workflows/studio-tests.yml`: Windows and macOS, Python 3.10 (the declared minimum) and
  3.13. Also loads the system MIDI API, checks the version and the translations, and type-checks and builds the
  interface.

## Constitution check

No product code changes (I, II). Tests need no pedal (III). No new runtime dependency (V).

## Not covered

Firmware tests, packaging the app, and branch protection (the repository owner's setting).

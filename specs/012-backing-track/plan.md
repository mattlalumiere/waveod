# Implementation Plan: Backing track

**Branch**: `backing-track` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

## Summary

A `Backing track` overlay in Studio, opened from the status bar on every screen, like re-amping. The page decodes a
song (as re-amping does), Studio keeps it on disk and plays it on the pedal's USB playback 1 and 2. An optional
add-on, installed into its own Python environment and run as a separate process, splits a song into parts; Studio
mixes the chosen parts live. No firmware change.

## Technical Context

**Language/Version**: Python (Studio's core, standard library only), TypeScript and Svelte 5 (the page)

**Primary Dependencies**: core: none new (`sounddevice`, already optional for re-amping). Add-on: Demucs 4.1.0 and
PyTorch, in an environment of their own, installed by a pinned `uv` (as spec 007 does)

**Storage**: a folder per song beside Studio's other data: 16-bit stereo WAV at 44.1 kHz and a `song.json`

**Testing**: `studio/run_tests.py`, with a fake audio module and a fake separation worker; no pedal, no download

**Target Platform**: Windows x64 and macOS (Apple silicon and Intel)

**Project Type**: desktop application

**Performance Goals**: a 23 ms audio block mixed well within its time (measured: 0.5 ms median for six parts in
plain Python on an Apple M4); a 4 minute song split in under 8 minutes (not measured, see research R7)

**Constraints**: works offline after installation; nothing sent anywhere; Studio's download grows by under 1 MB

**Scale/Scope**: songs of up to 15 minutes, 10 MB per minute per stored file

## Constitution Check

| Principle | How the design meets it | Result |
|---|---|---|
| I. Every platform keeps working | Same code on both; only the audio host API differs, as in re-amping | Pass |
| II. Platform code is isolated | Host API choice and environment paths stay in `audio.py` and `separate/setup.py` | Pass |
| III. Tests run without hardware | Fake `sounddevice`, fake worker; the real model is a manual check | Pass |
| IV. User data and the pedal come first | Nothing is written to the pedal; original files are only read | Pass |
| V. Small dependencies | Core adds none. The add-on is optional, listed in `THIRD_PARTY.md`, on every platform | Pass |

Rechecked after the design: no violations. One condition: Demucs and PyTorch must install on Intel macOS (research
R2). If they cannot, splitting is unavailable there and everything else works, which FR-017 allows.

## Project Structure

### Documentation (this feature)

```text
specs/012-backing-track/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md
├── contracts/operations.md
└── checklists/requirements.md
```

### Source Code (repository root)

```text
studio/waveod_studio/
├── audio.py                 NEW  finding the pedal's sound device, shared with reamp.py
├── backing/
│   ├── library.py           NEW  songs on disk: import, list, delete, sizes
│   ├── player.py            NEW  mixing and playing on playback 1 / 2
│   ├── separate.json        NEW  pinned runtime, packages and model files
│   ├── setup.py             NEW  install, verify and remove the add-on
│   └── worker.py            NEW  run by the add-on's Python: splits one song, reports progress
├── api/backing.py           NEW  the operations (contracts/operations.md)
├── client.py                NEW  the client library for other programs
├── assistant/bridge.py      the local door, also serving the backing operations when allowed
├── api/registry.py          their effects
└── reamp.py                 uses audio.py

studio/ui/src/
├── components/BackingPanel.svelte, BackingSetup.svelte    NEW
└── lib/backing.svelte.ts                                  NEW  decoding, sending, state

studio/tests/test_backing.py, test_backing_setup.py        NEW
```

**Structure Decision**: a `backing` package keeps the feature together, like `assistant`. Only `audio.py` is pulled
out of existing code, so that two players do not carry two copies of the device search.

## Delivery in two pull requests

1. **Play along** (stories 1, 4, 5, 6 and 7): no model, no download. It proves on a real pedal that the effects leave the
   song alone.
2. **Split** (stories 2 and 3): the add-on, its setup and the part controls. It starts with a measured trial (R7).

The branch is cut from `integration`, which has the same code as the open pull request #47. The pull requests depend
on #47 being merged, or are rebased if it changes.

## Complexity Tracking

None.

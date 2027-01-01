# Third-party code, data and tools

waveod itself is MIT licensed (`LICENSE`). These parts come from others, under their own terms.

## In this repository

| Part | Where | Author | Licence |
|---|---|---|---|
| LVGL 9.2.2 | `third_party/lvgl` (git submodule) | LVGL LLC and contributors | MIT |
| NeuralAmpModelerCore | `third_party/nam` (the Clone converter, `tools/clonefit`) | Steven Atkinson and contributors | MIT (`third_party/nam/LICENSE`) |
| Eigen | `third_party/nam/Dependencies/eigen` | the Eigen authors | MPL-2.0 (`COPYING.MPL2`, with the files under the other `COPYING.*`) |
| nlohmann/json | `third_party/nam/Dependencies/nlohmann` | Niels Lohmann | MIT |
| musl's single-precision sinf, cosf, expf, logf | `src/board/qme200/libm.c` (ported) | the musl authors (derived from FreeBSD's msun, Sun Microsystems) | MIT |
| CMSIS-DSP's real FFT, as the stock Harmony D module runs it | `src/blocks/fx/fft512.h`, `fft_tables.h` | Arm Limited | Apache-2.0 |
| Barlow Semi Condensed | `assets/fonts`, `studio/ui/src/assets/fonts` | Jeremy Tribby | SIL Open Font License 1.1 (`assets/fonts/src/OFL.txt`) |
| IBM Plex Sans and Mono | `studio/waveod_studio/fonts` | IBM | SIL Open Font License 1.1 (`studio/waveod_studio/fonts/OFL.txt`) |
| Practice loops, cut and assembled from Guitar-TECHS (not in the firmware) | `assets/practice` (changes listed in its README) | Hegel Pedroza, Termeh Taheri, Wallace Abreu, Ryan M. Corey, Iran R. Roman | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| The stock firmware update V1.2.2 | `blobs/` | Sonicake | Sonicake's (see `blobs/README.md`) |

The ports of the stock effects (`src/blocks/amps`, `drives`, `mods`, `delays`, `reverbs`, `dyn`, `fx`, `wah`,
`eq`, `clone`) and the tables generated from the stock firmware (`src/fw/globals_default.c`,
`src/fw/preset_default.c`, `src/board/qme200/board_v122.h`, the USB descriptors) are waveod's C written from the
stock firmware's machine code, so that both play and store the same; see `docs/stock_port.md`.

## In waveod Studio's download

`tools/package_studio.py` puts these in the app (`waveod-studio-vX.Y.Z-windows.zip`, `-macos.zip` and the Linux packages), each under its
own terms:

| Part | For | Licence |
|---|---|---|
| Python | the app's interpreter (PyInstaller) | PSF License |
| pywebview | the window | BSD-3-Clause |
| PySide6 with Qt and Qt WebEngine (Linux only) | the window's engine | LGPL-3.0; Chromium's parts under their own; source: https://download.qt.io/official_releases/QtForPython/ |
| QtPy (Linux only) | pywebview's way to Qt | MIT |
| sounddevice, with PortAudio | Reamp, the preset levelling and the backing track | MIT, MIT |
| the NAM -> Clone converter | `tools/clonefit` (with the NAM, Eigen and nlohmann parts above) | as above |

## Downloaded on request by the backing track, not included

Splitting a song is an add-on the person installs from waveod Studio after reading its terms. Studio ships none of
these files; they come from their publishers (versions pinned in `studio/waveod_studio/backing/`).

| Part | From | Licence |
|---|---|---|
| uv | github.com/astral-sh/uv | MIT or Apache-2.0 |
| CPython (the build uv fetches) | github.com/astral-sh/python-build-standalone | PSF License |
| Demucs 4.1.0 | PyPI | MIT |
| PyTorch | PyPI | BSD-3-Clause |
| NumPy and the other packages of `backing/locks/` | PyPI | each its own (BSD, MIT, Apache-2.0, MPL-2.0) |
| `lameenc` (with LAME), a dependency of Demucs that splitting does not use | PyPI | LGPL |
| Model files `htdemucs_6s`, `htdemucs` | huggingface.co/adefossez | **not clear**: the author says so, and that the six-part weights are probably CC BY-NC ([statement](https://github.com/adefossez/demucs#license)) |

## Downloaded on request by the song maker, not included

The band that plays the assistant's songs is an add-on the person installs from waveod Studio. Studio ships none of
these files (versions pinned in `studio/waveod_studio/backing/band.json` and `backing/locks/band-*`). uv and CPython
are the ones of the table above.

| Part | From | Licence |
|---|---|---|
| NumPy, SciPy | PyPI | BSD-3-Clause, with parts under their own |
| SoundFile, with libsndfile | PyPI | BSD-3-Clause; LGPL-2.1-or-later |
| cffi, pycparser | PyPI | MIT; BSD-3-Clause |

The instrument set, `waveod-band-1.zip`, is made by `tools/gen_band.py` from a selection of these recordings, trimmed,
faded, some mixed to mono, and stored as 16-bit FLAC. Its authors did not make or endorse it. The archive holds the
credits and licence of each.

| Instruments | Author | Licence |
|---|---|---|
| Salamander Grand Piano V3 | Alexander Holm | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/): credit required |
| [Big Rusty Drums](https://github.com/sfzinstruments/karoryfer.big-rusty-drums) | Karoryfer Samples | CC0 1.0 |
| [Black And Green Guitars](https://github.com/sfzinstruments/karoryfer.black-and-green-guitars) | Karoryfer Samples | CC0 1.0 |
| [Shinyguitar](https://github.com/sfzinstruments/karoryfer.shinyguitar) | Karoryfer Samples | CC0 1.0 |
| [Pastabass](https://github.com/sfzinstruments/karoryfer.pastabass) | Karoryfer Samples | CC0 1.0 |
| [Meatbass](https://github.com/sfzinstruments/karoryfer.meatbass) | Karoryfer Samples | CC0 1.0 |
| [Versilian Community Sample Library](https://github.com/sgossner/VCSL) | Versilian Studios | CC0 1.0 |
| [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE) | Versilian Studios | CC0 1.0 |

## Heard in the backing track's demo songs, not included

The demo songs were made for waveod and are downloaded one at a time on request. No sample is distributed by itself; the
songs were recorded with these:

| Part | From | Licence |
|---|---|---|
| Piano | Salamander Grand Piano V3 by Alexander Holm | CC BY 3.0 (credited in the app beside the songs) |
| Drums, electric and acoustic guitar, bass guitar, upright bass | Karoryfer Samples (Big Rusty Drums, Black And Green Guitars, Shinyguitar, Pastabass, Meatbass) | CC0 1.0 |
| Percussion | Versilian Community Sample Library | CC0 1.0 |
| Strings | VSCO 2 Community Edition | CC0 1.0 |
| "Silent Night" (Franz Xaver Gruber, 1818) | the melody | public domain |

## In fwports' download

`tools/package_fwports.py` puts these in the app (`fwports-vX.Y.Z-windows.zip`, `-macos.zip`), each under its own
terms:

| Part | For | Licence |
|---|---|---|
| Python | the app's interpreter (PyInstaller) | PSF License |
| pywebview | the window | BSD-3-Clause |
| Unicorn Engine 2.1.4 | the emulator (the bit-for-bit check) | GPL-2.0; source: https://github.com/unicorn-engine/unicorn/tree/2.1.4 |
| Capstone 5.0.9 | the disassembler (the delinker) | BSD-3-Clause |

## Used, not included

| Tool | For | Licence |
|---|---|---|
| Arm Toolchain for Embedded | the firmware and the modules | Apache-2.0 with LLVM exceptions |
| CMake, Ninja | the builds | BSD-3-Clause, Apache-2.0 |
| Unicorn Engine, Capstone | the ARM emulator (`tools/emu.py`) and the checks | GPL-2.0, BSD-3-Clause |
| NumPy | the checks | BSD-3-Clause |
| Svelte, Vite, TypeScript | waveod Studio's interface (`studio/ui`) | MIT, MIT, Apache-2.0 |
| pywebview | waveod Studio's window (`--web`) | BSD-3-Clause |
| Ghidra | reading the stock firmware | Apache-2.0 |

# Research: backing track

Checked on 2026-12-29 unless said otherwise.

## R1. Where the song goes

**Decision**: USB playback 1 and 2, through `sounddevice`, with channels 3 and 4 silent.
**Rationale**: the firmware adds playback 1 and 2 to the outputs after the effects, looper, output EQ and drums
(`src/engine/audio_engine.c`). Re-amping already opens the same four-channel device, past the system mixer.
**Alternatives**: the operating system's default output (would let the song leave the pedal, against FR-004).

## R2. How the separation tool is installed

**Decision**: a pinned `uv` creates an environment with a pinned Python 3.12, and installs Demucs 4.1.0 and PyTorch
from a lock file with hashes. It reuses the download, check and resume code of `assistant/local.py`.
**Rationale**: Studio's own Python stays free of dependencies. Demucs asks for `torch<2.3` and `numpy<2` on Intel
macOS, which only older Python versions have, so the add-on must pin its own.
**Alternatives**: bundling PyTorch in Studio (breaks SC-008; over 125 MB); a system Python (not reproducible).
**Found in the trial (R7)**: Demucs 4.1.0 imports NumPy without declaring it, so the lock names NumPy. It also
declares `sphn`, which has no Intel macOS wheel; loading a model and splitting never import it, so the Intel lock
overrides it away (`sphn ; sys_platform == 'never'`, `torch==2.2.2`, `numpy==1.26.4`).
**To verify**: installing and running the lock on Intel macOS and on Windows. So far it only resolves there.

## R3. The model files

**Decision**: Studio downloads the `.safetensors` file from the publisher's repository at a pinned revision, checks
its SHA-256, and the worker loads that local file with the network switched off.

| Model | Parts | Repository and revision | File, size, SHA-256 |
|---|---|---|---|
| Six parts | drums, bass, other, vocals, guitar, piano | `adefossez/HTDemucs-6s` at `3c5ee475` | `5c90dfd2.safetensors`, 55 MB, `d2a1745f…d411` |
| Four parts | drums, bass, other, vocals | `adefossez/HTDemucs` at `cbc8a9b1` | `955717e8.safetensors`, 84 MB, `d9fa1413…76dd` |

**Terms**: the code is MIT. The author says the licence of the weights is not clear, and that the six-part ones
probably are CC BY-NC ([README](https://github.com/adefossez/demucs#license)). Both get the notice of FR-012a.
**Alternatives**: letting Demucs fetch by name (not pinned, not checked); shipping the files (against FR-012).

## R4. How a song is read

**Decision**: the page decodes it with the window's own audio decoder at 44.1 kHz stereo and sends 16-bit samples in
pieces, as re-amping sends mono.
**Rationale**: no decoder dependency, and the worker reads only WAV files Studio wrote.
**Alternatives**: `ffmpeg` (not on most computers); Demucs' own reader (only there once the add-on is).
**Limit**: a 15 minute song is 160 MB of samples.
**Measured** (packaged app on macOS, Apple silicon, 2026-12-29): a 15 minute WAV imported by path, decoded and stored
in 6.4 s; a 12 s AAC file in 2.1 s. **To verify**: the same on Windows.

## R5. Mixing live

**Decision**: mix in Python in the audio callback, reading each part from a memory-mapped WAV. When nothing is left
out and every level is 0 dB, play the original file instead of the sum of the parts.
**Rationale**: measured 0.5 ms median, 0.6 ms worst of 500 blocks of 23 ms, for six parts (Apple M4). Playing the
original is exact, where the sum of the parts is only close.
**Alternatives**: mixing to a file after each change (breaks SC-005); NumPy (left out of the package today).
**To verify**: the time on a slow Windows computer.

## R6. Keeping the level below distortion

**Decision**: one gain for the whole mix, lowered at once when a block would clip and raised again over a second.
Part levels and switches ramp over one block.
**Rationale**: the balance between parts does not change, and there is no click.

## R8. Access for other programs

**Decision**: reuse the local door of spec 006 (`assistant/bridge.py`: this computer only, a fresh token in a file
only this user can read), behind its own setting, with a fixed list of backing operations. `client.py` wraps it.
A file loaded by path is decoded by the Studio window, as in R4, so there is one way of reading songs.
**Rationale**: it exists, opens nothing on the network and needs no new dependency.
**Alternatives**: an HTTP server (more to secure); the phone service of spec 010 (network access, not asked for).

## R7. The splitting trial

Run on 2026-12-29 on an Apple M4 (10 cores, 24 GB) with Python 3.12.16, Demucs 4.1.0, PyTorch 2.16.0 and NumPy
2.6.0, installed by `uv` from a lock with hashes. Both model files matched the checksums of R3. Loading the file
and splitting worked with the network blocked.

**Time and memory** (model load under 2 s on top; "graphics" is MPS, which runs both models):

| Song | Model | Graphics | Processor | Peak memory, graphics / processor |
|---|---|---|---|---|
| 4 minutes | six parts | 17 s | 34 s | 3.4 / 3.3 GB |
| 4 minutes | four parts | 17 s | 36 s | 3.0 / 2.6 GB |
| 15 minutes | six parts | 64 s | 172 s | 7.8 / 5.8 GB |

SC-002 (4 minutes of song in under 8 minutes) is met with a wide margin on this computer. Times for 30 s clips
varied between 3 and 20 s on graphics, so treat one figure as rough. No computer without Apple silicon was measured.

**Sizes**: the environment is 646 MB (PyTorch 545 MB of it), Python 71 MB, the two models 139 MB: about 860 MB
with `uv`'s cache removed (it holds 640 MB during installation). PyTorch's wheel is 125 MB for Apple silicon,
132 MB for Windows, 151 MB for Intel macOS. The Apple silicon wheel of 2.16.0 needs macOS 14; an older macOS
resolves to an older PyTorch.

**Quality**: signal-to-distortion ratio in dB (higher is closer to the true part) on three 30 s mixes of GarageBand
loops and a synthetic speaking voice. These are not real recordings and nobody has listened critically.

| Mix | Guitar | Guitar still heard when left out | Bass | Drums | Vocals | Electric piano |
|---|---|---|---|---|---|---|
| Blues rhythm guitar | 7.8 | -16 dB | 13.2 | 7.7 | 7.5 | 0.0 |
| Southern lead guitar | 9.3 | -16 dB | 14.6 | 12.2 | 10.2 | 0.7 |
| Distorted garage guitar | 2.4 | -2 dB | 3.6 | 14.1 | 9.5 | 0.0 |

The guitar part works well on two mixes and hardly at all on the third, where guitar and bass were not told apart.
The piano part caught next to none of the electric piano. The four-part model matches the six-part one on the
parts they share. The "approximation" note of FR-013b is needed.

**Consequences for the worker** (T038):
- Write the parts from the tensor's memory in one call (`ctypes.string_at`); going through its storage byte by
  byte took 17 s for 30 s of song.
- A 15 minute song peaks near 8 GB in one piece, so the worker splits two minute blocks overlapped by 5 s. Through
  Studio's own operations on 2026-12-29: 30 s in 5 s, 4 minutes in 17 s, the worker peaking at 3.4 GB for 4 minutes and 3.1 GB for 15, guitar
  7.8 dB as in one piece, error at the joins 1.5 times the typical second.

**The real install** (2026-12-29, same Mac, Studio's own operations, an empty data folder): six-part model in 30 s,
795 MB on disk (the screen says 855 MB) with the cache and downloads removed, nothing written outside `backing/addon/`
(no link in `~/.local/bin`). Then, with the network blocked for the whole process, a 4 minute split took 18 s, and
removing the add-on left the song and its parts.

## R9. An MLX engine for Apple silicon

Tried on 2026-12-29 on the Mac of R7 (Apple M4, 10 cores, 24 GB): [demucs-mlx](https://github.com/ssmall256/demucs-mlx)
1.6.1 with `mlx` 0.32.5 and NumPy, locked with hashes, and `htdemucs_6s.safetensors` (110 MB) from
[ssmall256/demucs-mlx](https://huggingface.co/ssmall256/demucs-mlx) at `35ecb1a9`; its digest matched the one built into
the package. It ran with the network blocked and never loaded PyTorch.

| | MLX | PyTorch (the worker) |
|---|---|---|
| 4 minute song | 14 to 16 s | 17 to 20 s |
| 15 minute song | 50 to 59 s | 74 s |
| Peak memory, 4 minutes | 4.2 to 5.0 GB with its cache limited, 11 GB without | 3.4 GB |
| Peak memory, 15 minutes | 6.8 GB with its cache limited | 3.1 GB |
| Packages on disk | 278 MB | 646 MB |
| Model file | 110 MB | 55 MB |
| Download, about | 235 MB | 240 MB |

**Quality** is the same: on the three mixes of R7 every part scores within 0.4 dB of PyTorch's against the truth.

**Limits of the measure**: this Mac's swap was nearly full (19.6 of 20 GB), and one PyTorch run of the 15 minute song
took 262 s before repeating in 74 s. Only the base M4 was tried. The author reports 2.7 times PyTorch's speed on an M4
Max with the four-part model; here it was about 1.3 times.

**Other**: Apple silicon only, the `mlx` wheels start at macOS 15, one maintainer. Its weights are a conversion tagged
MIT, which does not settle their licence (R3): the same notice would apply.

**Decision** (2026-12-29): left out. It saves a few seconds a song and about 300 MB of disk, asks for more memory,
and is a second path to keep tested on a newer macOS. The add-on keeps engines as data (`separate.json`,
`worker.ENGINES`), so it can be added later.

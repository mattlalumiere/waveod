# Research: song maker

Measured on 2026-12-30 on an Apple M4 (10 cores, 24 GB) unless said otherwise.

## R1. What the model sends

**Decision**: one JSON object against a schema, as for patches and themes (`assistant/sounds.py`). It names a style, a
key, a tempo, sections, their order and the parts, all from fixed lists. The band's code knows how a style is played.
**Alternatives**: notes or MIDI from the model (small models cannot, large ones vary, and nothing assures the sound);
Python from the model (refused: it would run unknown code on the person's computer).

## R2. The smallest local model (Qwen 3.5 4B, Studio's own setup)

Eight requests, twice: once with free chords, once choosing from named progressions.

| | Free chords | Named progressions |
|---|---|---|
| Keeps to the rules, first try | 7 of 8 | 4 of 8; the others invented a progression that was not in the list |
| Time | 9 to 22 s | 11 to 17 s |
| Chords that make musical sense | poor: a blues with wrong changes, chords outside the key | good where it kept to the list |
| Length | 33 to 109 s, asked for 120 to 240 | set by Studio |
| Key asked for in Spanish ("mi menor") | wrong (A minor) | wrong (A minor) |
| "A slow blues in A" | A major, right | A minor, with progressions that are not a blues |

The local server did not hold the model to the schema's lists, so the check in Studio is what counts.

**Decision**:
- A local model gets the narrow form. Studio reads the key and the tempo out of the request itself, in its five
  languages, and those win (FR-003).
- A progression that does not belong to the style and the mode is replaced by the style's own, not asked for again.
- Studio repeats sections until the song has a sensible length.
- An online model gets the full form, with chords per bar. **To verify**: no online provider was called.

## R3. How it is played

**Decision**: the code of the eight demo songs, turned from eight scripts into a band: `engine` (sampler, amps, organ,
effects, mastering), `players` (guitar, bass, keys, kit) and one arrangement per style that takes any key, tempo and
chords. One gain curve masters all parts, so they add up to the mix.
**Guitar shapes**: the scripts had shapes written by hand, and 11 of them were wrong. The band computes them from
movable forms, and a test checks every chord in every key (FR-009).
**Alternatives**: a SoundFont player (a poorer sound than the one approved); a music-generating model (gigabytes, no
separate parts, unclear terms).

## R4. The instrument set

The eight songs load 1,672 files, 914 MB, out of the sets below. The reduced set keeps every other pitch at most, two
takes per note, six strengths per drum, trims silence, cuts long tails and stores 16-bit FLAC, mono where the band mixes
to mono anyway. Pitch and level of each file are measured when the set is built, not on the person's computer.

| Set | Size | Difference from the full samples |
|---|---|---|
| As loaded by the demo songs | 914 MB | |
| Reduced, FLAC | 185 MB, about 195 with hand percussion | four songs measured: loudness equal within 0.1 dB, each octave band within 3 dB (the largest: the electric guitar's lowest band) |
| Reduced, Ogg Vorbis, high quality | 102 MB | coding error typically 37 dB below the note, worst 18 dB |
| Reduced, Ogg Vorbis, medium | 65 MB | typically 32 dB below, worst 11 dB |

**Decision** (recommended): FLAC. An amp model raises quiet coding errors, and nobody has compared them by ear.

| Instruments | From | Licence |
|---|---|---|
| Piano | Salamander Grand Piano, Alexander Holm | CC BY 3.0: credit and a note of the changes |
| Drums, electric and acoustic guitars, bass, upright bass | Karoryfer: Big Rusty Drums, Black And Green Guitars, Shinyguitar, Pastabass (`fetuccine`, layers 1 to 3), Meatbass | CC0 1.0 |
| Hand percussion | Versilian Community Sample Library | CC0 1.0 |
| Strings | VSCO 2 Community Edition | CC0 1.0 |
| Organ | made in code | |

jRhodes3d (CC BY 4.0) is in the scripts but no song uses it, so it is left out. The licence files were read in each
set's folder. The bass is the one the owner approved after refusing the first one.

## R5. Where rendering runs

**Decision**: an add-on in its own Python, installed by the code that installs Demucs (`backing/setup.py`) but in its own
folder, so that either can be removed alone. Packages: NumPy, SciPy and SoundFile, locked with hashes.
**Rationale**: the core stays on the standard library (constitution, V).

| | Apple silicon | Intel macOS | Windows |
|---|---|---|---|
| Program: `uv`, Python and packages, download | about 62 MB | about 76 MB | about 88 MB |
| Program on disk | about 175 MB | not measured | not measured |
| With the FLAC instruments: download, disk | about 255 MB, 370 MB | about 270 MB | about 285 MB |

SciPy's wheel asks for macOS 12 on Apple silicon. **To verify**: installing on Intel macOS and on Windows.

## R6. Time, memory and disk

- Songs of 136 to 170 s took 13 to 23 s from the reduced set, four at a time. They took 18 to 37 s from the full one.
- Peak memory was 2.4 to 3.5 GB. The band should mix each part as it is done, to stay under 2 GB.
- A song takes about 10 MB a minute for each part and for the mix: 180 MB for 3 minutes and 5 parts, as a split song.

## R7. Publishing the set

A file of about 195 MB fits a GitHub release (limit 2 GB a file). The demo songs are already published this way, on the
owner's repository. The address and the SHA-256 are pinned in the source, so the file can move with a new version of
Studio. Nothing was published for this feature.

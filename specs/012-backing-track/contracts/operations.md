# Contract: Studio operations for the backing track

Operations the page calls, in the same style as the rest (`docs/studio_api.md`, generated). Effects as in
`api/registry.py`: none of these writes to the pedal.

| Operation | Effect | Does |
|---|---|---|
| `songs()` | computer | the songs, their sizes and the total |
| `song_open(id)` | computer | one song with its parts and waveform; loads it in the player |
| `song_info()` | computer | the loaded song, without loading anything (the page reads again with it) |
| `song_begin(name, frames, part_of?)`, `song_chunk(data)`, `song_end()` | computer | a decoded file arriving: base64 16-bit stereo. `part_of` = `{name, files: [{name, frames}], pad}`, one begin to end per file; `song_begin` returns `{differ}`, `song_end` returns `{id}` after the last file |
| `song_delete(ids)` | computer | removes the songs' folders, never an original file |
| `song_state()` | computer | playing, position, peak, what stopped it |
| `song_play(on)` | live | starts or pauses; stops re-amping or a level measurement first, and says so |
| `song_stop()` | live | stops and returns to the passage's start |
| `song_seek(pos)` | computer | moves within the song |
| `song_settings(gain_db?, region?, repeat?)` | computer | kept with the song |
| `song_parts(changes)` | computer | left out and level per part, solo; heard at once |
| `separator_info()` | computer | installed or not, what this computer can do, models with parts, size, terms |
| `separator_install(model, accept)` | network | refuses unless `accept` names the model and revision shown |
| `separator_cancel()` | computer | stops the install; what was downloaded is taken up next time |
| `separator_remove(keep_songs)` | computer | removes only what Studio installed; `keep_songs` false also deletes the songs it split |
| `separator_terms(model?)` | computer | opens the publisher's statement, or the model's page, in the browser |
| `song_split(id, model?)` | computer | starts the worker (the preferred installed model when none is named); `song_state().split` follows it |
| `song_split_cancel()` | computer | stops it; the song stays as it was |
| `song_demos()` | computer | the demo songs that can be downloaded, and which are among the songs kept |
| `song_demo_get(id)` | network | downloads one, checked against its pinned SHA-256; `song_state().demo` follows it, and the window adds it |
| `song_demo_cancel()` | computer | stops it; what came is taken up next time |
| `song_demo_read(id, part)`, `song_demo_done(id, error?)` | computer | the window reads the parts it decodes, and says what became of the song |

Errors are messages from the translation catalogue. `song_split` without the add-on, or `separator_install` without
`accept`, changes nothing.

| `song_import(path)` | computer | asks the Studio window to load an audio file by path; returns its id |
| `song_import_read(token, offset)`, `song_import_done(token, id, error)` | computer | the window reads the file `song_state().wanted` names, and says what became of it |
| `song_access(on)` | computer | lets other programs in or not; kept |

## Other programs

Off unless the person turns it on. Allowed: `songs`, `song_open`, `song_info`, `song_import`, `song_split` (with the add-on already
installed), `song_split_cancel`, `song_parts`, `song_settings`, `song_state`, `song_play`, `song_stop`, `song_seek`. Everything else is
refused, `song_delete`, `song_demo_get` and `separator_*` changes included.

`waveod_studio/client.py`: `connect()` gives an object with one method per allowed operation, with the same names,
arguments and results. It raises a clear error when Studio is not running or access is off.

## Worker

`worker.py ENGINE MODEL_FILE INPUT.wav OUTPUT_FOLDER`, run by the add-on's Python. One JSON object per line on standard
output: `{"progress": 0.42}`, then `{"parts": ["drums", ...]}`, or `{"error": "...", "code": "memory"}`. Exit code 0
only when every part is written. Killing the process cancels. It opens no network connection. A long song is split in two minute blocks that overlap by 5 s and are blended.

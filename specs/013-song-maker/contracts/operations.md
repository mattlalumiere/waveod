# Operations: song maker

| Operation | Effect | What it does |
|---|---|---|
| `song_maker(on?)` | computer | whether the option is on; given a value, sets it |
| `band_info()` | computer | what the add-on is, its size, source, credits, whether it is installed, the install under way |
| `band_install(accept)` | network | downloads and installs it, in the background; `accept` names the version shown |
| `band_cancel()`, `band_remove()` | computer | stops the install (what came is kept); removes the add-on, not the songs |
| `assistant_start('song' or 'loop', provider, model, request)` | network | asks for a plan; `assistant_progress()` follows it |
| `song_plan_check(plan, tonic?)` | computer | a changed plan, checked: chords moved to `tonic` when given, length, disk space |
| `song_make(plan)` | computer | the band plays it, in the background; `song_state().make` follows it and gives the new song's id |
| `song_make_cancel()` | computer | stops it and leaves nothing behind |
| `song_export(id)` | computer | a loop into a WAV file the person chooses, as its parts are set; its path, or None |

Every one but `song_maker`, `band_info` and `song_export` is refused while the option is off. None is open to other programs through
the door of spec 012. The assistant app service lists `propose_song` and `propose_loop` only while the option is on; they show a plan in
Studio and make nothing.

The band's worker: `python -I worker.py PLAN.json INSTRUMENTS OUT`. One JSON object per line: `{"progress": 0.4,
"part": "bass"}`, then `{"parts": [...]}` or `{"error": ..., "code": "memory" | "disk" | "plan" | "failed"}`.

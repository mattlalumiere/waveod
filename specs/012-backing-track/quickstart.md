# Checking the backing track by hand

Automated: `python studio/run_tests.py backing backing_setup`, then the whole suite and `npm run check` in
`studio/ui`.

With a real pedal (needed once on macOS and once on Windows):

1. **Outside the chain**: play a song, change preset 20 times, bypass blocks. The song's sound must not change, and
   a recording of USB 1 to 4 must not contain it (SC-004).
2. **Level**: a new song starts quiet; MASTER and `Computer's sound` act on it; nothing stored changes.
3. **Unplug** while playing: it stops with a reason and does not start again on replug.
4. **One at a time**: start re-amping while a song plays, and the reverse.
5. **Long play**: a 5 minute song repeating for 30 minutes without dropouts (SC-003).
6. **Split** (second pull request): install from a clean state after reading the notice; split a 4 minute song and
   time it; leave out each part, then two; cancel a split half way; disconnect the network and split again.
7. **Overlay**: open it from each screen, drop a file on it, close it while playing and stop from the status bar.
8. **Other programs**: off by default; turned on, the example in `studio/README.md` loads, leaves out and plays.
9. **Remove** the add-on: only `backing/addon/` disappears.

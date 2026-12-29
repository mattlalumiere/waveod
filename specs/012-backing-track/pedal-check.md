# T029: checking the backing track on a real pedal (not done yet)

Do it once on macOS and once on Windows. Nothing here writes to the pedal or flashes it. Set MASTER low and use
headphones or full-range speakers before the first play.

## Start

Connect the pedal by USB in its `6 in, 4 out` setting and close the stock editor. From the checkout:

```bash
(cd studio/ui && npm ci && npm run build) && python3 -m venv /tmp/wv && /tmp/wv/bin/pip install pywebview==6.2.1 sounddevice==0.5.6
```

```bash
cd studio && /tmp/wv/bin/python -m waveod_studio --web
```

(On Windows: `studio\waveod-studio-web.bat`.)

## Steps

| # | Do | Expect |
|---|---|---|
| 1 | Open **Backing track**, drop a song on it, press **Play**. Note the time from opening the overlay. | Stereo from the pedal's outputs, within 1 minute of opening (SC-001). Nothing from the computer's speakers. |
| 2 | While it plays, change preset 20 times and switch blocks on and off. | Only the guitar changes. The song does not (SC-004). |
| 3 | Record USB inputs 1 to 4 in a DAW while the song plays (quit Studio's level tools first). | The song is in none of them. |
| 4 | Move **Song level**, MASTER, and the pedal's computer sound setting. | Each acts on the song. A new song starts quiet. After quitting, the pedal's settings are as before. |
| 5 | Unplug USB while playing, then plug it back. | It stops and says why, keeps its place, and does not start by itself. |
| 6 | Repeat 5 with the pedal switched off, and with the computer put to sleep. | The same. |
| 7 | Start **Reamp** while the song plays, then the reverse. Start **Level volumes** while the song plays. | One at a time, with a message naming what stopped. |
| 8 | Mark a 10 s passage, **Repeat** on, 5 minutes. Then a 5 minute song repeating for 30 minutes. | No click at the seam, no dropout (SC-003). |
| 9 | Open 4 files of one song together; leave out each, then two. | Heard at once (under a quarter of a second), no click, parts stay in time (SC-005). |
| 10 | Pause, resume and seek quickly, many times. | No freeze of the window, no stuck stream. |
| 11 | Open the overlay from each screen; close it while playing; press the square button in the status bar. | The song goes on closed, and stops from the bar. |
| 12 | Switch on **Let other programs control it** and run the example in `studio/README.md`. | It loads, leaves out a part and plays; the overlay shows it. |
| 13 | Windows only: open a 15 minute song. | It loads (measured on macOS only: 6 s). |

Step 10 matters most: closing the audio stream while it plays can only be proven on a real device.

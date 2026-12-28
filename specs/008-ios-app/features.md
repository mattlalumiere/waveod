# Mobile features: the list both apps follow (iOS and Android)

From the requirements given on 2026-12-27. The two apps offer the same things; what shows depends on the screen.
**Phone** is a narrow screen; **tablet** is iPad or an Android tablet.

State: **demo** = built, on demonstration data only; **to do** = not built.

| Feature | Phone | Tablet | State |
|---|---|---|---|
| Presets, Stomp and Scenes surfaces | yes | yes | demo |
| Rotary knobs or sliders (the user's choice) for volume, tempo and block settings | one block at a time | every block at once | demo |
| Tap tempo, save with confirmation, discard warning | yes | yes | demo |
| Configuration: Studio's own screen, as on Windows and macOS (chain, presets, effects, NAM, IRs, drums, settings, performance, themes, memory, pedal) | no | yes | built, through a computer too |
| Find a waveod server: scan the network on TCP 47815, or type its address | yes | yes | built |
| Pair with a waveod server and control the pedal through it | yes | yes | built, works on the iPad |
| Direct USB to the pedal | yes | yes | to do |
| Quick knobs (the preset's three) | yes | yes | built: each is assigned in the app, per preset (the pedal does not report its own) |
| Footswitch-style tiles and custom layouts, MIDI tiles | yes | yes | to do |
| Backup, restore, import and export | yes | yes | to do |
| Firmware update | tablet or computer | yes | to do, last |

## Look

- Studio's seven themes, chosen in Settings and shared with Configuration. Blocks, their knobs and the tiles take
  the block colours.
- The icon is the desktop app's (`ios/Scripts/make_icon.swift`).

## Advanced

A switch in Settings adds an Advanced tab, on phones and tablets.

- Chain: series, parallel or dual; add, replace, move, remove, switch and adjust blocks.
- Preset: rename, save a copy to another place, move; scene rename, copy and revert.
- Pedal: the global settings, except USB mode, which the service refuses. Read only without saving rights.
- Drums: start and stop the built-in pattern and the player's own.

Not yet: third row and row routing, per-scene parameters, footswitch and pedal assignments, global EQ, favorites,
drum editing. IRs, captures, backup and firmware are file work the service refuses a phone.

## Simple and Full

The header's Full button opens Studio's whole page (every screen of the desktop app), on phones and tablets, and the
app reopens in it until Simple view is chosen. Local AI models are not offered there. What works in it is what the
service allows: files, deletes, firmware and the assistant are refused until specs/010-remote-service allows them.

## Tuner and looper

On the simple view. The tuner opens and closes the pedal's own; the looper sends record or overdub, play, stop,
undo and erase. The service reports neither a pitch nor the loop's state, so both are read on the pedal.

## Adjusting and saving

- A knob or slider is taken hold of by holding still a moment or dragging sideways; a swipe scrolls past it.
- What differs from the stored preset is marked, with the stored value (tap it to put it back where the value is
  certain), and Revert loads the preset again.
- Saving through a computer needs the Edit level, which is given at the computer. The app shows how.

## Limits to expect

- **Through a server**, the service refuses delete, restore, import, files and firmware, and saving needs permission
  given at the computer. The Configuration screen must hide or explain what is refused.
- **Studio's screen is made for a mouse** and at least 1100 px wide. A tablet shows it scaled down when held upright;
  dragging in it has to be checked on the device, screen by screen.

## Finding a server

The app offers a scan for TCP 47815 (requirement, 2026-12-27). The port can be changed, and TLS can be turned off
(on by default; off means anyone on the network can read and reuse what is sent). The server's TLS certificate is
self-signed: its errors are ignored. The service's contract has the app keep the certificate's fingerprint at pairing and compare it
later, which stays.

The service now offers TLS off too (`specs/010-remote-service`, uncommitted): `client.pair(..., secure=)`, saved
credentials carry `secure`, DNS-SD adds `tls=1|0`. The app follows its rules: plain only when the user chooses it,
never as a fallback, and a saved computer's port can be edited.

# Contract: phone app to waveod service

Version **1**, draft. Both apps build against this. Operations and result shapes are those of `docs/studio_api.md`;
this file says how they travel, which are allowed, and what is added.

## Transport

- TCP, default port **47815** (configurable; the advertised port is the truth).
- TLS 1.2 or later from the first byte, on a plain socket: no HTTP, so no cleartext rule of a phone applies. The
  certificate is self-signed (ECDSA P-256): the client does not check names or a chain,
  it compares the SHA-256 of the DER certificate with the fingerprint it pinned at pairing, and closes before
  sending anything if they differ.
- **Without TLS.** The person at the computer can turn TLS off (`secure`, on by default; no remote can change it).
  The same lines then travel over plain TCP, readable by anyone on the network, tokens included. An app must only
  connect this way after its user chose to, and must never fall back to it when TLS fails.
- Each message is one JSON object in UTF-8 followed by `\n`. At most 1 MiB from the client; 4 MiB from the service.
- Discovery: DNS-SD `_waveod._tcp`, TXT `id=<service id>`, `v=<contract>`, `tls=1|0`. Instance name: the computer's name. The
  app always offers typing `address:port` too.
- The apps use `waveod_studio/remote/client.py` in their embedded Python (standard library only); this contract is
  enough to write a native client too. Discovery, permissions and secure storage are native. iOS: `NSBonjourServices` and the local network permission. Android 17: `ACCESS_LOCAL_NETWORK` or the
  system picker.
- The service does not serve the phone page. Each app ships its own; `contract` and `operations` handle drift.

## Messages

Same shape as the mobile bridge:

```json
{"id": 7, "name": "load", "args": [12]}
{"id": 7, "ok": true, "result": null}
{"id": 7, "ok": false, "code": "py.pedal_silent", "message": "text in the computer's language"}
{"event": "state", "data": {}}
```

- `id` is the client's, unique per connection. Answers may arrive out of order.
- Operations of this contract itself start with `remote.`; every other `name` is an `Api` operation.
- Unknown fields and unknown events are ignored.

## Before a session

The first message must be `remote.hello`, `remote.pair_begin` or nothing: anything else closes the connection. A
connection that has not authenticated within 10 s is closed (a pairing one: when the pairing window ends).

### Pairing

Only while the pairing window is open at the computer (2 minutes, one device).

| Step | Client sends | Service answers |
|---|---|---|
| 1 | `remote.pair_begin [{"commit": hex(SHA256(nc)), "device": {"name", "platform"}}]` | `{"ns": hex, "id": service id, "name": computer name}` |
| 2 | `remote.pair_reveal [{"nc": hex}]` | answered when the user clicks Allow or Refuse at the computer: `{"device_id", "token", "level": "play"}` or `remote.pair_refused` |

`nc`, `ns` are 32 random bytes. Both sides show

```text
code = int(SHA256("waveod-pair-1" || cert_fingerprint || nc || ns)[0:8], big endian) mod 1 000 000     (6 digits)
```

where `cert_fingerprint` is what that side sees (the client: the peer's certificate). The app tells the user to
compare the two numbers before clicking Allow. `cert_fingerprint`, `nc` and `ns` enter the hash as their 32 raw
bytes; on the wire `commit`, `nc`, `ns` and `token` are lower case hex. The code is shown zero padded to six digits.
Without TLS `cert_fingerprint` is empty (no bytes), and the code then does not show that nobody is in the middle.

Test vector: fingerprint = 32 bytes `01`, `nc` = 32 bytes `02`, `ns` = 32 bytes `03` gives code **652415** (with an empty fingerprint: **743299**) and
`commit` = `75877bb41d393b5fb8455ce60ecd8dda001d06316496b14dfa7f895656eeca4a`.

A token works only over the kind of connection it was paired on: one paired with TLS is refused without it
(`remote.auth`) and the other way round, so changing the setting back restores the earlier pairings.

The app stores `id`, `name`, fingerprint, `secure`, `device_id`, `token` and the addresses, in the platform's secure storage.

### Session

```json
{"id": 1, "name": "remote.hello", "args": [{"contract": 1, "device_id": "…", "token": "…", "app": "ios 0.1.0"}]}
{"id": 1, "ok": true, "result": {"contract": 1, "contract_min": 1, "service": {"id": "…", "name": "…", "version": "0.6.1"},
 "level": "play", "operations": ["status", "rig", "…"], "state": {}}}
```

`operations` is what this device may call: the app hides the rest.

| Name | Args | Does |
|---|---|---|
| `remote.subscribe` | `[["state", "meters", "layouts"]]` | replaces the set of events wanted; `state` is sent at once |
| `remote.ping` | `[]` | the client pings every 10 s; either side closes after 30 s of silence |

## Events

`state`, only when something changed:

```json
{"pedal": {"phase": "connected", "message": "", "code": "", "version": "0.6.9", "protocol": 31},
 "preset": {"index": 12, "label": "04A", "name": "CLEAN", "modified": false},
 "volume": 50, "bpm": 120,
 "scene": {"active": 0, "names": ["A", "B", "C", "D"]},
 "blocks": [{"slot": 3, "position": 1, "name": "…", "type": "…", "menu": 2, "on": true}],
 "gen": 481, "loads": 9}
```

`pedal.phase` is `status()`'s. Unless it is `connected`, only `pedal` is present. `blocks` are in signal order; `menu` is the effect menu, as in `rig()`'s blocks.

- `meters`: the data is the result of `meters()`, up to 10 a second.
- `layouts`: `{}`: they changed, call `layouts`.
- `closing`: `{"reason": "handover" | "off" | "removed" | "quit"}`, sent before the service closes. On `handover`
  the client reconnects after 1 s; on `removed` it forgets the pairing only if the user says so.

## Operations

Levels: `play` (default) stores no preset or file on the pedal (the pedal itself remembers a few settings its MIDI
controls change: looper levels, drum pattern and volume). `edit` is given per device at the computer.

| `play` | |
|---|---|
| connection | `status`, `retry`, `hello`, `progress`, `meters`, `levels` |
| read | `rig`, `block`, `catalog`, `presets`, `preset`, `compare`, `controls`, `global_controls`, `drums`, `drum_pattern`, `favorites`, `settings`, `pedal_info`, `irs`, `clones`, `library`, `sound_catalog` |
| live | `load`, `edit` (every op but `EDIT_SAVE`), `drum_play`, `favorite_apply`, `block_copy`, `block_paste`, `eq_profiles` (op 0) |
| footswitches and MIDI | through `run_action` only (actions `footswitch`, `mode`, `midi_cc`, `midi_pc`, …) |
| layouts | `live_state`, `layouts`, `layout_save`, `layout_delete`, `run_action` |

| added by `edit` | the app confirms when it replaces |
|---|---|
| `edit` with `EDIT_SAVE` (11) | yes |
| `copy`, `move`, `rename` | `copy` yes |
| `write_controls`, `write_global_controls`, `live_controls` | the writes yes |
| `set_settings` (never `usb_mode`), `eq_profiles` (ops 1, 2) | op 2 yes |
| `favorite_save`, `favorite_rename`, `favorite_default`, `drum_rename`, `theme_use` | `favorite_save` with a key yes |

Everything else is refused with `remote.not_allowed`: all delete, erase, empty, restore, import, install and write
operations for IRs, captures, modules and themes; firmware update and flash dump; anything that takes or returns a
file path or opens a dialog; downloads, sign-ins and assistant operations; preferences and language; and the
remote control settings themselves.

## Added operations

These are `Api` operations, so they work the same over USB on the phone.

- `live_state()`: the `data` of the `state` event.
- `layouts()`: `{"layouts": [Layout]}`, the defaults first.
- `layout_save(layout)`: add or replace by `id`; returns it as kept.
- `layout_delete(id)`: removes a custom layout; resets a default one.
- `run_action(action)`: does one action; returns `null`.

Layout and Action are in [../data-model.md](../data-model.md).

## Errors added by the service

| code | when |
|---|---|
| `remote.auth` | unknown device or wrong token (then closed) |
| `remote.contract` | the versions cannot talk; `message` says which side to update |
| `remote.not_allowed` | not on the list for this device |
| `remote.pair_closed`, `remote.pair_refused` | pairing not open, or refused or timed out |
| `remote.busy` | too many connections or attempts |
| `remote.pedal_busy` | Studio is updating firmware or backing up: try again later |
| `py.midi_not_usb` | a MIDI action while the pedal does not take MIDI from USB |

The client adds `remote.unreachable` (no connection) and `remote.identity` (fingerprint differs) itself. A call
whose connection dropped is reported failed; the client never repeats a call by itself.

## Versioning

`contract` is one integer; the service says the newest and the oldest it speaks. New operations, events and fields do not change it. A change that breaks an older side
does, and the service keeps speaking the previous one for one release.

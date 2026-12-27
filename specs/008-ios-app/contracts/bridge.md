# Contract: page to Python on mobile

One contract for iOS and Android. The shape is the one in the Android plan
(`specs/007-android-app/contracts/bridge.md`, branch `android-app`); it moves next to the shared code once an owner
is chosen. The page keeps calling `window.pywebview.api.NAME(...args)` (`studio/ui/src/lib/api.ts` unchanged): the
shell injects that object before the page's scripts and then fires `pywebviewready`.

## Messages

- Page to host: `{ "id": 7, "name": "rig", "args": [] }`
- Host to page: `{ "id": 7, "ok": true, "result": {} }` or
  `{ "id": 7, "ok": false, "message": "text in the person's language", "code": "py.pedal_silent" }`

A failure rejects the promise with an `Error` carrying `message`, as pywebview does.

## Rules

- Only names on the allow list run. Anything else is refused, private members of `Api` included.
- Never on the list in the first release: `update_firmware`, `dump_flash`, bench, re-amp, level matching,
  latency, local model and assistant app operations.
- Calls run off the main thread and may overlap; `Api` serialises the ones that reach the pedal. `status`,
  `progress`, `meters`, `levels` and the cancel calls must not wait behind a long call.
- Only the bundled page can reach the bridge. Other links open in Safari.
- Values are what `docs/studio_api.md` describes. Nothing is added or renamed for mobile.
- Operations that open a file dialog use the host's picker and return `null` when cancelled.
- The API never asks for confirmation; the page does, as on the desktop.
- When the app returns to the foreground it calls `retry()`.

## Host interface on iOS

| Need | iOS |
|---|---|
| pick a file to open | document picker, the file copied into the container |
| save a file | write to a temporary file, then export with the share sheet |
| data folder | Application Support |
| secrets (later) | Keychain |
| keep awake during a long task | idle timer off, background task |

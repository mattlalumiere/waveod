# Contract: the page to Studio bridge on a phone

The page sees what pywebview gives it on the desktop, so `lib/api.ts` is unchanged:

```ts
window.pywebview.api.NAME(...args): Promise<result>   // then: dispatch 'pywebviewready'
```

## Two ways

Both ways go to Python on the phone, as below. The dispatcher there targets either the local `Api` or the service's
client; how calls travel to the computer is `specs/010-remote-service/contracts/remote-api.md`.

## Messages

The same shapes as `specs/008-ios-app/contracts/bridge.md` and the service contract.

```json
{ "id": 7, "name": "rig", "args": [] }
```

```json
{ "id": 7, "ok": true, "result": {} }
{ "id": 7, "ok": false, "message": "text in the person's language", "code": "py.pedal_disconnected" }
```

A failure rejects the promise with an `Error` whose message is in the user's language.

## Rules

- Every operation in `api/registry.py` is listed as offered or left out, with a reason. Only offered names run;
  private members of `Api` never do.
- The offered list grows story by story. Left out in the first release: `update_firmware`, `dump_flash`,
  bench, re-amp, level matching, latency, local model and MCP operations.
- Calls run off the UI thread. `status`, `progress`, `meters`, `levels` and cancel calls must not wait behind a
  long one, as on the desktop.
- Only the bundled page can reach the bridge. Other links open in the phone's browser.
- Secrets are never returned or logged (spec 003, FR-005).
- When the app returns to the foreground it calls `retry()`.

## Files

`pick_*` and save operations use Android's picker. The host copies the chosen file into the cache and gives
`Api` that path; a saved file is written to the cache and then copied to the chosen place. A cancelled picker
returns `null`, as on the desktop.

## Server scan

The page asks the shell to scan; iOS does it through `webkit.messageHandlers.scan`, in Swift. Android needs the same
request and reply behind one name the page can use on both. The name is for the shared page to define (iOS work).

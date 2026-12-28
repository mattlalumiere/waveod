# Validation guide: waveod for Android

Nothing here exists yet; these are the checks the tasks must make pass.

## Tools on this Mac (2026-12-27)

Android Studio 2026.2 (Homebrew cask, its bundled Java 25.0.4) and the SDK command-line tools 17093898. Google's SDK licence accepted
by the owner on 2026-12-27. SDK in `~/Library/Android/sdk`: platform 36, build tools 36.0.0, platform tools 37.0.3,
emulator 37.3.10, system image `android-36/google_apis/arm64-v8a`. The command-line tool reports usage to Google
unless run with `--no-metrics`.

## Build and run the trial

```bash
cd android && JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" ./gradlew :app:assembleDebug
```

The build needs Python 3.15 on the computer, and the SDK's place in `android/local.properties` (`sdk.dir=...`, not
in the repository). Install `android/app/build/outputs/apk/debug/app-debug.apk` with `adb install -r`; the result
is on the screen and in `adb logcat -s waveodTrial`.

If the project sits in a folder that iCloud Drive syncs, builds can fail or stall on duplicate `name 2` files.
Build elsewhere with a Gradle init script that sets `layout.buildDirectory`.

## Without hardware

```bash
python studio/run_tests.py androidmidi mobile
```

```bash
cd android && ./gradlew test
```

Android emulator against the emulated pedal (needs a built firmware and its ELF; skips otherwise): start the
emulator bridge on the computer, install the debug build, run `./gradlew connectedDebugAndroidTest`. Expected:
connects, lists 240 places, switches a preset, changes a setting and reads it back.

## Through a computer

Once the `specs/010-remote-service` service exists: run it on the computer with a pretend pedal, set up the phone, then check
SC-001 to SC-003, a network drop, a sleeping phone and a second phone that was not allowed.

## On a real phone by cable (no writes to the pedal's storage)

Switching a preset and turning a knob change what the pedal plays but store nothing. Even these are run only when
the owner says the pedal may be used.

1. Plug in: the app connects and shows the firmware version (SC-001).
2. Switch presets on the pedal and on the phone (SC-002, SC-003).
3. 500 info and preset-list reads in a loop: none lost (SC-004).
4. Try the C to C cable and the OTG adapter; note which work.
5. Play music on the phone while connected; note where it comes out.
6. Unplug and replug, lock the screen, switch apps; the app recovers.
7. Set the pedal to 2 in / 2 out: the app says what to do.

## Writes (only with the owner's go-ahead, after a backup taken with desktop Studio)

Save to an empty place, rename, erase and undo, restore a backup and compare all 240 places (SC-005).

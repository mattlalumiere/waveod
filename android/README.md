# waveod for Android phones and tablets

The same screens as the iOS app (`studio/ui/src/phone/`) with an Android shell. The app controls the pedal through
waveod Studio on a computer on the same network; with no computer paired it plays a demonstration pedal.
Spec: `specs/007-android-app`.

Needs Android Studio with its SDK, and Python 3.15 on the computer that builds (Chaquopy compiles the app's Python).

    (cd studio/ui && npm ci && npm run build:phone)    # the screens, again after changing them
    cd android && ./gradlew :app:assembleDebug
    adb install -r app/build/outputs/apk/debug/app-debug.apk

In a folder that iCloud Drive syncs, Gradle's output gets "name 2" copies and the build fails: keep the checkout
elsewhere, or move the build directory out of it with an init script (`-I`).

## Pairing with a computer

On the computer, under Remote control, turn on "Allow remote control" and press "Pair a mobile device". In the app,
open Settings, press "Find servers" (or type the address), press Pair, check that both show the same number and click
Allow on the computer.

## The direct cable

`MidiBridge.kt` and `studio/waveod_studio/usb/androidmidi.py` read a pedal plugged into the device (tried with a
real pedal, reading only). The screens do not use them yet.

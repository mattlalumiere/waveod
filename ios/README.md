# waveod for iPhone and iPad

Early stage (specs/008-ios-app). The app shows the phone screens with a demonstration pedal: it connects to nothing
yet. Launched with `-trial` it runs `Spike/spike.py` instead, which opens no device.

    ios/Scripts/fetch_python.sh      # once: downloads the Python runtime into ios/Vendor (86 MB)
    (cd studio/ui && npm ci && npm run build:phone)    # the phone screens, again after changing them

To run on a device, put `DEVELOPMENT_TEAM = <your team id>` in `ios/Local.xcconfig` (not committed). With a free
Apple ID the app stops opening after 7 days until installed again.

Then build the `Waveod` scheme of `ios/Waveod.xcodeproj`.

## Pairing with a computer

The app controls the pedal through waveod Studio on a computer (`specs/010-remote-service`). On the computer, under
Remote control, turn on "Allow remote control" and press "Pair a mobile device". In the app, open Settings, press
"Find servers" (or type the address), press Pair, check that both show the same number and click Allow on the computer.

The build takes `remote/client.py` and `wire.py` from the checkout beside this one (`waveod-remote-service`, or
`WAVEOD_SERVICE`) until that branch is merged here.

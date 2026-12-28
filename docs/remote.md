# Remote control from a phone

waveod Studio can let the waveod apps for iPhone and Android control the pedal over your network. The pedal stays
plugged into the computer by USB; the phone talks to the computer.

It is **off until you turn it on**, it answers only on your local network, and only devices you paired can use it.

## Turn it on

1. In waveod Studio open **Pedal › Remote control** and switch on **Allow remote control**.
2. The first time, Windows or macOS may ask whether the app may accept incoming connections. Allow it on private
   networks.

From the sources, install the extra first: `pip install -e "studio[web,service]"`.

## Pair a phone

1. Press **Pair a mobile device**. You have two minutes.
2. In the app on the phone, choose the computer. If it is not listed, type the address and port shown in the card.
3. Both screens show six digits. Press **Allow** only if they are the same.

**Remove** disconnects a phone at once; it has to pair again to come back.

## Port and secure connection

**Port** is 47815 unless you change it (1024 to 65535). If a phone then does not find the computer, type the new port
in the app.

**Secure connection** is on, and should stay on. With it off, anyone on the same network can read everything sent,
including a paired device's secret, and use it to control the pedal; the six digits no longer protect pairing against
someone in the middle. A device connects only the way it was paired: after switching, pair it again, or switch back.
The phone app has to support connecting without it.

## What a phone may do

| Level | May |
|---|---|
| **Play** (a new phone) | choose presets and scenes, switch blocks, turn knobs, press footswitches, send MIDI, edit the remote's layouts. Nothing is stored on the pedal. |
| **Edit** | also save, rename, copy and move presets, change controls and settings. |
| **Full** | also delete and restore, export and import presets and backups, install effects, captures, IRs and themes, use the assistant with the providers set up on the computer, and update the firmware. |

**Full** asks for confirmation when you give it, and needs the secure connection. Give it only to your own devices:
whoever holds one can erase what is on the pedal. A **firmware update** started from a phone also waits for **Write
it** in Studio's window on the computer, so Studio has to be open; the service without the window refuses it.

API keys, sign-ins, the computer's settings and remote control itself can be changed only on the computer. The exact
list is in the [contract](../specs/010-remote-service/contracts/remote-api.md).

## Layouts

A phone starts with three: **Presets**, **Stomp** and **Scenes**. They can be changed, and more added. The computer
keeps them, so every paired phone sees the same ones.

A button can also press the pedal's footswitches or send a MIDI control or program change. MIDI goes through the
pedal's USB MIDI input: **Settings › MIDI** on the pedal has to take MIDI from USB. The pedal does not say which
footswitch mode it is in, so a footswitch button does what that footswitch does at that moment.

## Without the window

Switch on **Run at login, without the window**, or run it by hand:

```
python -m waveod_studio service run
```

```
python -m waveod_studio service status
```

The service serves only while remote control is on. When you open waveod Studio it hands the pedal over, the Studio
serves the phones, and the service takes the pedal back when the window closes. Other programs that use the pedal
(the original editor) still need it for themselves: close them.

The packaged app takes the same words: `waveod-studio service run`. The log is `service.log` in waveod Studio's data
folder.

## For developers

No pedal is needed: the service runs against the emulated firmware, whether or not remote control is switched on, and
`--pair` lets one phone pair, confirmed in the terminal.

```
python -m waveod_studio service run --emu out/QME-200_waveod.bin --pair
```

## Security

- TLS (unless you turn **Secure connection** off) with a certificate made on your computer. The phone remembers its fingerprint at pairing and refuses any other.
- The six digits are derived from the certificate and two random numbers, one committed to before the other is seen,
  so someone in the middle cannot make both screens agree.
- Each phone has its own secret. The computer keeps only its SHA-256.
- A phone never names a file on the computer. What it sends or receives goes through a temporary folder of its own,
  removed when it disconnects.
- Connections from public addresses are dropped, and repeated failures are ignored for a while.
- The key and `remote.json` are in waveod Studio's data folder, readable by your user only. Anyone who can read your
  files can read them.

## When it does not work

- **The phone does not find the computer**: both must be on the same network (guest Wi-Fi often separates devices).
  Type the address by hand, and check the computer's firewall.
- **"This is not the computer this phone was paired with"**: the computer's key changed (its data folder was
  cleared). Pair again.
- **The pedal is busy**: another program has it.

"""The pedal's sound device, for the players that send it sound: re-amping (reamp.py) and the backing track
(backing/player.py). Through PortAudio (the optional sounddevice package), past the operating system's mixer:
Windows sets the pedal up as a stereo device and its mixer would drop the other channels, so WDM-KS there, Core
Audio on macOS. Only the pedal is ever looked for: no other device takes its place.
"""
import sys

CHANNELS = 4            # the pedal's playback: 1 / 2 to the outputs, 3 into the chain, 4 unused


def module():
    """the sounddevice module, or None when it (or PortAudio) is not installed"""
    try:
        import sounddevice
        return sounddevice
    except (ImportError, OSError):
        return None


def host_api():
    """the PortAudio host API that reaches the pedal without the system's mixer"""
    return 'WDM-KS' if sys.platform == 'win32' else 'Core Audio' if sys.platform == 'darwin' else ''


def find_output(sd):
    """the pedal's four channel playback among the devices PortAudio listed, or None"""
    want = host_api()
    apis = sd.query_hostapis()
    for i, d in enumerate(sd.query_devices()):
        if (d['max_output_channels'] >= CHANNELS and 'matribox' in d['name'].lower()
                and want in apis[d['hostapi']]['name']):
            return i
    return None


def output(sd):
    """find_output, listing the devices again when the pedal was plugged in after the first list; do not call it
    while a stream is open (listing again closes them all)"""
    dev = find_output(sd)
    if dev is None:
        sd._terminate()
        sd._initialize()
        dev = find_output(sd)
    return dev

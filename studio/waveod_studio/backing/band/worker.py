"""Plays one song, run by the band's own Python (never by Studio's):

    python -I worker.py PLAN.json INSTRUMENTS OUTPUT_FOLDER

PLAN.json is a plan (plan.py), checked again here. OUTPUT_FOLDER gets part-<n>.wav for each of its parts, in the
plan's order, and original.wav, the mix they add up to: 16-bit stereo at 44.1 kHz, as Studio keeps songs. One JSON
object per line on standard output: {"progress": 0.42, "part": "bass"}, then {"parts": [...], "frames": n}, or
{"error": "...", "code": "plan" | "memory" | "disk" | "failed"}. Exit code 0 only when every file is written; killing
the process cancels. It opens no network connection."""
import errno
import json
import os
import socket
import struct
import sys

sys.dont_write_bytecode = True                  # nothing is written into the app, which is signed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))         # python -I leaves this folder out

RATE = 44100


def say(**message):
    sys.stdout.write(json.dumps(message) + '\n')
    sys.stdout.flush()


def no_network():
    def refuse(*_a, **_k):
        raise OSError('the band does not use the network')
    socket.socket.connect = socket.socket.connect_ex = socket.getaddrinfo = refuse


def write(path, x):
    """a sound as the song files Studio reads (backing/library.py wav_header)"""
    import numpy as np
    pcm = np.clip(np.round(x * 32768), -32768, 32767).astype('<i2')
    size = pcm.size * 2
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + size, b'WAVE', b'fmt ', 16, 1, 2, RATE, RATE * 4, 4, 16,
                            b'data', size))
        f.write(pcm.tobytes())


def perform(plan, instruments, out):
    import engine
    import styles
    engine.open_set(instruments)
    parts, mix = styles.play(plan, lambda done, part: say(progress=round(done * .97, 3), part=part))
    os.makedirs(out, exist_ok=True)
    for n, name in enumerate(plan['parts']):
        write(os.path.join(out, 'part-%d.wav' % n), parts[name])
    write(os.path.join(out, 'original.wav'), mix)
    say(progress=1.0, part='')
    say(parts=plan['parts'], frames=len(mix))


def main(argv):
    no_network()
    path, instruments, out = argv
    if hasattr(os, 'nice'):
        os.nice(5)                              # a song may be playing meanwhile
    import plan as P
    try:
        with open(path, encoding='utf-8') as f:
            plan = P.check(json.load(f))
        perform(plan, instruments, out)
    except P.Invalid as e:
        say(error=str(e)[:300], code='plan')
    except MemoryError:
        say(error='', code='memory')
    except OSError as e:
        say(error=str(e)[:300], code='disk' if e.errno == errno.ENOSPC else 'failed')
    except Exception as e:                      # whatever it was, Studio has to be told
        say(error='%s: %s' % (type(e).__name__, str(e)[:300]), code='failed')
    else:
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

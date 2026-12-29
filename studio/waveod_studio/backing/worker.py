"""Splits one song into its parts, run by the separation add-on's own Python (never by Studio's):

    python -I worker.py ENGINE MODEL_FILE INPUT.wav OUTPUT_FOLDER

INPUT is a song as Studio keeps it (16-bit stereo, 44.1 kHz). One part per source of the model is written to
OUTPUT_FOLDER/<source>.wav, of the same length. One JSON object per line on standard output: {"progress": 0.42}, then
{"parts": [...]}, or {"error": "...", "code": "memory" | "disk" | "failed"}. Exit code 0 only when every part is
written; killing the process cancels. It opens no network connection. A long song is split in blocks that overlap, so
the memory it takes does not grow with its length."""
import ctypes
import errno
import json
import os
import socket
import struct
import sys
import wave

RATE = 44100
BLOCK = 120 * RATE              # split at a time
OVERLAP = 5 * RATE              # blended from one block into the next
TAIL = 30 * RATE                # a shorter last piece is taken with the block before it


def say(**message):
    sys.stdout.write(json.dumps(message) + '\n')
    sys.stdout.flush()


def no_network():
    def refuse(*_a, **_k):
        raise OSError('the separation does not use the network')
    socket.socket.connect = socket.socket.connect_ex = socket.getaddrinfo = refuse
    os.environ['HF_HUB_OFFLINE'] = '1'


def blocks(frames):
    """[(start, end)] covering the song, each OVERLAP into the one before"""
    out, start = [], 0
    while True:
        end = start + BLOCK
        if frames - end < TAIL:
            out.append((start, frames))
            return out
        out.append((start, end))
        start = end - OVERLAP


def wav_header(frames):
    data = frames * 4
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + data, b'WAVE', b'fmt ', 16, 1, 2, RATE, RATE * 4, 4, 16,
                       b'data', data)


def torch_engine(model_file):
    """(sources, split(block, device, progress) -> [source, channel, frame], the devices to try)"""
    import torch
    from demucs.apply import apply_model
    from demucs.hf import load_safetensors_model
    model = load_safetensors_model(model_file)
    model.eval()
    torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))
    devices = ['mps', 'cpu'] if torch.backends.mps.is_available() else ['cpu']

    def split(block, device, progress):
        def at(d):
            if d.get('state') == 'start':
                progress(d.get('segment_offset', 0) / max(1, block.shape[1]))
        with torch.no_grad():
            return apply_model(model, block[None], device=device, split=True, overlap=0.25, callback=at)[0].cpu()
    return model.sources, split, devices


ENGINES = dict(torch=torch_engine)


def separate(engine, model_file, song, out):
    import torch
    sources, split, devices = ENGINES[engine](model_file)
    with wave.open(song) as w:
        frames = w.getnframes()

        def read(a, b):
            w.setpos(a)
            raw = bytearray(w.readframes(b - a))
            return torch.frombuffer(raw, dtype=torch.int16).view(-1, 2).t().float() / 32768

        # the model wants the whole song's mean and spread, gathered without holding the song
        n = total = squares = 0.0
        for a in range(0, frames, BLOCK):
            mono = read(a, min(frames, a + BLOCK)).mean(0).double()
            n, total, squares = n + mono.numel(), total + mono.sum().item(), squares + (mono * mono).sum().item()
        mean = total / n
        std = max((squares / n - mean * mean), 0.0) ** 0.5 or 1.0

        os.makedirs(out, exist_ok=True)
        files = [open(os.path.join(out, name + '.wav'), 'wb') for name in sources]
        try:
            for f in files:
                f.write(wav_header(frames))
            tail, done = None, -1
            spans = blocks(frames)
            for i, (a, b) in enumerate(spans):
                def progress(part, a=a, b=b):
                    nonlocal done
                    now = int(100 * (a + part * (b - a)) / frames)
                    if now > done:
                        done = now
                        say(progress=now / 100)
                block = (read(a, b) - mean) / std
                while True:
                    try:
                        parts = split(block, devices[0], progress) * std + mean
                        break
                    except RuntimeError as e:
                        if len(devices) == 1 or 'memory' in str(e).lower():
                            raise
                        devices.pop(0)          # this graphics processor cannot run it: the processor can
                if tail is not None:
                    ramp = torch.linspace(0, 1, OVERLAP)
                    parts[:, :, :OVERLAP] = tail * (1 - ramp) + parts[:, :, :OVERLAP] * ramp
                if i < len(spans) - 1:
                    tail = parts[:, :, -OVERLAP:].clone()
                    parts = parts[:, :, :-OVERLAP]
                for f, part in zip(files, parts):
                    pcm = (part.t().clamp(-1, 32767 / 32768) * 32768).round().short().contiguous()
                    f.write(ctypes.string_at(pcm.data_ptr(), pcm.numel() * 2))
        finally:
            for f in files:
                f.close()
    say(progress=1.0)
    say(parts=list(sources))


def main(argv):
    no_network()
    engine, model_file, song, out = argv
    if hasattr(os, 'nice'):
        os.nice(5)                              # the song may be playing meanwhile
    try:
        separate(engine, model_file, song, out)
    except MemoryError:
        say(error='', code='memory')
    except OSError as e:
        say(error=str(e)[:300], code='disk' if e.errno == errno.ENOSPC else 'failed')
    except Exception as e:                      # whatever it was, Studio has to be told
        say(error=str(e)[:300], code='memory' if 'out of memory' in str(e).lower() else 'failed')
    else:
        return 0
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

"""Trials (specs/007-android-app): Studio's core on a phone (T005, T006), then the pedal by cable (T009).

The cable trial only asks the pedal for things: info, the preset list and the rig. It changes nothing on it."""
import hashlib
import platform
import socket
import ssl
import sys
import time


def _import(name):
    began = time.monotonic()
    try:
        __import__(name)
    except Exception as e:                              # noqa: BLE001 - the trial reports whatever it is
        return 'FAILED import %s: %r' % (name, e)
    return 'ok import %s (%d ms)' % (name, (time.monotonic() - began) * 1000)


def _certificate(host, port):
    """the fingerprint of a self-signed server's certificate, read as the service's client will read it"""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE                     # the fingerprint is compared instead of a chain
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        with socket.create_connection((host, port), timeout=5) as raw, ctx.wrap_socket(raw) as s:
            der = s.getpeercert(binary_form=True)
            return 'ok %s, certificate SHA-256 %s' % (s.version(), hashlib.sha256(der).hexdigest())
    except Exception as e:                              # noqa: BLE001
        return 'FAILED TLS: %r' % (e,)


def run(host, port):
    lines = ['Python %s, sys.platform %s, %s' % (platform.python_version(), sys.platform, platform.machine()),
             ssl.OPENSSL_VERSION,
             _import('waveod_studio.protocol'),
             _import('waveod_studio.webapp')]
    lines.append(_certificate(host, port) if host else 'no server given: certificate not tried')
    return '\n'.join(lines)


def _spread(times):
    if not times:
        return 'none'
    t = sorted(times)
    return 'median %.0f ms, 95%% under %.0f ms, longest %.0f ms' % (
        t[len(t) // 2] * 1000, t[int(len(t) * 0.95)] * 1000, t[-1] * 1000)


def read_pedal(port, total, say):
    """`total` reads, the list and the rig in turn; returns the report. `port` is an open MIDI port"""
    from waveod_studio import protocol as P
    from waveod_studio.usb import htmidi

    pedal = P.Pedal(transport=port, timeout=2.0)
    info = pedal.info()
    head = ['port: %s' % port.name, 'firmware %s, protocol %d' % (info['version'], info['protocol'])]
    times = {'list': [], 'rig': []}
    lost, stopped, done = [], '', 0
    began = time.monotonic()
    for i in range(total):
        kind = 'list' if i % 2 == 0 else 'rig'
        start = time.monotonic()
        try:
            pedal.presets() if kind == 'list' else pedal.rig()
            times[kind].append(time.monotonic() - start)
        except htmidi.PortError as e:
            stopped = 'stopped: %s' % e
            break
        except Exception as e:                              # noqa: BLE001 - a lost or damaged answer, counted
            lost.append('read %d (%s): %s' % (i + 1, kind, type(e).__name__))
        done = i + 1
        if done % 50 == 0 or done == total:
            say('\n'.join(head + ['%d of %d reads, %d failed' % (done, total, len(lost))]))
        if len(lost) >= 20:
            stopped = 'stopped: too many failed reads'
            break
    report = head + ['%d of %d reads in %.0f s, %d failed' % (done, total, time.monotonic() - began, len(lost)),
                     'preset list: %s' % _spread(times['list']), 'rig: %s' % _spread(times['rig'])]
    return '\n'.join(report + lost[:20] + ([stopped] if stopped else []))


def bridge_check(context, reporter):
    """every call Python makes into Kotlin, tried without a pedal, so a wrong one shows before the cable is moved"""
    from waveod_studio.usb import androidmidi

    androidmidi.set_context(context)
    try:
        bridge = androidmidi._new_bridge()
        names = [str(n) for n in bridge.devices()]
        str(bridge.name()), str(bridge.failure()), bytes(bridge.read())
        assert str(bridge.send(b'\xf0\xf7')) == 'the port is closed'
        bridge.close()
        reporter.say('')
    except Exception as e:                                  # noqa: BLE001
        return 'FAILED MIDI bridge: %r' % (e,)
    return 'ok MIDI bridge (%d MIDI devices)' % len(names)


def cable(context, total, reporter):
    """the cable trial on the phone; `reporter.say(text)` shows progress"""
    from waveod_studio.usb import androidmidi

    androidmidi.set_context(context)
    try:
        with androidmidi.Port() as port:
            return read_pedal(port, total, reporter.say)
    except Exception as e:                                  # noqa: BLE001 - the screen shows whatever it is
        return 'FAILED: %s: %s' % (type(e).__name__, e)

# Author: Matt Lalumiere
"""The door for the person's own assistant app (spec 006, story 5): a listener on 127.0.0.1 that the MCP process
(mcp.py) talks to while the person has the service on. One JSON line in, one out. The port and a fresh token are
written to data_dir/bridge.json, readable by this user only. It can read the catalogue and the edited preset and
offer sounds to the screen; it cannot write to the pedal.

A second door of the same kind, with a file and a token of its own, serves the backing track to the person's own
programs (spec 012, api/backing.py and client.py), behind a switch of its own."""
import hmac
import json
import os
import secrets
import socket
import socketserver
import threading
import time

from waveod_studio import paths

MAX = 1 << 20
ALIVE = 12            # seconds without a heartbeat (mcp.py) before an app counts as gone


ASSISTANT = 'bridge.json'


def state_file(name=ASSISTANT):
    return os.path.join(paths.data_dir(), name)


class Bridge:
    def __init__(self, handle, name=ASSISTANT):
        """handle(method, params) -> a JSON-able result; name: the file the port and token are written to"""
        self._file = state_file(name)
        token = secrets.token_hex(32)
        seen, used, lock = {}, [None], threading.Lock()
        self._seen, self._used, self._seen_lock = seen, used, lock

        class Handler(socketserver.StreamRequestHandler):
            timeout = 120

            def handle(self):
                try:
                    q = json.loads(self.rfile.readline(MAX))
                    if not hmac.compare_digest(str(q.get('token', '')), token):
                        return
                    method, client = q.get('method'), q.get('client') or {}
                    name = str(client.get('name') or '')[:60]
                    with lock:
                        seen[str(client.get('id'))] = (name, time.time())
                        if method not in ('hello', 'song_maker'):       # what the server itself asks
                            used[0] = dict(client=name, action=str(method), at=int(time.time()))
                    try:
                        r = dict(result=True if method == 'hello' else handle(method, q.get('params') or {}))
                    except Exception as e:                      # noqa: BLE001 - told to the caller
                        r = dict(error=str(e))
                    self.wfile.write(json.dumps(r, ensure_ascii=False).encode('utf-8') + b'\n')
                except (ValueError, OSError, AttributeError):
                    pass

        self.server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        os.makedirs(paths.data_dir(), exist_ok=True)
        fd = os.open(self._file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(dict(port=self.server.server_address[1], token=token), f)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def state(self):
        """dict(clients=[names of the apps connected now], last=None or dict(client, action, at))"""
        with self._seen_lock:
            now = time.time()
            clients = sorted({n for n, t in self._seen.values() if now - t < ALIVE})
            return dict(clients=clients, last=self._used[0])

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        try:
            os.remove(self._file)
        except OSError:
            pass


def call(method, params=None, timeout=120, client=None, name=ASSISTANT,
         closed='waveod Studio is not open, or "Let my assistant app connect" is off'):
    """ask the running Studio; ConnectionError(closed) when it is not there or the switch is off"""
    try:
        with open(state_file(name), encoding='utf-8') as f:
            st = json.load(f)
        with socket.create_connection(('127.0.0.1', int(st['port'])), timeout=timeout) as s:
            q = dict(token=st['token'], method=method, params=params or {}, client=client or {})
            s.sendall(json.dumps(q).encode('utf-8') + b'\n')
            r = json.loads(s.makefile('rb').readline())
    except (OSError, ValueError, KeyError) as e:
        raise ConnectionError(closed) from e
    if 'error' in r:
        raise RuntimeError(r['error'])
    return r['result']

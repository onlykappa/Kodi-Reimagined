"""Drive a TEST copy of Kodi by keys over its JSON-RPC TCP socket (localhost:9090, on by default, local only) and print the window and focused control after each key.

    python scripts/kodi_rpc_walk.py down down select back        # keys: up down left right select back home context info
    python scripts/kodi_rpc_walk.py --window 10000 up right      # open a window first (GUI.ActivateWindow by id or name)
    python scripts/kodi_rpc_walk.py --state                      # only report where focus is

Reports window name, the focused control id and its label, so a page can be audited with no screenshots. Never point it at a real install."""
import json
import socket
import sys
import time

HOST, PORT = '127.0.0.1', 9090
KEYS = {'up': 'Input.Up', 'down': 'Input.Down', 'left': 'Input.Left', 'right': 'Input.Right', 'select': 'Input.Select', 'back': 'Input.Back', 'home': 'Input.Home',
        'context': 'Input.ContextMenu', 'info': 'Input.Info'}


class Rpc:
    def __init__(self):
        self.sock = socket.create_connection((HOST, PORT), timeout=10)
        self.buf = b''
        self.n = 0

    def call(self, method, params=None):
        self.n += 1
        self.sock.sendall(json.dumps({'jsonrpc': '2.0', 'id': self.n, 'method': method, 'params': params or {}}).encode())
        while True:
            reply = self.next_message()
            if reply.get('id') == self.n:
                return reply

    def next_message(self):
        decoder = json.JSONDecoder()
        while True:
            text = self.buf.decode('utf-8', 'ignore').lstrip()
            if text:
                try:
                    obj, end = decoder.raw_decode(text)
                    self.buf = text[end:].encode('utf-8')
                    return obj
                except ValueError:
                    pass
            self.buf += self.sock.recv(65536)

    def where(self):
        info = self.call('XBMC.GetInfoLabels', {'labels': ['System.CurrentWindow', 'System.CurrentControlId', 'System.CurrentControl', 'Window(Home).Property(KodiIOS.OnboardingOpen)']})
        data = info.get('result', {})
        return data.get('System.CurrentWindow', '?'), data.get('System.CurrentControlId', '?'), data.get('System.CurrentControl', '')


def main(argv):
    rpc = Rpc()
    steps = list(argv)
    if steps and steps[0] == '--window':
        rpc.call('GUI.ActivateWindow', {'window': steps[1]})
        time.sleep(2)
        steps = steps[2:]
    if not steps or steps == ['--state']:
        print('%s | control %s | %s' % rpc.where())
        return
    for key in steps:
        if key.startswith('wait'):
            time.sleep(float(key[4:] or 1))
            continue
        rpc.call(KEYS[key])
        time.sleep(0.35)
        print('%-7s -> %s | control %s | %s' % ((key,) + rpc.where()))


if __name__ == '__main__':
    main(sys.argv[1:])

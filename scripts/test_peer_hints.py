"""The peers our own DHT look found go into the magnet (x.pe), so the engine need not find them again (Windows). Stand-ins: no socket is opened.
Addresses here are documentation ones plus 1.1.1.x as public stand-ins."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import socket
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import dht_peers  # noqa: E402
import direct_stream  # noqa: E402
import p2p_switch  # noqa: E402
import peer_permit  # noqa: E402
import swarm_scan  # noqa: E402

HASH = 'ab' * 20


def compact(ip, port):
    return socket.inet_aton(ip) + struct.pack('>H', port)


class Sock:
    def __init__(self, peers):
        self.reply = dht_peers.bencode({'t': b'gp', 'y': b'r', 'r': {'id': b'n' * 20, 'values': [compact(*p) for p in peers]}})

    def setblocking(self, flag):
        pass

    def sendto(self, data, where):
        pass

    def recvfrom(self, size):
        reply, self.reply = self.reply, b''
        return reply, None

    def close(self):
        pass


class Hints(unittest.TestCase):
    def setUp(self):
        getattr(dht_peers, 'FOUND', {}).clear()
        for patcher in (patch.object(swarm_scan, 'readable', lambda sock, wait: bool(sock.reply)), patch.object(socket, 'gethostbyname', lambda host: '192.0.2.1'),
                        patch.object(p2p_switch, 'windows', lambda: True)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def look(self, *peers, clock=None):
        ticks = iter(range(100))
        return dht_peers.lookup(HASH, timeout=3, make_socket=lambda: Sock(peers), clock=clock or (lambda: next(ticks)))

    def hints(self, found=HASH):
        return [part[5:] for part in direct_stream.magnet_with_trackers(found, {}).split('&') if part.startswith('x.pe=')]

    def test_found_peers_go_into_the_magnet(self):
        self.look(('1.1.1.1', 6881), ('1.1.1.2', 51413))
        self.assertEqual(sorted(self.hints()), ['1.1.1.1:6881', '1.1.1.2:51413'])

    def test_only_for_that_torrent(self):
        self.look(('1.1.1.1', 6881))
        self.assertEqual(self.hints('cd' * 20), [])

    def test_an_address_in_the_home_or_on_this_pc_is_never_passed_on(self):
        self.look(('192.168.1.1', 80), ('127.0.0.1', 18220), ('10.0.0.5', 445), ('169.254.1.1', 9), ('224.0.0.1', 9), ('0.0.0.0', 9), ('1.1.1.3', 0))
        self.assertEqual(self.hints(), [])

    def test_at_most_eight(self):
        self.look(*[('1.1.1.%d' % n, 6881) for n in range(1, 20)])
        self.assertEqual(len(self.hints()), 8)

    def test_old_ones_are_forgotten(self):
        self.look(('1.1.1.1', 6881))
        with patch.object(dht_peers.time, 'monotonic', lambda base=dht_peers.time.monotonic(): base + dht_peers.KEEP + 1):
            self.assertEqual(self.hints(), [])

    def test_the_phone_magnet_is_as_it_was(self):
        self.look(('1.1.1.1', 6881))
        with patch.object(p2p_switch, 'windows', lambda: False):
            self.assertEqual(self.hints(), [])

    def test_no_permit_no_look_and_no_hint(self):
        with patch.object(peer_permit, 'permit', lambda: (False, '')):
            self.assertEqual(dht_peers.lookup(HASH, timeout=1), set())
        self.assertEqual(self.hints(), [])


if __name__ == '__main__':
    unittest.main()

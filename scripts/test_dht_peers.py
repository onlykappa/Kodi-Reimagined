"""dht_peers: the DHT lookup for swarms the trackers do not know (owner, 2026-12-08). A small fake DHT of real UDP nodes on localhost; no internet."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import socket
import struct
import sys
import threading
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import dht_peers as d  # noqa: E402
import peer_permit  # noqa: E402
peer_permit.permit = lambda clock=None: (True, '')      # these tests are about the sockets; the permit has its own tests (test_peer_permit.py)
import torrent_gate  # noqa: E402
torrent_gate.needed = lambda profile=None: False      # the same for the gate; the torrent gate has its own tests (test_torrent_gate.py)

H = 'ab' * 20


def node(answer):
    """A UDP node on 127.0.0.1 answering every get_peers with answer(query_args) -> the 'r' dict. -> (port, stop, asked)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(('127.0.0.1', 0))
    sock.settimeout(0.05)
    done, asked = threading.Event(), []

    def serve():
        while not done.is_set():
            try:
                data, addr = sock.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                return      # stop() closed the socket
            query = d.bdecode(data)
            asked.append(query[b'q'])
            sock.sendto(d.bencode({'t': query[b't'], 'y': b'r', 'r': answer(query[b'a'])}), addr)
    threading.Thread(target=serve, daemon=True).start()

    def stop():
        done.set()
        sock.close()
    return sock.getsockname()[1], stop, asked


def compact_node(port):
    return os.urandom(20) + socket.inet_aton('127.0.0.1') + struct.pack('>H', port)


def compact_peer(n):
    return socket.inet_aton('10.0.0.%d' % n) + struct.pack('>H', 6881)


class Bencode(unittest.TestCase):
    def test_round_trip(self):
        value = {b'a': [1, b'xy', {b'k': -3}], b'b': b''}
        self.assertEqual(d.bdecode(d.bencode(value)), value)

    def test_rubbish_is_a_value_error(self):
        for junk in (b'', b'i12', b'5:ab', b'x', b'd1:a'):
            with self.assertRaises(ValueError):
                d.bdecode(junk)


class Walk(unittest.TestCase):
    def test_it_follows_the_nodes_the_router_names_to_the_peers(self):
        deep_port, stop_deep, deep_asked = node(lambda a: {'id': os.urandom(20), 'token': b't', 'values': [compact_peer(n) for n in range(1, 10)]})
        router_port, stop_router, _ = node(lambda a: {'id': os.urandom(20), 'nodes': compact_node(deep_port)})
        try:
            peers = d.lookup(H, timeout=3, routers=[('127.0.0.1', router_port)])
        finally:
            stop_router()
            stop_deep()
        self.assertEqual(len(peers), 9)
        self.assertIn(b'get_peers', deep_asked)

    def test_a_silent_network_gives_nothing_inside_the_time(self):
        port, stop, _ = node(lambda a: {'id': os.urandom(20)})
        try:
            self.assertEqual(d.lookup(H, timeout=0.6, routers=[('127.0.0.1', port)]), set())
        finally:
            stop()

    def test_bad_input_and_rubbish_replies_never_raise(self):
        self.assertEqual(d.lookup('nothex', timeout=0.2), set())
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(('127.0.0.1', 0))
        sock.settimeout(0.05)
        done = threading.Event()

        def junk():
            while not done.is_set():
                try:
                    _, addr = sock.recvfrom(2048)
                    sock.sendto(b'not bencode', addr)
                except socket.timeout:
                    pass
        threading.Thread(target=junk, daemon=True).start()
        try:
            self.assertEqual(d.lookup(H, timeout=0.5, routers=[('127.0.0.1', sock.getsockname()[1])]), set())
        finally:
            done.set()


class Rescue(unittest.TestCase):
    def test_only_dead_sources_are_asked_and_found_ones_come_back(self):
        a, b, c = {'torrent_hash': 'a' * 40, 'dead': True}, {'torrent_hash': 'b' * 40, 'dead': True}, {'torrent_hash': 'c' * 40, 'dead': False}
        asked = []

        def find(h, timeout):
            asked.append(h)
            return {1, 2, 3} if h == 'a' * 40 else set()
        got = d.rescue([a, b, c], find=find)
        self.assertEqual((got, sorted(asked)), ((2, 1), ['a' * 40, 'b' * 40]))
        self.assertEqual((a['dead'], a['live'], b['dead']), (False, (3, 0), True))

    def test_nothing_dead_means_no_lookups_and_trouble_never_raises(self):
        self.assertEqual(d.rescue([{'torrent_hash': 'a' * 40}]), (0, 0))

        def boom(h, t):
            raise OSError('x')
        self.assertEqual(d.rescue([{'torrent_hash': 'a' * 40, 'dead': True}], find=boom), (1, 0))


if __name__ == '__main__':
    unittest.main()

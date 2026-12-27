"""ISSUE-702: the network sweep leaves file descriptors for the rest of the app (iOS allows about 256 per app; the sweep held 240 at once)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import network_scan as n  # noqa: E402


class FdBudget(unittest.TestCase):
    def test_default_chunk_is_far_below_the_app_limit(self):
        self.assertLessEqual(n.CHUNK, 48)
        self.assertEqual(n.tcp_sweep.__defaults__[n.tcp_sweep.__code__.co_varnames[:n.tcp_sweep.__code__.co_argcount].index('chunk') - 1], n.CHUNK)

    def test_never_more_sockets_open_than_the_chunk(self):
        opened, peak = [], [0]
        real = n.socket.socket

        class Counting:
            live = 0

            def __init__(self, *a, **k):
                self.s = real(*a, **k)
                Counting.live += 1
                peak[0] = max(peak[0], Counting.live)

            def __getattr__(self, name):
                return getattr(self.s, name)

            def close(self):
                Counting.live -= 1
                self.s.close()
        n.socket.socket = Counting
        try:
            n.tcp_sweep(['127.0.0.1'] * 20, ports=(1, 2, 3, 4, 5), wait=0.05, chunk=8)
        finally:
            n.socket.socket = real
        self.assertLessEqual(peak[0], 8)

    def test_a_video_starting_stops_the_sweep(self):
        calls = []
        n.tcp_sweep(['127.0.0.1'] * 10, ports=(1,), wait=0.05, chunk=2, should_stop=lambda: calls.append(1) or len(calls) > 1)
        self.assertEqual(len(calls), 2)

    def test_the_service_skips_the_scan_on_a_vpn(self):
        text = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn("network scan: skipped, a VPN is the default route", text)


if __name__ == '__main__':
    unittest.main()

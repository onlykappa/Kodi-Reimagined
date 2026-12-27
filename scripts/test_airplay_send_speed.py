"""Slow TV delivery needs evidence (ISSUE-619, owner 2026-12-05): every answer the phone's converter server gives is logged with the connection, how many
were open, the speed the TV took the bytes at and, on iOS, the TCP round trip and resent bytes. The old log prefix stays, because cast_cache reads it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
SRC = (ROOT / 'migration/airplay-ios/remux/src/kr_remux.c').read_text()


class SendSpeed(unittest.TestCase):
    def test_the_log_line_carries_connection_speed_and_tcp_state(self):
        self.assertIn('static void tcp_stats(int fd, char *out, size_t n)', SRC)
        self.assertIn('TCP_CONNECTION_INFO', SRC)
        for word in ('tcpi_rttcur', 'tcpi_txretransmitbytes', 'tcpi_snd_cwnd', 't_conn = atomic_fetch_add(&conn_seq, 1) + 1'):
            self.assertIn(word, SRC)
        self.assertIn('"%s %s%s%s %d %zu B %.0f ms | c%d open %d %.1f Mbps%s%s%s"', SRC)

    def test_cast_cache_still_reads_the_line(self):
        import cast_cache
        line = 'GET /video/seg12.m4s 200 15728640 B 6200 ms | c3 open 2 20.3 Mbps rtt 14 ms retx 0 B cwnd 64'
        m = cast_cache.SEG_SENT.match(line)
        self.assertEqual(m.groups(), ('12', '15728640', '6200'))


if __name__ == '__main__':
    unittest.main()

"""Upload pacing (upload_pace.py): a Drive piece goes up in short bursts with rests, the caller sees what one request would have answered, and anything else is passed on untouched."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import upload_pace as up  # noqa: E402

MB = up.MB


class Wire:
    """A Drive that keeps what it is sent, in order, and answers like a resumable upload."""
    def __init__(self, total, fail_at=None, keep_short=None, speed=8 * MB):
        self.total, self.held, self.calls, self.fail_at, self.keep_short, self.speed, self.time = total, 0, [], fail_at, keep_short, speed, [0.0]

    def clock(self):
        return self.time[0]

    def __call__(self, method, url, body, headers):
        self.calls.append((method, len(body or b''), dict(headers or {})))
        self.time[0] += len(body or b'') / self.speed
        if self.fail_at is not None and len(self.calls) == self.fail_at:
            return 503, {}, b''
        a, b, _ = up.RANGE.match(headers['Content-Range']).groups()[0], up.RANGE.match(headers['Content-Range']).groups()[1], 0
        assert int(a) == self.held, 'a gap: Drive was sent byte %s but holds %d' % (a, self.held)
        self.held = int(b) + 1 if self.keep_short is None or len(self.calls) != self.keep_short else int(b) + 1 - 262144
        if self.held >= self.total:
            return 200, {}, b'{"id":"x"}'
        return 308, {'Range': 'bytes=0-%d' % (self.held - 1)}, b''


class Pacing(unittest.TestCase):
    def run_piece(self, size, total=None, offset=0, **kw):
        wire = Wire(total or offset + size, **kw); wire.held = offset
        rests = []
        send = up.paced(wire, up.Pace(), clock=wire.clock, sleep=rests.append)
        result = send('PUT', 'https://u/x', b'x' * size, {'Content-Range': 'bytes %d-%d/%d' % (offset, offset + size - 1, total or offset + size), 'Content-Length': str(size)})
        return wire, rests, result

    def test_a_32_mb_piece_goes_up_in_bursts_that_tile_it_exactly(self):
        wire, rests, result = self.run_piece(32 * MB, total=100 * MB, offset=8 * MB)
        sizes = [c[1] for c in wire.calls]
        self.assertEqual(sizes, [4 * MB] * 8); self.assertEqual(wire.held, 40 * MB)
        self.assertEqual(wire.calls[0][2]['Content-Range'], 'bytes %d-%d/%d' % (8 * MB, 12 * MB - 1, 100 * MB))
        self.assertEqual(wire.calls[-1][2]['Content-Range'], 'bytes %d-%d/%d' % (36 * MB, 40 * MB - 1, 100 * MB))
        self.assertTrue(all(c[2]['Content-Length'] == str(c[1]) for c in wire.calls))
        self.assertEqual(result[0], 308); self.assertEqual(up.persisted_end(result[1]), 40 * MB - 1)   # what one 32 MB request would have said
        self.assertEqual(len(rests), 7)   # a rest after every burst but the last

    def test_the_line_is_busy_three_quarters_of_the_time(self):
        wire, rests, _ = self.run_piece(16 * MB, total=64 * MB)
        burst = 4 * MB / wire.speed
        self.assertAlmostEqual(rests[0], burst / up.DUTY - burst, places=3)

    def test_the_last_piece_of_a_file_returns_drives_final_answer(self):
        wire, rests, result = self.run_piece(10 * MB)   # total == the piece: it completes the file
        self.assertEqual(result[0], 200); self.assertEqual([c[1] for c in wire.calls], [4 * MB, 4 * MB, 2 * MB])

    def test_small_pieces_other_methods_and_other_headers_are_passed_on_untouched(self):
        wire, rests, result = self.run_piece(3 * MB, total=10 * MB)
        self.assertEqual(len(wire.calls), 1); self.assertEqual(rests, [])
        seen = []
        send = up.paced(lambda *a: seen.append(a) or (200, {}, b''))
        send('GET', 'u', None, {}); send('POST', 'u', b'y' * (6 * MB), {'Content-Type': 'application/json'}); send('PUT', 'u', b'z' * (6 * MB), {})
        self.assertEqual(len(seen), 3)   # no Content-Range: not a resumable piece we can cut

    def test_a_failure_in_a_burst_is_returned_at_once_and_nothing_more_is_sent(self):
        wire, rests, result = self.run_piece(16 * MB, total=64 * MB, fail_at=2)
        self.assertEqual(result[0], 503); self.assertEqual(len(wire.calls), 2)

    def test_when_drive_keeps_fewer_bytes_than_were_sent_the_caller_decides_where_to_go_on(self):
        wire, rests, result = self.run_piece(16 * MB, total=64 * MB, keep_short=2)
        self.assertEqual(result[0], 308); self.assertEqual(len(wire.calls), 2)
        self.assertEqual(up.persisted_end(result[1]), 8 * MB - 262144 - 1)

    def test_a_slow_line_is_not_paced_and_a_collapse_gets_a_drain_pause(self):
        pace = up.Pace()
        self.assertEqual(pace.rest_for(4 * MB, 8.0), 0.0)   # 0.5 MB/s: nothing to protect
        pace = up.Pace()
        for _ in range(5):
            pace.rest_for(4 * MB, 0.8)                        # 5 MB/s: the best
        self.assertLess(pace.rest_for(4 * MB, 3.0), up.DRAIN)   # 1.33 MB/s: slower, but not a collapse (above a quarter of the best)
        pace = up.Pace()
        for _ in range(5):
            pace.rest_for(4 * MB, 0.2)                        # 20 MB/s
        self.assertGreaterEqual(pace.rest_for(4 * MB, 3.5), up.DRAIN)   # 1.14 MB/s against 20: the queue is full, let it empty
        self.assertEqual(pace.rest_for(4 * MB, 0), 0.0)
        self.assertEqual(up.Pace().rest_for(4 * MB, 0.2), 0.0)   # 20 MB/s: a fast line is not rested
        self.assertGreater(up.Pace().rest_for(4 * MB, 0.8), 0.0)   # 5 MB/s: still paced


if __name__ == '__main__':
    unittest.main()

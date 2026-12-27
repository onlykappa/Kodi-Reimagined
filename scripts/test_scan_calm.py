import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from unittest import mock
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import scan_calm


class Rig:
    def __init__(self):
        self.now, self.media, self.idle = 1000.0, False, 60.0
        self.calm = scan_calm.Calm(lambda: self.media, lambda: self.idle, lambda: self.now)


class ScanCalm(unittest.TestCase):
    def test_a_quiet_phone_with_no_video_may_scan(self):
        self.assertTrue(Rig().calm.ok())

    def test_no_scan_while_a_video_opens_or_plays(self):
        r = Rig(); r.media = True
        self.assertFalse(r.calm.ok())

    def test_no_scan_for_twenty_seconds_after_a_video_stops(self):
        r = Rig(); r.media = True; r.calm.poll(); r.media = False
        r.now += 10; self.assertFalse(r.calm.ok())
        r.now += 11; self.assertTrue(r.calm.ok())

    def test_no_scan_right_after_a_touch(self):
        with mock.patch.object(scan_calm.os, 'name', 'posix'):
            r = Rig(); r.idle = 2
            self.assertFalse(r.calm.ok())
            r.idle = 8; self.assertTrue(r.calm.ok())

    def test_on_a_pc_busy_input_does_not_hold_the_scan(self):
        with mock.patch.object(scan_calm.os, 'name', 'nt'):
            r = Rig(); r.idle = 0
            self.assertTrue(r.calm.ok())
            r.media = True
            self.assertFalse(r.calm.ok())

    def test_a_failing_probe_never_blocks_the_scan_forever(self):
        calm = scan_calm.Calm(lambda: 1 / 0, lambda: 'x', lambda: 5.0)
        self.assertTrue(calm.ok())


if __name__ == '__main__':
    unittest.main()

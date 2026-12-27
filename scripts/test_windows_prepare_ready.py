import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
from unittest.mock import patch
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'migration/bundled-bootstrap/resources/lib'))
import library_index as li


class PcNeverWaitsOnPrepare(unittest.TestCase):
    waiting = {'status': 'new', 'source': {'id': 'x'}}

    def test_a_waiting_video_is_ready_on_the_pc(self):
        with patch.object(li, '_pc', lambda: True):
            self.assertEqual(li._prep_state(self.waiting)[0], li.READY)

    def test_the_phone_still_converts(self):
        with patch.object(li, '_pc', lambda: False):
            self.assertEqual(li._prep_state(self.waiting)[0], li.CONVERTING)

    def test_failures_still_show_on_the_pc(self):
        with patch.object(li, '_pc', lambda: True):
            self.assertEqual(li._prep_state({'status': 'failed', 'error': 'x', 'source': {'id': 'x'}})[0], li.PROBLEM)


if __name__ == '__main__':
    unittest.main()

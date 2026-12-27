"""Switching the downloads account empties the video list made from the old account (owner, 2026-11-30). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import drive_target  # noqa: E402
import prepare_downloads as pd  # noqa: E402


class Switch(unittest.TestCase):
    def test_the_request_empties_the_listed_videos_and_asks_for_a_scan(self):
        state = {'library': {'items': [{'id': 'a', 'name': 'Naruto S01E01.mkv'}], 'checked': 99}, 'last_scan': 12345, 'jobs': {}}
        pd.apply_to(state, [{'action': 'account_changed', 'id': ''}], 1000)
        self.assertEqual(state['library']['items'], [])
        self.assertEqual(state['last_scan'], 0)

    def test_switch_writes_the_request_and_keeps_the_choice(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []
            orig = drive_target.rescan
            drive_target.rescan = lambda profile=None: calls.append(1)
            try:
                drive_target.switch('b', d, d + '/t.json')
            finally:
                drive_target.rescan = orig
            self.assertEqual(calls, [1])
            self.assertEqual(drive_target.saved(d + '/t.json'), 'b')

    def test_rescan_never_raises_without_kodi(self):
        drive_target.rescan('/nonexistent-profile-for-test')


if __name__ == '__main__':
    unittest.main()

import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import focus_rescue as fr  # noqa: E402


class Pick(unittest.TestCase):
    def test_first_visible_list_with_items(self):
        shown = {60: False, 52: False, 53: True, 51: True}
        count = {53: 12, 51: 3}
        self.assertEqual(fr.pick((60, 52, 53, 51), lambda i: shown.get(i, False), lambda i: count.get(i, 0)), 53)

    def test_empty_visible_lists_are_skipped(self):
        self.assertIsNone(fr.pick((60, 52, 53, 51), lambda i: True, lambda i: 0))

    def test_the_search_box_needs_no_items(self):
        self.assertEqual(fr.pick((5101,), lambda i: True, lambda i: 0), 5101)


if __name__ == '__main__':
    unittest.main()

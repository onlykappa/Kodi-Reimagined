import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import store_top as st  # noqa: E402

CATS = 'addons://repos/repository.xbmc.org/'
VIDEO = CATS + 'xbmc.addon.video/'


class StoreTop(unittest.TestCase):
    def test_a_folder_walked_into_opens_at_the_top(self):
        g = st.Guard()
        self.assertFalse(g.step(True, CATS, 8, 1, True))
        self.assertFalse(g.step(True, VIDEO, 0, 0, True))        # still loading: wait for the rows
        self.assertTrue(g.step(True, VIDEO, 189, 133, True))     # Kodi put it on the row last used (Beta 2): back to row 1
        self.assertFalse(g.step(True, VIDEO, 189, 133, True))    # once only: the person can move

    def test_back_keeps_the_place_in_the_parent(self):
        g = st.Guard()
        g.step(True, CATS, 8, 3, True)
        g.step(True, VIDEO, 189, 1, True)
        self.assertFalse(g.step(True, CATS, 8, 3, True))

    def test_already_on_the_first_row_or_focus_elsewhere_changes_nothing(self):
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 1, True))
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 133, False))   # Back or Search has the focus: never take it

    def test_leaving_the_browser_forgets(self):
        g = st.Guard()
        g.step(True, VIDEO, 189, 1, True)
        self.assertFalse(g.step(False, '', 0, 0, False))
        self.assertTrue(g.step(True, VIDEO, 189, 20, True))      # coming back in later is entering again


if __name__ == '__main__':
    unittest.main()

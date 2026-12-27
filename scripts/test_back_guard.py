import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import back_guard

HELPER = 'plugin://plugin.video.themoviedb.helper/'


class VideoRoot(unittest.TestCase):
    def test_kodis_video_root_leaves_for_the_window_before(self):
        for path in ('', 'library://video/'):
            guard = back_guard.Guard()
            self.assertEqual(guard.step(True, path, 10.0, items=3), ('leave', None, 'video'))

    def test_a_list_shown_before_in_the_window_comes_first_then_leaving_then_home(self):
        guard = back_guard.Guard()
        search = HELPER + '?info=search'
        self.assertIsNone(guard.step(True, search, 1.0, items=5))
        self.assertEqual(guard.step(True, '', 2.0, items=3), ('update', search, 'video'))
        self.assertEqual(guard.step(True, '', 4.0, items=3), ('leave', None, 'video'))
        self.assertEqual(guard.step(True, '', 6.0, items=3), ('home', None, 'video'))
        self.assertEqual(guard.step(True, '', 20.0, items=3), ('update', search, 'video'))     # a later arrival starts again

    def test_a_slow_page_is_left_alone(self):
        guard = back_guard.Guard()
        for tick in range(40):          # loading for 10 s with an empty path
            self.assertIsNone(guard.step(True, '', tick / 4, items=0, loading=True))
        self.assertIsNone(guard.step(True, HELPER + '?info=seasons', 11.0, items=5))

    def test_a_moment_without_a_path_is_left_alone_but_not_for_ever(self):
        guard = back_guard.Guard()
        self.assertIsNone(guard.step(True, '', 1.0))
        self.assertIsNone(guard.step(True, '', 1.5))
        self.assertEqual(guard.step(True, '', 2.0), ('leave', None, 'video'))

    def test_other_windows_and_pages_are_not_touched(self):
        guard = back_guard.Guard()
        self.assertIsNone(guard.step(False, '', 1.0, items=3))
        self.assertIsNone(guard.step(True, 'addons://user/all/', 2.0, items=3))


class BrowserRoot(unittest.TestCase):
    def test_the_start_page_goes_to_our_add_ons_page(self):
        guard = back_guard.Guard()
        self.assertEqual(guard.step(False, 'addons://', 5.0, items=4, browser=True), ('addons', None, 'add-on'))

    def test_the_browsers_other_lists_are_left_alone(self):
        guard = back_guard.Guard()
        for path in ('addons://user/all', 'addons://repos/', 'addons://repository.x/'):
            self.assertIsNone(guard.step(False, path, 5.0, items=4, browser=True))
        self.assertIsNone(guard.step(False, 'addons://', 6.0, items=4, loading=True, browser=True))


class AddonsLists(unittest.TestCase):
    """Kodi's own "Add-ons" list is never a page."""

    def test_each_is_left_in_its_window(self):
        for path in ('addons://sources/video/', 'addons://sources/video', 'addons://sources/audio/', 'addons://sources/image/', 'addons://sources/executable/', 'addons://sources/game/'):
            guard = back_guard.Guard()
            self.assertEqual(guard.step(False, path, 10.0, items=9, media=True), ('leave', None, 'add-ons list'), path)

    def test_the_add_on_just_left_is_never_opened_again(self):
        guard = back_guard.Guard()
        self.assertIsNone(guard.step(True, 'plugin://plugin.video.dailymotion_com/', 1.0, items=5))
        self.assertEqual(guard.step(True, 'addons://sources/video/', 3.0, items=9), ('leave', None, 'add-ons list'))
        self.assertEqual(guard.step(True, 'addons://sources/video/', 5.0, items=9), ('addons', None, 'add-ons list'))

    def test_a_loading_one_and_other_windows_are_left_alone(self):
        guard = back_guard.Guard()
        self.assertIsNone(guard.step(False, 'addons://sources/video/', 1.0, items=9, loading=True, media=True))
        self.assertIsNone(guard.step(False, 'addons://sources/video/', 2.0, items=9))


class NeverSeen(unittest.TestCase):
    def test_a_list_that_never_came_is_not_opened_again(self):
        guard = back_guard.Guard()
        stuck = HELPER + '?info=search'
        self.assertFalse(guard.shown(stuck, 0, True, 1.0))
        self.assertIsNone(guard.step(True, stuck, 1.0, loading=True, seen=False))
        self.assertEqual(guard.step(True, '', 9.0, items=3), ('leave', None, 'video'))

    def test_rows_for_a_second_make_it_seen(self):
        guard = back_guard.Guard()
        self.assertFalse(guard.shown('a', 5, False, 1.0))
        self.assertTrue(guard.shown('a', 5, False, 2.1))
        self.assertFalse(guard.shown('a', 5, True, 2.2))
        self.assertFalse(guard.shown('b', 5, False, 2.3))


class HelperRoot(unittest.TestCase):
    def test_back_to_the_page_before(self):
        guard = back_guard.Guard()
        page = HELPER + '?info=details'
        guard.step(True, page, 1.0, items=1)
        guard.step(True, page + '&x=1', 2.0, items=1)
        self.assertEqual(guard.step(True, HELPER, 3.0, items=4)[:2], ('update', page))


class NoWayIn(unittest.TestCase):
    def test_the_skin_menu_entry_is_taken_out_and_the_rest_stays(self):
        import json
        import tempfile
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / 'scripts'))
        import windows_apply_ui
        seed = root / 'migration/ios/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/skinvariables-shortcut-homesubmenu.json'
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, seed.name).write_bytes(seed.read_bytes())
            self.assertTrue(windows_apply_ui.drop_videos_entry(folder))
            paths = [e['path'] for e in json.loads(Path(folder, seed.name).read_text(encoding='utf-8'))]
            self.assertEqual(len(paths), 2)
            self.assertNotIn('ActivateWindow(videos)', paths)
            self.assertFalse(windows_apply_ui.drop_videos_entry(folder))

    def test_the_root_is_covered(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
        import addonbrowse
        self.assertIn('String.IsEmpty(Container.FolderPath)', addonbrowse.root_cover())


if __name__ == '__main__':
    unittest.main()

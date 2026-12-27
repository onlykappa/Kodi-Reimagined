import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import peer_folder  # noqa: E402


class PeerFolder(unittest.TestCase):
    """PC peer downloads are saved to Videos\\Kodi Downloads (owner decision 2026-12-19); Elementum's default keeps them in memory."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.videos = folder.name
        self.settings = {}

    def apply(self, **kw):
        return peer_folder.apply(lambda k: self.settings.get(k, ''), self.settings.__setitem__, videos=self.videos, is_windows=kw.pop('is_windows', True), **kw)

    def test_new_pc_saves_to_videos_kodi_downloads(self):
        folder = self.apply()
        self.assertEqual(folder, os.path.join(self.videos, 'Kodi Downloads'))
        self.assertTrue(os.path.isdir(folder))
        self.assertEqual(self.settings['download_storage'], '0')   # file, not memory
        self.assertEqual(self.settings['download_path'], folder + os.sep)

    def test_a_folder_already_set_stays(self):
        self.settings.update(download_path='D:\\Torrents\\', download_storage='0')
        self.assertIsNone(self.apply())
        self.assertEqual(self.settings, {'download_path': 'D:\\Torrents\\', 'download_storage': '0'})

    def test_second_start_changes_nothing(self):
        self.apply()
        before = dict(self.settings)
        self.assertIsNone(self.apply())
        self.assertEqual(self.settings, before)

    def test_never_on_the_phone(self):
        self.assertIsNone(self.apply(is_windows=False))
        self.assertEqual(self.settings, {})

    def test_videos_falls_back_to_the_profile(self):
        self.assertEqual(peer_folder.videos_folder({'USERPROFILE': 'C:\\Users\\X'}, known=lambda _id: None), os.path.join('C:\\Users\\X', 'Videos'))
        self.assertEqual(peer_folder.videos_folder({}, known=lambda _id: 'E:\\Vids'), 'E:\\Vids')

    @unittest.skipUnless(os.name == 'nt', 'Windows known folders')
    def test_known_folder_on_this_pc(self):
        self.assertTrue(os.path.isabs(peer_folder._known_folder(peer_folder.VIDEOS_ID)))


if __name__ == '__main__':
    unittest.main()

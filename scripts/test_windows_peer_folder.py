import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import folder_check  # noqa: E402
import pc_downloads  # noqa: E402
import peer_folder  # noqa: E402


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class PeerFolder(unittest.TestCase):
    """PC peer downloads are saved where every other download goes; Elementum's default keeps them in memory."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.videos, self.second = (os.path.join(folder.name, name, 'Kodi Downloads') for name in ('Videos', 'Downloads'))
        os.makedirs(os.path.dirname(self.videos)), os.makedirs(os.path.dirname(self.second))
        self.settings, self.chosen, self.refused, self.tried = {}, '', [], []
        folder_check.forget()
        self.addCleanup(folder_check.forget)
        real = folder_check.look

        def look(where):
            self.tried.append(where)
            return folder_check.REFUSED if where in self.refused else real(where)
        for target, name, value in ((pc_downloads, 'default_root', lambda: self.videos), (pc_downloads, 'second_root', lambda: self.second), (pc_downloads, '_chosen', lambda: self.chosen),
                                    (folder_check, 'look', look)):
            change = patch.object(target, name, value)
            change.start()
            self.addCleanup(change.stop)

    def apply(self):
        return peer_folder.apply(lambda k: self.settings.get(k, ''), self.settings.__setitem__)

    def test_new_pc_saves_to_videos_kodi_downloads(self):
        self.assertEqual(self.apply(), (self.videos, ''))
        self.assertEqual(os.listdir(self.videos), [])
        self.assertEqual(self.settings, {'download_storage': '0', 'download_path': self.videos + os.sep})   # 0: file, not memory

    def test_the_folder_the_person_chose_for_downloads(self):
        self.chosen = os.path.join(os.path.dirname(self.second), 'Mine')
        self.assertEqual(self.apply(), (self.chosen, ''))

    def test_windows_refuses_videos(self):
        self.refused = [self.videos]
        self.assertEqual(self.apply(), (self.second, ''))
        self.assertEqual(self.settings['download_path'], self.second + os.sep)

    def test_our_own_videos_folder_moves_once_windows_has_refused_it(self):
        self.settings.update(download_path=self.videos + os.sep, download_storage='0')
        self.refused = [self.videos]
        self.assertEqual((self.apply(), self.tried), ((None, ''), []))      # not known yet: nothing is tried
        folder_check.once(self.videos)      # a download found out
        self.assertEqual(self.apply(), (self.second, ''))

    def test_no_folder_at_all_changes_nothing_and_says_why(self):
        self.refused = [self.videos, self.second]
        self.assertEqual((self.apply(), self.settings), ((None, folder_check.REFUSED), {}))
        self.apply()
        self.assertEqual(self.tried, [self.videos, self.second])      # a refusal is not asked for again
        self.settings['download_path'] = self.videos
        self.assertEqual(self.apply(), (None, folder_check.REFUSED))
        self.assertEqual(self.settings, {'download_path': self.videos})

    def test_a_folder_already_set_stays_and_is_not_tried(self):
        self.settings.update(download_path='D:\\Torrents\\', download_storage='0')
        folder_check._note('D:\\Torrents\\', True)
        self.assertEqual((self.apply(), self.tried), ((None, ''), []))
        self.assertEqual(self.settings, {'download_path': 'D:\\Torrents\\', 'download_storage': '0'})

    def test_second_start_changes_nothing(self):
        self.apply()
        before, self.tried = dict(self.settings), []
        self.assertEqual((self.apply(), self.tried), ((None, ''), []))
        self.assertEqual(self.settings, before)


if __name__ == '__main__':
    unittest.main()

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import players_dir as pd  # noqa: E402


class PlayersDir(unittest.TestCase):
    def test_makes_the_folder_once_and_never_an_addon_xml(self):
        with tempfile.TemporaryDirectory() as home:
            lines = []
            self.assertTrue(pd.ensure(home, lines.append))
            self.assertFalse(pd.ensure(home, lines.append))
            base = Path(home) / 'addons' / 'plugin.video.themoviedb.helper'
            self.assertTrue((base / 'resources' / 'players' / 'README.txt').is_file())
            self.assertFalse((base / 'addon.xml').exists())
            self.assertEqual(len(lines), 1)


if __name__ == '__main__':
    unittest.main()

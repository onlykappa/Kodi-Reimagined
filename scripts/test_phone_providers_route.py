"""The phone opens the reworked Providers pages (board v1.5/mobile-01): the desktop rig found it still opening the old page."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.BOOT), str(shared_files.LIB)]
import providers_page


class PhoneRoute(unittest.TestCase):
    def opened(self, present):
        seen = []
        board = types.SimpleNamespace(run=lambda key: seen.append(key))
        fakes = {'xbmc': mock.MagicMock(), 'xbmcgui': mock.MagicMock(), 'xbmcvfs': types.SimpleNamespace(exists=lambda path: path == present),
                 'providers_board': board, 'own_sources': types.SimpleNamespace(EXTRACTORS=[])}
        with mock.patch.dict(sys.modules, fakes):
            providers_page.run('section:sports')
        return seen

    def test_a_phone_with_the_new_pages_gets_them(self):
        self.assertEqual(self.opened('special://skin/portrait/IOSProvidersPage.xml'), ['section:sports'])

    def test_windows_as_before(self):
        self.assertEqual(self.opened('special://skin/1080i/IOSProvidersHome.xml'), ['section:sports'])

    def test_no_p2p_wording_on_a_phone(self):
        import p2p_switch
        import providers_view
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            self.assertEqual((providers_view.name_of('debrid'), providers_view.icon_of('debrid')), ('Torrent providers', 'bolt'))
        with mock.patch.object(p2p_switch, 'windows', lambda: True):
            self.assertEqual((providers_view.name_of('debrid'), providers_view.icon_of('debrid')), ('Torrent providers', 'arrows'))


if __name__ == '__main__':
    unittest.main()

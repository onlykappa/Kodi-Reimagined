"""Settings > Tabs shows the Live switch whenever Live has channels (owner, 2026-12-09: "there is no setting for Live now"). Free channels count, not only a playlist."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, types, tempfile, json, unittest
from pathlib import Path
from unittest.mock import MagicMock
ROOT = Path(__file__).resolve().parents[1] / 'migration' / 'bundled-bootstrap'
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'resources' / 'lib'))


class Sync(unittest.TestCase):
    def run_sync(self, saved):
        with tempfile.TemporaryDirectory() as t:
            import live_tv
            real = live_tv.load
            live_tv.load = lambda profile: saved
            ran, props = [], {}
            xbmc = types.SimpleNamespace(getCondVisibility=lambda c: False, executebuiltin=ran.append)
            win = MagicMock(); win.setProperty = lambda k, v: props.__setitem__(k, v)
            sys.modules['xbmc'] = xbmc
            sys.modules['xbmcgui'] = types.SimpleNamespace(Window=lambda i: win)
            sys.modules['xbmcvfs'] = types.SimpleNamespace(translatePath=lambda p: t)
            try:
                import tabs_sync
                tabs_sync.run()
            finally:
                live_tv.load = real
            return ran, props

    def test_free_channels_alone_turn_live_on(self):
        ran, props = self.run_sync({})
        self.assertIn('Skin.SetBool(Portrait.HasLive)', ran)
        self.assertEqual(props['KodiIOS.LiveName'], 'Free channels')
        self.assertIn('Skin.SetString(Portrait.TabCount,6)', ran)

    def test_a_playlist_names_it(self):
        ran, props = self.run_sync({'playlists': [{'name': 'Mine', 'url': 'http://x'}]})
        self.assertEqual(props['KodiIOS.LiveName'], 'Mine')

    def test_everything_off_hides_live(self):
        ran, props = self.run_sync({'providers_all_off': True})
        self.assertIn('Skin.Reset(Portrait.HasLive)', ran)
        self.assertEqual(props['KodiIOS.LiveName'], '')


if __name__ == '__main__':
    unittest.main()

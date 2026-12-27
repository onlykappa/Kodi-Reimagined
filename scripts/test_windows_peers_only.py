"""PC 2026-12-20 (owner): "the quality page shouldnt show for p2p it does for a breif moment". With no streaming account the card is not opened."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import own_play


class PeersOnly(unittest.TestCase):
    def test_no_account_on_the_pc_means_peers_only(self):
        with patch.object(own_play.os if hasattr(own_play, 'os') else __import__('os'), 'name', 'nt'):
            self.assertTrue(own_play.peers_only('x', signed_in=lambda profile: False))
            self.assertFalse(own_play.peers_only('x', signed_in=lambda profile: True))

    def test_the_phone_keeps_its_card(self):
        with patch('os.name', 'posix'):
            self.assertFalse(own_play.peers_only('x', signed_in=lambda profile: False))

    def test_a_failing_check_keeps_the_card(self):
        def broken(profile):
            raise RuntimeError('no token store')
        with patch('os.name', 'nt'):
            self.assertFalse(own_play.peers_only('x', signed_in=broken))

    def test_a_signed_in_alldebrid_in_its_real_folder_keeps_the_card(self):
        # Owner 2026-12-21 (build 199): picking a title chose a source by itself. The key is in addon_data/service.kodi.ios.bootstrap/, not in special://profile.
        import os, tempfile, types
        with tempfile.TemporaryDirectory() as tmp:
            userdata = os.path.join(tmp, 'userdata')
            own = os.path.join(userdata, 'addon_data', 'service.kodi.ios.bootstrap')
            os.makedirs(own)
            for name, text in (('alldebrid.token', 'test-key'), ('alldebrid.own', '1')):
                with open(os.path.join(own, name), 'w', encoding='utf-8') as handle:
                    handle.write(text)
            fake = types.ModuleType('xbmcvfs')
            fake.translatePath = lambda where: os.path.join(userdata, where[len('special://profile'):].strip('/').replace('/', os.sep)) + os.sep
            with patch.dict(sys.modules, {'xbmcvfs': fake}), patch('os.name', 'nt'):
                self.assertFalse(own_play.peers_only())
                os.remove(os.path.join(own, 'alldebrid.token'))
                os.remove(os.path.join(own, 'alldebrid.own'))
                self.assertTrue(own_play.peers_only())

    def test_no_folder_is_passed_on_so_each_key_store_uses_its_own(self):
        seen = []
        with patch('os.name', 'nt'):
            own_play.peers_only(signed_in=lambda profile: seen.append(profile) or True)
        self.assertEqual(seen, [None])

    def test_the_card_is_skipped_before_it_opens(self):
        text = (ROOT / 'migration/bundled-bootstrap/resources/lib/own_play.py').read_text(encoding='utf-8')
        at = text.index("and peers_only():")
        self.assertLess(at, text.index("how['begin']()"))
        # the run below reads deps['choose']: the skip must set it (PC 2026-12-20: a KeyError ended the play with "None of the sources would start")
        self.assertIn("deps['choose'] = None", text[at:at + 400])


if __name__ == '__main__':
    unittest.main()

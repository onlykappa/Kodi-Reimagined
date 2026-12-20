"""PC 2026-12-20 (owner): "the quality page shouldnt show for p2p it does for a breif moment". With no streaming account the card is not opened."""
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

    def test_the_card_is_skipped_before_it_opens(self):
        text = (ROOT / 'migration/bundled-bootstrap/resources/lib/own_play.py').read_text(encoding='utf-8')
        at = text.index("and peers_only():")
        self.assertLess(at, text.index("how['begin']()"))
        # the run below reads deps['choose']: the skip must set it (PC 2026-12-20: a KeyError ended the play with "None of the sources would start")
        self.assertIn("deps['choose'] = None", text[at:at + 400])


if __name__ == '__main__':
    unittest.main()

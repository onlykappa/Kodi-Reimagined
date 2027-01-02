"""1.4's new provider check on the phone keeps the phone's rules: no P2P there, so nothing is asked of any site without a debrid service; and UIndex's own page stays off the phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import p2p_switch
import provider_check
import independent_sites
import torrent_gate
from provider_candidate_uindex import UIndex


class Phone(unittest.TestCase):
    def test_without_a_debrid_service_the_check_sends_nothing(self):
        asked = []
        with mock.patch.object(os, 'name', 'posix'), mock.patch.object(p2p_switch, 'debrid_name', return_value=''):
            self.assertFalse(torrent_gate.may_search())
            for adapter in (UIndex(), independent_sites.Apibay()):
                record = provider_check.check(adapter, lambda *a, **k: asked.append(a) or '')
                self.assertEqual(record['result'], 'Needs setup')
        self.assertEqual(asked, [])

    def test_the_uindex_page_waits_for_its_own_board(self):
        text = (shared_files.BOOT / 'providers_page.py').read_text(encoding='utf-8')
        self.assertIn("if key == 'stream:uindex' and os.name == 'nt':", text)


if __name__ == '__main__':
    unittest.main()

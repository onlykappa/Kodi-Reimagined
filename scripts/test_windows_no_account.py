import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
from unittest.mock import patch
root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / 'migration/bundled-bootstrap/resources/lib')]
import debrid_drive as dd


class PcStopsOnNoAccount(unittest.TestCase):
    def test_account_required_stops_on_the_pc(self):
        with patch.object(dd.os, 'name', 'nt'):
            self.assertTrue(dd._pc_no_account(Exception('account-required')))
            self.assertFalse(dd._pc_no_account(Exception('Waiting for TMDb')))

    def test_the_phone_keeps_trying(self):
        with patch.object(dd.os, 'name', 'posix'):
            self.assertFalse(dd._pc_no_account(Exception('account-required')))

    def test_the_stop_is_wired_before_the_try_counter(self):
        text = (root / 'migration/bundled-bootstrap/resources/lib/debrid_drive.py').read_text(encoding='utf-8')
        self.assertLess(text.index('if _pc_no_account(error)'), text.index("job['tries'] = job.get('tries', 0) + 1"))
        self.assertIn('RuntimeError(PC_NO_ACCOUNT)', text)


class PromptLog(unittest.TestCase):
    def test_the_pc_prompt_log_line_does_not_print_the_phones_vpn_hint(self):
        import types
        import torrent_prompt
        said = []
        with patch.object(torrent_prompt, 'os', types.SimpleNamespace(name='nt')), patch.object(torrent_prompt, 'ask_windows', lambda dialog, log, stream: log('torrent prompt: VPN confirmed') or True):
            self.assertTrue(torrent_prompt.ask({'state': 'direct', 'route': 'en0', 'tunnels': []}, None, log=said.append))
        self.assertEqual(said, ['torrent prompt: VPN confirmed'])      # the PC asks its own VPN card, so the phone's hint never reaches the log


if __name__ == '__main__':
    unittest.main()

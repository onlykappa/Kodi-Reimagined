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
        text = (root / 'migration/bundled-bootstrap/resources/lib/torrent_prompt.py').read_text(encoding='utf-8')
        self.assertIn("'the PC card checks the VPN' if os.name == 'nt' else vpn_hint.line(found)", text)


if __name__ == '__main__':
    unittest.main()

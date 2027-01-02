"""Windows capability decisions (DEC-WIN-003): honest table, iOS-only helpers degrade, adapters behave.

Fixture / Windows CI (Python runner) evidence only; not native Kodi and not the owner's PC.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
WIN = ROOT / 'migration/windows'
LIB = shared_files.LIB
sys.path.insert(0, str(LIB))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


capabilities = load('win_capabilities', WIN / 'service.kodi.windows.bootstrap/capabilities.py')
browser = load('win_browser', WIN / 'native_open.py')
state = load('win_app_state', WIN / 'app_state.py')
service = load('win_service_caps', WIN / 'service.kodi.windows.bootstrap/service.py')

WINDOWS_HOME = 'C:\\Program Files\\Kodi Reimagined\\'


class Table(unittest.TestCase):
    def test_every_entry_is_complete_and_unsupported_ones_say_what_to_do(self):
        table = capabilities.table()
        self.assertTrue({'preparation_conversion', 'airplay', 'notifications_when_closed', 'sign_in_browser', 'paths'} <= set(table))
        for name, row in table.items():
            self.assertIn(row['status'], capabilities.STATUSES, name)
            self.assertTrue(row['reason'], name)
            if row['status'] != 'supported':
                self.assertTrue(row['instead'], name)
        self.assertEqual(capabilities.unsupported(), ['notifications_when_closed', 'preparation_conversion'])
        self.assertEqual(table['airplay']['status'], 'experimental')   # owner, 2026-12-19: streams worked; downloads and repeat streams untested

    def test_table_holds_no_secrets_or_private_paths(self):
        text = json.dumps(capabilities.table()).lower()
        for word in ('token', 'password', 'secret', 'client_id', '/users/', 'c:\\users'):
            self.assertNotIn(word, text)

    def test_service_publishes_it_next_to_the_startup_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'addon_data' / service.ID / 'capabilities.json'
            service.atomic(target, {'schema': 1, 'capabilities': capabilities.table()})
            data = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual(data['capabilities']['airplay']['status'], 'experimental')


class IosOnlyHelpersDegrade(unittest.TestCase):
    """The shared iOS helpers must fall back, not raise, when the iOS frameworks are absent."""
    def test_no_ios_framework_is_found_from_a_windows_install_folder(self):
        import airplay, glassbar
        self.assertIsNone(airplay.library_path(WINDOWS_HOME))
        self.assertIsNone(glassbar.library_path(WINDOWS_HOME))

    def test_notifications_report_unavailable_instead_of_raising(self):
        import native_notify
        native_notify.use(None)
        fake = type('V', (), {'translatePath': staticmethod(lambda p: WINDOWS_HOME)})
        with patch('os.name', 'posix'):       # the helper library is iOS-only: off Windows nothing is available
            self.assertIsNone(native_notify.library(fake))
            self.assertFalse(native_notify.available())
            self.assertFalse(native_notify.send('Title', 'Text'))
            self.assertIsNone(native_notify.status())
            self.assertFalse(native_notify.cancel('x'))

    def test_free_space_uses_the_operating_system(self):
        import phone_space
        with tempfile.TemporaryDirectory() as folder:
            self.assertGreater(phone_space.free(folder), 0)

    def test_the_shared_ios_foreground_check_would_stop_a_windows_worker(self):
        """Why the adapter exists: with no UIKit the shared check answers background."""
        import app_state
        self.assertFalse(app_state.foreground(clock=lambda: 100.0, read=lambda: None))

    def test_on_android_the_app_counts_as_in_front(self):
        """With "not known" the checks for new episodes never ran there; an iPhone whose reading fails stays careful."""
        import app_state
        from unittest.mock import patch
        with patch.object(app_state, '_runtime', {'send': None}):
            for is_android in (True, False):
                with patch.object(app_state, 'android', lambda: is_android), patch.dict(app_state._cache, at=-10.0, value=None):
                    self.assertEqual(is_android, app_state.foreground(clock=lambda: 200.0))
                    self.assertFalse(app_state.background(clock=lambda: 300.0))


class WindowsAppState(unittest.TestCase):
    def test_kodi_is_always_on_screen(self):
        self.assertTrue(state.foreground())

    def test_pace_rests_only_for_playback_slowdown(self):
        ticks = iter(range(0, 100))
        naps = []
        pace = state.Pace(clock=lambda: next(ticks) * 1.0, sleep=naps.append, slow=lambda wall: 0.0)
        self.assertEqual(pace.tick(), 0.0)
        pace = state.Pace(clock=lambda: next(ticks) * 1.0, sleep=naps.append, slow=lambda wall: 0.2)
        self.assertEqual(pace.tick(), 0.2)
        self.assertEqual(naps, [0.2])

    def test_payload_installs_it_over_the_shared_module(self):
        text = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertIn("migration/windows/app_state.py", text)


class Browser(unittest.TestCase):
    def test_only_plain_web_links_open(self):
        for good in ('https://example.com/device?code=ABC-123', 'http://example.com/a b'.replace(' ', '%20')):
            self.assertTrue(browser.allowed(good), good)
        for bad in ('file:///C:/Windows/System32/calc.exe', 'javascript:alert(1)', 'C:\\Windows\\notepad.exe', '\\\\server\\share\\a.exe',
                    'ms-settings:', 'https://example.com/a b', 'https://example.com/\n', '', None, 'https://' + 'a' * 700):
            self.assertFalse(browser.allowed(bad), repr(bad))

    def test_open_uses_the_default_browser_and_reports_failure(self):
        calls = []
        with patch.object(os, 'startfile', lambda a: calls.append(a), create=True):
            self.assertTrue(browser.open_url('https://example.com/x'))
            self.assertFalse(browser.open_url('file:///C:/x'))
        self.assertEqual(calls, ['https://example.com/x'])
        def refuse(address):
            raise OSError('no handler')
        with patch.object(os, 'startfile', refuse, create=True):
            self.assertFalse(browser.open_url('https://example.com/x'))


class PathBoundaries(unittest.TestCase):
    """Install and profile folders with spaces, non-ASCII names and a UNC-like prefix are accepted by the integrity check."""
    def check(self, root):
        root = Path(root)
        (root / 'addons').mkdir(parents=True)
        (root / 'addons' / 'file one.txt').write_bytes(b'x')
        import hashlib
        digest = hashlib.sha256(b'x').hexdigest()
        (root / 'windows-manifest.json').write_text(json.dumps({'revision': 'r', 'addons': ['a'], 'files': {'addons/file one.txt': digest}}), encoding='utf-8')
        profile = root / 'Profile Ünï' / 'userdata'
        return service.initialize(root, profile, lambda addon: True)

    def test_spaces_and_non_ascii_names(self):
        with tempfile.TemporaryDirectory(prefix='Kodi Réimagined ') as folder:
            self.assertEqual(self.check(Path(folder) / 'Program Files (x86)' / 'Kodi')['initialization'], 'completed')

    def test_manifest_names_must_be_relative_forward_slash_paths(self):
        for name in ('..\\x', 'C:\\x', '\\\\server\\share\\x', 'addons\\a.txt', '../x', '/x'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / 'windows-manifest.json').write_text(json.dumps({'revision': 'r', 'addons': [], 'files': {name: '0' * 64}}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    service.initialize(root, root / 'p', lambda addon: True)

    @unittest.skipUnless(os.name == 'nt', 'case-insensitive file system')
    def test_case_insensitive_names_find_the_same_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'Home.xml').write_text('x')
            self.assertTrue((Path(folder) / 'home.XML').exists())


if __name__ == '__main__':
    unittest.main()

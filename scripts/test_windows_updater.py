"""The Windows in-app updater: which release is newer, that a download is checked before it runs, the quiet installer command."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib, importlib.util, json, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('win_updater', ROOT / 'migration/windows/service.kodi.windows.bootstrap/updater.py')
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)
SHA = 'a' * 64


def release(tag, name=u.ASSET, digest='sha256:' + SHA, draft=False, body=''):
    return {'tag_name': tag, 'name': 'Windows build ' + tag, 'draft': draft, 'body': body,
            'assets': [{'name': name, 'digest': digest, 'size': 5, 'browser_download_url': 'https://example.test/' + tag}]}


class Newest(unittest.TestCase):
    def test_picks_the_highest_build_above_the_installed_one(self):
        found = u.newest([release('windows-10'), release('windows-12'), release('windows-11')], 10)
        self.assertEqual((found['number'], found['sha256']), (12, SHA))

    def test_nothing_newer_means_none(self):
        self.assertIsNone(u.newest([release('windows-10')], 10))
        self.assertIsNone(u.newest([], 0))
        self.assertIsNone(u.newest({'message': 'rate limited'}, 0))

    def test_phone_builds_drafts_and_other_files_are_ignored(self):
        found = u.newest([release('build-999'), release('windows-20', draft=True), release('windows-21', name='notes.txt'), release('windows-5')], 0)
        self.assertEqual(found['number'], 5)

    def test_a_release_with_no_checksum_is_never_offered(self):
        self.assertIsNone(u.newest([release('windows-7', digest=None)], 0))
        self.assertEqual(u.newest([release('windows-7', digest=None, body='sha256: ' + 'b' * 64)], 0)['sha256'], 'b' * 64)

    def test_notes_are_the_bullets(self):
        found = u.newest([release('windows-7', body='Intro\n- Sports opens\n* `Movies` page\n')], 0)
        self.assertEqual(found['notes'], ['Sports opens', 'Movies page'])


class Download(unittest.TestCase):
    def test_verified_needs_size_and_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'x.exe'
            f.write_bytes(b'hello')
            good = hashlib.sha256(b'hello').hexdigest()
            self.assertTrue(u.verified(f, 5, good))
            self.assertFalse(u.verified(f, 6, good))
            self.assertFalse(u.verified(f, 5, SHA))
            self.assertFalse(u.verified(Path(d) / 'missing', 0, good))

    def test_download_writes_through_a_part_file_and_can_be_cancelled(self):
        class Reply:
            headers = {'Content-Length': '5'}
            def __init__(self): self.left = [b'he', b'llo', b'']
            def read(self, n): return self.left.pop(0)
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'a' / 'Setup.exe'
            self.assertEqual(u.download('https://example.test/x', dest, 5, None, lambda r, timeout: Reply()), dest)
            self.assertEqual(dest.read_bytes(), b'hello')
            self.assertFalse(dest.with_name('Setup.exe.part').exists())
            other = Path(d) / 'b' / 'Setup.exe'
            self.assertIsNone(u.download('https://example.test/x', other, 5, lambda done, total: True, lambda r, timeout: Reply()))
            self.assertFalse(other.exists() or other.with_name('Setup.exe.part').exists())


class Pieces(unittest.TestCase):
    def test_installer_runs_quietly_closes_kodi_and_reopens_it(self):
        c = u.command(r'C:\x\Setup.exe')
        self.assertEqual(c[0], r'C:\x\Setup.exe')
        for flag in ('/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS', '/relaunch=1'):
            self.assertIn(flag, c)
        self.assertNotIn('/VERYSILENT', c)

    def test_installed_build_reads_build_json_or_zero(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(u.installed_build(d), 0)
            (Path(d) / 'addons' / u.ID).mkdir(parents=True)
            (Path(d) / 'addons' / u.ID / 'build.json').write_text(json.dumps({'build': 42}))
            self.assertEqual(u.installed_build(d), 42)

    def test_check_is_due_after_twelve_hours(self):
        with tempfile.TemporaryDirectory() as d:
            stamp = Path(d) / 's'
            self.assertTrue(u.due(stamp))
            stamp.write_text('1000')
            self.assertFalse(u.due(stamp, now=1000 + 3600))
            self.assertTrue(u.due(stamp, now=1000 + 13 * 3600))

    def test_the_installer_script_can_relaunch_and_the_app_routes_to_the_updater(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        import windows_installer as i
        text = i.script('C:/s', 'C:/o', '0.12')
        self.assertIn("{param:relaunch|0}", text)
        self.assertIn('Check: Relaunch', text)
        self.assertIn('AppVersion=0.12', text)
        sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
        import reimagined_settings as rs                     # the Check for updates row moved to Reimagined settings (its Windows action)
        self.assertEqual(rs.WINDOWS_ACTION['updates'], 'RunScript(service.kodi.windows.bootstrap,update)')
        self.assertIn("argv[1] == 'update'", (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text())


if __name__ == '__main__':
    unittest.main()

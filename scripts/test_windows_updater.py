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

    def test_the_download_card(self):
        """Sir, 2026-12-27: "Downloading Kodi Reimagined for Windows: Versi..." with an empty blue pill over the bar."""
        self.assertEqual(u.short_name('Kodi Reimagined for Windows: Version 1.3'), 'Version 1.3')
        self.assertEqual(u.short_name('Version 1.1 "Providers"'), 'Version 1.1 "Providers"')
        self.assertEqual(u.short_name('Build 240'), 'Build 240')

        class Page:
            now, asked = 9613, 0

            def setFocusId(self, ident):
                self.asked += 1
                if self.asked > 2:                  # drawn from the third time on
                    self.now = ident

            def getFocusId(self):
                return self.now
        page, waits = Page(), []
        self.assertTrue(u.stay_on(page, 9615, waits.append))
        self.assertEqual((page.now, waits), (9615, [50, 50]))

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


class Box(unittest.TestCase):
    """The page's own steps (board settings-13; Sir, 2026-12-27: when the download is full the box says it is restarting)."""

    def run_box(self, data=b'hello', sha=None, during=None, popen=None, press=None):
        """`during(page)`: while "Restarting" is up; `press(page)`: while the downloaded file is being checked."""
        import types
        from unittest.mock import patch
        sha = sha or hashlib.sha256(b'hello').hexdigest()
        states, events, pages = [], [], []
        test = self

        class Bar:
            percent = None

            def setPercent(self, value):
                self.percent = value

        class Dialog:
            def __init__(self, *args):
                self.props, self.bar, self.focus, self.closed = {}, Bar(), 0, False
                pages.append(self)

            def setProperty(self, key, value):
                self.props[key] = value
                if key == 'up.state':
                    states.append((value, self.props.get('up.title'), self.props.get('up.sub'), self.bar.percent))

            def getControl(self, ident):
                return self.bar

            def setFocusId(self, ident):
                self.focus = ident

            def getFocusId(self):
                return self.focus

            def close(self):
                self.closed = True
                events.append('close')

            def doModal(self):
                self.onInit()
                self.onClick(9613)                                   # Update now

        class Monitor:
            def abortRequested(self):
                return False

            def waitForAbort(self, seconds=None):
                events.append('wait %s' % seconds)
                if during and states[-1][0] == 'restarting' and seconds == u.RESTART_SHOWN:
                    during(pages[0])
                return False

        class Thread:
            def __init__(self, target=None, **kwargs):
                self.target = target

            def start(self):
                self.target()

        def download(url, dest, size, report=None):
            Path(dest).write_bytes(data)
            if report(len(data), len(data)):
                return None
            return Path(dest)

        real_check = u.verified

        def check(path, size, digest):
            if press:
                press(pages[0])
            return real_check(path, size, digest)

        def start(command, **kwargs):
            events.append('installer')
            if popen:
                raise popen

        xbmc = types.SimpleNamespace(Monitor=Monitor, sleep=lambda ms: None, log=lambda *a: None, LOGWARNING=2,
                                     executebuiltin=lambda text: events.append(text))
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(
                Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda key: d))}), \
                patch('threading.Thread', Thread), patch.object(u, 'releases', lambda: [release('windows-10', digest='sha256:' + sha)]), \
                patch.object(u, 'download', download), patch.object(u, 'verified', check), patch.object(u.subprocess, 'Popen', start):
            result = u.show_page(xbmc, types.SimpleNamespace(WindowXMLDialog=Dialog), Path(d), Path(d), 5)
        test.launched = result is not None
        return states, events, pages[0]

    def test_downloading_then_full_says_restarting_and_cannot_be_stopped(self):
        def press(page):                                             # Back, the arrow and a Cancel that is no longer there
            page.onAction(types_action(92))
            page.onClick(9001)
            page.onClick(9615)
            self.assertFalse(page.closed)

        def types_action(ident):
            return type('Action', (), {'getId': lambda self: ident})()
        states, events, _page = self.run_box(during=press)
        self.assertEqual([s[0] for s in states], ['checking', 'ready', 'downloading', 'restarting'])
        self.assertEqual(states[-1][1:], ('Restarting to update', 'Kodi closes and opens again in a minute or two', 100))
        self.assertEqual(events, ['wait %d' % u.RESTART_SHOWN, 'installer', 'Quit', 'wait 30', 'close'])      # read first; up while Kodi closes
        self.assertTrue(self.launched)

    def test_a_file_that_fails_its_check_never_says_restarting(self):
        states, events, page = self.run_box(data=b'broke')
        self.assertEqual([s[0] for s in states], ['checking', 'ready', 'downloading', 'failed'])
        self.assertEqual(states[-1][1], 'Update did not finish')
        self.assertEqual(page.focus, 9616)                           # Try again
        self.assertNotIn('installer', events)
        self.assertNotIn('Quit', events)

    def test_cancel_while_the_file_is_checked_still_cancels(self):
        states, events, _page = self.run_box(press=lambda page: page.onClick(9615))
        self.assertEqual(states[-1][0], 'ready')
        self.assertNotIn('installer', events)

    def test_an_installer_that_does_not_start_shows_the_failed_card(self):
        states, events, _page = self.run_box(popen=OSError('blocked'))
        self.assertEqual(states[-1][0], 'failed')
        self.assertNotIn('Quit', events)
        self.assertFalse(self.launched)

    def test_the_restarting_card_has_the_full_bar_and_no_cancel(self):
        import re
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import updatespage
        xml = updatespage.page()

        def shown(ident):
            body = re.search(r'<control type="\w+" id="%d">.*?</control>' % ident, xml, re.S).group(0)
            return ' '.join(re.findall(r'<visible>(.*?)</visible>', body))
        self.assertNotIn('restarting', shown(updatespage.CANCEL))
        self.assertIn('restarting', shown(updatespage.BAR))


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

"""HTTP mode changes take effect only after a new Kodi process, never mid-play."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import hosted_transport as ht


class Home(object):
    def __init__(self):
        self.props = {}

    def getProperty(self, key):
        return self.props.get(key, '')

    def setProperty(self, key, value):
        self.props[key] = value

    def clearProperty(self, key):
        self.props.pop(key, None)


class Modes(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'advancedsettings.xml'
        self.home = Home()

    def test_signed_out_requires_restart_then_becomes_ready_on_new_process(self):
        notices = []
        current = ht.Controller(self.path, self.home)
        self.assertEqual(current.step('signed_out', prompt=lambda: notices.append(1)), 'restart_required')
        self.assertTrue(ht.loaded_mode([self.path]))
        self.assertFalse(ht.ready(self.home), 'writing the file did not change this player')
        current.step('signed_out', prompt=lambda: notices.append(1))
        self.assertEqual(notices, [1])
        restarted = Home()
        next_process = ht.Controller(self.path, restarted)
        self.assertEqual(next_process.step('signed_out'), 'ready')
        self.assertTrue(ht.ready(restarted))

    def test_sign_in_restores_http2_after_restart(self):
        ht.save_mode(self.path, True)
        running = ht.Controller(self.path, self.home)
        self.assertEqual(running.step('signed_out'), 'ready')
        self.assertEqual(running.step('signed_in'), 'restart_required')
        self.assertFalse(ht.loaded_mode([self.path]))
        self.assertEqual(self.home.getProperty(ht.ACTIVE), 'true')
        self.assertFalse(ht.ready(self.home))
        new_home = Home()
        self.assertEqual(ht.Controller(self.path, new_home).step('signed_in'), 'ready')
        self.assertFalse(ht.ready(new_home))

    def test_unknown_account_does_not_change_file_or_prompt(self):
        notices = []
        running = ht.Controller(self.path, self.home)
        self.assertEqual(running.step('unknown', prompt=lambda: notices.append(1)), 'unknown')
        self.assertFalse(self.path.exists())
        self.assertEqual(notices, [])

    def test_busy_defers_notice_and_never_changes_loaded_mode(self):
        notices = []
        running = ht.Controller(self.path, self.home)
        running.step('signed_out', busy=True, prompt=lambda: notices.append(1))
        self.assertEqual(notices, [])
        self.assertEqual(self.home.getProperty(ht.ACTIVE), 'false')
        running.step('signed_out', busy=False, prompt=lambda: notices.append(1))
        self.assertEqual(notices, [1])

    def test_switching_back_before_restart_clears_pending(self):
        running = ht.Controller(self.path, self.home)
        running.step('signed_out')
        self.assertEqual(running.step('signed_in'), 'ready')
        self.assertEqual(self.home.getProperty(ht.PENDING), '')

    def test_restarting_service_is_not_restarting_kodi(self):
        first = ht.Controller(self.path, self.home)
        first.step('signed_out')
        second = ht.Controller(self.path, self.home)
        self.assertEqual(second.step('signed_out'), 'restart_required')
        self.assertFalse(ht.ready(self.home))

    def test_unrelated_xml_and_comments_survive(self):
        self.path.write_text('<advancedsettings><!--keep--><cache><memorysize>123</memorysize></cache>'
                             '<network><curlclienttimeout>17</curlclienttimeout></network></advancedsettings>')
        ht.save_mode(self.path, True)
        saved = self.path.read_text()
        root = ET.fromstring(saved)
        self.assertIn('<!--keep-->', saved)
        self.assertEqual(root.findtext('cache/memorysize'), '123')
        self.assertEqual(root.findtext('network/curlclienttimeout'), '17')
        self.assertEqual(root.findtext('network/disablehttp2'), 'true')
        self.assertFalse(ht.save_mode(self.path, True), 'unchanged settings are not rewritten')
        if os.name != 'nt':
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_invalid_xml_is_not_overwritten(self):
        original = '<advancedsettings><network>'
        self.path.write_text(original)
        notices = []
        running = ht.Controller(self.path, self.home)
        self.assertEqual(running.step('signed_out', prompt=lambda: notices.append(1)), 'error')
        self.assertEqual(self.path.read_text(), original)
        self.assertFalse(ht.ready(self.home))
        self.assertEqual(notices, [])

    def test_write_failure_does_not_publish_pending_mode(self):
        running = ht.Controller(self.path, self.home)
        with mock.patch('private_file.write', return_value=False):
            self.assertEqual(running.step('signed_out'), 'error')
        self.assertFalse(self.path.exists())
        self.assertFalse(ht.ready(self.home))

    def test_layered_advanced_settings_use_last_explicit_value(self):
        system = self.path.with_name('system.xml')
        ht.save_mode(system, True)
        self.assertTrue(ht.loaded_mode([system, self.path]))
        ht.save_mode(self.path, False)
        self.assertFalse(ht.loaded_mode([system, self.path]))

    def test_service_captures_mode_and_asks_for_manual_restart_once_idle(self):
        dialogs, builtins, threads = [], [], []
        fake_xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None,
                                         getCondVisibility=lambda *a: False,
                                         executebuiltin=lambda command: builtins.append(command))
        fake_gui = types.SimpleNamespace(Window=lambda *a: self.home,
                                         Dialog=lambda: types.SimpleNamespace(ok=lambda *args: dialogs.append(args)))
        fake_vfs = types.SimpleNamespace(translatePath=lambda path: (self.folder.name + os.sep
                                           if path in ('special://profile/', 'special://masterprofile/')
                                           else str(Path(self.folder.name, 'system.xml'))))
        monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda seconds: True)

        class Thread(object):
            def __init__(self, target, **kw):
                self.target = target
                threads.append(self)

            def start(self):
                pass

        with mock.patch.object(ht.threading, 'Thread', Thread):
            self.assertTrue(ht.start(fake_xbmc, fake_gui, fake_vfs, monitor))
            self.assertFalse(ht.start(fake_xbmc, fake_gui, fake_vfs, monitor), 'one watcher per Kodi process')
        with mock.patch('free_http.literal_sign_in', return_value='signed_out'), \
                mock.patch.object(ht.time, 'monotonic', side_effect=[0, 21]):
            threads[0].target()
        self.assertTrue(ht.loaded_mode([self.path]))
        self.assertFalse(ht.ready(self.home))
        self.assertEqual(len(dialogs), 1)
        self.assertIn('Close and reopen', dialogs[0][1])
        self.assertEqual(builtins, [], 'no forced restart or player stop')
        self.assertEqual(self.home.getProperty(ht.STARTED), '')

class NotDuringFirstRun(unittest.TestCase):
    """Build 1308, first start: the card opened as first-run set-up reloaded the skin, was wiped, and never came back."""
    def test_it_waits_for_the_first_run_sheet_and_then_asks(self):
        with tempfile.TemporaryDirectory() as profile:
            home, seen = Home(), []
            receipt = Path(profile, 'addon_data', 'service.kodi.ios.bootstrap', 'welcome.json')
            receipt.parent.mkdir(parents=True)

            def state(value):
                receipt.write_text('{"version": 1, "state": "%s"}' % value)
                seen.append(ht.setting_up(home, profile))
            state('pending')
            state('shown')
            home.setProperty('KodiIOS.OnboardingOpen', 'true')
            state('shown')
            home.clearProperty('KodiIOS.OnboardingOpen')
            state('deferred')
            state('complete')
            self.assertEqual(seen, [True, False, True, False, False])

    def test_no_or_broken_receipt_never_blocks_the_card(self):
        with tempfile.TemporaryDirectory() as profile:
            self.assertFalse(ht.setting_up(Home(), profile))
            receipt = Path(profile, 'addon_data', 'service.kodi.ios.bootstrap', 'welcome.json')
            receipt.parent.mkdir(parents=True)
            for broken in ('', 'not json', '[]'):
                receipt.write_text(broken)
                self.assertFalse(ht.setting_up(Home(), profile))

    def test_the_service_holds_the_card_until_then(self):
        with tempfile.TemporaryDirectory() as profile:
            receipt = Path(profile, 'addon_data', 'service.kodi.ios.bootstrap', 'welcome.json')
            receipt.parent.mkdir(parents=True)
            receipt.write_text('{"version": 1, "state": "pending"}')
            home, asked, threads, ticks = Home(), [], [], []
            xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, getCondVisibility=lambda text: False)
            gui = types.SimpleNamespace(Window=lambda *a: home, Dialog=lambda: types.SimpleNamespace(ok=lambda *a: asked.append(len(ticks))))
            vfs = types.SimpleNamespace(translatePath=lambda path: profile + os.sep)

            def wait(seconds):
                ticks.append(1)
                if len(ticks) == 3:
                    receipt.write_text('{"version": 1, "state": "deferred"}')
                return len(ticks) >= 6
            monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=wait)

            class Thread(object):
                def __init__(self, target, **kw):
                    threads.append(target)

                def start(self):
                    pass

            with mock.patch.object(ht.threading, 'Thread', Thread):
                ht.start(xbmc, gui, vfs, monitor)
            with mock.patch('free_http.literal_sign_in', return_value='signed_out'), \
                    mock.patch.object(ht.time, 'monotonic', side_effect=[0] + [99] * 9), \
                    mock.patch.dict(sys.modules, {'private_file': types.SimpleNamespace(write=lambda path, data: Path(path).write_text(data, encoding='utf-8') > 0)}):
                threads[0]()
            self.assertEqual(asked, [3], 'once, and only after the sheet is done')


class WindowsCard(unittest.TestCase):
    """Sir approved popups-07-restart-needed: the app's notice card, not Kodi's OK box."""
    def ask(self, answer, downloading=False, card_fails=False):
        cards, builtins, presses, boxes = [], [], [], []
        xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, getCondVisibility=lambda text: False,
                                     executebuiltin=builtins.append, Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: False))
        gui = types.SimpleNamespace(Window=lambda *a: Home(), Dialog=lambda: types.SimpleNamespace(ok=lambda *a: boxes.append(a)))
        vfs = types.SimpleNamespace(translatePath=lambda path: path)

        def card(heading, body, upper, lower='', start=None):
            if card_fails:
                raise RuntimeError('no card')
            cards.append((heading, body, upper, lower, start))
            return answer
        stubs = {'win_dialogs': types.SimpleNamespace(card=card), 'exit_page': types.SimpleNamespace(transfers=lambda home: downloading),
                 'quitter': types.SimpleNamespace(press=lambda home, root, profile, restart, film, log: presses.append(restart))}
        with mock.patch.dict(sys.modules, stubs):
            ht.restart_card(xbmc, gui, vfs, Home(), lambda text: None)
        return cards, builtins, presses, boxes

    def test_restart_now(self):
        cards, builtins, presses, boxes = self.ask(0)
        self.assertEqual(cards, [('Restart needed', 'Free films will play better after a restart.', 'Restart now', 'Later', 0)])
        self.assertEqual((builtins, presses, boxes), (['RestartApp'], [True], []))

    def test_later_or_back_restarts_nothing(self):
        for answer in (1, -1):
            cards, builtins, presses, boxes = self.ask(answer)
            self.assertEqual((builtins, presses), ([], []))

    def test_while_downloading_it_says_so_and_starts_on_later(self):
        cards = self.ask(1, downloading=True)[0]
        self.assertEqual(cards[0][1], 'Free films will play better after a restart. Restarting now stops what is playing or downloading.')
        self.assertIsNone(cards[0][4])      # a two-button card then starts on the lower one

    def test_a_card_that_cannot_open_uses_kodis_box(self):
        cards, builtins, presses, boxes = self.ask(0, card_fails=True)
        self.assertEqual((len(boxes), builtins), (1, []))


class TheWindowsServiceStartsIt(unittest.TestCase):
    """2026-12-26: HTTP mode never started in Kodi (UnboundLocalError): run() imports sys further down, so the name was not set where this block used it."""
    def test_no_module_is_used_in_run_before_run_imports_it(self):
        import ast
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap/service.py'
        run = next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n, ast.FunctionDef) and n.name == 'run')
        imported, used, todo = {}, {}, list(run.body)
        while todo:
            node = todo.pop()
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Lambda)):
                continue                  # its own names
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    name = (alias.asname or alias.name).split('.')[0]
                    imported[name] = min(node.lineno, imported.get(name, node.lineno))
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                used[node.id] = min(node.lineno, used.get(node.id, node.lineno))
            todo.extend(ast.iter_child_nodes(node))
        self.assertEqual({n: (used[n], imported[n]) for n in imported if n in used and used[n] < imported[n]}, {})


if __name__ == '__main__':
    unittest.main()

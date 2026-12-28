"""Kodi's HTTP version is left alone; the entry 1.3 and earlier wrote is taken out once, and nothing is asked (play test and Advisor, 2026-12-27)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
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


class OurEntry(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'advancedsettings.xml'

    def start(self):
        xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None)      # nothing else: no card, no restart, no thread
        vfs = types.SimpleNamespace(translatePath=lambda path: self.folder.name + os.sep)
        return ht.start(xbmc, None, vfs, None)

    def test_either_value_we_wrote_goes_and_nothing_is_left_of_the_empty_section(self):
        for value in ('true', 'false'):
            self.path.write_text('<advancedsettings><network><disablehttp2>%s</disablehttp2></network></advancedsettings>' % value)
            self.assertTrue(ht.remove_our_mode(self.path))
            root = ET.parse(self.path).getroot()
            self.assertEqual((root.tag, list(root)), ('advancedsettings', []))

    def test_what_the_person_wrote_stays(self):
        self.path.write_text('<advancedsettings><!-- mine --><loglevel>1</loglevel><network><curlclienttimeout>9</curlclienttimeout>'
                             '<disablehttp2>true</disablehttp2></network></advancedsettings>')
        self.assertTrue(self.start())
        text = self.path.read_text()
        self.assertNotIn('disablehttp2', text)
        for kept in ('<!-- mine -->', '<loglevel>1</loglevel>', '<curlclienttimeout>9</curlclienttimeout>'):
            self.assertIn(kept, text)

    def test_once_only_so_an_entry_written_later_by_hand_stays(self):
        self.assertFalse(self.start())      # a new install: nothing to take out, and that is remembered
        line = '<advancedsettings><network><disablehttp2>true</disablehttp2></network></advancedsettings>'
        self.path.write_text(line)
        self.assertFalse(self.start())
        self.assertEqual(self.path.read_text(), line)

    def test_a_file_we_could_not_have_written_is_left_alone(self):
        for text in ('<advancedsettings><network>', '<other><network><disablehttp2>true</disablehttp2></network></other>',
                     '<advancedsettings><network><disablehttp2>maybe</disablehttp2></network></advancedsettings>',
                     '<advancedsettings><network/><network><disablehttp2>true</disablehttp2></network></advancedsettings>'):
            self.path.write_text(text)
            self.assertFalse(ht.remove_our_mode(self.path))
            self.assertEqual(self.path.read_text(), text)

    def test_nothing_mentions_or_offers_the_restart(self):
        for name in ('hosted_transport.py', 'hosted_providers.py', 'stremio_source.py', 'stremio_111477.py'):
            text = (ROOT / 'migration/bundled-bootstrap/resources/lib' / name).read_text(encoding='utf-8')
            for word in ('Restart Kodi', 'RestartApp', 'restart_card', 'play better after', 'http1_required'):
                self.assertNotIn(word, text, name)


class SettingUp(unittest.TestCase):
    """The provider check waits while the first-run sheet is still to come or is open."""
    def test_the_first_run_sheet_counts_as_setting_up(self):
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

    def test_no_or_broken_receipt_never_counts(self):
        with tempfile.TemporaryDirectory() as profile:
            self.assertFalse(ht.setting_up(Home(), profile))
            receipt = Path(profile, 'addon_data', 'service.kodi.ios.bootstrap', 'welcome.json')
            receipt.parent.mkdir(parents=True)
            for broken in ('', 'not json', '[]'):
                receipt.write_text(broken)
                self.assertFalse(ht.setting_up(Home(), profile))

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

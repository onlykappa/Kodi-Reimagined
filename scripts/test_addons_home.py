"""Version 1.2 Set 1 board 1: the Windows Add-ons home (migration/windows/ui/addonshome.py and the Windows bootstrap's addons_home.py).

The page follows the approved board (two cards, six rows that never move, the blue number only while updates wait), opens from Settings > Add-ons,
reads its counts only through Kodi's add-on folders and JSON-RPC, and works with the arrow keys alone (Up from a top row is Back, Left/Right cross the cards).
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


home = load('win_addonshome', 'migration/windows/ui/addonshome.py')
script = load('win_addons_home_script', 'migration/windows/service.kodi.windows.bootstrap/addons_home.py')


class FakeKodi:
    """xbmc.executeJSONRPC over a small set of addons:// folders."""
    def __init__(self, folders, repos):
        self.folders, self.repos, self.calls = folders, repos, []

    def executeJSONRPC(self, text):
        req = json.loads(text);self.calls.append(req['method'])
        if req['method'] == 'Files.GetDirectory':
            files = [{'file': f, 'filetype': 'directory'} for f in self.folders.get(req['params']['directory'], [])]
            return json.dumps({'result': {'files': files}})
        if req['method'] == 'Addons.GetAddons':
            if req['params'].get('type') == 'xbmc.addon.repository':
                return json.dumps({'result': {'addons': [{'addonid': r} for r in self.repos]}})
            if 'content' in req['params']:
                return json.dumps({'result': {'addons': []}})
            every = sorted({i.rstrip('/').rsplit('/', 1)[-1] for f in self.folders.values() for i in f})
            kind = lambda i: 'xbmc.python.module' if i == 'lib' else ('xbmc.service' if i.startswith('svc.') else 'xbmc.python.pluginsource')
            return json.dumps({'result': {'addons': [{'addonid': i, 'name': i, 'type': kind(i), 'enabled': i != 'svc.off'} for i in every]}})
        return json.dumps({'error': {}})


class Page(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(home.page().split('\n', 2)[2])
        self.buttons = {c.get('id'): c for c in self.root.iter('control') if c.get('type') == 'button'}

    def test_six_rows_and_back(self):
        self.assertEqual(sorted(self.buttons), sorted(['9001'] + [str(i) for i in home.IDS]))
        self.assertEqual(self.root.findtext('defaultcontrol'), '9711')       # focus starts on My add-ons
        text = home.page()
        for word in ('ON THIS DEVICE', 'GET MORE', 'My add-ons', 'Available updates', 'Running', 'Install from repository', 'Install from zip file', 'Search',
                     'Add-ons you downloaded yourself', 'Find an add-on by name', '[B]Add-ons[/B]'):
            self.assertIn(word, text)

    def test_rows_never_hide(self):
        for ident in home.IDS:
            self.assertIsNone(self.buttons[str(ident)].find('visible'), ident)

    def test_actions(self):
        click = {i: self.buttons[str(i)].findtext('onclick') for i in home.IDS}
        self.assertEqual(click[9711], 'RunScript(service.kodi.windows.bootstrap,addons_list)')
        self.assertEqual(click[9712], 'ActivateWindow(addonbrowser,addons://outdated/,return)')
        self.assertEqual(click[9713], 'ActivateWindow(addonbrowser,addons://running/,return)')
        self.assertEqual(click[9721], 'ActivateWindow(addonbrowser,addons://repos/,return)')
        self.assertEqual(click[9722], 'RunScript(service.kodi.windows.bootstrap,addons_zip)')   # our Install from zip file page (board 6)
        self.assertEqual(click[9723], 'RunScript(service.kodi.windows.bootstrap,addons_list,search)')

    def test_arrows(self):
        nav = lambda i, d: self.buttons[str(i)].findtext(d)
        for top in (9711, 9721):
            self.assertEqual(nav(top, 'onup'), '9001')
        self.assertEqual(nav(9001, 'ondown'), '9711')
        for a, b in ((9711, 9721), (9712, 9722), (9713, 9723)):
            self.assertEqual(nav(a, 'onright'), str(b));self.assertEqual(nav(b, 'onleft'), str(a))
        self.assertEqual(nav(9712, 'ondown'), '9713');self.assertEqual(nav(9723, 'onup'), '9722')

    def test_focus_ring_on_every_control(self):
        text = home.page()
        for ident in [9001] + home.IDS:
            self.assertIn('<visible>Control.HasFocus(%d)</visible>' % ident, text)
        self.assertIn('FF0A84FF', text)

    def test_blue_number_only_while_waiting(self):
        self.assertIn('<visible>!String.IsEmpty(Window().Property(ah.updates))</visible>', home.page())


class Counts(unittest.TestCase):
    def test_lines_with_counts(self):
        self.assertEqual(script.lines(38, 2, 3, 4), {'ah.installed': '38 installed', 'ah.updates': '2', 'ah.updates.line': 'Add-ons and the parts they need',
                                                     'ah.running': '3 working in the background', 'ah.repos': 'Browse add-ons \u00b7 4 repositories'})

    def test_lines_nothing_waiting(self):
        got = script.lines(6, 0, 0, 1)
        self.assertEqual((got['ah.updates'], got['ah.updates.line'], got['ah.running'], got['ah.repos']),
                         ('', 'Everything is up to date', 'Only the app\'s own parts', 'Browse add-ons \u00b7 1 repository'))
        self.assertEqual(script.lines(1, 1, 1, 1)['ah.updates.line'], 'Add-ons and the parts they need')

    def test_installed_counts_each_addon_once(self):
        # Installed comes from Addons.GetAddons (JSON-RPC refuses addons:// folders): a, b, c and the service, not the library or Kodi's system add-on.
        # Running is the services that are on; updates is System.AddonUpdateCount, passed in.
        kodi = FakeKodi({'x': ['a/', 'b/', 'c/', 'lib/', 'svc.on/', 'svc.off/', 'xbmc.python/']}, ['repository.xbmc.org'])
        self.assertEqual(script.counts(kodi, {'xbmc.python'}, 2), (5, 2, 1, 1))
        self.assertEqual(set(kodi.calls), {'Addons.GetAddons'})   # Kodi's own APIs only

    def test_reads_no_database(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/addons_home.py').read_text(encoding='utf-8')
        for word in ('sqlite', 'Addons33', '.db'):
            self.assertNotIn(word, text)


class Wiring(unittest.TestCase):
    def test_settings_opens_home(self):
        settings = (ROOT / 'migration/windows/ui/settings.py').read_text(encoding='utf-8')
        self.assertIn("('Add-ons', 'Install, update, manage', 'RunScript(service.kodi.windows.bootstrap,addons)'", settings)

    def test_script_entry(self):
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn("argv[1] == 'addons':\n        import addons_home\n        addons_home.show()", service)

    def test_build_places_window(self):
        self.assertIn("migration/windows/ui/addonshome.py", (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))
        self.assertEqual(home.NAME, 'IOSAddonsHome.xml')
        self.assertIn("'IOSAddonsHome.xml'", (ROOT / 'migration/windows/service.kodi.windows.bootstrap/addons_home.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()

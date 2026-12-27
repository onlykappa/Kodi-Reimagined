"""Version 1.1 (PC 2026-12-22): Kodi's stock "No PVR add-on enabled" box and Arctic Fuse's old Options side bar (window 1170) can never open on Windows."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('win_quiet', ROOT / 'migration/windows/ui/quietwindows.py')
quiet = importlib.util.module_from_spec(spec);spec.loader.exec_module(quiet)

PVR_KEYS = {'keyboard': ['e', 'h', 'j', 'k', 'b', 'red', 'epg', 'm'], 'remote': ['guide', 'livetv', 'liveradio', 'recordedtv', 'epgsearch', 'red']}


class QuietWindows(unittest.TestCase):
    def skin(self, files):
        tmp = tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / '1080i').mkdir()
        for name, text in files.items():
            (Path(tmp.name) / '1080i' / name).write_text(text, encoding='utf-8')
        return tmp.name

    def test_no_skin_file_opens_window_1170_or_a_pvr_window(self):
        before = ('<a><onclick>ActivateWindow(1170)</onclick><onclick>ActivateWindow(tvchannels)</onclick><onclick>ActivateWindow(TVGuide)</onclick>'
                  '<onclick>ActivateWindow(tvsearch,pvr://search/,return)</onclick><onclick>ReplaceWindow(radiochannels)</onclick><onclick>ActivateWindow(settings)</onclick>'
                  '<onclick>ActivateWindow(1171)</onclick><onclick>ActivateWindow(tvchannels,$INFO[Container(509)])</onclick></a>')
        skin = self.skin({'Home.xml': before})
        self.assertEqual(quiet.install(skin), ['Home.xml'])
        out = (Path(skin) / '1080i' / 'Home.xml').read_text(encoding='utf-8')
        ET.fromstring(out)
        self.assertNotRegex(out, r'(?i)(Activate|Replace)Window\((1170|tv|radio)')
        self.assertIn('ActivateWindow(settings)', out)          # Settings still opens
        self.assertIn('ActivateWindow(1171)', out)              # the views menu is a different window
        self.assertEqual(quiet.install(skin), [])               # placing twice changes nothing

    def test_the_options_window_and_the_button_menu_are_deleted(self):
        skin = self.skin({n: '<window type="dialog"><controls/></window>' for n in quiet.GONE})
        self.assertEqual(sorted(quiet.install(skin)), sorted(quiet.GONE))
        for name in quiet.GONE:
            self.assertFalse((Path(skin) / '1080i' / name).exists())
        self.assertEqual(quiet.install(skin), [])

    def test_the_hubs_top_left_button_that_opened_it_is_removed(self):
        hub = ('<window><controls><control type="group"><width>80</width><height>80</height><visible>!$EXP[Exp_Hubs_Menu_Loopback]</visible>'
               '<control type="button" id="98234"><width>80</width><height>80</height><onclick>ActivateWindow(1170)</onclick></control></control>'
               '<control type="button" id="1"><onclick>ReplaceWindow(1101)</onclick></control></controls></window>')
        skin = self.skin({'Custom_1101_Hub.xml': hub})
        quiet.install(skin)
        out = (Path(skin) / '1080i' / 'Custom_1101_Hub.xml').read_text(encoding='utf-8')
        root = ET.fromstring(out)
        self.assertEqual([c.get('id') for c in root.iter('control') if c.get('id')], ['1'])
        self.assertNotIn('1170', out)

    def test_the_context_menu_has_no_home_menu_row(self):
        menu = ('<window><item><label>$LOCALIZE[33060]</label><onclick>Dialog.Close(contextmenu,true)</onclick></item>'
                '<item><label>$LOCALIZE[33061]</label><icon>bars.png</icon><onclick>Dialog.Close(contextmenu,true)</onclick>'
                '<onclick condition="$EXP[Exp_View_IsMedia]">ActivateWindow(1171)</onclick><onclick condition="!$EXP[Exp_View_IsMedia]">ActivateWindow(1170)</onclick></item>'
                '<item><label>$LOCALIZE[33062]</label></item></window>')
        skin = self.skin({'Dialog_DialogContextMenu.xml': menu})
        quiet.install(skin)
        out = (Path(skin) / '1080i' / 'Dialog_DialogContextMenu.xml').read_text(encoding='utf-8')
        root = ET.fromstring(out)
        self.assertEqual([i.findtext('label') for i in root.findall('item')], ['$LOCALIZE[33060]', '$LOCALIZE[33062]'])

    def test_the_keymap_turns_off_kodis_pvr_keys_and_the_menu_key(self):
        root = ET.parse(ROOT / 'migration/windows/keymaps/desktop.xml').getroot()
        glob = root.find('global')
        for device, names in PVR_KEYS.items():
            node = glob.find(device)
            self.assertIsNotNone(node, device)
            for name in names:
                self.assertEqual([c.text for c in node.findall(name) if not c.get('mod')], ['noop'], (device, name))
        for key, mod in (('g', 'ctrl'), ('o', 'ctrl'), ('t', 'ctrl'), ('a', 'ctrl')):
            self.assertTrue(any(c.get('mod') == mod and c.text == 'noop' for c in glob.find('keyboard').findall(key)), key)

    def test_the_pipeline_places_it_and_the_phone_does_not(self):
        text = (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        self.assertIn('quietwindows.install(skin)', text)
        for name in ('portrait.py', 'navigation.py'):
            self.assertNotIn('quietwindows', (ROOT / 'migration/bundled-bootstrap/resources/lib' / name).read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()

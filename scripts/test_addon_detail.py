"""Version 1.2 Set 1 board 3: the Windows add-on page, Kodi's own add-on dialog (1080i/DialogAddonInfo.xml) redrawn by migration/windows/ui/addondetail.py.

Kodi keeps doing every action through its fixed control ids (6 install/uninstall, 7 enable, 8 update, 9 settings, 10 dependencies, 12 open, 13 auto-update,
14 versions); the drawn controls only press them. The board: art across the top, the add-on's own icon, Open (Turn on when off), Configure, Update only when
there is one, Enabled / Auto-update switches, a red Uninstall, the description and Dependencies / Changelog / Versions, Changelog on a card with Done.
Every control is reachable with the arrows and Up from the first action reaches Back.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
spec = importlib.util.spec_from_file_location('win_addondetail', ROOT / 'migration/windows/ui/addondetail.py')
ui = importlib.util.module_from_spec(spec);spec.loader.exec_module(ui)


class Page(unittest.TestCase):
    def setUp(self):
        self.text = ui.page()
        self.root = ET.fromstring(self.text.split('\n', 2)[2])
        self.ids = {}
        for c in self.root.iter('control'):
            if c.get('id'):
                self.assertNotIn(c.get('id'), self.ids, 'duplicate id %s' % c.get('id'))
                self.ids[c.get('id')] = c

    def test_kodis_dialog_and_ids(self):
        self.assertEqual(ui.NAME, 'DialogAddonInfo.xml')
        self.assertEqual(self.root.get('type'), 'dialog')
        for ident in (6, 7, 8, 9, 10, 12, 14):
            c = self.ids[str(ident)]
            self.assertEqual((c.get('type'), c.findtext('width'), c.findtext('height')), ('button', '1', '1'))
        self.assertEqual(self.ids['13'].get('type'), 'radiobutton')       # Kodi's own Auto-update switch, drawn as the board's

    def test_actions_press_kodis_buttons(self):
        click = lambda i: [t.text for t in self.ids[str(i)].findall('onclick')]
        self.assertEqual(click(ui.OPEN), ['SendClick(12)', 'SendClick(6)']);   # 6 only while not installed: the focus may be left on a hidden Open
        self.assertEqual(click(ui.TURN_ON_ID), ['SendClick(7)'])
        self.assertEqual(click(ui.CONFIGURE), ['SendClick(9)']);self.assertEqual(click(ui.UPDATE), ['RunScript(service.kodi.windows.bootstrap,watch_update,$INFO[ListItem.Property(Addon.ID)])', 'SendClick(8)'])   # the watcher, then Kodi
        self.assertEqual(click(ui.ENABLED), ['SendClick(7)']);self.assertEqual(click(ui.UNINSTALL), ['SendClick(6)'])
        self.assertEqual(click(ui.DEPS), ['SendClick(10)']);self.assertEqual(click(ui.VERSIONS), ['SendClick(14)'])
        self.assertEqual(click(ui.LOG), ['SetProperty(ad.sheet,log)', 'SetFocus(%d)' % ui.DONE])
        self.assertEqual(click(ui.DONE), ['ClearProperty(ad.sheet)', 'SetFocus(%d)' % ui.LOG])

    def test_board_words_and_art(self):
        for word in ('$INFO[ListItem.Art(fanart)]', '$VAR[Windows_Addon_Picture]', 'tile_mask.png', '[B]Update ready[/B]', '[B]Off[/B]', '[B]Turn on[/B]',
                     '[B]Configure[/B]', '[B]Update[/B]', '[B]Enabled[/B]', '[B]Auto-update[/B]', '[B]Uninstall[/B]', '[B]Dependencies[/B]', '[B]Changelog[/B]',
                     '[B]Versions[/B]', 'What changed', '$INFO[ListItem.AddonDescription]', '$INFO[ListItem.AddonNews]', '[B]Done[/B]', ui.RED):
            self.assertIn(word, self.text)

    def test_update_and_rows_follow_kodi(self):
        group = lambda i: next(g for g in self.root.iter('control') if g.get('type') == 'group' and any(c.get('id') == str(i) for c in g.findall('control')))
        self.assertTrue(group(ui.UPDATE).findtext('visible').startswith('[%s + %s + Control.IsVisible(8)] + ' % (ui.YOURS, ui.INSTALLED)))   # only when there is one, and never before it is installed (beta 1)
        self.assertTrue(group(ui.OPEN).findtext('visible').startswith('[%s + Control.IsEnabled(12)] + ' % ui.YOURS))           # the rest: not when it is alone (then ident + LONE, full width)
        self.assertEqual(group(ui.UPDATE + ui.LONE).findtext('visible'), ui.lone('update'))
        self.assertIn('Control.IsEnabled(7)', group(ui.TURN_ON_ID).findtext('visible'))
        self.assertEqual(group(ui.ENABLED).findtext('visible'), '%s + Control.IsEnabled(7)' % ui.YOURS)      # none for add-ons the app cannot work without
        self.assertIn('Control.IsEnabled(6)', group(ui.UNINSTALL).findtext('visible'))

    def test_arrows(self):
        nav = lambda g, d: [(t.get('condition'), t.text) for t in self.ids[str(g)].findall(d)]
        self.assertEqual(nav(ui.BUTTONS, 'onup'), [(None, '9001')])
        self.assertEqual([t for _, t in nav(9001, 'ondown')], [str(ui.BUTTONS), str(ui.LEFT)])
        self.assertEqual(nav(ui.BUTTONS, 'onright'), [(None, str(ui.FACTS))]);self.assertEqual(nav(ui.FACTS, 'onleft'), [(ui.KEPT, str(ui.BUTTONS)), (None, str(ui.LEFT))])
        self.assertEqual([t for _, t in nav(ui.LEFT, 'onup')], [str(ui.BUTTONS), '9001'])
        self.assertEqual(self.root.findtext('defaultcontrol'), str(ui.BUTTONS))

    def test_sheet_closes_with_back(self):
        for ident in (ui.DONE, ui.LOG_BAR):
            self.assertEqual([t.text for t in self.ids[str(ident)].findall('onback')], ['ClearProperty(ad.sheet)', 'SetFocus(%d)' % ui.LOG])
        self.assertIn('<onload>ClearProperty(ad.sheet)</onload>', self.text)
        self.assertEqual(self.ids[str(ui.SHIELD)].findtext('onclick'), 'noop')          # the mouse cannot press the page under the card

    def test_kodi_alone_says_whether_auto_update_is_there(self):
        self.assertIsNone(self.ids['13'].find('enable'))          # ours would overrule Kodi's
        self.assertIn('<onload>AlarmClock(ad.first,SetFocus(%d),00:00,silent)</onload>' % ui.BUTTONS, self.text)

    def test_focus_ring_everywhere(self):
        for ident in (9001, ui.OPEN, ui.TURN_ON_ID, ui.CONFIGURE, ui.UPDATE, ui.ENABLED, 13, ui.UNINSTALL, ui.DEPS, ui.LOG, ui.VERSIONS, ui.DONE):
            self.assertIn('<visible>Control.HasFocus(%d)</visible>' % ident, self.text)

    def test_build_places_it(self):
        self.assertIn('migration/windows/ui/addondetail.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))


class Restart(unittest.TestCase):
    def test_open_asks_for_the_restart_first(self):
        text = ui.restart_first('<onclick>SendClick(12)</onclick><onclick condition="X">SendClick(12)</onclick>')
        self.assertEqual(text.count('restart_card'), 2)
        self.assertIn('condition="X + !String.IsEmpty(Window(Home).Property(kr.restart.page))"', text)
        self.assertIn('condition="X + String.IsEmpty(Window(Home).Property(kr.restart.page))">SendClick(12)', text)
        self.assertNotIn('<onclick>SendClick(12)</onclick>', ui.restart_first(ui.page()))


if __name__ == '__main__':
    unittest.main()

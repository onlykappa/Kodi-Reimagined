"""Home is not read again when a film ends (Sir's iPhone, 1409, log 32bb906a, 2027-01-01: a squashed page). Kodi reads a page's file anew when a condition on one of its includes has changed since
(GUIWindow.cpp, NeedLoad), at the moment the page opens, and takes the folder for how the screen stands then. A film that ends opens Home half a second before the phone stands upright, so Home came
from the sideways folder and stayed. The condition was the set-up's lock: Home had been opened (Settings and back) while the set-up still ran, and the lock was gone when the film ended."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import unittest, xml.etree.ElementTree as ET
import shared_files
import sys
sys.path.insert(0, str(shared_files.LIB))
import portrait  # noqa: E402
from navigation import patch_window  # noqa: E402

LOCK = 'KodiIOS.Activating'
FUSE = b'''<window><defaultcontrol>301</defaultcontrol>
 <include>Action_BuildViews</include><include>Action_ButtonMenu_Onload</include>
 <include condition="!$EXP[Exp_ViewTypes_RebuildPending]">Action_BuildShortcuts_OnLoad</include>
 <onload condition="!Skin.HasSetting(Home.FirstRun)">AlarmClock(reloadskin,ReloadSkin(),00:00,silent)</onload><controls/></window>'''
BUILD = 'runscript(script.skinvariables,"run_executebuiltin=special://skin/shortcuts/skinvariables-build-templates.json",use_rules)'
ACTIONS = '<includes><include name="Action_BuildShortcuts_OnLoad"><onload>%s</onload></include></includes>' % BUILD
FALLBACKS = '<includes><include name="Action_BuildViews"><description>blank</description></include></includes>'


class Home(unittest.TestCase):
    def home(self, *definitions):
        hubs = [(tab, (tab, [], tab, 'home', 'all')) for tab in portrait.HUB_TABS]
        return ET.fromstring(portrait.hubs_window(patch_window(FUSE, 'Home.xml').decode(), hubs, {}, definitions))

    def test_no_include_waits_for_the_set_up_so_the_page_is_read_once(self):
        root = self.home(ACTIONS, FALLBACKS)
        self.assertEqual([n.text for n in root.iter('include') if LOCK in n.get('condition', '')], [])
        self.assertIn('Action_ButtonMenu_Onload', [n.text for n in root.iter('include')])

    def test_the_helper_still_waits_for_the_set_up(self):
        mine = [n for n in self.home(ACTIONS, FALLBACKS).findall('onload') if n.text == BUILD]
        self.assertEqual(len(mine), 1); self.assertIn('String.IsEmpty(Window(Home).Property(%s))' % LOCK, mine[0].get('condition')); self.assertIn('Exp_ViewTypes_RebuildPending', mine[0].get('condition'))

    def test_a_part_that_is_more_than_actions_or_unknown_stays_as_it_is(self):
        odd = '<includes><include name="Action_BuildShortcuts_OnLoad"><control type="group"/></include></includes>'
        for definitions in ((odd, FALLBACKS), ()):
            self.assertIn('Action_BuildShortcuts_OnLoad', [n.text for n in self.home(*definitions).iter('include')])

    def test_the_phone_s_files_are_made_with_the_skin_s_own_parts(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            skin = Path(folder) / '1080i'; skin.mkdir()
            for name, text in (('Home.xml', patch_window(FUSE, 'Home.xml').decode()), ('Includes_Actions.xml', ACTIONS), ('Includes_Fallbacks.xml', FALLBACKS)): (skin / name).write_text(text, encoding='utf-8')
            root = ET.fromstring(portrait.hub_files(folder, Path(folder))['Home.xml'])
        self.assertEqual([n.text for n in root.iter('include') if LOCK in n.get('condition', '')], []); self.assertEqual(sum(n.text == BUILD for n in root.findall('onload')), 1)


if __name__ == '__main__': unittest.main()

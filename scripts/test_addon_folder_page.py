"""Inside an outside add-on on a phone (addon_folder_page.py, phone_addon_pages.py; board v1.5/mobile-23 screens 1 and 2): the skin XML and the PC's rules as a phone uses them.
Not proof on a phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB)]
import addon_folder_page as page  # noqa: E402
import phone_addon_pages  # noqa: E402
import portrait  # noqa: E402

BASE = portrait.video_nav('<window><controls /></window>')
XML = page.join(types.SimpleNamespace(**vars(portrait)), BASE)
TREE = ET.fromstring(XML)


def control(ident):
    return next(c for c in TREE.iter('control') if c.get('id') == str(ident))


class Page(unittest.TestCase):
    def test_the_new_views_are_kodis_views_and_every_id_is_there_once(self):
        ids = [c.get('id') for c in TREE.iter('control') if c.get('id')]
        self.assertEqual(sorted(ids), sorted(set(ids)))
        self.assertEqual(TREE.findtext('views'), '50,51,52,53,54,55')
        self.assertEqual((control(54).get('type'), control(55).get('type')), ('list', 'panel'))

    def test_ours_stay_what_they_were_and_never_show_together_with_the_new_ones(self):
        away = '![%s]' % page.OUT
        for ident in (51, 53):
            self.assertIn(away, control(ident).findtext('visible'), ident)
        for ident in (54, 55):
            self.assertIn(page.OUT, control(ident).findtext('visible'), ident)
        self.assertNotIn(page.OUT, control(52).findtext('visible'))      # an episode page keeps the approved show page

    def test_the_page_windows_builds_from_has_nothing_of_this(self):
        self.assertNotIn('AB.', BASE)
        self.assertIn('<views>50,51,52,53</views>', BASE)

    def test_three_posters_across_with_the_name_and_the_year(self):
        panel = control(55)
        cell = int(panel.find('itemlayout').get('width'))
        self.assertEqual(int(panel.findtext('width')) // cell, 3)
        said = [label.text for label in panel.find('itemlayout').iter('label')]
        self.assertEqual(said, ['$INFO[ListItem.Label]', '$VAR[Portrait_AB_Year]'])
        self.assertIn('Portrait_AB_Poster', portrait.variable_block())

    def test_the_front_page_has_the_add_ons_card(self):
        for text in ('$INFO[System.AddonIcon(Container.PluginName)]', '$INFO[Window(videos).Property(AB.Line)]'):
            self.assertIn(text, XML)
        self.assertEqual(XML.count('!!'), BASE.count('!!'))      # none of the new conditions says "not" twice
        self.assertIsNone(re.search('elementum|p2p|torrent', portrait.e(page.views(types.SimpleNamespace(**vars(portrait)))), re.I))

    def test_a_start_after_an_update_draws_the_pages_again(self):
        source = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        body = source[source.index('def fingerprint'):]
        for name in ('addon_info_page.py', 'addons_phone_page.py', 'addons_phone_icons.py', 'addon_folder_page.py'):
            self.assertIn(name, body)


class Rules(unittest.TestCase):
    def setUp(self):
        self.windows = str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')
        kept = {name: sys.modules.pop(name, None) for name in ('shared', 'addon_browse', 'addon_meta')}
        self.addCleanup(lambda: [sys.modules.pop(n, None) if m is None else sys.modules.__setitem__(n, m) for n, m in kept.items()])

    def test_without_the_pcs_files_nothing_starts(self):
        self.assertIsNone(phone_addon_pages.rules())
        self.assertFalse(phone_addon_pages.start(None, None, None, None, None))

    def test_the_pcs_rules_fill_the_places_the_page_reads(self):
        sys.path.append(self.windows)
        self.addCleanup(sys.path.remove, self.windows)
        browse, meta = phone_addon_pages.rules()
        self.assertEqual((meta.SLOTS, meta.VIEWS), (page.SLOTS, (page.POSTERS,)))
        self.assertTrue(browse.outside('plugin.video.dailymotion_com') and browse.outside('plugin.video.someone'))
        self.assertFalse(browse.outside('plugin.video.themoviedb.helper'))

        class Kodi:
            shown = {'Window.IsActive(videos)', 'Control.IsVisible(54)'}
            did = []
            labels = {'Container.PluginName': 'plugin.video.dailymotion_com', 'Container.FolderPath': 'plugin://plugin.video.dailymotion_com/films'}

            def getCondVisibility(self, ask):
                return ask in self.shown

            def getInfoLabel(self, ask):
                return self.labels.get(ask, '')

            def executebuiltin(self, what):
                self.did.append(what)

        class Window(dict):
            getProperty = dict.get
            setProperty = dict.__setitem__

            def clearProperty(self, key):
                self.pop(key, None)
        kodi, window = Kodi(), Window()
        browse.Watcher(kodi, lambda name: ('Films, series [B]and[/B] more', '')).step(window)
        self.assertEqual((window['AB.Id'], window['AB.Root'], window['AB.Line']),
                         ('plugin.video.dailymotion_com', 'plugin://plugin.video.dailymotion_com/', 'Films, series and more'))
        self.assertEqual(kodi.did, [])      # one list serves the front page and the folders: no view is changed
        meta.Folder().place(window, ('Film', ''), {'Poster': 'p.jpg', 'Year': '2017'})
        self.assertEqual((window['AB.N0'], window['AB.P0'], window['AB.Y0']), ('Film', 'p.jpg', '2017'))



class AndroidBuild(unittest.TestCase):
    def test_the_android_copy_hands_the_pcs_rules_to_the_app(self):
        """android_payload.build assembles its copy with the iPhone's build_customized_ipa.prepare, whose phone_selfupdate.write lays the rule files in the app."""
        import shutil
        import subprocess
        import tempfile
        import android_payload
        with tempfile.TemporaryDirectory() as temp:
            copy, app = Path(temp).resolve() / 'source', Path(temp).resolve() / 'app'
            android_payload.android_copy(ROOT, copy)
            self.assertIn('phone_selfupdate.write(addonroot,bootstrap)', (copy / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8'))
            self.assertIn('ipa.prepare(', (ROOT / 'scripts/android_payload.py').read_text(encoding='utf-8'))
            lib = app / 'resources/lib'
            shutil.copytree(copy / 'migration/bundled-bootstrap/resources/lib', lib)
            code = ("import sys, shutil; sys.path[:0] = sys.argv[1:2]; import phone_selfupdate as b, windows_fixpacks as w\n"
                    "assert str(w.BOOT).startswith(sys.argv[3]), w.BOOT\n"
                    "for name in b.RULES: shutil.copy2(w.BOOT / name, sys.argv[2])\n"
                    "sys.path[:1] = sys.argv[2:3]; import phone_addon_pages as p; print([m.__name__ for m in p.rules()])")
            ran = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', code, str(copy / 'scripts'), str(lib), str(copy)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "['addon_browse', 'addon_meta']"), ran.stderr[-600:])


if __name__ == '__main__':
    unittest.main()

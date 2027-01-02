"""The maker of a tablet's sideways pages must leave every file of the phone as it is."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import tablet_pages


class Maker(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.skin = Path(folder.name) / 'skin.arctic.fuse.3'
        for name, text in {'1080i/Home.xml': 'phone', '1080i/Same.xml': 'same', 'portrait/Home.xml': 'upright', 'addon.xml': 'phone', 'media/a.png': 'a'}.items():
            (self.skin / name).parent.mkdir(parents=True, exist_ok=True)
            (self.skin / name).write_text(text)

    def files(self):
        return {p.relative_to(self.skin).as_posix(): p.read_text() for p in self.skin.rglob('*') if p.is_file()}

    def build(self, copy):
        for name, text in {'1080i/Home.xml': 'wide', '1080i/New.xml': 'new', 'portrait/Home.xml': 'changed', 'addon.xml': 'changed', 'media/b.png': 'b'}.items():
            (copy / name).write_text(text)

    def test_only_new_files_come_and_the_phones_stay(self):
        before = self.files()
        pages, pictures, clashes = tablet_pages.make(self.skin, build=self.build)
        after = self.files()
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual({k: v for k, v in after.items() if k not in before}, {'tablet/Home.xml': 'wide', 'tablet/New.xml': 'new', 'media/b.png': 'b'})
        self.assertEqual((pages, pictures, clashes), (['Home.xml', 'New.xml'], ['media/b.png'], ['addon.xml']))

    def test_the_stock_pages_put_aside_stay_behind(self):
        """Two packages stopped at them (53123705271): a file in the skin's root is not for the list of an update."""
        import shared_files
        sys.path.append(str(shared_files.LIB))
        import skin_extras

        def build(copy):
            self.build(copy)
            (copy / 'windows-original-Custom_1103_Hub.xml').write_text('stock')
        pages, pictures, _ = tablet_pages.make(self.skin, build=build)
        self.assertEqual(pictures, ['media/b.png'])
        self.assertFalse(list(self.skin.rglob('windows-original-*')))
        skin_extras.checked({name: '' for name in ['tablet/' + page for page in pages] + pictures})

    def test_a_second_run_on_the_same_skin_stops(self):
        tablet_pages.make(self.skin, build=self.build)
        with self.assertRaises(ValueError):
            tablet_pages.make(self.skin, build=self.build)

    def test_the_power_button_goes_with_its_ring_and_every_arrow_to_it(self):
        page = ('<window><controls><control type="group"><left>1572</left><top>20</top><control type="button" id="9207"/></control>'
                '<control type="group"><left>1668</left><top>20</top><control type="group"><left>0</left><top>0</top>'
                '<control type="button" id="9206"><onright>9209</onright><onleft>9207</onleft></control></control></control>'
                '<control type="group"><control type="image"><texture>x/power.png</texture></control><control type="button" id="9209"><onclick>%s</onclick></control>'
                '</control></controls></window>' % tablet_pages.EXIT)
        new = tablet_pages.no_power_button(page)
        self.assertNotIn('9209', new)
        self.assertNotIn('power.png', new)
        self.assertIn('<onleft>9207</onleft>', new)
        self.assertEqual([n.findtext('left') for n in tablet_pages.ET.fromstring(new).find('controls')], ['1668', '1764'])      # Settings ends where the page does
        self.assertEqual(tablet_pages.no_power_button('<window><!-- as it is --></window>'), '<window><!-- as it is --></window>')

    def test_the_search_box_opens_the_keyboard_and_the_page_searches_by_itself(self):
        hubs = tablet_pages.windows_file('hubs')
        page = ('<window><onload>x</onload><controls><control type="group"><visible>!String.IsEqual(Window(Home).Property(Portrait.SearchBar),1)</visible>'
                '<control type="edit" id="5101"><font>p_body</font></control><control type="button" id="5102"><onclick>SetFocus(5101)</onclick></control></control></controls></window>')
        new = tablet_pages.search_box(page, hubs)
        root = tablet_pages.ET.fromstring(new)
        self.assertNotIn('Portrait.SearchBar', new)       # an iPad sets that one
        self.assertNotIn('5102', new)
        self.assertIn('<font>wd_body</font>', new)        # the size of the grey words
        said = [(n.get('condition') or '', n.text) for n in root.find(".//control[@id='5101']").findall('ontextchange')]
        self.assertEqual(len(said), 5)
        self.assertTrue(said[0][1].startswith('Skin.SetString(Windows.Search.Text,'))      # what All, Movies and TV Shows read
        self.assertEqual([hubs._search(kind) in text for kind, (_, text) in zip(('', 'movie', 'tv'), said[2:])], [True] * 3)
        self.assertEqual([n.get('condition') for n in root.findall('onload')], ['!Window.Previous(videos)'] * 3 + [None])
        with self.assertRaises(ValueError):
            tablet_pages.search_box(new, hubs)

    def test_home_opens_with_nothing_chosen_and_the_first_arrow_finds_the_tabs(self):
        start = ('<window><defaultcontrol>9097</defaultcontrol><controls><control type="button" id="9097"><onfocus condition="a">SetFocus(101)</onfocus>'
                 '<onfocus>SetFocus(9000)</onfocus><onright>101</onright></control><control type="button" id="1"><onfocus>x</onfocus></control></controls></window>')
        new = tablet_pages.no_ring_yet(start)
        self.assertNotIn('SetFocus', new)
        self.assertIn('<onright>101</onright>', new)
        self.assertIn('<onfocus>x</onfocus>', new)      # any other button keeps its own
        with self.assertRaises(ValueError):
            tablet_pages.no_ring_yet(new)

    def test_home_opened_on_movies_or_tv_does_what_a_tap_there_does(self):
        import re
        import xml.etree.ElementTree as ET
        home = tablet_pages.windows_file('home')
        page = ET.fromstring(tablet_pages.open_tabs('<window><controls><c>SetProperty(Portrait.Seen.movies,1,home)</c></controls></window>', home.open_rows))
        lines = page.findall('onload')
        for tab in ('movies', 'tv'):
            own = [n for n in lines if n.get('condition').startswith('String.IsEqual(Window(Home).Property(Portrait.Tab),%s)' % tab)]
            self.assertEqual([n.text for n in own], ['SetProperty(Portrait.Seen.%s,1,home)' % tab] + [action for _, action in home.open_rows(tab)])
        self.assertEqual(len(lines), 8)           # Home itself: nothing
        source = (tablet_pages.ROOT / 'migration/windows/ui/home.py').read_text(encoding='utf-8')      # the tap this copies
        for tab in ('movies', 'tv'):
            self.assertRegex(source, r"'%s': \[\('', 'SetProperty\(Portrait\.Seen\.%s,1,home\)'\), \('', 'SetProperty\(Portrait\.Tab,%s,home\)'\)\] \+ open_rows\('%s'\)" % ((tab,) * 4))
        with self.assertRaises(ValueError):
            tablet_pages.open_tabs('<window><controls/></window>', home.open_rows)

    def test_a_python_of_its_own_finds_every_part(self):
        """As the packers start it: no path from a test, another folder. Only the long drawing is left out."""
        import os
        import subprocess
        (self.skin / '1080i/Home.xml').write_text('<window><defaultcontrol>9097</defaultcontrol><controls><c>SetProperty(Portrait.Seen.movies,1,home)</c>'
                                                  '<control type="button" id="9097"><onfocus>SetFocus(101)</onfocus><onright>101</onright></control></controls></window>')
        (self.skin / '1080i/Custom_1105_Search.xml').write_text('<window><onload>x</onload><controls><v>Property(Portrait.SearchBar)</v>'
                                                                '<control type="edit" id="5101"/><control type="button" id="5102"/></controls></window>')
        (self.skin / '1080i/DialogBusy.xml').write_text('<window><controls><control type="button" id="9851"><onclick>Dialog.Close(busydialognocancel,true)</onclick>'
                                                        '<onclick>Dialog.Close(busydialog,true)</onclick></control></controls></window>')
        import windows_apply_ui
        own = windows_apply_ui.PHONE_PAGES[:2] + ('AndroidUpdates.xml',)      # Android has its own in place of the third
        for name in own + ('source_progress.xml', 'DialogButtonMenu.xml'):
            (self.skin / 'portrait' / name).write_text('<window><controls><control type="button" id="1"><bottom>40</bottom></control></controls></window>')
        start = ('import sys; sys.path[0] = sys.argv[1]\nfrom pathlib import Path\nimport tablet_pages, shared_files\nsys.path.append(str(shared_files.LIB))\n'
                 'import navigation, portrait, windows_apply_ui\nnavigation.patch_skin = windows_apply_ui.apply = lambda skin: None\nportrait.build = lambda skin, seed: None\n'
                 'tablet_pages.windows_pages(Path(sys.argv[2]))')
        clean = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
        done = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', start, str(tablet_pages.ROOT / 'scripts'), str(self.skin)], cwd=self.skin, env=clean, capture_output=True, text=True,
                              encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        self.assertEqual((self.skin / '1080i/Home.xml').read_text(encoding='utf-8').count('<onload'), 8)
        self.assertEqual((self.skin / '1080i/DialogBusy.xml').read_text(encoding='utf-8').count('KodiIOS.CircleNew'), 6)      # a young circle hears no tap
        self.assertFalse((self.skin / '1080i/source_progress.xml').exists())      # an add-on's own
        self.assertFalse((self.skin / '1080i/DialogButtonMenu.xml').exists())     # no wide page opens it
        self.assertEqual((self.skin / '1080i/Same.xml').read_text(), 'same')
        for name in own:      # what a PC has not got and a tablet opens
            page = (self.skin / '1080i' / name).read_text(encoding='utf-8')
            self.assertIn('<width>1080</width><height>2090</height>', page)
            self.assertIn('effect="zoom"', page)

    def test_the_circle_as_windows_leaves_it_takes_the_phone_s_rule(self):
        """The real page through the steps of Windows that change it, in their order: a second quick tap on Play closed the circle, and no film came."""
        import xml.etree.ElementTree as ET
        import shared_files
        sys.path.append(str(shared_files.LIB))
        import pages
        page = self.skin / '1080i/DialogBusy.xml'
        page.write_text(pages.busy_dialog('Kodi-iOS player controls: busy pill', 'font_main_bold'), encoding='utf-8')
        watch = tablet_pages.windows_file('watch')
        self.assertTrue(watch.patch_busy(page.parent))
        self.assertTrue(watch.hide_for_live_ring(page.parent))
        self.assertTrue(watch.hide_for_card(page.parent))
        self.assertIn('DialogBusy.xml', tablet_pages.windows_file('heldback').install(self.skin))
        shape = tablet_pages.windows_file('screenshape')
        shape.fill_height(self.skin)
        shape.fill_pages(self.skin)
        root = ET.fromstring(pages.young_circle(page.read_text(encoding='utf-8')))
        tap = next(one for one in root.iter('control') if one.get('id') == '9851')
        self.assertEqual([one.get('condition') for one in tap.findall('onclick')], ['String.IsEmpty(Window(home).Property(KodiIOS.CircleNew))'] * 2)
        self.assertEqual([one.text.split('(')[0] for one in root.findall('onload')], ['CancelAlarm', 'SetProperty', 'AlarmClock'])

    def test_the_sentence_about_p2p_goes_and_nothing_else(self):
        box = '<control type="textbox"><left>1</left><label>%s</label></control>'
        page = '<window>' + box % 'before' + box % tablet_pages.P2P_WORDS + box % 'after' + '</window>'
        self.assertEqual(tablet_pages.no_p2p_words(page), '<window>' + box % 'before' + box % 'after' + '</window>')
        with self.assertRaises(ValueError):
            tablet_pages.no_p2p_words('<control type="label"><label>%s</label></control>' % tablet_pages.P2P_WORDS)
        source = (tablet_pages.ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language/resource.language.en_gb/strings.po').read_text(encoding='utf-8')
        self.assertRegex(source, r'"#30007"\s+msgid "[^"]*P2P')      # still the number of that sentence

    def test_a_ring_that_shares_its_group_stops_the_build(self):
        page = ('<window><control type="group"><control type="image"><texture>power.png</texture></control><control type="button" id="9206"/>'
                '<control type="button" id="9209"><onclick>%s</onclick></control></control></window>' % tablet_pages.EXIT)
        with self.assertRaises(ValueError):
            tablet_pages.no_power_button(page)

    def test_every_page_the_phone_writes_for_its_player_is_left_to_it(self):
        import re
        import shared_files
        text = ''.join((shared_files.BOOT / name).read_text(encoding='utf-8') if (shared_files.BOOT / name).is_file() else (shared_files.LIB / name).read_text(encoding='utf-8')
                       for name in ('portrait.py', 'pages.py'))
        written = set(re.findall(r"'1080i/([A-Za-z_0-9]+\.xml)'", text)) - {'Includes.xml'}
        self.assertIn('VideoOSD.xml', written)
        self.assertEqual(written - set(tablet_pages.PLAYER), set())

    def test_the_folder_has_the_name_android_asks_for(self):
        text = (tablet_pages.ROOT / 'migration/android/bootstrap/android_turn.py').read_text(encoding='utf-8')
        self.assertIn("FOLDER = '%s'" % tablet_pages.FOLDER, text)


if __name__ == '__main__':
    unittest.main()

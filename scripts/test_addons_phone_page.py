"""The phone's Add-ons pages (addons_phone_page.py; boards v1.5/mobile-22 and mobile-23): the skin XML, as host-readable facts. Not proof on a phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT)]
import addon_info_page  # noqa: E402
import addons_page  # noqa: E402
import addons_phone_page as page  # noqa: E402
import phone_kept_addons  # noqa: E402
import kept_phone  # noqa: E402
import portrait  # noqa: E402
import settings_page  # noqa: E402
import skin_textures  # noqa: E402

P = types.SimpleNamespace(**vars(portrait))
PLAIN = '<window><views>50</views><controls /></window>'
FILES = page.files(P, lambda name: PLAIN)
FILES['portrait/DialogAddonInfo.xml'] = addon_info_page.window(P, PLAIN).encode()
PAGES = {name.split('/')[-1]: ET.fromstring(data) for name, data in FILES.items() if name.endswith('.xml')}
ROUND = {'card43.png': 43, 'tile100.png': 28, 'row_only.png': 43, 'row_first.png': 43, 'row_last.png': 43, 'hl.png': 44}


def controls(root, ident):
    return next(c for c in root.iter('control') if c.get('id') == str(ident))


def words(root):
    return [re.sub(r'\[/?[A-Z]+\]', '', label.text or '') for label in root.iter('label')]


class EveryPage(unittest.TestCase):
    def test_no_control_id_twice(self):
        for name, root in PAGES.items():
            ids = [c.get('id') for c in root.iter('control') if c.get('id')]
            self.assertEqual(sorted(ids), sorted(set(ids)), name)

    def test_every_picture_is_made_and_keeps_its_corners(self):
        made = {name.split('/')[-1] for name in FILES} | set(portrait.textures()) | set(settings_page.textures(P)) | set(skin_textures.textures(P))
        own = made | {'close_disc.png'}      # portrait_files writes this one beside the others
        for name, root in PAGES.items():
            for element in root.iter():
                text = (element.text or '').strip()
                if text.startswith(P.MEDIA) and '$' not in text:
                    self.assertIn(text.split('/')[-1], own, name)
                    if element.get('border'):
                        pill = re.match(r'pill_(\d+)', text.split('/')[-1])
                        self.assertGreaterEqual(int(element.get('border')), int(pill[1]) // 2 if pill else ROUND.get(text.split('/')[-1], 0), (name, text))

    def test_no_condition_kodi_cannot_read(self):
        for name, data in FILES.items():
            if name.endswith('.xml'):
                self.assertNotIn('!(', data.decode())
                self.assertNotIn('!!', data.decode())
                self.assertNotIn('…', data.decode())

    def test_no_word_of_p2p(self):
        for name, data in FILES.items():
            if name.endswith('.xml'):
                self.assertIsNone(re.search('elementum|p2p|torrent|burst', data.decode(), re.I), name)


class FrontPage(unittest.TestCase):
    root = PAGES['AddonBrowser.xml']

    def test_the_two_groups_of_the_board(self):
        front = controls(self.root, 9039)
        order = ['On this device', 'My add-ons', 'Available updates', 'Running', 'Get more', 'Install from repository', 'Install from zip file', 'Search']
        self.assertEqual([w for w in words(front) if w in order], order)
        self.assertEqual([controls(front, n).findtext('onclick') for n in (9040, 9041, 9043, 9045, 9046, 9047)],
                         ['Container.Update(addons://user/all/)', 'RunScript(service.kodi.ios.bootstrap,addon_updates)', 'Container.Update(addons://running/)', 'Container.Update(addons://repos/)',
                          'RunScript(service.kodi.ios.bootstrap,addon_zip)', 'RunScript(service.kodi.ios.bootstrap,addon_search)'])

    def test_the_five_chips_are_kodis_own_folders_and_one_is_white(self):
        chips = controls(self.root, page.CHIP_ROW)
        for n, (key, _, folder) in enumerate(page.CHIPS):
            on, off = controls(chips, page.CHIP_ON + n), controls(chips, page.CHIP_OFF + n)
            self.assertIn('Chip.' + key, off.findtext('label'))
            self.assertEqual(off.findtext('onclick'), 'Container.Update(addons://user/%s/,replace)' % folder)
            self.assertEqual((on.findtext('textcolor'), on.find('texturenofocus').get('colordiffuse')), ('FF000000', 'FFFFFFFF'))
            self.assertEqual(off.findtext('visible'), '!' + on.findtext('visible'))

    def test_a_row_says_version_update_ready_and_on_or_off(self):
        said = words(controls(self.root, 50))
        for text in ('Version $INFO[ListItem.AddonVersion] · update ready', 'Version $INFO[ListItem.AddonVersion]', 'On', 'Off'):
            self.assertIn(text, said)

    def test_an_add_on_that_comes_with_the_app_never_says_update_ready(self):
        import phone_kept_addons
        texts = [c for c in controls(self.root, 50).iter('control') if 'ListItem.AddonVersion' in (c.findtext('label') or '')]
        ready = [c for c in texts if 'update ready' in c.findtext('label')]
        plain = [c for c in texts if 'update ready' not in c.findtext('label')]
        self.assertTrue(ready and len(ready) == len(plain))
        for one, other in zip(ready, plain):
            rule = one.findtext('visible').split(']] + ')[-1] if ']] + ' in one.findtext('visible') else one.findtext('visible')
            for ident in phone_kept_addons.LOCKED:
                self.assertIn('String.IsEqual(ListItem.Property(Addon.ID),%s)' % ident, rule)
            at = one.findtext('visible').index('String.IsEqual(ListItem.Property(Addon.HasUpdate),true)')
            self.assertTrue(other.findtext('visible').endswith('![%s]' % one.findtext('visible')[at:]))      # a row always shows one of the two

    def test_the_view_id_stays_kodis(self):
        self.assertEqual((self.root.findtext('views'), controls(self.root, 50).get('type')), ('50', 'list'))


class OneAddon(unittest.TestCase):
    root = PAGES['DialogAddonInfo.xml']

    def test_the_board_from_top_to_bottom(self):
        order = ['Update ready', 'Open', 'Configure', 'Update', 'Enabled', 'Auto-update', 'Dependencies', 'Changelog', 'Uninstall']
        said = [w for w in words(controls(self.root, 9400)) if w in order]
        self.assertEqual(list(dict.fromkeys(said)), order)
        self.assertIn('What changed', words(self.root))

    def test_the_rows_press_kodis_own_buttons(self):
        for ident, press in ((9112, 12), (9109, 9), (9119, 9), (9118, 8), (9108, 8), (9107, 7), (9110, 10), (9114, 14), (9161, 6)):
            self.assertEqual(controls(self.root, ident).findtext('onclick'), 'SendClick(%d)' % press)
        self.assertEqual([o.text for o in controls(self.root, 9106).findall('onclick')],
                         ['SendClick(6)', 'RunScript(service.kodi.ios.bootstrap,addons_page,installing,$INFO[ListItem.Property(Addon.ID)],$INFO[ListItem.Label])'])
        for ident in (6, 7, 8, 9, 10, 12, 14):
            self.assertEqual(controls(self.root, ident).get('type'), 'button')

    def test_one_that_comes_with_the_app_has_no_switch_no_update_and_no_uninstall(self):
        parents = {child: parent for parent in self.root.iter() for child in parent}

        def shown(ident):
            node, out = controls(self.root, ident), []
            while node is not None:
                out += [v.text for v in node.findall('visible')]
                node = parents.get(node)
            return ' + '.join(out)
        for ident in (9107, 13, 9114, 9161, 9118, 9108):
            self.assertIn('![%s]' % addon_info_page.KEPT, shown(ident), ident)
        for ident in (9112, 9110, 9115):
            self.assertNotIn(addon_info_page.KEPT, shown(ident), ident)

    def test_the_number_of_dependencies_leaves_kodis_own_parts_out(self):
        class Kodi:
            home = {}

            def Window(self, _):
                return self

            def setProperty(self, key, value):
                self.home[key] = value

            def clearProperty(self, key):
                self.home.pop(key, None)

            def executeJSONRPC(self, ask):
                self.asked = ask
                return '{"result":{"addon":{"version":"1.0","dependencies":[{"addonid":"xbmc.python"},{"addonid":"a"},{"addonid":"b"},{"addonid":"kodi.resource"}]}}}'
        kodi = Kodi()
        addons_page.needs(kodi, kodi, 'plugin.googledrive')
        self.assertEqual(kodi.home['KodiIOS.Addons.Needs'], '2 add-ons')
        self.assertEqual(phone_kept_addons.plain_version('6.18.1+ios.1'), '6.18.1')


class ZipPage(unittest.TestCase):
    root = PAGES[page.ZIP_PAGE]

    def test_the_boards_words(self):
        for text in ('Install from zip file', 'Downloads', 'This iPhone', 'Other folder', 'Opens the phone’s own file window', 'Only zip files can be chosen.'):
            self.assertIn(text, words(self.root))

    def test_the_card_is_at_the_bottom_with_the_white_button_first(self):
        white, grey = controls(self.root, page.SHEET_WHITE), controls(self.root, page.SHEET_GREY)
        self.assertLess(int(white.findtext('top')), int(grey.findtext('top')))
        self.assertEqual((white.findtext('textcolor'), white.find('texturenofocus').get('colordiffuse')), ('FF000000', 'FFFFFFFF'))


class PreIntegrated(unittest.TestCase):
    root = PAGES[page.KEPT_PAGE]

    def test_the_boards_words_and_nothing_that_changes_the_add_on(self):
        for text in ('Pre-integrated add-ons', 'These come with Kodi Reimagined and update with it.', 'The skin and a few helper parts are kept the same way.', 'Comes with the app', 'Open',
                     'Configure', 'Updates with Kodi Reimagined', 'Dependencies', 'Changelog', 'What changed'):
            self.assertIn(text, words(self.root))
        for gone in ('Uninstall', 'Update', 'Enabled', 'Auto-update'):
            self.assertNotIn(gone, words(self.root))

    def test_the_list_is_windows_without_the_two_a_phone_does_not_carry(self):
        sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        import addons_data
        self.assertEqual(list(phone_kept_addons.ORDER), [i for i in addons_data.INTEGRATED if 'elementum' not in i])
        self.assertEqual({i: addons_data.INTEGRATED_NAMES[i] for i in phone_kept_addons.ORDER}, phone_kept_addons.NAMES)
        self.assertEqual(set(phone_kept_addons.LOCKED), {i for i in addons_data.KEPT if 'elementum' not in i})

    def test_only_the_ones_on_this_phone_are_listed(self):
        answers = {'plugin.googledrive': {'version': '1.6.8+ios.1', 'author': 'Carlos Guzman', 'thumbnail': 'g.png', 'dependencies': [{'addonid': 'xbmc.python'}, {'addonid': 'a'}]},
                   'script.trakt': {'version': '3.9.0'}}
        ask = types.SimpleNamespace(executeJSONRPC=lambda q: json.dumps({'result': {'addon': answers.get(json.loads(q)['params']['addonid'], {})}}))
        found = phone_kept_addons.here(ask)
        self.assertEqual([(f['name'], f['version'], f['needs']) for f in found], [('Google Drive', '1.6.8', ['a']), ('Trakt', '3.9.0', [])])
        self.assertEqual([kept_phone.facts(f) for f in found], ['Carlos Guzman · Version 1.6.8', 'Version 3.9.0'])


class ItsSettings(unittest.TestCase):
    root = PAGES['DialogAddonSettings.xml']

    def test_kodis_ids_and_templates_are_all_there(self):
        ids = {int(c.get('id')): c.get('type') for c in self.root.iter('control') if c.get('id')}
        self.assertEqual({n: ids.get(n) for n in (2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 20, 28, 29, 30)},
                         {2: 'label', 3: 'grouplist', 5: 'grouplist', 6: 'label', 7: 'button', 8: 'radiobutton', 9: 'spincontrolex', 10: 'togglebutton', 11: 'image', 12: 'edit', 13: 'sliderex',
                          14: 'label', 15: 'colorbutton', 20: 'button', 28: 'button', 29: 'button', 30: 'button'})

    def test_done_is_white_beside_cancel_and_reset_is_under_them(self):
        at = {n: tuple(int(controls(self.root, n).findtext(k)) for k in ('left', 'top')) for n in (28, 29, 30)}
        self.assertEqual(at[28][1], at[29][1])
        self.assertLess(at[28][0], at[29][0])
        self.assertGreater(at[30][1], at[28][1])
        self.assertEqual(controls(self.root, 28).find('texturenofocus').get('colordiffuse'), 'FFFFFFFF')
        for word in ('Done', 'Cancel', 'Reset to defaults'):
            self.assertEqual(words(self.root).count(word), 1)

    def test_back_leaves_like_cancel(self):
        self.assertEqual(controls(self.root, 9001).findtext('onclick'), 'SendClick(29)')

    def test_the_title_is_asked_for_in_a_way_kodi_reads(self):
        said = ET.tostring(self.root, encoding='unicode')
        self.assertIn('$INFO[System.AddonTitle(Window.Property(Addon.ID))]', said)
        self.assertNotRegex(said, r'\$INFO\[[^\]]*\$INFO')      # one inside another shows nothing


if __name__ == '__main__':
    unittest.main()

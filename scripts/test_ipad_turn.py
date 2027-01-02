"""iPads turn as they are held, iPhones not at all: Kodi's change (ipad_turn.py), the loop (tablet_turn.py) and the page's size. No Kodi source, no Mac, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast, hashlib, json, os, re, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'migration/ios-portrait'
sys.path[:0] = [str(Path(__file__).parent), str(IOS)]
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import ipad_turn
import tablet
import tablet_turn

PATCH = (IOS / 'kodi-21.3-portrait.patch').read_text(encoding='utf-8')
ANDROID = ROOT / 'migration/android'


def after_the_patch(name):
    """What the phones' patch shows of this file, as it stands once the patch is in."""
    section = re.search(r'diff --git a/%s .*?(?=\ndiff --git |\Z)' % re.escape(name), PATCH, re.S)[0]
    return '\n'.join(line[1:] for line in section.split('\n') if line == '' or line[0] == ' ' or line[0] == '+' and not line.startswith('+++')) + '\n'


class Kodi(unittest.TestCase):
    def test_our_own_places_are_there_once(self):
        for name in (ipad_turn.CONTROLLER, ipad_turn.BUILTINS):
            before = after_the_patch(name)
            after = ipad_turn.turned(name, before)
            for left, right in ('{}', '()', '[]'):
                self.assertEqual(after.count(left) - after.count(right), before.count(left) - before.count(right), (name, left))
            with self.assertRaises(ValueError):
                ipad_turn.turned(name, after.replace('CommandMap CPlayerBuiltins', 'X').replace('- (void)applyVideoOrientation\n', 'X'))

    def test_an_iphone_never_gets_in(self):
        new = ipad_turn.turned(ipad_turn.CONTROLLER, after_the_patch(ipad_turn.CONTROLLER))
        self.assertEqual(new.count('s_tabletTurns.exchange(true)'), 1)                  # the one place that opens it
        self.assertNotRegex(new, r's_tabletTurns\s*=')
        self.assertIn('if (!OnTablet() || s_tabletTurns.exchange(true))\n      return;', new)
        for asked in ('isExternalScreen] && (s_tabletTurns || s_videoLandscape))\n    return UIInterfaceOrientationMaskAll;', '  if (OnTablet() && [self turnTablet:scene forVideo:want])\n    return;',
                      '  if (s_tabletTurns)\n    KODI_IOS::TabletScreenTurned();'):
            self.assertEqual(new.count(asked), 1, asked)
        # Every line of the phone's own code is still there, in its order.
        rest = iter(new.split('\n'))
        self.assertTrue(all(line in rest for line in after_the_patch(ipad_turn.CONTROLLER).split('\n')))
        built = ipad_turn.turned(ipad_turn.BUILTINS, after_the_patch(ipad_turn.BUILTINS))
        self.assertIn('&& KODI_IOS::TabletTurns())\n    ADDON::CSkinInfo::SetPagesSideways', built)
        self.assertIn('{"reimaginedturn", ', built)

    def test_the_rules_for_a_page_are_android_s(self):
        source = ANDROID / 'kodi/patch_source.py'
        text = source.read_text(encoding='utf-8')
        if 'strMode == "tablet"' not in text:
            self.skipTest('Android\'s change fbe1f06f is not joined yet')
        words = [tuple(ast.literal_eval(part) for part in node.elts) for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Tuple) and len(node.elts) == 3
                 and all(isinstance(part, ast.Constant) and isinstance(part.value, str) for part in node.elts)]
        for edit in ipad_turn.PAGES:
            self.assertIn(edit, words)

    def test_the_build_takes_it_and_android_s_does_not(self):
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        self.assertLess(script.index(' apply "$HERE/kodi-21.3-portrait.patch"'), script.index('python3 -B "$HERE/ipad_turn.py" "$SRC"'))
        self.assertNotIn('ReimaginedTurn', PATCH)                       # Android's library is built from the patch and brings its own
        lock = json.loads((IOS / 'source-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['ipad_turn_sha256'], hashlib.sha256((IOS / 'ipad_turn.py').read_bytes()).hexdigest())

    def test_nothing_is_written_when_one_place_moved(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in {name for name, _, _ in ipad_turn.EDITS}:
                (Path(folder) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(folder) / name).write_text('\n'.join(old for where, old, _ in ipad_turn.EDITS if where == name and where != ipad_turn.CONTROLLER), encoding='utf-8')
            before = {path: path.read_bytes() for path in Path(folder).rglob('*.*') if path.is_file()}
            with self.assertRaises(ValueError):
                ipad_turn.apply(folder)
            self.assertEqual(before, {path: path.read_bytes() for path in before})


class Loop(unittest.TestCase):
    """One string per look: u upright, s sideways; a capital letter: a film plays or a sheet is open."""

    def turned(self, looks, size=(2204, 3118), pages=True, ios=True, field=''):
        said, looks, now = [], iter(looks), ['u']

        def wait(_):
            now[0] = next(looks, None)
            return now[0] is None
        labels = lambda name: {'u': {'System.ScreenWidth': '1640', 'System.ScreenHeight': '2360'}, 's': {'System.ScreenWidth': '2360', 'System.ScreenHeight': '1640'}}.get(now[0].lower(), {}).get(name, field if 'Portrait.SearchBar' in name else '')
        xbmc = types.SimpleNamespace(getInfoLabel=labels, executebuiltin=lambda text, *_: said.append(text),
                                     getCondVisibility=lambda asked: now[0].isupper())
        with tempfile.TemporaryDirectory() as skin:
            if pages:
                (Path(skin) / 'tablet').mkdir()
                (Path(skin) / 'tablet/Home.xml').write_text('<window/>')
                (Path(skin) / 'addon.xml').write_text('<res folder="tablet" />')
            with mock.patch.object(tablet_turn, 'is_ipad', lambda: ios):
                tablet_turn.run(xbmc, skin, wait, lambda: True, lambda text: None, size or False)
        self.said = said
        return [text for text in said if text.startswith('ReimaginedTurn(')], said.count('ReloadSkin()')

    def test_iphones_android_and_a_package_without_sideways_pages_change_nothing(self):
        for other in ({'size': None}, {'pages': False}, {'ios': False}):
            self.assertEqual(self.turned('ssssss', **other), ([], 0))

    def test_the_pages_follow_once_it_is_still_and_nothing_is_open(self):
        free, side, up = ['ReimaginedTurn(free)'], ['ReimaginedTurn(sideways)'], ['ReimaginedTurn(upright)']
        self.assertEqual(self.turned('uussu-ssu'), (free, 0))
        self.assertEqual(self.turned('ssssuuuu'), (free + side + up, 2))
        self.assertEqual(self.turned('uSSSSSSuuuu'), (free, 0))
        self.assertEqual(self.turned('SSSSSsss'), (free + side, 1))

    def test_the_search_page_has_its_own_box_sideways_and_apple_s_field_upright(self):
        self.turned('ssssuuuu', field='1')
        self.assertEqual(self.said[1:], ['ClearProperty(Portrait.SearchBar,home)', 'ReimaginedTurn(sideways)', 'ReloadSkin()', 'SetProperty(Portrait.SearchBar,1,home)', 'ReimaginedTurn(upright)', 'ReloadSkin()'])
        self.turned('ssssuuuu')         # a package without Apple's field: nothing is claimed upright either
        self.assertFalse([text for text in self.said if text.startswith('SetProperty')])
        for name, line in (('native_ui.py', "setProperty('Portrait.SearchBar','1')"), ('portrait.py', "SEARCH_NATIVE='String.IsEqual(Window(Home).Property(Portrait.SearchBar),1)'")):
            self.assertIn(line, (shared_files.LIB / name).read_text(encoding='utf-8'))

    def test_android_s_packer_cannot_switch_this_loop_on(self):
        text = (shared_files.LIB / 'tablet_turn.py').read_text(encoding='utf-8')
        self.assertNotIn("getCondVisibility('System.Platform", text)
        self.assertFalse(tablet_turn.is_ipad())         # no PC, no build machine

    def test_apple_s_simulator_is_the_device_it_plays(self):
        """There the machine's name is the Mac's: an iPad would never turn, and its page would reach under the home line."""
        for name, ipad in (('iPad14,8', True), ('iPhone17,1', False)):
            with mock.patch.dict('os.environ', SIMULATOR_MODEL_IDENTIFIER=name):
                self.assertEqual(tablet_turn.is_ipad(), ipad)

    def test_sideways_pages_only_when_asked_for_and_with_a_kodi_that_turns(self):
        import plistlib
        import build_customized_ipa as ipa
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ipa.subprocess, 'run', return_value=types.SimpleNamespace(stdout='no Home.xml\n{"pages": 3}\n')) as run:
            app = Path(folder)
            (app / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'Kodi'}))
            (app / 'Kodi').write_bytes(ipa.TURNS)
            for asked in ({}, {'KODI_IPAD_SIDEWAYS': '0'}):
                with mock.patch.dict('os.environ', asked):
                    if not asked:
                        os.environ.pop('KODI_IPAD_SIDEWAYS', None)      # a package run with sideways pages sets it for its tests too; mock puts it back
                    self.assertIsNone(ipa.add_sideways_pages(app, app))
            switch = mock.patch.dict('os.environ', KODI_IPAD_SIDEWAYS='1')
            switch.start()
            self.addCleanup(switch.stop)
            (app / 'Kodi').write_bytes(b'setvideosaturation')
            with self.assertRaisesRegex(ValueError, 'r42'):
                ipa.add_sideways_pages(app, app)
            self.assertFalse(run.called)
            (app / 'Kodi').write_bytes(b'setvideosaturation\0' + ipa.TURNS)
            self.assertEqual(ipa.add_sideways_pages(app, app), {'pages': 3})
        self.assertIn(ipa.TURNS.decode(), (ROOT / 'migration/ios-portrait/ipad_turn.py').read_text(encoding='utf-8'))

    def test_the_same_rules_as_android(self):
        text = (ANDROID / 'bootstrap/android_turn.py').read_text(encoding='utf-8')
        for name in ('FOLDER', 'LOOK, STEADY', 'BUSY'):
            line = re.search(r'(?m)^%s = [^#]*' % name, text)[0].strip()
            self.assertIn('\n' + line, (shared_files.LIB / 'tablet_turn.py').read_text(encoding='utf-8'))


class FirstStartAfterAnUpdate(unittest.TestCase):
    """Run 53180929380: an iPad updated from 1401 was turned in its first start and showed the old skin's Home. The sideways pages were there, the skin's own list did not name their folder yet.
    Here the real early step (bootstrap.stage_skins) and the real loop run against a Kodi that reads that list only when it looks at its add-ons again."""
    DEFAULT = '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />'
    PHONE = '<res aspect="1080:2090" default="false" folder="portrait" width="1080" height="2090" />\n        <res aspect="9:16" default="false" folder="portrait" width="1080" height="1920" />'
    LINE = 'folder="tablet" width="1920" height="1302"'

    def setUp(self):
        import bootstrap, portrait, skin_extras
        self.boot, self.portrait = bootstrap, portrait
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name).resolve()
        packed, self.home, self.seed = root / 'app/addons' / bootstrap.FUSE_ID, root / 'home', root / 'app/addons/service.kodi.ios.bootstrap/seed'
        self.skin, self.addon = self.home / 'addons' / bootstrap.FUSE_ID, self.home / 'addons' / bootstrap.FUSE_ID / 'addon.xml'
        self.seed.mkdir(parents=True)
        older = '<addon id="%s" version="3.4.8">\n        %s\n        %s\n</addon>' % (bootstrap.FUSE_ID, self.PHONE, self.DEFAULT)
        for skin in (packed, self.skin):
            (skin / '1080i').mkdir(parents=True)
            (skin / 'addon.xml').write_bytes(older.encode())
        (packed / 'tablet').mkdir()
        (packed / 'tablet/Home.xml').write_text('<window/>')
        self.item = {'id': bootstrap.FUSE_ID, 'version': '3.4.8', 'own_files': skin_extras.write_list(packed, ['tablet/Home.xml'])}
        self.item['tree_sha256'] = bootstrap.tree_digest(packed)
        self.known, self.loaded, self.rescans, self.log = '', [], 0, []

    def rescan(self, *_):
        self.rescans += 1
        self.known = self.addon.read_text(encoding='utf-8')

    def early(self, turned=(1920, 1302)):
        """What every start does before the set-up is over."""
        with mock.patch.object(self.portrait, 'TURNED', turned), mock.patch.object(tablet, 'here', lambda sideways=False: turned if sideways else turned and (2204, 3118)):
            self.boot.stage_skins(self.seed, self.home, [self.item], self.rescan, log=self.log.append)

    def turn(self, looks, at=None):
        """The iPad is held sideways from the first look on. at(look): what else happens meanwhile."""
        now, said, side = [0], [], [False]

        def wait(_):
            now[0] += 1
            if at:
                at(now[0])
            return now[0] > looks

        def run(text, *_):
            said.append(text)
            if text.startswith('ReimaginedTurn('):
                side[0] = text == 'ReimaginedTurn(sideways)'
            if text == 'ReloadSkin()':
                self.loaded.append(('tablet' if 'folder="tablet"' in self.known else '1080i') if side[0] else 'portrait')
        xbmc = types.SimpleNamespace(getInfoLabel=lambda name: {'System.ScreenWidth': '2360', 'System.ScreenHeight': '1640'}.get(name, ''), executebuiltin=run, getCondVisibility=lambda _: False)
        with mock.patch.object(tablet_turn, 'is_ipad', lambda: True):
            tablet_turn.run(xbmc, self.skin, wait, lambda: True, self.log.append, (2204, 3118))
        return said

    def test_a_turn_at_once_shows_our_pages(self):
        self.early()
        self.turn(6)
        self.assertEqual((self.loaded, self.rescans), (['tablet'], 1))            # the one look at its add-ons that every start has; no reload but the turn's own
        text = self.addon.read_text(encoding='utf-8')
        self.assertEqual((text.count(self.LINE), text.count(self.PHONE)), (1, 1))      # the upright pages there are still the older app's, so their size stays until they are drawn anew
        self.assertFalse(list(self.skin.glob('*.own-tmp')))

    def test_the_next_start_writes_nothing(self):
        self.early()
        before = self.addon.stat().st_mtime_ns
        with mock.patch('file_lock.replace', side_effect=AssertionError('written again')):
            self.early()
        self.assertEqual((self.addon.stat().st_mtime_ns, self.log[-1].count('sideways')), (before, 0))

    def test_only_the_one_start_that_writes_loads_the_large_file(self):
        """portrait.py and all it pulls in stay off the way to Home (service.py, _Late): on a phone always, on an iPad that has the line too."""
        with mock.patch.dict(sys.modules):
            sys.modules.pop('portrait', None)
            self.early(turned=None)
            self.assertNotIn('portrait', sys.modules)
        self.early()
        self.assertIn(self.LINE, self.addon.read_text(encoding='utf-8'))
        with mock.patch.dict(sys.modules):
            sys.modules.pop('portrait', None)
            self.early()
            self.assertNotIn('portrait', sys.modules)

    def test_what_is_written_later_is_the_same_file(self):
        """The portrait service looks at the list too: where the upright size is right already it has nothing to add, so it asks for nothing more."""
        with mock.patch.multiple(self.portrait, TURNED=(1920, 1302), RES=[('2204:3118', 2204, 3118)]):
            self.portrait.add_resolutions(self.addon)                                # as 1401 left it, before it had sideways pages
            self.assertNotIn('tablet', self.addon.read_text(encoding='utf-8'))
            self.early()
            self.assertEqual(self.addon.read_text(encoding='utf-8').count(self.LINE), 1)
            self.assertFalse(self.portrait.add_resolutions(self.addon))

    def test_a_phone_keeps_its_file_byte_for_byte(self):
        before = self.addon.read_bytes()
        self.early(turned=None)
        self.assertEqual((self.addon.read_bytes(), self.rescans), (before, 1))
        self.assertNotIn('sideways', self.log[-1])

    def test_a_turn_waits_until_the_folder_is_named(self):
        """Should the early step fail, the portrait service writes the line later. Until then the app stays upright, it never shows the old skin."""
        with mock.patch.object(self.portrait, 'add_sideways', side_effect=OSError('full')):
            self.early()
        self.assertIn('OSError', self.log[-1])
        self.assertEqual((self.turn(20), self.loaded), ([], []))

        def later(look):
            if look == 10:
                with mock.patch.object(self.portrait, 'TURNED', (1920, 1302)):
                    self.portrait.add_resolutions(self.addon)
            if look == 11:
                self.rescan()
        self.turn(30, later)
        self.assertEqual(self.loaded, ['tablet'])

    def test_an_addon_xml_of_another_form_costs_the_pages_never_the_start(self):
        self.addon.write_text('<addon id="%s" version="3.4.8"/>' % self.boot.FUSE_ID)
        self.early()
        self.assertEqual((self.rescans, self.turn(8), self.loaded), (1, [], []))


class Page(unittest.TestCase):
    def test_the_sideways_page_has_the_screen_s_shape(self):
        self.assertEqual(tablet.sideways(2360, 1640, 20, 820), (1920, 1302))        # iPad 11 inch: 1180 x 800 points are free
        self.assertEqual(tablet.sideways(1536, 2048, 0, 768), (1920, 1440))         # with a home button: 4:3
        self.assertIsNone(tablet.sideways(1206, 2622, 0, 0))

    def test_only_a_tablet_with_the_folder_lists_it(self):
        import portrait
        line = '<res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />'
        with tempfile.TemporaryDirectory() as folder:
            addon = Path(folder) / 'addon.xml'
            addon.write_text('<addon>\n        %s\n</addon>' % line, encoding='utf-8')
            portrait.add_resolutions(addon)
            phone = addon.read_bytes()
            (Path(folder) / 'tablet').mkdir()
            (Path(folder) / 'tablet/Home.xml').write_text('<window/>')
            self.assertFalse(portrait.add_resolutions(addon))                       # a phone: the same bytes with the folder there
            before, portrait.TURNED = portrait.TURNED, (1920, 1302)
            try:
                self.assertTrue(portrait.add_resolutions(addon))
                self.assertEqual(addon.read_text(encoding='utf-8').count('folder="tablet" width="1920" height="1302"'), 1)
                self.assertFalse(portrait.add_resolutions(addon))
                (Path(folder) / 'tablet/Home.xml').unlink()
                self.assertTrue(portrait.add_resolutions(addon))
                self.assertEqual(addon.read_bytes(), phone)
            finally:
                portrait.TURNED = before


if __name__ == '__main__':
    unittest.main()

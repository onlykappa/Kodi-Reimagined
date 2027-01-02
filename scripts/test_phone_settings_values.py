#!/usr/bin/env python3
"""Reimagined settings on the phone (board mobile-11): Streaming, Library status and Check for updates carry a value on the right. The library number is read from the
profile's own index, and the version is the name GitHub gave the installed build, remembered from the last check. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
import library_index                 # noqa: E402
import reimagined_settings as rs     # noqa: E402
import settings_page                 # noqa: E402
import updates                       # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Kodi:
    """Just enough of Kodi's modules: one Home window, a profile folder and a skin switch."""

    def __init__(self, root, auto):
        self.home, self.root = {}, Path(root)
        home = types.SimpleNamespace(setProperty=self.home.__setitem__)

        class Dialog:
            def __init__(self, *_):
                self.shown = {}

            def setProperty(self, key, value):
                self.shown[key] = value

            def setFocusId(self, ident):
                self.ident = ident

            def getFocusId(self):
                return self.ident

            def close(self):
                pass

            def doModal(self):
                self.onInit()
                end = time.time() + 5
                while self.state == 'checking' and time.time() < end:
                    time.sleep(.01)

        self.xbmc = types.SimpleNamespace(getCondVisibility=lambda rule: auto and rule == 'Skin.HasSetting(Stream.AutoQuality)', sleep=lambda ms: None,
                                          log=lambda *a: None, LOGWARNING=2, executebuiltin=lambda *a: None)
        self.xbmcgui = types.SimpleNamespace(Window=lambda ident: home, WindowXMLDialog=Dialog)
        self.xbmcvfs = types.SimpleNamespace(translatePath=lambda path: str(self.root / path.replace('special://profile/', '')) + os.sep)
        self.addon = types.SimpleNamespace(getAddonInfo=lambda key: str(self.root / 'app'), getSettingString=lambda key: '')
        self.xbmcaddon = types.SimpleNamespace(Addon=lambda *a: self.addon)

    def modules(self):
        return {name: getattr(self, name) for name in ('xbmc', 'xbmcgui', 'xbmcvfs', 'xbmcaddon')}


class Values(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / 'addon_data/service.kodi.ios.bootstrap'
        self.folder.mkdir(parents=True)
        (self.root / 'app').mkdir()
        (self.root / 'app/build.json').write_text('{"build": 1400}')

    def refresh(self, auto=False):
        kodi = Kodi(self.root, auto)
        page = load('reimagined_values_t', BOOT / 'reimagined_values.py')
        page.os = types.SimpleNamespace(name='posix', path=os.path)
        page.drive_count = lambda: 0
        route = types.SimpleNamespace(drive_signed=lambda: False, premiumize_signed=lambda p: False, pc_available=lambda: True, per_type=lambda p: False,
                                      current=lambda *a: 'pc', label=lambda key: 'This iPhone')
        choose = types.SimpleNamespace(Ops=lambda *a: types.SimpleNamespace(signed=lambda: {}))
        with mock.patch.dict(sys.modules, dict(kodi.modules(), download_route=route, debrid_choose_page=choose)):
            page.refresh(str(self.folder) + os.sep)
        return kodi.home

    def test_the_library_number_comes_from_the_profiles_index(self):
        target = Path(library_index.path(str(self.root)))
        self.assertEqual(target.parent, self.folder)
        videos = [{'state': library_index.READY, 'scope': []} for _ in range(3)] + [{'state': library_index.CANCELLED, 'scope': []}]
        target.write_text(json.dumps({'videos': videos}))
        self.assertEqual(self.refresh()['KodiIOS.Rv.library_status'], '3 ready')

    def test_an_empty_library_says_nothing(self):
        self.assertEqual(self.refresh()['KodiIOS.Rv.library_status'], '')

    def test_streaming_says_who_picks(self):
        self.assertEqual(self.refresh(True)['KodiIOS.Rv.streaming'], 'Best fit')
        self.assertEqual(self.refresh(False)['KodiIOS.Rv.streaming'], 'You choose')

    def test_the_version_is_the_build_until_a_check_has_named_it(self):
        self.assertEqual(self.refresh()['KodiIOS.Rv.updates'], 'Build 1400')
        updates.remember_name(self.folder, '1400', 'Version 1.5')
        self.assertEqual(self.refresh()['KodiIOS.Rv.updates'], 'Version 1.5')
        (self.root / 'app/build.json').write_text('{"build": 1401}')      # an update was installed: the old name is not kept for it
        self.assertEqual(self.refresh()['KodiIOS.Rv.updates'], 'Build 1401')
        (self.root / 'app/build.json').unlink()
        self.assertEqual(self.refresh()['KodiIOS.Rv.updates'], '')

    def test_the_update_page_remembers_the_name_and_shows_it_at_once(self):
        kodi = Kodi(self.root, False)
        found = [{'tag_name': 'build-1400', 'name': 'Kodi Reimagined: Version 1.5', 'assets': []}]
        updates.show_page(kodi.xbmc, kodi.xbmcgui, kodi.addon, 1400, lambda url: json.dumps(found).encode(), self.root / 'files', str(self.folder) + os.sep)
        self.assertEqual(kodi.home, {'KodiIOS.Rv.updates': 'Version 1.5'})
        self.assertEqual(updates.known_name(self.folder, '1400'), 'Version 1.5')

    def test_a_release_without_a_version_name_is_not_remembered(self):
        kodi = Kodi(self.root, False)
        updates.show_page(kodi.xbmc, kodi.xbmcgui, kodi.addon, 1400, lambda url: b'[{"tag_name": "build-9", "name": "Old", "assets": []}]', self.root, str(self.folder))
        self.assertEqual((kodi.home, (self.folder / updates.NAME_FILE).exists()), ({}, False))


class Rows(unittest.TestCase):
    def test_the_three_rows_show_their_value(self):
        shown = {row[1]: row[5] for _, items in settings_page.reimagined_groups() for row in settings_page.reimagined_rows_of(items)}
        for key in rs.PHONE_VALUE_KEYS:
            self.assertEqual(shown[rs.label(key)], '$INFO[Window(Home).Property(KodiIOS.Rv.%s)]' % key)
        self.assertEqual({key.rsplit('.', 1)[1] for key in rs.phone_values(True, 1, 'x')}, set(rs.PHONE_VALUE_KEYS))

    def test_name_line_and_value_never_touch_in_any_language(self):
        import notifications_skin
        import phone_words
        import portrait
        import reimagined_words as words
        sizes = {f[0]: (f[2], 'Bold' in f[1]) for f in portrait.FONTS}
        wide = lambda text, font: notifications_skin.text_width(text, *sizes[font])
        room = portrait.WIDTH - 2 * portrait.SIDE - settings_page.TEXT_X - settings_page.PAD - 34 - 20      # from the name to where the value ends
        services = ['\u25cf ' + name for name in ('AllDebrid', 'TorBox', 'Real-Debrid', 'Premiumize')]
        cut = {}
        with tempfile.TemporaryDirectory() as folder:
            phone_words.install(folder)
            for path in Path(folder).glob('resources/language/*/strings.po'):
                said = {english: translated or english for _, ctx, english, translated in words.entries(path) if not ctx}
                none = said['Not signed in']
                values = {'debrid': services + [none, said['None in use']], 'streaming': [said['Best fit'], said['You choose']], 'p2p': [said['Coming soon']],
                          'upscale': [said['Coming soon']], 'library_status': [said['%d ready'] % 999], 'where': [said['This iPhone'], 'Google Drive', said['Per type']],
                          'drive': [none, said['1 account'], said['%d accounts'] % 12], 'premiumize': [none, said['Signed in'], '612.4 GB used'],
                          'notifications': [''], 'updates': [said['Build %d'] % 1400, 'Version 1.5'], 'preintegrated': ['99']}
                for _, keys in rs.rows('phone'):
                    for key in keys:
                        name, line = said[rs.ITEMS[key][0]], said[rs.PHONE_LINES.get(key, rs.ITEMS[key][1])]
                        widest = max(values.get(key, ['']), key=lambda v: wide(v, 'p_body'))
                        value = wide(widest, 'p_body')
                        self.assertLessEqual(value, settings_page.VALUE_ROOM, (path.parent.name, widest))
                        words_wide = max(wide(name, 'p_body'), wide(line, 'p_cap'))
                        if words_wide + (value + 12 if value else 0) > room:
                            cut[path.parent.name[-5:], key] = (round(words_wide), widest, round(value), room)
        self.assertEqual(cut, {})

    def test_the_pc_rows_keep_only_their_chevron(self):
        self.assertFalse(set(rs.PHONE_VALUE_KEYS) & set(rs.VALUE_LABEL))

    def test_the_switch_on_the_phone_updates_the_row(self):
        import p2p_switch
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            phone = load('settings_page_phone', BOOT / 'resources/lib/settings_page.py')
        switch = [s for s in phone.switches(phone.STREAM) if s['setting'] == 'Stream.AutoQuality'][0]
        self.assertEqual(switch['then'], 'RunScript(service.kodi.ios.bootstrap,reimagined_values)')
        self.assertNotIn('Downloads (testing)', [group[0] for group in phone.STREAM])


if __name__ == '__main__':
    unittest.main()

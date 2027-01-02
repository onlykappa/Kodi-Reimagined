#!/usr/bin/env python3
"""Version 1.5: the phone app drops the add-ons Windows dropped, from the build and once from a phone that has them."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.LIB)]
import p2p_switch           # noqa: E402
import provider_addons      # noqa: E402
import retired_addons       # noqa: E402


def addon(root, name, needs=()):
    (root / name).mkdir(parents=True)
    (root / name / 'addon.xml').write_text('<addon id="%s"><requires>%s</requires></addon>' % (name, ''.join('<import addon="%s"/>' % n for n in needs)))


class Dropped(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addons = self.root / 'addons'
        self.addons.mkdir()

    def test_the_phone_drops_all_windows_drops(self):
        self.assertTrue(set(provider_addons.WINDOWS_DROPPED) <= set(provider_addons.PHONE_DROPPED))
        self.assertEqual(set(retired_addons.PHONE_DROPPED), set(provider_addons.PHONE_DROPPED))
        lock = provider_addons.phone_lock()
        self.assertFalse(set(provider_addons.PHONE_DROPPED) & {p['id'] for p in lock['packages']})

    def test_the_build_takes_them_and_their_manifest_lines_out(self):
        addon(self.addons, 'script.embuary.info')
        addon(self.addons, 'skin.arctic.zephyr.mod', ['script.embuary.info'])
        addon(self.addons, 'script.module.requests')
        system = self.root / 'addon-manifest.xml'
        system.write_text('<addons><addon optional="true">script.embuary.info</addon><addon>script.module.requests</addon></addons>')
        self.assertEqual(provider_addons.drop_from_app(self.addons, system), ['script.embuary.info', 'skin.arctic.zephyr.mod'])
        self.assertEqual([p.name for p in self.addons.iterdir()], ['script.module.requests'])
        self.assertNotIn('embuary', system.read_text())

    def test_the_build_stops_when_an_addon_that_stays_needs_one(self):
        addon(self.addons, 'script.module.routing')
        addon(self.addons, 'plugin.video.stays', ['script.module.routing'])
        self.assertRaises(ValueError, provider_addons.drop_from_app, self.addons)
        self.assertTrue((self.addons / 'script.module.routing').is_dir())

    def test_a_phone_loses_them_once_and_keeps_settings_and_what_is_needed(self):
        addon(self.addons, 'plugin.video.pov', ['script.module.magneto'])
        addon(self.addons, 'script.module.magneto')
        addon(self.addons, 'script.module.routing')
        addon(self.addons, 'plugin.video.mine', ['script.module.routing'])
        saved = self.root / 'data/plugin.video.pov'
        saved.mkdir(parents=True)
        calls = []
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            args = (lambda m, p: calls.append(p['addonid']), self.root / 'state', lambda t: None, self.addons)
            self.assertEqual(retired_addons.remove_dropped_once(*args), 'removed')
            self.assertEqual(retired_addons.remove_dropped_once(*args), 'already done')
        self.assertEqual(sorted(p.name for p in self.addons.iterdir()), ['plugin.video.mine', 'script.module.routing'])
        self.assertEqual(sorted(calls), ['plugin.video.pov', 'script.module.magneto'])
        self.assertTrue(saved.is_dir())

    def test_the_skin_that_is_on_is_left_first_and_kept_when_that_fails(self):
        addon(self.addons, 'skin.arctic.zephyr.mod', ['script.embuary.info'])
        addon(self.addons, 'script.embuary.info')
        rpc = lambda method, params: {'value': 'skin.arctic.zephyr.mod'} if method == 'Settings.GetSettingValue' else None
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            args = (rpc, self.root / 'state', lambda t: None, self.addons)
            self.assertEqual(retired_addons.remove_dropped_once(*args), 'waiting')
            self.assertEqual(len(list(self.addons.iterdir())), 2)
            self.assertEqual(retired_addons.remove_dropped_once(*args, leave_skin=lambda: True), 'removed')
        self.assertEqual(list(self.addons.iterdir()), [])

    def test_an_unreadable_skin_setting_deletes_nothing(self):
        addon(self.addons, 'skin.arctic.zephyr.mod')
        addon(self.addons, 'plugin.video.pov')

        def broken(method, params):
            raise RuntimeError('not ready')
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            for rpc in (broken, lambda method, params: {}):
                self.assertEqual(retired_addons.remove_dropped_once(rpc, self.root / 'state', lambda t: None, self.addons, leave_skin=lambda: True), 'waiting')
                self.assertEqual(len(list(self.addons.iterdir())), 2)

    def test_windows_is_left_to_its_installer(self):
        addon(self.addons, 'plugin.video.pov')
        with mock.patch.object(p2p_switch, 'windows', lambda: True):
            self.assertEqual(retired_addons.remove_dropped_once(None, self.root / 'state', None, self.addons), 'skipped')
        self.assertTrue((self.addons / 'plugin.video.pov').is_dir())


class OldSources(unittest.TestCase):
    def test_the_three_old_sources_are_not_packed(self):
        import build_customized_ipa
        self.assertEqual(set(build_customized_ipa.PHONE_LEFT_OUT), set(retired_addons.PHONE_REPOS))
        self.assertIn('apps if a.stem not in PHONE_LEFT_OUT', (ROOT / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8'))

    def test_an_older_phone_loses_them_once_even_after_the_earlier_clean_ups(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            addons, folder = root / 'addons', root / 'folder'
            folder.mkdir()
            for marker in (retired_addons.REMOVED_MARKER, retired_addons.DROPPED_MARKER):
                (folder / marker).write_text('done')
            for name in retired_addons.PHONE_REPOS + ('script.module.jurialmunkey', 'skin.arctic.fuse.3', 'plugin.video.themoviedb.helper'):
                addon(addons, name)
            with mock.patch.object(p2p_switch, 'windows', lambda: False):
                run = lambda: retired_addons.remove_repos_once(lambda *a: {}, folder, lambda text: None, addons, root / 'data')
                self.assertEqual(run(), 'removed')
                self.assertEqual(run(), 'already done')
            self.assertEqual(sorted(p.name for p in addons.iterdir()), ['plugin.video.themoviedb.helper', 'script.module.jurialmunkey', 'skin.arctic.fuse.3'])


if __name__ == '__main__':
    unittest.main()

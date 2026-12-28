"""The app's debrid sign-ins reach the built-in add-ons while they run (addon_signin.py), and the build puts the lines in (addon_signins.py).

Pretend add-ons, a pretend Kodi and pretend accounts only; no add-on is run in Kodi, nothing is asked over the internet."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
LIB = str(ROOT / 'migration/bundled-bootstrap/resources/lib')
sys.path.append(str(BOOT))
sys.path.append(str(ROOT / 'scripts'))
import addon_signin                                                    # noqa: E402
import addon_signins                                                   # noqa: E402

KEYS = {'alldebrid': 'ad-access-000111', 'torbox': 'tb-access-000222', 'realdebrid': 'rd-access-000333', 'premiumize': 'pm-access-000444'}


def fake_xbmc():
    xbmc = types.ModuleType('xbmc')
    xbmc.LOGINFO, xbmc.lines = 1, []
    xbmc.log = lambda msg, level=0: xbmc.lines.append(msg)
    return xbmc


def settings_module(saved):
    """A settings file of an add-on: each reader answers what the add-on itself has."""
    def read(setting_id, default_value=None):
        return saved.get(setting_id, default_value)
    module = types.ModuleType('pretend_settings')
    for name in ('get_hot_setting', 'get_setting', 'get_setting_fresh', 'getSetting'):
        setattr(module, name, read)
    module.getBool = lambda key: saved.get(key) == 'true'
    return module


class Running(unittest.TestCase):
    def start(self, addon, saved=None, keys=None, own=None):
        saved, xbmc = dict(saved or {}), fake_xbmc()
        module = settings_module(saved)
        asked = []

        def app():
            asked.append(1)
            return dict(KEYS if keys is None else keys)

        with patch.dict(sys.modules, {'xbmc': xbmc}):
            addon_signin.install(addon, keys=app, own=own or (lambda a, s: saved.get(s, '')), load=lambda name: module)
        return module, xbmc, saved, asked

    def test_each_add_on_is_answered_in_its_own_words(self):
        for addon, spec in addon_signin.ADDONS.items():
            module = self.start(addon)[0]
            for name, on in spec['readers'].items():
                read = getattr(module, name)
                for service, settings in spec['keys'].items():
                    if name != 'getBool':
                        self.assertEqual(read(settings[0]), KEYS[service], (addon, name, service))
                    for switch in settings[1:]:
                        self.assertEqual(read(switch), on, (addon, name, switch))

    def test_menus_that_ask_for_no_account_never_look_at_ours(self):
        module, _, _, asked = self.start('plugin.video.prism', {'general.language': 'en'})
        self.assertEqual(module.get_hot_setting('general.language'), 'en')
        self.assertEqual(module.get_hot_setting('nothing.here', 'x'), 'x')
        self.assertEqual(asked, [])

    def test_an_account_the_person_set_in_the_add_on_is_left_alone_switch_and_all(self):
        module = self.start('plugin.video.prism', {'alldebrid.apikey': 'their-own', 'alldebrid.enabled': 'false'})[0]
        self.assertEqual(module.get_hot_setting('alldebrid.apikey'), 'their-own')
        self.assertEqual(module.get_hot_setting('alldebrid.enabled'), 'false')
        self.assertEqual(module.get_hot_setting('tb.token'), KEYS['torbox'])

    def test_pov_starts_with_its_switches_on_so_one_turned_off_stays_off(self):
        module = self.start('plugin.video.pov', {'ad.enabled': 'false'})[0]
        self.assertEqual(module.get_setting('ad.enabled'), 'false')

    def test_a_service_the_app_is_not_signed_in_to_is_as_before(self):
        module = self.start('plugin.video.pov', keys={'torbox': KEYS['torbox']})[0]
        self.assertIsNone(module.get_setting('ad.token'))
        self.assertIsNone(module.get_setting('ad.enabled'))
        self.assertEqual(module.get_setting('tb.token'), KEYS['torbox'])

    def test_a_second_page_in_the_same_python_asks_the_app_again_and_wraps_once(self):
        saved, keys = {}, {'alldebrid': KEYS['alldebrid']}
        xbmc, module = fake_xbmc(), settings_module(saved)
        with patch.dict(sys.modules, {'xbmc': xbmc}):
            addon_signin.install('plugin.video.pov', keys=lambda: dict(keys), own=lambda a, s: '', load=lambda name: module)
            held, log = module.get_setting, xbmc.log
            self.assertEqual(held('ad.token'), KEYS['alldebrid'])
            keys.clear()                                               # signed out in the app
            addon_signin.install('plugin.video.pov', keys=lambda: dict(keys), own=lambda a, s: '', load=lambda name: module)
        self.assertIs(module.get_setting, held)
        self.assertIs(xbmc.log, log)
        self.assertIsNone(held('ad.token'))

    def test_a_handed_key_is_blanked_out_of_the_add_ons_log_lines(self):
        module, xbmc, _, _ = self.start('plugin.video.pov')
        module.get_setting('tb.token')
        xbmc.log('GET https://api.torbox.app/v1/api/torrents/requestdl?token=%s&torrent_id=1' % KEYS['torbox'], 1)
        xbmc.log(msg='failed for %s' % KEYS['torbox'])
        self.assertNotIn(KEYS['torbox'], '\n'.join(xbmc.lines))
        self.assertIn('token=***&torrent_id=1', xbmc.lines[0])

    def test_prism_gives_other_sites_no_key_of_ours(self):
        where, sent = addon_signin.ADDONS['plugin.video.prism']['elsewhere'], []
        cache = types.ModuleType(where[0])
        cache.torrentio_check_cache = lambda imdb, season, episode, service='rd', debrid_key=None: sent.append(debrid_key)
        cache.aio_check_cache = lambda imdb, season, episode, service='ad', api_key=None: sent.append(api_key)
        cache.comet_check_cache = lambda imdb, season, episode, api_key=None, service='ad': sent.append(api_key)
        module = self.start('plugin.video.prism')[0]
        with patch.dict(sys.modules, {where[0]: cache}):
            key = module.get_hot_setting('rd.auth')
            cache.torrentio_check_cache('tt1', None, None, 'rd', key)
            cache.aio_check_cache('tt1', None, None, service='rd', api_key=key)
            module.get_hot_setting('alldebrid.apikey')
            cache.comet_check_cache('tt1', None, None, KEYS['alldebrid'], 'ad')
            cache.comet_check_cache('tt1', None, None, 'their-own', 'ad')
        self.assertEqual(sent, [None, None, None, 'their-own'])

    def test_something_going_wrong_leaves_the_add_on_as_it_was(self):
        def broken():
            raise OSError('no profile')
        xbmc, module = fake_xbmc(), settings_module({})
        with patch.dict(sys.modules, {'xbmc': xbmc}):
            addon_signin.install('plugin.video.pov', keys=broken, own=lambda a, s: '', load=lambda name: module)
            self.assertIsNone(module.get_setting('ad.token'))
        self.assertNotIn('no profile', '\n'.join(xbmc.lines))


class OurAccounts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = temp.name
        self.added = set(sys.modules)
        sys.path.insert(0, LIB)
        self.addCleanup(self.forget)
        import debrid_choice
        import debrid_token
        import more_stream
        import more_token
        import torbox_token
        self.choice, self.debrid, self.stream, self.more, self.torbox = debrid_choice, debrid_token, more_stream, more_token, torbox_token

    def forget(self):
        with patch.object(sys, 'path', sys.path):
            sys.path.remove(LIB)
        for name in set(sys.modules) - self.added:
            if str(getattr(sys.modules.get(name), '__file__', None) or '').startswith(LIB):
                del sys.modules[name]

    def handed(self):
        return addon_signin.handed(LIB, self.profile)

    def test_only_the_access_key_of_a_signed_in_service_is_handed(self):
        self.more.save('realdebrid', {'access': 'rd-now-123456', 'refresh': 'rd-refresh-SECRET', 'client_id': 'id', 'client_secret': 'rd-client-SECRET', 'expires_at': 4000000000}, self.profile)
        with patch.object(self.choice, 'read', lambda profile=None: 'realdebrid'):
            found = self.handed()
        self.assertEqual(found, {'realdebrid': 'rd-now-123456'})
        self.assertNotIn('SECRET', json.dumps(found))

    def test_an_old_real_debrid_key_is_renewed_by_the_app_first(self):
        self.more.save('realdebrid', {'access': 'rd-old-123456', 'refresh': 'r', 'client_id': 'i', 'client_secret': 's', 'expires_at': 1}, self.profile)

        def renew(client):
            client.record = dict(client.record, access='rd-new-123456')

        with patch.object(self.stream.RealDebrid, 'refresh', renew), patch.object(self.choice, 'read', lambda profile=None: 'realdebrid'):
            self.assertEqual(self.handed(), {'realdebrid': 'rd-new-123456'})

    def test_a_renewal_that_fails_hands_over_nothing_for_that_service(self):
        self.more.save('realdebrid', {'access': 'rd-old-123456', 'expires_at': 1}, self.profile)      # nothing to renew it with
        with patch.dict(sys.modules, {'xbmc': fake_xbmc()}), patch.object(self.choice, 'read', lambda profile=None: 'realdebrid'):
            self.assertEqual(self.handed(), {})

    def test_the_accounts_page_switches_apply(self):
        self.debrid.save_own('ad-now-123456', self.profile)
        self.torbox.save_own('tb-now-123456', self.profile)
        self.assertEqual(self.handed(), {'alldebrid': 'ad-now-123456'})
        self.choice.write('torbox', self.profile)
        self.assertEqual(self.handed(), {'torbox': 'tb-now-123456'})
        self.choice.write('off', self.profile)
        self.assertEqual(self.handed(), {})

    def test_a_typed_premiumize_api_key_is_not_handed_a_sign_in_is(self):
        with patch.object(self.choice, 'read', lambda profile=None: 'premiumize'):
            self.more.save('premiumize', {'access': 'pm-api-key-1234', 'method': 'apikey'}, self.profile)
            self.assertEqual(self.handed(), {})
            self.more.save('premiumize', {'access': 'pm-signin-1234'}, self.profile)
            self.assertEqual(self.handed(), {'premiumize': 'pm-signin-1234'})

    def test_it_leaves_none_of_our_modules_behind(self):
        self.forget()
        sys.path.insert(0, LIB)                                        # for the clean-up that follows
        before = set(sys.modules)
        addon_signin.handed(LIB, self.profile)
        left = [n for n in set(sys.modules) - before if str(getattr(sys.modules[n], '__file__', None) or '').startswith(LIB)]
        self.assertEqual(left, [])


class Build(unittest.TestCase):
    def folder(self, temp, ident, gone=''):
        spec, root = addon_signin.ADDONS[ident], Path(temp) / ident
        base = root / Path(spec['program']).parent
        modules = [(spec['module'], spec['readers'])] + ([spec['elsewhere']] if 'elsewhere' in spec else [])
        for name, functions in modules:
            where = base / (name.replace('.', '/') + '.py')
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_text(''.join('def %s(*a):\n    pass\n' % f for f in functions if f != gone), encoding='utf-8')
        program = root / spec['program']
        program.parent.mkdir(parents=True, exist_ok=True)
        program.write_bytes(b'"""Theirs."""\r\nfrom __future__ import annotations\r\nimport sys\r\n')
        return program

    def test_every_add_on_and_the_copy_it_travels_as_get_the_lines_once(self):
        with tempfile.TemporaryDirectory() as temp:
            addons, payload = Path(temp) / 'addons', Path(temp) / 'payload'
            programs = [self.folder(addons, ident) for ident in addon_signin.ADDONS]
            programs.append(self.folder(payload, 'plugin.video.pov'))
            self.assertEqual(len(addon_signins.run(addons, payload)), len(addon_signin.ADDONS) + 1)
            first = [p.read_bytes() for p in programs]
            addon_signins.run(addons, payload)
            self.assertEqual([p.read_bytes() for p in programs], first)
            for data in first:
                self.assertEqual(data.count(addon_signins.BEGIN), 1)
                self.assertLess(data.index(b'__future__'), data.index(addon_signins.BEGIN))
                self.assertLess(data.index(addon_signins.END), data.index(b'\r\nimport sys'))
                compile(data, 'addon', 'exec')

    def test_the_lines_run_our_file_and_never_stop_the_add_on(self):
        ran = []
        code = b'\n'.join(addon_signins.block('plugin.video.pov')[1:-1])
        xbmcaddon, xbmcvfs, runpy = types.ModuleType('xbmcaddon'), types.ModuleType('xbmcvfs'), types.ModuleType('runpy')
        xbmcaddon.Addon = lambda ident: types.SimpleNamespace(getAddonInfo=lambda key: 'C:/app')
        xbmcvfs.translatePath = lambda path: path
        runpy.run_path = lambda path: {'install': lambda ident: ran.append((os.path.basename(path), ident))}
        with patch.dict(sys.modules, {'xbmcaddon': xbmcaddon, 'xbmcvfs': xbmcvfs, 'runpy': runpy}):
            exec(compile(code, 'block', 'exec'), {})
            runpy.run_path = lambda path: (_ for _ in ()).throw(RuntimeError('broken'))
            exec(compile(code, 'block', 'exec'), {})
        self.assertEqual(ran, [('addon_signin.py', 'plugin.video.pov')])

    def test_a_version_that_lost_a_function_stops_the_build(self):
        with tempfile.TemporaryDirectory() as temp:
            for ident in addon_signin.ADDONS:
                self.folder(temp, ident, gone='comet_check_cache')
            with self.assertRaises(ValueError) as caught:
                addon_signins.run(temp)
            self.assertIn('comet_check_cache', str(caught.exception))

    def test_a_newer_version_that_updates_itself_gets_the_lines_even_when_its_program_changed(self):
        pack = addon_signins.module('addon_fixpack')
        manifest = b'<addon id="x" version="1.0"/>'
        program = b'"""Theirs."""\nimport sys\nimport xbmcvfs\n\nxbmcvfs.translatePath("special://temp")\n'
        changed = addon_signins.module('vpn_remind').with_block(program, 'x', addon_signins.block('x'), addon_signins.BEGIN, addon_signins.END)
        made = pack.make({'addon.xml': manifest, 'x.py': program}, {'addon.xml': manifest, 'x.py': changed})
        self.assertEqual(made['files']['x.py']['uses'], [])
        newer = pack.fit(made, {'addon.xml': manifest.replace(b'1.0', b'2.0'), 'x.py': b'"""Theirs."""\nimport sys\nimport os\n'})
        self.assertIn(addon_signins.BEGIN, newer['x.py'])

    def test_the_build_does_it(self):
        self.assertIn('addon_signins.run(addons,boot / \'payload\')', (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8'))


class Retired(unittest.TestCase):
    def test_windows_pack_without_retired_addons_needs_no_signin_injection(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(addon_signins.run(folder), [])


if __name__ == '__main__':
    unittest.main()

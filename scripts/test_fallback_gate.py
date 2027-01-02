"""The sooti.info fallback (stremio_source.py) runs only with NO debrid service signed in AND P2P off (Sir, 2026-12-25), and only after our own sources found nothing. All
services switched off on the Accounts page counts as signed out, as for the free route. Anything that cannot be read means not asked. Our own sources keep running where they ran before.
Kodi is a stand-in that maps special:// to a temporary folder, so the real switch and key files are read from the folders the app uses. Made-up answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import archive_sources  # noqa: E402
import debrid_choice  # noqa: E402
import debrid_token  # noqa: E402
import free_http  # noqa: E402
import hosted_sources as hs  # noqa: E402
import more_token  # noqa: E402
import own_play  # noqa: E402
import stremio_source as ss  # noqa: E402

MOVIE = {'media_type': 'movie', 'title': 'Old Film', 'year': 1968, 'imdb': 'tt0063350'}
NATIVE = {'url': 'https://files.example/native.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '1080p', 'name': 'n', 'site': 'archive', 'subtitles': []}


class Kodi(unittest.TestCase):
    """A Kodi profile in a temporary folder; the own sources and the fallback's requests are recorded in order."""
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        vfs = types.ModuleType('xbmcvfs')
        vfs.translatePath = lambda special: os.path.join(self.root, *[part for part in special.replace('special://profile', 'userdata').split('/') if part])
        self.data = vfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        os.makedirs(self.data)
        self.events, self.native = [], None
        patches = [mock.patch.dict(sys.modules, {'xbmcvfs': vfs}),
                   mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: self.events.append('4khdhub')),
                   mock.patch.object(archive_sources, 'scan', lambda *a, **k: self.events.append('archive') or self.native),
                   mock.patch.object(hs, 'default_fetch', self.fetch)]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        for store in (ss._rest, ss._budgets, hs._rest, hs._file_waits):
            store.clear()
        hs.forget_memory()
        debrid_token._CACHE.update({'at': -1e9, 'value': None})

    def fetch(self, url, headers=None, byte_range=None, timeout=None):
        self.events.append('sooti' if url.startswith(ss.CANDIDATE[0]) else 'other')
        return {'status': 200, 'headers': {}, 'body': '{"streams": []}', 'final': url, 'error': ''}

    # ---- the person's choices, saved the way the app saves them ----
    def p2p(self, text):
        import p2p_switch
        on = mock.patch.object(p2p_switch, 'windows', lambda: True)      # P2P is the PC's: a phone never reads this file as on (test_phone_no_p2p.py)
        on.start()
        self.addCleanup(on.stop)
        with open(os.path.join(self.data, 'p2p_use.json'), 'w', encoding='utf-8') as handle:
            handle.write(text)

    def key(self, name, text):
        with open(os.path.join(self.data, name), 'w', encoding='utf-8') as handle:
            handle.write(text)

    # ---- the ways a scan starts ----
    def run_scan(self, **kw):
        scan = hs.start(MOVIE, log=lambda text: None, **kw)
        self.assertIsNotNone(scan, 'our own sources run')
        scan.wait(10)
        return self.events

    def through_play(self):
        scan = own_play.start_hosted({'pool': [], 'log': lambda text: None}, MOVIE)
        self.assertIsNotNone(scan, 'our own sources run')
        scan.wait(10)
        return self.events


class Gate(Kodi):
    # 'other' is 111477: first on Windows, and with P2P on too (its own rule).
    def own_then(self, asked, *after):
        """The two own sites start together, so either may be first; both are asked once, and exactly `after` follows them, in that order."""
        self.assertEqual(sorted(asked[:2]), ['4khdhub', 'archive'])
        self.assertEqual(asked[2:], list(after))

    def test_nothing_signed_in_and_p2p_off_asks_once_after_both_own_sources(self):
        self.own_then(self.run_scan(), *(['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']))

    def test_the_same_through_the_play_route(self):
        self.own_then(self.through_play(), *(['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']))

    def test_p2p_on_asks_the_web_sources_too(self):
        self.p2p('{"on": true}')
        self.own_then(self.run_scan(), *(['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']))      # Sootio's web files only, never a torrent (T4)

    def test_p2p_on_asks_them_through_the_play_route_too(self):
        self.p2p('{"on": true}')
        self.own_then(self.through_play(), *(['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']))

    def test_p2p_unreadable_never_asks(self):
        self.p2p('not json')
        self.assertIsNone(hs.start(MOVIE, log=lambda text: None))      # the whole pathway is closed, as before
        self.assertEqual(ss.scan(MOVIE, fetch=self.fetch), [])
        self.assertEqual(self.events, [])

    def test_a_signed_in_service_never_asks(self):
        debrid_token.save_own('made-up-key', self.data)
        self.assertIsNone(hs.start(MOVIE, log=lambda text: None))
        self.assertEqual(ss.scan(MOVIE, fetch=self.fetch), [])
        self.assertEqual(self.events, [])

    def test_signed_in_but_switched_off_asks_as_signed_out(self):
        for name, text in (('alldebrid.token', 'made-up-key'), ('torbox.token', 'made-up-key'), ('realdebrid.token', '{"access": "x"}'), ('premiumize.token', '{"access": "x"}')):
            with self.subTest(name):
                self.events[:] = []
                self.key(name, text)
                self.assertTrue(debrid_choice.write(debrid_choice.OFF, self.data))
                debrid_token._CACHE.update({'at': -1e9, 'value': None})
                self.own_then(self.through_play(), *(['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']))
                os.unlink(os.path.join(self.data, name))

    def switch(self, value):
        with open(os.path.join(self.data, debrid_choice.NAME), 'wb') as handle:
            handle.write(value)

    def test_two_services_the_switch_decides(self):
        self.key('alldebrid.token', 'made-up-key')
        self.key('torbox.token', 'made-up-key')
        for value, state in ((b'off', free_http.OK), (b'debrid', free_http.EXCLUDED), (b'torbox', free_http.EXCLUDED), (b'realdebrid', free_http.EXCLUDED),
                             (b'', free_http.EXCLUDED), (b'no such word', free_http.EXCLUDED), (b'\xff\xfe', free_http.UNKNOWN)):
            with self.subTest(value):
                self.switch(value)
                self.assertEqual(free_http.fallback_check()[0], state)
                self.events[:] = []
                ss.scan(MOVIE, fetch=self.fetch)
                self.assertEqual(self.events, ['sooti', 'other'] if state == free_http.OK else [])
        os.unlink(os.path.join(self.data, debrid_choice.NAME))
        self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)      # no choice saved: a service is on
        os.mkdir(os.path.join(self.data, debrid_choice.NAME))                    # a switch that cannot be opened
        self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)

    def test_switched_off_a_damaged_key_or_p2p_still_closes_it(self):
        self.key('torbox.token', 'made-up-key')
        self.switch(b'off')
        self.key('realdebrid.token', '{broken')
        self.assertEqual(free_http.fallback_check()[0], free_http.UNKNOWN)
        os.unlink(os.path.join(self.data, 'realdebrid.token'))
        self.assertEqual(free_http.fallback_check()[0], free_http.OK)
        self.p2p('{"on": true}')
        self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)

    def test_no_key_goes_to_the_outside_servers(self):
        self.key('alldebrid.token', 'made-up-key')
        self.switch(b'off')
        sent = []

        def fetch(url, headers=None, byte_range=None, timeout=None):
            sent.append(url + str(headers))
            return self.fetch(url)
        ss.scan(MOVIE, fetch=fetch)
        self.assertTrue(sent)
        self.assertNotIn('made-up-key', ' '.join(sent))

    # After a debrid service that had nothing (Sir's rule: every system uses all of its own sources; until 2026-12-31 the late scan asked our own two sites only).
    LATE = ['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']

    def test_the_late_scan_asks_the_two_as_well(self):
        self.key('alldebrid.token', 'made-up-key')
        scan = own_play.start_late({'windows': True, 'log': lambda text: None}, MOVIE, {}, [types.SimpleNamespace(name='debrid')])
        self.assertIsNotNone(scan)
        scan.wait(10)
        self.own_then(self.events, *self.LATE)

    def test_the_late_scan_asks_them_with_p2p_on_and_with_no_key_on_disk(self):
        self.p2p('{"on": true}')
        self.own_then(self.run_scan(after_debrid=True), *self.LATE)

    def test_the_late_scan_with_p2p_unreadable_never_starts(self):
        self.p2p('not json')
        self.assertIsNone(hs.start(MOVIE, log=lambda text: None, after_debrid=True))
        self.assertEqual(self.events, [])

    def test_no_key_goes_along_on_the_late_scan_and_no_third_server_is_asked(self):
        self.key('alldebrid.token', 'made-up-key')
        sent, real = [], self.fetch

        def fetch(url, headers=None, byte_range=None, timeout=None):
            sent.append(url + str(headers))
            return real(url)
        plan = ss.windows_endpoints(None) if os.name == 'nt' else ss.configured_endpoints(None)
        third = ('https://third.example/manifest.json', {}, {})
        ss.scan(MOVIE, endpoints=list(plan) + [third], fetch=fetch, after_debrid=True)
        self.assertTrue(sent)
        self.assertNotIn('made-up-key', ' '.join(sent))
        self.assertNotIn('third.example', ' '.join(sent))

    def test_the_late_scan_still_remembers_a_clean_nothing(self):
        self.run_scan(after_debrid=True, memory='debrid|off')
        self.assertTrue(hs.recently_none(MOVIE, 'debrid|off'))

    def test_an_unreadable_sign_in_never_asks(self):
        for name, content in (('alldebrid.token', b'\xff\xfe\x00bad'), ('realdebrid.token', b'{broken'), ('premiumize.token', b'[1]')):
            with self.subTest(name):
                self.events[:] = []
                with open(os.path.join(self.data, name), 'wb') as handle:
                    handle.write(content)
                debrid_token._CACHE.update({'at': -1e9, 'value': None})
                self.assertEqual(ss.scan(MOVIE, fetch=self.fetch), [])
                self.assertEqual(self.events, [])
                os.unlink(os.path.join(self.data, name))

    def test_a_sign_in_check_that_fails_never_asks(self):
        with mock.patch.object(more_token, 'has', side_effect=RuntimeError('x')), mock.patch('debrid_pick.services', side_effect=RuntimeError('x')):
            self.assertEqual(ss.scan(MOVIE, fetch=self.fetch), [])
        self.assertEqual(self.events, [])

    def umbrella(self, setting):
        xbmc, xbmcaddon = types.ModuleType('xbmc'), types.ModuleType('xbmcaddon')
        xbmc.getCondVisibility = lambda text: True
        xbmcaddon.Addon = lambda name: types.SimpleNamespace(getSetting=setting)
        return mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcaddon': xbmcaddon})

    def test_a_key_held_only_by_umbrella_counts_as_signed_in(self):
        with self.umbrella(lambda name: ''):
            self.assertEqual(free_http.fallback_check()[0], free_http.OK)
        with self.umbrella(lambda name: 'made-up-key' if name == 'torboxtoken' else ''):      # last: the app mirrors a key it reads from Umbrella into its own folder
            self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)

    def test_a_key_held_by_umbrella_follows_the_same_switch(self):
        key = lambda name: 'made-up-key' if name == 'torboxtoken' else ''
        with self.umbrella(key):
            self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)
            self.switch(b'off')
            self.assertEqual(free_http.fallback_check()[0], free_http.OK)

        def broken(name):
            raise RuntimeError('x')
        with self.umbrella(broken), mock.patch.object(free_http, 'UMBRELLA_WAIT', 0.1), mock.patch.object(debrid_token, 'WAIT', 0.1):
            self.assertEqual(free_http.fallback_check()[0], free_http.UNKNOWN)

    def test_an_umbrella_that_cannot_be_read_never_asks(self):
        def broken(name):
            raise RuntimeError('x')

        def slow(name):
            time.sleep(0.4)
            return ''
        for setting in (broken, slow):
            with self.umbrella(setting), mock.patch.object(free_http, 'UMBRELLA_WAIT', 0.1), mock.patch.object(debrid_token, 'WAIT', 0.1):
                self.assertEqual(ss.scan(MOVIE, fetch=self.fetch), [])
        self.assertEqual(self.events, [])

    def test_an_own_source_that_found_a_file_means_not_asked(self):
        self.native = dict(NATIVE)
        asked = list(self.run_scan())
        self.assertIn('archive', asked)                                  # it had the file
        self.assertLessEqual(set(asked), {'4khdhub', 'archive'})         # the outside servers never; the other own site only if it had started already
        self.assertEqual(len(asked), len(set(asked)))

    def test_no_caller_can_open_the_gate(self):
        import inspect
        self.assertNotIn('gate', inspect.signature(ss.scan).parameters)
        self.p2p('{"on": true}')
        self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)


class WholeWay(Kodi):
    """own_play.main with its own search, sign-in and scan; only the web and Kodi are made up."""
    def play(self, switch):
        import test_hosted_sources as site
        import test_own_pipeline_edges as te
        import test_stremio_source as outside
        self.key('alldebrid.token', 'made-up-key')
        self.switch(switch)
        own = site.full_world()
        for url in list(own.routes):
            if url.startswith('https://files.example/') or 'pixeldrain' in url:
                own.routes[url] = site.reply(403, '')      # the first site has the title, and refuses every file
        good = 'https://media.example/Big.Film.2023.1080p.mp4'
        sent = []

        def fetch(url, headers=None, byte_range=None, timeout=None):
            sent.append((url, headers))
            if url.startswith(ss.CANDIDATE[0]):
                return site.reply(200, '{"streams": []}')
            if url.startswith(ss.stremio_111477.BASE):
                return site.reply(200, json.dumps(outside.answer(outside.stream(good, title='Big.Film.2023.1080p.mp4'))))
            return own(url, headers, byte_range, timeout)

        def probe(url, headers=None, byte_range=None, timeout=None, read=1):
            sent.append((url, headers))
            return outside.media() if url == good else outside.page(404)
        scan, mods_of, opened = ss.scan, te.fake_kodi, []

        def kodi():
            mods, calls = mods_of()
            mods['xbmcplugin'].setResolvedUrl = lambda handle, ok, item: opened.append((ok, item.path))
            return mods, calls
        main = te.Main('run_main')
        deps = main.deps(search=lambda *a, **k: self.fail('torrents were searched'))
        for name in ('hosted', 'pool', 'token'):
            del deps[name]      # the app's own
        with mock.patch.object(te, 'fake_kodi', kodi), mock.patch.object(hs, 'default_fetch', fetch), mock.patch.object(hs, 'BASES', (site.BASE,)), \
                mock.patch.object(hs, 'scan_4khdhub', self.real_site), mock.patch.object(ss, 'scan', lambda *a, **k: scan(*a, **dict(k, probe=probe))):
            _, calls, error = main.run_main(['plugin://x/', '7', '?action=own_play&type=movie&title=Big+Film&year=2023&tmdb=1&imdb=tt0000001'], deps)
        self.assertIsNone(error)
        self.assertNotIn('made-up-key', str(sent))
        return opened, [url for url, _ in sent], good

    real_site = staticmethod(hs.scan_4khdhub)
    switch = Gate.switch

    def test_signed_in_but_off_the_first_site_refuses_and_the_second_sources_file_is_played(self):
        opened, sent, good = self.play(b'off')
        self.assertTrue([u for u in sent if u.startswith('https://files.example/')], 'the first site was asked for its files')
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0][0])
        self.assertTrue(opened[0][1].startswith(good), opened)


if __name__ == '__main__':
    unittest.main()

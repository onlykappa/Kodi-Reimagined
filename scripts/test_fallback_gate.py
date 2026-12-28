"""The sooti.info fallback (stremio_source.py) runs only with NO debrid service signed in AND P2P off (Sir, 2026-12-25), and only after our own sources found nothing. "Signed in" is
literal: a service switched off on the Accounts page still counts. Anything that cannot be read means not asked. Our own sources keep running where they ran before.
Kodi is a stand-in that maps special:// to a temporary folder, so the real switch and key files are read from the folders the app uses. Made-up answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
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
        for store in (ss._rest, ss._budgets, hs._rest):
            store.clear()
        hs.forget_memory()
        debrid_token._CACHE.update({'at': -1e9, 'value': None})

    def fetch(self, url, headers=None, byte_range=None, timeout=None):
        self.events.append('sooti' if url.startswith(ss.CANDIDATE[0]) else 'other')
        return {'status': 200, 'headers': {}, 'body': '{"streams": []}', 'final': url, 'error': ''}

    # ---- the person's choices, saved the way the app saves them ----
    def p2p(self, text):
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
    # 'other' is 111477: asked after sooti, and with P2P on too (its own rule). Never with a debrid sign-in (the tests below).
    def test_nothing_signed_in_and_p2p_off_asks_once_after_both_own_sources(self):
        self.assertEqual(self.run_scan(), ['4khdhub', 'archive', 'sooti', 'other'])

    def test_the_same_through_the_play_route(self):
        self.assertEqual(self.through_play(), ['4khdhub', 'archive', 'sooti', 'other'])

    def test_p2p_on_never_asks(self):
        self.p2p('{"on": true}')
        self.assertEqual(self.run_scan(), ['4khdhub', 'archive', 'other'])

    def test_p2p_on_never_asks_through_the_play_route(self):
        self.p2p('{"on": true}')
        self.assertEqual(self.through_play(), ['4khdhub', 'archive', 'other'])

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

    def test_signed_in_but_switched_off_never_asks(self):
        for name, text in (('alldebrid.token', 'made-up-key'), ('torbox.token', 'made-up-key'), ('realdebrid.token', '{"access": "x"}'), ('premiumize.token', '{"access": "x"}')):
            with self.subTest(name):
                self.events[:] = []
                self.key(name, text)
                self.assertTrue(debrid_choice.write(debrid_choice.OFF, self.data))
                debrid_token._CACHE.update({'at': -1e9, 'value': None})
                self.assertEqual(self.through_play(), ['4khdhub', 'archive'])
                os.unlink(os.path.join(self.data, name))

    def test_the_late_scan_never_asks(self):
        self.key('alldebrid.token', 'made-up-key')
        scan = own_play.start_late({'windows': True, 'log': lambda text: None}, MOVIE, {}, [types.SimpleNamespace(name='debrid')])
        self.assertIsNotNone(scan)
        scan.wait(10)
        self.assertEqual(self.events, ['4khdhub', 'archive'])

    def test_the_late_scan_never_asks_even_when_no_key_is_found_on_disk(self):
        self.assertEqual(self.run_scan(after_debrid=True), ['4khdhub', 'archive'])      # a debrid service is on by definition here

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
        self.assertEqual(self.run_scan(), ['4khdhub', 'archive'])

    def test_no_caller_can_open_the_gate(self):
        import inspect
        self.assertNotIn('gate', inspect.signature(ss.scan).parameters)
        self.p2p('{"on": true}')
        self.assertEqual(free_http.fallback_check()[0], free_http.EXCLUDED)


if __name__ == '__main__':
    unittest.main()

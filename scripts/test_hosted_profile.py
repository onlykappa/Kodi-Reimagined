"""own_play must read the P2P switch and the sign-ins from the folder the app saves them in (addon_data/service.kodi.ios.bootstrap), not from the Kodi profile root.
Given the root, P2P read as off: with P2P on and nobody signed in, Play searched hosted files only and never torrents (merge of hosted files and P2P, 2026-12-25).
A stand-in Kodi maps special:// to a temporary folder; the real p2p_switch and real files are used. Pretend search, peers and sites: no engine, no P2P, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import shutil
import sys
import tempfile
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import archive_sources  # noqa: E402
import debrid_token  # noqa: E402
import free_http  # noqa: E402
import hosted_sources as hs  # noqa: E402
import own_play  # noqa: E402
import p2p_switch  # noqa: E402
import stremio_source as ss  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import row  # noqa: E402

MOVIE = {'media_type': 'movie', 'title': 'Heat', 'year': 1995, 'imdb': 'tt0113277'}
# as the title page builds it (players/ios.own.json): the outside fallback needs the IMDb id
TITLE_PAGE = ['plugin://x/', '7', '?action=own_play&type=movie&title=Heat&year=1995&tmdb=949&imdb=tt0113277']
FOUND = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '720p', 'name': 'x', 'site': 'archive', 'subtitles': []}


import p2p_ask  # noqa: E402
p2p_ask.asking = lambda profile=None: False      # these plays are past the P2P question (board p2p-ask-01); test_p2p_ask.py covers it


@unittest.skipUnless(os.name == 'nt', 'the P2P switch is Windows')
class Profile(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        vfs = types.ModuleType('xbmcvfs')
        vfs.translatePath = lambda special: os.path.join(self.root, *[part for part in special.replace('special://profile', 'userdata').split('/') if part])
        self.kodi_root = vfs.translatePath('special://profile')
        self.data = vfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        os.makedirs(self.data)
        self.events, self.found = [], None
        patches = [mock.patch.dict(sys.modules, {'xbmcvfs': vfs, 'p2p_switch': p2p_switch}),
                   mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: self.events.append('4khdhub')),
                   mock.patch.object(archive_sources, 'scan', lambda *a, **k: self.events.append('archive') or self.found),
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

    def unreadable(self):
        with open(os.path.join(self.data, 'p2p_use.json'), 'w', encoding='utf-8') as handle:
            handle.write('not json')

    def play(self):
        """One Play through own_play.main with nobody signed in, the real hosted search chain and the real switch."""
        def search(request, cancel=None, timeout=0, on_early=None):
            self.events.append('search')
            return ('ok', [row('a', '1080p', 2, 5)], {})
        main = te.Main('run_main')
        deps = main.deps(pool=[], search=search, peers=lambda *a, **k: self.events.append('peers'), fallback=lambda values: self.events.append('fallback'))
        del deps['hosted']      # the real chain: own_play -> hosted_sources.start -> the gates
        result, calls, error = main.run_main(TITLE_PAGE, deps)
        self.assertIsNone(error)
        return calls

    def test_p2p_on_tries_hosted_files_then_searches_torrents_and_goes_to_peers(self):
        self.assertTrue(p2p_switch.write(True))      # as the P2P page saves it
        self.play()
        self.assertEqual((sorted(self.events[:2]), self.events[2:]), (['4khdhub', 'archive'], (['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other']) + ['search', 'peers']))      # Sootio's web files too (T4)

    def test_p2p_on_plays_a_hosted_file_with_no_torrent_work(self):
        p2p_switch.write(True)
        self.found = dict(FOUND)
        calls = self.play()
        self.assertEqual(sorted(self.events), ['4khdhub', 'archive'])      # side by side: either may be first
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_p2p_off_is_hosted_only(self):
        p2p_switch.write(False)
        self.play()
        self.assertEqual((sorted(self.events[:2]), self.events[2:]), (['4khdhub', 'archive'], (['other', 'sooti'] if os.name == 'nt' else ['sooti', 'other'])))

    def test_an_unreadable_p2p_file_means_the_pathway_is_not_used(self):
        self.unreadable()
        self.play()
        self.assertEqual([e for e in self.events if e in ('4khdhub', 'archive', 'sooti')], [])

    def test_an_unreadable_p2p_file_stops_the_late_scan_too(self):
        self.unreadable()
        scan = own_play.start_late({'windows': True, 'log': lambda text: None}, MOVIE, {}, [types.SimpleNamespace(name='debrid')])
        if scan is not None:
            scan.wait(10)
        self.assertIsNone(scan)
        self.assertEqual(self.events, [])

    def test_the_late_scan_files_its_memory_under_the_real_switch(self):
        p2p_switch.write(True)
        with mock.patch.object(hs, 'recently_none', lambda request, who: self.events.append(who) or True):
            own_play.start_late({'windows': True, 'log': lambda text: None}, MOVIE, {}, [types.SimpleNamespace(name='debrid')])
        self.assertEqual(self.events, ['debrid|on'])

    def test_a_signed_in_service_is_seen_as_signed_in(self):
        self.assertTrue(debrid_token.save_own('made-up-key', self.data))
        self.assertEqual(free_http.route(), '')
        self.assertIsNone(hs.start(MOVIE, log=lambda text: None))
        self.assertEqual(self.events, [])

    def test_the_testing_switch_off_file_in_the_kodi_root_still_works(self):
        with open(os.path.join(self.kodi_root, 'hosted_sources.off'), 'w') as handle:
            handle.write('')
        self.assertIsNone(own_play.start_hosted({'pool': [], 'log': lambda text: None}, MOVIE))
        self.assertIsNone(own_play.start_late({'windows': True, 'log': lambda text: None}, MOVIE, {}, [types.SimpleNamespace(name='debrid')]))
        self.assertEqual(self.events, [])


if __name__ == '__main__':
    unittest.main()

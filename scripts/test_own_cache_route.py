"""ISSUE-649: the app's own sources hand Kodi the service's stream cache address (ISSUE-300), not the raw debrid link, when the link has no file ending."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest import mock
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import remote_media as rm  # noqa: E402
import own_play  # noqa: E402

BARE = 'https://abc123.debrid.example/dl/Zx9TokenOnly'
MKV = 'https://abc123.debrid.example/dl/token/Show.S01E01.mkv'
MP4 = 'https://abc123.debrid.example/dl/token/Show.S01E01.mp4'


class Cap(unittest.TestCase):
    def test_the_own_sources_wait_four_seconds_for_the_cache_and_the_others_eight(self):
        self.assertEqual((rm.OWN_FIRST_ANSWER, rm.FIRST_ANSWER), (4.0, 8.0))
        seen = []

        def answered(endpoint, ident, wait=None, clock=None, limit=None, sample=None, early=None, grace=0.0, marks=None):
            seen.append(limit)
            return True
        import types
        home = types.SimpleNamespace(getProperty=lambda k: 'http://127.0.0.1:9/x', setProperty=lambda *a: None)
        orig = (rm._call, rm.answered, rm.umbrella_recovery.selected)
        rm._call = lambda endpoint, payload, timeout=5: {'url': 'http://127.0.0.1:9/m', 'id': 'i', 'stats': {}}
        rm.answered = answered
        rm.umbrella_recovery.selected = lambda source, home: None
        try:
            with mock.patch.object(rm, 'DIRECT_ONLY', False):
                rm.for_kodi('https://cdn.example/dl/abc/video', home, bare=True)
                rm.for_kodi('https://cdn.example/dl/abc/video.mkv', home)
        finally:
            rm._call, rm.answered, rm.umbrella_recovery.selected = orig
        self.assertLessEqual(seen[0], 4.0)
        self.assertGreater(seen[1], 4.0)

class Eligible(unittest.TestCase):
    def test_a_link_with_no_ending_is_taken_only_for_the_own_sources(self):
        self.assertFalse(rm.eligible(BARE))
        self.assertTrue(rm.eligible(BARE, bare=True))

    def test_other_types_and_local_addresses_stay_out(self):
        self.assertFalse(rm.eligible(MP4, bare=True))
        self.assertTrue(rm.eligible(MKV))
        self.assertFalse(rm.eligible('http://127.0.0.1:5000/stream', bare=True))
        self.assertFalse(rm.eligible('ftp://host/x', bare=True))


class Home(dict):
    def setProperty(self, k, v): self[k] = v
    def getProperty(self, k): return self.get(k, '')


class ForKodi(unittest.TestCase):
    def test_a_bare_link_no_longer_stops_at_the_eligibility_check(self):
        home = Home()
        with mock.patch.object(rm, 'KODI_PLAYBACK', True), mock.patch.object(rm, 'DIRECT_ONLY', False), mock.patch.object(rm, '_endpoint', return_value='') as endpoint:
            self.assertEqual(rm.for_kodi(BARE, home, bare=True), BARE)      # no cache service here: the link comes back
            self.assertTrue(endpoint.called)                                  # ... but it got as far as asking for it
            endpoint.reset_mock()
            rm.for_kodi(BARE, home)
            self.assertFalse(endpoint.called)                                 # the old callers are unchanged
            self.assertEqual(home['KodiIOS.OpenRoute'], 'not cached (.none)')


class Handover(unittest.TestCase):
    def test_the_cache_address_is_returned_when_there_is_one(self):
        lines = []
        out = own_play.cached(BARE, lines.append, route=lambda url, home, bare=False: 'http://127.0.0.1:5999/s/1')
        self.assertEqual(out, 'http://127.0.0.1:5999/s/1')

    def test_a_failure_gives_the_raw_link_back(self):
        def boom(url, home, bare=False):
            raise RuntimeError('no service')
        self.assertEqual(own_play.cached(BARE, None, route=boom), BARE)

    def test_the_route_is_asked_as_bare(self):
        seen = {}
        own_play.cached(BARE, None, route=lambda url, home, bare=False: seen.setdefault('bare', bare) and url)
        self.assertTrue(seen['bare'])


class Switch(unittest.TestCase):
    def test_the_route_is_on_and_the_raw_link_comes_back_when_the_cache_is_not_there(self):
        import types
        self.assertTrue(own_play.CACHE_ROUTE)
        with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='posix')):
            self.assertEqual(own_play.cached(BARE), BARE)       # no Kodi, no cache service on the host: the link is returned untouched

    def test_turned_off_it_hands_the_raw_link_over(self):
        with mock.patch.object(own_play, 'CACHE_ROUTE', False):
            self.assertEqual(own_play.cached(BARE), BARE)

    def test_windows_goes_direct_without_asking_the_cache(self):
        import types
        with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='nt')), mock.patch.object(rm, 'for_kodi') as ask:
            lines = []
            self.assertEqual(own_play.cached(BARE, lines.append), BARE)
            ask.assert_not_called()
            self.assertTrue(any('Windows' in l for l in lines))

    def test_turned_on_it_asks_the_cache(self):
        import types
        with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name='posix')), mock.patch.object(own_play, 'CACHE_ROUTE', True), mock.patch.object(rm, 'for_kodi', return_value='http://127.0.0.1:1/x') as ask:
            gui = types.SimpleNamespace(Window=lambda _id: Home())
            with mock.patch.dict(sys.modules, {'xbmcgui': gui}):
                self.assertEqual(own_play.cached(BARE), 'http://127.0.0.1:1/x')
            self.assertTrue(ask.call_args.kwargs['bare'])


class KeptOpenings(unittest.TestCase):
    """ISSUE-652: the pieces that made Umbrella's resumes fast (the kept opening, the warm-up) only took titles played by Umbrella; own-source titles qualify now."""
    def test_recent_links_take_own_titles(self):
        import link_warm
        row = {'player': 'own', 'position': 600, 'total': 2700, 'stream': {'url': BARE, 'at': 1000}}
        self.assertEqual(len(link_warm.recent_links([row], 1100)), 1)
        self.assertEqual(link_warm.recent_links([dict(row, player='elementum')], 1100), [])

    def test_capture_later_takes_own_titles(self):
        import resume_cache
        started = []
        entry = {'player': 'own', 'position': 600, 'total': 2700, 'stream': {'url': BARE, 'at': 1000}}
        with mock.patch.object(resume_cache.threading, 'Thread') as thread:
            thread.return_value.start.side_effect = lambda: started.append(1)
            resume_cache.capture_later(entry, lambda link: None, wifi=lambda: True)
            resume_cache.capture_later(dict(entry, player='elementum'), lambda link: None, wifi=lambda: True)
        self.assertEqual(started, [1])


if __name__ == '__main__':
    unittest.main()

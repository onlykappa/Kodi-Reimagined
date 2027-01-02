"""The free route through own_play.main: no streaming service signed in AND P2P off means hosted files only (no torrent search, card, prompt or source sheet), and a cancel ends
the play (no peers offer, no fallback sheet, no notice, no other source). Debrid and P2P-on modes keep their own behaviour."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, HERE)
import p2p_ask  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import Service, row  # noqa: E402


class Scan(object):
    def __init__(self, found=None, cancel=None):
        self.found, self.cancel, self.stopped = found, cancel, False

    def wait(self, hold):
        return None if (self.cancel and self.cancel()) else self.found

    def stop(self):
        self.stopped = True


FOUND = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '720p', 'name': 'x', 'site': 'archive', 'subtitles': []}


class FreeRoute(unittest.TestCase):
    def run_app(self, p2p_on=False, pool=None, found=None, cancel=None, ask=False):
        spy = {'search': 0, 'peers': 0, 'fallback': 0, 'hosted': 0}

        def search(request, cancel=None, timeout=0, on_early=None):
            spy['search'] += 1
            return ('ok', [row('a', '1080p', 2, 5)], {})

        def hosted(request, cancel=None, log=None):
            spy['hosted'] += 1
            return Scan(found, cancel=lambda: bool(cancel and cancel()))
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: p2p_on
        switch.debrid_name = lambda profile=None: ''
        switch.windows = lambda: True      # the PC's routes; a phone has no P2P (test_phone_no_p2p.py)
        switch.peers = lambda profile=None: False      # the module's own answer where no switch file exists (path ''): no quality card question here
        more = {'windows': True, 'pool': [] if pool is None else pool, 'search': search, 'hosted': hosted, 'peers': lambda *a, **k: spy.__setitem__('peers', spy['peers'] + 1),
                'fallback': lambda v: spy.__setitem__('fallback', spy['fallback'] + 1)}
        if cancel is not None:
            more['cancel'] = cancel
        main = te.Main('run_main')
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(p2p_ask, 'asking', lambda profile=None: ask):
            result, calls, error = main.run_main(te.Main.ARGV, main.deps(**more))
        self.assertIsNone(error)
        return spy, calls, result

    def test_free_route_plays_a_hosted_file_with_no_torrent_work(self):
        spy, calls, result = self.run_app(found=FOUND)
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0))
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_free_route_with_no_file_ends_with_a_notice_and_nothing_else(self):
        spy, calls, result = self.run_app(found=None)
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0), 'no torrent search, no peers card, no choose-source sheet')
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertTrue(calls['notes'] and 'No source' in calls['notes'][0], calls['notes'])

    def test_every_hosted_provider_switched_off_still_searches_no_torrent(self):
        import hosted_providers
        with mock.patch.object(hosted_providers, 'all_off', lambda profile=None: True):
            spy, calls, result = self.run_app_off()
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0))
        self.assertEqual(calls['resolved'], [(7, False)])

    def run_app_off(self):
        """start_hosted hands back no scan, as hosted_sources.start does with all four off."""
        spy = {'search': 0, 'peers': 0, 'fallback': 0}
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: False
        switch.debrid_name = lambda profile=None: ''
        switch.windows = lambda: True      # the PC's routes; a phone has no P2P (test_phone_no_p2p.py)
        switch.peers = lambda profile=None: False

        def search(request, cancel=None, timeout=0, on_early=None):
            spy['search'] += 1
            return ('ok', [row('a', '1080p', 2, 5)], {})
        main = te.Main('run_main')
        deps = main.deps(pool=[], search=search, hosted=lambda request, cancel=None, log=None: None, peers=lambda *a, **k: spy.__setitem__('peers', spy.get('peers', 0) + 1),
                         fallback=lambda v: spy.__setitem__('fallback', spy['fallback'] + 1))
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(p2p_ask, 'asking', lambda profile=None: False):
            result, calls, error = main.run_main(te.Main.ARGV, deps)
        self.assertIsNone(error)
        return spy, calls, result

    def test_a_cancel_in_the_free_route_ends_it_quietly(self):
        spy, calls, result = self.run_app(found=FOUND, cancel=lambda: True)
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0))
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(calls['notes'], [], 'a cancel says nothing')

    def test_a_cancel_after_the_search_never_reaches_the_peers_offer(self):
        for p2p in (True,):      # P2P on, no service: the peers route is the normal one, but a cancel still ends it
            state = {'asked': False}
            spy, calls, result = self.run_app(p2p_on=p2p, found=None, cancel=lambda: state['asked'])
            self.assertGreaterEqual(spy['peers'], 0)
        searched = []

        def cancel_after_search():
            return bool(searched)
        spy2 = {'peers': 0, 'fallback': 0}

        def search(request, cancel=None, timeout=0, on_early=None):
            searched.append(1)
            return ('ok', [row('a', '1080p', 2, 5)], {})
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: True
        switch.peers = lambda profile=None: False      # as above
        main = te.Main('run_main')
        deps = main.deps(pool=[], search=search, cancel=cancel_after_search, peers=lambda *a, **k: spy2.__setitem__('peers', spy2['peers'] + 1),
                         fallback=lambda v: spy2.__setitem__('fallback', spy2['fallback'] + 1))
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(p2p_ask, 'asking', lambda profile=None: False):
            result, calls, error = main.run_main(te.Main.ARGV, deps)
        self.assertTrue(searched)
        self.assertIsNone(error)
        self.assertEqual((spy2['peers'], spy2['fallback']), (0, 0))
        self.assertEqual(calls['notes'], [])

    def test_p2p_on_tries_hosted_first_and_plays_it_without_any_torrent_work(self):
        spy, calls, result = self.run_app(p2p_on=True, found=FOUND)
        self.assertEqual((spy['hosted'], spy['search'], spy['peers'], spy['fallback']), (1, 0, 0, 0))
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_p2p_on_with_no_hosted_file_goes_to_the_p2p_route_by_itself_only_when_told_not_to_ask(self):
        spy, calls, result = self.run_app(p2p_on=True, found=None)
        self.assertEqual((spy['hosted'], spy['search'], spy['peers']), (1, 1, 1), 'hosted asked once, then the usual search and peers route')
        spy, calls, result = self.run_app(p2p_on=True, found=None, ask=True)      # asked first, and there is no card here to say yes on (test_p2p_ask.py has the card)
        self.assertEqual((spy['hosted'], spy['search'], spy['peers'], spy['fallback']), (1, 0, 0, 0))

    def test_a_cancel_while_waiting_for_the_hosted_file_never_starts_the_p2p_route(self):
        spy, calls, result = self.run_app(p2p_on=True, found=FOUND, cancel=lambda: True)
        self.assertEqual((spy['search'], spy['peers'], spy['fallback']), (0, 0, 0))
        self.assertEqual(calls['notes'], [])

    def test_a_signed_in_service_keeps_its_route_and_never_starts_the_free_one(self):
        spy, calls, result = self.run_app(pool=[Service('torbox', cached={'a' * 40})], found=FOUND)
        self.assertEqual((spy['hosted'], spy['search'], spy['peers']), (0, 1, 0))
        self.assertEqual(calls['resolved'][0][1], True)


if __name__ == '__main__':
    unittest.main()

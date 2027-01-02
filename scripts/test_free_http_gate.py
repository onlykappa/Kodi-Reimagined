"""The free HTTP pathway (4KHDHub, the Internet Archive, Pixeldrain known links) runs ONLY with no debrid service signed in (P2P off: the whole route; P2P on: hosted files first, then P2P).
Excluded modes: no provider request at all, no candidate, through the entry point, the fallback and every direct entry. An unreadable state is excluded. Made-up answers, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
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
import archive_sources as arc  # noqa: E402
import free_http as fh  # noqa: E402
import hosted_sources as h  # noqa: E402
import own_play  # noqa: E402
import pixeldrain as px  # noqa: E402
import test_hosted_sources as th  # noqa: E402
import test_pixeldrain as tp  # noqa: E402


def fake_p2p(on=False, path=None, broken=False):
    module = types.ModuleType('p2p_switch')
    module.path = lambda profile=None: path or ''
    if broken:
        def boom(profile=None):
            raise RuntimeError('unreadable')
        module.on = boom
    else:
        module.on = lambda profile=None: on
    return module


def with_p2p(module):
    return mock.patch.dict(sys.modules, {'p2p_switch': module})


class Counting(object):
    """A fetch that answers from the made-up world and counts every request."""
    def __init__(self, world):
        self.world, self.count = world, 0

    def __call__(self, url, headers=None, byte_range=None, timeout=None):
        self.count += 1
        return self.world(url, headers=headers, byte_range=byte_range, timeout=timeout)


def full_world():
    world = tp.world_with_live_pixeldrain()
    return world


COMBOS = (
    # (has_debrid, p2p on, eligible)
    (False, False, True),
    (False, True, True),      # P2P on, nobody signed in: hosted files first, then the P2P route by itself
    (True, False, False),
    (True, True, False),
)


class OneCheck(unittest.TestCase):
    def test_four_combinations(self):
        for debrid, p2p, expected in COMBOS:
            with with_p2p(fake_p2p(on=p2p)):
                self.assertEqual(fh.eligible(None, has_debrid=debrid), expected, 'debrid=%s p2p=%s' % (debrid, p2p))

    def test_absent_p2p_feature_is_off(self):
        with with_p2p(None):      # ImportError: no such module in this build
            self.assertTrue(fh.eligible(None, has_debrid=False))
            self.assertFalse(fh.eligible(None, has_debrid=True))

    def test_failed_p2p_read_is_unknown_and_skips(self):
        with with_p2p(fake_p2p(broken=True)):
            self.assertEqual(fh.check(None, has_debrid=False)[0], fh.UNKNOWN)
            self.assertFalse(fh.eligible(None, has_debrid=False))

    def test_a_corrupt_saved_choice_is_unknown_not_off(self):
        with tempfile.TemporaryDirectory() as folder:
            saved = os.path.join(folder, 'p2p_use.json')
            for body in ('{broken', '[]', '{"on": "yes"}', '{}'):
                with open(saved, 'w') as handle:
                    handle.write(body)
                with with_p2p(fake_p2p(on=False, path=saved)):
                    self.assertEqual(fh.p2p_state(), 'unknown', body)
            with open(saved, 'w') as handle:
                json.dump({'on': True}, handle)
            with with_p2p(fake_p2p(on=True, path=saved)):
                self.assertEqual(fh.p2p_state(), 'on')
            os.remove(saved)
            with with_p2p(fake_p2p(on=False, path=saved)):
                self.assertEqual(fh.p2p_state(), 'off', 'no saved choice: off')

    def test_unreadable_debrid_state_is_unknown_and_skips(self):
        with with_p2p(None):
            with mock.patch.dict(sys.modules, {'debrid_pick': None}):
                self.assertEqual(fh.check(None)[0], fh.UNKNOWN)
                self.assertFalse(fh.eligible(None))

    def test_no_setting_no_setup(self):
        for name in ('set_switch', 'manifest_url', 'api_key', 'write'):
            self.assertFalse(hasattr(fh, name))


class ExcludedMakesNoRequest(unittest.TestCase):
    def setUp(self):
        h._rest.clear()

    def test_scan_and_its_archive_fallback(self):
        for debrid, p2p, expected in COMBOS:
            world = full_world()
            fetch = Counting(world)
            lines = []
            with with_p2p(fake_p2p(on=p2p)):
                found = h.scan(th.request(), fetch=fetch, log=lines.append, has_debrid=debrid)
            if expected:
                self.assertTrue(found and fetch.count > 0, 'eligible: finds a file')
            else:
                self.assertIsNone(found)
                self.assertEqual(fetch.count, 0, 'debrid=%s p2p=%s: no request at all' % (debrid, p2p))
                self.assertTrue(any('not used' in line for line in lines))
                self.assertTrue(all('http' not in line for line in lines))

    def test_start_returns_no_scan_when_excluded(self):
        for debrid, p2p, expected in COMBOS:
            fetch = Counting(full_world())
            with with_p2p(fake_p2p(on=p2p)):
                scan = h.start(th.request(), fetch=fetch, has_debrid=debrid)
            if expected:
                self.assertIsNotNone(scan)
                scan.wait(5)
            else:
                self.assertIsNone(scan)
                self.assertEqual(fetch.count, 0)

    def test_direct_entries(self):
        for debrid, p2p, expected in COMBOS:
            if expected:
                continue
            fetch = Counting(full_world())
            with with_p2p(fake_p2p(on=p2p)):
                self.assertIsNone(arc.scan(th.request(), fetch=fetch, has_debrid=debrid))
                self.assertEqual(px.known(tp.LINK, fetch, gate=False)['state'], px.FAIL)
            self.assertEqual(fetch.count, 0, 'debrid=%s p2p=%s' % (debrid, p2p))

    def test_direct_entries_decide_for_themselves_with_no_gate_given(self):
        fetch = Counting(full_world())
        with with_p2p(fake_p2p(on=False)):
            self.assertIsNone(h.check_file(tp.LINK, 'https://r.example/', fetch, gate=False))
            self.assertEqual(px.known(tp.LINK, fetch, gate=False)['state'], px.FAIL)
            self.assertIsNone(arc.scan(th.request(), fetch=fetch, has_debrid=True))
            self.assertIsNone(h.scan(th.request(), fetch=fetch, has_debrid=True))
        self.assertEqual(fetch.count, 0)

    def test_unknown_state_makes_no_request(self):
        fetch = Counting(full_world())
        with with_p2p(fake_p2p(broken=True)):
            self.assertIsNone(h.scan(th.request(), fetch=fetch, has_debrid=False))
            self.assertIsNone(h.start(th.request(), fetch=fetch, has_debrid=False))
        self.assertEqual(fetch.count, 0)

    def test_the_archive_fallback_does_not_run_when_the_site_finds_nothing_and_it_is_excluded(self):
        world = full_world()
        for key in list(world.routes):
            world.routes[key] = th.reply(404)
        fetch = Counting(world)
        with with_p2p(fake_p2p(on=False)):
            self.assertIsNone(h.scan(th.request(), fetch=fetch, has_debrid=True))
        self.assertEqual([c for c in world.calls if 'archive.org' in c[0]], [])
        self.assertEqual(fetch.count, 0)


class EntryPoint(unittest.TestCase):
    def test_start_hosted_four_combinations(self):
        for debrid, p2p, expected in COMBOS:
            started = []
            deps = {'pool': ['a debrid service'] if debrid else [], 'hosted': lambda req, cancel=None, log=None: started.append(1) or 'scan'}
            with with_p2p(fake_p2p(on=p2p)):
                result = own_play.start_hosted(deps, {})
            self.assertEqual(bool(started), expected, 'debrid=%s p2p=%s' % (debrid, p2p))
            self.assertEqual(result, 'scan' if expected else None)

    def test_start_hosted_unknown_p2p_state_skips(self):
        started = []
        with with_p2p(fake_p2p(broken=True)):
            self.assertIsNone(own_play.start_hosted({'pool': [], 'hosted': lambda req, cancel=None, log=None: started.append(1)}, {}))
        self.assertEqual(started, [])

    def test_default_starter_passes_the_account_state(self):
        seen = {}

        def fake_start(request, cancel=None, log=None, profile=None, has_debrid=None):
            seen['debrid'] = has_debrid
            return 'scan'
        with with_p2p(None), mock.patch.object(h, 'start', fake_start), mock.patch.object(h, 'enabled', lambda **kw: True):
            self.assertEqual(own_play.start_hosted({'pool': []}, {}), 'scan')
        self.assertEqual(seen, {'debrid': False})

    def test_hosted_play_with_no_scan_changes_nothing(self):
        import own_pipeline
        previous = own_pipeline.Result(own_pipeline.NO_SERVICE)
        self.assertIs(own_play.hosted_play(None, previous, {}), previous)

    def test_one_pace_is_a_separate_feature_and_not_gated(self):
        import onepace
        source = open(onepace.__file__, encoding='utf-8').read()
        self.assertNotIn('free_http', source)


class SwitchedOff(unittest.TestCase):
    """A service that is signed in but switched off on the Accounts page counts as signed out: the pool leaves it out and debrid_pick.signed_in (what a direct entry asks)
    applies the same switches, so the free pathway runs for both (Advisor, 2026-12-25: after "switch debrid off", the same title goes fallback first, then P2P)."""

    def keys(self, switched_off):
        import debrid_choice
        import debrid_pick
        import debrid_token
        import more_token
        import torbox_token
        apply = (lambda found, profile=None: []) if switched_off else (lambda found, profile=None: list(found))
        return mock.patch.multiple(debrid_token, has=lambda profile=None: True, get=lambda profile=None: 'k'), \
            mock.patch.object(torbox_token, 'has', lambda profile=None: False), mock.patch.object(more_token, 'has', lambda word, profile=None: False), \
            mock.patch.object(debrid_choice, 'apply', apply), mock.patch.object(debrid_pick, '_safe', debrid_pick._safe)

    def test_the_account_store_answer_follows_the_switch(self):
        import contextlib
        for off in (True, False):
            with contextlib.ExitStack() as stack, with_p2p(None):
                for patch in self.keys(off):
                    stack.enter_context(patch)
                self.assertEqual(fh.debrid_state(None), 'signed_out' if off else 'signed_in')
                self.assertEqual(fh.eligible(None), off)

    def test_direct_entries_run_with_the_service_switched_off_and_refuse_with_it_on(self):
        import contextlib
        for off in (True, False):
            fetch = Counting(full_world())
            with contextlib.ExitStack() as stack, with_p2p(None):
                for patch in self.keys(off):
                    stack.enter_context(patch)
                arc.scan(th.request(), fetch=fetch)
                px.known(tp.LINK, fetch)
            self.assertEqual(fetch.count > 0, off, 'switched off: asked; signed in: not one request')

    def test_the_play_route_hands_the_pool_which_leaves_a_switched_off_service_out(self):
        import own_play
        started = []
        deps = {'pool': [], 'hosted': lambda request, cancel=None, log=None: started.append(1) or 'scan'}
        with with_p2p(None):
            self.assertEqual(own_play.start_hosted(deps, {'title': 'x'}), 'scan')
        self.assertEqual(started, [1])

    def test_a_second_look_is_the_same_search_for_one_quality(self):
        import types
        import own_play
        asked = []
        deps = {'pool': [], 'hosted': lambda request, cancel=None, log=None: asked.append(request) or types.SimpleNamespace()}
        with with_p2p(None):
            scan = own_play.start_hosted(deps, {'title': 'x', 'media_type': 'movie'})
        scan.look('1080p')
        self.assertEqual(asked[1:], [{'title': 'x', 'media_type': 'movie', 'prefer': '1080p', 'only': '1080p', 'second': True}])


if __name__ == '__main__':
    unittest.main()

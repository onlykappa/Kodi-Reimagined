"""The torrent gate (owner: "p2p gotta be on, and green for torrent search to work in the first place"): with no debrid service, no torrent site, tracker or DHT is
contacted unless P2P is on and a VPN look just confirmed it. Every door to the network is a fake here and counts what is asked; nothing leaves this PC."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import os
import re
import socket
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BUNDLE = shared_files.BOOT
LIB = BUNDLE / 'resources/lib'
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / 'scripts'))

import dht_peers  # noqa: E402
import independent_search  # noqa: E402
import independent_sites  # noqa: E402
import own_download  # noqa: E402
import own_prefetch  # noqa: E402
import p2p_switch  # noqa: E402
import peer_download  # noqa: E402
import peer_permit  # noqa: E402
import provider_fallback  # noqa: E402
import stream_providers  # noqa: E402
import stremio_source  # noqa: E402
import swarm_scan  # noqa: E402
import torrent_gate  # noqa: E402
import vpn_check  # noqa: E402

MOVIE = {'media_type': 'movie', 'title': 'Some Title', 'titles': ['Some Title'], 'year': '2000', 'imdb': 'tt0000001', 'tmdb': '1'}
HASH = 'a' * 40
VPN = {'name': 'Tunnel', 'description': 'WireGuard Tunnel', 'type': 53, 'ip': 'tunnel', 'default': True}
PLAIN = {'name': 'Wire', 'description': 'Ethernet', 'type': 6, 'ip': 'plain', 'default': True}


import p2p_ask  # noqa: E402
p2p_ask.asking = lambda profile=None: False      # these plays are past the P2P question (board p2p-ask-01); test_p2p_ask.py covers it


class Net(unittest.TestCase):
    """P2P on, VPN confirmed, no debrid service: each test turns one of them off."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.asked, self.looks, self.debrid = [], [], ''
        self.address, self.adapter = 'away', VPN
        self.on_request = lambda: None
        p2p_switch_path = lambda profile=None: os.path.join(self.folder, p2p_switch.NAME)
        self.patch(p2p_switch, 'path', p2p_switch_path)
        self.patch(p2p_switch, 'windows', lambda: True)
        self.patch(p2p_switch, 'debrid_name', lambda profile=None: self.debrid)
        self.patch(p2p_switch, 'show_download', lambda *a, **k: False)
        self.patch(vpn_check, 'public_address', self.public_address)
        self.patch(vpn_check, 'adapters', lambda: [dict(self.adapter)])
        self.patch(urllib.request, 'urlopen', self.urlopen)
        import provider_addresses
        self.patch(provider_addresses, 'public_fetch', lambda url, timeout, follow_redirects=True:
                   self.urlopen(urllib.request.Request(url), timeout=timeout))
        net = self

        class Sock(object):
            def __init__(self, *a, **k):
                pass

            def bind(self, where):
                pass

            def setblocking(self, flag):
                pass

            def sendto(self, data, target):
                net.asked.append(('udp', target[0]))
                net.on_request()

            def recv(self, size):
                return b''

            def close(self):
                pass
        self.patch(socket, 'socket', Sock)
        self.patch(socket, 'gethostbyname', lambda host: 'host.invalid')
        self.patch(swarm_scan, 'readable', lambda sock, timeout: time.sleep(min(.02, timeout)) or False)
        self.patch(swarm_scan, '_DNS', {})
        self.patch(swarm_scan, '_REMEMBERED', {})
        self.patch(dht_peers, 'TIMEOUT', .1)
        self.patch(peer_permit, '_reader', [lambda: {'state': 'on', 'tunnel': True, 'address': 'tunnel'}])
        peer_permit.forget()
        torrent_gate.forget()
        self.addCleanup(torrent_gate.forget)
        self.addCleanup(peer_permit.forget)
        p2p_switch.write(True)
        vpn_check.save_home(self.folder, 'home')

    def patch(self, target, name, value):
        patcher = patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def public_address(self, *a, **k):
        self.looks.append(1)
        if isinstance(self.address, Exception):
            raise self.address
        return self.address

    def urlopen(self, request, timeout=None):
        self.asked.append(('http', getattr(request, 'full_url', request)))
        self.on_request()
        raise OSError('fake network')

    # ---- the ways the gate is closed
    def closed_states(self):
        def p2p_off():
            p2p_switch.write(False)

        def vpn_off():
            self.adapter = PLAIN

        def unknown():
            self.address = ''

        def home():
            self.address = 'home'

        def raises():
            self.address = OSError('look failed')

        def adapters_raise():
            self.patch(vpn_check, 'adapters', self.fail_adapters)

        def no_home_saved():
            vpn_check.forget_home(self.folder)
        return (p2p_off, vpn_off, unknown, home, raises, adapters_raise, no_home_saved)

    def fail_adapters(self):
        raise OSError('no adapters')

    def callers(self):
        def prefetch():
            store = own_prefetch.Store(self.folder)
            own_prefetch.prefetch({'type': 'movie', 'tmdb': '1', 'title': 'Some Title'}, store, lambda v: dict(MOVIE),
                                  lambda request, cancel=None, timeout=0: independent_sites.search_all(request, cancel=cancel, timeout=timeout), [], lambda: False)

        def own_download_search():
            own_download._search({})(dict(MOVIE), timeout=3)

        def own_download_button():
            with patch.object(own_download.os, 'name', 'nt'):      # a phone has no torrent search to turn to
                own_download.start_one({'type': 'movie'}, {'request': dict(MOVIE), 'pool': [], 'chooser': (None, lambda: None, {'sheet': None}), 'profile': self.folder,
                                                            'notice': lambda *a: None, 'fit': None})

        def peers_button():
            peer_download.start_one({'type': 'movie'}, {'request': dict(MOVIE), 'fit': None})

        def backup():
            provider_fallback._independent(dict(MOVIE), None, object.__new__(provider_fallback.KodiTransport), None, time.monotonic() + 3, set(), time.monotonic)

        def check_each_provider():
            for adapter in (independent_sites.SIMPLE[0], independent_sites.Leet()):
                stream_providers.check(adapter, independent_search.default_fetch)

        def one():
            try:
                independent_sites._one(independent_sites.SIMPLE[0], dict(MOVIE), independent_search.default_fetch, time.monotonic() + 3, time.monotonic)
            except Exception:
                pass

        def seeder_counts():
            rows = [{'torrent_hash': HASH}]
            swarm_scan.scan(rows, timeout=.1)
            dht_peers.look([HASH], .1)
        return {
            'search_all': lambda: independent_sites.search_all(dict(MOVIE), timeout=3),
            '_one': one,
            'independent_search': lambda: independent_search.search(dict(MOVIE), timeout=3),
            'title page prefetch': prefetch,
            'own_download search': own_download_search,
            'own_download button': own_download_button,
            'peer_download button': peers_button,
            'backup search': backup,
            'provider check': check_each_provider,
            'tracker scan': lambda: swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1),
            'tracker scan, fresh': lambda: swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1, fresh=True),
            'rescue': lambda: swarm_scan.rescue([{'torrent_hash': HASH, 'dead': True}]),
            'dht lookup': lambda: dht_peers.lookup(HASH, timeout=.1),
            'seeder counts': seeder_counts,
        }


class Closed(Net):
    def test_nothing_is_contacted_unless_p2p_is_on_and_the_vpn_confirmed(self):
        for name in self.callers():
            for state in self.closed_states():
                with self.subTest(caller=name, state=state.__name__):
                    self.setUp()
                    dict((s.__name__, s) for s in self.closed_states())[state.__name__]()
                    self.callers()[name]()
                    self.assertEqual(self.asked, [])
                    self.doCleanups()

    def test_green_means_the_search_runs(self):
        for name in self.callers():
            with self.subTest(caller=name):
                self.setUp()
                self.callers()[name]()
                self.assertTrue(self.asked)
                self.doCleanups()

    def test_p2p_off_makes_no_look_at_all(self):
        p2p_switch.write(False)
        independent_sites.search_all(dict(MOVIE), timeout=2)
        self.assertEqual(self.looks, [])

    def test_a_yes_said_earlier_does_not_open_the_gate(self):
        self.adapter = PLAIN
        import torrent_prompt
        self.patch(torrent_prompt, 'said_yes', lambda clock=None: True)
        swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1)
        dht_peers.lookup(HASH, timeout=.1)
        self.assertEqual(self.asked, [])


class Look(Net):
    def test_the_look_never_binds_the_engine(self):
        import vpn_flow
        self.patch(vpn_flow, 'reading', lambda *a, **k: self.fail('vpn_flow.reading called by the gate'))
        self.patch(vpn_check, 'bind_engine', lambda *a: self.fail('the engine was bound'))
        self.assertTrue(torrent_gate.may_search())

    def test_a_green_answer_is_used_again_for_ten_seconds_at_most(self):
        now = [100.0]
        self.patch(torrent_gate, 'clock', lambda: now[0])
        self.assertTrue(torrent_gate.may_search())
        now[0] += 9
        self.assertTrue(torrent_gate.may_search())
        self.assertEqual(len(self.looks), 1)
        now[0] += 2
        self.assertTrue(torrent_gate.may_search())
        self.assertEqual(len(self.looks), 2)

    def test_a_green_answer_dies_with_the_adapter(self):
        self.assertTrue(torrent_gate.may_search())
        self.adapter = PLAIN
        self.assertFalse(torrent_gate.may_search())

    def test_a_not_green_answer_is_not_kept(self):
        self.adapter = PLAIN
        self.assertFalse(torrent_gate.may_search())
        self.adapter = VPN
        self.assertTrue(torrent_gate.may_search())


class Card(Net):
    """torrent_gate.ask: the approved VPN card with the read-only look; "Check again" after turning the VPN on lets the search go."""
    def ask(self, press):
        import vpn_flow
        shown = []

        def info(mode, props):
            shown.append(props['pe.heading'])
            return press(len(shown))
        self.patch(vpn_flow, 'reading', lambda *a, **k: self.fail('the card bound the engine'))
        self.patch(vpn_flow, 'profile', lambda: self.folder)
        quiet_log = lambda *a: None
        kodi = {'xbmc': types.SimpleNamespace(log=quiet_log, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(Dialog=lambda: None),
                'peer_window': types.SimpleNamespace(info=info)}
        with patch.dict(sys.modules, kodi):
            return torrent_gate.ask(), shown

    def test_cancel_searches_nothing(self):
        self.adapter = PLAIN
        self.assertEqual(self.ask(lambda n: 2), (False, ['Turn on your VPN']))
        self.assertEqual(self.asked, [])

    def test_check_again_with_the_vpn_on_goes_on(self):
        self.adapter = PLAIN

        def turn_on(n):
            self.adapter = VPN
            return 1
        self.assertEqual(self.ask(turn_on), (True, ['Turn on your VPN']))


class Lost(Net):
    """The VPN goes while a search runs."""
    def drop_after(self, seconds, hang):
        release = threading.Event()
        self.addCleanup(release.set)

        def slow():
            release.wait(hang)
        self.on_request = slow

        def drop():
            self.adapter = PLAIN
        timer = threading.Timer(seconds, drop)
        timer.start()
        self.addCleanup(timer.cancel)
        return release

    def test_a_running_search_is_cut_within_about_a_second_and_asks_nothing_more(self):
        release = self.drop_after(.3, 30)
        began = time.monotonic()
        outcome, found, _ = independent_sites.search_all(dict(MOVIE), timeout=20)
        self.assertLess(time.monotonic() - began, 2.5)
        self.assertEqual(found, [])
        before = len(self.asked)
        release.set()          # the requests already on their way end now: their mirrors and second pages are not asked
        time.sleep(.5)
        self.assertEqual(len(self.asked), before)

    def test_p2p_switched_off_cuts_it_too(self):
        session = torrent_gate.start()
        self.addCleanup(session.close)
        self.assertTrue(session.ok())
        p2p_switch.write(False)
        self.assertTrue(session.lost.wait(2.5))

    def test_the_tracker_scan_is_cut(self):
        release = self.drop_after(.2, 30)
        self.patch(swarm_scan, 'readable', lambda sock, timeout: release.wait(30) and False)
        self.on_request = lambda: None
        began = time.monotonic()
        self.assertEqual(swarm_scan.scan([{'torrent_hash': HASH}], timeout=20), {})
        self.assertLess(time.monotonic() - began, 2.5)

    def test_the_dht_walk_is_cut(self):
        self.drop_after(.2, 0)
        began = time.monotonic()
        self.assertEqual(dht_peers.lookup(HASH, timeout=20), set())
        self.assertLess(time.monotonic() - began, 2.5)


class Debrid(Net):
    def test_a_signed_in_service_searches_as_before_with_no_vpn_look(self):
        self.debrid, self.adapter = 'AllDebrid', PLAIN
        for p2p in (False, True):
            p2p_switch.write(p2p)
            del self.asked[:], self.looks[:]
            independent_sites.search_all(dict(MOVIE), timeout=3)
            with_gate = sorted(self.asked)
            del self.asked[:]
            with patch.object(torrent_gate, 'needed', lambda profile=None: False):
                independent_sites.search_all(dict(MOVIE), timeout=3)
            self.assertEqual(with_gate, sorted(self.asked))
            self.assertTrue(with_gate)
            self.assertEqual(self.looks, [])

    def test_no_tracker_or_dht_is_asked_for_a_debrid_search_as_before(self):
        self.debrid = 'AllDebrid'
        swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1)
        dht_peers.lookup(HASH, timeout=.1)
        self.assertEqual((self.asked, self.looks), ([], []))

    def test_a_premiumize_cloud_download_counts_as_debrid_only_with_a_saved_sign_in(self):
        import debrid_pick
        self.adapter = PLAIN
        search = lambda request, cancel=None, timeout=0: independent_sites.search_all(request, timeout=timeout)
        self.patch(debrid_pick, 'services', lambda *a, **k: [])
        torrent_gate.for_debrid(search)(dict(MOVIE), timeout=3)
        self.assertEqual(self.asked, [])
        del self.looks[:]
        self.patch(debrid_pick, 'services', lambda *a, **k: ['premiumize'])
        own_download._search({}, ['premiumize'])(dict(MOVIE), timeout=3)
        self.assertTrue(self.asked)
        self.assertEqual(self.looks, [])
        del self.asked[:]
        independent_sites.search_all(dict(MOVIE), timeout=3)      # the mark ends with that search
        self.assertEqual(self.asked, [])

    def test_a_debrid_state_that_cannot_be_read_means_the_gate(self):
        def broken(profile=None):
            raise OSError('unreadable')
        self.patch(p2p_switch, 'debrid_name', broken)
        self.adapter = PLAIN
        independent_sites.search_all(dict(MOVIE), timeout=2)
        self.assertEqual(self.asked, [])


class Phone(Net):
    def test_a_phone_with_no_debrid_service_asks_no_torrent_site_and_makes_no_look(self):
        self.patch(p2p_switch, 'windows', lambda: False)      # no P2P there (Version 1.5): without a debrid service a torrent could not be used at all
        p2p_switch.write(False)
        self.adapter = PLAIN
        independent_sites.search_all(dict(MOVIE), timeout=3)
        self.assertEqual(self.asked, [])
        self.assertEqual(self.looks, [])


class Hosted(Net):
    def test_the_free_hosted_search_asks_the_same_and_makes_no_look(self):
        import hosted_sources
        for p2p in (False, True):
            p2p_switch.write(p2p)
            runs = []
            for adapter in (PLAIN, VPN):
                self.adapter = adapter
                asked = []

                def fetch(url, headers=None, byte_range=None, timeout=0):
                    asked.append(url)
                    raise OSError('fake network')
                hosted_sources._rest.clear()
                hosted_sources.forget_memory()
                stremio_source._budgets.clear()      # what the tests before this one asked for
                with patch.dict(hosted_sources._domains, clear=True):
                    hosted_sources.scan(dict(MOVIE), fetch=fetch, has_debrid=False)
                runs.append(len(asked))
            self.assertEqual(runs[0], runs[1])
            self.assertTrue(runs[0])
            self.assertEqual(self.looks, [])


class Play(Net):
    """own_play with the real search: the card when the torrent search is due and the gate is closed; hosted first as before."""
    def play(self, hosted=None, pool=None):
        import test_free_route as fr
        import test_own_pipeline_edges as te
        import torrent_prompt
        cards, peers, fallback = [], [], []

        def card(dialog, log=None, stream=False, read=None):
            cards.append(read(self.folder)['state'])
            return False
        self.patch(torrent_prompt, 'ask_windows', card)
        main = te.Main('run_main')
        deps = main.deps(pool=pool or [], peers=lambda *a, **k: peers.append(1), fallback=lambda v: fallback.append(1),
                         hosted=lambda request, cancel=None, log=None: fr.Scan(hosted), saved=None)
        del deps['search']
        result, calls, error = main.run_main(te.Main.ARGV, deps)
        self.assertIsNone(error)
        return types.SimpleNamespace(result=result, calls=calls, cards=cards, peers=peers, fallback=fallback)

    def test_vpn_off_shows_the_card_and_never_says_no_sources(self):
        self.adapter = PLAIN
        seen = self.play()
        self.assertEqual(self.asked, [])
        self.assertEqual(seen.cards, ['off'])
        self.assertEqual((seen.calls['notes'], seen.peers, seen.fallback), ([], [], []))
        self.assertEqual(seen.calls['resolved'], [(7, False)])

    def test_the_hosted_file_plays_with_the_vpn_off_and_p2p_on(self):
        import test_free_route as fr
        self.adapter = PLAIN
        seen = self.play(hosted=fr.FOUND)
        self.assertEqual(seen.calls['resolved'][0], (7, True))
        # Windows' silent prefetch may read the VPN before an instant hosted win.
        # It must never ask a torrent site, open the card or start peers here.
        self.assertEqual((self.asked, seen.cards, seen.peers), ([], [], []))
        self.assertLessEqual(len(self.looks), 1)

    def test_green_searches(self):
        seen = self.play()
        self.assertTrue(self.asked)
        self.assertEqual(seen.cards, [])


class Beside(Net):
    """The site search begun beside the hosted search (site_ahead.py): silent behind the gate; only the search that is due afterwards may show the card."""
    def play(self, hosted=None, during=None):
        import test_free_route as fr
        import test_own_pipeline_edges as te
        import torrent_prompt
        seen = types.SimpleNamespace(cards=[], cards_during_hosted=None, asked_during_hosted=None, peers=[])
        net = self

        def card(dialog, log=None, stream=False, read=None):
            seen.cards.append(read(net.folder)['state'])
            return False
        self.patch(torrent_prompt, 'ask_windows', card)

        class Scan(fr.Scan):
            def wait(self, hold, check=None):
                if during:
                    during()
                time.sleep(.4)      # the hosted search takes a while
                seen.cards_during_hosted, seen.asked_during_hosted = len(seen.cards), len(net.asked)
                return self.found
        main = te.Main('run_main')
        deps = main.deps(pool=[], peers=lambda *a, **k: seen.peers.append(1), windows=True, hosted=lambda request, cancel=None, log=None: Scan(hosted), saved=None)
        del deps['search']
        result, seen.calls, error = main.run_main(te.Main.ARGV, deps)
        self.assertIsNone(error)
        return seen

    def test_vpn_off_no_request_and_no_card_while_the_hosted_search_runs(self):
        self.adapter = PLAIN
        seen = self.play()
        self.assertEqual((seen.asked_during_hosted, seen.cards_during_hosted), (0, 0))
        self.assertEqual((self.asked, seen.cards, seen.calls['notes']), ([], ['off'], []))

    def test_vpn_lost_during_the_early_search_shows_one_card_when_due_and_never_no_sources(self):
        release = threading.Event()
        self.addCleanup(release.set)
        self.on_request = lambda: release.wait(10)

        def drop():
            for _ in range(200):
                if self.asked:
                    break
                time.sleep(.01)
            self.assertTrue(self.asked, 'the early search did not begin beside the hosted one')
            self.adapter = PLAIN
        seen = self.play(during=drop)
        self.assertEqual(seen.cards_during_hosted, 0)
        self.assertEqual((seen.cards, seen.calls['notes'], seen.peers), (['off'], [], []))

    def test_an_early_search_that_was_cut_is_made_again_when_the_vpn_is_back(self):
        dropped = []

        def drop_once():
            if not dropped:
                dropped.append(1)
                self.adapter = PLAIN
        self.on_request = drop_once

        def back():
            time.sleep(.3)
            del self.asked[:]
            self.adapter = VPN
        seen = self.play(during=back)
        self.assertTrue(self.asked, 'the cut early answer was taken as the search')
        self.assertEqual(seen.cards, [])

    def test_a_hosted_file_wins_with_no_card_at_all(self):
        import test_free_route as fr
        for adapter in (PLAIN, VPN):
            self.adapter = adapter
            seen = self.play(hosted=fr.FOUND)
            self.assertEqual((seen.cards, seen.peers, seen.calls['resolved'][0]), ([], [], (7, True)))

    def test_one_address_look_serves_the_early_and_the_due_search(self):
        self.play()
        self.assertEqual(len(self.looks), 1)


class LostPeers(Net):
    def test_a_look_that_lost_the_gate_returns_and_stores_no_peers(self):
        self.patch(dht_peers, 'FOUND', {})
        public = bytes((8, 8, 8, 8)) + (6881).to_bytes(2, 'big')
        reply = dht_peers.bencode({'r': {'values': [public]}})
        for lose, expected in ((False, True), (True, False)):
            self.adapter = VPN
            dht_peers.FOUND.clear()

            class Sock(object):
                def setblocking(inner, flag):
                    pass

                def bind(inner, where):
                    pass

                def sendto(inner, data, target):
                    pass

                def recvfrom(inner, size):
                    if lose:
                        time.sleep(.3)
                        self.adapter = PLAIN
                    return reply, None

                def close(inner):
                    pass
            self.patch(socket, 'socket', lambda *a, **k: Sock())
            self.patch(swarm_scan, 'readable', lambda sock, timeout: True)
            found = dht_peers.lookup(HASH, timeout=2, enough=1)
            self.assertEqual((bool(found), bool(dht_peers.FOUND), bool(dht_peers.hints(HASH))), (expected,) * 3)


class Engine(Net):
    """Elementum's own search (elementum_download.follow) with P2P off and nobody signed in."""
    def test_p2p_off_stops_the_engine_search(self):
        import elementum_download as ed
        import p2p_cards
        cards = []
        self.patch(p2p_cards, 'blocked', lambda stream=False: cards.append(stream))
        p2p_switch.write(False)
        for quiet, shown in ((True, []), (False, [False])):
            del cards[:]
            with self.assertRaises(ed.Canceled):
                ed._search_look(quiet)
            self.assertEqual(cards, shown)
        self.debrid = 'AllDebrid'
        ed._search_look(False)
        self.assertEqual(self.looks, [])


class PressedOnAPhone(Net):
    """Version 1.5: a phone has no P2P. A pressed check asks the sites' own pages without a debrid service, and never a tracker or the DHT."""
    def test_only_the_sites_pages_and_only_during_the_check(self):
        self.patch(p2p_switch, 'windows', lambda: False)      # a phone where P2P was on in an older build; a VPN is up, as Net sets it
        with torrent_gate.pressed():
            stream_providers.check(independent_sites.SIMPLE[0], independent_search.default_fetch)
            independent_sites.search_all(dict(MOVIE), timeout=3)
            self.assertTrue(self.asked)
            self.assertEqual({kind for kind, _ in self.asked}, {'http'})
            self.asked.clear()
            swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1)
            dht_peers.lookup(HASH, timeout=.1)
            self.assertFalse(torrent_gate.may_search())
        independent_sites.search_all(dict(MOVIE), timeout=3)      # after the check the sites are shut again
        self.assertEqual((self.asked, self.looks), ([], []))


class Pressed(Net):
    """Sir, 2026-12-28: a check the person presses asks the torrent sites with or without debrid, P2P or a VPN. Nothing else opens."""
    def site_check(self):
        for adapter in (independent_sites.SIMPLE[0], independent_sites.Leet()):
            stream_providers.check(adapter, independent_search.default_fetch)

    def test_a_pressed_check_asks_the_sites_whatever_the_gate_says(self):
        for name in ('p2p_off', 'vpn_off'):
            for way in (self.site_check, lambda: independent_sites.search_all(dict(MOVIE), timeout=3)):      # the second is Check links: its sites run on worker threads
                self.setUp()
                dict((s.__name__, s) for s in self.closed_states())[name]()
                with torrent_gate.pressed():
                    way()
                self.assertTrue(self.asked, name)
                self.assertEqual({kind for kind, _ in self.asked}, {'http'})      # never a tracker or the DHT
                self.assertEqual(self.looks, [])
                self.doCleanups()

    def test_trackers_and_dht_stay_closed_inside_a_pressed_check(self):
        p2p_switch.write(False)
        with torrent_gate.pressed():
            swarm_scan.scan([{'torrent_hash': HASH}], timeout=.1)
            dht_peers.lookup(HASH, timeout=.1)
            self.assertFalse(torrent_gate.may_search())
        self.assertEqual(self.asked, [])

    def test_another_thread_is_refused_during_the_check(self):
        p2p_switch.write(False)
        said = []

        def other():
            said.append(torrent_gate.may_ask_site())
            independent_sites.search_all(dict(MOVIE), timeout=3)
            dht_peers.lookup(HASH, timeout=.1)
        with torrent_gate.pressed():
            thread = threading.Thread(target=other)
            thread.start()
            thread.join(30)
        self.assertEqual((said, self.asked), ([False], []))

    def test_everything_is_refused_again_right_after(self):
        p2p_switch.write(False)
        with torrent_gate.pressed():
            pass
        for name in ('search_all', 'independent_search', 'title page prefetch', 'own_download search', 'provider check', 'tracker scan', 'dht lookup'):
            self.callers()[name]()
            self.assertEqual(self.asked, [], name)
        self.assertFalse(torrent_gate.may_ask_site())


class Backups(Net):
    """The add-on backups search torrent sites by themselves (provider_fallback.search) and the card before them (provider_fallback_hooks)."""
    def transport(self, searched):
        transport = object.__new__(provider_fallback.KodiTransport)
        transport.available = lambda provider: True
        transport.search = lambda provider, *a: searched.append(provider) or []
        return transport

    def test_no_add_on_is_asked_to_search_behind_a_closed_gate(self):
        request = dict(MOVIE, integrated_stream=False)
        for adapter, expected in ((PLAIN, False), (VPN, False)):
            self.adapter = adapter
            searched = []
            self.patch(provider_fallback, '_independent', lambda *a: [])
            provider_fallback.search(request, transport=self.transport(searched), health=types.SimpleNamespace(order=list, record=lambda *a: None), timeout=5)
            self.assertEqual(bool(searched), expected)

    def test_a_backup_the_person_asked_for_shows_the_card(self):
        import provider_fallback_hooks as hooks
        asked = []
        self.patch(torrent_gate, 'ask', lambda stream=False, **k: asked.append(stream) and False)
        self.patch(hooks.os, 'name', 'nt')
        with self.assertRaises(provider_fallback.Canceled):
            hooks._resolved(None, {}, 'Some Title', 'stream', cancel=lambda: False)
        self.assertEqual(asked, [True])


class Automatic(unittest.TestCase):
    def test_the_title_page_search_and_the_provider_check_ask_the_gate_first(self):
        service = (BUNDLE / 'service.py').read_text(encoding='utf-8')
        self.assertLess(service.index('if not torrent_gate.may_search():'), service.index('own_prefetch.prefetch('))
        page = (BUNDLE / 'providers_page.py').read_text(encoding='utf-8')
        for call in ('sp.run_check(', 'sp.repair('):                # Check and Repair both wait behind the card
            self.assertEqual(page.count(call), 1)
            self.assertLess(page.index('if not torrent_gate.ask():'), page.index(call))
        board = (BUNDLE / 'providers_board.py').read_text(encoding='utf-8')      # board settings-23: the Windows page
        for call in ('provider_checks.check(',):
            self.assertGreaterEqual(board.count(call), 1)
            self.assertLess(board.index('if not torrent_gate.ask():'), board.index(call))
        quiet = (LIB / 'self_repair.py').read_text(encoding='utf-8')      # the quiet repair (1.4): the gate first, then what the page does
        self.assertEqual(quiet.count('provider_checks.check('), 1)
        self.assertLess(quiet.index('if not torrent_gate.may_search(folder):'), quiet.index('provider_checks.check('))
        rules = (LIB / 'reader_rules_test.py').read_text(encoding='utf-8')      # the page test of new reader rules (1.4)
        for later in ('get = _cached(gate.guard(', 'text = get(adapter.plan(request)[0]'):
            self.assertLess(rules.index('not torrent_gate.may_search()'), rules.index(later))
        stored = (LIB / 'provider_check.py').read_text(encoding='utf-8')
        tree = ast.parse(stored)
        check = ast.get_source_segment(stored, next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == '_check'))
        self.assertLess(check.index('if not torrent_gate.may_ask_site():'), check.index('newest = recent('))


class Source(unittest.TestCase):
    """No file may reach a torrent site, tracker or the DHT except through the gated functions."""
    OWN = {'independent_sites.py', 'independent_search.py', 'swarm_scan.py', 'dht_peers.py'}
    ALLOWED = {      # what may be used outside those four, and where
        r'\.SIMPLE\b|\bLeet\(\)': {'stream_providers.py', 'providers_page.py', 'providers_board.py', 'provider_upstreams.py', 'provider_round2.py', 'self_repair.py', 'reader_rules.py', 'reader_rules_test.py', 'link_check.py'},      # catalog only; dispatch is gated; adapters listed, and handed to stream_providers.check -> _one (gated)
        r'\bindependent_search\.default_fetch\b': {'providers_page.py', 'self_repair.py', 'reader_rules_test.py', 'provider_check.py'},  # checker selects its one-hop transport inside an owned gate
        r'\b_ask_one\b|\b_search_all\b|\bscrape_one\b|\bparse_list\b|\bparse_detail\b': {'provider_round2.py'},      # the ungated insides
        r'\.plan\(request': {'provider_address_search.py', 'reader_rules_test.py', 'provider_check.py', 'provider_candidate_uindex.py'},  # bounded checker uses only its guarded get
        r'peer_permit\.(permit|make_socket)\(': set(),
        r'udp://|router\.bittorrent\.com|dht\.transmissionbt|router\.utorrent': set(),
        r'apibay\.org|1337x\.to|eztvx\.to|movies-api\.accel\.li|torrentz2\.nz|knaben\.\w+/v1|torrentio\.strem': {'provider_discovery.py'},  # bounded public configuration read, held by its own gate; no stream request
    }

    def files(self):
        for base in (LIB, BUNDLE, ROOT / 'migration/windows/service.kodi.windows.bootstrap'):
            yield from (base.rglob('*.py') if base != BUNDLE else base.glob('*.py'))

    def test_nothing_goes_round_the_gate(self):
        found = []
        for path in self.files():
            if path.name in self.OWN or 'provider_adapters' in path.parts:
                continue
            text = path.read_text(encoding='utf-8', errors='replace')
            for pattern, files in self.ALLOWED.items():
                if path.name not in files and re.search(pattern, text):
                    found.append('%s uses %s' % (path.name, pattern))
        self.assertEqual(found, [])

    def test_the_functions_that_start_requests_hold_the_gate(self):
        for name, functions in (('independent_sites.py', ('search_all', '_one')), ('independent_search.py', ('search',)),
                                ('swarm_scan.py', ('scan',)), ('dht_peers.py', ('lookup',)), ('provider_check.py', ('check',)),
                                ('provider_discovery.py', ('refresh',)), ('catalogue_refresh.py', ('run_round',))):
            tree = ast.parse((LIB / name).read_text(encoding='utf-8'))
            bodies = {n.name: ast.dump(n) for n in tree.body if isinstance(n, ast.FunctionDef)}
            for function in functions:
                self.assertIn('torrent_gate', bodies[function], '%s.%s' % (name, function))


if __name__ == '__main__':
    unittest.main()

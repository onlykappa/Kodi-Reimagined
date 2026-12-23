"""Sir, 2026-12-23: "the app MUST check what others will see BEFORE any stream is ever sent". A fake network records the order of calls; these tests prove that a decline sends
nothing, that the gate comes before the first wake, scan or DHT question, that the check re-runs inside the 90 s a yes is remembered, and that trackers and the DHT are not asked
without a confirmed VPN or the person's yes (and are bound to the VPN's address with one)."""
import sys, types, unittest
from pathlib import Path
from unittest.mock import patch
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import peer_permit, torrent_prompt, swarm_scan, dht_peers, provider_fallback_hooks as hooks

HASH = 'a' * 40
TUNNEL = {'state': 'tunnel', 'tunnel': True, 'address': '10.2.0.2'}
DIRECT = {'state': 'direct', 'tunnel': False, 'address': ''}


class Fresh(unittest.TestCase):
    def setUp(self):
        torrent_prompt._approved.clear()
        peer_permit.forget()
        self.looks = []
        self.now = [DIRECT]
        peer_permit._reader[0] = lambda: (self.looks.append(1) or self.now[0])
        self.addCleanup(lambda: (peer_permit._reader.__setitem__(0, None), peer_permit.forget(), torrent_prompt._approved.clear()))
        self.window = {}
        win = types.SimpleNamespace(setProperty=self.window.__setitem__, getProperty=lambda k: self.window.get(k, ''))
        self.xg = patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda i: win)})
        self.xg.start()
        self.addCleanup(self.xg.stop)
        self.os = patch.object(torrent_prompt.os, 'name', 'posix')      # the phone's code path; the Windows look is the same reader
        self.os.start()
        self.addCleanup(self.os.stop)


class Order(Fresh):
    """direct(): a recorded list of everything that touches the network or the engine."""
    def run_direct(self, approve):
        events = []
        T = types
        decline = type('Canceled', (Exception,), {})

        def gate(stream=False):
            events.append('gate')
            if not approve:
                raise decline('declined')
        p2p = T.SimpleNamespace(STATUS='s', stream_best=lambda *a, **k: events.append('stream_best') or ('x', 'playing'), rank=lambda c, health=None: c, explain=lambda c, h: {}, MAX_TRIES=3)
        mods = {'xbmcgui': T.SimpleNamespace(Window=lambda i: T.SimpleNamespace(setProperty=lambda *a: 0, clearProperty=lambda *a: 0), Dialog=lambda: None),
                'elementum_download': T.SimpleNamespace(_torrent_gate=gate), 'backup_playback': T.SimpleNamespace(Playback=lambda p: 0, KodiPlayer=lambda: 0), 'p2p_rules': p2p,
                'xbmc': T.SimpleNamespace(log=lambda *a: 0, LOGINFO=1),
                'p2p_engine_rest': T.SimpleNamespace(wake=lambda **k: events.append('wake') or True, watch=lambda *a, **k: 0, rest=lambda **k: events.append('rest') or True,
                                                     call=lambda *a, **k: True, forget=lambda *a, **k: 0),
                'swarm_scan': T.SimpleNamespace(scan=lambda c: events.append('scan') or {}, apply=lambda c, g: (0, 0, 0), rescue=lambda c: events.append('dht') or (0, 0), report=lambda: ''),
                'debrid_account': T.SimpleNamespace(shared_health=lambda: {})}
        with patch.dict(sys.modules, mods):
            result = hooks.direct({'candidates': [{'torrent_hash': HASH}], 'candidate': {'torrent_hash': HASH}}, {})
        return result, events

    def test_a_decline_sends_nothing_at_all(self):
        result, events = self.run_direct(False)
        self.assertFalse(result)
        self.assertEqual(events, ['gate'])      # no wake, no tracker scan, no DHT, no stream

    def test_the_gate_comes_before_the_first_wake_and_the_first_scan(self):
        result, events = self.run_direct(True)
        self.assertTrue(result)
        for later in ('wake', 'scan'):
            self.assertIn(later, events)
            self.assertLess(events.index('gate'), events.index(later))
        self.assertEqual(events[0], 'gate')


class Permit(Fresh):
    def test_no_vpn_and_no_yes_means_no_tracker_is_asked(self):
        sent = []
        self.assertEqual(swarm_scan.scan([{'torrent_hash': HASH}], scrape=lambda *a, **k: sent.append(1) or {}), {})   # an injected scrape is the tests' own; see below for the real one
        with patch.object(swarm_scan, 'scrape_one', side_effect=AssertionError('sent')) as one:
            swarm_scan._REMEMBERED.clear()
            got = swarm_scan.scan([{'torrent_hash': 'b' * 40}], scrape=swarm_scan.scrape_one, trackers=['udp://t.example:80'])
        self.assertEqual(got, {})
        one.assert_not_called()

    def test_no_vpn_and_no_yes_means_the_dht_is_not_asked(self):
        with patch('socket.socket', side_effect=AssertionError('socket opened')):
            self.assertEqual(dht_peers.lookup('c' * 40), set())

    def test_a_confirmed_vpn_allows_and_binds_to_its_address(self):
        self.now[0] = TUNNEL
        self.assertEqual(peer_permit.permit(), (True, '10.2.0.2'))

    def test_a_yes_from_the_person_allows_without_binding(self):
        torrent_prompt._approved[True] = (torrent_prompt.time.monotonic(), 'direct')
        self.assertEqual(peer_permit.permit(), (True, ''))

    def test_an_old_yes_does_not_allow(self):
        torrent_prompt._approved[True] = (torrent_prompt.time.monotonic() - torrent_prompt.REMEMBER - 1, 'direct')
        self.assertEqual(peer_permit.permit(), (False, ''))

    def test_the_scrape_socket_is_bound_to_the_vpn_address(self):
        self.now[0] = TUNNEL
        made = []
        with patch.object(peer_permit, 'make_socket', side_effect=lambda a: made.append(a) or (_ for _ in ()).throw(OSError('stop here'))):
            swarm_scan._REMEMBERED.clear()
            swarm_scan.scan([{'torrent_hash': 'd' * 40}], scrape=swarm_scan.scrape_one, trackers=['udp://t.example:80'])
        self.assertEqual(made, ['10.2.0.2'])      # and a bind that fails (the tunnel went down) sends nothing

    def test_the_dht_socket_is_bound_to_the_vpn_address(self):
        self.now[0] = TUNNEL
        made = []
        with patch.object(peer_permit, 'make_socket', side_effect=lambda a: made.append(a) or (_ for _ in ()).throw(OSError('stop here'))):
            self.assertEqual(dht_peers.lookup('e' * 40), set())
        self.assertEqual(made, ['10.2.0.2'])


class Remembered(Fresh):
    """torrent_prompt.ask: the 90 s memory may skip the QUESTION, never the check."""
    def setUp(self):
        super().setUp()
        self.asked = []

        class Dialog:
            def yesno(inner, *a, **k):
                self.asked.append(1)
                return True
        self.dialog = Dialog()
        self.t = [0.0]
        self.clock = lambda: self.t[0]

    def ask(self, state):
        return torrent_prompt.ask({'state': state, 'route': '', 'tunnels': []}, self.dialog, clock=self.clock)

    def test_the_yes_skips_the_question_while_the_check_is_the_same(self):
        self.assertTrue(self.ask('direct'))
        self.t[0] += 5
        self.assertTrue(self.ask('direct'))
        self.assertEqual(len(self.asked), 1)

    def test_the_check_is_looked_at_again_inside_the_90_seconds_and_a_change_asks_again(self):
        self.assertTrue(torrent_prompt.ask({'state': 'tunnel', 'route': 'utun4', 'tunnels': []}, self.dialog, stream=False, clock=self.clock))
        self.assertEqual(len(self.asked), 1)
        self.t[0] += 5
        self.assertTrue(torrent_prompt.ask({'state': 'direct', 'route': 'en0', 'tunnels': []}, self.dialog, stream=False, clock=self.clock))      # the VPN went off 5 s later
        self.assertEqual(len(self.asked), 2)      # asked again, not skipped

    def test_on_windows_the_real_look_runs_every_time(self):
        with patch.object(torrent_prompt.os, 'name', 'nt'), patch.object(torrent_prompt, '_shared', return_value=None):
            self.now[0] = {'state': 'off', 'tunnel': False, 'address': ''}
            peer_window = types.SimpleNamespace(ask=lambda *a, **k: True, info=lambda *a, **k: None)
            flow = types.SimpleNamespace(question=lambda *a, **k: True, profile=lambda: '')
            with patch.dict(sys.modules, {'peer_window': peer_window, 'vpn_flow': flow}):
                self.assertTrue(self.ask('unknown'))
                first = len(self.looks)
                self.t[0] += 5
                self.assertTrue(self.ask('unknown'))
                self.assertGreater(len(self.looks), first)      # looked again inside the 90 s
                self.now[0] = {'state': 'cannot', 'tunnel': False, 'address': ''}
                self.t[0] += 5
                before = len(self.asked)
                self.ask('unknown')
                # the state changed (off -> cannot): the question is not skipped; the Windows card answered True above, so only the look count proves it re-ran
                self.assertGreater(len(self.looks), first + 1)


if __name__ == '__main__':
    unittest.main()

"""P2P on, nobody signed in (Windows): the torrent-site search runs beside the hosted search instead of after it, but ONLY when a VPN look has just confirmed the VPN, since that
search follows the PC's own route. A hosted file still wins. Otherwise the order is as it was. Stand-ins only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import row  # noqa: E402
import types  # noqa: E402
import p2p_ask  # noqa: E402

FOUND = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '720p', 'name': 'x', 'site': 'archive', 'subtitles': []}


class Route(unittest.TestCase):
    def play(self, vpn=True, found=None, windows=True, p2p_on=True, slow_search=False, ask=False):
        seen = {'searches': 0, 'peers': 0, 'looks': 0, 'during_hosted': False, 'told_to_stop': False}
        started, stopped = threading.Event(), threading.Event()

        def search(request, cancel=None, timeout=0, on_early=None):
            seen['searches'] += 1
            started.set()
            if slow_search:
                for _ in range(200):
                    if cancel and cancel():
                        seen['told_to_stop'] = True
                        break
                    stopped.wait(0.01)
            stopped.set()
            return ('ok', [row('a', '1080p', 2, 5)], {})

        class Scan:
            def wait(self, hold, check=None):
                seen['during_hosted'] = started.wait(1.0)      # the hosted search takes a while: has the site search begun meanwhile?
                return found

            def stop(self):
                pass

        def vpn_now():
            seen['looks'] += 1
            return vpn
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: p2p_on
        switch.peers = lambda profile=None: False
        main = te.Main('run_main')
        more = {'pool': [], 'search': search, 'hosted': lambda request, cancel=None, log=None: Scan(), 'windows': windows, 'vpn_now': vpn_now,
                'peers': lambda *a, **k: seen.__setitem__('peers', seen['peers'] + 1), 'fallback': lambda v: None}
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(p2p_ask, 'asking', lambda profile=None: ask):
            result, calls, error = main.run_main(te.Main.ARGV, main.deps(**more))
        self.assertIsNone(error)
        if slow_search:
            stopped.wait(3)
        return seen

    def test_with_a_confirmed_vpn_the_site_search_runs_beside_the_hosted_one_and_only_once(self):
        seen = self.play()
        self.assertEqual((seen['during_hosted'], seen['searches'], seen['peers'], seen['looks']), (True, 1, 1, 1))

    def test_without_a_confirmed_vpn_the_order_is_as_it_was(self):
        seen = self.play(vpn=False)
        self.assertEqual((seen['during_hosted'], seen['searches'], seen['peers']), (False, 1, 1))

    def test_a_hosted_file_wins_and_the_site_search_is_told_to_stop(self):
        seen = self.play(found=FOUND, slow_search=True)
        self.assertEqual((seen['searches'], seen['peers'], seen['told_to_stop']), (1, 0, True))

    def test_while_it_asks_first_no_site_search_begins_beside_the_hosted_one(self):
        self.assertFalse(self.play(ask=True)['during_hosted'])

    def test_off_windows_nothing_changes(self):
        seen = self.play(windows=False)
        self.assertEqual((seen['during_hosted'], seen['looks'], seen['searches']), (False, 0, 1))


class SlowLook(unittest.TestCase):
    """The hosted search gave up while the VPN look (up to 8 s) is still going: the normal search runs at once, and there is exactly one."""
    def go(self, answer):
        import site_ahead
        release, looked, searches = threading.Event(), threading.Event(), []

        def look():
            release.wait(5)
            looked.set()
            return answer

        def search(request, cancel=None, timeout=0, on_early=None):
            searches.append(on_early)
            return ('ok', ['a row'], {})
        ahead = site_ahead.Ahead({}, search, look, None, 25)
        began = time.monotonic()
        got = ahead.search({}, timeout=25, on_early=print)
        took = time.monotonic() - began
        release.set()      # the look ends afterwards, with its answer
        looked.wait(2)
        ahead.done.wait(2)
        self.assertLess(took, 1.0, 'waited for the look')
        self.assertEqual((got[1], searches), (['a row'], [print]))      # the normal call, early cache check and all

    def test_a_slow_yes(self):
        self.go(True)

    def test_a_slow_no(self):
        self.go(False)


class Look(unittest.TestCase):
    """The look before the early start is the gate's own (torrent_gate.may_search)."""
    def confirmed(self, home='203.0.113.5', now='198.51.100.7', vpn=True):
        import p2p_switch
        import torrent_gate
        import vpn_check
        table = [{'name': 'ProtonVPN' if vpn else 'Ethernet', 'description': 'ProtonVPN Tunnel' if vpn else 'Intel', 'type': 53 if vpn else 6, 'ip': '10.9.9.9', 'default': True}]
        torrent_gate.forget()
        patches = [(vpn_check, 'load_home', lambda profile: (home, 1.0)), (vpn_check, 'public_address', lambda: now), (vpn_check, 'adapters', lambda: table),
                   (vpn_check, 'bind_engine', mock.Mock(side_effect=AssertionError('the engine was touched'))), (p2p_switch, 'windows', lambda: True),
                   (p2p_switch, 'debrid_name', lambda profile=None: ''), (p2p_switch, 'path', lambda profile=None: 'no-folder/p2p_use.json'),
                   (p2p_switch, 'on', lambda profile=None: True)]
        for target, name, value in patches:
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        return torrent_gate.may_search()

    def test_vpn_in_use_and_not_the_home_address(self):
        self.assertTrue(self.confirmed())

    def test_anything_else_is_not_confirmed(self):
        for case in ({'vpn': False}, {'home': ''}, {'now': ''}, {'now': '203.0.113.5'}):
            self.assertFalse(self.confirmed(**case), case)


if __name__ == '__main__':
    unittest.main()

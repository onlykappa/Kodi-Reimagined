"""The address a TV gets for a film on this PC (Sir, 2027-01-01, Windows 242, Proton on, Apple TV: "the TV took the video" and then asked for it 0 times in 80 s: it had been given the VPN's
own address). Made-up cards and a made-up route table; nothing is asked from the network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ipaddress
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import airplay_client  # noqa: E402
import airplay_hls  # noqa: E402
import airplay_spike as spike  # noqa: E402

WIFI, CABLE, TUNNEL = '192.168.1.20', '192.168.7.20', '10.2.0.2'
TV, TV_CABLE, TV_FAR = '192.168.1.50', '192.168.7.50', '192.168.99.50'
CARD = {WIFI: (71, 'Intel(R) Wi-Fi 6E', True, 35), CABLE: (6, 'Realtek PCIe GbE', True, 25), TUNNEL: (53, 'WireGuard Tunnel', False, 5)}
HOME = [('192.168.1.0/24', WIFI), ('0.0.0.0/0', WIFI)]
VPN = [('192.168.1.0/24', WIFI), ('0.0.0.0/0', TUNNEL)]
TWO = [('192.168.1.0/24', WIFI), ('192.168.7.0/24', CABLE), ('0.0.0.0/0', CABLE)]


class Net(unittest.TestCase):
    def network(self, routes, cards=None):
        """The PC's routes, the most exact one wins; its cards are those of the routes."""
        class Socket(object):
            def __init__(self, *args):
                self.own = None

            def connect(self, target):
                fits = [(ipaddress.ip_network(net).prefixlen, own) for net, own in routes if ipaddress.ip_address(target[0]) in ipaddress.ip_network(net)]
                if not fits:
                    raise OSError('no route')
                self.own = max(fits)[1]

            def getsockname(self):
                return self.own, 50000

            def close(self):
                pass
        cards = [(own,) + CARD[own] for own in dict.fromkeys(own for _, own in reversed(routes))] if cards is None else cards
        for patcher in (mock.patch.object(spike.socket, 'socket', Socket), mock.patch.object(spike, 'cards', lambda: cards, create=True)):
            patcher.start()
            self.addCleanup(patcher.stop)
        if hasattr(spike, 'found'):
            spike.found([])
            self.addCleanup(spike.found, [])


class TheWay(Net):
    def test_with_a_vpn_the_tv_gets_the_home_address_known_or_not(self):
        self.network(VPN)
        self.assertEqual(spike.local_address(), WIFI)
        self.assertEqual(spike.local_address(TV), WIFI)

    def test_without_a_vpn_it_is_what_it_was(self):
        self.network(HOME)
        self.assertEqual((spike.local_address(), spike.local_address(TV), spike.local_address(TV_FAR)), (WIFI, WIFI, WIFI))

    def test_two_cards_the_one_the_tv_is_on(self):
        self.network(TWO)
        self.assertEqual(spike.local_address(), CABLE)      # no TV yet: as before
        self.assertEqual(spike.local_address(TV), WIFI)
        self.assertEqual(spike.local_address(TV_CABLE), CABLE)

    def test_a_tv_in_another_range_never_gets_the_tunnel(self):
        self.network(VPN)
        self.assertEqual(spike.local_address(TV_FAR), WIFI)

    def test_an_openvpn_card_says_it_is_ethernet_and_is_a_tunnel_all_the_same(self):
        self.network(VPN, [(TUNNEL, 6, 'TAP-ProtonVPN Windows Adapter V9', True, 1), (WIFI,) + CARD[WIFI]])
        self.assertEqual(spike.local_address(), WIFI)

    def test_a_virtual_network_without_a_way_out_is_not_the_home_network(self):
        self.network(VPN, [('172.20.0.1', 6, 'Hyper-V Virtual Ethernet Adapter', False, 1), (TUNNEL,) + CARD[TUNNEL], (WIFI,) + CARD[WIFI]])
        self.assertEqual(spike.local_address(), WIFI)

    def test_cards_that_cannot_be_read_change_nothing(self):
        self.network(HOME, [])
        self.assertEqual(spike.local_address(), WIFI)
        self.network([])
        self.assertEqual(spike.local_address(), '127.0.0.1')

    def test_the_real_question_about_the_cards_never_raises(self):
        for address, kind, text, gateway, metric in spike.cards():
            self.assertEqual(len(address.split('.')), 4)


class TheSending(Net):
    """The card of Play on TV: the search names the TVs, then one is picked and gets a link."""
    def helper(self, devices):
        sent = []
        replies = []

        class Pipe(object):
            def write(self, text):
                request = json.loads(text)
                sent.append(request)
                replies.append(json.dumps({'ok': True, 'devices': devices} if request['cmd'] == 'scan' else {'ok': True}) + '\n')

            def flush(self):
                pass
        helper = airplay_client.Helper('.', log=self.lines.append)
        helper.process = types.SimpleNamespace(stdin=Pipe(), stdout=types.SimpleNamespace(readline=lambda: replies.pop(0)), poll=lambda: None)
        return helper, sent

    def setUp(self):
        self.lines = []

    def test_after_the_search_every_link_is_made_for_the_network_of_the_tv(self):
        self.network(TWO)
        helper, sent = self.helper([{'id': 'a', 'name': 'Living room', 'address': TV}])
        reply = helper.call({'cmd': 'scan', 'timeout': 6})
        self.assertEqual(reply['devices'], [{'id': 'a', 'name': 'Living room'}])      # the address stays here, the pages never had it
        self.assertEqual(spike.local_address(), WIFI)
        with mock.patch.dict(sys.modules, {'hls_bridge': mock.Mock(), 'sports_hls_proxy': mock.Mock()}):
            bridge = airplay_hls.Bridge('http://example.test/live.m3u8', session=object())
            bridge.start()
        self.assertEqual(bridge.address, WIFI)

    def test_a_link_made_before_the_pick_gets_the_address_for_the_picked_tv(self):
        self.network(TWO)
        with tempfile.TemporaryDirectory() as folder:
            film = Path(folder) / 'film.mp4'
            film.write_bytes(b'film')
            with mock.patch('http.server.ThreadingHTTPServer', lambda *a: types.SimpleNamespace(server_address=('0.0.0.0', 4321), serve_forever=lambda: None)):
                server, url = spike.serve_file(str(film))
        self.assertEqual(url, 'http://%s:4321/video' % CABLE)
        helper, sent = self.helper([{'id': 'a', 'name': 'One', 'address': TV_CABLE}, {'id': 'b', 'name': 'Two', 'address': TV}])
        helper.call({'cmd': 'scan'})
        request = {'cmd': 'start', 'id': 'b', 'url': url}
        helper.call(request)
        self.assertEqual(sent[-1]['url'], 'http://%s:4321/video' % WIFI)
        self.assertEqual(request['url'], url)
        helper.call({'cmd': 'start', 'id': 'a', 'url': url})
        self.assertEqual(sent[-1]['url'], url)

    def test_a_web_link_goes_as_it_is(self):
        self.network(VPN)
        helper, sent = self.helper([{'id': 'a', 'name': 'One', 'address': TV}])
        helper.call({'cmd': 'scan'})
        spike.local_address()
        helper.call({'cmd': 'start', 'id': 'a', 'url': 'https://example.test:8443/film.m3u8?x=1'})
        self.assertEqual(sent[-1]['url'], 'https://example.test:8443/film.m3u8?x=1')

    def test_the_log_says_when_a_vpn_stood_in_the_way_and_never_an_address(self):
        self.network(VPN)
        helper, sent = self.helper([{'id': 'a', 'name': 'One', 'address': TV}])
        helper.call({'cmd': 'scan'})
        helper.call({'cmd': 'start', 'id': 'a', 'url': 'http://%s:1/index.m3u8' % spike.local_address()})
        said = '\n'.join(self.lines)
        self.assertIn('a VPN is on', said)
        for address in (WIFI, TUNNEL, TV):
            self.assertNotIn(address, said)


if __name__ == '__main__':
    unittest.main()

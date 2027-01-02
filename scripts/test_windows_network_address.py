"""System information, "Address on this network" (HOME PC, 2027-01-01: blank on a PC with several network cards, the VPN's address with a VPN on)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import shared_files
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'), str(shared_files.LIB)]
import set_values
import vpn_check


def card(index, ip, kind=6, description='Ethernet card', up=True, metric=25):
    return {'index': index, 'ip': ip, 'type': kind, 'name': 'Card %d' % index, 'description': description, 'up': up, 'metric': metric}


def says(cards, routes):
    return set_values.network_address(SimpleNamespace(_interfaces=lambda: cards, _default_routes=lambda: routes, is_vpn=vpn_check.is_vpn))


class Address(unittest.TestCase):
    LOOP = card(1, '127.0.0.1', 24)
    HOME = card(2, '192.168.1.20')

    def test_the_home_card_is_named_and_its_end_hidden(self):
        self.assertEqual(says([self.LOOP, card(5, '172.20.0.1', description='Hyper-V'), self.HOME, card(3, None)], [(2, 0)]), '192.168.x.x')

    def test_with_a_vpn_it_is_still_the_home_network(self):
        vpn = card(9, '10.2.0.2', 53, 'WireGuard Tunnel', metric=0)
        self.assertEqual(says([vpn, self.LOOP, self.HOME], [(9, 0), (2, 0)]), '192.168.x.x')
        self.assertEqual(says([vpn, self.LOOP, self.HOME], [(9, 0)]), '192.168.x.x')      # the VPN took the home card's route away
        self.assertEqual(says([vpn, self.LOOP], [(9, 0)]), '')

    def test_two_home_cards_the_cheaper_way_out(self):
        self.assertEqual(says([card(3, '10.0.0.5', 71, metric=50), self.HOME], [(3, 0), (2, 0)]), '192.168.x.x')

    def test_not_connected_only_when_no_card_has_an_address(self):
        self.assertEqual(says([self.LOOP, card(3, None), card(4, '169.254.3.4'), card(6, '192.168.1.9', up=False)], []), 'Not connected')

        def broken():
            raise OSError('no answer')
        self.assertEqual(set_values.network_address(SimpleNamespace(_interfaces=broken)), '')


if __name__ == '__main__':
    unittest.main()

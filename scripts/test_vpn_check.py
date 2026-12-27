import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import vpn_check as v  # noqa: E402

HOME, VPN_IP = '203.0.113.48', '198.51.100.7'     # made-up documentation addresses
WIFI = {'name': 'Wi-Fi', 'description': 'Intel(R) Wi-Fi 6 AX201', 'type': 71, 'ip': '192.168.1.20', 'default': True}
WG = {'name': 'proton0', 'description': 'WireGuard Tunnel', 'type': 53, 'ip': '10.2.0.2', 'default': True}


class Check(unittest.TestCase):
    def test_vpn_adapter_words(self):
        self.assertTrue(v.is_vpn(WG))
        self.assertTrue(v.is_vpn({'name': 'Ethernet 2', 'description': 'TAP-Windows Adapter V9'}))
        self.assertFalse(v.is_vpn(WIFI))

    def test_all_three_hold_is_on(self):
        out = v.assess(HOME, VPN_IP, [dict(WIFI, default=False), WG], 'proton0')
        self.assertEqual(out['state'], v.ON)
        self.assertEqual([c[1] for c in out['checks']], [True, True, True])

    def test_vpn_adapter_but_home_address_is_off(self):
        out = v.assess(HOME, HOME, [WG], 'proton0')
        self.assertEqual(out['state'], v.OFF)
        self.assertEqual(out['checks'][1], ('This is your home address', False))

    def test_no_adapter_is_off(self):
        self.assertEqual(v.assess(HOME, HOME, [WIFI], '')['state'], v.OFF)

    def test_engine_bound_to_another_adapter_is_its_own_answer(self):
        out = v.assess(HOME, VPN_IP, [WG, dict(WIFI, default=False)], 'Wi-Fi')
        self.assertEqual((out['state'], out['checks'][-1]), (v.UNBOUND, ('Peer engine not on a VPN adapter', False)))

    def test_engine_following_the_system_is_not_enough(self):
        self.assertEqual(v.assess(HOME, VPN_IP, [WG], '')['state'], v.UNBOUND)

    def test_nothing_saved_and_no_answer(self):
        self.assertEqual(v.assess('', VPN_IP, [WG], 'proton0')['state'], v.UNSAVED)
        self.assertEqual(v.assess(HOME, '', [WG], 'proton0')['state'], v.CANNOT)

    def test_engine_binding_reads_the_settings(self):
        s = {'listen_autodetect_ip': 'false', 'listen_interfaces': 'proton0', 'outgoing_interfaces': ''}
        self.assertEqual(v.engine_binding(s.get), 'proton0')
        self.assertEqual(v.engine_binding(lambda k: 'true' if k == 'listen_autodetect_ip' else ''), '')
        self.assertTrue(v.bound_to('10.2.0.2', WG))

    def test_learn_saves_only_with_the_vpn_off_and_keeps_the_file_local(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(v.learn(folder, [WG], HOME)[0], 'still_on')
            self.assertEqual(v.learn(folder, [WIFI], '')[0], 'failed')
            self.assertEqual(v.load_home(folder), ('', 0.0))
            self.assertEqual(v.learn(folder, [WIFI], HOME)[0], 'saved')
            self.assertEqual(v.load_home(folder)[0], HOME)
            v.forget_home(folder)
            self.assertEqual(v.load_home(folder)[0], '')

    def test_public_address_accepts_only_an_address(self):
        self.assertEqual(v.public_address(get=lambda url: HOME + '\n'), HOME)
        self.assertEqual(v.public_address(get=lambda url: '<html>nope</html>'), '')

    def test_no_address_is_ever_logged(self):
        text = Path(v.__file__).read_text(encoding='utf-8')
        self.assertNotIn('xbmc.log', text)
        self.assertNotIn('print(', text)


if __name__ == '__main__':
    unittest.main()

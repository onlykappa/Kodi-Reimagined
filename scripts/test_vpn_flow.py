import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import vpn_check as vc  # noqa: E402
import vpn_flow as vf  # noqa: E402

HOME, NOW = '203.0.113.48', '198.51.100.7'      # made-up documentation addresses
WIFI = {'name': 'Wi-Fi', 'description': 'Intel Wi-Fi', 'type': 71, 'ip': '192.168.1.20', 'default': True}
WG = {'name': 'proton0', 'description': 'WireGuard Tunnel', 'type': 53, 'ip': '10.2.0.2', 'default': True}


def pen(*answers):
    """A fake show(): the cards it was given, answers taken in turn."""
    seen, queue = [], list(answers)
    def show(mode, props):
        seen.append((mode, dict(props)))
        return queue.pop(0)
    show.seen = seen
    return show


class Flow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = folder.name

    def kw(self, table, address, binding=''):
        return {'table_fn': lambda: table, 'address_fn': lambda: address, 'binding_fn': lambda: binding}

    def read(self, table, address, binding=''):
        return lambda profile, **k: vf.reading(profile, **self.kw(table, address, binding))

    def test_a_confirmed_vpn_shows_no_card_at_all(self):
        vc.save_home(self.profile, HOME)
        show = pen()
        self.assertTrue(vf.question(self.profile, show, read=self.read([WG], NOW, 'proton0')))
        self.assertEqual(show.seen, [])

    def test_a_download_also_binds_the_engine_and_shows_no_card(self):
        vc.save_home(self.profile, HOME)
        written = {}
        read = lambda profile, **k: vf.reading(profile, write_fn=lambda key, value: written.__setitem__(key, value), **self.kw([WG], NOW, ''))
        self.assertTrue(vf.question(self.profile, pen(), read=read, stream=False))
        self.assertEqual(written.get('listen_interfaces'), 'proton0')

    def test_vpn_off_says_nothing_was_sent_and_there_is_no_way_on(self):
        vc.save_home(self.profile, HOME)
        show = pen(2)
        self.assertFalse(vf.question(self.profile, show, read=self.read([WIFI], HOME)))
        props = show.seen[0][1]
        self.assertEqual((props['pe.heading'], props['pe.b1'], props['pe.b2']), ('Turn on your VPN', 'Check again', 'Cancel'))
        self.assertIn('Nothing has been sent', props['pe.body'])
        self.assertNotIn('pe.b3', props)
        self.assertNotIn('anyway', ' '.join(props.values()))

    def test_check_again_looks_again_and_back_stops(self):
        vc.save_home(self.profile, HOME)
        show = pen(1, 0)
        self.assertFalse(vf.question(self.profile, show, read=self.read([WIFI], HOME)))
        self.assertEqual(len(show.seen), 2)

    def test_nothing_saved_offers_the_scan_then_checks_again(self):
        reads = {'table': [WIFI], 'addr': HOME}
        read = lambda profile, **k: vf.reading(profile, table_fn=lambda: reads['table'], address_fn=lambda: reads['addr'], binding_fn=lambda: '')
        show = pen(1, 1, 1, 0)          # Scan home network -> My VPN is off -> Done -> Turn on your VPN: Back
        learn = vf.learn
        vf.learn = lambda profile, show_, **k: learn(profile, show_, table_fn=lambda: reads['table'], address_fn=lambda: reads['addr'])
        try:
            self.assertFalse(vf.question(self.profile, show, read=read))
        finally:
            vf.learn = learn
        self.assertEqual([c[1].get('pe.heading') for c in show.seen][:3], ['One step left', 'Learn your home network', 'Home network saved'])
        self.assertEqual(vc.load_home(self.profile)[0], HOME)

    def test_learn_with_the_vpn_still_on_says_so_and_later_saves_nothing(self):
        show = pen(1, 2)
        self.assertFalse(vf.learn(self.profile, show, table_fn=lambda: [WG], address_fn=lambda: NOW))
        self.assertEqual(show.seen[1][1]['pe.heading'], 'Your VPN still looks on')
        self.assertEqual(vc.load_home(self.profile)[0], '')

    def test_later_on_the_first_card_saves_nothing(self):
        self.assertFalse(vf.learn(self.profile, pen(2), table_fn=lambda: [WIFI], address_fn=lambda: HOME))
        self.assertEqual(vc.load_home(self.profile)[0], '')

    def test_unbound_engine_is_bound_to_the_vpn_adapter_first(self):
        vc.save_home(self.profile, HOME)
        written = {}
        found = vf.reading(self.profile, table_fn=lambda: [WG], address_fn=lambda: NOW, binding_fn=lambda: '', write_fn=written.__setitem__)
        self.assertEqual(found['state'], vc.ON)
        self.assertEqual(written, {'listen_autodetect_ip': 'false', 'listen_interfaces': 'proton0', 'outgoing_interfaces': 'proton0'})
        self.assertEqual(vc.bound_by_app(self.profile), 'proton0')

    def test_a_binding_the_person_chose_is_left_alone(self):
        vc.save_home(self.profile, HOME)
        written = {}
        found = vf.reading(self.profile, table_fn=lambda: [WG], address_fn=lambda: NOW, binding_fn=lambda: 'Wi-Fi', write_fn=written.__setitem__)
        self.assertEqual((found['state'], written), (vc.UNBOUND, {}))

    def test_a_binding_the_app_made_moves_to_a_new_vpn_adapter(self):
        vc.save_home(self.profile, HOME)
        vc.note_bound(self.profile, 'old0')
        written = {}
        found = vf.reading(self.profile, table_fn=lambda: [WG], address_fn=lambda: NOW, binding_fn=lambda: 'old0', write_fn=written.__setitem__)
        self.assertEqual((found['state'], written['listen_interfaces']), (vc.ON, 'proton0'))

    def test_no_binding_is_made_while_the_vpn_is_off(self):
        vc.save_home(self.profile, HOME)
        written = {}
        vf.reading(self.profile, table_fn=lambda: [WIFI], address_fn=lambda: HOME, binding_fn=lambda: '', write_fn=written.__setitem__)
        self.assertEqual(written, {})

    def test_the_engine_is_tied_to_the_vpn_even_before_the_home_network_is_saved(self):
        written = {}
        found = vf.reading(self.profile, table_fn=lambda: [WG], address_fn=lambda: NOW, binding_fn=lambda: '', write_fn=written.__setitem__)
        self.assertEqual(found['state'], vc.UNSAVED)
        self.assertEqual(written['listen_interfaces'], 'proton0')
        written.clear()
        vf.reading(self.profile, table_fn=lambda: [WG], address_fn=lambda: '', binding_fn=lambda: '', write_fn=written.__setitem__)
        self.assertEqual(written.get('outgoing_interfaces'), 'proton0')

    def test_nothing_is_bound_without_a_vpn_adapter_even_when_the_home_is_unsaved(self):
        written = {}
        vf.reading(self.profile, table_fn=lambda: [WIFI], address_fn=lambda: NOW, binding_fn=lambda: '', write_fn=written.__setitem__)
        self.assertEqual(written, {})

    def test_addresses_g_and_forget(self):
        vc.save_home(self.profile, HOME)
        show = pen(3)
        self.assertEqual(vf.addresses(self.profile, show, read=self.read([WG], NOW, 'proton0')), 'forgot')
        props = show.seen[0][1]
        self.assertEqual((props['pe.a1.value'], props['pe.a2.value']), (HOME, NOW))
        self.assertEqual(vc.load_home(self.profile)[0], '')

    def test_addresses_h_same_address_has_no_forget(self):
        vc.save_home(self.profile, HOME)
        show = pen(0)
        vf.addresses(self.profile, show, read=self.read([WIFI], HOME))
        self.assertEqual(show.seen[0][1]['pe.tone'], 'red')
        self.assertNotIn('pe.b3', show.seen[0][1])

    def test_no_card_available_gives_none(self):
        vc.save_home(self.profile, HOME)
        self.assertIsNone(vf.question(self.profile, pen(None), read=self.read([WIFI], HOME)))

    def test_first_start_asks_once_a_day_until_saved_and_never_after(self):
        shown = []
        show = lambda mode, props: (shown.append(props['pe.heading']), 2)[1]       # Later
        self.assertTrue(vf.first_start(self.profile, show, now=1000))
        self.assertFalse(vf.first_start(self.profile, show, now=2000))             # asked a moment ago
        self.assertTrue(vf.first_start(self.profile, show, now=1000 + 90000))      # a day later, still not saved
        vc.save_home(self.profile, HOME)
        self.assertFalse(vf.due(self.profile, now=10 ** 9))                        # an update keeps it and never asks
        self.assertEqual(shown, ['Learn your home network'] * 2)


if __name__ == '__main__':
    unittest.main()

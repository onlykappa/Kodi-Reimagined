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

    def test_vpn_confirmed_shows_card_d_and_cancel_is_the_first_button(self):
        vc.save_home(self.profile, HOME)
        show = pen(2)
        self.assertTrue(vf.question(self.profile, show, read=self.read([WG], NOW, 'proton0')))
        props = show.seen[0][1]
        self.assertEqual((props['pe.tone'], props['pe.b1'], props['pe.b2']), ('green', 'Cancel', 'Stream'))
        self.assertIn('VPN on', props['pe.note'])
        self.assertTrue(props['pe.icon'].startswith('special://skin/extras/icons/'))     # a bare name would draw nothing
        self.assertEqual(props['pe.link'], 'Show addresses ›')

    def test_a_download_gets_the_same_card_with_download_words_and_binds_the_engine(self):
        # PC 2026-12-20: the download question was the plain box, said "cannot tell if a VPN is on" with the VPN up, and Elementum listened on 0.0.0.0.
        vc.save_home(self.profile, HOME)
        written, show = {}, pen(2)
        read = lambda profile, **k: vf.reading(profile, write_fn=lambda key, value: written.__setitem__(key, value), **self.kw([WG], NOW, ''))
        self.assertTrue(vf.question(self.profile, show, read=read, stream=False))
        props = show.seen[0][1]
        self.assertEqual((props['pe.heading'], props['pe.b2']), ('Download this torrent directly?', 'Download'))
        self.assertIn('downloads from other people', props['pe.body'])
        self.assertEqual(written.get('listen_interfaces'), 'proton0')
        self.assertEqual(written.get('outgoing_interfaces'), 'proton0')

    def test_a_download_with_the_vpn_off_says_download_anyway(self):
        vc.save_home(self.profile, HOME)
        show = pen(3)
        self.assertTrue(vf.question(self.profile, show, read=self.read([WIFI], HOME), stream=False))
        self.assertEqual(show.seen[0][1]['pe.b3'], 'Download anyway')

    def test_home_address_is_off_and_cancel_is_the_default(self):
        vc.save_home(self.profile, HOME)
        show = pen(0)
        self.assertFalse(vf.question(self.profile, show, read=self.read([WIFI], HOME)))
        props = show.seen[0][1]
        self.assertEqual((props['pe.heading'], props['pe.b1'], props['pe.b3']), ('Your VPN is off', 'Cancel', 'Stream anyway'))

    def test_check_again_asks_again_and_stream_anyway_goes_on(self):
        vc.save_home(self.profile, HOME)
        self.assertTrue(vf.question(self.profile, pen(2, 3), read=self.read([WIFI], HOME)))

    def test_nothing_saved_offers_set_up_which_learns_then_asks_again(self):
        table = [WIFI]
        reads = {'table': table, 'addr': HOME}
        read = lambda profile, **k: vf.reading(profile, table_fn=lambda: reads['table'], address_fn=lambda: reads['addr'], binding_fn=lambda: '')
        show = pen(2, 1, 1, 0)          # F: Set up -> A: My VPN is off -> B: Done -> F again: Back
        monkey = vf.learn
        vf.learn = lambda profile, show_, **k: monkey(profile, show_, table_fn=lambda: reads['table'], address_fn=lambda: reads['addr'])
        try:
            self.assertFalse(vf.question(self.profile, show, read=read))
        finally:
            vf.learn = monkey
        self.assertEqual([c[1].get('pe.heading') for c in show.seen][:3], ['Stream this torrent directly?', 'Learn your home network', 'Home network saved'])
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
        self.assertIsNone(vf.question(self.profile, pen(None), read=self.read([WG], NOW, 'proton0')))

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

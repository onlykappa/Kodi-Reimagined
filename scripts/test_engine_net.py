"""The peer engine is kept shut until the torrent question has passed (Sir, 2026-12-23). Measured values are in engine_net's docstring (PC log 2026-12-23: defaults = DHT, LSD,
UPnP started and the home address learned 0.4 s after the engine's start; with these settings none of it and only 127.0.0.1)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import engine_net as en  # noqa: E402
import vpn_check as vc  # noqa: E402
import vpn_flow as vf  # noqa: E402

DEFAULTS = {'disable_dht': 'false', 'disable_lsd': 'false', 'disable_upnp': 'false', 'disable_natpmp': 'false', 'autoload_torrents': 'true', 'listen_autodetect_ip': 'true',
            'listen_interfaces': '', 'outgoing_interfaces': '', 'remote_host': '127.0.0.1',
            'internal_dns_server': 'Cloudflare + Google + Quad9 + OpenNameServer.org'}      # Elementum's own defaults, as in the measured settings.xml


class Store:
    def __init__(self, **values):
        self.v = dict(DEFAULTS, **values)
        self.writes = []

    def get(self, key):
        return self.v.get(key, '')

    def put(self, key, value):
        self.writes.append(key)
        self.v[key] = value


class Lock(unittest.TestCase):
    def test_the_engine_starts_with_no_discovery_and_nothing_but_loopback(self):
        s = Store()
        changed = en.lock(s.get, s.put)
        self.assertEqual(len(changed), 11)
        self.assertEqual(s.v['remote_host'], 'localhost')      # the control port on 127.0.0.1 only: with the default '127.0.0.1' Elementum passes no -localHost and the port listens everywhere
        for key in ('disable_dht', 'disable_lsd', 'disable_upnp', 'disable_natpmp'):
            self.assertEqual(s.v[key], 'true')
        self.assertEqual((s.v['listen_autodetect_ip'], s.v['listen_interfaces'], s.v['outgoing_interfaces'], s.v['autoload_torrents']), ('false', '127.0.0.1', '127.0.0.1', 'false'))
        self.assertTrue(en.locked(s.get))

    def test_a_locked_engine_is_left_alone(self):
        s = Store()
        en.lock(s.get, s.put)
        s.writes.clear()
        self.assertEqual(en.lock(s.get, s.put), [])
        self.assertEqual(s.writes, [])

    def test_a_vpn_binding_from_an_earlier_session_is_shut_again_at_the_next_start(self):
        s = Store(listen_interfaces='proton0', outgoing_interfaces='proton0', disable_dht='false')
        en.lock(s.get, s.put)
        self.assertEqual((s.v['listen_interfaces'], s.v['disable_dht']), ('127.0.0.1', 'true'))


class NameLookup(unittest.TestCase):
    """The engine builds its own look-up servers at every start and reload, even with its own DNS off; the default list holds one with no fixed address, whose name it then
    asks the PC's adapters for, past the VPN (PC 2026-12-25). Cloudflare has fixed addresses: nothing to ask. The engine compares the word exactly."""
    def test_one_provider_with_fixed_addresses_in_its_exact_spelling(self):
        s = Store()
        en.lock(s.get, s.put)
        self.assertEqual(s.v['internal_dns_server'], 'Cloudflare')
        self.assertTrue(en.locked(s.get))

    def test_an_install_that_was_shut_already_gets_only_this_one_write(self):
        s = Store()
        en.lock(s.get, s.put)
        s.v['internal_dns_server'] = DEFAULTS['internal_dns_server']
        s.writes.clear()
        self.assertEqual(en.lock(s.get, s.put), ['internal_dns_server'])

    def test_opening_after_the_question_leaves_it(self):
        s = Store()
        en.lock(s.get, s.put)
        for tunnel in (True, False):
            en.open_after_gate(s.get, s.put, tunnel)
        self.assertEqual(s.v['internal_dns_server'], 'Cloudflare')


class Open(unittest.TestCase):
    def locked(self):
        s = Store()
        en.lock(s.get, s.put)
        s.writes.clear()
        return s

    def test_with_a_vpn_only_dht_goes_on_and_the_binding_is_not_touched(self):
        s = self.locked()
        s.v.update(listen_interfaces='proton0', outgoing_interfaces='proton0')      # what vpn_flow.reading wrote
        self.assertEqual(en.open_after_gate(s.get, s.put, True), ['disable_dht'])
        self.assertEqual((s.v['disable_lsd'], s.v['disable_upnp'], s.v['disable_natpmp'], s.v['listen_interfaces']), ('true', 'true', 'true', 'proton0'))

    def test_with_no_vpn_and_the_persons_yes_the_engine_goes_back_to_the_system_route(self):
        s = self.locked()
        en.open_after_gate(s.get, s.put, False)
        self.assertEqual((s.v['disable_dht'], s.v['listen_autodetect_ip'], s.v['listen_interfaces'], s.v['outgoing_interfaces']), ('false', 'true', '', ''))
        self.assertEqual((s.v['disable_lsd'], s.v['disable_upnp'], s.v['disable_natpmp'], s.v['autoload_torrents']), ('true', 'true', 'true', 'false'))      # these never come back on

    def test_a_binding_the_person_chose_is_never_undone(self):
        s = self.locked()
        s.v.update(listen_interfaces='Ethernet', outgoing_interfaces='Ethernet')
        en.open_after_gate(s.get, s.put, False)
        self.assertEqual(s.v['listen_interfaces'], 'Ethernet')


class Relock(unittest.TestCase):
    """Shut again when the last stream or download is over; a download that is still running keeps it open."""
    def setUp(self):
        self.s = Store()
        en.lock(self.s.get, self.s.put)
        en.open_after_gate(self.s.get, self.s.put, False)      # the person said yes, no VPN
        self.rows = []
        self.t = [1000.0]
        self.logs = []
        self.opened = [1000.0]
        self.w = en.Watch(self.s.get, self.s.put, lambda: self.rows, lambda: self.opened[0], clock=lambda: self.t[0], log=self.logs.append)

    def test_a_stream_that_ended_leaves_the_engine_shut(self):
        self.rows = [{'id': 'a', 'status': 'Buffering'}]
        self.t[0] += 300
        self.assertFalse(self.w.poll())      # the stream is running
        self.assertFalse(en.locked(self.s.get))
        self.rows = []                        # the picture closed, its torrent was removed
        self.assertTrue(self.w.poll())
        self.assertTrue(en.locked(self.s.get))
        self.assertEqual(self.s.v['disable_dht'], 'true')
        self.assertEqual(self.s.v['listen_interfaces'], '127.0.0.1')

    def test_a_download_that_is_still_running_stays_open(self):
        self.rows = [{'id': 'a', 'status': 'Finished'}, {'id': 'b', 'status': 'Downloading'}]
        self.t[0] += 600
        self.assertFalse(self.w.poll())
        self.assertFalse(en.locked(self.s.get))
        self.rows[1]['status'] = 'Finished'      # the download completed
        self.assertTrue(self.w.poll())
        self.assertTrue(en.locked(self.s.get))

    def test_a_paused_or_seeding_engine_counts_as_nothing_running(self):
        for state in ('Paused', 'Seeding'):
            en.open_after_gate(self.s.get, self.s.put, False)
            self.rows = [{'id': 'a', 'status': state}]
            self.t[0] += 300
            self.assertTrue(self.w.poll(), state)

    def test_the_state_is_read_by_its_number_the_words_are_in_kodis_language(self):
        for word, code, still in (('Pausado', 8, True), ('Semant', 5, True), ('Finalizado', 4, True), ('Descargando', 3, False), ('Paused', None, True), ('Downloading', None, False)):
            self.assertEqual(en.idle([{'status': word, 'code': code}]), still, word)

    def test_it_is_not_shut_in_the_moments_after_the_question_before_the_first_torrent_is_added(self):
        self.t[0] += 30
        self.assertFalse(self.w.poll())
        self.assertFalse(en.locked(self.s.get))
        self.t[0] += en.GRACE
        self.assertTrue(self.w.poll())

    def test_an_engine_that_does_not_answer_is_shut(self):
        def broken():
            raise OSError('down')
        self.w.torrents = broken
        self.t[0] += 300
        self.assertTrue(self.w.poll())

    def test_a_locked_engine_costs_no_look_at_the_torrents(self):
        en.lock(self.s.get, self.s.put)
        self.w.torrents = lambda: (_ for _ in ()).throw(AssertionError('asked'))
        self.t[0] += 300
        self.assertFalse(self.w.poll())

    def test_the_next_use_goes_through_the_gate_again(self):
        self.t[0] += 300
        self.w.poll()
        self.assertTrue(en.locked(self.s.get))
        en.open_after_gate(self.s.get, self.s.put, False)      # the next question passed
        self.assertFalse(en.locked(self.s.get))


class WithTheVpnFlow(unittest.TestCase):
    def test_a_locked_engine_is_tied_to_the_vpn_adapter_when_a_vpn_is_confirmed(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        vc.save_home(folder.name, '203.0.113.48')
        wg = {'name': 'proton0', 'description': 'WireGuard Tunnel', 'type': 53, 'ip': '10.2.0.2', 'default': True}
        written = {}
        found = vf.reading(folder.name, table_fn=lambda: [wg], address_fn=lambda: '198.51.100.7', binding_fn=lambda: en.LOCKED_BINDING, write_fn=written.__setitem__)
        self.assertEqual(written.get('listen_interfaces'), 'proton0')      # the lock is the app's own binding, so the VPN flow replaces it (a person's own binding it would not)
        self.assertTrue(found['vpn'])


class OrderInTheCode(unittest.TestCase):
    def test_a_decline_opens_nothing(self):
        import elementum_download as ed
        import types
        calls = []
        mods = {'xbmc': types.SimpleNamespace(log=lambda *a: 0, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(notification=lambda *a: 0), NOTIFICATION_INFO=1),
                'cache_tune': types.SimpleNamespace(local_address=lambda: '', interfaces=lambda: []), 'vpn_hint': types.SimpleNamespace(current=lambda *a: {'state': 'direct'}),
                'torrent_prompt': types.SimpleNamespace(ask=lambda *a, **k: False, STREAM_DECLINED=('a', 'b'), DECLINED=('a', 'b'))}
        with patch.dict(sys.modules, mods), patch.object(ed, '_open_engine', side_effect=lambda: calls.append('open')):
            with self.assertRaises(ed.Canceled):
                ed._torrent_gate(stream=True)
        self.assertEqual(calls, [])

    def test_the_download_page_no_longer_starts_the_engine_before_anything_is_asked(self):
        text = (ROOT / 'migration/bundled-bootstrap/download.py').read_text(encoding='utf-8')
        self.assertNotIn('elementum_engine.ensure_here', text)

    def test_the_windows_service_shuts_the_engine_before_elementum_starts_its_daemon(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('engine_net.lock(engine.getSetting, engine.setSetting)', text)
        self.assertLess(text.index('engine_net.lock('), text.index('exit_guard(xbmc, monitor, '))
        self.assertIn('target=engine_net.run', text)      # and the thread that shuts it again


if __name__ == '__main__':
    unittest.main()

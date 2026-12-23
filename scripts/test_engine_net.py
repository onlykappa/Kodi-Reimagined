"""The peer engine is kept shut until the torrent question has passed (Sir, 2026-12-23). Measured values are in engine_net's docstring (PC log 2026-12-23: defaults = DHT, LSD,
UPnP started and the home address learned 0.4 s after the engine's start; with these settings none of it and only 127.0.0.1)."""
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
            'listen_interfaces': '', 'outgoing_interfaces': ''}      # Elementum's own defaults, as in the measured settings.xml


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
        self.assertEqual(len(changed), 8)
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
        self.assertLess(text.index('engine_net.lock('), text.index('exit_guard(xbmc, monitor)'))


if __name__ == '__main__':
    unittest.main()

"""The forwarded port is read from Proton's own log and set only while the engine is tied to Proton. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import calendar
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import engine_net  # noqa: E402
import proton_port  # noqa: E402
import vpn_port  # noqa: E402

NOW = calendar.timegm((2026, 12, 26, 16, 10, 30))
LINE = "%sZ | INFO  | PROCESS.COMM | Received PortForwarding Status 'SleepingUntilRefresh' triggered at '26.12.2026', Port pair %s, expiring in 00:01:00 at 26.12.2026 | {}\n"


def read(*lines):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / 'client-logs.txt'
        file.write_text(''.join(LINE % line for line in lines) + 'another line\n', encoding='utf-8')
        return proton_port.forwarded(str(file), now=NOW)


class Read(unittest.TestCase):
    def test_a_fresh_line_and_the_newest_one_after_the_number_changed(self):
        self.assertEqual(read(('2026-12-26T16:10:17.852', '40000->40000')), 40000)
        self.assertEqual(read(('2026-12-26T16:10:07.1', '40000->40000'), ('2026-12-26T16:10:17.1', '40001->40001')), 40001)

    def test_old_unequal_out_of_range_or_missing_is_no_port(self):
        self.assertIsNone(read(('2026-12-26T16:08:59.0', '40000->40000')))
        self.assertIsNone(read(('2026-12-26T16:10:17.0', '40000->40001')))
        self.assertIsNone(read(('2026-12-26T16:10:07.0', '40000->40000'), ('2026-12-26T16:10:17.0', '80->80')))
        self.assertIsNone(proton_port.forwarded('no/such/file', now=NOW))

    def test_a_file_that_cannot_be_opened_is_no_port(self):
        with patch('builtins.open', side_effect=PermissionError):
            self.assertIsNone(proton_port.forwarded('x', now=NOW))


class Set(unittest.TestCase):
    def open(self, binding, port, **settings):
        settings.update({'listen_interfaces': binding, 'outgoing_interfaces': binding, 'disable_dht': 'true'})
        with patch.object(proton_port, 'forwarded', lambda *a, **k: port):
            engine_net.open_after_gate(lambda k: settings.get(k, ''), settings.__setitem__, True)
        return settings

    def test_with_a_port_on_proton_it_listens_there_and_without_one_it_picks_again(self):
        got = self.open('ProtonVPN', 40000)
        self.assertEqual((got['listen_autodetect_port'], got['listen_port_min'], got['listen_port_max'], got['listen_interfaces']), ('false', '40000', '40000', 'ProtonVPN'))
        self.assertEqual(self.open('ProtonVPN', None, listen_autodetect_port='false')['listen_autodetect_port'], 'true')

    def test_another_vpn_never_gets_protons_port(self):
        got = self.open('wg0', 40000)
        self.assertEqual((got['listen_autodetect_port'], got.get('listen_port_min')), ('true', None))

    def test_an_engine_already_open_keeps_its_port_so_a_running_film_is_not_disturbed(self):
        settings = {'listen_interfaces': 'ProtonVPN', 'disable_dht': 'false', 'listen_autodetect_port': 'false', 'listen_port_min': '40000'}
        with patch.object(proton_port, 'forwarded', lambda *a, **k: 40001):
            engine_net.open_after_gate(lambda k: settings.get(k, ''), settings.__setitem__, True)
        self.assertEqual(settings['listen_port_min'], '40000')

    def test_the_range_is_written_before_it_is_used_and_is_never_empty_between(self):
        writes, settings = [], {'listen_port_min': '6891', 'listen_port_max': '6899', 'listen_autodetect_port': 'true'}

        def put(key, value):
            writes.append(key)
            settings[key] = value
            if settings['listen_autodetect_port'] == 'false':
                self.assertLessEqual(int(settings['listen_port_min']), int(settings['listen_port_max']))
        engine_net.forwarded_port(lambda k: settings.get(k, ''), put, 40000)
        self.assertEqual(writes, ['listen_port_max', 'listen_port_min', 'listen_autodetect_port'])

    def test_the_lock_puts_the_port_back_to_automatic(self):
        settings = {'listen_autodetect_port': 'false'}
        engine_net.lock(lambda k: settings.get(k, ''), settings.__setitem__)
        self.assertEqual(settings['listen_autodetect_port'], 'true')


class Typed(unittest.TestCase):
    def test_typed_beats_found_clearing_goes_back_and_another_vpn_takes_only_the_typed_one(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(proton_port, 'forwarded', lambda *a, **k: 40000):
            self.assertEqual(vpn_port.choose('ProtonVPN', folder), (40000, 'found'))
            vpn_port.save(folder, 50000)
            self.assertEqual(vpn_port.choose('ProtonVPN', folder), (50000, 'typed'))
            self.assertEqual(vpn_port.choose('wg0', folder), (50000, 'typed'))
            for unbound in ('', '127.0.0.1'):
                self.assertEqual(vpn_port.choose(unbound, folder), (None, ''))
            vpn_port.save(folder, None)
            vpn_port.save(folder, None)
            self.assertEqual((vpn_port.choose('ProtonVPN', folder), vpn_port.choose('wg0', folder)), ((40000, 'found'), (None, '')))

    def test_only_1024_to_65535(self):
        self.assertEqual([vpn_port.parse(x) for x in ('1023', '1024', '65535', '65536', '', 'ab', '-5')], [None, 1024, 65535, None, None, None, None])

    def test_without_the_vpn_confirmed_nothing_is_set(self):
        settings = {'listen_interfaces': '', 'outgoing_interfaces': '', 'disable_dht': 'true'}
        with patch.object(vpn_port, 'choose', lambda *a, **k: (50000, 'typed')):
            engine_net.open_after_gate(lambda k: settings.get(k, ''), settings.__setitem__, False)
        self.assertEqual(settings['listen_autodetect_port'], 'true')


if __name__ == '__main__':
    unittest.main()

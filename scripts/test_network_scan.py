import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import struct, sys, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import network_scan as n


def answer(*records):
    out = struct.pack('>HHHHHH', 0, 0x8400, 0, len(records), 0, 0)
    for name, kind, body in records:
        labels = b''.join(bytes([len(p)]) + p.encode() for p in name.split('.')) + b'\x00'
        out += labels + struct.pack('>HHIH', kind, 1, 120, len(body)) + body
    return out


class Scan(unittest.TestCase):
    def test_only_home_network_addresses_count(self):
        self.assertTrue(n.private('192.168.1.40') and n.private('10.0.0.5'))
        self.assertFalse(n.private('8.8.8.8') or n.private('127.0.0.1') or n.private('169.254.3.3') or n.private('nonsense'))

    def test_an_ssdp_answer_is_read_and_a_search_is_not_taken_for_one(self):
        reply = b'HTTP/1.1 200 OK\r\nLOCATION: http://192.168.1.40:9197/dmr\r\nSERVER: SHP, UPnP/1.0\r\nST: urn:schemas-upnp-org:device:MediaRenderer:1\r\nUSN: uuid:x\r\n\r\n'
        got = n.parse_ssdp(reply)
        self.assertEqual((got['location'], got['server']), ('http://192.168.1.40:9197/dmr', 'SHP, UPnP/1.0'))
        self.assertEqual(n.parse_ssdp(n.ssdp_request()), {})

    def test_a_description_gives_name_maker_and_model_and_never_leaves_the_home_network(self):
        xml = b'<root><device><deviceType>urn:schemas-upnp-org:device:MediaRenderer:1</deviceType><friendlyName>[TV] Samsung 7 Series</friendlyName><manufacturer>Samsung Electronics</manufacturer><modelName>QN65Q70</modelName></device></root>'
        self.assertEqual(n.description('http://192.168.1.40:9197/dmr', lambda url: xml), ('[TV] Samsung 7 Series', 'Samsung Electronics', 'QN65Q70', 'MediaRenderer'))
        self.assertEqual(n.description('http://8.8.8.8/x', lambda url: self.fail('read a public address')), ('', '', '', ''))
        self.assertEqual(n.description('http://192.168.1.40/x', lambda url: 1 / 0), ('', '', '', ''))

    def test_an_mdns_answer_gives_names_ports_addresses_and_a_few_keys(self):
        ptr = b'\x0cLiving Room._x\x00'
        data = answer(('_airplay._tcp.local', 12, b'\x0bLiving Room\xc0\x0c'),
                      ('Living Room._airplay._tcp.local', 33, struct.pack('>HHH', 0, 0, 7000) + b'\x03tv1\x05local\x00'),
                      ('tv1.local', 1, bytes([192, 168, 1, 40])),
                      ('Living Room._airplay._tcp.local', 16, b'\x0dmodel=QN65Q70\x08secret=1'))
        rows = n.parse_mdns(data)
        kinds = {r[0] for r in rows}
        self.assertEqual(kinds, {'PTR', 'SRV', 'A', 'TXT'})
        self.assertIn(('A', 'tv1.local', '192.168.1.40'), rows)
        self.assertIn(('SRV', 'Living Room._airplay._tcp.local', '7000 tv1.local'), rows)
        self.assertIn(('TXT', 'Living Room._airplay._tcp.local', 'model=QN65Q70'), rows)     # only model-like keys, never the rest

    def test_garbage_never_raises(self):
        self.assertEqual(n.parse_mdns(b'\x00\x01'), [])
        self.assertEqual(n.parse_ssdp(b'\xff\xfe'), {})

    def test_a_phone_that_refuses_multicast_is_logged_not_fatal(self):
        class Refusing:
            def __init__(self, *a): raise OSError(65, 'No route to host')
        lines = []
        n.scan(lines.append, seconds=0.1, socket_factory=Refusing, phone_ip='192.168.1.10', sweep=lambda hosts: {})
        self.assertTrue(any('SSDP refused' in l for l in lines) and any('mDNS refused' in l for l in lines))


    def test_every_address_on_the_phones_network_is_asked_and_nothing_else(self):
        hosts = n.neighbours('192.168.1.10')
        self.assertEqual((len(hosts), hosts[0], hosts[-1], '192.168.1.10' in hosts), (253, '192.168.1.1', '192.168.1.254', False))
        self.assertEqual(n.neighbours('8.8.8.8'), [])

    def test_a_listening_port_is_found_without_any_thread(self):
        import socket, threading
        server = socket.socket(); server.bind(('127.0.0.1', 0)); server.listen(1)
        port = server.getsockname()[1]
        before = threading.active_count()
        found = n.tcp_sweep(['127.0.0.1'], ports=(port, 1), wait=0.5)
        server.close()
        self.assertEqual(found, {'127.0.0.1': [port]})
        self.assertEqual(threading.active_count(), before)

    def test_a_samsung_tv_is_asked_for_its_name_and_model(self):
        body = b'{"device": {"name": "[TV] Living Room", "modelName": "QN65Q70"}}'
        self.assertEqual(n.samsung_info('192.168.1.40', lambda url: body), ('[TV] Living Room', 'QN65Q70'))
        self.assertEqual(n.samsung_info('192.168.1.40', lambda url: 1 / 0), ('', ''))

    def test_the_whole_scan_logs_a_samsung_found_by_the_sweep(self):
        class Quiet:
            def __init__(self, *a): pass
            def setsockopt(self, *a): pass
            def sendto(self, *a): pass
            def settimeout(self, *a): pass
            def recvfrom(self, *a): raise OSError()
            def close(self): pass
        lines = []
        n.scan(lines.append, seconds=0.1, socket_factory=Quiet, phone_ip='192.168.1.10', sweep=lambda hosts: {'192.168.1.40': [7000, 8001]},
               fetch=lambda url: b'{"name": "[TV] Samsung", "modelName": "QN65Q70"}')
        self.assertTrue(any('ip=192.168.1.40 ports=7000(airplay),8001(samsung-api) samsung_name=[TV] Samsung samsung_model=QN65Q70' in l for l in lines), lines)


if __name__ == '__main__':
    unittest.main()

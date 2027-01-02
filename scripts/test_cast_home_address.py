"""A Chromecast shows a certificate of its own, so the check stays off for it: only for a TV at home, told by the address really connected to. No TV, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import cast  # noqa: E402

HOME = ('10.1.2.3', '172.16.0.9', '172.31.255.1', '192.168.1.50', '169.254.7.7', 'fd12:3456::7', 'fe80::1', 'fe80::1%12', '::ffff:192.168.1.50')
AWAY = ('8.8.8.8', '172.15.0.1', '172.32.0.1', '192.169.0.1', '100.64.0.1', '127.0.0.1', '0.0.0.0', '::1', '::', '2001:db8::1', '::ffff:8.8.8.8', 'tv.local', '192.168.1', '')


class Raw:
    def __init__(self, peer):
        self.peer, self.closed, self.sent = peer, False, []

    def getpeername(self):
        if isinstance(self.peer, OSError):
            raise self.peer
        return (self.peer, 8009)

    def sendall(self, data):
        self.sent.append(data)

    def close(self):
        self.closed = True


class HomeOnly(unittest.TestCase):
    def ask(self, host, peer):
        """(connection, how often TLS was started)"""
        raw = Raw(peer)
        with mock.patch.object(cast.socket, 'create_connection', return_value=raw), \
                mock.patch.object(cast.ssl.SSLContext, 'wrap_socket', return_value='tls') as wrap:
            try:
                self.assertEqual(cast._cast_socket(host), 'tls')
            except OSError as error:
                self.assertNotIn(host, str(error))
        return raw, wrap.call_count

    def test_a_tv_at_home_is_asked(self):
        for peer in HOME:
            with self.subTest(peer=peer):
                raw, started = self.ask(peer, peer)
                self.assertEqual((raw.closed, started), (False, 1))

    def test_any_other_address_gets_nothing(self):
        for peer in AWAY + (OSError('gone'),):
            with self.subTest(peer=peer):
                raw, started = self.ask('192.168.1.50', peer)      # what was asked for does not count
                self.assertEqual((raw.closed, started, raw.sent), (True, 0, []))

    def test_a_name_that_leads_home_counts_by_its_address(self):
        self.assertEqual(self.ask('tv.made.test', '192.168.1.50')[1], 1)
        self.assertEqual(self.ask('tv.made.test', '8.8.8.8')[1], 0)


if __name__ == '__main__':
    unittest.main()

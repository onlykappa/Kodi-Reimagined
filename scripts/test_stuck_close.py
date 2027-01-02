"""Windows: Stop does not wait for a film's server (Kodi hung for more than 6 minutes, 2026-12-30)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ctypes
import http.server
import os
import select
import socket
import sys
import threading
import time
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))

import stuck_close  # noqa: E402

FILM = 'https://files.example/film.mkv|User-Agent=x'


class Look(unittest.TestCase):
    def setUp(self):
        self.now, self.on, self.address, self.answers, self.cuts, self.lines = 0.0, True, FILM, True, [], []
        self.count = 1

        def cutter(only, every):
            self.cuts.append((self.now, 'every' if every else only))
            return self.count
        self.watch = stuck_close.Watch(lambda: (self.on, self.address if self.on else ''), lambda: self.answers, cutter,
                                       lambda host: {'1.2.3.4'}, lambda: self.now, self.lines.append, lambda work: work())

    def pass_(self, seconds):
        for _ in range(int(seconds / 0.5)):
            self.watch.look()
            self.now += 0.5

    def test_a_film_that_is_over_and_a_window_that_stands_still(self):
        self.pass_(5)
        self.on = self.answers = False
        began = self.now
        self.pass_(3)
        self.assertEqual(self.cuts[0], (began + 1.0, {'1.2.3.4'}))      # one second, not minutes
        self.assertGreater(len(self.cuts), 2)      # Kodi asks again: cut again
        self.assertEqual(self.watch.again(), 1)
        self.answers = True
        self.pass_(1)
        self.assertIn('answers again', self.lines[0])
        self.assertIsNone(self.watch.again())
        done = len(self.cuts)
        self.pass_(5)
        self.assertEqual(len(self.cuts), done)

    def test_the_next_film_that_opens_is_not_cut(self):
        """Laptop, 2026-12-31: Kodi closed the first film at last and opened the next 0.1 s later, between two looks. The quick cuts went on, and its kept link failed with an SSL error."""
        self.pass_(5)
        self.on = self.answers = False
        self.pass_(6)
        self.assertEqual(self.watch.again(), 1)
        done, self.on = len(self.cuts), True      # the window has not been asked again yet
        self.assertIsNone(self.watch.again())
        self.pass_(5)      # and the window may stay busy while it opens
        self.assertEqual(len(self.cuts), done)
        self.assertEqual(len(self.lines), 1)
        self.answers = True
        self.pass_(1)
        self.on = self.answers = False      # that one hangs later: it is seen again from the start
        began = self.now
        self.pass_(3)
        self.assertEqual(self.cuts[done][0], began + 1.0)

    def test_nothing_is_cut_while_kodi_answers(self):
        self.pass_(20)
        self.on = False
        self.pass_(20)
        self.assertIsNone(self.watch.again())
        self.assertEqual(self.cuts, [])

    def test_a_short_pause_of_the_window_is_no_reason(self):
        self.pass_(2)
        self.answers = False
        self.pass_(2)      # it still plays: a page that loads
        self.answers = True
        self.pass_(1)
        self.assertEqual(self.cuts, [])

    def test_a_film_that_plays_is_never_cut(self):
        """The skin loads again, or the PC wakes up: the window is busy for long, and the film goes on."""
        self.pass_(2)
        self.answers = False
        self.pass_(60)
        self.assertEqual(self.cuts, [])
        self.on = False      # and now it is stopped
        self.pass_(3)
        self.assertEqual(self.cuts[0], (63.0, {'1.2.3.4'}))

    def test_a_busy_page_after_the_film_is_closed_is_not_its_doing(self):
        self.pass_(2)
        self.on = False
        self.pass_(1)
        self.answers = False
        self.pass_(20)
        self.assertEqual(self.cuts, [])

    def test_a_film_that_hangs_while_kodi_opens_it(self):
        """The window stood still before the film had an address."""
        self.on = self.answers = False
        self.pass_(3)
        self.assertEqual(self.cuts, [])      # no film of the web: not ours
        self.on = True
        self.pass_(4)
        self.assertEqual(self.cuts, [])
        self.on = False
        self.pass_(2)
        self.assertEqual(self.cuts[0][1], {'1.2.3.4'})

    def test_a_server_at_an_address_nobody_told_us(self):
        self.pass_(2)
        self.on = self.answers = False
        self.count = 0
        self.pass_(3)
        self.assertEqual(self.cuts[-1][1], 'every')

    def test_films_of_this_pc_do_not_count(self):
        self.address = 'http://localhost/film.mkv'
        self.pass_(2)
        self.on = self.answers = False
        self.pass_(10)
        self.assertEqual(self.cuts, [])

    def test_a_film_through_our_own_server_is_cut_there_alone_and_later(self):
        """Our server waits for a silent host: Kodi stood still for 57.7 s (laptop, 2026-12-31)."""
        self.address, self.watch.find = 'http://127.0.0.1:50000/film.mkv', stuck_close.addresses
        self.pass_(2)
        self.on = self.answers = False
        began, self.count = self.now, 0
        self.pass_(10)
        self.assertEqual(self.cuts[0], (began + 3.0, {'127.0.0.1:50000'}))
        self.assertNotIn('every', [what for _, what in self.cuts])

    def test_the_server_of_an_address(self):
        for address, host in ((FILM, 'files.example'), ('http://127.0.0.1:1/a', '127.0.0.1:1'), ('http://127.0.0.1/a', ''), ('http://localhost/a', ''), ('C:\\a.mkv', ''), ('plugin://a/b', ''), ('', ''), (None, '')):
            self.assertEqual(stuck_close.web_host(address), host)


class Wired(unittest.TestCase):
    def test_the_service_starts_it_and_the_45_second_rule_leaves_python_free(self):
        """Player.stop() waits inside Kodi with Python locked: nothing of ours could cut then (130 s without one line from Python in the test Kodi)."""
        service = shared_files.BOOT.parent / 'windows/service.kodi.windows.bootstrap/next_after.py'
        self.assertIn('stuck_close.start(xbmc, xbmc.Monitor(),', service.read_text(encoding='utf-8'))
        import stream_recovery
        self.assertIn("stop=lambda: __import__('p2p_leave').first(xbmc, own=True) or player.stop()", open(stream_recovery.__file__, encoding='utf-8').read())


    def test_an_error_in_it_does_not_stop_the_next_episode(self):
        sys.path.insert(0, str(shared_files.BOOT.parent / 'windows/service.kodi.windows.bootstrap'))
        import next_after
        lines = []
        with mock.patch.object(next_after, 'run', lambda *a: None), mock.patch.object(next_after, 'watch_stream', lambda *a: None), \
                mock.patch.object(stuck_close, 'start', side_effect=OSError), mock.patch.object(sys, 'path', list(sys.path)):
            self.assertIsNotNone(next_after.start(mock.Mock(), None, shared_files.BOOT, lines.append))
        self.assertIn('not started (OSError)', lines[0])


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Cut(unittest.TestCase):
    def test_what_windows_has_not_answered_stays_in_memory(self):
        """It writes its answer there: 300 cuts later that must still be ours."""
        waits = ((ctypes.c_size_t * 2)(stuck_close.PENDING), None)
        with mock.patch.object(stuck_close, '_ASKED', [waits]):
            for _ in range(300):
                self.assertFalse(stuck_close._abort(0))      # no such connection: refused at once
            self.assertIn(waits, stuck_close._ASKED)
            self.assertLess(len(stuck_close._ASKED), 3)

    def test_a_read_from_a_server_that_drips_or_says_nothing_ends(self):
        for drips in (True, False):
            self.reading(drips)

    def reading(self, drips):
        class Drip(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                try:
                    for _ in range(100):
                        self.wfile.write(b'x' if drips else b'')
                        time.sleep(0.2)
                except OSError:
                    pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Drip)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        reader = socket.create_connection(server.server_address)
        self.addCleanup(reader.close)
        reader.sendall(b'GET / HTTP/1.0\r\n\r\n')
        ended = threading.Event()

        def read():      # as curl reads: it waits for the socket to have something
            try:
                while select.select([reader], [], [], 20)[0] and reader.recv(100):
                    pass
            except OSError:
                pass
            ended.set()
        threading.Thread(target=read, daemon=True).start()
        self.assertFalse(ended.wait(1))
        mine = [row for row in stuck_close.connections() if row[0] == reader.fileno()]
        there = '127.0.0.1:%d' % server.server_address[1]
        self.assertEqual(mine, [(reader.fileno(), there)])
        self.assertEqual(stuck_close.cut(every=True, rows=mine), 0)      # what runs on this PC is never cut unasked
        self.assertEqual(stuck_close.cut({'127.0.0.1:1'}, rows=mine), 0)      # another one of this PC
        self.assertEqual(stuck_close.cut({there}, rows=mine), 1)
        self.assertTrue(ended.wait(2))

    def test_a_server_that_does_not_answer_the_connection(self):
        reader = socket.socket()
        self.addCleanup(reader.close)
        reader.setblocking(False)
        reader.connect_ex(('10.255.255.1', 80))      # an address nobody has: the connection is never made
        number, port = reader.fileno(), reader.getsockname()[1]
        mine = [row for row in stuck_close.connections() if row[0] == number]
        if not mine or select.select([], [], [reader], 0.3)[2]:
            self.skipTest('this network refuses the address at once')
        self.assertTrue(stuck_close._connecting(number))
        self.assertEqual(stuck_close.cut({'10.255.255.1'}, rows=mine), 1)
        self.assertNotEqual(reader.getsockname()[1], port)      # another connection under the same number
        self.assertTrue(select.select([reader], [], [], 2)[0])      # and whoever waits for it is told at once
        self.assertRaises(OSError, reader.recv, 1)

    def test_a_program_without_a_kodi_window_cuts_nothing(self):
        self.assertTrue(stuck_close.Window().answers())


if __name__ == '__main__':
    unittest.main()

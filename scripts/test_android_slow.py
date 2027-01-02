"""The emulator round's last step (android_slow.py) with its real server and a made-up Kodi that reads as Kodi 21.3 does: here a jump really waits for 50 bytes a second."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import socket
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path

import android_slow as slow

PICTURES, EVERY, SIZE = 90, 5, 40000      # one picture a second, a full one every 5, so the first after 15 s is number 15


def box(kind, body):
    return struct.pack('>I4s', len(body) + 8, kind) + body


def table(kind, numbers, form='I', before=b''):
    return box(kind, bytes(4) + before + b''.join(struct.pack('>' + form, n) for n in numbers))


def mp4():
    """An index before the pictures, as in the round's own film; three pictures in a chunk and a strange track before the video."""
    def moov(first):
        full = range(1, PICTURES + 1, EVERY)
        chunks = [first + n * SIZE for n in range(0, PICTURES, 3)]
        stbl = (table(b'stts', [1, PICTURES, 1000]) + table(b'stss', [len(full), *full]) + table(b'stsc', [1, 1, 3, 1]) + table(b'stsz', [0, PICTURES] + [SIZE] * PICTURES)
                + table(b'stco', [len(chunks), *chunks]))
        hdlr = lambda kind: box(b'hdlr', bytes(8) + kind + bytes(13))
        mdhd = box(b'mdhd', bytes(12) + struct.pack('>II', 1000, PICTURES * 1000) + bytes(4))
        return box(b'moov', box(b'mvhd', bytes(100)) + box(b'trak', box(b'mdia', mdhd + hdlr(b'soun'))) + box(b'trak', box(b'mdia', mdhd + hdlr(b'vide') + box(b'minf', box(b'stbl', stbl)))))
    start = box(b'ftyp', b'isom' + bytes(12))
    first = len(start) + len(moov(0)) + 8
    return start + moov(first) + box(b'mdat', b''.join(bytes([n]) * SIZE for n in range(PICTURES))), first


BEFORE = ', 6.3 s of it before Player.stop() was called'


class Player:
    """Kodi as far as this needs it. A reader takes the film over one connection; after a jump less than 32 KB ahead it waits for the bytes there and hears no Stop (CurlFile.cpp)."""
    def __init__(self, server, freezes=True, far=False, second=15.0):
        self.port, self.freezes, self.far, self.second = server.server_port, freezes, far, second
        self.film, self.frozen, self.at, self.lives, self.begun = None, False, 0.0, True, 0
        self.kept, self.python_locked, self.said = [], None, None

    def connect(self, byte):
        link = socket.create_connection(('127.0.0.1', self.port), timeout=5)
        link.sendall(b'GET /%s HTTP/1.1\r\nHost: x\r\nRange: bytes=%d-\r\n\r\n' % (self.kind.encode(), byte))
        while b'\r\n\r\n' not in link.recv(4096):
            pass
        return link

    def builtins(self, *commands):
        if commands[0].startswith('PlayMedia'):
            self.kind, self.moves, self.at, self.stop, self.got = commands[0].rsplit('/', 1)[1][:-1], True, 5.0, False, 0
            self.connect(0).close()      # Kodi opens a film twice and closes one of the two
            self.link = self.film = self.connect(0)
            threading.Thread(target=self.read, args=(self.link,), daemon=True).start()

    def read(self, link):
        try:
            while part := link.recv(1 << 16):
                self.got += len(part)
        except OSError:
            pass

    def rpc(self, method, params):
        if self.frozen or not self.lives:
            raise socket.timeout('timed out')
        if method == 'Player.GetProperties':
            return {'cachepercentage': self.got * 100 / slow.Film.path_on_disk.stat().st_size}
        if method == 'Player.Stop':
            self.end()
        if method == 'Player.Seek':
            time_ = params['value']['time']
            self.at, self.moves = time_['minutes'] * 60 + time_['seconds'] + time_['milliseconds'] / 1000, False
            if self.far or self.kind.startswith(('silent', 'dying')):      # another place: Kodi asks anew
                old, self.link = self.link, None
                old.close()
                size = slow.Film.path_on_disk.stat().st_size
                self.link = self.film = self.connect(int(size * (.9 if self.far else .6)))
                self.moves = self.far

    def seconds_in(self, player):
        if self.film is None:
            raise RuntimeError('no player')
        self.at += .3 if self.moves else 0
        return self.at

    def video(self):
        return None if self.film is None else 1

    def end(self):
        if self.film:
            self.film.close()
        self.film, self.frozen = None, False

    def press(self, way):
        slow_place = not self.kind.startswith('fast')
        if slow_place and self.freezes:
            self.frozen = True
            self.python_locked = 'script' in way
        else:
            self.end()

    def alive(self):
        return self.lives

    def fresh(self):
        self.begun += 1
        self.lives = True
        self.end()

    def beat(self, name):
        pass

    def python(self, name):
        return .5

    def ran(self, way):
        return way

    def now(self):
        return 100.0

    def stop_said(self):
        """0.2 s to begin, 6 s of imports, 0.1 s in first(), and Player.stop() comes back unless Kodi froze."""
        return self.said if self.said is not None else '100.20 stop\n106.20 imported\n106.30 Player.stop()\n' + ('' if self.frozen else '106.40 done\n')

    def keep(self, name):
        self.kept.append(name)


class SlowServer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'h264.mp4'
        data, self.first = mp4()
        self.path.write_bytes(data)
        self.server, self.second = slow.server(self.path)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(setattr, slow.Film, 'over', True)
        self.waits, slow.WAITS = slow.WAITS, {'drips': .5, 'silent': .5, 'dying': .5}
        self.addCleanup(lambda: setattr(slow, 'WAITS', self.waits))

    def run_(self, player, limit=1.5):
        tries = slow.Tries(player, 'http://127.0.0.1:%d' % self.server.server_port, self.second, limit, sleep=lambda s: time.sleep(min(s, .2)))
        return tries.all({})

    def test_the_picture_is_found_in_the_file_itself(self):
        second, byte = slow.key_picture(self.path)
        self.assertEqual((second, byte), (15.0, self.first + 15 * SIZE))
        self.assertEqual(self.path.read_bytes()[byte - 1:byte + 1], bytes([14, 15]))

    def test_the_server_gives_50_bytes_a_second_from_shortly_before_the_picture(self):
        slow.Film.notes = notes = []
        player = Player(self.server)
        player.builtins('PlayMedia(http://x/drips.mp4)')
        held = player.link.getsockname()[1]      # the one of the two that Kodi keeps
        end = time.monotonic() + 20
        while not any(n['what'] == 'slow' and n['link'] == held for n in list(notes)) and time.monotonic() < end:
            time.sleep(.05)
        time.sleep(.4)      # what the server has sent is read
        fast, began = player.got, time.monotonic()
        self.assertAlmostEqual(fast, slow.Film.picture - slow.BEFORE, delta=4200)      # the first of it came with the header
        time.sleep(3)
        self.assertAlmostEqual((player.got - fast) / (time.monotonic() - began), 50, delta=20)      # 32 KB at this pace: 11 minutes
        link = player.connect(slow.Film.picture + 5)      # a read beyond it is not slowed
        beyond = link.getsockname()[1]
        self.assertGreater(len(link.recv(1 << 16)), 1000)
        link.close()
        player.end()
        player.link.close()
        notes = list(notes)
        self.assertEqual([n['byte'] for n in notes if n['what'] == 'asked'], [0, 0, slow.Film.picture + 5])
        seen = lambda port: [n['what'] for n in notes if n['link'] == port and n['what'] != 'gone']
        self.assertEqual(seen(held), ['asked', 'slow'])      # connection by connection: the closed one may reach the slow place too before the server sees that it is closed (GitHub, 2027-01-01)
        self.assertEqual(seen(beyond), ['asked'])

    def test_a_freeze_longer_than_the_limit_is_a_result_and_costs_no_more_than_that(self):
        player, began = Player(self.server), time.monotonic()
        told = self.run_(player)
        for way, _ in slow.WAYS:
            self.assertTrue(told[way]['fast']['says'].startswith('closed after'), told)
            self.assertEqual(told[way]['drips']['says'], 'froze longer than the limit, 1 s' + (BEFORE if 'script' in way else ''))
            self.assertNotIn('silent', told[way])
            self.assertAlmostEqual(told[way]['drips']['read'], (slow.Film.picture - slow.BEFORE) * 100 / self.path.stat().st_size, delta=1)      # the jump waited until Kodi held all of it
            seen = [row.split(' ', 1)[1] for row in told[way]['drips']['server_saw']]
            self.assertEqual(seen[-1], 'Stop')
            self.assertTrue(any(row.startswith('slow at byte') for row in seen), seen)
        self.assertLess(time.monotonic() - began, 25)
        self.assertEqual(player.begun, 1)      # after the first freeze Kodi was begun anew, and nothing after the last
        self.assertEqual(len(player.kept), 4)

    def test_a_stop_that_is_not_held_up(self):
        told = self.run_(Player(self.server, freezes=False))
        for way, _ in slow.WAYS:
            self.assertRegex(told[way]['drips']['says'], r'^closed after 0\.\d s')

    def test_a_missed_place_is_not_shown_and_never_no_freeze(self):
        told = self.run_(Player(self.server, freezes=False, far=True))
        for way, _ in slow.WAYS:
            self.assertIn('not shown: after the jump Kodi asked anew', told[way]['drips']['says'])
            self.assertIn('silent', told[way])      # the second server was tried

    def test_the_second_server_says_nothing_and_shows_the_freeze_too(self):
        class Misses(Player):
            def rpc(self, method, params):
                self.far = getattr(self, 'kind', '').startswith('drips')
                return super().rpc(method, params)
        told = self.run_(Misses(self.server))
        for way, _ in slow.WAYS:
            self.assertTrue(told[way]['drips']['says'].startswith('not shown'))
            self.assertEqual(told[way]['silent']['says'], 'froze longer than the limit, 1 s' + (BEFORE if 'script' in way else ''))

    def test_a_server_that_is_nearly_dead_for_every_connection(self):
        """Row 197: after the jump every new connection drips too, so Kodi's asking anew does not help it. Only this and the comparison are tried."""
        tries = lambda player: slow.Tries(player, 'http://127.0.0.1:%d' % self.server.server_port, self.second, 1.5, sleep=lambda s: time.sleep(min(s, .2)))
        told = tries(Player(self.server, freezes=False)).all({}, ('fast', 'dying'))
        for way, _ in slow.WAYS:
            self.assertEqual(list(told[way]), ['what', 'fast', 'dying'])
            self.assertRegex(told[way]['dying']['says'], r'^closed after 0\.\d s')
        self.assertTrue(tries(Player(self.server)).all({}, ('dying',))[slow.WAYS[0][0]]['dying']['says'].startswith('froze longer'))
        slow.Film.notes, player = [], Player(self.server)
        player.kind = 'dying.mp4'
        link, got, began = player.connect(slow.Film.path_on_disk.stat().st_size // 2), 0, time.monotonic()
        link.settimeout(1)
        while time.monotonic() - began < 2.5:
            got += len(link.recv(4096))
        link.close()
        self.assertTrue(50 <= got <= 200, got)

    def test_a_kodi_that_dies_is_told(self):
        player = Player(self.server)
        press = player.press

        def dies(way):
            press(way)
            player.lives = player.kind.startswith('fast')
        player.press = dies
        self.assertIn('Kodi died', self.run_(player)[slow.WAYS[0][0]]['drips']['says'])

    def test_what_came_before_the_stop_is_no_part_of_the_freeze(self):
        text = '10.50 stop\n12.50 imported\n18.80 Player.stop()\n'
        parts = {'begins': .5, 'imports': 2.0, 'first': 6.3}
        self.assertEqual(slow.script_times(text + '19.00 done\n', 10, 80), dict(parts, stop=.2))
        self.assertEqual(slow.script_times(text, 10, 70), dict(parts, stop=None, open=51.2))      # frozen: 51.2 s, not 60
        self.assertEqual(slow.script_times('', 10, 70), dict.fromkeys(('begins', 'imports', 'first', 'stop')))
        player = Player(self.server)
        player.said = '100.20 stop\n'      # the script hung before its stop: whatever stood still, it was not Player.stop()
        told = self.run_(player)
        self.assertIn('not shown: the script did not reach its stop', told[slow.WAYS[1][0]]['drips']['says'])
        self.assertNotIn('script', told[slow.WAYS[0][0]]['drips'])      # Back has no script

    def test_one_of_two_connections_from_the_same_place_may_end(self):
        """Kodi for Windows, 2026-12-31: both began at byte 0, and the end of the first was taken for the end of the slow one."""
        note = lambda at, what, link, byte: {'at': at, 'what': what, 'link': link, 'byte': byte}
        notes = [note(0, 'asked', 1, 0), note(0, 'asked', 2, 0), note(0, 'gone', 1, 65536), note(3, 'slow', 2, 9000)]
        self.assertEqual(slow.missed('drips', notes, 5), '')
        self.assertIn('closed the slow connection', slow.missed('drips', notes + [note(6, 'gone', 2, 9100)], 5))
        self.assertIn('not slow yet', slow.missed('drips', notes, 2))

    def test_how_long_python_said_nothing(self):
        text = '10.00 beat\n10.50 beat\n19.00 beat\n10.60 stop\n'
        self.assertEqual(slow.longest_silence(text, 19.5), 8.4)
        self.assertEqual(slow.longest_silence('1.0 stop\n1.5 beat\n', 61.5), 60)      # still silent when the limit was reached
        self.assertIsNone(slow.longest_silence('1.0 beat\n', 2))


if __name__ == '__main__':
    unittest.main()

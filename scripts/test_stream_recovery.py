"""A host that stops sending: a fresh link of the same file, then another one, then a card (stream_recovery.py). The made-up server here stops after 18 MB."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import json
import sys
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files  # noqa: E402
from shared_files import BOOT, LIB  # noqa: E402
sys.path.insert(0, str(LIB))
import binge  # noqa: E402
import stream_recovery as r  # noqa: E402

SIZE_MB, SECONDS, STOPS_AFTER_MB = 90, 3000.0, 18
LOST_AT = SECONDS * STOPS_AFTER_MB / SIZE_MB          # 600 s: where a host that stops after 18 MB leaves the picture
VALUES = {'action': 'own_play', 'type': 'movie', 'tmdb': '27205', 'title': 'Phony', 'year': '2010'}


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value

    def clearProperty(self, name):
        self.values.pop(name, None)


class Server:
    """The made-up host and Kodi around it. `good`: the tries (0, 1, 2) whose file arrives whole; the others stop after 18 MB."""

    def __init__(self, good=(), answer='', kind='hosted'):
        self.home, self.good, self.answer, self.kind = Home(), set(good), answer, kind
        self.now, self.position, self.paused, self.address = 0.0, 0.0, False, ''
        self.asked, self.said, self.lines, self.plays, self.jumps = [], [], [], [], []
        self.elsewhere, self.total, self.busy, self.kodi_box, self.while_asking = '', SECONDS, False, False, None
        self.watch = r.Watch(self.home, self.playing, self.play, self.ask, self.said.append, idle=lambda: not self.busy,
                             clock=lambda: self.now, log=self.lines.append, jump=self.jump, away=lambda: self.elsewhere, box=self.box,
                             stop=self.stop, level=lambda: self.level, ahead=lambda total: self.left)

    level, left = 0, None      # `left`: seconds in the buffer after the picture

    def box(self, sure=False):
        there, self.kodi_box = self.kodi_box, False      # looking closes it
        return there

    def stop(self):
        self.stops = getattr(self, 'stops', 0) + 1
        self.watch.stopped(False)      # Kodi's notice of a stop: not an end
        self.address = ''

    def stand(self, seconds, fill=lambda n: 0):
        for n in range(seconds):
            self.now += 1
            self.level = fill(n)
            self.watch.tick()

    def jump(self, seconds):
        self.jumps.append(int(seconds))
        self.position = seconds

    def playing(self):
        return (self.address, self.position, self.total, self.paused) if self.address else None

    def ask(self, title, text):
        self.asked.append((title, text))
        if self.while_asking:
            self.while_asking()
        return self.answer

    def play(self, link):
        self.plays.append(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(link).query)))

    def open(self, values, start=0.0):
        """What own_play does: read the retry note, hand a link over, note it; then the first picture."""
        retry = r.take_retry(self.home, values)
        step = int(values.get('lost_step') or 0)
        self.address = 'https://host%d.example/file%d' % (step, step)
        item = {'source': 'hosted', 'name': ''} if self.kind == 'hosted' else {'torrent_hash': 'HASH%d' % step, 'name': 'file %d' % step}
        r.note_link(self.home, self.address + '|User-Agent=x', values, item, '1080p', self.address, retry)
        self.position = start
        self.watch.started()
        return retry

    def run_to(self, seconds):
        while self.position < seconds:
            self.now += 5
            self.position += 5
            self.watch.tick()

    def end(self):
        """The host stops (or the film is over): Kodi says ended."""
        result = self.watch.stopped(True)
        self.address = ''
        return result

    def play_through(self, values=None):
        """Play, follow every retry, until nothing more is asked for. -> what each end did."""
        values, done, ends = dict(values or VALUES), 0, []
        while True:
            step = int(values.get('lost_step') or 0)
            self.open(values, start=self.position if step else 0.0)
            self.run_to(SECONDS if step in self.good else max(LOST_AT, self.position + 5))
            ends.append(self.end())
            if len(self.plays) == done:
                return ends
            done, values = len(self.plays), self.plays[-1]


class AnotherOpens(unittest.TestCase):
    def test_a_silent_film_is_not_stopped_once_another_one_is_opening(self):
        """Laptop, 2026-12-31: Kodi names the next film at once and waits for the silent one; 45 s later the stop ended both, and Home stood there."""
        for told in (3, 20):
            server = Server()
            server.open(dict(VALUES))
            server.position = 300
            server.stand(1)
            server.stand(told)
            server.address = 'D:/films/another.mkv'      # opened from the Library: no link of ours
            server.stand(120)
            self.assertEqual(getattr(server, 'stops', 0), 0)
            self.assertEqual(server.asked, [])
            self.assertIn('lost stream: another film is being opened', server.lines)


class FromPeers(unittest.TestCase):
    """Laptop, 2026-12-31: a P2P film whose next piece took 24 s ended by itself, and Home stood there without a word."""
    def film(self, at=300, answer=''):
        server = Server(answer=answer)
        r.take_retry(server.home, VALUES)      # the tap
        server.address, server.position = 'http://127.0.0.1:5000/secret/film.mkv', 5
        server.watch.started()      # P2P has not said yet that this version is the one
        server.stand(1)
        r.note_peers(server.home, server.address, VALUES)
        server.stand(1)
        server.run_to(at)
        return server

    def waits(self, server, seconds):
        server.home.setProperty(r.WAITS, '%.1f' % (time.time() - seconds))

    def test_it_waits_a_minute_and_then_asks_once(self):
        server = self.film(answer='again')
        self.waits(server, r.PEER_SECONDS - 5)
        server.stand(200)
        self.assertEqual((server.asked, server.said, getattr(server, 'stops', 0)), ([], [], 0))      # the ring says enough
        self.waits(server, r.PEER_SECONDS + 1)
        server.stand(3)
        self.assertEqual(server.asked, [(r.TITLE, r.SLOW)])
        self.assertEqual(server.stops, 1)
        self.assertEqual(len(server.plays), 1)
        self.assertEqual((server.plays[0]['action'], server.plays[0]['lost_step']), ('own_play', '0'))
        self.assertEqual(r.take_retry(server.home, server.plays[0])['at'], 300)      # the same place

    def test_a_picture_that_still_moves_is_never_stopped(self):
        server = self.film()
        self.waits(server, 500)
        server.run_to(600)
        self.assertEqual((server.asked, getattr(server, 'stops', 0)), ([], 0))

    def test_an_end_far_from_the_end_brings_the_card_at_once_and_no_try_by_itself(self):
        server = self.film(answer='another')
        self.assertEqual(server.end(), 'ask')
        self.assertEqual(server.asked, [(r.TITLE, r.SLOW)])
        self.assertEqual(server.plays[0].get('choose'), '1')

    def test_the_real_end_a_stop_and_a_version_that_never_played_bring_nothing(self):
        server = self.film(at=2990)
        server.end()
        server.stand(5)
        self.assertEqual(server.asked, [])
        server = self.film()
        server.stop()
        server.stand(5)
        self.assertEqual(server.asked, [])
        server = Server()
        r.take_retry(server.home, VALUES)
        server.address = 'http://127.0.0.1:5000/secret/film.mkv'
        server.end()      # P2P goes to its next version itself
        server.stand(5)
        self.assertEqual((server.asked, server.plays), ([], []))

    def test_after_try_again_it_goes_to_the_place_when_the_start_forgot_it(self):
        server = self.film(answer='again')
        server.end()
        again = server.plays[0]
        r.take_retry(server.home, again)
        server.address, server.position = 'http://127.0.0.1:5001/other/film.mkv', 3
        server.watch.started()
        r.note_peers(server.home, server.address, VALUES)
        server.stand(1)
        self.assertEqual(server.jumps, [300])


class Frozen(unittest.TestCase):
    """Laptop tester 2026-12-30: an 89 GB file on a line that is too slow stood still for good. Kodi goes on filling its buffer and never says "ended", so nothing followed."""
    def frozen(self, **more):
        server = Server(kind='debrid')
        server.open(VALUES)
        server.run_to(LOST_AT)
        for name, value in more.items():
            setattr(server, name, value)
        return server

    def test_another_file_of_the_same_quality_and_then_the_card(self):
        server = self.frozen()
        server.stand(r.STILL_SECONDS + 5)
        self.assertEqual((server.said, server.plays), ([r.RECONNECTING], []))
        server.stand(r.DEAD_SECONDS)
        self.assertEqual((server.stops, len(server.plays)), (1, 1))
        self.assertEqual((server.plays[0]['lost_step'], server.plays[0]['wait_for']), ('2', '1080p'))      # the same file would be as slow again
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['leave'], note['at']), ([r.identity({'torrent_hash': 'HASH0', 'name': 'file 0'})], int(server.position)))
        server.open(server.plays[-1], start=LOST_AT)
        server.run_to(LOST_AT + 20)
        server.stand(r.STILL_SECONDS + r.DEAD_SECONDS + 5)
        self.assertEqual((server.stops, len(server.plays), server.asked), (2, 1, [(r.TITLE, r.SLOW)]))

    def test_a_buffer_that_fills_is_waited_for(self):
        server = self.frozen()
        server.stand(200, fill=lambda n: n // 2)
        self.assertEqual(server.plays, [])
        server = self.frozen()
        server.stand(200, fill=lambda n: n % 2)      # one step up and down again is no progress
        self.assertEqual(len(server.plays), 1)

    def test_jumps_kodi_does_not_carry_out_do_not_begin_the_wait_anew(self):
        """Laptop, 2026-12-31: the host said nothing any more, and every press began the 45 s again: the picture stood still for 3.5 minutes."""
        for every, longest in ((26, 71), (5, 86)):      # seconds between two presses -> until another file is looked for
            server = self.frozen()
            began = server.now
            for n in range(60):
                server.watch.seek(LOST_AT + 100 + n)
                server.stand(every)
                if getattr(server, 'stops', 0):
                    break
            server.stand(2)
            self.assertEqual((server.stops, len(server.plays)), (1, 1), every)
            self.assertLessEqual(server.now - began - 2 - every, longest, every)
            self.assertEqual(json.loads(server.home.getProperty(r.RETRY))['at'], LOST_AT + 100 + n)      # and it starts where they wanted to go
            self.assertGreater(len(server.said), 1)      # a press is answered

    def test_a_jump_shortly_before_the_verdict_gets_its_time(self):
        server = self.frozen()
        server.stand(r.STILL_SECONDS + r.DEAD_SECONDS - 3)
        server.watch.seek(LOST_AT + 300)
        server.stand(10)
        self.assertEqual(server.plays, [])
        server.position = LOST_AT + 300      # Kodi did it, and the film goes on
        server.run_to(LOST_AT + 400)
        self.assertEqual(server.plays, [])
        server.stand(r.STILL_SECONDS + 5)
        self.assertEqual(server.plays, [])

    def test_somebody_who_looks_for_a_scene_is_left_alone(self):
        server = self.frozen()
        for n in range(200):
            server.watch.seek(LOST_AT + 30 * (n % 9 + 1))
            server.stand(1)
            server.position = LOST_AT + 30 * (n % 9 + 1)
            server.stand(1)
        self.assertEqual((server.plays, server.said), ([], []))

    def test_a_pause_a_tv_or_the_end_is_no_frozen_picture(self):
        server = self.frozen(paused=True)
        server.stand(200)
        self.assertEqual(server.plays, [])
        server = self.frozen()
        server.home.setProperty(r.TV[1], '1')
        server.stand(200)
        self.assertEqual(server.plays, [])
        server = self.frozen(position=SECONDS * .97)
        server.stand(200)
        self.assertEqual(server.plays, [])

    def test_a_player_that_closes_slowly_is_waited_for(self):
        server = self.frozen(busy=True)
        server.stand(r.STILL_SECONDS + r.DEAD_SECONDS + 15)
        self.assertEqual((server.stops, server.plays), (1, []))
        server.busy = False
        server.stand(2)
        self.assertEqual(len(server.plays), 1)


class Spare:
    """The look for another file, answered by hand: `after` seconds after it was asked for, the files of `files` one after another."""
    def __init__(self, server, files, after=2):
        self.server, self.files, self.after, self.asked = server, list(files), after, []
        self.at = self.now = None

    def start(self, link):
        if self.at is None:
            self.at = self.server.now
            self.asked.append(dict(link))
            self.now = self.files.pop(0) if self.files else None

    def found(self, link):
        return self.now if self.at is not None and self.server.now - self.at >= self.after else None

    def nothing(self, link):
        return self.at is not None and self.now is None and self.server.now - self.at >= self.after

    def drop(self):
        self.at = self.now = None


class HeldBack(unittest.TestCase):
    """HOME PC, 2026-12-31: a server that sends the first seconds and then a trickle. Two of four plays stood still for good, nothing followed."""
    FILES = [{'url': 'https://b.second.example/f', 'size': 9, 'quality': '1080p'}, {'url': 'https://c.third.example/f', 'size': 9, 'quality': '1080p'}]

    def held(self, files=FILES, after=2, **more):
        server = Server(**more)
        server.spare = server.watch.spare = Spare(server, files, after)
        server.open(VALUES)
        server.run_to(10)
        return server

    def follow(self, server):
        """What own_play does with the retry, for its own file."""
        note = json.loads(server.home.getProperty(r.RETRY))
        values = server.plays[-1]
        retry = r.take_retry(server.home, values)
        server.address = note['file']['url']
        r.note_link(server.home, server.address, values, {'source': 'hosted', 'checked': note['file']}, '1080p', server.address, retry)
        server.position = note['at']
        server.watch.started()
        return note

    def test_it_goes_on_with_another_file_after_ten_seconds_at_the_same_second(self):
        server = self.held()
        server.stand(r.STILL_SECONDS - 1, fill=lambda n: n // 4)
        self.assertEqual((getattr(server, 'stops', 0), server.plays, len(server.spare.asked)), (0, [], 1))      # looked for, nothing done yet
        server.stand(4, fill=lambda n: 3)
        self.assertEqual((server.stops, len(server.plays), server.asked), (1, 1, []))
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['file']['url'], note['at'], note['only'], note['hosts']), (self.FILES[0]['url'], 10, '1080p', ['host0.example']))
        self.assertNotIn('second.example', ''.join(server.lines) + server.plays[0].get('lost_id', ''))      # no address in a link or the log

    def test_the_next_one_held_back_too_goes_on_with_the_third_and_then_the_card(self):
        server = self.held()
        for count, url in ((1, self.FILES[0]['url']), (2, self.FILES[1]['url'])):
            server.stand(14)
            self.assertEqual((len(server.plays), server.asked), (count, []))
            self.assertEqual(self.follow(server)['file']['url'], url)
            server.run_to(server.position + 10)
        server.stand(r.HELD_SECONDS + 5, fill=lambda n: n // 9)      # nothing else is there
        self.assertEqual((len(server.plays), server.asked), (2, [(r.TITLE, r.SLOW)]))

    @mock.patch('pack_rule.phone', new=lambda: False)
    def test_a_silent_host_and_no_other_file_brings_the_card_after_25_seconds(self):
        """Laptop, 2026-12-31: known after 2 s that there is nothing else, and the card came after 65."""
        alone = r.STILL_SECONDS + r.ALONE_SECONDS
        server = self.held(files=[])
        server.stand(alone - 2)
        self.assertEqual((getattr(server, 'stops', 0), server.asked), (0, []))
        server.stand(4)
        self.assertEqual((server.stops, server.plays, server.asked), (1, [], [(r.TITLE, r.SLOW)]))      # and no search that is known to be empty
        server = self.held(files=[], after=40)      # the look is not over: the old time
        server.stand(alone + 5)
        self.assertEqual((getattr(server, 'stops', 0), server.asked), (0, []))
        server = self.held(files=[])      # the internet is gone: the line is waited for, and it goes on by itself
        server.elsewhere = 'offline'
        server.stand(alone + 5)
        self.assertEqual((getattr(server, 'stops', 0), server.asked), (0, []))
        server = self.held(files=[])      # it comes back by itself
        server.stand(alone - 3)
        server.run_to(server.position + 20)
        self.assertEqual((getattr(server, 'stops', 0), server.asked), (0, []))

    def test_a_phone_waits_the_old_time_also_when_nothing_else_is_there(self):
        with mock.patch('pack_rule.phone', return_value=True):
            server = self.held(files=[])
            server.stand(r.STILL_SECONDS + r.DEAD_SECONDS - 2)
            self.assertEqual((getattr(server, 'stops', 0), server.asked), (0, []))
            server.stand(4)
            self.assertEqual(server.stops, 1)

    def test_a_film_goes_on_by_itself_after_a_gap_in_the_signal(self):
        """iPhone chat, 2026-12-31: a look made without a signal found nothing, that counted as "there is no other file", and the film was stopped just after the signal was back."""
        import stream_spare
        for phone in (False, True):
            for gap in (3, 5, 20, 24, 30, 40, 50):
                for needs in (2, 8):      # seconds Kodi takes until bytes come again
                    if gap + needs >= r.STILL_SECONDS + r.DEAD_SECONDS:      # the old limit, for any standstill
                        continue
                    server = Server()
                    server.gone, looks = True, []

                    def look(link, stop):
                        looks.append(server.gone)
                        return None
                    spare = server.spare = server.watch.spare = stream_spare.Spare(look, clock=lambda: server.now, log=server.lines.append, offline=lambda: server.gone)
                    server.watch.away = lambda: 'offline' if server.gone else ''
                    server.open(VALUES)
                    server.run_to(10)
                    with mock.patch('pack_rule.phone', return_value=phone):
                        for n in range(gap + needs):
                            server.gone = n < gap
                            server.stand(1)
                            end = time.monotonic() + 5
                            while spare.running and time.monotonic() < end:
                                time.sleep(.001)
                        server.stand(4, fill=lambda n: 10 * (n + 1))
                        server.run_to(server.position + 20)
                    self.assertTrue(looks)
                    self.assertEqual((getattr(server, 'stops', 0), server.plays, server.asked), (0, [], []), (phone, gap, needs))

    def test_a_trickle_ends_after_a_minute_when_nothing_else_is_there(self):
        server = self.held(files=[])
        server.stand(r.HELD_SECONDS - 5, fill=lambda n: n // 2)
        self.assertEqual(server.plays, [])
        server.stand(8, fill=lambda n: 28 + n // 2)
        self.assertEqual((server.stops, len(server.plays)), (1, 1))
        self.assertNotIn('file', json.loads(server.home.getProperty(r.RETRY)))      # one more search by the play itself, without that host

    def play_on(self, server, seconds, left):
        """The picture runs; `left(n)`: what the buffer holds after n seconds."""
        for n in range(seconds):
            server.now += 1
            server.position += 1
            server.left = left(n)
            server.watch.tick()

    def test_a_silent_host_is_noticed_while_the_picture_still_runs(self):
        """Laptop, 2026-12-31: 90 s of silence before the picture stood still, and only then another file was looked for."""
        server = self.held(after=20)
        self.play_on(server, 90, lambda n: 90 - n)
        self.assertEqual((getattr(server, 'stops', 0), server.plays, server.said, len(server.spare.asked)), (0, [], [], 1))      # nothing to be seen of it yet
        server.stand(r.DRY_SECONDS + 1)
        self.assertEqual((server.stops, len(server.plays), server.asked), (1, 1, []))
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['file']['url'], note['at']), (self.FILES[0]['url'], 100))

    def test_a_host_that_trickles_is_noticed_and_one_that_keeps_up_is_not(self):
        for left, count in ((lambda n: 40 - n * .7, 1), (lambda n: 8, 0), (lambda n: 40 - n % 5, 0), (lambda n: 300 - n, 0), (lambda n: None, 0), (lambda n: n, 0)):
            server = self.held()
            self.play_on(server, 40, left)
            self.assertEqual(len(server.spare.asked), count, left(10))
        server = self.held()
        self.play_on(server, 40, lambda n: 40 - n)
        self.play_on(server, 20, lambda n: 4 + n * 2)      # it sends again: a short standstill is no reason to change
        server.stand(4, fill=lambda n: n)
        self.assertEqual(server.plays, [])

    def test_a_pause_a_jump_or_the_end_is_no_silent_host(self):
        server = self.held()
        server.paused = True
        self.play_on(server, 30, lambda n: 30)
        server.paused = False
        for n in range(8):      # a jump every five seconds: the buffer begins anew each time
            server.position += 300
            self.play_on(server, 5, lambda n: 5 - n)
        server.position = SECONDS * r.NEAR_END - 30
        self.play_on(server, 25, lambda n: 32 - n)
        self.assertEqual(server.spare.asked, [])

    def test_a_buffer_that_does_not_fill_at_all_ends_sooner(self):
        server = self.held()
        server.stand(r.STUCK_SECONDS - 1)
        self.assertEqual(server.plays, [])
        server.stand(2)
        self.assertEqual(len(server.plays), 1)

    def test_a_buffer_that_is_nearly_full_is_waited_for(self):
        server = self.held()
        server.stand(12, fill=lambda n: 8 * n)
        self.assertEqual(server.plays, [])
        server.position += 5
        server.stand(1)
        server.run_to(60)
        self.assertEqual((server.plays, server.asked), ([], []))

    def test_a_short_standstill_changes_nothing(self):
        server = self.held()
        for _ in range(5):
            server.stand(r.STUCK_SECONDS - 2)
            server.stand(r.STILL_SECONDS - r.STUCK_SECONDS, fill=lambda n: 20 * n + 20)      # and it fills again
            server.run_to(server.position + 20)
        self.assertEqual((server.plays, server.said), ([], []))

    def test_a_jump_and_a_pause_get_their_time(self):
        server = self.held()
        server.stand(r.STUCK_SECONDS - 1)
        server.watch.seek(500)
        server.stand(8)
        self.assertEqual(server.plays, [])
        server.stand(5)
        self.assertEqual(json.loads(server.home.getProperty(r.RETRY))['at'], 500)
        server = self.held()
        server.paused = True
        server.stand(100)
        self.assertEqual((server.plays, server.spare.asked), ([], []))

    def test_a_file_that_comes_later_is_taken_then(self):
        server = self.held(after=20)
        server.stand(20)
        self.assertEqual(server.plays, [])
        server.stand(6)
        self.assertEqual(len(server.plays), 1)

    def test_kodi_gives_up_first(self):      # WinError 10053: the connection breaks while the picture stands still
        server = self.held()
        server.stand(r.STUCK_SECONDS - 1)
        server.end()
        self.assertEqual((server.plays[0]['lost_step'], json.loads(server.home.getProperty(r.RETRY))['file']['url']), ('2', self.FILES[0]['url']))
        server = self.held(files=[])
        server.stand(r.STILL_SECONDS + 3)
        server.end()
        self.assertEqual(server.plays[0]['lost_step'], '2', 'not the same host again')

    def test_the_host_is_remembered_and_a_debrid_file_is_left_as_it_was(self):
        import stream_spare
        server = self.held()
        server.stand(14)
        self.assertEqual(len(stream_spare.slow(server.home)), 1)
        server = self.held(kind='debrid')
        server.stand(30, fill=lambda n: n)
        self.assertEqual((server.plays, server.spare.asked, stream_spare.slow(server.home)), ([], [], []))


class DiedAtItsStart(unittest.TestCase):
    """Laptop tester, 2026-12-31: a file whose bytes at the saved place are refused. Kodi says "ended", without a picture and without its box: Home, and not a word."""
    def hand(self, server, values):
        """own_play hands a link over; no picture follows."""
        retry = r.take_retry(server.home, values)
        step = int(values.get('lost_step') or 0)
        server.address = 'https://host%d.example/file%d' % (step, step)
        r.note_link(server.home, server.address, values, {'source': 'hosted', 'name': ''}, '1080p', server.address, retry)

    def die(self, server, end=True):
        answer = server.watch.stopped(end)
        server.address = ''
        for _ in range(12):
            server.now += .3
            server.watch.tick()
        return answer

    def test_a_retry_goes_on_with_the_next_file_and_then_the_card(self):
        server = Server()
        server.open(VALUES)
        server.run_to(LOST_AT)
        server.end()
        self.hand(server, server.plays[-1])
        self.die(server)
        self.assertEqual([play['lost_step'] for play in server.plays], ['1', '2'])
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['at'], len(note['hosts'])), (int(LOST_AT), 2))
        self.hand(server, server.plays[-1])
        self.die(server)
        self.assertEqual((len(server.plays), server.asked), (2, [(r.TITLE, r.MESSAGE)]))

    def test_a_first_start_goes_on_with_another_file_and_then_the_card(self):
        server = Server()
        self.hand(server, VALUES)
        self.die(server)
        self.assertEqual([play['lost_step'] for play in server.plays], ['2'])
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['hosts'], note['only'], note['at']), (['host0.example'], '1080p', 0))
        self.hand(server, server.plays[-1])
        self.die(server)
        self.assertEqual((len(server.plays), server.asked), (1, [(r.TITLE, r.MESSAGE)]))

    def refuse(self, server):
        """Kodi cannot open the file: "stopped", and its own box."""
        server.kodi_box = True
        self.die(server, end=False)

    def test_a_file_kodi_cannot_open_is_followed_by_another_one_and_then_the_card(self):
        server = Server()
        self.hand(server, VALUES)
        self.refuse(server)
        self.assertEqual(([play['lost_step'] for play in server.plays], server.kodi_box), (['2'], False))
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((note['hosts'], note['only'], note['at']), (['host0.example'], '1080p', 0))
        self.hand(server, server.plays[-1])
        self.refuse(server)
        self.assertEqual((len(server.plays), server.asked), (1, [(r.TITLE, r.MESSAGE)]))

    def test_what_kodi_could_not_open_is_left_out_for_a_while(self):
        """Also by a tap of the person: our own look would find it good again."""
        import hosted_memory as memory
        with_file = lambda url, size: {'file': {'url': url, 'size': size}}
        server = Server()
        self.hand(server, VALUES)
        server.home.setProperty(r.LINK, json.dumps(dict(json.loads(server.home.getProperty(r.LINK)), **with_file('https://a1.files.example/x?t=1', 7))))
        self.refuse(server)
        bad = lambda url, size, **more: memory.unopened(with_file(url, size), server.home, **more)
        self.assertTrue(bad('https://b7.files.example/y?t=2', 7))      # the same file, another address
        self.assertFalse(bad('https://a1.files.example/x?t=1', 8) or bad('https://a1.other.example/x', 7))
        self.assertFalse(bad('https://a1.files.example/x', 7, clock=lambda: time.time() + memory.LAST_FOR + 1))
        server = Server()
        server.elsewhere = 'offline'      # no internet: nothing is known about the file
        self.hand(server, VALUES)
        self.refuse(server)
        self.assertEqual(server.home.getProperty(memory.NAME), '')

    def test_a_debrid_file_goes_the_same_way(self):
        import hosted_memory as memory
        server, rows = Server(kind='debrid'), [{'torrent_hash': 'HASH0', 'name': 'a', 'quality': '1080p'}, {'torrent_hash': 'HASH1', 'name': 'b', 'quality': '1080p'}]
        r.take_retry(server.home, VALUES)
        server.address = 'https://debrid.example/0'
        r.note_link(server.home, server.address, VALUES, rows[0], '1080p', server.address, {})
        self.refuse(server)
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((server.plays[-1]['lost_step'], note['leave'], note['only']), ('2', [r.identity(rows[0])], '1080p'))
        with mock.patch.object(memory, '_home', lambda: server.home):
            self.assertEqual([one['name'] for one in r.arrange(rows, {})], ['b'])      # and for the next tap as well

    def test_back_or_stop_in_the_same_moment_wins(self):
        for how in ('back', 'stop', 'back between two files'):
            server = Server()
            self.hand(server, VALUES)
            if how == 'stop':      # closed by the person: Kodi shows no box then, whatever else went wrong
                self.die(server, end=False)
                self.assertEqual((server.plays, server.asked), ([], []), how)
                continue
            if how == 'back between two files':
                self.refuse(server)
                self.hand(server, server.plays[-1])
            before = len(server.plays)
            BackWhileItOpens.back(self, server)
            self.refuse(server)
            self.assertEqual((len(server.plays), server.asked), (before, []), how)

    def test_a_start_that_a_card_or_back_ended_is_no_reason_to_go_on(self):
        """And how long it took says nothing: the card had waited for the tap and the host took 15 s to refuse (laptop, 2026-12-31: the box stayed)."""
        now = time.time()
        for case, change, goes_on in (('refused after 15 s', {'handed': now - 15}, True),
                                      ('a card ended it', {'cancelled': now + 1}, False),
                                      ('a card ended the start before', {'cancelled': now - 50}, True)):
            server = Server()
            self.hand(server, VALUES)
            server.home.setProperty(r.CANCELLED, str(change.pop('cancelled', '')))
            server.home.setProperty(r.LINK, json.dumps(dict(json.loads(server.home.getProperty(r.LINK)), **change)))
            self.refuse(server)
            self.assertEqual((len(server.plays), server.kodi_box), (1, False) if goes_on else (0, True), case)

    def test_the_box_from_kodis_second_place_opens_nothing(self):
        """PlayListPlayer.cpp: a start that gave no file for 20 s. Kodi never began to open a film, so it says no "stopped" before this box."""
        server = Server()
        self.hand(server, VALUES)
        server.kodi_box = True
        for _ in range(20):
            server.now += .5
            server.watch.tick()
        self.assertEqual((server.plays, server.asked, server.kodi_box), ([], [], True))

    def test_back_after_a_long_search_opens_nothing(self):
        server = Server()
        self.hand(server, VALUES)      # the film before, which had its picture
        server.watch.started()
        r.take_retry(server.home, VALUES)      # a new start: it still searches, nothing was handed over
        self.refuse(server)
        self.assertEqual((server.plays, server.asked, server.kodi_box), ([], [], True))

    def test_the_second_file_plays_and_all_is_quiet(self):
        server = Server(good=(2,))
        self.hand(server, VALUES)
        self.refuse(server)
        server.open(server.plays[-1])
        server.run_to(60)
        self.assertEqual((len(server.plays), server.asked, server.watch.fell), (1, [], None))

    def test_a_box_that_is_not_about_this_start_is_left_alone(self):
        for case in ('after a stop', 'another film was chosen', 'a remembered link'):
            server = Server()
            self.hand(server, VALUES)
            if case == 'after a stop':      # the person stopped it; a minute later something else fails
                self.die(server, end=False)
                server.now += 60
            else:
                change = {'asked': 'another'} if case == 'another film was chosen' else {'quality': ''}
                server.home.setProperty(r.LINK, json.dumps(dict(json.loads(server.home.getProperty(r.LINK)), **change)))
            self.refuse(server)
            self.assertEqual((server.plays, server.asked, server.kodi_box), ([], [], True), case)

    def test_the_stop_of_the_film_before_does_not_hide_it(self):
        server = Server()
        self.hand(server, VALUES)
        server.busy = True      # the film before is closed while this one opens
        server.watch.stopped(False)
        for _ in range(20):
            server.now += .3
            server.watch.tick()
        server.busy = False
        self.refuse(server)
        self.assertEqual([play['lost_step'] for play in server.plays], ['2'])

    def test_a_stop_by_the_person_stays_a_stop(self):
        server = Server()
        self.hand(server, VALUES)
        self.die(server, end=False)
        self.assertEqual((server.plays, server.asked, server.said), ([], [], []))

    def test_only_the_link_just_handed_over(self):
        server = Server()
        server.open(VALUES)
        server.run_to(SECONDS)
        server.end()
        self.die(server)      # a trailer that ends without a picture after the film
        self.assertEqual((server.plays, server.asked), ([], []))
        for change in ({'handed': 5.0}, {'quality': ''}, {'asked': 'another'}):      # long ago; a remembered link (continue_guard's); another film was chosen
            server = Server()
            self.hand(server, VALUES)
            server.home.setProperty(r.LINK, json.dumps(dict(json.loads(server.home.getProperty(r.LINK)), **change)))
            self.die(server)
            self.assertEqual((server.plays, server.asked), ([], []), change)


class BackWhileItOpens(unittest.TestCase):
    """Laptop tester, 2026-12-31: Back while the loading circle is up takes the circle away; the film came to full screen 1.3 to 2.8 s later."""
    hand = DiedAtItsStart.hand

    def back(self, server, later=.5):
        """held_back.py's note, `later` seconds after the link was handed over."""
        handed = json.loads(server.home.getProperty(r.LINK))['handed']
        server.home.setProperty(r.ENDED, '%.3f' % (handed + later))

    def test_the_film_that_opens_is_ended_and_nothing_follows(self):
        server = Server()
        self.hand(server, VALUES)
        server.watch.tick()
        self.assertEqual(server.watch.pace(), r.CLOSE_LOOK)      # looked at closely until the picture is there
        self.back(server)
        server.watch.tick()
        self.assertEqual(server.stops, 1)
        for _ in range(40):
            server.now += 1
            server.watch.tick()
        self.assertEqual((server.stops, server.plays, server.asked, server.said, server.watch.pace()), (1, [], [], [], 1))

    def test_a_picture_that_comes_first_is_ended_too(self):
        server = Server()
        self.hand(server, VALUES)
        self.back(server)
        server.watch.started()
        self.assertEqual((server.stops, server.watch.link), (1, None))

    def test_back_ends_the_apps_own_second_try(self):
        server = Server()
        server.open(VALUES)
        server.run_to(LOST_AT)
        server.end()
        self.hand(server, server.plays[-1])
        self.back(server)
        for _ in range(100):
            server.now += 1
            server.watch.tick()
        self.assertEqual((server.stops, len(server.plays), server.asked), (1, 1, []))

    def test_a_back_before_this_start_or_after_the_first_picture_ends_nothing(self):
        server = Server()
        self.hand(server, VALUES)
        self.back(server, later=-1)      # it ended the start before; then the person chose again
        server.watch.tick()
        server.watch.started()
        self.back(server, later=5)       # a circle in the middle of the film
        server.run_to(60)
        self.assertEqual((getattr(server, 'stops', 0), server.position), (0, 60))
        server.home.setProperty(r.ENDED, 'x')
        self.hand(server, VALUES)
        server.watch.tick()
        self.assertFalse(getattr(server, 'stops', 0))

    def test_it_is_the_mark_of_held_back_and_the_stop_that_leaves_python_free(self):
        held = (shared_files.ROOT / 'migration/windows/service.kodi.windows.bootstrap/held_back.py').read_text(encoding='utf-8')
        self.assertIn("ENDED = '%s'" % r.ENDED, held)
        self.assertIn("home.setProperty(ENDED, '%.3f' % time.time())", held)
        source = shared_files.LIB.joinpath('stream_recovery.py').read_text(encoding='utf-8')
        self.assertIn("leave=lambda: __import__('p2p_leave').stop(xbmc, player)", source)


class Chain(unittest.TestCase):
    def test_a_server_that_comes_back_gets_one_fresh_link_at_the_same_place(self):
        server = Server(good=(1,))
        self.assertEqual(server.play_through(), ['fresh', ''])
        self.assertEqual(len(server.plays), 1)
        self.assertEqual((server.plays[0]['lost_step'], server.plays[0]['wait_for'], server.plays[0]['tmdb']), ('1', '1080p', '27205'))
        self.assertNotIn('choose', server.plays[0])
        self.assertEqual(server.said, [r.RECONNECTING])
        self.assertEqual(server.asked, [])

    def test_a_server_that_never_comes_back_ends_after_three_with_a_card(self):
        server = Server()
        self.assertEqual(server.play_through(), ['fresh', 'other', 'ask'])
        self.assertEqual(len(server.plays), 2)                       # three tries in all, never more
        self.assertEqual(server.asked, [(r.TITLE, r.MESSAGE)])
        self.assertEqual(server.home.getProperty(r.PLACE).split()[1], str(SECONDS))
        self.assertTrue(r.ended_early(server.home))                  # no next episode, and Continue keeps the place

    def test_the_third_try_leaves_out_the_file_and_the_host_that_stopped(self):
        server = Server()
        server.open(VALUES)
        server.run_to(LOST_AT)
        server.end()
        second = server.open(server.plays[-1], start=LOST_AT)
        self.assertEqual((second.get('leave'), second.get('hosts')), (None, None))      # the same file again, from anywhere
        server.run_to(LOST_AT + 20)
        server.end()
        third = server.open(server.plays[-1], start=LOST_AT)
        self.assertEqual((third['hosts'], third['leave']), (['host0.example', 'host1.example'], []))      # a hosted file has no name of its own: its host is what is left out

    def test_a_debrid_file_is_wanted_again_first_and_left_out_the_second_time(self):
        rows = [{'torrent_hash': 'HASH%d' % n, 'quality': '1080p'} for n in (2, 0, 1)] + [{'torrent_hash': 'BIG', 'quality': '4k'}]
        server = Server(kind='debrid')
        server.open(VALUES)
        server.run_to(LOST_AT)
        server.end()
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual([row['torrent_hash'] for row in r.arrange(rows, note)], ['HASH0', 'HASH2', 'HASH1'])      # never the bigger one
        server.open(server.plays[-1], start=LOST_AT)
        server.run_to(LOST_AT + 20)
        server.end()
        note = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual([row['torrent_hash'] for row in r.arrange(rows, note)], ['HASH2'])      # both that were lost are gone

    def test_try_again_starts_over_and_choose_another_asks(self):
        for answer, check in (('again', lambda p: p['lost_step'] == '0' and 'choose' not in p), ('another', lambda p: p.get('choose') == '1')):
            server = Server(answer=answer)
            values, ends = dict(VALUES), []
            for _ in range(3):
                server.open(values, start=server.position)
                server.run_to(server.position + LOST_AT / 6)
                server.end()
                values = server.plays[-1]
            self.assertTrue(check(server.plays[-1]), answer)
        server = Server(answer='')
        server.play_through()
        self.assertEqual(len(server.plays), 2)                       # Close: nothing more

    def test_nothing_of_an_address_goes_into_a_link_or_the_log(self):
        server = Server()
        server.play_through()
        self.assertNotIn('example', json.dumps(server.plays) + ' '.join(server.lines))


    def test_a_restart_that_begins_at_the_start_is_moved_to_the_place(self):
        server = Server()      # PC, 2026-12-30: our route said 61 s and Kodi began at 0
        server.open(VALUES)
        server.run_to(LOST_AT)
        server.end()
        server.open(server.plays[-1], start=0.0)
        server.now += 1
        server.position = 1
        server.watch.tick()
        self.assertEqual(server.jumps, [int(LOST_AT)])
        server.open(server.plays[-1], start=LOST_AT)      # Kodi did it itself: left alone
        server.watch.tick()
        self.assertEqual(server.jumps, [int(LOST_AT)])


    def test_a_remembered_link_gets_its_quality_from_the_picture(self):
        server = Server()
        server.watch.quality = lambda: r.quality_of('1080')
        server.address = 'https://old.example/x'
        r.note_link(server.home, server.address, VALUES, {'source': 'hosted'}, '')
        server.watch.started()
        server.run_to(LOST_AT)
        self.assertEqual(server.end(), 'fresh')
        self.assertEqual(server.plays[0]['wait_for'], '1080p')
        self.assertEqual([r.quality_of(w) for w in ('4K', '2160', '720', '576', '480', '')], ['4k', '4k', '720p', 'sd', 'sd', ''])


class SecondLook(unittest.TestCase):
    """ChatGPT's eight points on the first version (H14, 2026-12-30)."""
    def lost(self, step=0, **kw):
        server = Server(**kw)
        server.open(VALUES)
        server.run_to(LOST_AT)
        return server

    def later(self, server, seconds=1):
        server.now += seconds
        server.watch.tick()

    def test_1_a_film_the_person_chose_meanwhile_is_left_alone(self):
        server = self.lost()
        r.take_retry(server.home, dict(VALUES, tmdb='1'))      # film B is being looked for
        self.assertEqual(server.watch.stopped(True), 'later')
        self.later(server)
        server = self.lost()
        server.address = 'https://b.example/other'             # film B plays already
        server.busy = True
        server.watch.stopped(True)
        self.later(server, r.CLOSING_SECONDS + 1)
        self.assertEqual((server.plays, server.asked), ([], []))

    def test_1_nothing_starts_while_something_is_still_opening_or_closing(self):
        server = self.lost()
        server.busy = True
        self.assertEqual(server.end(), 'later')
        self.later(server)
        self.assertEqual(server.plays, [])
        server.busy = False
        self.later(server)
        self.assertEqual(len(server.plays), 1)

    def test_1_a_film_chosen_during_a_retry_ends_it(self):
        server = self.lost()
        server.end()
        old = server.plays[-1]
        self.assertTrue(r.wanted(server.home, old))
        r.take_retry(server.home, dict(VALUES, tmdb='1'))
        self.assertFalse(r.wanted(server.home, old))            # own_play hands nothing over any more
        self.assertIsNone(r.take_retry(server.home, old))       # nor does it begin
        r.canceled(server.home, old)
        self.later(server, r.RETRY_WAIT + 1)
        self.assertEqual((len(server.plays), server.asked), (1, []))

    def test_1_a_video_that_starts_another_way_ends_a_retry(self):
        server = self.lost()
        server.end()
        server.address = 'C:/films/own.mkv'
        server.watch.started()
        self.assertFalse(r.wanted(server.home, server.plays[-1]))

    def test_1_an_answer_after_another_film_was_chosen_does_nothing(self):
        server = self.lost(answer='again')
        server.while_asking = lambda: r.take_retry(server.home, dict(VALUES, tmdb='1'))
        server.end()
        self.later(server, r.RETRY_WAIT + 1)
        self.assertEqual((len(server.asked), len(server.plays)), (1, 1))

    def test_2_a_retry_keeps_its_quality_and_asks_nothing(self):
        import own_play
        import own_pipeline
        rows = lambda *q: [{'name': 'x', 'quality': k, 'size': 5, 'cache': 'cached', 'seeders': 1} for k in q]
        for auto in (True, False):
            for offered, answer in ((('2160p',), own_pipeline.CANCEL), (('2160p', '720p'), '720p')):
                values = dict(VALUES, wait_for='720p', lost_step='1', lost_id='x')
                choose, _closer, state = own_play.make_chooser(values, None, {}, sheet_factory=None, visible=lambda c: auto)
                opened = []

                class Sheet:
                    def __init__(self, *a, **k): pass
                    def open(self): opened.append(1)
                    def fill(self, *a): pass
                    def pick(self, key): opened.append(key)
                    def wait(self): raise AssertionError('a question')
                    ask = wait
                state['sheet'] = Sheet()
                import unittest.mock as mock
                with mock.patch.object(own_play, 'page_art', lambda *a, **k: ('', {})), mock.patch.object(own_play, 'tv_failed', lambda v: set()):
                    if choose is None:
                        self.fail('Auto select has to keep the quality too')
                    self.assertEqual(choose(rows(*offered)), answer, (auto, offered))

    def test_2_a_link_is_noted_by_the_pickers_own_name(self):
        home = Home()
        r.note_link(home, 'u', VALUES, {'name': 'x'}, '2160p')
        self.assertEqual(json.loads(home.getProperty(r.LINK))['quality'], '4k')

    def test_3_a_retry_that_takes_too_long_goes_on_at_the_right_place(self):
        server = self.lost(answer='again')
        server.end()
        old = server.plays[-1]
        self.later(server, r.RETRY_WAIT + 1)
        self.assertEqual(json.loads(server.home.getProperty(r.RETRY))['at'], int(LOST_AT))
        self.assertEqual((len(server.plays), server.plays[-1]['lost_step']), (2, '0'))
        self.assertFalse(r.wanted(server.home, old))            # the first one's late answer is thrown away
        self.assertTrue(r.wanted(server.home, server.plays[-1]))

    def test_4_back_or_stop_while_a_retry_opens(self):
        for how in ('card', 'player'):
            server = self.lost(answer='again')
            server.end()
            if how == 'card':
                r.canceled(server.home, server.plays[-1])
            else:
                server.watch.stopped(False)
            self.later(server)
            self.later(server, r.RETRY_WAIT + 1)
            self.assertEqual((server.asked, len(server.plays), server.watch.pending), ([], 1, None), how)
            self.assertEqual(server.home.getProperty(r.RETRY), '')

    def test_4_a_retry_kodi_could_not_open_goes_on_with_the_next_file(self):
        server = self.lost()
        server.end()
        server.kodi_box = True
        server.watch.stopped(False)
        self.later(server)
        self.assertEqual([play['lost_step'] for play in server.plays], ['1', '2'])

    def test_4_kodis_own_box_goes_at_once_and_the_failure_is_not_forgotten(self):
        """The tester, 2026-12-30: "Playback failed" stood on screen for two seconds between the second and the third try."""
        server = self.lost()
        server.end()
        self.assertEqual(server.watch.pace(), r.CLOSE_LOOK)
        server.watch.stopped(False)
        server.kodi_box = server.busy = True      # the box is up while Kodi still closes the file
        self.later(server, r.CLOSE_LOOK)
        self.assertFalse(server.kodi_box)
        self.later(server, 3)
        self.assertEqual(len(server.plays), 1)
        server.busy = False
        self.later(server, r.CLOSE_LOOK)
        self.assertEqual([play['lost_step'] for play in server.plays], ['1', '2'])

    def test_4_the_box_may_come_before_the_notice_of_the_stop(self):
        server = self.lost()
        server.end()
        server.kodi_box = True
        self.later(server, r.CLOSE_LOOK)
        self.assertEqual((server.kodi_box, len(server.plays)), (False, 1))
        server.watch.stopped(False)
        self.later(server, r.CLOSE_LOOK)
        self.assertEqual(len(server.plays), 2)

    def test_4_a_late_box_of_the_try_before_does_not_end_this_one(self):
        server = self.lost()
        server.end()
        r.failed(server.home, server.plays[-1])
        self.later(server, r.CLOSE_LOOK)
        server.kodi_box = True
        self.later(server, r.CLOSE_LOOK)
        self.later(server, 5)
        self.assertEqual((server.kodi_box, len(server.plays), server.asked), (False, 2, []))

    def test_without_a_retry_it_looks_once_a_second(self):
        self.assertEqual(self.lost().watch.pace(), 1)

    def test_2_nothing_in_that_quality_is_the_next_step_at_once_then_the_card(self):
        server = self.lost()
        server.end()
        for plays, asked in ((2, 0), (2, 1)):
            r.failed(server.home, server.plays[-1])
            self.assertIsNone(r.take_retry(server.home, server.plays[-1]))      # Kodi may run the route again after a no
            self.later(server)
            self.assertEqual((len(server.plays), len(server.asked)), (plays, asked))

    def test_5_without_internet_or_out_of_sight_it_waits_and_tries_once(self):
        for state in ('offline', 'background'):
            server = self.lost()
            server.elsewhere = state
            self.assertEqual(server.end(), 'later')
            for _ in range(20):
                self.later(server, 4)
            self.assertEqual((server.plays, server.asked), ([], []), state)
            server.elsewhere = ''
            for _ in range(3):
                self.later(server, 4)
            self.assertEqual(len(server.plays), 1, state)

    def test_5_the_card_says_that_there_is_no_internet(self):
        server = self.lost()
        server.elsewhere = 'offline'
        server.end()
        for _ in range(30):
            self.later(server, 4)
        self.assertEqual((server.plays, server.asked), ([], [(r.TITLE, r.OFFLINE)]))

    def test_6_the_same_address_played_another_way_is_not_the_old_film(self):
        server = self.lost()
        r.canceled(server.home, VALUES)
        server.position = 0
        server.watch.started()
        self.assertIsNone(server.watch.link)

    def test_7_the_place_is_kept_until_the_length_is_known(self):
        server = self.lost()
        server.end()
        server.total = 0
        server.open(server.plays[-1])
        self.later(server)
        self.assertEqual(server.jumps, [])
        self.assertEqual(server.watch.stopped(True), 'other')      # lost before it had a length: still the same film at the same place
        self.assertEqual(json.loads(server.home.getProperty(r.RETRY))['at'], int(LOST_AT))
        server.open(server.plays[-1])
        server.total = SECONDS
        self.later(server)
        self.assertEqual((server.jumps, server.watch.total), ([int(LOST_AT)], SECONDS))

    def test_8_choose_another_never_shows_what_was_lost(self):
        server = Server(answer='another', kind='debrid')
        values = dict(VALUES)
        for _ in range(3):
            server.open(values, start=server.position)
            server.run_to(server.position + 100)
            server.end()
            values = server.plays[-1]
        self.assertEqual(values['choose'], '1')
        note = r.take_retry(server.home, values)
        rows = [{'torrent_hash': 'HASH%d' % n, 'quality': q} for n, q in ((0, '1080p'), (1, '1080p'), (2, '1080p'), (3, '4k'))]
        self.assertEqual([row['torrent_hash'] for row in r.arrange(rows, note)], ['HASH3'])

    def test_9_the_guard_against_a_second_tap_lets_a_new_film_take_over_from_a_retry(self):
        import own_play
        home = Home()
        fake = type(sys)('xbmcgui')
        fake.Window = lambda number: home
        import unittest.mock as mock
        with mock.patch.dict(sys.modules, {'xbmcgui': fake}):
            mine, let_go = own_play.hold(values={'lost_step': '1', 'lost_id': 'x'})
            other, let_other_go = own_play.hold(values=dict(VALUES))
            self.assertEqual((mine, other), (True, True))
            let_go()
            self.assertEqual(own_play.hold(values=dict(VALUES))[0], False)      # the retry ending does not open the door for a real second tap
            let_other_go()
            self.assertEqual(own_play.hold(values=dict(VALUES))[0], True)


class ThroughTheRoute(unittest.TestCase):
    """The same through own_play.main, with made-up rows and a made-up debrid service."""
    def play(self, quality, step='1', other_film=False, offered='1080p'):
        import test_own_pipeline_edges as edges
        home, opened = Home(), []
        ask = 'try1'
        home.setProperty(r.ASKED, ask)
        home.setProperty(r.RETRY, json.dumps({'ask': ask, 'at': 600, 'only': quality, 'lost': ['a'], 'lost_hosts': []}))
        real = edges.fake_kodi

        def kodi():
            mods, calls = real()
            mods['xbmcgui'].Window = lambda number: home
            return mods, calls

        def resolve(*a, **k):
            if other_film:
                r.take_retry(home, dict(VALUES, tmdb='1'))
                r.note_link(home, 'https://b.example/x', dict(VALUES, tmdb='1'), {'name': 'B'}, '4k')
            return 'https://x.example/y.mkv'
        import unittest.mock as mock
        case = edges.Main('test_the_log_says_whether_the_handle_was_answered')
        argv = ['plugin://x/', '7', '?action=own_play&type=movie&title=Heat&year=1995&tmdb=949&lost_id=%s&lost_step=%s&wait_for=%s' % (ask, step, quality)]
        with mock.patch.object(edges, 'fake_kodi', kodi):
            result, calls, error = case.run_main(argv, case.deps(search=edges.search_of([edges.row('a', offered, 2, 5)]), resolve=resolve, choose=None, linger=lambda *a: None,
                                                                 fallback=opened.append, peers=lambda *a: opened.append('peers')))
        self.assertIsNone(error)
        self.assertEqual(opened, [])
        return home, calls, result

    def test_the_same_quality_plays_and_is_noted_for_the_next_try(self):
        home, calls, _result = self.play('1080p')
        self.assertEqual(calls['resolved'], [(7, True)])
        link = json.loads(home.getProperty(r.LINK))
        self.assertEqual((link['asked'], link['at'], link['lost'], link['quality']), ('try1', 600, ['a'], '1080p'))

    def test_only_a_bigger_one_is_there_nothing_plays_and_nothing_is_said(self):
        home, calls, _result = self.play('720p', offered='2160p')
        self.assertEqual((calls['resolved'], calls['notes']), ([(7, False)], []))
        self.assertEqual(json.loads(home.getProperty(r.SAID)), {'ask': 'try1', 'what': 'failed'})

    def test_another_film_chosen_while_the_link_is_looked_for(self):
        home, calls, _result = self.play('1080p', other_film=True)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(json.loads(home.getProperty(r.LINK))['values']['tmdb'], '1')      # what the new film noted stays


class TheLostFileItself(unittest.TestCase):
    """Laptop, 2026-12-30: a lost hosted film searched every site again, 17 s, for a file whose address it had just had."""
    FILE = {'url': 'https://f.example/film.mkv', 'headers': {'Referer': 'https://f.example/'}, 'size': 4 << 30, 'type': 'video/x-matroska', 'quality': '1080p', 'site': '111477'}

    def play(self, status, step='1', file=True, debrid=()):
        import unittest.mock as mock
        import test_own_pipeline_edges as edges
        import hosted_sources as hs
        home, self.asked, self.searched = Home(), [], []
        home.setProperty(r.ASKED, 'try1')
        home.setProperty(r.RETRY, json.dumps(dict({'ask': 'try1', 'at': 600, 'only': '1080p', 'lost': [], 'lost_hosts': []}, **({'file': self.FILE} if file else {}))))
        real = edges.fake_kodi

        def kodi():
            mods, calls = real()
            mods['xbmcgui'].Window = lambda number: home
            return mods, calls

        def fetch(url, headers=None, byte_range=None, timeout=None):
            self.asked.append((url, (headers or {}).get('Referer'), timeout))
            return {'status': status, 'headers': {'content-type': 'video/x-matroska'}, 'body': '', 'final': url, 'error': ''}

        def hosted(request, cancel=None, log=None):
            self.searched.append('hosted')

        def search(*a, **k):
            self.searched.append('torrents')
            return 'ok', [], {}
        case = edges.Main('test_the_log_says_whether_the_handle_was_answered')
        argv = ['plugin://x/', '7', '?action=own_play&type=movie&title=Heat&year=1995&tmdb=949&lost_id=try1&lost_step=%s&wait_for=1080p' % step]
        with mock.patch.object(edges, 'fake_kodi', kodi), mock.patch.object(hs, 'default_fetch', fetch):
            result, calls, error = case.run_main(argv, case.deps(pool=list(debrid), search=search, hosted=hosted, hosted_late=hosted, choose=None, linger=lambda *a: None, open_hosted=lambda result, *a, **k: result.url))
        self.assertIsNone(error)
        return home, calls, result

    def test_it_is_played_again_without_any_search(self):
        import test_own_pipeline_edges as edges
        for debrid in ((), (edges.Service('torbox'),)):      # with a debrid service too: the film that was lost came from a host
            home, calls, result = self.play(206, debrid=debrid)
            self.assertEqual((calls['resolved'], self.searched), ([(7, True)], []))
            self.assertEqual(self.asked, [('https://f.example/film.mkv', 'https://f.example/', 3)])      # one look, three seconds at most
            self.assertTrue(result.url.startswith('https://f.example/film.mkv|'))
            link = json.loads(home.getProperty(r.LINK))
            self.assertEqual((link['file']['url'], link['at'], link['quality']), ('https://f.example/film.mkv', 600, '1080p'))

    def test_the_file_of_another_host_plays_the_same_way(self):      # HeldBack: found while the picture stood still
        _home, calls, result = self.play(206, step='2')
        self.assertEqual((calls['resolved'], self.searched, len(self.asked)), ([(7, True)], [], 1))
        self.assertTrue(result.url.startswith('https://f.example/film.mkv|'))
        _home, calls, _result = self.play(403, step='2')
        self.assertEqual((calls['resolved'], self.searched), ([(7, False)], ['hosted']))

    def test_one_that_no_longer_opens_is_searched_for_as_before(self):
        for status in (403, 404, 429, 0):
            _home, calls, _result = self.play(status)
            self.assertEqual((calls['resolved'], self.searched), ([(7, False)], ['hosted']), status)

    def test_nothing_known_about_it_nothing_asked(self):      # a link remembered from another day, a debrid file
        self.play(206, file=False)
        self.assertEqual((self.asked, self.searched), ([], ['hosted']))

    def test_only_the_first_try_gets_it(self):
        server = Server()
        server.open(VALUES)
        note = json.loads(server.home.getProperty(r.LINK))
        server.home.setProperty(r.LINK, json.dumps(dict(note, file=dict(self.FILE, quality=''))))
        server.watch.started()
        server.run_to(LOST_AT)
        self.assertEqual(server.end(), 'fresh')
        kept = json.loads(server.home.getProperty(r.RETRY))
        self.assertEqual((kept['file']['url'], kept['file']['quality']), (self.FILE['url'], '1080p'))
        server.open(server.plays[-1], start=LOST_AT)
        note = json.loads(server.home.getProperty(r.LINK))
        server.home.setProperty(r.LINK, json.dumps(dict(note, file=self.FILE)))
        server.watch.started()
        server.run_to(LOST_AT + 60)
        self.assertEqual(server.end(), 'other')
        self.assertNotIn('file', json.loads(server.home.getProperty(r.RETRY)))


class LeftAlone(unittest.TestCase):
    def lost(self, server, values=None, seconds=LOST_AT):
        server.open(dict(values or VALUES))
        server.run_to(seconds)
        return server

    def test_a_person_pressing_stop_in_the_middle(self):
        server = self.lost(Server())
        self.assertEqual(server.watch.stopped(False), '')
        self.assertEqual((server.plays, server.asked, server.said), ([], [], []))

    def test_a_stop_during_the_second_try(self):
        server = self.lost(Server())
        server.end()
        server.open(server.plays[-1], start=LOST_AT)
        self.assertEqual(server.watch.stopped(False), '')
        server.address = ''
        server.now += r.RETRY_WAIT + 1
        server.watch.tick()
        self.assertEqual((len(server.plays), server.asked), (1, []))

    def test_the_end_of_the_film(self):
        server = self.lost(Server(), seconds=SECONDS * r.NEAR_END)
        self.assertEqual(server.end(), '')

    def test_a_jump_to_the_end(self):
        server = self.lost(Server())
        server.watch.seek(SECONDS - 2)
        self.assertEqual(server.end(), '')
        self.assertFalse(r.ended_early(server.home))

    def test_a_video_on_a_tv(self):
        server = self.lost(Server())
        server.home.setProperty('KodiIOS.AirPlay.Card', 'Sending')
        self.assertEqual(server.end(), '')

    def test_live_tv_a_trailer_and_an_unknown_length(self):
        server = self.lost(Server(), values=dict(VALUES, type='live'))
        self.assertEqual(server.end(), '')
        server = Server()
        server.open(VALUES)
        server.address = 'https://trailers.example/t.mp4'        # not the link our route handed over
        server.watch.started()
        server.position = 40
        server.watch.tick()
        self.assertEqual(server.end(), '')
        self.assertFalse(r.early(40, 0))

    def test_reconnecting_after_ten_still_seconds_and_never_while_paused(self):
        server = self.lost(Server())
        for paused, said in ((True, []), (False, [r.RECONNECTING])):
            server.paused = paused
            for _ in range(4):
                server.now += 4
                server.watch.tick()
            self.assertEqual(server.said, said)

    def test_a_retry_that_never_shows_a_picture_ends_in_the_card(self):
        server = self.lost(Server())
        server.end()
        server.now += r.RETRY_WAIT + 1
        server.watch.tick()
        self.assertEqual(len(server.asked), 1)

    def test_a_retry_the_person_canceled_asks_nothing(self):
        server = self.lost(Server())
        server.end()
        r.canceled(server.home, server.plays[-1])
        server.watch.tick()
        server.now += r.RETRY_WAIT + 1
        server.watch.tick()
        self.assertEqual(server.asked, [])

    def test_an_ordinary_play_forgets_an_old_note(self):
        home = Home()
        home.setProperty(r.RETRY, json.dumps({'leave': ['x']}))
        home.setProperty(r.LINK, 'x')
        self.assertEqual(r.take_retry(home, VALUES), {})
        self.assertEqual(home.getProperty(r.LINK), '')
        self.assertEqual(home.getProperty(r.RETRY), '')


class Joined(unittest.TestCase):
    def test_no_next_episode_after_an_early_end(self):
        asked = []
        binger = binge.Binge(lambda *a: {}, lambda c: True, asked.append, early=lambda: True)
        binger.item = {'type': 'episode'}
        self.assertFalse(binger.stopped({'end': True}))
        self.assertEqual(asked, [])

    def test_a_left_out_host_is_not_even_read(self):
        import hosted_sources
        read = []
        fetch = lambda url, **k: read.append(url) or {'status': 404, 'headers': {}}
        first = hosted_sources.without_hosts(fetch, ['host1.example'])
        self.assertIs(hosted_sources.without_hosts(fetch, None), fetch)      # another scan beside it leaves nothing out, and changes nothing for the first
        self.assertIsNone(hosted_sources.check_file('https://a.host1.example/f.mkv', '', first, gate=True))
        self.assertEqual(read, [])
        first('https://a.host1.example/page')
        hosted_sources.check_file('https://b.host2.example/f.mkv', '', first, gate=True)
        self.assertEqual(len(read), 2)      # its pages, and other hosts' files, are read as ever
        self.assertEqual(r.host_of('https://a.host1.example/f.mkv|User-Agent=x'), hosted_sources.family('https://a.host1.example/f.mkv'))

    def test_the_remembered_link_is_watched_and_never_used_for_a_retry_or_a_choice(self):
        watch = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
        entry = (watch / 'default.py').read_text(encoding='utf-8')
        line = next(l for l in entry.splitlines() if "params.get('ios_choose')" in l)
        asked = compile(line.split('#')[0].strip()[3:].rstrip().rstrip(':'), 'x', 'eval')
        for params, remembered in (({}, True), ({'choose': '1'}, False), ({'ios_choose': '1'}, False), ({'lost_step': '0'}, False), ({'lost_step': '2'}, False)):
            self.assertEqual(bool(eval(asked, {'params': params})), remembered, params)
        for url in (r.retry_url({'values': VALUES}, 0), r.retry_url({'values': VALUES}, 1), r.choose_url({'values': VALUES})):
            self.assertFalse(eval(asked, {'params': dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))}), url)
        dialog = (watch / 'resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8')
        self.assertIn('_watched(entry,url,remembered)', dialog[dialog.index('def fast_stream'):])

    def test_a_locked_phone_is_away_and_one_that_cannot_say_is_not(self):
        import app_state
        self.assertIn('background=app_state.background)', (BOOT / 'service.py').read_text(encoding='utf-8'))
        for at, (state, away) in enumerate(((app_state.ACTIVE, False), (app_state.INACTIVE, False), (app_state.BACKGROUND, True), (None, False))):      # None: Android
            self.assertEqual(away, app_state.background(clock=lambda: 1000.0 * (at + 1), read=lambda: state))
        app_state._cache.update(at=-10.0, value=None)

    def test_phone_and_pc_both_start_the_watch(self):
        phone = (LIB.parents[1] / 'service.py').read_text(encoding='utf-8')
        pc = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/next_after.py').read_text(encoding='utf-8')
        for text in (phone, pc):
            self.assertIn('stream_recovery.kodi_watch(xbmc,xbmcgui,', text.replace(', ', ','))
            self.assertIn('watch.waitForAbort(watch.pace())', text)
            self.assertIn('ended_early', text)
            compile(text, 'x', 'exec')


if __name__ == '__main__':
    unittest.main()

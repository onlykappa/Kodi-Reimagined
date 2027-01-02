"""The card while a P2P stream starts, and the small one while a skip waits (board p2p-loader-01, approved 2026-12-26): each screen's words from what is known, never a stand-in number;
the skin file; the words' room in six languages. No Kodi, no engine."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/windows/ui'), str(shared_files.LIB)]
import p2p_direct as pd                    # noqa: E402
import p2p_skip                            # noqa: E402
import p2p_start as ps                     # noqa: E402
import peer_card as pc                     # noqa: E402
import peer_window                         # noqa: E402
import peercard                            # noqa: E402
import test_p2p_direct as direct           # noqa: E402

MB = 1000000


class Start(unittest.TestCase):
    def setUp(self):
        self.clock, self.shown = [100.0], {}
        self.card = pc.Card(self.shown.__setitem__, lambda k: self.shown.pop(k, None), need_of=lambda c: None, kicker='Severance', tag='S1 E1', now=lambda: self.clock[0])

    def at(self, key):
        return self.shown.get('IOSTorrent.' + key, '')

    def boxes(self):
        self.assertEqual((self.at('Tiles'), [self.at('Tile.%d.Label' % n) for n in (1, 2, 3)]), ('3', ['Peers', 'Speed', 'Loaded']))      # always the same three
        return tuple(self.at('Tile.%d.Value' % n) for n in (1, 2, 3))      # '' is the grey dash

    def face(self):
        return (self.at('Step'), self.at('Head'), self.at('Sub'), self.at('Msg'), self.at('Start.Pct'), self.at('Link'))

    def lead(self, **more):
        self.row = getattr(self, 'row', {'quality': '1080p', 'torrent_hash': 'a'})
        return dict({'row': self.row, 'size': 2.1e9, 'need': 9 * MB, 'loaded': 3.4 * MB, 'speed': 700000.0, 'connected': 18, 'known': 192}, **more)

    def race(self, n=4, speed=1.2 * MB):
        self.card.racing({'racing': n, 'people': 18, 'speed': speed, 'lead': None})

    def winner(self, **more):
        self.card.open(7, 7)
        lead = self.lead(**more)
        self.card.racing({'racing': 4, 'people': 18, 'speed': 1.2 * MB, 'lead': lead})
        self.card.start_try(1, lead['row'])

    def one(self, **more):
        lead = self.lead(**more)
        self.card.given({k: lead[k] for k in ('need', 'loaded', 'speed', 'connected', 'known')})
        self.card.tick(3, 90)

    def test_screens_1_and_2_the_vpn_then_who_can_send(self):
        self.card.vpn()
        self.assertEqual(self.face(), ('1', 'Severance', 'S1 E1', 'Nothing is loaded until the VPN is on.', '', ''))
        self.assertEqual(self.boxes(), ('', '', ''))
        self.card.open(7, 0)
        self.assertEqual(self.face(), ('2', 'Severance', 'S1 E1', 'Checking who can send each version.', '', ''))
        self.assertEqual(self.boxes(), ('', '', ''))      # nobody counted yet: no 0
        self.card.counted([{'live': (100, 92)}, {'live': (0, 0)}])
        self.assertEqual(self.boxes(), ('192', '', ''))

    def test_screen_3_choosing_has_no_percent(self):
        self.card.open(7, 7)
        self.card.counted([{'live': (100, 92)}])
        self.race()
        self.assertEqual(self.face(), ('3', 'Severance', 'S1 E1', 'Trying 4 versions. The first one ready starts.', '', ''))
        self.assertEqual(self.boxes(), ('18 of 192', '1.2 MB/s', ''))
        self.race(speed=None)      # a reading that says nothing does not bring the dash back
        self.assertEqual(self.boxes(), ('18 of 192', '1.2 MB/s', ''))

    def test_one_version_alone_is_not_one_of_many(self):
        self.card.open(1, 1)
        self.race(1)
        self.assertEqual(self.at('Msg'), 'Loading the opening.')

    def test_screens_4_and_5_the_opening_then_the_picture(self):
        self.winner()
        self.one()
        self.assertEqual(self.face(), ('3', 'Severance', 'S1 E1 · 1080p · 2.1 GB', 'Loading the opening.', '37', ''))
        self.assertEqual((self.at('Bar.Left'), self.at('Bar.Right'), self.boxes()), ('37%', 'About 8 s left', ('18 of 192', '700 kB/s', '3.4 of 9 MB')))
        self.one(loaded=9 * MB, speed=None)
        self.assertEqual((self.at('Msg'), self.at('Start.Pct'), self.at('Bar.Right'), self.boxes()), ('Starting the picture.', '100', '', ('18 of 192', '700 kB/s', '9 of 9 MB')))

    def test_screens_6_and_7_slow_and_nothing_arriving(self):
        self.winner(speed=150000.0, loaded=2.1 * MB)      # 46 s to go
        self.one(speed=150000.0, loaded=2.1 * MB)
        self.assertEqual((self.at('Head'), self.at('Msg'), self.at('Bar.Right'), self.at('Link')), ('Severance', 'Slower than usual.', 'About 50 s left', '1'))
        self.clock[0] += ps.QUIET
        self.one(speed=0.0, loaded=2.1 * MB)
        self.assertEqual((self.at('Msg'), self.at('Bar.Right'), self.boxes()[1], self.at('Link')), ('Nothing is arriving.', '', '0 kB/s', '1'))
        self.one()
        self.assertEqual((self.at('Msg'), self.at('Link')), ('Loading the opening.', ''))
        self.clock[0] += ps.SLOW_AFTER
        self.one()
        self.assertEqual((self.at('Msg'), self.at('Link')), ('Slower than usual.', '1'))      # 20 s without a picture

    def test_the_bar_never_goes_back_when_more_is_needed_than_was_known(self):
        self.winner()
        self.one(need=8 * MB, loaded=7 * MB)
        self.one(need=17 * MB, loaded=8.4 * MB)      # the end of the file is needed too (Sir's round 4: the bar fell from 99 % to 50 %)
        self.assertEqual((self.at('Start.Pct'), self.at('Bar.Left'), self.boxes()[2]), ('87', '87%', '8.4 of 17 MB'))
        self.one(need=17 * MB, loaded=12.6 * MB)
        self.assertTrue(87 < int(self.at('Start.Pct')) < 100, self.at('Start.Pct'))
        self.one(need=17 * MB, loaded=17 * MB)
        self.assertEqual(self.at('Start.Pct'), '100')

    def test_one_quick_second_does_not_throw_the_time_about(self):
        self.winner()
        for _n in range(6):
            self.clock[0] += 1
            self.one(speed=400000.0)
        before = self.at('Bar.Right')
        self.clock[0] += 1
        self.one(speed=1500000.0)
        self.assertEqual(before, 'About 15 s left')      # 5.6 MB at 400 kB/s, in steps of 5
        self.assertEqual(self.at('Bar.Right'), 'About 10 s left')      # not the 4 s that one second says

    def test_one_more_part_has_no_made_up_amount(self):
        self.card.open(7, 7)
        self.card.start_try(1, self.lead()['row'])
        self.card.given({'need': 13 * MB, 'loaded': None, 'speed': 700000.0, 'connected': 18, 'known': 192, 'late': True})
        self.card.tick(3, 90)
        self.assertEqual((self.at('Msg'), self.at('Start.Bar'), self.boxes()), ('One more part, from the end of the file', '', ('18 of 192', '700 kB/s', '')))

    def test_screen_8_nobody_can_send_it(self):
        self.card.open(7, 7)
        self.card.counted([{'live': (30, 11)}])
        for n in range(4):
            self.card.lost({'torrent_hash': 'n%d' % n}, 'nopeers')
        self.card.lost({'torrent_hash': 's1'}, 'silent')
        self.card.start_try(1, {'torrent_hash': 'S1'})      # the one that gets another turn is counted once
        self.card.end_try('silent', 30)
        self.card.fail()
        self.assertEqual((self.at('View'),) + self.face(), ('failed', '3', 'Severance', 'S1 E1', 'Nobody can send it right now. 5 versions checked.', '', '1'))
        self.assertEqual(self.boxes(), ('0 of 41', '', ''))
        self.card.lost({'torrent_hash': 'x'}, 'late')      # that one did send: the sentence does not say nobody can
        self.card.fail()
        self.assertEqual((self.at('Msg'), self.boxes()), ('No version started. 6 versions checked.', ('', '', '')))

    def test_the_headline_has_no_year_and_a_film_shows_it_under(self):
        self.card.s.update(kicker='Heat (1995)', tag='')
        self.card.vpn()
        self.assertEqual((self.at('Head'), self.at('Sub')), ('Heat', '1995'))

    def test_closing_leaves_nothing_behind(self):
        self.winner()
        self.card.close()
        self.assertEqual({k: v for k, v in self.shown.items() if k.startswith('IOSTorrent.')}, {})


class Skin(unittest.TestCase):
    def test_the_file_parses_and_the_presses_reach_the_script(self):
        text = peercard.xml()
        page = ET.fromstring(text.split('?>', 1)[1])
        ids = [c.get('id') for c in page.iter('control') if (c.get('id') or '').startswith('995')]
        self.assertEqual(sorted(ids), ['9951', '9952', '9953', '9954', '9955', '9956'])
        for ident, action in ((peercard.STOP, 'SetProperty(%s,1,home)' % peer_window.STOP_PROPERTY), (peercard.OTHER, 'SetProperty(%s,1,home)' % peer_window.OTHER_PROPERTY),
                              (peercard.BACK_TO, 'SetProperty(KodiIOS.PeerSkip,back,home)'), (peercard.SKIP_STOP, 'SetProperty(KodiIOS.PeerSkip,stop,home)')):
            button = next(c for c in page.iter('control') if c.get('id') == str(ident))
            self.assertEqual(button.findtext('onclick'), action)
        self.assertEqual((peercard.OTHER, peercard.BACK_TO, peercard.SKIP_STOP), (peer_window.OTHER, peer_window.BACK_TO, peer_window.SKIP_STOP))

    def test_both_faces_keep_every_part_in_its_place(self):
        page = ET.fromstring(peercard.xml().split('?>', 1)[1])
        where = {c.get('id'): (c.findtext('left'), c.findtext('top'), c.findtext('width')) for c in page.iter('control') if c.get('id')}
        self.assertEqual(where[str(peercard.STOP)], where[str(peercard.CLOSE)])      # Stop becomes Close
        self.assertEqual(where[str(peercard.OTHER)], where[str(peercard.ANOTHER)])
        self.assertEqual(where[str(peercard.STOP)][1], '680')

    def test_the_words_fit_in_every_language(self):
        import notifications_skin
        import reimagined_words as words
        import reimagined_wordsui as wordsui
        # (width, size, bold, filling, lines)
        room = {'Trying %d versions': (708, 26, False, 4, 1), 'The first one ready starts': (708, 26, False, None, 1), 'Slower than usual': (708, 26, False, None, 1),
                'Loading the opening.': (708, 26, False, None, 1), 'Starting the picture': (708, 26, False, None, 1), 'Checking who can send each version.': (708, 26, False, None, 1),
                'Nothing is loaded until the VPN is on.': (708, 26, False, None, 2), 'One more part, from the end of the file': (708, 26, False, None, 2),
                'Loading this part': (780, 46, True, None, 1), 'Back to %s': (344, 26, True, '1:12:05', 1), 'Peers': (209, 22, False, None, 1), 'Speed': (209, 22, False, None, 1),
                'Loaded': (209, 22, False, None, 1), 'Finding peers': (225, 22, False, None, 1), 'Loading': (225, 22, False, None, 1), 'Try another stream': (516, 26, True, None, 1)}
        for code in words.NATIVE:
            said = {english: text or english for _, ctx, english, text in words.entries(wordsui.LANGUAGE_DIR / code / 'strings.po') if not ctx}
            for english, (width, size, bold, fill, lines) in room.items():
                text = said.get(english, english)
                text = text % fill if fill is not None else text
                self.assertLessEqual(notifications_skin.text_width(text, size, bold), width * lines, (code, text))


class Skips(direct.Base):
    """The film's own server with a skip into a part that is not there, and the card's logic beside it. The film's clock is stepped by hand; what goes through a socket is waited for
    by what it does, never by the time it takes."""
    def setUp(self):
        self.now = [1000.0]
        change = mock.patch.object(pd, 'time', types.SimpleNamespace(monotonic=lambda: self.now[0], time=time.time, sleep=lambda seconds: time.sleep(0.01)))
        change.start()
        self.addCleanup(change.stop)

    def until(self, there, step=0.0):
        """Waits for what the servers do; `step` made-up seconds go by with each look."""
        for _n in range(6000):
            if there():
                return
            self.now[0] += step
            time.sleep(0.01)
        self.fail('it never came')

    def begin(self):
        engine = self.engine(direct.mkv(direct.SIZE), begin=range(4))
        film = self.film(engine, answer=10 ** 6)      # Kodi is not sent round, however many steps the clock makes
        film.started = True
        direct.Kodi(film.url, 20).read(0, 1000)
        self.until(lambda: film.last and not film.clients, step=0.1)      # Kodi closed that read, so nothing of it comes any more
        self.assertIsNone(film.skipping())
        ended = []

        def read():
            try:
                direct.Kodi(film.url, 20).open(20 * direct.PIECE).read(100)
            except Exception:
                ended.append(1)
        threading.Thread(target=read, daemon=True).start()
        self.until(lambda: film.skip)
        self.now[0] += 0.8
        return engine, film, ended

    def test_a_skip_that_waits_is_seen_and_going_back_ends_it_and_asks_for_nothing(self):
        engine, film, ended = self.begin()
        self.assertIsNotNone(film.skipping())
        self.until(lambda: film.ahead, step=0.1)      # after a second the parts further ahead are asked for
        with film.lock:
            ahead = {pull.begin for pull in film.ahead.values()} | {20 * direct.PIECE}
        self.until(lambda: ahead <= {begin for begin, _end in list(engine.asked)})
        before = len(engine.asked)
        film.give_up()
        self.until(lambda: ended)
        self.assertEqual((ended, film.skipping(), film.ahead), ([1], None, {}))
        with self.assertRaises(Exception):      # Kodi's own second try for that place does not wait again
            answer = direct.Kodi(film.url, 20).open(20 * direct.PIECE)
            raise OSError(answer.status) if answer.status == 404 else AssertionError(answer.status)
        self.assertEqual(len(engine.asked), before)
        self.assertEqual(direct.Kodi(film.url, 20).read(5000, 100), engine.data(5000, 5100))      # where the film was plays on
        self.assertIsNone(film.skipping())

    def test_a_skip_whose_part_comes_is_over(self):
        engine, film, _ended = self.begin()
        engine.have.update(range(40))
        direct.Kodi(film.url, 20).read(20 * direct.PIECE, 5 * direct.PIECE)
        self.until(lambda: film.skip is None)
        self.now[0] += 1      # not only quiet because bytes came a moment ago
        self.assertIsNone(film.skipping())

    def test_the_card_comes_after_a_second_and_goes_back_to_where_the_film_was(self):
        clock, waiting, done, cards = [10.0], [None], [], []
        film = types.SimpleNamespace(skipping=lambda: waiting[0], give_up=lambda: done.append('read ended'), closed=threading.Event())
        player = types.SimpleNamespace(isPlaying=lambda: True, getTime=lambda: 725.0 if waiting[0] is None else 1450.0, seekTime=lambda at: done.append(at))
        pressed = [None]

        def make(props):
            cards.append(props)
            return types.SimpleNamespace(answer=lambda: pressed[0], close=lambda: done.append('card closed'))
        skip = p2p_skip.Skip(film, player, make, lambda: done.append('stop'), 'Severance', clock=lambda: clock[0], sleep=lambda s: None)
        skip.look()
        waiting[0] = clock[0] = 11.0
        skip.look()
        self.assertEqual(cards, [])
        skip.seeked(1450)
        clock[0] = 12.1
        skip.look()
        self.assertEqual(cards, [{'pe.sub': 'Severance · 24:10', 'pe.back': 'Back to 12:05'}])
        pressed[0] = 'back'
        skip.look()
        self.assertEqual(done, ['card closed', 725.0, 'read ended'])      # told to go back before the read ends
        pressed[0] = 'stop'
        skip.look()
        skip.look()
        self.assertIn('stop', done)

    def test_a_running_film_whose_piece_is_missing(self):
        """The film's server gives out what it kept once Kodi has nothing left, and the watch hears since when nothing came. A skip has its own card."""
        clock, missing, at, left, told = [10.0], [0.0], [100.0], [30.0], []
        film = types.SimpleNamespace(skipping=lambda: None, missing=lambda: missing[0], hungry=False, closed=threading.Event())
        player = types.SimpleNamespace(isPlaying=lambda: True, getTime=lambda: at[0])
        skip = p2p_skip.Skip(film, player, lambda props: None, lambda: None, clock=lambda: clock[0], left=lambda: left[0], tell=told.append, now=lambda: 5000.0)

        def look(**more):
            clock[0] += 0.5
            skip.look()
        look()
        self.assertEqual((film.hungry, told), (False, []))
        missing[0] = 2.0
        for _n in range(6):      # the picture still runs from the buffer
            at[0] += 0.5
            look()
        self.assertEqual((film.hungry, told), (False, [4998.0]))
        left[0] = 0.8
        at[0] += 0.5
        look()
        self.assertTrue(film.hungry)
        missing[0] = 0.0
        look()
        self.assertEqual((film.hungry, told), (False, [4998.0, None]))
        missing[0], left[0] = 2.0, None      # Kodi does not say what it holds: the picture that stands says it
        for _n in range(3):
            look()
        self.assertFalse(film.hungry)
        for _n in range(2):
            look()
        self.assertTrue(film.hungry)
        film.skipping = lambda: 9.0
        skip.wait_for_piece()
        self.assertEqual(told[-1], None)

    def test_a_wait_that_is_no_skip_brings_no_card(self):
        engine = self.engine(direct.mkv(direct.SIZE), begin=range(4))
        film = self.film(engine, drip_every=0.4)
        film.started = True
        threading.Thread(target=lambda: self.quiet(film), daemon=True).start()
        self.until(lambda: film.last and 4 in engine.hurry)      # it waits for the fifth piece
        for _n in range(4):
            self.now[0] += 0.6
            self.assertIsNone(film.skipping())

    @staticmethod
    def quiet(film):
        try:
            direct.Kodi(film.url, 9).open(0).read()
        except Exception:
            pass


class Link(unittest.TestCase):
    def test_the_link_is_read_like_stop(self):
        props = {}
        home = types.SimpleNamespace(getProperty=lambda k: props.get(k, ''), setProperty=props.__setitem__, clearProperty=lambda k: props.pop(k, None))
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda n: home, getScreenWidth=lambda: 960)}):
            box = peer_window.Progress()
            self.assertFalse(box.another())
            props[peer_window.OTHER_PROPERTY] = '1'
            self.assertTrue(box.another())
            self.assertFalse(box.iscanceled())
            box.update()
            self.assertEqual(props[peer_window.SMALL], '1')
            box.close()
            self.assertFalse(box.another())


if __name__ == '__main__':
    unittest.main()

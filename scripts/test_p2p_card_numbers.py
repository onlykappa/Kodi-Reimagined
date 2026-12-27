"""The P2P card shows only what was measured (Sir, 2026-12-26: "it should show a genuine number and it should only show whats needed to start"). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'scripts')]
import p2p_direct                         # noqa: E402
import p2p_race                           # noqa: E402
import peer_card as pc                    # noqa: E402
from test_p2p_race import Engine, at, row  # noqa: E402

MB = 1000000
PIECE4 = 4 << 20


def numbers(**more):
    return dict({'need': 9 * MB, 'loaded': 3.4 * MB, 'speed': 700000.0, 'connected': 18, 'known': 192}, **more)


class Texts(unittest.TestCase):
    def test_needed_is_rounded_up_and_loaded_never_says_all_before_it_is(self):
        self.assertEqual(pc.start_text(numbers()), '3.4 of 9 MB')
        self.assertEqual(pc.start_text(numbers(need=4.2 * MB, loaded=4.2 * MB)), '5 of 5 MB')      # all there: never '4.1 of 5' (Sir, 2026-12-26)
        self.assertEqual(pc.start_text(numbers(need=8.2 * MB, loaded=8.19 * MB)), '8.1 of 9 MB')
        self.assertEqual(pc.start_text(numbers(need=17.3 * MB, loaded=12.9 * MB)), '12 of 18 MB')
        self.assertEqual(pc.start_pct(numbers()), 37)
        self.assertEqual(pc.left_text(pc.start_left(numbers())), 'About 8 s left')

    def test_what_is_not_known_is_empty(self):
        for gone in ('need', 'loaded'):
            self.assertEqual((pc.start_text(numbers(**{gone: None})), pc.start_pct(numbers(**{gone: None})), pc.start_left(numbers(**{gone: None}))), ('', None, None))
        self.assertEqual((pc.start_left(numbers(speed=None)), pc.start_left(numbers(speed=0.0)), pc.speed_text(numbers(speed=None)), pc.speed_text(numbers(speed=0.0))), (None, None, '', '0 kB/s'))
        self.assertEqual((pc.people_text(numbers(connected=None)), pc.people_text(numbers(known=None)), pc.people_text(numbers(known=5))), ('', '18', '18'))

    def test_big_and_small_pieces(self):
        for piece, size, whole in ((PIECE4, 300 << 20, 5), (512 << 10, 300 << 20, 2)):      # one piece of 4 MB; three of half a MB (6 s of this file)
            _bytes, pieces = p2p_direct.opening({'size': size, 'at': 0, 'piece': piece}, 1320)
            self.assertTrue(pc.start_text(numbers(need=len(pieces) * piece, loaded=0)).endswith('of %d MB' % whole), (piece, len(pieces)))


class Card(unittest.TestCase):
    def card(self, need_of=lambda c: None, engine=None):
        shown = {}
        reader = type('R', (), {'mark': lambda s: None, 'read': lambda s: engine})()
        return pc.Card(shown.__setitem__, lambda k: shown.pop(k, None), engine_read=reader, need_of=need_of), shown

    def test_no_default_and_no_setting_is_ever_shown(self):
        card, shown = self.card(engine={'pct': 0, 'peers': (3, 12), 'seeds': (2, 6), 'speed': 0.0, 'connected': 3})
        card.open(7, 5)
        card.start_try(1, {'quality': '1080p', 'size': 2.1e9})
        card.tick(2, 90)
        self.assertNotIn(' MB', ' '.join(str(v) for v in shown.values()))
        card.given({'need': None, 'loaded': None, 'speed': None, 'connected': None, 'known': None})
        card.tick(3, 90)
        self.assertNotIn(' MB', ' '.join(str(v) for v in shown.values()))

    def test_the_engines_own_way_counts_front_and_end_of_this_file(self):
        card, shown = self.card(need_of=lambda c: 17 * MB, engine={'pct': 50, 'peers': (9, 30), 'seeds': (4, 10), 'speed': 1000.0, 'connected': 9})
        card.open(7, 5)
        card.start_try(1, {'quality': '1080p'})
        card.tick(5, 90)
        self.assertEqual([shown['IOSTorrent.Tile.%d.Value' % n] for n in (1, 2, 3)], ['9 of 20', '1.0 MB/s', '8.5 of 17 MB'])
        self.assertEqual((shown['IOSTorrent.Pct'], shown['IOSTorrent.Bar.Right']), ('50', 'About 8 s left'))

    def test_no_part_of_one_version_is_shown_until_it_is_the_one(self):
        card, shown = self.card()      # board p2p-loader-02 screen 3: while several load there is no honest percent
        card.open(7, 5)
        a, b = {'quality': '1080p', 'size': 9e9}, {'quality': '720p', 'size': 1e9}
        for lead, row_, size in ((numbers(), a, 2.1e9), (numbers(need=2 * MB, loaded=1.0 * MB), b, 1e9)):      # the one in front changes: the card does not
            card.racing({'racing': 4, 'people': 20, 'speed': 9e5, 'lead': dict(lead, row=row_, size=size)})
            self.assertEqual((shown['IOSTorrent.Tile.3.Value'], shown['IOSTorrent.Start.Pct'], shown['IOSTorrent.Sub']), ('', '', ''))
        card.start_try(1, b)      # it wins: its numbers come up
        self.assertEqual((card.s['numbers']['need'], shown['IOSTorrent.Tile.3.Value']), (2 * MB, '1.0 of 2 MB'))
        self.assertIn('720p', shown['IOSTorrent.Sub'])
        card.start_try(2, a)      # another one starts with none
        self.assertEqual((card.s['numbers'], shown['IOSTorrent.Tile.3.Value'], shown['IOSTorrent.Start.Pct']), ({}, '', ''))

    def test_who_can_send_is_counted_or_not_said(self):
        card, _shown = self.card()
        card.open(3, 3)
        card.counted([{}, {}])
        self.assertIsNone(card.s.get('senders'))
        card.counted([{'live': (100, 40)}, {'live': (0, 0)}, {'dht': 5, 'live': (5, 0)}, {}])
        self.assertEqual((card.s['senders'], card.s['reachable']), (2, 145))


class Race(unittest.TestCase):
    def test_the_race_names_the_one_in_front_only_when_its_details_are_there(self):
        rows, said, engine = [row(x) for x in 'ab'], [], Engine({'a': at(100000), 'b': at(400000)})
        engine.total = {'a': 0.0, 'b': 0.0}

        def sleep(seconds):
            engine.now += seconds
            for x, rate in (('a', 100000), ('b', 400000)):
                engine.total[x] += rate * seconds
        detail = {'videos': 1, 'size': 1000 << 20, 'need': 8 << 20, 'head': 8 << 20}
        p2p_race.run(rows, lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: None, lambda r: detail if engine.now >= 3 else None, clock=lambda: engine.now, sleep=sleep,
                     pause=lambda s: None, state=said.append)
        p2p_race.settle()
        self.assertEqual((said[0]['racing'], said[0]['lead']), (2, None))
        lead = said[-1]['lead']
        self.assertIs(lead['row'], rows[1])
        self.assertEqual(lead['need'], 8 << 20)
        self.assertLessEqual(lead['loaded'], lead['need'])


if __name__ == '__main__':
    unittest.main()

"""The best three of the picked quality start together and the first that loads is played; every other one is removed, also on Back or a silent engine. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import p2p_files  # noqa: E402
import p2p_race  # noqa: E402
import source_contract  # noqa: E402


def row(letter, quality='1080p', size=1.2e9, name='Show.S01E02.1080p', **more):
    return dict({'torrent_hash': letter * 40, 'quality': quality, 'size': size, 'name': name}, **more)


class Engine:
    def __init__(self, rates, silent=False):
        self.rates, self.silent, self.added, self.now = rates, silent, [], 0
        self.hanging = None

    def start(self, magnet, whole=True):
        self.added.append(magnet)
        self.parts = getattr(self, 'parts', []) + ([] if whole else [magnet])
        return self.hanging

    def only_wanted(self, torrent, failed):
        self.narrowed = getattr(self, 'narrowed', []) + [torrent[0]]
        if getattr(self, 'refuses', False):
            failed.append('OSError')
        return type('Done', (), {'is_alive': lambda self: False})()

    def torrents(self):
        if self.silent:
            raise OSError
        return [{'id': h * 40, 'rate': rate(self.now), 'progress': 100.0 * getattr(self, 'total', {}).get(h, 0) / (1000 * 1024 * 1024),
                 'seeders': getattr(self, 'people', {}).get(h, lambda now: 0)(self.now)} for h, rate in self.rates.items() if h in self.added]


MB = 1024 * 1024


def race(rates, rows=None, silent=False, cancel_at=None, time_left=240, need=None, videos=None, sizes=None, head=None, had=None, episode='', refuses=False, late=False, people=None, **extra):
    """rates: hash letter -> bytes a second at a time; progress follows the rate. need: letter -> bytes before the start (3 MB)."""
    engine = Engine(rates, silent)
    engine.refuses, engine.people = refuses, {h: count if callable(count) else (lambda now, count=count: count) for h, count in (people or {}).items()}
    engine.total = {h: float((had or {}).get(h, 0)) for h in rates}
    rows, order, removed, packed, marks = rows or [row(x) for x in 'abc'], [], [], [], []

    def sleep(seconds):
        engine.now += seconds
        for h in rates:
            engine.total[h] += rates[h](engine.now) * seconds

    def details(r):
        letter = r['torrent_hash'][0]
        if late and letter not in engine.added:      # no .torrent until the engine has it
            return None
        return {'episode': letter in episode, 'videos': (videos or {}).get(letter, 1), 'size': (sizes or {}).get(letter, 1000 * MB), 'need': (need or {}).get(letter, 3 * MB), 'head': (head or {}).get(letter, (need or {}).get(letter, 3 * MB))}
    result = p2p_race.run(rows, lambda r: r['torrent_hash'][0], engine, lambda r: order.append(('noted', r['torrent_hash'][0], len(engine.added))),
                          lambda r: removed.append(r['torrent_hash'][0]), details, pack=lambda r: packed.append(r['torrent_hash'][0]),
                          cancel=(lambda: cancel_at is not None and engine.now >= cancel_at), clock=lambda: engine.now, sleep=sleep,
                          time_left=lambda: time_left - engine.now, pause=lambda s: None, mark=lambda text, **more: marks.append((text, more)), **extra)
    p2p_race.settle()
    return result, engine, order, removed, packed


def never(now):
    return 0


def at(speed, begins=0):
    return lambda now: speed if now > begins else 0


class Eligible(unittest.TestCase):
    def test_only_the_one_episode_of_the_picked_quality(self):
        rows = [row('a'), row('b', quality='720p'), row('c', name='Show.Season.1.Complete.1080p'), row('d', size=30e9), row('e', name='Show.S01E03.1080p'),
                row('f', name='Show 1x02 1080p'), row('g', dead=True), row('h', name='show s01e02 1080p')]
        got = p2p_race.eligible(rows, {'media_type': 'episode', 'season': '1', 'episode': '2'}, '1080p')
        self.assertEqual([r['torrent_hash'][0] for r in got], ['a', 'f'])


class Race(unittest.TestCase):
    def test_the_one_that_starts_soonest_wins_over_a_faster_one_with_big_pieces(self):
        (winner, _t, _s), engine, order, removed, _p = race({'a': at(200_000), 'b': at(100_000), 'c': never}, need={'a': 23 * MB, 'b': 2_500_000})
        self.assertEqual((winner['torrent_hash'][0], sorted(removed)), ('b', ['a', 'c']))
        self.assertLess(engine.now, p2p_race.TAKE_BEST)
        self.assertEqual(order[:3], [('noted', 'a', 0), ('noted', 'b', 1), ('noted', 'c', 2)])

    def test_the_missing_end_piece_is_never_counted_as_there(self):
        got = {'progress': 90.0}
        detail = {'size': 100 * MB, 'need': 24 * MB, 'head': 16 * MB}
        self.assertEqual(p2p_race.time_to_start(detail, got, [1 * MB]), 8.0)

    def test_of_two_that_start_about_as_soon_the_one_that_can_keep_playing_wins(self):
        (winner, _t, _s), *_ = race({'a': at(1_000_000), 'b': at(900_000), 'c': never}, sizes={'a': 4000 * MB, 'b': 700 * MB})
        self.assertEqual(winner['torrent_hash'][0], 'b')

    def test_data_from_an_earlier_stream_is_ready_but_one_that_is_loading_goes_first(self):
        (winner, _t, _s), engine, *_ = race({'a': never, 'b': at(400_000), 'c': never}, had={'a': 30 * MB}, head={'a': 2 * MB, 'b': 2 * MB, 'c': 2 * MB})
        self.assertEqual(winner['torrent_hash'][0], 'b')

    def test_data_from_an_earlier_stream_is_taken_when_nothing_else_starts_in_time(self):
        (winner, _t, _s), engine, *_ = race({'a': never, 'b': never, 'c': never}, had={'a': 30 * MB})
        self.assertEqual((winner['torrent_hash'][0], engine.now), ('a', 15))

    def test_a_racing_version_the_engine_paused_gets_a_line(self):
        engine = Engine({'a': never, 'b': never})
        engine.torrents = lambda: [{'id': 'a' * 40, 'rate': 0, 'progress': 0.0, 'code': 8}]
        marks = []
        p2p_race.run([row(x) for x in 'ab'], lambda r: 'x', engine, lambda r: None, lambda r: None, lambda r: None, clock=lambda: engine.now,
                     sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None, mark=lambda text, **more: marks.append(text))
        p2p_race.settle()
        self.assertEqual(marks.count('paused by the engine'), 1)

    def test_a_pack_with_far_more_people_goes_first_and_a_weak_one_does_not(self):
        singles = [{'torrent_hash': 'a' * 40, 'live': (4, 9)}, {'torrent_hash': 'c' * 40, 'live': (13, 1)}]
        packed = [{'torrent_hash': 'b' * 40, 'live': (27, 94)}, {'torrent_hash': 'd' * 40, 'live': (188, 3)}]
        self.assertIs(p2p_race.strong_pack(singles, packed), packed[1])
        self.assertIsNone(p2p_race.strong_pack(singles, []))
        packed[1]['live'] = (25, 3)
        packed[0]['live'] = (9, 3)
        self.assertIsNone(p2p_race.strong_pack(singles, packed))
        self.assertIs(p2p_race.strong_pack([], [{'live': (10, 0)}]).get('live')[0], 10)

    def test_a_pack_name_must_fit_the_season_and_episode(self):
        yes = ['Show.S01.1080p', 'Show Season 1 Complete', 'Show Seasons 1-5', 'Show S01-S03 x265', 'Show Complete Series', 'Show.S01E02.1080p', 'Show S01E01-E06']
        no = ['Show.S02.1080p', 'Show Season 3', 'Show Seasons 4-6', 'Show.S01E03.1080p', 'Show.S02E02', 'Show 1080p']
        self.assertEqual([p2p_race.pack_fits(n, 1, 2) for n in yes + no], [True] * len(yes) + [False] * len(no))

    def test_every_pack_is_remembered(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            for letter in 'abc':
                p2p_race.remember_pack(folder, row(letter))
            self.assertEqual(p2p_race.packs(folder), {x * 40 for x in 'abc'})

    def test_quiet_and_halted_are_remembered(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            p2p_race.remember_quiet(folder, row('a'), now=1000)
            self.assertEqual((p2p_race.quiet(folder, now=2000), p2p_race.quiet(folder, now=1000 + p2p_race.QUIET_FOR + 1)), ({'a' * 40}, set()))
            p2p_race.set_halted(folder, 'a' * 40, True)
            self.assertEqual(p2p_race.halted(folder), {'a' * 40})
            p2p_race.set_halted(folder, 'a' * 40, False)
            self.assertEqual(p2p_race.halted(folder), set())

    def test_a_paused_one_is_woken_again_and_again_the_card_hears_the_people_and_silent_ones_are_named(self):
        engine = Engine({'a': never, 'b': never})
        engine.torrents = lambda: [{'id': 'a' * 40, 'rate': 0, 'progress': 0.0, 'code': 8, 'seeders': 3, 'peers': 4}]
        resumed, silent, seen = [], [], []
        p2p_race.run([row(x) for x in 'ab'], lambda r: 'x', engine, lambda r: None, lambda r: None, lambda r: None, clock=lambda: engine.now,
                     sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None, resume=lambda r: resumed.append(r['torrent_hash'][0]),
                     silent_one=lambda r: silent.append(r['torrent_hash'][0]), seen=lambda people, waited: seen.append((people, waited)))
        p2p_race.settle()
        self.assertEqual((set(resumed), len(resumed), sorted(silent), seen[0], seen[-1][1]),
                         ({'a'}, 1 + (p2p_race.TAKE_BEST - 1) // p2p_race.RESUME_EVERY, ['a', 'b'], (7, 1), p2p_race.TAKE_BEST))

    def test_nothing_without_details_can_win(self):
        engine = Engine({'a': at(900_000), 'b': at(900_000)})
        removed = []
        winner = p2p_race.run([row(x) for x in 'ab'], lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(1), lambda r: None, clock=lambda: engine.now,
                              sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None)[0]
        self.assertEqual((winner, len(removed), engine.now), (None, 2, p2p_race.TAKE_BEST))

    def test_five_start_side_by_side_and_a_sixth_beside_them_when_all_are_slow(self):
        rows = [row(x) for x in 'abcdefgh']
        (winner, _t, _s), engine, _o, removed, _p = race({x: at(30_000) for x in 'abcdefgh'}, rows, need={x: 20 * MB for x in 'abcdefgh'})
        self.assertEqual((len(engine.added), engine.now, len(removed)), (6, p2p_race.TAKE_BEST, 5))
        self.assertIsNotNone(winner)

    def test_a_pack_is_taken_out_remembered_and_replaced(self):
        rows = [row(x) for x in 'abcdefg']
        rates = {x: never for x in 'abcdefg'}
        rates['f'] = at(900_000)
        (winner, tried, _s), engine, _o, removed, packed = race(rates, rows, videos={'b': 793})
        self.assertEqual((winner['torrent_hash'][0], packed, 'b' in removed, len(engine.added)), ('f', ['b'], True, 6))

    def test_nothing_loading_removes_the_group_and_takes_the_next(self):
        rows = [row(x) for x in 'abcdefgh']
        rates = {x: never for x in 'abcdefgh'}
        rates['h'] = at(900_000)
        (winner, tried, _s), engine, _o, removed, _p = race(rates, rows)
        self.assertEqual((winner['torrent_hash'][0], sorted(r['torrent_hash'][0] for r in tried)), ('h', list('abcdef')))

    def test_back_removes_every_one_added(self):
        removed = []
        engine = Engine({})
        with self.assertRaises(source_contract.Outcome) as caught:
            p2p_race.run([row(x) for x in 'abc'], lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(r['torrent_hash'][0]), lambda r: None,
                         cancel=lambda: engine.now >= 3, clock=lambda: engine.now, sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None)
        self.assertEqual((caught.exception.kind, sorted(removed)), (source_contract.CANCELED, ['a', 'b', 'c']))

    def test_an_engine_that_stops_answering_leaves_nothing_behind(self):
        (winner, tried, _s), _e, _o, removed, _p = race({'a': never, 'b': never, 'c': never}, silent=True)
        self.assertEqual((winner, tried, sorted(removed)), (None, [], ['a', 'b', 'c']))

    def test_an_add_that_never_returns_does_not_delay_the_winner(self):
        class Forever:
            def is_alive(self):
                return True

            def join(self, timeout=None):
                time.sleep(timeout or 0)
        engine = Engine({'a': lambda t: 500_000, 'b': never, 'c': never})
        engine.hanging = Forever()
        removed, began = [], time.monotonic()
        winner = p2p_race.run([row(x) for x in 'abc'], lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(r['torrent_hash'][0]),
                              lambda r: {'videos': 1, 'size': 1000 * MB, 'need': 0, 'head': 0}, clock=lambda: engine.now, sleep=lambda s: setattr(engine, 'now', engine.now + s))[0]
        self.assertLess(time.monotonic() - began, 1.0)
        p2p_race.settle()
        self.assertEqual((winner['torrent_hash'][0], sorted(removed)), ('a', ['b', 'c']))

    def test_a_vpn_that_is_gone_before_the_next_group_adds_nothing_more(self):
        looks = iter([True, False, False])
        (winner, tried, safe), engine, _o, removed, _p = race({x: never for x in 'abcdefgh'}, [row(x) for x in 'abcdefgh'], confirmed=lambda: next(looks))
        self.assertEqual((winner, safe, len(engine.added), sorted(removed)), (None, False, 5, list('abcde')))

    def test_the_heartbeat_is_written_every_second(self):
        beats = []
        (_w, _t, _s), engine, *_ = race({'a': never, 'b': at(500_000, 4), 'c': never}, beat=lambda: beats.append(1))
        self.assertEqual(len(beats), engine.now)


def climbing(top, seconds, begins=0):
    return lambda now: top * min(1.0, max(0, now - begins) / seconds)


class Pack(unittest.TestCase):
    def go(self, rates, need, sizes, letters='pab', **more):
        rows = [row(x) for x in letters]
        return race(rates, rows, need=need, head=dict(need), sizes=sizes, videos={'p': 22}, strong=rows[0], **more)

    def test_a_pack_with_small_pieces_and_speed_wins_and_only_its_one_file_loads(self):
        (winner, _t, _s), engine, _o, removed, packed = self.go({'p': at(1_500_000), 'a': at(60_000), 'b': never}, {'p': 4 * MB, 'a': 4 * MB, 'b': 4 * MB}, {x: 450 * MB for x in 'pab'})
        self.assertEqual((winner['torrent_hash'][0], engine.parts, sorted(removed), packed), ('p', ['p'], ['a', 'b'], []))

    def test_a_single_file_with_small_pieces_beats_the_pack(self):
        (winner, _t, _s), engine, _o, removed, _p = self.go({'p': climbing(600_000, 20), 'a': at(400_000), 'b': never}, {'p': 17 * MB, 'a': 2 * MB, 'b': 4 * MB}, {x: 450 * MB for x in 'pab'}, seconds=2700)
        self.assertEqual((winner['torrent_hash'][0], sorted(removed)), ('a', ['b', 'p']))
        self.assertLessEqual(engine.now, 3)

    def test_the_pack_alone_races_too(self):
        (winner, _t, _s), engine, _o, removed, _p = self.go({'p': climbing(600_000, 20)}, {'p': 17 * MB}, {'p': 450 * MB}, letters='p')
        self.assertEqual((winner['torrent_hash'][0], engine.added, engine.parts, removed), ('p', ['p'], ['p'], []))

    def test_a_pack_whose_details_never_come_holds_nobody_up_for_long(self):
        rows = [row(x) for x in 'pab']
        engine = Engine({'p': never, 'a': at(300_000), 'b': never})
        engine.total = {x: 0.0 for x in 'pab'}

        def sleep(seconds):
            engine.now += seconds
            engine.total['a'] += 300_000
        removed = []
        winner = p2p_race.run(rows, lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(r['torrent_hash'][0]),
                              lambda r: None if r is rows[0] else {'videos': 1, 'size': 1000 * MB, 'need': 6 * MB, 'head': 6 * MB}, clock=lambda: engine.now, sleep=sleep,
                              pause=lambda s: None, strong=rows[0])[0]
        p2p_race.settle()
        self.assertEqual((winner['torrent_hash'][0], sorted(removed)), ('a', ['b', 'p']))
        self.assertLessEqual(engine.now, p2p_race.PACK_FAIR + 4)

    def test_a_slow_first_second_does_not_lose_it_the_race(self):
        # at 8 s the single one needs about 12 s more, the pack more; at 12 s the pack is far ahead
        (winner, _t, _s), engine, *_ = self.go({'p': climbing(4_000_000, 10, 3), 'a': at(1_000_000), 'b': never}, {'p': 16 * MB, 'a': 20 * MB, 'b': 4 * MB}, {x: 450 * MB for x in 'pab'})
        self.assertEqual(winner['torrent_hash'][0], 'p')

    def test_a_version_slower_than_it_plays_does_not_win_while_another_may(self):
        # both start in time; 'a' is 4 GB for 45 min (1.6 MB/s) and gets a third of that
        (winner, _t, _s), engine, *_ = self.go({'p': at(400_000), 'a': at(500_000), 'b': never}, {'p': 4 * MB, 'a': 1 * MB, 'b': 4 * MB}, {'p': 450 * MB, 'a': 4000 * MB, 'b': 450 * MB}, seconds=2700)
        self.assertEqual(winner['torrent_hash'][0], 'p')

    def test_when_the_film_opens_from_its_first_pieces_nobody_waits_25_seconds(self):
        # nothing here is fast enough to keep playing, and the pack's speed climbs slowly: the film still starts soon, and builds while it plays
        rates, need, sizes = {'p': climbing(200_000, 20), 'a': at(300_000), 'b': never}, {'p': 4 * MB, 'a': 6 * MB, 'b': 4 * MB}, {x: 4000 * MB for x in 'pab'}
        (winner, _t, _s), engine, *_ = self.go(rates, need, sizes, seconds=2700, first_pieces=True)
        self.assertIsNotNone(winner)
        self.assertLessEqual(engine.now, p2p_race.START_NOW + 1)
        _r, slow, *_ = self.go(rates, need, sizes, seconds=2700)
        self.assertGreaterEqual(slow.now, p2p_race.TAKE_BEST)

    def test_one_version_loading_well_is_gone_on_with_and_the_rest_are_left(self):
        # Sir's round 4: 24 s in the race, a version at 400 kB/s with 21 s to go, the others without details
        rates, need, sizes = {'p': never, 'a': at(400 * 1024), 'b': never}, {'p': 4 * MB, 'a': 9 * MB, 'b': 4 * MB}, {x: 900 * MB for x in 'pab'}
        (winner, _t, _s), engine, *_ = self.go(rates, need, sizes, seconds=2700, first_pieces=True)
        self.assertEqual(winner['torrent_hash'][0], 'a')
        self.assertLessEqual(engine.now, p2p_race.SOLO + 2)      # a pack that shows nothing has had its time alone first

    def test_a_version_too_slow_for_its_own_film_does_not_count_as_loading_well(self):
        # Sir's round 7: 200 kB/s for a film that needs 399 was taken; the small one that needs 190 kB/s at 170 is nearer to keeping up
        rates, need = {'p': never, 'a': at(200 * 1024), 'b': at(170 * 1024)}, {'p': 4 * MB, 'a': 8 * MB, 'b': 8 * MB}
        sizes = {'p': 900 * MB, 'a': 1050 * MB, 'b': 500 * MB}
        (winner, _t, _s), engine, *_ = self.go(rates, need, sizes, seconds=2700, first_pieces=True)
        self.assertEqual(winner['torrent_hash'][0], 'b')
        self.assertGreaterEqual(engine.now, p2p_race.START_NOW)

    def test_the_strong_pack_is_added_first_and_alone_and_the_others_join_after_a_while(self):
        (winner, _t, _s), engine, order, _r, _p = self.go({'p': never, 'a': at(900_000), 'b': never}, {'p': 4 * MB, 'a': 4 * MB, 'b': 4 * MB}, {x: 450 * MB for x in 'pab'},
                                                         letters='abp' if False else 'pab', seconds=2700, first_pieces=True)
        self.assertEqual([(letter, added) for _k, letter, added in order[:2]], [('p', 0), ('a', 1)])
        self.assertEqual(winner['torrent_hash'][0], 'a')
        self.assertTrue(p2p_race.SOLO <= engine.now <= p2p_race.SOLO + 6, engine.now)

    def test_a_pack_loading_well_is_never_joined(self):
        (winner, _t, _s), engine, _o, _r, _p = self.go({'p': at(500_000), 'a': at(900_000), 'b': never}, {'p': 8 * MB, 'a': 4 * MB, 'b': 4 * MB}, {x: 450 * MB for x in 'pab'},
                                                      seconds=2700, first_pieces=True, people={'p': 70})
        self.assertEqual((winner['torrent_hash'][0], engine.added), ('p', ['p']))

    def round(self, pack, weak, sizes, need, people):
        (winner, _t, _s), engine, *_ = self.go({'p': pack, 'a': weak, 'b': never}, need, sizes, seconds=2700, first_pieces=True, people=people)
        return winner['torrent_hash'][0], engine.now

    def test_round_7_again_the_weak_version_does_not_win(self):
        # Sir's round 7: the pack 31 then 2 people at 5 to 32 kB/s beside others; the version taken needed 399 kB/s and had 3 to 124
        weak = lambda now: 1024 * (3 if now < 10 else 21 if now < 15 else 33 if now < 20 else 78 if now < 26 else 124)
        winner, took = self.round(lambda now: 1024 * (0 if now < 10 else 5 if now < 15 else 10 if now < 20 else 32), weak, {'p': 473 * MB, 'a': 1050 * MB, 'b': 900 * MB},
                                  {'p': 4 * MB, 'a': 8 * MB, 'b': 4 * MB}, {'p': lambda now: 31 if now < 20 else 2, 'a': 6})
        self.assertEqual(winner, 'p')
        self.assertLessEqual(took, p2p_race.TAKE_BEST + 1)

    def test_round_8_again_the_weak_version_does_not_win(self):
        # round 8: the pack 31 people and nothing; the version taken had 99 kB/s and needed 122
        winner, _took = self.round(never, at(99 * 1024), {'p': 473 * MB, 'a': 330 * MB, 'b': 900 * MB}, {'p': 4 * MB, 'a': 4 * MB, 'b': 4 * MB}, {'p': 31, 'a': 5})
        self.assertEqual(winner, 'p')

    def test_a_version_on_the_disk_already_is_not_made_to_wait_for_the_pack(self):
        rates, sizes = {'p': never, 'a': never, 'b': never}, {x: 450 * MB for x in 'pab'}
        (winner, _t, _s), engine, _o, _r, _p = self.go(rates, {x: 4 * MB for x in 'pab'}, sizes, seconds=2700, first_pieces=True, had={'a': 100 * MB},
                                                      there=lambda detail: detail['need'] if detail.get('episode') is False and detail['videos'] == 1 else 0)
        self.assertEqual(engine.added[:3], ['p', 'a', 'b'])
        self.assertEqual(winner['torrent_hash'][0], 'a')

    def test_a_pack_without_the_episode_is_taken_out_and_no_file_chosen_is_not_ready(self):
        rows, removed, engine = [row(x) for x in 'pab'], [], Engine({'p': never, 'a': never, 'b': never})
        engine.torrents = lambda: [{'id': h * 40, 'rate': 0, 'progress': 100.0, 'size': 0} for h in 'ab']
        winner, tried, _s = p2p_race.run(rows, lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(r['torrent_hash'][0]),
                                         lambda r: {'videos': 9, 'missing': True} if r is rows[0] else {'videos': 1, 'size': 9 * MB, 'need': MB, 'head': MB}, clock=lambda: engine.now,
                                         sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None, strong=rows[0])
        p2p_race.settle()
        self.assertEqual((winner, len(tried), sorted(removed)), (None, 3, ['a', 'b', 'p']))

    def test_cancel_in_the_race_removes_the_pack_too(self):
        rows, removed, engine = [row(x) for x in 'pab'], [], Engine({})
        with self.assertRaises(source_contract.Outcome):
            p2p_race.run(rows, lambda r: r['torrent_hash'][0], engine, lambda r: None, lambda r: removed.append(r['torrent_hash'][0]), lambda r: None, cancel=lambda: engine.now >= 2,
                         clock=lambda: engine.now, sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None, strong=rows[0])
        p2p_race.settle()
        self.assertEqual(sorted(removed), ['a', 'b', 'p'])

    def test_the_real_try_of_2026_12_26(self):
        # The pack: 192 senders, 4 pieces of 4.2 MB before the start, 0 to 592 kB/s in 20 s, details 2.5 s after the engine had it. Then it went alone through player.play: the pick was
        # answered at 6.7 s, the engine had it at 16.7 s. The single files (155 and 181 listed, about 0.45 GB) were never compared; the speeds here are guesses for them.
        piece = 4_194_304
        pack = climbing(592 * 1024, 20, 2.5)
        for single, first in ((at(50_000, 4), 'p'), (at(350_000, 4), 'a')):
            (winner, _t, _s), engine, _o, removed, _p = self.go({'p': pack, 'a': single, 'b': never}, {'p': 4 * piece, 'a': 4 * 1024 * 1024, 'b': 4 * MB}, {'p': 300 * MB, 'a': 450 * MB, 'b': 450 * MB}, seconds=1320)
            self.assertEqual((winner['torrent_hash'][0], len(removed)), (first, 2))
            self.assertLess(engine.now, 16.7 - 6.7 + 25)
        # what the pack needs until its picture, from the pick: the engine has it at 7 s instead of 16.7 s
        loaded, second = 0.0, 0
        while loaded < 4 * piece:
            second += 1
            loaded += pack(second)
        self.assertGreater(second, 30)      # so 41 s was too soon, and 4 pieces are the bigger loss


class Narrowed(unittest.TestCase):
    """A version listed under one episode's name that turns out to hold the season (PC 2026-12-26: five of them, one with 187 senders, were thrown out of a race)."""
    RATES = {'a': at(2 * MB), 'b': at(100 * 1024), 'c': never}

    def test_our_own_pack_stays_with_only_the_episode(self):
        result, engine, _order, _removed, packed = race(self.RATES, videos={'a': 13}, episode='a', own=lambda r: True, late=True)
        self.assertEqual(result[0]['torrent_hash'][0], 'a')
        self.assertEqual(engine.narrowed, ['a'])
        self.assertEqual(packed, [])

    def test_one_known_from_before_is_added_with_only_the_episode(self):
        _result, engine, _order, _removed, _packed = race(self.RATES, videos={'a': 13}, episode='a', own=lambda r: True)
        self.assertEqual(engine.parts, ['a'])      # the stand-in's details are there before the add, as a .torrent from an earlier try is
        self.assertFalse(hasattr(engine, 'narrowed'))

    def test_a_persons_own_download_is_never_unselected(self):
        result, engine, _order, removed, packed = race(self.RATES, videos={'a': 13}, episode='a', own=lambda r: False)
        self.assertNotEqual(result[0]['torrent_hash'][0], 'a')
        self.assertFalse(hasattr(engine, 'narrowed'))
        self.assertEqual(packed, ['a'])
        self.assertIn('a', removed)

    def test_a_pack_the_engine_would_not_narrow_is_taken_out(self):
        result, engine, _order, removed, _packed = race(self.RATES, videos={'a': 13}, episode='a', own=lambda r: True, refuses=True, late=True)
        self.assertNotEqual(result[0]['torrent_hash'][0], 'a')
        self.assertIn('a', removed)

    def test_the_engine_is_asked_to_unselect_and_then_choose(self):
        import peer_download
        asked = []
        engine = peer_download.Engine('http://engine', get=lambda url, timeout: asked.append(url), spawn=lambda work: work())
        engine.only_wanted('abc', [])
        self.assertEqual(asked, ['http://engine/torrents/undownloadall/abc', 'http://engine/torrents/downloadfile/abc'])


class Pieces(unittest.TestCase):
    def test_what_the_engine_waits_for_and_how_many_videos_there_are(self):
        import hashlib
        import tempfile
        import p2p_files

        def code(v):
            if isinstance(v, int):
                return b'i%de' % v
            if isinstance(v, bytes):
                return b'%d:%s' % (len(v), v)
            if isinstance(v, list):
                return b'l' + b''.join(code(x) for x in v) + b'e'
            return b'd' + b''.join(code(k) + code(v[k]) for k in sorted(v)) + b'e'
        with tempfile.TemporaryDirectory() as folder:
            for piece, files, want in ((8 * MB, [(1231 * MB, b'e.mkv')], (1, 3 * 8 * MB)),
                                       (512 * 1024, [(600 * MB, b'e.mkv')], (1, 5 * 512 * 1024)),
                                       (8 * MB, [(400 * MB, b'e1.mkv'), (400 * MB, b'e2.mkv'), (1 * MB, b'sample.mkv')], (2, 4 * 8 * MB))):
                info = {b'name': b'x', b'piece length': piece, b'files': [{b'length': n, b'path': [p]} for n, p in files]}
                ident = hashlib.sha1(code(info)).hexdigest()
                (Path(folder) / (ident + '.torrent')).write_bytes(code({b'info': info}))
                got = p2p_files.details(folder, ident)
                self.assertEqual((got['videos'], got['need']), want)
            self.assertIsNone(p2p_files.details(folder, 'f' * 40))
            # for a pack the numbers are the wanted file's, and a pack without it says so
            info = {b'name': b'x', b'piece length': 4 * MB, b'files': [{b'length': 700 * MB, b'path': [b's', b'e1.mkv']}, {b'length': 401 * MB, b'path': [b's', b'e2.mkv']}]}
            ident = hashlib.sha1(code(info)).hexdigest()
            (Path(folder) / (ident + '.torrent')).write_bytes(code({b'info': info}))
            got = p2p_files.details(folder, ident, pick=lambda paths: paths.index('s/e2.mkv'))
            self.assertEqual((got['size'], got['videos'], got['head']), (401 * MB, 2, 2 * 4 * MB))
            self.assertEqual(p2p_files.details(folder, ident, pick=lambda paths: -1), {'videos': 2, 'missing': True})


class Present(unittest.TestCase):
    """Only data that is really on the disk counts."""
    PIECE = 512 * 1024

    def film(self, folder, body):
        Path(folder, 'Film').mkdir(exist_ok=True)
        Path(folder, 'Film', 'film.mkv').write_bytes(body)

    def detail(self, ends=0):
        return {'path': 'Film/film.mkv', 'size': 8 * self.PIECE, 'at': 0, 'piece': self.PIECE, 'head': 2 * self.PIECE, 'need': (2 + ends) * self.PIECE}

    def test_no_file_zeros_and_a_short_file_count_for_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            there = p2p_files.Present(folder)
            self.assertEqual(there(self.detail()), 0)
            self.film(folder, bytes(8 * self.PIECE))
            self.assertEqual(there(self.detail()), 0)
            self.film(folder, b'x' * self.PIECE)
            self.assertEqual(there(self.detail()), self.PIECE)
            self.film(folder, b'x' * (2 * self.PIECE))
            self.assertEqual(there(self.detail()), 2 * self.PIECE)

    def test_the_end_is_asked_for_when_the_engine_waits_for_it(self):
        with tempfile.TemporaryDirectory() as folder:
            self.film(folder, b'x' * (2 * self.PIECE) + bytes(6 * self.PIECE))
            self.assertLess(p2p_files.Present(folder)(self.detail(ends=1)), 3 * self.PIECE)
            self.film(folder, b'x' * (2 * self.PIECE) + bytes(5 * self.PIECE) + b'x' * self.PIECE)
            self.assertEqual(p2p_files.Present(folder)(self.detail(ends=1)), 3 * self.PIECE)

    def race(self, there):
        rows = [row('a'), row('b', name='Show.S01E02.other')]
        engine = Engine({'a': lambda now: 0, 'b': lambda now: 0})
        engine.total = {'a': 1000 * 1024 * 1024}      # the engine says 100 % of the first
        detail = {'videos': 1, 'size': 1000 * 1024 * 1024, 'need': 4 << 20, 'head': 3 << 20, 'at': 0, 'piece': 1 << 20, 'path': 'x'}
        return p2p_race.run(rows, lambda c: c['torrent_hash'][0], engine, lambda c: None, lambda c: None, lambda c: detail, clock=lambda: engine.now,
                            sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None, there=there)

    def test_a_version_the_engine_wrongly_shows_as_loaded_does_not_win(self):
        self.assertIsNone(self.race(lambda detail: 0)[0])
        self.assertEqual(self.race(lambda detail: detail['need'])[0]['torrent_hash'][0], 'a')


class SetAside(unittest.TestCase):
    """A version that lost is stopped at once and removed later, one at a time."""
    def make(self, taken=()):
        self.done = []
        return p2p_race.Aside(lambda r: self.done.append(('stop', r['torrent_hash'][0])), lambda r: self.done.append(('remove', r['torrent_hash'][0])),
                              taken=lambda r: r['torrent_hash'][0] in taken, sleep=lambda s: self.done.append(('wait', s)))

    def test_nothing_is_removed_until_asked_and_then_one_at_a_time(self):
        aside = self.make()
        aside.put(row('a'))
        aside.put(row('b'))
        self.assertEqual(self.done, [('stop', 'a'), ('stop', 'b')])
        del self.done[:]
        aside.clear()
        self.assertEqual(self.done, [('remove', 'a'), ('wait', p2p_race.BETWEEN), ('remove', 'b'), ('wait', p2p_race.BETWEEN)])

    def test_one_wanted_again_or_taken_by_a_newer_try_stays(self):
        aside = self.make(taken='b')
        for letter in 'abc':
            aside.put(row(letter))
        self.assertTrue(aside.take_back(row('a')))
        self.assertFalse(aside.take_back(row('a')))
        aside.clear()
        self.assertEqual([x for x in self.done if x[0] == 'remove'], [('remove', 'c')])

    def test_the_race_removes_nothing_while_it_runs(self):
        aside = self.make()
        rows = [row('a'), row('b', name='Show.S01E02.other')]
        engine = Engine({'a': lambda now: 4 << 20, 'b': lambda now: 0})
        engine.total = {'a': 1000 * 1024 * 1024}
        detail = {'videos': 1, 'size': 1000 * 1024 * 1024, 'need': 4 << 20, 'head': 3 << 20}
        winner = p2p_race.run(rows, lambda c: c['torrent_hash'][0], engine, lambda c: None, aside.put, lambda c: detail, clock=lambda: engine.now,
                              sleep=lambda s: setattr(engine, 'now', engine.now + s), pause=lambda s: None)[0]
        p2p_race.settle()
        self.assertEqual(winner['torrent_hash'][0], 'a')
        self.assertEqual(self.done, [('stop', 'b')])


if __name__ == '__main__':
    unittest.main()

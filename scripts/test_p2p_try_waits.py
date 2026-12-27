"""How long a version is waited for, and what the card says about it (PC, 2026-12-25). No Kodi, made-up numbers."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import p2p_page  # noqa: E402
import p2p_rules  # noqa: E402
import p2p_view  # noqa: E402
import engine_progress  # noqa: E402
import peer_card  # noqa: E402
import source_contract  # noqa: E402
import source_health  # noqa: E402


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, key):
        return self.values.get(key, '')


class Waits(unittest.TestCase):
    def patience(self, spare=True):
        home, now = Home(), [0]
        return home, now, p2p_rules.Patience(home, 90, lambda: now[0], spare=spare)

    def test_a_buffer_that_fell_and_climbs_again_is_not_a_stall(self):
        home, now, wait = self.patience()
        for at, pct in ((0, 0), (10, 75), (11, 52), (22, 53), (33, 55), (44, 56)):
            now[0] = at
            home.values['IOSTorrent.Pct'] = str(pct)
            self.assertGreater(wait(), at, 'dropped at %d s with %d %%' % (at, pct))

    def test_a_buffer_that_stops_is_still_dropped(self):
        home, now, wait = self.patience()
        home.values['IOSTorrent.Pct'] = '57'
        wait()
        now[0] = p2p_rules.STALL_WAIT
        self.assertEqual(wait(), 0.001)

    def test_a_version_with_no_seed_and_no_data_goes_after_22_seconds_when_another_waits(self):
        home, now, wait = self.patience()
        wait()
        now[0] = 21
        self.assertGreater(wait(), 21)
        now[0] = 22
        self.assertEqual(wait(), 0.001)


# The second film of 2026-12-25 as the engine reported it: (seconds into the try, buffer %). Numbers only.
SECOND_FILM_TRY_1 = [(11, 0), (19, 1), (21, 2), (24, 3), (26, 4), (29, 5), (30, 6), (31, 7), (33, 8), (36, 9), (38, 11), (39, 14), (41, 15), (44, 21), (45, 22), (49, 23), (50, 25), (51, 27),
                     (52, 31), (53, 32), (54, 50), (55, 54), (56, 60), (57, 65), (58, 69), (59, 73), (60, 75), (61, 52), (62, 53), (66, 54), (69, 55), (73, 56), (78, 57)]


SECOND_FILM_ROUND_2_TRY_1 = [(11, 0), (16, 1), (19, 3), (22, 4), (24, 5), (25, 6), (29, 19), (30, 7), (31, 9), (32, 11), (33, 13), (34, 15), (35, 23), (38, 24), (39, 25), (41, 26), (44, 27),
                             (45, 29), (46, 30), (49, 33), (50, 36), (65, 40), (76, 41), (80, 46), (87, 49), (88, 50), (89, 51), (90, 53), (92, 56), (93, 58), (94, 64), (95, 85), (101, 96), (110, 98), (117, 75)]
# Nearly a minute at almost nothing, then fast: full at 108 s, when the four minutes for all versions were over.
SECOND_FILM_ROUND_2_TRY_2 = [(7, 0), (20, 1), (33, 2), (47, 3), (53, 4), (61, 5), (68, 6), (72, 7), (75, 8), (77, 9), (79, 11), (81, 12), (82, 13), (83, 15), (85, 16), (87, 20), (88, 21), (89, 24), (90, 25), (91, 30),
                             (92, 33), (93, 35), (94, 37), (95, 43), (96, 46), (97, 48), (98, 53), (99, 55), (100, 59), (101, 63), (102, 66), (103, 67), (104, 72), (105, 74), (106, 76), (107, 94), (108, 100)]


class Replay(unittest.TestCase):
    def ended(self, readings, until, full=90, ceiling=240):
        """The second at which the try is left, or None while it still has its turn at `until`."""
        home, now = Home(), [0]
        wait = p2p_rules.Patience(home, full, lambda: now[0], spare=True, ceiling=ceiling, files_open=lambda: False)
        pct = 0
        for second in range(until + 1):
            now[0] = second
            pct = dict(readings).get(second, pct)
            home.values['IOSTorrent.Pct'] = str(pct)
            if wait() <= second:
                return second
        return None

    def test_the_try_that_was_still_loading_at_81_seconds_keeps_its_turn(self):
        self.assertIsNone(self.ended(SECOND_FILM_TRY_1, 95))

    def test_a_buffer_that_fills_as_the_total_time_ends_still_gets_to_the_player(self):
        home, now = Home(), [0]
        with patch.object(p2p_rules.os, 'name', 'nt'):
            wait = p2p_rules.Patience(home, 20, lambda: now[0], ceiling=20, files_open=lambda: False)
            wait()
            now[0] = 19
            home.values['IOSTorrent.Pct'] = '100'
            self.assertGreaterEqual(wait(), 19 + p2p_rules.HANDOFF_WAIT)

    def test_the_try_that_trickled_then_filled_as_the_total_time_ran_out_reaches_the_player(self):
        with patch.object(p2p_rules.os, 'name', 'nt'):
            self.assertIsNone(self.ended(SECOND_FILM_ROUND_2_TRY_2, 108 + p2p_rules.HANDOFF_WAIT - 1, full=60, ceiling=100))

    def test_the_second_round_of_the_first_try_keeps_its_turn_while_it_loads(self):
        self.assertIsNone(self.ended(SECOND_FILM_ROUND_2_TRY_1, 117))

    def test_a_stalled_try_still_ends_after_20_seconds_however_late(self):
        self.assertEqual(self.ended([(5, 40)], 120, full=60, ceiling=10), 5 + p2p_rules.STALL_WAIT)

    def test_a_second_damaged_piece_ends_the_try_only_when_another_version_waits(self):
        for spare, gone in ((True, True), (False, False)):
            home, now, count = Home(), [0], [1]
            home.values['IOSTorrent.Pct'] = '62'
            wait = p2p_rules.Patience(home, 90, lambda: now[0], spare=spare, damaged=lambda: count[0], files_open=lambda: False)
            self.assertGreater(wait(), 0)
            now[0], count[0] = 3, 2
            self.assertEqual(wait() == 0.001, gone)
            if gone:
                self.assertIn('2 damaged pieces', wait.reason())

    def lone(self, readings, wakes_at, until=140):
        home, now = Home(), [0]
        home.values['IOSTorrent.Pct'] = '0'
        wait = p2p_rules.Patience(home, 90, lambda: now[0], spare=True, files_open=lambda: False,
                                  senders=lambda: (1, 27.0, int(home.values['IOSTorrent.Pct'])) if wakes_at is None or now[0] < wakes_at else (4, 860.0, int(home.values['IOSTorrent.Pct'])))
        table = dict(readings)
        for second in range(until):
            now[0] = second
            if second in table:
                home.values['IOSTorrent.Pct'] = str(table[second])
            if second >= wait():
                return second, wait.deferred
        return None, wait.deferred

    def test_both_runs_of_the_version_that_woke_up_at_about_70_seconds_stay(self):
        with patch.object(p2p_rules.os, 'name', 'nt'):
            self.assertEqual(self.lone(SECOND_FILM_ROUND_2_TRY_2, 75, 109), (None, False))
            tonight = [(s, s // 11) for s in range(11, 70, 11)] + [(78, 10), (86, 37), (92, 59), (97, 80), (100, 100)]
            self.assertEqual(self.lone(tonight, 72, 101), (None, False))

    def test_one_slow_sender_that_never_wakes_up_goes_back_after_100_seconds(self):
        crawl = [(s, s // 12) for s in range(12, 140, 12)]
        self.assertEqual(self.lone(crawl, None), (p2p_rules.LONE_WAIT, True))

    def engine(self, lines, recent=False, until=140, first=8, connected=None):
        """lines(second) -> (seeds, kB/s, pct) as the engine's line says from `first` on; the card's percentage follows it."""
        home, now = Home(), [0]
        home.values['IOSTorrent.Pct'] = '0'
        wait = p2p_rules.Patience(home, 60, lambda: now[0], spare=True, files_open=lambda: False, recent=recent,
                                  senders=lambda: lines(now[0]) if now[0] >= first else None)
        for second in range(until):
            now[0] = second
            if second == connected:
                home.values.update({'IOSTorrent.Owner': '1', 'IOSTorrent.Connected': '1'})
            if second >= first:
                home.values['IOSTorrent.Pct'] = str(lines(second)[2])
            if second >= wait():
                return second
        return None

    def test_data_left_from_an_earlier_play_is_not_progress_and_a_version_that_played_keeps_100_seconds(self):
        left_over = lambda second: (0, 0.0, 66)
        with patch.object(p2p_rules.os, 'name', 'nt'):
            self.assertEqual(self.engine(left_over, recent=True), p2p_rules.LONE_WAIT)
            self.assertEqual(self.engine(left_over), p2p_rules.NO_CONNECT_WAIT)      # without that history it is an empty try like any other

    def test_the_stall_rule_starts_once_the_buffer_rose_in_this_try(self):
        rose = lambda second: (2, 500.0, 66) if second < 30 else (2, 500.0 if second < 31 else 10.0, 70)      # hardly anything after the rise
        coming = lambda second: (2, 500.0, 66) if second < 30 else (2, 500.0, 70)      # the figure stands but data keeps coming: a big piece on its way
        with patch.object(p2p_rules.os, 'name', 'nt'):
            self.assertEqual(self.engine(rose), 30 + p2p_rules.STALL_WAIT)
            self.assertEqual(self.engine(coming), 30 + p2p_rules.STALL_CAP)

    def test_a_seed_sending_under_one_percent_keeps_its_turn_until_the_100_second_rule(self):
        trickle = lambda second: (1, 15.0, 0) if second >= 21 else (0, 0.0, 0)
        with patch.object(p2p_rules.os, 'name', 'nt'):
            self.assertEqual(self.engine(trickle, connected=13), p2p_rules.LONE_WAIT)

    def test_the_tries_that_never_had_a_seed_end_at_22_seconds(self):
        self.assertEqual(self.ended([], 60), 22)


class Card(unittest.TestCase):
    def card(self, engine):
        shown = {}
        card = peer_card.Card(shown.__setitem__, lambda key: shown.pop(key, None))
        card.open(3, 3)
        card.start_try(1, {'quality': '1080p'})
        card.s['engine'] = engine
        card._publish()
        return card, shown

    def test_the_card_counts_the_people_who_have_the_file(self):
        _, shown = self.card({'pct': 0, 'peers': (15, 29), 'seeds': (0, 13), 'speed': 0, 'connected': 15})
        self.assertEqual(shown['IOSTorrent.Tile.1.Value'], '0 of 13')
        self.assertNotIn('29', ' '.join(v for k, v in shown.items() if k.endswith('.Sub')))

    def test_people_who_answered_but_sent_nothing_are_not_called_no_answer(self):
        card, _ = self.card({'pct': 0, 'peers': (15, 29), 'seeds': (0, 13), 'speed': 0, 'connected': 15})
        card.end_try('nopeers', 30)
        self.assertEqual(card.s['history'][-1]['code'], 'silent')


class Page(unittest.TestCase):
    def view(self, engine):
        found = {'state': 'on', 'home': '1', 'now': '2', 'checks': [], 'vpn': True}
        return p2p_view.view('', True, found, engine=engine)

    def test_a_good_vpn_with_no_engine_is_not_called_protected(self):
        page = self.view(False)
        self.assertEqual(page['props']['p.headline'], 'The download engine is not running')
        self.assertNotIn('retry', page['buttons'])

    def test_the_open_page_follows_the_engine_coming_back(self):
        up, painted = [False], []

        class Ops:
            debrid = staticmethod(lambda: '')
            on = staticmethod(lambda: True)
            read = staticmethod(lambda: {'state': 'on', 'home': '1', 'now': '2', 'checks': [], 'vpn': True})
            saved = staticmethod(lambda: 0.0)
            tunnel = staticmethod(lambda: True)
            waiting = staticmethod(lambda: False)
            engine = staticmethod(lambda: up[0])

        page = p2p_page.Page(Ops, lambda view: painted.append(view['props']['p.headline']))
        page.check()
        busy = threading.Lock()
        self.assertFalse(page.look(busy))
        up[0] = True
        self.assertTrue(page.look(busy))
        self.assertEqual(painted[-2:], ['The download engine is not running', 'You are protected'])

    def test_check_now_pressed_during_the_adapter_read_does_not_break_the_watcher(self):
        class Ops:
            debrid = staticmethod(lambda: '')
            on = staticmethod(lambda: True)
            read = staticmethod(lambda: {'state': 'on', 'home': '1', 'now': '2', 'checks': [], 'vpn': True})
            saved = staticmethod(lambda: 0.0)
            waiting = staticmethod(lambda: False)
            engine = staticmethod(lambda: True)

        page = p2p_page.Page(Ops, lambda view: None)
        page.check()

        def tunnel():
            page.found = None      # check() does this while the list is being read
            return True

        page.ops.tunnel = tunnel
        busy = threading.Lock()
        busy.acquire()             # the press still holds the lock
        self.assertFalse(page.look(busy))

    def test_with_the_engine_up_it_is_protected_as_before(self):
        self.assertEqual(self.view(True)['props']['p.headline'], 'You are protected')


class Damaged(unittest.TestCase):
    def test_pieces_thrown_away_since_the_try_began_are_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / 'kodi.log'
            log.write_text('hash_failed_alert: x piece 1 failed\n', encoding='utf-8')
            reader = engine_progress.Reader(lambda: [str(log), str(Path(folder) / 'none.log')])
            reader.mark()
            with log.open('a', encoding='utf-8') as f:
                f.write('hash_failed_alert: x piece 350 failed\nBuffer. Pr: 1%\nhash_failed_alert: x piece 350 failed\n')
            self.assertEqual(reader.damaged(), 2)

    def test_the_long_rest_is_kept_over_a_restart_and_ends(self):
        with tempfile.TemporaryDirectory() as folder:
            path, now = str(Path(folder) / 'h.json'), [1000.0]
            source_health.Health(path, clock=lambda: now[0]).record('swarm:a', source_contract.TIMEOUT, wait=p2p_rules.DAMAGED_REST)
            later = source_health.Health(path, clock=lambda: now[0])
            now[0] += 3600
            self.assertEqual(later.state('swarm:a'), 'cooldown')
            now[0] += p2p_rules.DAMAGED_REST
            self.assertNotEqual(later.state('swarm:a'), 'cooldown')


class Recent(unittest.TestCase):
    def test_a_version_that_played_in_the_last_day_goes_first(self):
        class Played:
            def state(self, key):
                return 'recent' if key.endswith('a' * 40) else 'unknown'
        rows = [{'torrent_hash': letter * 40, 'seeders': n, 'quality': '1080p', 'size': 1e9} for letter, n in (('b', 20), ('a', 3))]
        self.assertEqual([r['torrent_hash'][0] for r in p2p_rules.rank(rows, health=Played())], ['a', 'b'])


    def test_recent_never_jumps_the_picked_quality_and_a_dead_one_is_not_moved_up(self):
        class Played:
            def state(self, key):
                return 'recent' if key.endswith(('a' * 40, 'c' * 40)) else 'unknown'
        rows = [{'torrent_hash': 'a' * 40, 'seeders': 9, 'quality': '1080p', 'size': 1e9}, {'torrent_hash': 'b' * 40, 'seeders': 9, 'quality': '720p', 'size': 1e9},
                {'torrent_hash': 'c' * 40, 'seeders': 9, 'quality': '720p', 'size': 1e9, 'dead': True}, {'torrent_hash': 'd' * 40, 'seeders': 30, 'quality': '720p', 'size': 1e9}]
        got = [r['torrent_hash'][0] for r in p2p_rules.rank(rows, '720p', health=Played())]
        self.assertEqual(got, ['d', 'b', 'a', 'c'])


class Rest(unittest.TestCase):
    def row(self, letter, seeders):
        return {'torrent_hash': letter * 40, 'seeders': seeders, 'quality': '1080p', 'size': 1e9}

    def test_when_every_version_rests_the_best_one_is_still_tried_and_not_an_empty_list(self):
        class All:
            def state(self, key):
                return 'cooldown'
        rows = [self.row('a', 9), self.row('b', 20)]
        self.assertEqual([r['torrent_hash'][0] for r in p2p_rules.rank(rows, health=All())], ['b'])

    def test_one_that_rests_is_left_out_while_another_does_not(self):
        class One:
            def state(self, key):
                return 'cooldown' if key.endswith('a' * 40) else 'unknown'
        self.assertEqual([r['torrent_hash'][0] for r in p2p_rules.rank([self.row('a', 9), self.row('b', 20)], health=One())], ['b'])

    def test_a_damaged_version_rests_a_day(self):
        now = [1000.0]
        health = source_health.Health('', clock=lambda: now[0])
        health.record('swarm:a', source_contract.TIMEOUT, wait=p2p_rules.DAMAGED_REST)
        now[0] += 23 * 3600
        self.assertEqual(health.state('swarm:a'), 'cooldown')


class Scan(unittest.TestCase):
    def test_versions_past_sixty_are_asked_in_a_second_packet(self):
        import swarm_scan
        swarm_scan._REMEMBERED.clear()
        asked = []
        rows = [{'torrent_hash': '%040x' % n} for n in range(1, 68)]
        found = swarm_scan.scan(rows, scrape=lambda url, hashes, timeout: asked.append(len(hashes)) or {h: (1, 0) for h in hashes}, trackers=['udp://t:1'], fresh=True)
        self.assertEqual((sorted(asked), len(found)), ([7, 60], 67))


if __name__ == '__main__':
    unittest.main()

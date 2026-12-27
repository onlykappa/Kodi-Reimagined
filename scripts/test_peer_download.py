"""Peer download (ISSUE-742): the swarm loop for a Download with nothing signed in, against a fake engine. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import peer_download as pd  # noqa: E402

H1, H2, H3 = 'a' * 40, 'b' * 40, 'c' * 40


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeEngine:
    """Rows appear for a hash after `appears[hash]` seconds and show data after `data[hash]` seconds (None: never)."""
    base = 'http://engine'

    def __init__(self, clock, appears=None, data=None, down_after=None):
        self.clock, self.appears, self.data, self.down_after = clock, appears or {}, data or {}, down_after
        self.started, self.dropped, self.fields, self.errors = {}, [], None, []

    def start(self, magnet):
        import re
        self.started[re.search(r'btih:([0-9a-f]{40})', magnet).group(1)] = self.clock()

    def torrents(self):
        if self.down_after is not None and self.clock() - 1000.0 >= self.down_after:
            raise OSError('down')
        rows = []
        for h, t0 in self.started.items():
            if h in self.dropped:
                continue
            age = self.clock() - t0
            if h in self.appears and age >= self.appears[h]:
                moving = h in self.data and age >= self.data[h]
                rows.append(pd.normal({'id': h, 'name': 'x', 'progress': 3 if moving else 0, 'status': 'Downloading', 'download_rate': 500 if moving else 0, 'size_bytes': 1e9}))
        return rows

    def drop(self, torrent):
        self.dropped.append(torrent)


def item(h, quality='1080p', peers=10, dead=False):
    return {'torrent_hash': h, 'quality': quality, 'live': (peers, 0), 'dead': dead}


class Loop(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()
        self.state = pd.State(Path(self.tmp.name) / pd.STATE_NAME, clock=self.clock)
        self.notes = []

    def run_loop(self, engine, rows, **kw):
        return pd.run(rows, engine, self.state, lambda it: 'magnet:?xt=urn:btih:' + it['torrent_hash'], clock=self.clock, sleep=self.clock.sleep, note=self.notes.append, title='Naruto', **kw)

    def test_data_arriving_is_the_success_and_the_state_is_cleared(self):
        engine = FakeEngine(self.clock, appears={H1: 3}, data={H1: 8})
        kind, got = self.run_loop(engine, [item(H1)])
        self.assertEqual((kind, got['torrent_hash']), (pd.STARTED, H1))
        self.assertFalse(self.state.path.exists())
        self.assertEqual(engine.dropped, [])

    def test_an_empty_swarm_is_dropped_and_the_next_one_starts(self):
        engine = FakeEngine(self.clock, appears={H2: 2}, data={H2: 5})
        kind, got = self.run_loop(engine, [item(H1, peers=12), item(H2, peers=4)])
        self.assertEqual((kind, got['torrent_hash']), (pd.STARTED, H2))
        if os.name == 'nt':   # only the started one is the app's download; the dropped one is not remembered
            self.assertEqual(pd.added(pd.added_path(self.state.path)), [H2.lower()])
        self.assertEqual(engine.dropped, [H1])
        self.assertTrue(any('try 1 of 2' in n and 'none' in n for n in self.notes))

    def test_the_file_list_wait_is_short_for_a_swarm_no_tracker_saw(self):
        engine = FakeEngine(self.clock, appears={H2: 2}, data={H2: 5})
        began = self.clock()
        self.run_loop(engine, [item(H1, dead=True), item(H2)])
        self.assertLess(self.clock() - began, pd.DEAD_WAIT + 15)

    def test_a_file_list_with_no_data_is_dropped_after_the_data_wait(self):
        engine = FakeEngine(self.clock, appears={H1: 1})            # metadata, then nothing
        kind, got = self.run_loop(engine, [item(H1)])
        self.assertEqual(kind, pd.NONE)
        self.assertIn(H1, engine.dropped)

    def test_nothing_starting_leaves_a_failed_state_with_words_and_no_hash(self):
        engine = FakeEngine(self.clock)
        kind, _ = self.run_loop(engine, [item(H1), item(H2), item(H3)])
        self.assertEqual(kind, pd.NONE)
        data = pd.read(self.state.path, self.clock)
        self.assertEqual(data['stage'], 'failed')
        self.assertIn("Couldn't find anyone", data['why'])
        self.assertEqual(sorted(engine.dropped), sorted([H1, H2, H3]))
        for note in self.notes:
            self.assertNotIn(H1, note)

    def test_a_cancel_from_library_status_stops_it_and_drops_the_swarm(self):
        engine = FakeEngine(self.clock)
        calls = [0]
        real_sleep = self.clock.sleep

        def sleep(seconds):
            calls[0] += 1
            if calls[0] == 3:
                pd.request_cancel(self.state.path)
            real_sleep(seconds)
        kind, _ = pd.run([item(H1), item(H2)], engine, self.state, lambda it: 'magnet:?xt=urn:btih:' + it['torrent_hash'], clock=self.clock, sleep=sleep, note=self.notes.append, title='Naruto')
        self.assertEqual(kind, pd.CANCELED)
        self.assertEqual(engine.dropped, [H1])
        self.assertFalse(self.state.path.exists())
        self.assertFalse(pd.cancel_path(self.state.path).exists())

    def test_an_engine_that_stops_answering_ends_the_attempt_with_its_own_words(self):
        engine = FakeEngine(self.clock, down_after=4)
        kind, _ = self.run_loop(engine, [item(H1), item(H2)])
        self.assertEqual(kind, pd.ENGINE_DOWN)
        self.assertIn('did not answer', pd.read(self.state.path, self.clock)['why'])

    def test_no_rows_is_unsupported(self):
        self.assertEqual(self.run_loop(FakeEngine(self.clock), [])[0], pd.UNSUPPORTED)

    def test_at_most_six_swarms_are_tried(self):
        engine = FakeEngine(self.clock)
        rows = [item('%040x' % n) for n in range(1, 10)]
        self.run_loop(engine, rows)
        self.assertLessEqual(len(engine.started), pd.MAX_TRIES)


class Added(unittest.TestCase):
    """Windows: the hashes of the peer downloads the app started, so Elementum's "Keep downloading?" keeps those going (file_pick.confirm_answer)."""
    def test_remembered_newest_last_without_repeats_and_capped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pd.added_path(Path(folder) / pd.STATE_NAME)
            self.assertEqual(pd.added(path), [])
            for n in range(pd.ADDED_KEEP + 5):
                pd.remember_added(path, '%040x' % n)
            pd.remember_added(path, '%040x' % 7)
            pd.remember_added(path, '')
            kept = pd.added(path)
            self.assertEqual(len(kept), pd.ADDED_KEEP)
            self.assertEqual(kept[-1], '%040x' % 7)
            self.assertEqual(kept.count('%040x' % 7), 1)


class Words(unittest.TestCase):
    def test_usable_keeps_one_row_per_hash_and_skips_rows_without_one(self):
        rows = pd.usable([{'torrent_hash': H1, 'live': (1, 0)}, {'torrent_hash': H1}, {'name': 'no hash'}, {'torrent_hash': H2, 'live': (40, 0)}])
        self.assertEqual(sorted(r['torrent_hash'] for r in rows), [H1, H2])

    def test_field_spellings_are_all_read(self):
        row = pd.normal({'id': H1.upper(), 'name': 'n', 'progress': 5, 'status': 'Downloading', 'download_rate': 2, 'size': 10, 'seeders': 3, 'peers_connected': 2})
        self.assertEqual((row['id'], row['rate'], row['size'], row['seeders'], row['connected']), (H1, 2048.0, 10.0, 3.0, 2.0))

    def test_library_status_words(self):
        title, line, speed = pd.line_of({'stage': 'finding', 'title': 'Naruto', 'number': 2, 'of': 5, 'peers': 12, 'waited': 9, 'step': 'meta'})
        self.assertEqual((title, line, speed), ('Naruto', 'Finding peers · version 2 of 5', '12 peers found · 9 s'))
        self.assertEqual(pd.line_of({'stage': 'finding', 'title': 'N', 'number': 1, 'of': 1, 'peers': 0, 'waited': 3})[2], 'Looking for peers · 3 s')
        self.assertEqual(pd.line_of({'stage': 'failed', 'title': 'N', 'why': 'x'})[1:], ('x', 'Tap to try again'))

    def test_a_dead_finding_state_and_an_old_failure_are_not_shown(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / pd.STATE_NAME
        path.write_text(json.dumps({'stage': 'finding', 'updated': 100}))
        self.assertEqual(pd.read(path, lambda: 200), {})
        path.write_text(json.dumps({'stage': 'failed', 'updated': 100}))
        self.assertEqual(pd.read(path, lambda: 100 + pd.FAILED_KEEP + 1), {})
        self.assertEqual(pd.read(path, lambda: 150)['stage'], 'failed')


class Phone(unittest.TestCase):
    """start_one: find -> rank -> the card -> the prompt -> the loop -> the words, with every outside piece a double."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()
        self.said, self.notes, self.logs = [], [], []

    def rows(self, request):
        r = lambda h, q, n: {'provider': 'local', 'site': 'a', 'torrent_hash': h, 'quality': q, 'size': 2 * 10 ** 9, 'seeders': n, 'name': 'Naruto S01E01 %s' % q}
        return [r(H1, '1080p', 12), r(H2, '720p', 6)]

    def deps(self, engine, gate=lambda: None, answer=''):
        state = pd.State(Path(self.tmp.name) / pd.STATE_NAME, clock=self.clock)
        return {'chooser': (lambda ranked: answer, lambda: None, {'sheet': None}), 'request': {'media_type': 'episode', 'title': 'Naruto', 'show_title': 'Naruto', 'season': 1, 'episode': 1},
                'search': lambda request, cancel=None, timeout=0: ('ok', self.rows(request), {'a': 'ok'}), 'engine': engine, 'state': state, 'gate': gate,
                'ok': lambda heading, text: self.said.append(text), 'notice': lambda kind, title, text='': self.notes.append((title, text)), 'log': self.logs.append}

    def values(self):
        return {'type': 'episode', 'title': 'Naruto', 'year': '', 'tmdb': '1', 'season': '1', 'episode': '1'}

    def go(self, deps):
        return pd.start_one(self.values(), dict(deps, clock=self.clock, sleep=self.clock.sleep))

    def test_a_download_that_gets_data_says_where_to_look(self):
        engine = FakeEngine(self.clock, appears={H1: 2}, data={H1: 5})
        self.assertTrue(self.go(self.deps(engine)))
        self.assertEqual(self.said, [])
        self.assertEqual(self.notes[0][0], 'Downloading from peers')
        self.assertIn('Library status', self.notes[0][1])

    def test_a_download_that_finds_nobody_says_so_on_the_screen_never_a_blank_page(self):
        engine = FakeEngine(self.clock)
        self.assertTrue(self.go(self.deps(engine)))
        self.assertEqual(len(self.said), 1)
        self.assertIn("Couldn't find anyone", self.said[0])
        self.assertEqual(self.notes[0][0], 'Not downloaded')
        self.assertTrue(all(H1 not in line and H2 not in line for line in self.logs))

    def test_a_declined_prompt_starts_nothing_and_says_nothing(self):
        class Canceled(Exception):
            pass
        Canceled.__name__ = 'Canceled'

        def gate():
            raise Canceled()
        engine = FakeEngine(self.clock)
        self.assertTrue(self.go(self.deps(engine, gate=gate)))
        self.assertEqual((engine.started, self.said, self.notes), ({}, [], []))

    def test_the_chosen_quality_is_tried_first(self):
        engine = FakeEngine(self.clock, appears={H2: 2}, data={H2: 5})
        self.go(self.deps(engine, answer='720p'))
        self.assertEqual(list(engine.started)[0], H2)


class LibraryRow(unittest.TestCase):
    def test_a_swarm_being_tried_is_a_row_in_library_status(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / pd.STATE_NAME
        state = pd.State(path, clock=lambda: 500.0)
        state.put(stage='finding', title='Naruto \u00b7 S01 E01', number=2, of=5, peers=12, waited=9, step='meta', id=H1)
        rows = pd.for_library(path, clock=lambda: 505.0)
        self.assertEqual((rows[0]['title'], rows[0]['line'], rows[0]['speed']), ('Naruto \u00b7 S01 E01', 'Finding peers \u00b7 version 2 of 5', '12 peers found \u00b7 9 s'))
        import work_state
        out = work_state.build({'torrents': rows}, now=505.0) if hasattr(work_state, 'build') else None
        if out is not None:
            job = [j for j in out['jobs'] if j['kind'] == 'down'][0]
            self.assertEqual(job['line'], 'Finding peers \u00b7 version 2 of 5')
        state.clear()
        self.assertEqual(pd.for_library(path, clock=lambda: 505.0), [])


class FailedWords(unittest.TestCase):
    def test_the_failed_toast_says_pc_on_windows_and_phone_elsewhere(self):
        # PC 2026-12-20: "A VPN can block people from reaching this phone" on a Windows PC.
        from unittest.mock import patch
        with patch.object(pd.os, 'name', 'nt'):
            self.assertIn('reaching this PC', pd._failed_words(pd.NONE, ''))
        with patch.object(pd.os, 'name', 'posix'):
            self.assertIn('reaching this phone', pd._failed_words(pd.NONE, ''))


if __name__ == '__main__':
    unittest.main()


class RealEngine(unittest.TestCase):
    """PC 2026-12-19, VPN on, a live swarm through the real Elementum engine."""

    def test_the_magnet_is_added_with_every_file_not_sent_to_the_play_redirect(self):
        asked = []
        engine = pd.Engine('http://127.0.0.1:18220', get=lambda url, timeout: asked.append(url) or b'', spawn=lambda work: work())
        engine.start('magnet:?xt=urn:btih:' + 'a' * 40)
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0].startswith('http://127.0.0.1:18220/torrents/add?uri=magnet%3A'), asked[0])      # /download only answered 302 to plugin://...
        self.assertTrue(asked[0].endswith('&all=1'))

    def test_a_row_just_added_at_100_percent_stalled_is_not_data(self):
        fresh = {'id': 'A' * 40, 'name': 'x', 'status': 'Stalled', 'progress': 100.0, 'download_rate': 0, 'total_download': 0, 'size_bytes': 0}
        self.assertEqual(pd.normal(fresh)['progress'], 0.0)
        live = {'id': 'a' * 40, 'name': 'x', 'status': 'Downloading', 'progress': 0.2, 'download_rate': 1690.6, 'total_download': 47114003, 'size_bytes': 23320714835,
                'seeders': 6, 'seeders_total': 21, 'peers': 2, 'peers_total': 24}
        row = pd.normal(live)
        self.assertEqual((row['progress'], round(row['rate'])), (0.2, round(1690.6 * 1024)))
        self.assertEqual((row['seeders'], row['peers']), (6, 2))


class OneEpisodeNotASeason(unittest.TestCase):
    """PC 2026-12-19: an episode's pick was listed at 1.1 GB and was a 23 GB season pack in the engine; 'Add all files' would fetch all of it."""

    def test_pack_names(self):
        for name in ('The.Office.S02.720p.WEB', 'Show Season 2 Complete 1080p', 'Show S01-S05 pack', 'Show S02E01-E06 720p', 'Show.S02E01E02.1080p', 'Show Complete Series'):
            self.assertTrue(pd.looks_like_pack(name), name)
        for name in ('The.Office.S02E01.720p.WEB', 'Squid.Game.2x03.1080p', 'Naruto S01E01 1080p', 'Movie (2024) 1080p'):
            self.assertFalse(pd.looks_like_pack(name), name)

    def test_packs_are_left_out_and_the_limit_follows_single_episodes(self):
        rows = [{'name': 'Show S02E01 720p', 'size': 1.0e9}, {'name': 'Show S02E01 1080p', 'size': 1.4e9}, {'name': 'Show.S02.720p', 'size': 9e9},
                {'name': 'Show S02E01 x265', 'size': 25e9}]
        said = []
        kept, limit = pd.for_one_episode(rows, log=said.append)
        self.assertEqual([r['name'] for r in kept], ['Show S02E01 720p', 'Show S02E01 1080p'])
        self.assertEqual(limit, max(pd.PACK_FLOOR, 3 * 1.4e9))
        self.assertIn('2 of 4 versions left out', said[0])

    def test_a_torrent_the_engine_shows_is_a_pack_is_dropped_before_it_counts_as_started(self):
        clock = Clock()
        state = pd.State(Path(tempfile.mkdtemp()) / pd.STATE_NAME, clock=clock)

        class Big(FakeEngine):
            def torrents(self):
                return [dict(r, size=23e9) for r in FakeEngine.torrents(self)]
        engine = Big(clock, appears={H1: 2, H2: 2}, data={H1: 3, H2: 3})
        notes = []
        kind, got = pd.run([item(H1), item(H2)], engine, state, lambda it: 'magnet:?xt=urn:btih:' + it['torrent_hash'], clock=clock, sleep=clock.sleep,
                           note=notes.append, title='x', most=5e9)
        self.assertEqual(kind, pd.NONE)
        self.assertEqual(engine.dropped, [H1, H2])          # each dropped with its files
        self.assertTrue(any('a season pack (21.4 GB)' in n for n in notes), notes)

    def test_only_packs_found_says_so_and_starts_nothing(self):
        started = []
        engine = type('E', (), {'start': lambda self, m: started.append(m), 'torrents': lambda self: [], 'drop': lambda self, t: None, 'fields': None, 'errors': []})()
        kind, text = pd._download([{'torrent_hash': 'a' * 40, 'name': 'Show.S02.720p', 'size': 9e9}], {'media_type': 'episode'}, {'type': 'episode'},
                                  {'engine': engine, 'gate': lambda: None, 'state': pd.State(Path(tempfile.mkdtemp()) / pd.STATE_NAME)}, lambda: False, None)
        self.assertEqual(kind, pd.NONE)
        self.assertIn('whole-season', text)
        self.assertEqual(started, [])

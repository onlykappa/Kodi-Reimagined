"""The game page's source rows (owner mockup, 2026-11-29): track-record line and dot, chips, Best only from evidence, the order."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_source_rows as rows

NOW = 1_800_000_000.0
H = 3600


class Words(unittest.TestCase):
    def test_how_long_ago(self):
        self.assertEqual([rows.ago_text(s) for s in (5, 300, 2 * H, 30 * H, 3 * 86400)], ['just now', '5 min ago', '2 h ago', 'yesterday', '3 d ago'])

    def test_the_heading(self):
        self.assertEqual(rows.heading_text(True, NOW - 100, NOW), 'Checking…')
        self.assertEqual([rows.heading_text(False, NOW - s, NOW) for s in (2, 130, 2 * H + 5)], ['Based on past plays'] * 3)   # not a test just now
        self.assertEqual(rows.heading_text(False, None, NOW), '')

    def test_the_track_record_line_and_dot(self):
        self.assertEqual(rows.record(None, NOW), ('Checked when played', 'grey'))
        self.assertEqual(rows.record({'ok': 5, 'ok_at': NOW - 2 * H}, NOW), ('Worked 5 of 5', 'green'))
        self.assertEqual(rows.record({'ok': 3, 'fail': 1, 'ok_at': NOW - 30 * H}, NOW), ('Worked 3 of 4', 'green'))
        self.assertEqual(rows.record({'fail': 2, 'fail_at': NOW - H}, NOW), ('Failed 2 of 2', 'red'))
        self.assertEqual(rows.record({'ok': 1, 'fail': 2, 'ok_at': NOW - 5 * H, 'fail_at': NOW - H, 'why': 'stalled twice'}, NOW), ('Worked 1 of 3 · stalled twice', 'orange'))
        self.assertEqual(rows.record({'ok': 1, 'fail': 2, 'ok_at': NOW - H, 'fail_at': NOW - 5 * H}, NOW)[1], 'orange')   # worked last, but mostly failed
        self.assertEqual(rows.record({'ok': 1, 'fail': 8, 'ok_at': NOW - 5 * H, 'fail_at': NOW - H}, NOW), ('Worked 1 of 9', 'orange'))   # no "14 h ago"

    def test_chips_are_measured_or_what_the_addon_reports(self):
        self.assertEqual(rows.chips({'height': 1080, 'fps': 30, 'kbps': 4800}), [('A', '1080p', True), ('B', '30 fps', False), ('C', '4.8 Mbps', False)])
        self.assertEqual(rows.chips({'height': 720}), [('A', '720p', False)])
        self.assertEqual(rows.chips(None, '1080p'), [('A', '1080p', True)]); self.assertEqual(rows.chips(None, ''), [])
        self.assertEqual(rows.chips({'kbps': 900}), [('C', '0.9 Mbps', False)])


class Order(unittest.TestCase):
    S = [{'addon': 'LiveFeeds', 'quality': '480p'}, {'addon': 'Crew MUT', 'quality': ''}, {'addon': '720pStream', 'quality': '720p'}, {'addon': 'Loop ReedStreams', 'quality': ''}]

    def test_nothing_played_means_no_best_and_no_chips_from_measuring(self):
        got = rows.arrange(self.S, {}, NOW)
        self.assertFalse(any(info['best'] for _, info in got)); self.assertEqual({info['status'] for _, info in got}, {'Checked when played'})
        self.assertEqual(len(got), 4)

    def test_the_best_is_the_one_that_worked_with_the_best_record_and_leads(self):
        data = {'720pStream': {'ok': 5, 'ok_at': NOW - 2 * H, 'height': 1080, 'fps': 30, 'kbps': 4800}, 'Crew MUT': {'ok': 3, 'fail': 1, 'ok_at': NOW - 30 * H, 'height': 720},
                'LiveFeeds': {'ok': 1, 'fail': 2, 'ok_at': NOW - 5 * H, 'fail_at': NOW - H, 'why': 'stalled twice', 'height': 480}, 'Loop ReedStreams': {'fail': 2, 'fail_at': NOW - H}}
        got = rows.arrange(self.S, data, NOW)
        self.assertEqual([s['addon'] for s, _ in got][0], '720pStream'); self.assertEqual([info['best'] for _, info in got], [True, False, False, False])
        self.assertEqual(got[-1][0]['addon'], 'Loop ReedStreams')   # a source that only failed is last
        self.assertEqual(got[0][1]['chips'][0], ('A', '1080p', True))

    def test_a_source_that_failed_since_it_last_worked_is_not_best(self):
        data = {'A': {'ok': 4, 'ok_at': NOW - 3 * H, 'fail': 1, 'fail_at': NOW - 600}, 'B': {'ok': 1, 'ok_at': NOW - H}}
        got = rows.arrange([{'addon': 'A'}, {'addon': 'B'}], data, NOW)
        self.assertEqual([s['addon'] for s, _ in got if _['best']], ['B'])

    def test_every_source_comes_back_once(self):
        got = rows.arrange(self.S, {'LiveFeeds': {'ok': 1, 'ok_at': NOW}}, NOW)
        self.assertEqual(sorted(s['addon'] for s, _ in got), sorted(s['addon'] for s in self.S))


class Checked(unittest.TestCase):
    def test_lines_chips_heading_and_bar_come_from_what_was_measured(self):
        import sports_source_check as sc
        self.assertEqual(rows.check_line({'state': 'working', 'ratio': 1.4}), ('Working \u00b7 1.4\u00d7 real time', 'green'))
        self.assertEqual(rows.check_line({'state': 'slow'})[1], 'orange')
        self.assertEqual(rows.check_line({'state': 'dead', 'why': 'no video came'}), ('Not working \u00b7 no video came', 'red'))
        self.assertIsNone(rows.check_line({'state': 'untested'}))
        self.assertEqual(rows.check_chips({'height': 1080, 'fps': 59, 'kbps': 9500}, []), [('A', '1080p', True), ('B', '59 fps', False), ('C', '9.5 Mbps', False)])
        snap = {'checked': 4, 'total': 36, 'found': 1, 'target': 3, 'finished': False}
        self.assertEqual(rows.check_heading(snap, True), 'Checked 4 of 36')
        self.assertEqual(rows.check_heading(snap, False), 'Checked 4 of 36')   # left halfway: still says how far it got
        self.assertEqual(rows.check_heading(dict(snap, checked=5, found=3, finished=True), False), '3 best found')
        self.assertEqual(rows.check_heading({'checked': 2, 'total': 2, 'found': 1, 'target': 3, 'finished': True}, False), '2 checked \u00b7 1 working')
        self.assertEqual(rows.check_heading(dict(snap, checked=0), True), 'Checked 0 of 36')
        self.assertIsNone(rows.check_heading(dict(snap, checked=0), False))
        self.assertEqual(rows.check_bar(snap, True), ('1', ''))                                  # 4 of 36 is about a tenth
        self.assertEqual(rows.check_bar({'checked': 1, 'total': 2, 'found': 0, 'target': 3, 'finished': False}, True), ('5', ''))   # 1 of 2 is half, not full
        self.assertEqual(rows.check_bar(dict(snap, found=3, finished=True), False), ('10', 'true'))
        self.assertEqual(rows.check_bar({'checked': 1, 'total': 1, 'found': 0, 'target': 3, 'finished': True}, False), ('10', ''))   # all checked, none worked: full but not green
        self.assertEqual(rows.check_bar(None, True), ('', ''))

    def test_a_measured_working_source_leads_and_overrides_the_history_line(self):
        import sports_source_check as sc
        a, b = {'id': 'a', 'addon': 'Crew A', 'quality': '720p'}, {'id': 'b', 'addon': 'Crew B', 'quality': '720p'}
        checks = {'a': {'state': 'dead', 'why': 'no video', 'at': NOW}, 'b': {'state': 'working', 'height': 1080, 'fps': 60, 'kbps': 8000, 'ratio': 1.5, 'at': NOW}}
        got = rows.arrange([a, b], {}, NOW, reorder=True, checks=checks)
        self.assertEqual([s['id'] for s, _ in got], ['b', 'a'])
        self.assertTrue(got[0][1]['best'])
        self.assertEqual(got[0][1]['status'], 'Working \u00b7 1.5\u00d7 real time')
        self.assertEqual(got[0][1]['chips'][0], ('A', '1080p', True))
        self.assertEqual(got[1][1]['status'], 'Not working \u00b7 no video')
        # an old result is ignored
        old = {'b': dict(checks['b'], at=NOW - 5000)}
        self.assertEqual(rows.arrange([a, b], {}, NOW, reorder=True, checks=old)[0][1]['status'], 'Checked when played')


class Sheet(unittest.TestCase):
    def test_a_working_source_shows_four_green_checks_with_what_was_measured(self):
        when, items = rows.sheet_rows({'state': 'working', 'height': 1080, 'fps': 30, 'kbps': 9500, 'ratio': 1.4, 'at': 100}, 120)
        self.assertEqual(when, 'Checked 20 seconds ago')
        self.assertEqual([t for t, _, _ in items], ['ok'] * 4)
        self.assertEqual([v for _, _, v in items][1:], ['1080p \u00b7 30 fps', '1.4\u00d7 real time', '9.5 Mbps'])

    def test_slow_dead_and_unchecked_sources_say_so(self):
        self.assertEqual(rows.sheet_rows({'state': 'slow', 'height': 720, 'at': 100}, 110)[1][2][0], 'warn')
        items = rows.sheet_rows({'state': 'dead', 'why': 'could not open', 'at': 100}, 110)[1]
        self.assertEqual([t for t, _, _ in items], ['bad', 'none', 'none', 'none'])
        when, items = rows.sheet_rows(None)
        self.assertEqual(when, 'Checked when you play it')
        self.assertEqual({t for t, _, _ in items}, {'none'})


    def test_a_played_source_shows_its_history_and_an_unplayed_one_nothing(self):
        when, items = rows.sheet_history({'ok': 1, 'fail': 6, 'fail_at': 200, 'ok_at': 100, 'why': 'stopped before it began', 'height': 720}, 300)
        self.assertEqual(when, 'From past plays')
        self.assertEqual(items[0], ('bad', 'Worked', '1 of 7 plays'))
        self.assertEqual(items[1][0], 'bad')
        self.assertEqual(items[2][2], '720p')
        self.assertIsNone(rows.sheet_history({}, 300))


if __name__ == '__main__':
    unittest.main()

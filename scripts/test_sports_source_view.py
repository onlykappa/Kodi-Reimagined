"""The game page's streams section as the approved mockup shows it (docs/design/sports-streams-mockups.html)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import sports_source_check as check  # noqa: E402
import sports_source_view as v  # noqa: E402

NOW = 1000.0


def src(i, quality='', viewers=0, route=''):
    s = {'id': 'id%d' % i, 'addon': route or 'own', 'quality': quality, 'viewers': viewers, 'play': '{}'}
    if route:
        s['play'] = '{"e": "%s"}' % route
    return s


def ok(s, ratio, height=1080, state=None, kbps=1400, played=False):
    """A check result. ratio = seconds of video that arrived per second spent downloading; kbps (the stream's bitrate) is deliberately the same low value in
    most tests: how heavily a stream is encoded says nothing about how fast it arrives (ISSUE-628)."""
    out = {'state': state or check.WORKING, 'height': height, 'kbps': kbps, 'ratio': ratio, 'at': NOW}
    if played:
        out['played'] = True
    return out


def results(*pairs):
    return {check.source_key(s): r for s, r in pairs}


class View(unittest.TestCase):
    def test_nothing_found_searching_is_a_finding_button(self):
        out = v.build([], {}, NOW, None, False, True, searching=True)
        self.assertEqual((out['action'], out['action_text']), ('finding', 'Finding a good stream'))
        self.assertEqual(out['rows'], [])

    def test_nothing_found_not_searching_shows_nothing(self):
        self.assertEqual(v.build([], {}, NOW, None, False, True)['action'], '')

    def test_bar_thresholds(self):
        bars = lambda ratio, **kw: v.bars_for(ok(None, ratio, **kw))
        self.assertEqual([bars(r) for r in (0.5, 1.9, 2.0, 3.9, 4.0, 9.0)], [1, 1, 2, 2, 3, 3])
        self.assertEqual(v.bars_for({'state': check.DEAD, 'ratio': 9}), 0)
        self.assertEqual(v.bars_for(None), 0)
        self.assertEqual(bars(1.0, played=True), 3, 'a stream that was played and kept real time shows full bars')

    def test_a_low_bitrate_stream_that_loads_fast_is_good(self):
        a = src(1, '720p')
        out = v.build([a], results((a, ok(a, 6.0, 720, kbps=1400))), NOW, NOW, False, True)       # the owner's 1.4 Mb/s stream that played smooth
        self.assertEqual(out['action'], 'play')
        self.assertNotIn('Mb/s', out['note'])
        self.assertNotIn('buffer', out['note'])
        self.assertEqual(out['rows'][0]['bars'], 3)

    def test_no_mb_per_second_is_shown_anywhere(self):
        a = src(1, '1080p', viewers=5)
        out = v.build([a], results((a, ok(a, 5.0, kbps=9000))), NOW, NOW, False, True)
        self.assertNotIn('Mb', out['rows'][0]['meta'] + out['note'])

    def test_a_played_stream_is_good(self):
        a = src(1, '720p')
        out = v.build([a], results((a, ok(a, 1.0, 720, played=True))), NOW, NOW, False, True)
        self.assertEqual((out['action'], out['rows'][0]['bars']), ('play', 3))

    def test_working_but_under_twice_real_time_is_not_called_slow(self):
        a = src(1, '720p')
        out = v.build([a], results((a, ok(a, 1.3, 720))), NOW, NOW - v.SLOW_AFTER - 1, False, True)
        self.assertEqual((out['action'], out['note_tone']), ('slow', ''))
        self.assertNotIn('Slow', out['note'])

    def test_fast_stream_turns_play_on_and_is_best(self):
        a, b = src(1, '720p'), src(2, '1080p')
        out = v.build([a, b], results((a, ok(a, 2.5, 720)), (b, ok(b, 6.1, 1080))), NOW, NOW, False, True)
        self.assertEqual(out['action'], 'play')
        self.assertIn('1080p', out['note'])
        self.assertEqual(out['rows'][out['best']]['title'], '1080p')

    def test_viewers_rank_streams_of_the_same_speed(self):
        a, b = src(1, '1080p', viewers=10), src(2, '1080p', viewers=900)
        out = v.build([a, b], results((a, ok(a, 6.0)), (b, ok(b, 6.0))), NOW, NOW, False, True)
        self.assertEqual(out['rows'][0]['meta'], '900 watching')

    def test_only_slow_streams_after_the_wait_offer_play_anyway(self):
        a = src(1, '480p')
        out = v.build([a], results((a, ok(a, 0.7, 480, check.SLOW))), NOW, NOW - v.SLOW_AFTER - 1, False, True)
        self.assertEqual((out['action'], out['action_text'], out['note_tone']), ('slow', 'Play anyway', 'slow'))
        self.assertEqual(out['rows'][0]['bars'], 1)

    def test_slow_stream_before_the_wait_keeps_looking(self):
        a, b = src(1, '480p'), src(2, '720p')
        out = v.build([a, b], results((a, ok(a, 0.7, 480, check.SLOW))), NOW, NOW - 3, True, True)
        self.assertEqual(out['action'], 'finding')

    def test_dead_streams_are_not_listed(self):
        a, b = src(1, '720p'), src(2, '720p')
        out = v.build([a, b], results((a, {'state': check.DEAD}), (b, ok(b, 3.0, 720))), NOW, NOW, False, True)
        self.assertEqual(len(out['rows']), 1)

    def test_unmeasured_streams_show_claims_only_and_no_bars(self):
        a = src(1, '1080p', viewers=120, route='TheCrewRoute')
        out = v.build([a], {}, NOW, NOW, False, True)
        row = out['rows'][0]
        self.assertEqual((row['pill'], row['bars'], row['meta']), ('ready', 0, '120 watching'))
        self.assertEqual(out['action'], 'play')

    def test_unknown_values_are_left_out_not_made_up(self):
        a = src(1, '', route='TheLoopRoute')
        row = v.build([a], {}, NOW, NOW, False, True)['rows'][0]
        self.assertEqual((row['meta'], row['bars']), ('', 0))

    def test_no_source_names_in_rows(self):
        a = src(1, '1080p', route='TheCrewRoute')
        row = v.build([a], {}, NOW, NOW, False, True)['rows'][0]
        text = ' '.join(str(row[k]) for k in ('title', 'meta'))
        self.assertNotIn('Crew', text)
        self.assertNotIn('Loop', text)

    def test_long_list_shows_three_then_more_then_all(self):
        s = [src(i, '720p') for i in range(8)]
        r = results(*[(x, ok(x, 3.0 - i / 10.0, 720)) for i, x in enumerate(s)])
        collapsed = v.build(s, r, NOW, NOW, False, True)
        self.assertEqual((len(collapsed['shown']), collapsed['more']), (3, 'Show 5 more'))
        full = v.build(s, r, NOW, NOW, False, True, expanded=True)
        self.assertEqual((len(full['shown']), full['more']), (8, 'Show fewer'))

    def test_checking_row_then_waiting_rows(self):
        s = [src(i, '720p') for i in range(3)]
        out = v.build(s, {}, NOW, NOW, True, True)
        self.assertEqual([r['pill'] for r in out['rows']], ['checking', 'waiting', 'waiting'])
        self.assertEqual(out['action'], 'finding')


if __name__ == '__main__':
    unittest.main()

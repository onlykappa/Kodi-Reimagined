"""What came after the first AirPlay fixes (2026-12-28): a pause is no stall, a restart at the next piece, a new Wi-Fi address, a slow source, the next episode on the TV; and three
faults of the iPhone bug list: one huge season, a downloaded file's name, no start of a trailer inside another. Pure rules, no Kodi and no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
sys.path[:0] = [str(shared_files.LIB), str(WATCH)]
import airplay_next  # noqa: E402
import airplay_recover as ar  # noqa: E402


FAILURE = 'Kodi iOS AirPlay: player: error log: -12889 CoreMediaErrorDomain No response for media file in 10.385s (seg25.m4s)'


def player(at, rate=1.0, empty=0, control=1, **more):
    return dict({'generation': 1, 'active': 1, 'external': 1, 'position': at, 'rate': rate, 'buffer_empty': empty, 'time_control': control, 'item_status': 1}, **more)


class Rescue(unittest.TestCase):
    def setUp(self):
        self.clock, self.places, self.told = 0.0, [], []
        self.r = ar.Recover(lambda at: self.places.append(at) or True, self.told.append, now=lambda: self.clock)

    def look(self, seconds, *a, address=None, **k):
        for _ in range(seconds):
            self.clock += 1
            self.r.observe(player(*a, **k), None, address)

    def play(self, address=None):
        for at in range(5):
            self.look(1, 100.0 + at, control=2, address=address)

    def test_a_pause_whose_buffer_runs_empty_is_left_alone(self):
        self.play()
        self.look(3, 104.0, rate=0, control=0)
        self.look(300, 104.0, rate=0, empty=1, control=0)
        self.assertEqual((self.places, self.told), ([], []))

    def test_an_empty_buffer_that_stops_the_film_is_a_stall(self):
        self.play()
        self.r.made([FAILURE])
        self.look(40, 104.0, rate=0, empty=1, control=0)
        self.assertEqual(self.places, [104.0])

    def test_a_pause_while_the_tv_is_loading_stays_a_pause(self):
        self.play()
        self.look(3, 104.0, empty=1, control=2)
        self.look(10, 104.0, rate=0, empty=1, control=0)
        self.r.made([FAILURE])                                # the TV gives up on a piece during the pause
        self.look(300, 104.0, rate=0, empty=1, control=0)
        self.assertEqual((self.places, self.told), ([], []))

    def test_a_failure_line_that_comes_in_a_late_batch_still_counts(self):
        self.play()
        self.look(5, 104.0, rate=0, empty=1, control=0)
        self.r.made([FAILURE])
        self.look(40, 104.0, rate=0, empty=1, control=0)
        self.assertEqual(self.places, [104.0])

    def test_the_end_of_the_first_cast_in_log_849aefcd_is_still_caught(self):
        for at in (244.2, 245.2, 246.2): self.look(1, at, control=2)
        self.r.made([FAILURE])                                                    # 20:17:23
        self.look(5, 250.2, control=2)
        self.look(10, 250.2, rate=0, empty=1, control=0)                          # 20:17:28
        self.look(5, 250.2, empty=1, control=2)                                   # 20:17:38 the player tries again by itself
        self.look(30, 0.0, rate=0, empty=1, control=0, item_status=0)             # 20:17:43 it loads again
        self.assertEqual(self.places, [250.2])

    def test_lines_that_come_late_in_one_batch_never_shorten_the_wait(self):
        self.r.made(['network: TV receiver peer=192.0.2.7', 'request: peer=192.0.2.7 GET /x/video/seg9.m4s', 'GET /x/video/seg9.m4s 200 900000 B 4000 ms'])
        self.assertEqual(self.r.fed_at, self.clock)

    def test_a_restart_just_before_the_end_of_a_piece_begins_with_the_next(self):
        self.r.edges = [100.0, 104.4, 110.0]
        self.assertAlmostEqual(self.r._begin_at(104.0), 104.45)
        self.assertEqual(self.r._begin_at(102.0), 102.0)

    def test_a_new_address_starts_it_again_once_and_not_while_paused(self):
        self.play('192.168.1.5')
        self.look(4, 104.0, control=2, empty=1, address='10.0.0.7')
        self.assertEqual(self.places, [104.0])
        self.setUp()
        self.play('192.168.1.5')
        self.look(9, 104.0, rate=0, control=0, address='10.0.0.7')
        self.assertEqual(self.places, [])


class Slow(unittest.TestCase):
    def test_said_once_after_a_slow_half_minute(self):
        clock = [0]
        s = ar.SlowSource(lambda: clock[0])
        said = []
        for _ in range(120):
            clock[0] += 1
            said.append(s.observe(player(50), {'film_rate': 1000, 'lead_pace': 500, 'lead_ahead': 2000}))
        self.assertEqual(sum(said), 1)
        self.assertFalse(ar.SlowSource().observe(player(50), {'film_rate': 1000, 'lead_pace': 500, 'lead_ahead': 90000}))


class NextOnTv(unittest.TestCase):
    def test_only_a_film_that_ran_to_its_end_counts_and_only_once(self):
        got = []
        w = airplay_next.Watch(lambda: got.append(1))
        w.seen({'generation': 4, 'position': 600, 'duration': 2400, 'stop_reason': 3})
        self.assertEqual(got, [])
        for _ in range(3):
            w.seen({'generation': 5, 'position': 2398, 'duration': 2400, 'stop_reason': 1})
        self.assertEqual(got, [1])

    def test_only_the_next_episode_goes_on_to_the_tv_and_only_once(self):
        class Window(dict):
            getProperty = lambda self, k: self.get(k, '')
            setProperty = dict.__setitem__

        def episode(number, season=1, show='A Show'):
            return {'showtitle': show, 'season': season, 'episode': number}

        def goes_on(started, target='untold', at=150):
            w = Window({airplay_next.NEXT: json.dumps({'at': 100, 'show': 'ashow', 'after': [1, 4]})})
            if target != 'untold':
                airplay_next.expect(w, target)
            first = airplay_next.wanted(w, started, lambda: at)
            self.assertFalse(airplay_next.wanted(w, started, lambda: at))
            return first
        self.assertTrue(goes_on(episode(5), {'season': '1', 'episode': '5'}))
        self.assertTrue(goes_on(episode(5), {}))                                  # a target that does not say which: any later one
        self.assertTrue(goes_on(episode(1, 2)))
        for started, target in ((None, {'season': 1, 'episode': 5}), (episode(5, show='Another'), {}), (episode(6), {'season': 1, 'episode': 5}),
                                (episode(4), {}), (episode(5), None)):            # a film, another show, another episode, the same again, nothing was started
            self.assertFalse(goes_on(started, target), (started, target))
        self.assertFalse(goes_on(episode(5), at=100 + airplay_next.WAIT))

    def test_the_paused_film_is_closed_by_kodi_itself_and_before_auto_play_is_told(self):
        """Player.stop() keeps Python locked for as long as Kodi waits for a silent host."""
        import types
        from unittest import mock

        class Window(dict):
            getProperty = lambda self, k: self.get(k, '')
            setProperty = dict.__setitem__
        window, told, on = Window(), [], [True]

        def builtin(line, *wait):
            told.append(line.split('(')[0])
            if line.startswith('PlayerControl(Stop'):
                on[0] = False
            elif line.startswith('SetProperty('):
                window[line[12:].split(',')[0]] = '1'
        player = types.SimpleNamespace(isPlayingVideo=lambda: on[0], stop=lambda: told.append('Player.stop'))
        binger = types.SimpleNamespace(item={'showtitle': 'A Show', 'season': 1, 'episode': 4}, stopped=lambda data: told.append(('over', on[0])) or True)
        with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(executebuiltin=builtin, Player=lambda: player)}):
            self.assertTrue(airplay_next.finished(window, player, lambda: told.append('close'), lambda seconds: False, binger))
        self.assertEqual(told, ['close', 'PlayerControl', 'SetProperty', 'ClearProperty', ('over', False)])
        self.assertEqual(json.loads(window[airplay_next.NEXT])['after'], [1, 4])

    def test_the_end_on_the_tv_notes_what_is_expected(self):
        class Window(dict):
            getProperty = lambda self, k: self.get(k, '')
            setProperty = dict.__setitem__
        w = Window()
        airplay_next.expect(w, {'season': 1, 'episode': 5})      # no send: nothing is noted
        self.assertFalse(w.get(airplay_next.NEXT))


class BugList(unittest.TestCase):
    def test_one_huge_season_matches_by_the_episode_number(self):
        import source_match
        exp = source_match.expected('episode', ['Long Show'], season=1, episode=1547)
        self.assertFalse(source_match.check('Long Show Episode 1547 720p WEB', exp)[0])
        exp['long'] = 1547
        for name, fits in (('Long Show Episode 1547 720p WEB', True), ('Long Show - 1547 [720p]', True), ('Long Show S01E1547 720p', True),
                           ('Long Show Episode 1546 720p WEB', False), ('Long Show 720p WEB', False)):
            self.assertEqual(source_match.check(name, exp)[0], fits, name)
        exp = dict(source_match.expected('episode', ['Long Show'], season=1, episode=2), long=2)
        self.assertFalse(source_match.check('Long Show 2 720p WEB', exp)[0])      # may be another show's name
        self.assertTrue(source_match.check('Long Show Episode 2 720p WEB', exp)[0])

    def test_a_downloaded_file_is_named_like_the_film(self):
        import drivelibrary
        import ios_continue
        card = ios_continue.unfile({'kind': 'movie', 'title': 'Some.Film.2010.1080p.WEB.mp4'}, drivelibrary.parse)
        self.assertEqual((card['title'], card['year']), ('Some Film', '2010'))
        whole = {'kind': 'movie', 'title': 'Some Film'}
        self.assertIs(ios_continue.unfile(whole, drivelibrary.parse), whole)

    def test_a_trailer_never_starts_inside_another(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/trailer_page.py').read_text(encoding='utf-8')
        self.assertEqual(text.count("'PlayMedia("), 1)
        self.assertRegex(text, re.compile(r'if not self\.pending:\n\s+self\.begin\(\)'))


if __name__ == '__main__':
    unittest.main()

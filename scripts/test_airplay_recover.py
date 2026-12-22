"""A cast that sits still is started again once, then the person is told (owner, 2026-11-23). The sequences are shaped like the two real logs: 72c1c0ac / 7f62ba9c
(TV waiting at 1101.4 s for minutes; the second start moved at once)."""
import json, sys, unittest
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import airplay_recover as r
import airplay


def sample(position, **kw):
    base = {'generation': 1, 'active': 1, 'external': 1, 'rate': 1.0, 'time_control': 2, 'position': position, 'buffer_empty': 0}
    base.update(kw); return base


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t


class Rules(unittest.TestCase):
    def setUp(self):
        self.clock, self.actions, self.told, self.lines = Clock(), [], [], []
        self.ok = True
        self.guard = r.Recover(lambda position: self.actions.append(position) or self.ok, self.told.append, self.lines.append, self.clock)
    def run_for(self, seconds, player, step=5.0):
        out = []
        for _ in range(int(seconds / step)):
            self.clock.t += step; out.append(self.guard.observe(player))
        return [o for o in out if o]

    def test_a_tv_that_waits_without_moving_is_started_again_once_the_stall_is_long_enough(self):
        self.assertEqual(self.run_for(r.STALL - 5, sample(1101.4)), [])
        self.assertEqual(self.run_for(10, sample(1101.4)), ['restart']); self.assertEqual(self.actions, [1101.4])   # from where the TV was
    def test_a_cast_that_is_still_making_segments_is_given_longer_before_a_restart(self):
        made = ['AirPlay: copy: video segment 3 in 8691 ms, source I/O 0 ms, result 0']
        for _ in range(int((r.STALL + 20) / 5)):   # segments keep arriving every 5 s while the TV is still
            self.guard.made(made); self.run_for(5, sample(8.3))
        self.assertEqual(self.actions, [])
        self.assertEqual(self.run_for(int(r.PRODUCING) + 5, sample(8.3)), ['restart'])   # nothing made any more: restarted after all
    def test_failed_or_other_lines_do_not_count_as_making_progress(self):
        self.guard.made(['audio: copy segment=5 read_ms=25542 scan_ms=25542 packets=90 result=-5', 'copy: video segment 1 in 25445 ms, source I/O 12354 ms, result -5'])
        self.assertFalse(self.guard.producing())
        self.guard.made(['audio: copy segment=2 read_ms=10123 packets=581 result=0'])
        self.assertTrue(self.guard.producing())
    def test_a_second_stall_after_the_restart_tells_the_person_once_and_never_loops(self):
        self.run_for(r.STALL + 5, sample(1101.4)); self.assertEqual(len(self.actions), 1)
        self.assertEqual(self.run_for(r.GRACE + 10, sample(1101.4, generation=2)), ['tell'])
        self.assertEqual(self.run_for(120, sample(1101.4, generation=2)), []); self.assertEqual(len(self.actions), 1); self.assertEqual(len(self.told), 1)
    def test_a_restart_that_works_is_left_alone_and_a_later_stall_may_be_restarted_again(self):
        self.run_for(r.STALL + 5, sample(1101.4)); pos = 0.0
        for _ in range(int(r.HEALTHY / 5) + 2):
            pos += 5; self.clock.t += 5; self.assertIsNone(self.guard.observe(sample(pos, time_control=1, generation=2)))
        self.assertEqual(self.guard.restarts, 0)
        self.assertEqual(self.run_for(r.STALL + 5, sample(pos, generation=2)), ['restart']); self.assertEqual(len(self.actions), 2)
    def test_normal_playback_pause_and_a_tv_that_is_not_connected_never_trigger(self):
        pos = 0.0
        for _ in range(40):
            pos += 5; self.clock.t += 5; self.assertIsNone(self.guard.observe(sample(pos, time_control=1)))
        self.assertEqual(self.run_for(300, sample(100.0, rate=0.0, time_control=0)), [])   # paused on the TV
        self.assertEqual(self.run_for(300, sample(50.0, external=0)), [])                  # Apple's player, no TV yet
        self.assertEqual(self.run_for(300, sample(50.0, active=0)), []); self.assertEqual(self.actions, [])
    def test_a_slow_start_that_does_get_going_is_not_restarted(self):
        self.assertEqual(self.run_for(15, sample(0.0)), [])
        for p in (1102.4, 1108.4, 1114.4): self.clock.t += 5; self.assertIsNone(self.guard.observe(sample(p, time_control=1)))
        self.assertEqual(self.actions, [])
    def test_a_stream_that_cannot_be_restarted_tells_at_once(self):
        self.ok = False
        self.assertEqual(self.run_for(r.STALL + 5, sample(1101.4)), ['tell']); self.assertEqual(len(self.told), 1)
        self.assertIn('could not be restarted', ' '.join(self.lines))
    def test_a_seek_on_the_tv_is_movement_not_a_stall(self):
        self.run_for(r.STALL - 5, sample(1101.4)); self.clock.t += 5; self.assertIsNone(self.guard.observe(sample(2000.0)))
        self.assertEqual(self.run_for(r.STALL - 5, sample(2000.0)), [])
    def test_the_log_lines_carry_seconds_and_positions_only(self):
        self.run_for(r.STALL + 5, sample(1101.4)); self.assertTrue(all('http' not in l for l in self.lines)); self.assertIn('1101.4', self.lines[0])


class Window:
    def __init__(self): self.p = {}
    def setProperty(self, k, v): self.p[k] = v
    def getProperty(self, k): return self.p.get(k, '')


class Restart(unittest.TestCase):
    class Lib:
        def __init__(self): self.calls = []
        def kodi_airplay_close(self): self.calls.append('close')
        def kodi_airplay_start_at(self, seconds): self.calls.append(('start_at', seconds))
        def kodi_airplay_play(self, source, title): self.calls.append(('play', source, title))
    def test_it_closes_moves_the_start_and_plays_the_same_stream_again(self):
        window, lib = Window(), self.Lib(); airplay.remember_play(window, 'http://127.0.0.1:9/x.mkv', 'Movie')
        self.assertTrue(airplay.restart(lib, window, 1101.4, now=5.0))
        self.assertEqual(lib.calls, ['close', ('start_at', 1101.4), ('play', b'http://127.0.0.1:9/x.mkv', b'Movie')])
    def test_with_nothing_remembered_it_does_not_guess(self):
        lib = self.Lib(); self.assertFalse(airplay.restart(lib, Window(), 10.0)); self.assertEqual(lib.calls, [])
    def test_a_failing_framework_gives_false_not_an_error(self):
        window = Window(); airplay.remember_play(window, 's', 't')
        class Bad(self.Lib):
            def kodi_airplay_close(self): raise OSError('x')
        self.assertFalse(airplay.restart(Bad(), window, 1.0))


class Wiring(unittest.TestCase):
    def test_the_cast_remembers_what_it_played_and_the_service_watches(self):
        cast = (ROOT / 'migration/bundled-bootstrap/cast.py').read_text()
        self.assertLess(cast.index('airplay.remember_play(home,source,title)'), cast.index("lib.kodi_airplay_play(source.encode('utf-8')"))
        service = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn('airplay_recover.Recover(', service); self.assertIn("kwargs={'recover':recover}", service)
        diag = (ROOT / 'migration/bundled-bootstrap/resources/lib/airplay_diagnostics.py').read_text(); self.assertIn('recover.observe(player)', diag)


class Settle(unittest.TestCase):
    """Build 1371: after a failed restart the timeline kept printing 'stage opening, native canceled' for a minute (the busy mark lasts 90 s, the stage was never cleared)."""
    class Window:
        def __init__(self): self.p = {}
        def setProperty(self, k, v): self.p[k] = v
        def getProperty(self, k): return self.p.get(k, '')
        def clearProperty(self, k): self.p.pop(k, None)

    def test_a_ended_cast_leaves_nothing_that_reads_as_going_on(self):
        w = self.Window()
        airplay.mark_busy(w, 1000.0); airplay.mark_starting(w, 1000.0)
        for k in ('KodiIOS.AirPlay.Stage', 'KodiIOS.AirPlay.Card', 'KodiIOS.AirPlay.Pressed', 'KodiIOS.TV.Starting'): w.setProperty(k, 'x')
        airplay.settle(w)
        self.assertFalse(airplay.busy(w, 1001.0)); self.assertFalse(airplay.starting(w, 1001.0))
        self.assertEqual(w.p, {})

    def test_the_send_flow_and_the_recover_notices_call_it(self):
        self.assertIn('airplay.settle(home)', (ROOT / 'migration/bundled-bootstrap/cast.py').read_text(encoding='utf-8'))
        service = (ROOT / 'migration/bundled-bootstrap/service.py').read_text(encoding='utf-8')
        self.assertGreaterEqual(service.count('airplay.settle(xbmcgui.Window(10000))'), 2)


if __name__ == '__main__':
    unittest.main()


class Reconnect(unittest.TestCase):
    """Owner log 68132f41: the TV route ended at 24:12 (external 1 -> 0 while playing) and the movie fell back to the phone, the TV showing nothing."""
    def setUp(self):
        self.clock, self.actions, self.told, self.said = Clock(), [], [], []
        self.guard = r.Recover(lambda position: self.actions.append(position) or True, self.told.append, lambda text: None, self.clock,
                               reconnecting=lambda position, number: self.said.append((position, number)))

    def play(self, seconds, start=1000.0):
        for i in range(int(seconds / 5)):
            self.clock.t += 5
            self.guard.observe(sample(start + (i + 1) * 5.0))

    def test_a_healthy_cast_whose_route_drops_starts_again_where_it_stopped(self):
        self.play(60)
        self.clock.t += 5
        self.assertEqual(self.guard.observe(sample(1062.0, external=0)), 'reconnect')
        self.assertEqual(self.actions, [1062.0]); self.assertEqual(self.said, [(1062.0, 1)])

    def test_a_start_that_never_played_is_not_reconnected(self):
        self.play(10)
        self.clock.t += 5
        self.assertIsNone(self.guard.observe(sample(1020.0, external=0)))

    def test_a_cast_that_never_moved_off_its_first_position_is_not_a_healthy_cast(self):
        # Owner log 2026-12-19 (build 1366): "the TV route ended at 0.0 s while playing; starting the stream on the TV again". The first look at a cast used to count as
        # movement, so a start whose TV never left 0.0 s and was looked at again 20 s or more later (the route ending in between) was reconnected as if it had played.
        self.guard.observe(sample(0.0))
        self.clock.t += r.PLAYED + 5
        self.assertIsNone(self.guard.observe(sample(0.0, external=0)))
        self.assertEqual((self.actions, self.said), ([], []))

    def test_a_cast_that_moved_even_a_little_and_then_drops_is_still_reconnected(self):
        self.guard.observe(sample(0.0))
        for i in range(1, 6):
            self.clock.t += 5
            self.guard.observe(sample(float(i) * 5))
        self.clock.t += 5
        self.assertEqual(self.guard.observe(sample(26.0, external=0)), 'reconnect')

    def test_the_person_closing_it_is_never_reconnected(self):
        self.play(60)
        self.clock.t += 5
        self.assertIsNone(self.guard.observe(sample(1062.0, external=0, stop_reason=3)))
        self.assertEqual(self.actions, [])

    def test_two_tries_then_one_message(self):
        out = []
        for _ in range(3):
            self.play(60)
            self.clock.t += 5
            out.append(self.guard.observe(sample(1062.0, external=0)))
            self.clock.t += 60
        self.assertEqual(out, ['reconnect', 'reconnect', 'tell'])
        self.assertEqual(len(self.actions), 2); self.assertEqual(len(self.told), 1)

    def test_the_count_survives_the_player_closing_during_a_reconnect(self):
        self.play(60)
        self.clock.t += 5
        self.guard.observe(sample(1062.0, external=0))
        self.clock.t += 5
        self.guard.observe({})                                         # the native player is between two casts
        self.guard.observe(sample(1062.0, active=0, generation=1))      # idle: reset() runs
        self.assertEqual(self.guard.reconnects, 1)

    def test_a_failed_start_says_so(self):
        guard = r.Recover(lambda position: False, self.told.append, lambda text: None, self.clock)
        for i in range(12):
            self.clock.t += 5
            guard.observe(sample(1000.0 + i * 5))
        self.clock.t += 5
        self.assertEqual(guard.observe(sample(1060.0, external=0)), 'tell')

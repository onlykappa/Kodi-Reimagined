"""flow_trace and ui_probe: the millisecond timeline and the screen watch (owner, 2026-12-07)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import flow_trace  # noqa: E402
import ui_probe  # noqa: E402


class Home:
    def __init__(self):
        self.p = {}

    def setProperty(self, k, v):
        self.p[k] = v

    def getProperty(self, k):
        return self.p.get(k, '')

    def clearProperty(self, k):
        self.p.pop(k, None)


class Trace(unittest.TestCase):
    def setUp(self):
        flow_trace.SINK[:] = []

    def test_lines_count_from_the_start_and_from_the_last_step(self):
        home, clock = Home(), [100.0]
        flow_trace.begin('p2p', home, now=lambda: clock[0])
        clock[0] = 100.25
        flow_trace.mark('p2p', 'try start', home, now=lambda: clock[0], number=1)
        clock[0] = 101.0
        flow_trace.mark('p2p', 'try ended', home, now=lambda: clock[0], kind='timeout')
        self.assertEqual(flow_trace.SINK[1], 'Kodi iOS trace p2p +250 ms (+250) try start | number=1')
        self.assertEqual(flow_trace.SINK[2], 'Kodi iOS trace p2p +1000 ms (+750) try ended | kind=timeout')

    def test_links_and_magnets_never_reach_a_line(self):
        flow_trace.mark('x', 'step', url='https://host.example/file.mkv?token=abc', magnet='magnet:?xt=urn:btih:abcdef', plugin='plugin://a.b/?x=1')
        line = flow_trace.SINK[-1]
        self.assertNotIn('token', line)
        self.assertNotIn('btih', line)
        self.assertIn('<link>', line)

    def test_the_start_is_shared_through_the_home_window(self):
        home = Home()
        flow_trace.begin('open', home, now=lambda: 50.0)
        flow_trace._local.clear()                     # another interpreter: only the window knows the start
        self.assertEqual(flow_trace.started('open', home), 50.0)

    def test_a_broken_home_window_cannot_break_a_play(self):
        class Bad:
            def getProperty(self, k):
                raise RuntimeError('boom')
        flow_trace.mark('p2p', 'step', Bad())         # no exception


class Probe(unittest.TestCase):
    def make(self, open_now, took=0.0, owner='', video=False):
        self.home = Home()
        if owner:
            self.home.setProperty('IOSTorrent.Owner', owner)
        self.logs, self.runs, self.t = [], [], [0.0]

        def clock():
            self.t[0] += took / 2 if took else 0
            return self.t[0]
        self.open = open_now
        self.wall = [1000.0]
        return ui_probe.Probe(lambda label: 'Home', lambda c: video if c == 'Player.HasVideo' else c.split('(')[1][:-1] in self.open, lambda: (10000, 10101 if self.open else 9999),
                              self.runs.append, self.home, self.logs.append, clock=clock, now=lambda: self.wall[0])

    def test_a_change_of_window_or_dialog_is_one_line(self):
        probe = self.make(['progressdialog'])
        probe.step()
        probe.step()
        self.assertEqual(len([l for l in self.logs if 'open: progressdialog' in l]), 1)
        self.open[:] = []
        probe.step()
        self.assertTrue(any('open: none' in l for l in self.logs))

    def test_a_slow_screen_thread_is_reported(self):
        probe = self.make([], took=1.0)
        probe.step()
        self.assertTrue(any('screen thread took' in l for l in self.logs))

    def test_a_dialog_left_after_a_peer_attempt_is_closed_once(self):
        probe = self.make(['progressdialog'])
        self.home.setProperty('KodiIOS.P2PEnded', '1000.0')
        self.wall[0] = 1003.0
        probe.step()
        self.assertEqual(self.runs, [])                  # too soon: the next try or the player may still be taking it over
        self.wall[0] = 1008.0
        probe.step()
        probe.step()
        self.assertEqual(self.runs, ['Dialog.Close(progressdialog,true)'])

    def test_nothing_is_closed_while_a_card_owner_a_video_or_a_long_time_later(self):
        for owner, video, wall in (('1', False, 1010.0), ('', True, 1010.0), ('', False, 1500.0)):
            probe = self.make(['progressdialog'], owner=owner, video=video)
            self.home.setProperty('KodiIOS.P2PEnded', '1000.0')
            self.wall[0] = wall
            probe.step()
            self.assertEqual(self.runs, [], (owner, video, wall))

class Guard(unittest.TestCase):
    def test_a_silent_driver_has_its_progress_dialog_closed_once(self):
        home = {'KodiIOS.P2PActive': '100.000', 'KodiIOS.P2PBeat': '100.000'}
        class H:
            def getProperty(self, k): return home.get(k, '')
            def setProperty(self, k, v): home[k] = v
        ran, log, now = [], [], [110.0]
        probe = ui_probe.Probe(lambda x: '', lambda c: True, lambda: (1, 2), ran.append, H(), log.append, now=lambda: now[0])
        probe.guard(); self.assertEqual(ran, [])                       # 10 s of silence: still fine
        now[0] = 130.0; probe.guard()
        self.assertEqual(ran, ['Dialog.Close(progressdialog,true)']); self.assertEqual(home['KodiIOS.P2PActive'], '')
        probe.guard(); self.assertEqual(len(ran), 1); self.assertTrue(any('silent for 30 s' in x for x in log), log)


if __name__ == '__main__':
    unittest.main()

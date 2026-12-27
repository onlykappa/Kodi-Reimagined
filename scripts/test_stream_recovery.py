"""ISSUE-647: a debrid link that dies after a seek (range error / early end of file) is reopened once at the saved position, then with a fresh link, then one message. Never a loop."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import stream_recovery as r  # noqa: E402


def stamp(when):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(when)) + '.5'


class Rig(object):
    def __init__(self, reopen_ok=True, fresh_ok=True):
        self.calls, self.told, self.lines = [], [], []
        self.reopen_ok, self.fresh_ok = reopen_ok, fresh_ok
        self.rec = r.Recovery(self.reopen, self.fresh, self.told.append, self.lines.append)

    def reopen(self, position):
        self.calls.append(('same', int(position)))
        return self.reopen_ok

    def fresh(self, position):
        self.calls.append(('fresh', int(position)))
        return self.fresh_ok


class Steps(unittest.TestCase):
    def test_a_normal_stop_does_nothing(self):
        rig = Rig()
        self.assertEqual(rig.rec.ended(500, False), '')
        self.assertEqual((rig.calls, rig.told), ([], []))

    def test_a_lost_stream_is_reopened_once_at_the_last_position(self):
        rig = Rig()
        self.assertEqual(rig.rec.ended(1098.4, True), 'reopen')
        self.assertEqual(rig.calls, [('same', 1098)])

    def test_if_the_same_link_dies_again_a_fresh_link_is_tried_at_that_position(self):
        rig = Rig()
        rig.rec.ended(1098, True)
        self.assertEqual(rig.rec.ended(1101, True), 'fresh')
        self.assertEqual(rig.calls, [('same', 1098), ('fresh', 1101)])

    def test_when_the_fresh_link_fails_there_is_one_message(self):
        rig = Rig(fresh_ok=False)
        rig.rec.ended(1098, True)
        self.assertEqual(rig.rec.ended(1101, True), 'message')
        self.assertEqual(rig.told, [r.MESSAGE])

    def test_a_reopen_that_cannot_start_goes_straight_to_the_fresh_link(self):
        rig = Rig(reopen_ok=False)
        self.assertEqual(rig.rec.ended(60, True), 'fresh')
        self.assertEqual(rig.calls, [('same', 60), ('fresh', 60)])

    def test_it_never_loops(self):
        rig = Rig()
        for _ in range(3):
            rig.rec.ended(100, True)
        self.assertEqual(rig.rec.ended(100, True), 'spent')
        self.assertEqual(len(rig.calls), 2)
        self.assertEqual(rig.told, [])

    def test_a_broken_helper_never_raises_and_ends_in_the_message(self):
        def boom(position):
            raise OSError('x')
        told = []
        rec = r.Recovery(boom, boom, told.append)
        self.assertEqual(rec.ended(10, True), 'message')
        self.assertEqual(told, [r.MESSAGE])

    def test_nothing_of_an_address_reaches_the_log(self):
        rig = Rig()
        rig.rec.ended(10, True)
        rig.rec.ended(10, True)
        self.assertFalse(any('http' in line or 'debrid' in line for line in rig.lines))


class LogReader(unittest.TestCase):
    def test_range_error_and_early_eof_are_found_after_the_time(self):
        text = '\n'.join(['%s T:1 error <general>: CCurlFile::CReadState::FillBuffer: Requested range was not delivered by the server(33)' % stamp(1000),
                          "%s T:2 error <general>: CFileCache::Process - x source read didn't return any data before eof!" % stamp(1002)])
        self.assertTrue(r.failure_since(text, 995))
        self.assertTrue(r.failure_since(text, 1001.5))        # the later line counts
        self.assertFalse(r.failure_since(text, 1010))
        self.assertFalse(r.failure_since('nothing here', 0))
        self.assertFalse(r.failure_since(None, 0))


class WatcherRules(unittest.TestCase):
    URL = 'https://abc.debrid.it/dl?file=x'

    def make(self, fresh_ok=True, reopen_ok=True):
        self.t = [1000.0]
        self.calls, self.told, self.log_text = [], [], ''
        w = r.Watcher(lambda url, position: (self.calls.append(('same', int(position))), reopen_ok)[1],
                      lambda position: (self.calls.append(('fresh', int(position))), fresh_ok)[1],
                      self.told.append, lambda: self.log_text, now=lambda: self.t[0])
        return w

    def lose(self, w, position, at):
        self.t[0] = at
        self.log_text = '%s T:1 error <general>: CCurlFile::CReadState::FillBuffer: Requested range was not delivered by the server(33)' % stamp(at - 1)
        return w.stopped(False, position, 2400)

    def test_only_remote_links_are_watched(self):
        for url in ('http://127.0.0.1:18220/play', 'plugin://x/', '', 'smb://nas/a.mkv', 'http://localhost/a'):
            self.assertFalse(r.remote_link(url), url)
        self.assertTrue(r.remote_link(self.URL))
        w = self.make()
        w.started('http://127.0.0.1:1/x')
        self.assertEqual(self.lose(w, 100, 1010), '')

    def test_a_stop_without_a_failure_line_is_left_alone(self):
        w = self.make()
        w.started(self.URL)
        self.t[0] = 1100
        self.assertEqual(w.stopped(False, 500, 2400), '')
        self.assertEqual(self.calls, [])

    def test_an_old_failure_line_from_an_earlier_play_does_not_count(self):
        w = self.make()
        self.log_text = '%s T:1 error <general>: Requested range was not delivered by the server' % stamp(900)
        w.started(self.URL)
        self.t[0] = 1005
        self.assertEqual(w.stopped(False, 500, 2400), '')

    def test_the_end_of_the_video_is_not_a_lost_stream(self):
        w = self.make()
        w.started(self.URL)
        self.t[0] = 1010
        self.log_text = '%s T:1 error <general>: source read didn\'t return any data before eof!' % stamp(1009)
        self.assertEqual(w.stopped(True, 2390, 2400), '')

    def test_a_late_stop_long_after_the_failure_is_the_person_pressing_stop(self):
        w = self.make()
        w.started(self.URL)
        self.log_text = '%s T:1 error <general>: Requested range was not delivered by the server' % stamp(1001)
        self.t[0] = 1001 + r.WINDOW + 5
        self.assertEqual(w.stopped(False, 500, 2400), '')

    def test_three_steps_across_reopened_plays_and_no_loop(self):
        w = self.make()
        w.started(self.URL)
        self.assertEqual(self.lose(w, 1098, 1010), 'reopen')
        w.started(self.URL)                                   # the reopened play: the same Recovery carries on
        self.assertEqual(self.lose(w, 1100, 1030), 'fresh')
        w.started('https://def.debrid.it/dl?file=y')           # the fresh link plays
        self.assertEqual(self.lose(w, 1101, 1050), 'spent')
        self.assertEqual(self.calls, [('same', 1098), ('fresh', 1100)])
        self.assertEqual(self.told, [])

    def test_a_fresh_link_that_cannot_be_found_ends_in_the_message(self):
        w = self.make(fresh_ok=False)
        w.started(self.URL)
        self.lose(w, 1098, 1010)
        w.started(self.URL)
        self.assertEqual(self.lose(w, 1100, 1030), 'message')
        self.assertEqual(self.told, [r.MESSAGE])

    def test_a_new_play_starts_a_new_recovery(self):
        w = self.make()
        w.started(self.URL)
        self.lose(w, 10, 1010)
        w.started(self.URL)
        self.lose(w, 10, 1020)                                # fresh
        w.stopped(False, 5, 2400)                             # normal stop clears the pending step
        w.started('https://zzz.debrid.it/dl?file=new')        # a different play later
        self.assertEqual(self.lose(w, 50, 1100), 'reopen')    # starts over


class ServiceWiring(unittest.TestCase):
    def test_the_service_connects_the_watcher_to_kodi_play_events(self):
        svc = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        for text in ('stream_recovery.Watcher(reopen,fresh,tell,log_tail,log=log)', "method=='Player.OnAVStart'", "method=='Player.OnStop'", 'ios_continue.own_url(entry)',
                     'recovery_monitor=recovery_wiring()'):
            self.assertIn(text, svc)
        compile(svc, 'service.py', 'exec')           # the inserted block is valid Python

    def test_the_wiring_is_not_a_polling_loop(self):
        svc = (ROOT / 'migration/bundled-bootstrap/service.py').read_text()
        block = svc[svc.index('def recovery_wiring'):svc.index('recovery_monitor=recovery_wiring()')]
        self.assertNotIn('while ', block)
        self.assertNotIn('waitForAbort', block)


if __name__ == '__main__':
    unittest.main()

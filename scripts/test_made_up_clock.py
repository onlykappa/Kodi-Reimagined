"""The made-up clock of the tests (made_up_clock.py): it jumps only when everybody waits, whatever they wait with."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import made_up_clock
import queue
import threading
import time
import unittest
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait


def kept(clock=time.monotonic):
    return clock()


class MadeUpClock(unittest.TestCase):
    def setUp(self):
        self.real = made_up_clock._REAL['monotonic']()
        self.clock = made_up_clock.Clock().start()
        self.addCleanup(lambda: self.assertLess(made_up_clock._REAL['monotonic']() - self.real, 30))      # hours in the tests below
        self.addCleanup(self.clock.stop)

    def test_sleepers_wake_in_their_order_and_the_time_is_exact(self):
        began, woke = time.monotonic(), []
        threads = [threading.Thread(target=lambda s=s: (time.sleep(s), woke.append((s, round(time.monotonic() - began, 3))))) for s in (3600, 60, 600)]
        [thread.start() for thread in threads]
        [thread.join() for thread in threads]
        self.assertEqual(woke, [(60, 60), (600, 600), (3600, 3600)])

    def test_the_time_stands_still_while_a_thread_works(self):
        began, done = time.monotonic(), []

        def works():
            made_up_clock._REAL['sleep'](.3)      # a busy PC: really away, not waiting
            done.append(time.monotonic() - began)
        threading.Thread(target=works).start()
        time.sleep(.01)
        self.assertAlmostEqual(done[0], 0, 3)

    def test_events_queues_joins_and_locks_keep_their_limit(self):
        never, lock = threading.Event(), threading.Lock()
        lock.acquire()
        thread = threading.Thread(target=never.wait, daemon=True)
        thread.start()
        for limit, waits in ((100, lambda: never.wait(100)), (200, lambda: self.assertRaises(queue.Empty, queue.Queue().get, timeout=200)), (300, lambda: thread.join(300)),
                             (400, lambda: self.assertFalse(lock.acquire(timeout=400)))):
            began = time.monotonic()
            waits()
            self.assertAlmostEqual(time.monotonic() - began, limit, 3)
        never.set()
        thread.join()
        self.assertFalse(thread.is_alive())

    def test_a_pool_and_a_default_kept_before_the_clock(self):
        began = kept()
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(time.sleep, s) for s in (50, 5, 5)]
            done, left = wait(jobs, timeout=60, return_when=FIRST_COMPLETED)
            self.assertEqual((done, round(kept() - began, 3)), ({jobs[1]}, 5))
            wait(jobs, timeout=20)
            self.assertAlmostEqual(kept() - began, 25, 3)
        self.assertAlmostEqual(kept() - began, 50, 3)

    def test_code_that_only_looks_at_the_clock_gets_to_its_end(self):
        end = time.monotonic() + .01
        while time.monotonic() < end:
            pass

    def test_a_thread_that_is_refused_is_not_waited_for(self):
        start = threading.Thread.start
        with self.assertRaises(RuntimeError):
            thread = threading.Thread(target=int)
            start(thread)
            start(thread)
        time.sleep(5)


class After(unittest.TestCase):
    def test_a_wait_that_is_left_over_ends_and_the_real_time_is_back(self):
        ended = []
        with made_up_clock.Clock():
            gate = threading.Event()
            thread = threading.Thread(target=lambda: ended.append(gate.wait(1000)), daemon=True)
            thread.start()
            time.sleep(1)
        thread.join(30)
        self.assertEqual(ended, [False])
        self.assertLess(abs(time.monotonic() - made_up_clock._REAL['monotonic']()), 5)
        self.assertFalse(gate.wait(.05))


if __name__ == '__main__':
    unittest.main()

"""The background loop goes on after a name lookup that never answers (PC sleep, 2026-12-23), and nothing is done twice."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import socket
import sys
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load('lookup_guard', 'migration/windows/service.kodi.windows.bootstrap/lookup_guard.py')
FOUND = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 9))]


class Sleeping:
    """getaddrinfo that never answers the first `times` lookups."""
    def __init__(self, times):
        self.times, self.asked, self.wake = times, 0, threading.Event()

    def __call__(self, host, *args, **kwargs):
        self.asked += 1
        if self.asked <= self.times:
            self.wake.wait(30)
        return FOUND


class Lookups(unittest.TestCase):
    def test_a_stuck_lookup_is_given_up_and_the_next_one_works(self):
        real, said = Sleeping(1), []
        self.addCleanup(real.wake.set)
        look = guard.Lookup(real, said.append, limit=.05)
        with self.assertRaises(OSError):            # what every caller already treats as "no internet"
            look('api.example.org', 443)
        self.assertEqual(look('other.example.org', 443), FOUND)
        self.assertEqual((len(said), look.behind), (1, 1))
        self.assertNotIn('example', said[0])
        real.wake.set()
        for _ in range(100):
            if not look.behind:
                break
            time.sleep(.01)
        self.assertEqual(look.behind, 0)
        self.assertEqual(look('api.example.org', 443), FOUND)      # it answered, though late

    def test_answers_and_errors_pass_through(self):
        self.assertEqual(guard.Lookup(lambda host, port, **more: (host, port, more))('a.example', 80, type=1), ('a.example', 80, {'type': 1}))

        def none(*args):
            raise socket.gaierror(11001, 'getaddrinfo failed')
        with self.assertRaises(socket.gaierror) as raised:
            guard.Lookup(none)('a.example', 80)
        self.assertEqual(raised.exception.errno, 11001)

    def test_numbers_need_no_thread(self):
        me = []
        look = guard.Lookup(lambda *args: me.append(threading.current_thread()))
        for host in ('127.0.0.1', '::1', 'fe80::1%4', b'10.0.0.1', None, ''):
            look(host, 80)
        self.assertEqual(set(me), {threading.current_thread()})

    def test_left_behind_lookups_have_an_end(self):
        real, now = Sleeping(99), [0]
        self.addCleanup(real.wake.set)
        look = guard.Lookup(real, limit=.01, clock=lambda: now[0])
        with mock.patch.object(guard, 'STUCK', 8):
            for number in range(28):
                self.assertRaises(OSError, look, 'a%d.example' % number, 80)
            self.assertEqual(real.asked, 8)
            now[0] = guard.REST + 1
            self.assertRaises(OSError, look, 'a.example', 80)
            self.assertEqual(real.asked, 9)

    def test_the_first_answer_after_a_long_hole_ends_the_refusals(self):
        """No new start of the app is needed: one name every few seconds is still asked, and when it answers all names work again."""
        wake, now = threading.Event(), [0]
        self.addCleanup(wake.set)
        look = guard.Lookup(lambda host, port: wake.wait(99) if host.startswith('a') else 'here', limit=.01, clock=lambda: now[0])
        with mock.patch.object(guard, 'STUCK', 8):
            for number in range(8):
                self.assertRaises(OSError, look, 'a%d.example' % number, 80)
            self.assertRaises(OSError, look, 'b.example', 80)
            now[0] += guard.REST + 1
            look.limit = 5
            self.assertEqual([look('%s.example' % name, 80) for name in 'bcdefg'], ['here'] * 6)
            self.assertEqual(look.behind, 0)
            wake.set()      # the old ones come back late: they are not counted off a second time
            time.sleep(.2)
            self.assertEqual(look.behind, 0)

    def test_one_search_that_hits_a_hole_in_the_network_leaves_the_other_names_alone(self):
        """Laptop, 2026-12-30: 12 of 25 names asked at once hung for good; from then on every page's search said offline, though the network was back."""
        hung, asked, wake = {'site%d.example' % n for n in range(12)}, [], threading.Event()
        self.addCleanup(wake.set)

        def real(host, port):
            asked.append(host)
            if host in hung:
                wake.wait(30)
            return FOUND
        now = [0]
        look = guard.Lookup(real, limit=.1, clock=lambda: now[0])
        got = {}

        def go(name):
            try:
                got[name] = look(name, 443)
            except OSError:
                got[name] = None

        def search():
            got.clear()
            asked.clear()
            all_ = [threading.Thread(target=go, args=('site%d.example' % n,)) for n in range(25)]
            [one.start() for one in all_]
            [one.join(10) for one in all_]
            return sum(1 for value in got.values() if value)
        self.assertEqual(search(), 13)
        self.assertEqual(look.behind, 12)
        self.assertEqual((search(), len(asked)), (13, 13))      # the twelve cost no time and no thread now
        now[0] += guard.PAUSE + 1
        hung.clear()                                            # the network is back; the old twelve still hang
        self.assertEqual(search(), 25)
        self.assertEqual((look.behind, look.pauses), (12, {}))

    def test_a_name_that_keeps_hanging_is_asked_less_and_less(self):
        real, now, tries = Sleeping(99), [0], []
        self.addCleanup(real.wake.set)
        look = guard.Lookup(real, limit=.01, clock=lambda: now[0])
        for second in range(0, 1200, 10):
            now[0], before = second, real.asked
            self.assertRaises(OSError, look, 'A.example' if second % 20 else 'a.example', 80)
            if real.asked > before:
                tries.append(second)
        self.assertEqual(tries, [0, 10, 20, 40, 80, 160, 320, 620, 920])

    def test_several_that_hang_together_count_once(self):
        real, now = Sleeping(6), [0]
        self.addCleanup(real.wake.set)
        look = guard.Lookup(real, limit=.1, clock=lambda: now[0])
        all_ = [threading.Thread(target=lambda: self.assertRaises(OSError, look, 'photos.example', 443)) for _ in range(6)]
        [one.start() for one in all_]
        [one.join(10) for one in all_]
        self.assertEqual((look.behind, look.pauses['photos.example']), (6, [guard.PAUSE, guard.PAUSE]))

    def test_every_web_request_goes_through_it_once_installed(self):
        real = Sleeping(1)
        self.addCleanup(real.wake.set)
        with mock.patch.object(socket, 'getaddrinfo', real):
            look = guard.install()
            look.limit = .05
            self.assertIs(guard.install(), look)
            with self.assertRaises(OSError):
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://a.example/', timeout=5)
        self.assertEqual((real.asked, look.behind), (1, 1))


class Loop(unittest.TestCase):
    def test_the_worker_goes_on_by_itself_and_uploads_each_file_once(self):
        """The Windows supervisor with an upload loop of the shared kind: one lock, one queue, retries after a failure."""
        runtime = load('win_runtime_lookup', 'migration/windows/service.kodi.windows.bootstrap/runtime.py')
        real, sent, running, most = Sleeping(2), [], [0], [0]
        self.addCleanup(real.wake.set)
        look, queue, held, stop = guard.Lookup(real, limit=.05), ['a', 'b', 'c'], threading.Lock(), threading.Event()

        class Monitor:
            abortRequested = staticmethod(stop.is_set)
            waitForAbort = staticmethod(lambda seconds: stop.wait(min(seconds, .01)))

        def uploads():
            running[0] += 1
            most[0] = max(most[0], running[0])
            try:
                while not stop.is_set():
                    with held:
                        if queue:
                            look('upload.example', 443)
                            sent.append(queue.pop(0))
                    stop.wait(.005)
            finally:
                running[0] -= 1
        short = mock.patch.object(guard, 'PAUSE', .01)
        short.start()
        self.addCleanup(short.stop)
        workers = runtime.Supervisor(Monitor, lambda states: None, lambda text: None)
        workers.start('uploads', uploads)
        end = time.monotonic() + 10
        while len(sent) < 3 and time.monotonic() < end:
            time.sleep(.01)
        real.wake.set()                       # the PC answers the old lookups at last: nothing more may come of them
        time.sleep(.1)
        stop.set()
        workers.threads[0].join(5)
        self.assertEqual((sent, most[0]), (['a', 'b', 'c'], 1))
        self.assertEqual(real.asked, 5)       # two given up, one for each file

    def test_the_service_installs_it_before_its_workers(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertLess(text.index('lookup_guard.install('), text.index('runtime.run(root,profile'))
        self.assertNotIn('lookup_guard', (shared_files.BOOT / 'service.py').read_text(encoding='utf-8'))      # the phone stays as it is


if __name__ == '__main__':
    unittest.main()

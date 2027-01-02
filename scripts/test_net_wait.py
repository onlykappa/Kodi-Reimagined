import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('net_wait', shared_files.LIB / 'net_wait.py')
nw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nw)


class NetTests(unittest.TestCase):
    def setUp(self):
        self.now, self.online, self.asked, self.waits, self.answer, self.probes = 0.0, True, [], [], ['a title'], 0

    def net(self):
        def fetch(url):
            self.asked.append(url)
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

        def wait(seconds):
            self.waits.append(seconds)
            self.now += seconds
            return False

        def probe():
            self.probes += 1
            return self.online
        return nw.Net(fetch, wait, bool, probe, clock=lambda: self.now)

    def test_nothing_changes_while_all_is_well(self):
        net = self.net()
        self.assertEqual(net.fetch('u'), ['a title'])
        self.assertFalse(net.wait(600))
        self.assertEqual((self.waits, self.probes), ([600], 0))

    def test_a_list_that_hangs_without_internet_is_not_marked_stuck(self):
        net, self.online, self.answer = self.net(), False, TimeoutError('no answer in 90 s')
        with self.assertRaises(RuntimeError) as caught:
            net.fetch('u')
        self.assertNotIsInstance(caught.exception, TimeoutError)

    def test_a_list_that_hangs_with_internet_still_is(self):
        net, self.answer = self.net(), TimeoutError('no answer in 90 s')
        with self.assertRaises(TimeoutError):
            net.fetch('u')
        net.wait(600)
        self.assertEqual(self.waits, [600])

    def test_the_other_lists_are_not_asked_while_it_is_gone(self):
        net, self.online, self.answer = self.net(), False, []
        for url in 'abc':
            with self.assertRaises(RuntimeError):
                net.fetch(url)
        self.assertEqual(self.asked, ['a'])

    def test_the_wait_ends_when_the_internet_is_back(self):
        net, self.online, self.answer = self.net(), False, []
        with self.assertRaises(RuntimeError):
            net.fetch('a')
        steps = []
        net._wait = lambda s: (steps.append(s), setattr(self, 'now', self.now + s), setattr(self, 'online', len(steps) >= 3))[0] and False
        self.assertFalse(net.wait(600))
        self.assertEqual(steps, [30, 30, 30])
        self.answer = ['a title']
        self.assertEqual(net.fetch('a'), ['a title'])

    def test_a_list_missed_in_the_middle_of_a_look_is_asked_again_soon(self):
        net, self.online, self.answer = self.net(), False, []
        with self.assertRaises(RuntimeError):
            net.fetch('a')
        self.online, self.answer = True, ['a title']
        net.wait(1)                                  # the pause between two lists: the internet is back
        self.assertEqual(net.fetch('b'), ['a title'])
        net.wait(1)
        self.waits.clear()
        self.assertFalse(net.wait(600))
        self.assertEqual(self.waits, [nw.AGAIN])
        self.waits.clear()
        net.wait(600)                                # once: then the usual ten minutes
        self.assertEqual(self.waits, [600])

    def test_an_empty_list_with_internet_is_the_lists_own_affair(self):
        net, self.answer = self.net(), []
        self.assertEqual(net.fetch('u'), [])
        self.assertFalse(net.down)

    def test_kodi_ending_ends_the_wait(self):
        net = self.net()
        net.down, self.online = True, False
        net._wait = lambda s: True
        self.assertTrue(net.wait(600))

    def test_the_cache_uses_it(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py').read_text(encoding='utf-8')
        self.assertIn('fetch=net.fetch, wait=net.wait', text)

    def test_the_phone_uses_it_too(self):
        text = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        self.assertIn('net=net_wait.Net(bounded(fetch),monitor.waitForAbort,', text)
        self.assertRegex(text, r'fetch=net\.fetch,\s*wait=net\.wait')


if __name__ == '__main__':
    unittest.main()

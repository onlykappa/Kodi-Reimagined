"""Back while a film is looked for: our Play answers Kodi at once (let_go.py). On 2026-12-31 one was still busy 32 s after it was cancelled, and Kodi stood still for good. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import sys
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
if str(shared_files.LIB) not in sys.path:
    sys.path.insert(0, str(shared_files.LIB))
import let_go  # noqa: E402


class Kodi:
    """One Home window, one plugin module: what Kodi was answered, and when."""
    def __init__(self):
        self.values, self.said, self.began = {}, [], time.monotonic()
        self.setResolvedUrl = self.real = lambda handle, good, item: self.said.append((handle, good, time.monotonic() - self.began))

    Window = lambda self, number: self
    ListItem = staticmethod(lambda **more: 'nothing')
    getProperty = lambda self, name: self.values.get(name, '')
    setProperty = lambda self, name, value: self.values.__setitem__(name, value)
    clearProperty = lambda self, name: self.values.pop(name, None)

    def run(self, work, abort=lambda: False, on=True, **more):
        return let_go.run(work, 7, self, self, abort, on=on, **more)

    def back(self, after=.2):
        """The person presses Back; what held_back.py does with it."""
        told = []
        threading.Timer(after, lambda: told.append(let_go.hand_over(self, lambda seconds: time.sleep(seconds)))).start()
        return told


class LetGo(unittest.TestCase):
    def setUp(self):
        self.kodi = Kodi()

    def test_the_work_runs_to_its_end_in_one_thread_and_answers_kodi_once(self):
        def work():
            self.assertTrue(self.kodi.getProperty(let_go.RUNS))
            self.kodi.setResolvedUrl(7, True, 'film')
            self.assertFalse(self.kodi.getProperty(let_go.RUNS))      # Back is Kodi's own again
            self.kodi.setResolvedUrl(7, False, 'twice')
            return threading.current_thread().name
        self.assertEqual(self.kodi.run(work), 'play')
        self.assertEqual([one[:2] for one in self.kodi.said], [(7, True)])
        self.assertIs(self.kodi.setResolvedUrl, self.kodi.real)
        with self.assertRaises(ValueError):
            self.kodi.run(lambda: int('x'))
        self.assertEqual(self.kodi.values, {})

    def test_a_play_that_ends_is_not_held_up(self):
        for _ in range(20):
            self.kodi.run(lambda: None)
        self.assertLess(time.monotonic() - self.kodi.began, 0.4)

    def test_back_is_answered_at_once_though_the_work_is_stuck(self):
        stuck, freed, late = threading.Event(), [], []

        def work():
            left = let_go.ended()
            stuck.wait(20)
            late.append(left())
            self.kodi.setResolvedUrl(7, True, 'film')      # its answer comes too late: it ends here
            late.append('went on')
        told = self.kodi.back()
        self.assertIsNone(self.kodi.run(work, free=lambda: freed.append(1)))
        self.assertLess(time.monotonic() - self.kodi.began, 1)
        time.sleep(.2)
        self.assertEqual((told, freed, [one[:2] for one in self.kodi.said], self.kodi.values), ([True], [1], [(7, False)], {}))
        let_go.run(lambda: self.assertFalse(let_go.ended()()), 8, self.kodi, self.kodi, lambda: False, on=True)      # the next film in the same Python
        stuck.set()
        time.sleep(.2)
        self.assertEqual((late, len(self.kodi.said)), ([True], 1))

    def test_back_that_comes_when_nothing_is_waited_for_stays_kodis(self):
        self.assertFalse(let_go.hand_over(self.kodi, self.fail))
        self.kodi.setProperty(let_go.RUNS, 'a play that hangs')
        self.assertFalse(let_go.hand_over(self.kodi, lambda seconds: None, seconds=.2))
        self.assertEqual(self.kodi.getProperty(let_go.END), '')      # it is not taken by the next one

    def test_a_cancel_by_kodi_itself_ends_the_script(self):
        stuck = threading.Event()
        self.addCleanup(stuck.set)
        def work():
            stuck.wait(20)
            self.kodi.setResolvedUrl(7, False, 'late')
        self.kodi.run(work, abort=lambda: True)
        self.assertLess(time.monotonic() - self.kodi.began, 1)
        self.assertEqual(self.kodi.values, {})
        self.kodi.setProperty(let_go.RUNS, 'the next play')
        stuck.set()
        time.sleep(.2)
        self.assertEqual(self.kodi.getProperty(let_go.RUNS), 'the next play')

    def test_the_phones_and_a_play_kodi_does_not_wait_for_run_as_before(self):
        here = lambda: threading.current_thread() is threading.main_thread()
        self.assertTrue(self.kodi.run(here, on=False))
        self.assertTrue(let_go.run(here, -1, self.kodi, self.kodi, self.fail, on=True))


class Mark(unittest.TestCase):
    """The next film is not ignored because the cancelled one is still stuck."""
    def test_free(self):
        import own_play
        values = {}
        window = types.SimpleNamespace(getProperty=lambda name: values.get(name, ''), setProperty=values.__setitem__)
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda number: window)}):
            mine, release = own_play.hold()
            self.assertTrue(mine)
            self.assertFalse(own_play.hold()[0])
            own_play.free()
            mine, second = own_play.hold(clock=lambda: time.time() + .5)
            self.assertTrue(mine)
            release()      # the first one's end comes late: the second one's mark stays
            self.assertFalse(own_play.hold()[0])
            second()
            self.assertEqual((values[own_play.GUARD], own_play.HELD), ('', []))
            own_play.free()


class Route(unittest.TestCase):
    def test_every_play_of_ours_goes_through_it(self):
        with open(shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/default.py', encoding='utf-8') as handle:
            text = handle.read()
        route = text[text.index("params.get('action')=='own_play'"):text.index("params.get('action')=='library_refresh'")]
        self.assertIn('let_go.run(play,handle,xbmcplugin,xbmcgui,xbmc.Monitor().abortRequested', route)
        self.assertLess(route.index('def play():'), route.index('fast_stream('))
        self.assertLess(route.index('own_play.main(argv)'), route.index('let_go.run('))
        with open(shared_files.LIB / 'own_play.py', encoding='utf-8') as handle:
            self.assertIn('aborted() or given_up() or outdated()', handle.read())


if __name__ == '__main__':
    unittest.main()

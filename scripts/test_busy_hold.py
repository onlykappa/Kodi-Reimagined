"""The loading circle stays while the Download page waits for the episode list (owner, 2026-11-30). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
import busy_hold as bh  # noqa: E402
import busy_watchdog as bw  # noqa: E402


class Window:
    def __init__(self):
        self.p = {}

    def setProperty(self, k, v):
        self.p[k] = v

    def getProperty(self, k):
        return self.p.get(k, '')

    def clearProperty(self, k):
        self.p.pop(k, None)


class Hold(unittest.TestCase):
    def test_a_fresh_hold_counts_and_expires_by_itself(self):
        w = Window()
        self.assertFalse(bh.held(w))
        bh.hold(w, now=100)
        self.assertTrue(bh.held(w, now=150))
        self.assertFalse(bh.held(w, now=100 + bh.MAX + 1))
        bh.hold(w, now=100)
        bh.release(w)
        self.assertFalse(bh.held(w, now=101))

    def test_the_watchdog_leaves_a_held_circle_alone(self):
        w = Window()
        closed, clock = [], [0.0]
        dog = bw.Watchdog(lambda name: name == 'busydialognocancel', lambda: bh.held(w, now=clock[0]), closed.append, clock=lambda: clock[0])
        bh.hold(w, now=0)
        for t in (0, 3, 10, 40):
            clock[0] = t
            dog.tick()
        self.assertEqual(closed, [])
        clock[0] = 200       # the hold ran out (a page that crashed): the circle goes
        dog.tick()
        clock[0] = 203
        dog.tick()
        self.assertEqual(closed, ['busydialognocancel'])

    def play_ends(self, kind, meanwhile=None, stamp='5.0'):
        """own_play.main with a play that ends in `kind` -> the circles it closed."""
        from types import SimpleNamespace as NS
        from unittest import mock
        import own_play
        w, ran = Window(), []
        if stamp:
            w.setProperty(bh.KEY, stamp)

        def work(argv, deps):
            if meanwhile:
                w.setProperty(bh.KEY, meanwhile)
            if kind == 'error':
                raise OSError('x')
            return NS(kind=kind) if kind else None
        fakes = {'xbmc': NS(executebuiltin=ran.append, getCondVisibility=lambda t: False), 'xbmcgui': NS(Window=lambda i: w), 'xbmcplugin': NS(), 'tv_busy': NS(blocks=lambda title: False)}
        with mock.patch.dict(sys.modules, fakes), mock.patch.object(own_play, '_main', work), mock.patch.object(own_play, 'hold', lambda deps, values=None: (True, lambda: None)):
            try:
                own_play.main(['plugin://x/', '-1', '?action=own_play&type=movie&tmdb=1'])
            except OSError:
                self.assertEqual(kind, 'error')
        self.assertEqual(w.getProperty(bh.KEY), '')
        return [text for text in ran if text.startswith('Dialog.Close')]

    def test_a_play_that_ends_with_nothing_takes_the_circle_of_its_tap_along(self):
        import own_pipeline as o
        gone = ['Dialog.Close(busydialognocancel,true)']
        for kind in (o.CANCELED, o.NONE, o.FAILED, o.NO_SERVICE, None, 'error'):
            self.assertEqual(self.play_ends(kind), gone, kind)
        self.assertEqual(self.play_ends(o.PLAY), [])                          # linger closes it when the picture is there
        self.assertEqual(self.play_ends(o.CANCELED, meanwhile='9.0'), [])     # the next film's circle
        self.assertEqual(self.play_ends(o.CANCELED, stamp=''), [])            # no circle from a Stream tap

    def test_the_download_page_and_the_service_use_it(self):
        self.assertIn('busy_hold', (BOOT / 'download.py').read_text())
        self.assertIn("__import__('busy_hold').held", (BOOT / 'service.py').read_text())
        page = (BOOT / 'download.py').read_text()
        a = page.index("'directory':dl.season_path(tmdb,season),'media':'video','properties':['episode','title']}")
        self.assertIn('waiting(True)', page[a - 400:a])


class StreamKeepsTheCircle(unittest.TestCase):
    """Owner log 2f68d184: the circle was closed 0.3 s after the Stream pick and the list stayed live for the 4-6 s of the search."""
    def test_the_stream_pick_holds_the_circle_and_own_play_lets_go(self):
        pick = (ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py').read_text()
        self.assertIn("home.setProperty('%s'" % bh.KEY, pick)
        self.assertIn("if kind_of(item)=='own':", pick)
        play = (BOOT / 'resources/lib/own_play.py').read_text()
        main = play[play.index('def main(argv, deps=None):'):]
        self.assertIn('busy_hold.release(xbmcgui.Window(10000))', main[:main.index('CACHE_ROUTE = True')])

    def test_the_stamp_set_by_the_pick_lets_go_by_itself_after_30_seconds(self):
        class W:
            p = {}
            def getProperty(self, k):return self.p.get(k, '')
        w = W()
        w.p[bh.KEY] = str(1000 - 60)
        self.assertTrue(bh.held(w, now=1000 + 29))
        self.assertFalse(bh.held(w, now=1000 + 31))

    def test_a_held_circle_is_not_closed_by_the_watchdog(self):
        closed = []
        dog = bw.Watchdog(lambda name: name == 'busydialognocancel', lambda: True, closed.append)   # active_video() is the service's "something is held" check
        for _ in range(5):
            dog.tick()
        self.assertEqual(closed, [])


if __name__ == '__main__':
    unittest.main()

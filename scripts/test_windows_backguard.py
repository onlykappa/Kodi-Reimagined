import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import back_guard as bg  # noqa: E402

TMDB = 'plugin://plugin.video.themoviedb.helper/'
SHOW = TMDB + '?info=seasons&tmdb_type=tv&tmdb_id=1'
EPS = TMDB + '?info=episodes&tmdb_type=tv&tmdb_id=1&season=1'


class BackGuard(unittest.TestCase):
    def test_back_from_episodes_returns_to_the_show_page(self):
        g = bg.Guard()
        self.assertIsNone(g.step(True, SHOW, 0))
        self.assertIsNone(g.step(True, EPS, 1))
        self.assertEqual(g.step(True, TMDB, 2), ('update', SHOW, 'plugin.video.themoviedb.helper'))

    def test_root_with_nothing_before_goes_home(self):
        g = bg.Guard()
        self.assertEqual(g.step(True, TMDB, 0), ('home', None, 'plugin.video.themoviedb.helper'))

    def test_other_add_on_roots_are_left_alone(self):
        g = bg.Guard()
        self.assertIsNone(g.step(True, 'plugin://plugin.video.umbrella/', 0))

    def test_leaving_the_videos_window_clears_the_trail(self):
        g = bg.Guard()
        g.step(True, SHOW, 0)
        g.step(False, '', 1)
        self.assertEqual(g.step(True, TMDB, 5)[0], 'home')

    def test_a_root_that_keeps_coming_back_does_not_loop(self):
        g = bg.Guard()
        g.step(True, SHOW, 0)
        g.step(True, EPS, 0.5)
        self.assertEqual(g.step(True, TMDB, 1)[0], 'update')
        self.assertIsNone(g.step(True, TMDB, 1.2))

    def test_run_logs_and_acts(self):
        class X:
            def __init__(s):
                s.paths = [SHOW, EPS, TMDB]
                s.cmds = []
            def getCondVisibility(s, n):
                return 'IsUpdating' not in n
            def getInfoLabel(s, n):
                if n == 'Container.NumItems':
                    return '5'
                return s.paths.pop(0) if s.paths else TMDB
            def executebuiltin(s, c):
                s.cmds.append(c)

        class M:
            n = 0
            def waitForAbort(s, t):
                s.n += 1
                return s.n > 4
        x, lines = X(), []
        ticks = iter(range(10, 100, 2))                     # two seconds a look: each list is seen long enough to count
        x.paths = [p for p in x.paths[:2] for _ in (0, 1)] + x.paths[2:]
        M.n = -1
        bg.run(x, M(), lines.append, clock=lambda: next(ticks))
        self.assertEqual(len(lines), 1)
        self.assertNotIn('tmdb_id', lines[0])
        self.assertTrue(x.cmds[0].startswith('Container.Update(' + SHOW))


if __name__ == '__main__':
    unittest.main()

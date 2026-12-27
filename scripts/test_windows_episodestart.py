import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import episode_start as es  # noqa: E402


class FirstUnwatched(unittest.TestCase):
    def test_picks_the_first_row_without_a_play_count(self):
        self.assertEqual(es.first_unwatched(['1', '2', '', '0']), 2)
        self.assertEqual(es.first_unwatched(['0', '1']), 0)

    def test_all_watched_or_empty_stays_on_row_one(self):
        self.assertEqual(es.first_unwatched(['1', '3']), 0)
        self.assertEqual(es.first_unwatched([]), 0)

    def test_run_brings_a_remembered_cursor_back_to_row_one_and_logs_numbers_only(self):
        class X:
            cmds = []
            def getCondVisibility(s, n):
                return not ('IsUpdating' in n)
            def getInfoLabel(s, n):
                if n.endswith('NumItems'):
                    return '5'
                if n.endswith('CurrentItem'):
                    return '4'                  # Kodi remembered row 4 from an earlier visit
                if n.endswith('FolderPath'):
                    return 'plugin://x/?tmdb_id=9'
                return '1' if int(n.split('(')[2].split(')')[0]) < 3 else '0'
            def executebuiltin(s, c):
                s.cmds.append(c)

        class M:
            n = 0
            def waitForAbort(s, t):
                s.n += 1
                return s.n > 4
        x, lines = X(), []
        es.run(x, M(), lines.append)
        self.assertEqual(x.cmds, ['Control.Move(60,-3)'])
        self.assertEqual(lines, ['Kodi Windows episodes: 5 rows, opened on row 1 (was 4), first unwatched row 4'])


if __name__ == '__main__':
    unittest.main()

"""ISSUE-702: a Sports page's first frame never waits for ESPN, whatever the age of the saved answer (iPhone 7 log bcaeff06: four hub opens took 5-6 s)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
import sports_espn as e  # noqa: E402
import sports_provider as sp  # noqa: E402


def snapshot(age):
    now = int(time.time())
    return {'at': now - age, 'live': [], 'finished': 0, 'leagues': [{'code': 'NBA', 'name': 'NBA', 'sport': 'basketball', 'live': 0, 'next': now + 3600}],
            'upcoming': [{'id': '1', 'start': now + 3600, 'league': 'NBA', 'sport': 'basketball', 'home': 'a', 'away': 'b'}]}


def provider(age, calls):
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, 's.json')
    with open(path, 'w') as handle:
        json.dump(snapshot(age), handle)

    def fetch(url, timeout=8):
        calls.append(url)
        raise OSError('down')
    p = e.EspnProvider(snapshot_path=path)
    p.fetch = fetch
    p.ttl = 8   # what the phone's provider uses (sports_hybrid.TTL)
    return p


class SavedFirstFrame(unittest.TestCase):
    def test_the_first_frame_does_not_load_what_only_a_request_to_espn_needs(self):
        """PC, 2026-12-30: the provider took 1.2-1.8 s of every opening of Sports, three quarters of it Python's web library, which the saved answer never uses."""
        import subprocess
        code = ('import sys; sys.path[:0] = [%r, %r]; import sports_provider as p, sports_logos, sports_rows; sports_logos.saved_crests(%r, ["https://a.espncdn.com/x.png"]); p._snapshot_path = lambda: %r; p.get().has_answer(); '
                'print([n for n in ("urllib.request", "http.client", "email", "concurrent.futures", "uuid") if n in sys.modules])')
        out = subprocess.run([sys.executable, '-B', '-c', code % (str(shared_files.LIB), str(shared_files.BOOT), tempfile.mkdtemp(), os.path.join(tempfile.mkdtemp(), 'none.json'))], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.stdout.strip(), '[]', out.stderr[-600:])

    def test_with_nothing_saved_the_window_does_not_wait_for_the_provider(self):
        from unittest.mock import patch
        import importlib.util
        spec = importlib.util.spec_from_file_location('sports_hub_page', str(Path(str(shared_files.BOOT)) / 'sports.py'))
        sports = importlib.util.module_from_spec(spec)      # by its path: the PC's drawing folder has a sports.py too
        spec.loader.exec_module(sports)
        asked = []
        folder = tempfile.mkdtemp()
        with patch.object(sp, '_snapshot_path', lambda: os.path.join(folder, 's.json')), patch.object(sp, '_real', [None]), patch.object(sp, 'get', lambda: asked.append(1)), \
                patch.dict(os.environ, {'KODI_IOS_SPORTS': ''}):
            self.assertTrue(sp.nothing_saved())
            self.assertFalse(sports.draw_first(object(), sp))
            self.assertEqual(asked, [])
            Path(folder, 's.json').write_text('{}')
            self.assertFalse(sp.nothing_saved())
            sports.draw_first(object(), sp)
            self.assertEqual(asked, [1])

    def test_the_gap_existed(self):
        calls = []
        p = provider(20, calls)   # older than the phone's 8 s reuse time, younger than the service's 45 s
        p.overview()
        p.upcoming_games()
        self.assertTrue(calls, 'without saved_only the second read asks ESPN (the bug)')

    def test_saved_only_never_asks_espn(self):
        for age in (3, 20, 44, 60, 400):
            calls = []
            p = provider(age, calls)
            p._refresh_later = lambda: None      # the by-design background refresh runs on its own thread and raced this assertion (flaky on CI, build 1099): the reads themselves are what is checked
            with sp.saved_only(p):
                p.overview()
                self.assertEqual(len(p.upcoming_games()), 1)
            self.assertEqual(calls, [], 'age %d' % age)

    def test_reads_after_the_first_frame_fetch_again(self):
        calls = []
        p = provider(20, calls)
        with sp.saved_only(p):
            p.overview()
        self.assertFalse(p.saved_only)

    def test_a_provider_without_it_is_left_alone(self):
        with sp.saved_only(object()) as held:
            self.assertIsNotNone(held)


if __name__ == '__main__':
    unittest.main()

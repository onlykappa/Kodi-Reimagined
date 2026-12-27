"""Advisor 2026-12-26: background work pauses from the pick until the picture is there or the try ends, for every kind of stream."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest
from pathlib import Path
SERVICE = Path(__file__).resolve().parent.parent / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(SERVICE))


class Xbmc:
    def __init__(self, *on):
        self.on = set(on)

    def getCondVisibility(self, condition):
        return any(part.strip() in self.on for part in condition.split('|'))


class Home:
    def __init__(self, beat=''):
        self.beat = beat

    def getProperty(self, name):
        return self.beat if name == 'KodiIOS.P2PBeat' else ''


class Waiting(unittest.TestCase):
    def test_a_video_a_card_or_the_spinner_or_a_ticking_try_is_waiting(self):
        import stream_wait
        for on in ('Player.HasVideo', 'System.HasActiveModalDialog', 'Window.IsActive(busydialog)', 'Window.IsActive(busydialognocancel)'):
            self.assertTrue(stream_wait.waiting(Xbmc(on)), on)
        self.assertTrue(stream_wait.waiting(Xbmc(), Home('100.0'), clock=lambda: 105.0))
        self.assertFalse(stream_wait.waiting(Xbmc(), Home('100.0'), clock=lambda: 200.0))
        self.assertFalse(stream_wait.waiting(Xbmc(), Home()))

    def test_every_background_job_asks_it(self):
        read = lambda name: (SERVICE / name).read_text(encoding='utf-8')
        self.assertEqual(read('show_warm.py').count("getCondVisibility('Player.HasVideo"), 1)     # watch_stop's own, which is not a background job
        for name in ('show_warm.py', 'sports_prefetch.py', 'sports_answer.py', 'startup_loader.py'):
            self.assertIn('stream_wait.waiting', read(name), name)


if __name__ == '__main__':
    unittest.main()

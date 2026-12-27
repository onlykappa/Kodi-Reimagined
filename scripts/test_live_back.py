"""Windows Live: Back or Stop in the full screen picture ends the channel and draws the channel list again (it used to stop on Home)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'))
import live


class FakeXbmc:
    LOGINFO = 1

    def __init__(self, playing, full):
        self.playing, self.full, self.ran, self.logged = list(playing), list(full), [], []

    class _Player:
        def __init__(self, outer):
            self.outer = outer

        def isPlayingVideo(self):
            return self.outer.playing.pop(0) if len(self.outer.playing) > 1 else self.outer.playing[0]

        def stop(self):
            self.outer.ran.append('stop')

    def Player(self):
        return self._Player(self)

    def getCondVisibility(self, text):
        return self.full.pop(0) if len(self.full) > 1 else self.full[0]

    def executebuiltin(self, text):
        self.ran.append(text)

    def log(self, text, level=0):
        self.logged.append(text)


class Monitor:
    def waitForAbort(self, seconds):
        return False


class BackToList(unittest.TestCase):
    def test_the_list_is_drawn_again_when_the_channel_ends_after_full_screen(self):
        x = FakeXbmc([True, True, False], [True])
        with patch('os.name', 'nt'):
            live._back_to_list(x, Monitor(), 'live')
        self.assertEqual(x.ran, ['RunScript(service.kodi.ios.bootstrap,live)'])

    def test_nothing_is_drawn_when_the_channel_never_reached_full_screen(self):
        x = FakeXbmc([True, False], [False])
        with patch('os.name', 'nt'):
            live._back_to_list(x, Monitor(), 'live')
        self.assertEqual(x.ran, [])

    def test_leaving_full_screen_while_it_plays_stops_it_and_draws_the_list(self):
        x = FakeXbmc([True], [True, False, False])
        with patch('os.name', 'nt'):
            live._back_to_list(x, Monitor(), 'live')
        self.assertEqual(x.ran, ['stop', 'RunScript(service.kodi.ios.bootstrap,live)'])


if __name__ == '__main__':
    unittest.main()


class SearchIconWiring(unittest.TestCase):
    """The Windows search icon starts the channel chooser on All channels; Edit starts it on Quick picks."""
    def test_the_icon_asks_for_channels_and_the_chooser_reads_it(self):
        text = (Path(live.__file__)).read_text(encoding='utf-8')
        self.assertIn("self.edit('channels')", text)
        chooser = (Path(live.__file__).parent / 'live_edit.py').read_text(encoding='utf-8')
        self.assertIn("args[:1] == ['channels']", chooser)


class MenuWatchNow(unittest.TestCase):
    def test_windows_menu_starts_with_watch_now_and_keeps_the_other_rows(self):
        text = Path(live.__file__).read_text(encoding='utf-8')
        self.assertIn("'label': t('Watch now')", text)
        self.assertIn("if os.name == 'nt':        # Windows (design round 4): Watch now heads the menu", text)
        self.assertIn("elif choice == first + 1:", text)

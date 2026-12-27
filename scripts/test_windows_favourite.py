"""The favourite script behind the star on the Windows show page."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_favourite', ROOT / 'migration/windows/service.kodi.windows.bootstrap/favourite.py')
favourite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(favourite)


class FakeXbmc:
    def __init__(self, reply='{"result":"OK"}'):
        self.calls, self.reply = [], reply

    def executeJSONRPC(self, text):
        self.calls.append(json.loads(text))
        return self.reply


class FakeGui:
    NOTIFICATION_INFO = 'info'
    shown = []

    class Dialog:
        def notification(self, *args):
            FakeGui.shown.append(args)


class Favourite(unittest.TestCase):
    def test_a_show_becomes_a_videos_window_favourite(self):
        xbmc = FakeXbmc()
        self.assertTrue(favourite.run(['title=Lucifer', 'path=plugin://x/?info=seasons&tmdb_id=1', 'thumb=a.jpg'], xbmc, FakeGui))
        params = xbmc.calls[0]['params']
        self.assertEqual(xbmc.calls[0]['method'], 'Favourites.AddFavourite')
        self.assertEqual((params['title'], params['type'], params['window']), ('Lucifer', 'window', 'videos'))
        self.assertEqual(params['windowparameter'], 'plugin://x/?info=seasons&tmdb_id=1')

    def test_nothing_is_added_without_a_title_and_a_path(self):
        xbmc = FakeXbmc()
        self.assertFalse(favourite.run(['title=Lucifer'], xbmc, FakeGui))
        self.assertFalse(favourite.run([], xbmc, FakeGui))
        self.assertEqual(xbmc.calls, [])

    def test_a_kodi_error_is_said_not_hidden(self):
        FakeGui.shown.clear()
        self.assertFalse(favourite.run(['title=A', 'path=b'], FakeXbmc('{"error":{"code":1}}'), FakeGui))
        self.assertIn('Could not change favourites', FakeGui.shown[-1])

    def test_the_service_hands_the_favourite_command_on(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text()
        self.assertIn("argv[1] == 'favourite'", text)


    def test_a_movie_becomes_a_media_favourite(self):
        found = favourite.parameters(['kind=media', 'title=Dune', 'path=plugin://x/play', 'thumb=a.jpg'])
        self.assertEqual((found['type'], found['path'], found['title']), ('media', 'plugin://x/play', 'Dune'))


if __name__ == '__main__':
    unittest.main()

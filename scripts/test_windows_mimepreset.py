import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_play  # noqa: E402


class Tag(object):
    def __getattr__(self, name):
        return lambda *a, **k: None


class Item(object):
    made = []

    def __init__(self, path=''):
        self.path, self.calls = path, []
        Item.made.append(self)

    def setContentLookup(self, value):
        self.calls.append(('lookup', value))

    def setMimeType(self, value):
        self.calls.append(('mime', value))

    def setProperty(self, *a):
        pass

    def getVideoInfoTag(self):
        return Tag()

    def setArt(self, *a):
        pass


class MimePreset(unittest.TestCase):
    """Windows: a direct web link carries a video type and no lookup, so Kodi does not ask the host for its type (about 1.1 s) before the player starts. Kodi throws away
    application/octet-stream and asks again, so that one must never be the preset."""

    def make(self, url, os_name='nt'):
        Item.made = []
        fake = types.ModuleType('xbmcgui')
        fake.ListItem = Item
        with mock.patch.dict(sys.modules, {'xbmcgui': fake}), mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(own_play, 'art_for', lambda v: {}):
            own_play.play_item(url, {'type': 'movie', 'title': 'T'})
        return Item.made[0].calls

    def test_a_direct_link_on_windows(self):
        calls = self.make('https://host.example/dl?file=abc')
        self.assertIn(('lookup', False), calls)
        mimes = [v for k, v in calls if k == 'mime']
        self.assertEqual(len(mimes), 1)
        self.assertTrue(mimes[0].startswith('video/'))
        self.assertNotEqual(mimes[0], 'application/octet-stream')

    def test_http_counts_too(self):
        self.assertTrue(any(k == 'mime' for k, v in self.make('http://host.example/x.mkv')))

    def test_the_local_engine_keeps_its_own_rule(self):
        calls = self.make('http://127.0.0.1:8123/stream')
        self.assertEqual(calls, [('lookup', False)])

    def test_other_systems_are_untouched(self):
        self.assertEqual(self.make('https://host.example/dl?file=abc', 'posix'), [])

    def test_a_non_web_path_is_untouched(self):
        self.assertEqual(self.make('special://home/x.mkv'), [])
        self.assertEqual(self.make('C:/media/x.mkv'), [])


if __name__ == '__main__':
    unittest.main()

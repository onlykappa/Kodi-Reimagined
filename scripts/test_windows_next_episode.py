"""Windows starts the shared next-episode rules itself (2026-12-30: the build switches the shared service off, so no episode was ever followed by the next one)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
for folder in (WINDOWS, shared_files.LIB):
    sys.path.insert(0, str(folder))
import next_after

EPISODE = {'showtitle': 'A Show', 'season': 1, 'episode': 2, 'file': 'x'}


class Kodi(object):
    """A made-up Kodi: each wait hands the listener the next event, then says Kodi is closing."""

    def __init__(self, events, item=EPISODE, labels=None):
        self.events, self.item, self.labels = list(events), item, labels or {}
        kodi = self

        class Monitor(object):
            def waitForAbort(self, seconds=None):
                if not kodi.events:
                    return True
                method, data = kodi.events.pop(0)
                self.onNotification('xbmc', method, data)
                return False

        self.module = types.ModuleType('xbmc')
        self.module.Monitor = Monitor
        self.module.getCondVisibility = lambda text: False
        self.module.executeJSONRPC = self.rpc

    def rpc(self, text):
        method = json.loads(text)['method']
        result = {'Player.GetActivePlayers': [{'playerid': 1, 'type': 'video'}], 'Player.GetItem': {'item': self.item}, 'XBMC.GetInfoLabels': self.labels,
                  'Player.GetProperties': {'playlistid': -1, 'position': -1}}.get(method, {})
        return json.dumps({'result': result})


class NextEpisode(unittest.TestCase):
    def play(self, events, **known):
        kodi = Kodi(events, **known)
        asked, done = [], []
        episodes = types.ModuleType('next_episode')
        episodes.play_after = lambda item: asked.append(item)
        cards = types.ModuleType('up_next')
        cards.Cards = lambda xbmcgui, xbmc: mock.Mock()
        with mock.patch.dict(sys.modules, {'next_episode': episodes, 'up_next': cards}), \
                mock.patch.object(next_after.threading, 'Thread', lambda target, args=(), daemon=None, name=None: types.SimpleNamespace(start=lambda: target(*args))):
            next_after.run(kodi.module, mock.Mock(), done.append)
        return asked

    def test_an_episode_that_ends_by_itself_asks_for_the_next(self):
        self.assertEqual(self.play([('Player.OnAVStart', '{}'), ('Player.OnStop', '{"end": true}')]), [EPISODE])

    def test_kodi_saying_unknown_still_leads_to_the_next(self):
        """A PC answers "unknown" for a video outside a playlist: the player's labels name the episode (found live 2026-12-30)."""
        labels = {'VideoPlayer.TVShowTitle': 'A Show', 'VideoPlayer.Season': '1', 'VideoPlayer.Episode': '2', 'VideoPlayer.Title': 'Two', 'Player.Art(fanart)': 'a.jpg'}
        asked = self.play([('Player.OnAVStart', '{}'), ('Player.OnStop', '{"end": true}')], item={'type': 'unknown', 'season': -1, 'episode': -1}, labels=labels)
        self.assertEqual([(i['showtitle'], i['season'], i['episode'], i['art']) for i in asked], [('A Show', 1, 2, {'fanart': 'a.jpg'})])

    def test_the_start_notice_serves_when_the_labels_are_not_there_yet(self):
        notice = json.dumps({'item': dict(EPISODE, type='episode')})
        asked = self.play([('Player.OnAVStart', notice), ('Player.OnStop', '{"end": true}')], item={'type': 'unknown'})
        self.assertEqual([(i['showtitle'], i['season'], i['episode']) for i in asked], [('A Show', 1, 2)])

    def test_a_film_kodi_cannot_name_starts_nothing(self):
        self.assertEqual(self.play([('Player.OnAVStart', '{"item": {"type": "movie"}}'), ('Player.OnStop', '{"end": true}')], item={'type': 'unknown'}), [])

    def test_an_episode_the_person_stops_does_not(self):
        self.assertEqual(self.play([('Player.OnAVStart', '{}'), ('Player.OnStop', '{"end": false}')]), [])

    def test_the_windows_service_starts_it(self):
        source = (WINDOWS / 'service.py').read_text(encoding='utf-8')
        self.assertIn('next_after.start(xbmc, xbmcgui, root, log)', source)

    def test_the_shared_folders_are_on_the_path_and_after_ours(self):
        before = list(sys.path)
        with mock.patch.object(next_after.threading, 'Thread', lambda **kwargs: mock.Mock()):
            next_after.start(mock.Mock(), mock.Mock(), Path('C:/made-up'), lambda text: None)
        added = [p for p in sys.path if p not in before]
        sys.path[:] = before
        self.assertEqual([Path(p).name for p in added], ['lib', 'service.kodi.ios.bootstrap'])


if __name__ == '__main__':
    unittest.main()

"""A film or an episode that is started again is still searched by its name. Seen in a test Kodi, 2026-12-31: once Kodi has an address in its own database, Player.GetItem answers
"unknown" with no title for it, so the search for subtitles asked for '' and found nothing; Kodi's labels still name what plays."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.BOOT), str(shared_files.LIB)]
import subtitle_match  # noqa: E402
import test_subtitle_hold as hold  # noqa: E402

ADDRESS = 'plugin://watch/?action=own_play&tmdb=7'
AGAIN = {'label': '', 'title': '', 'showtitle': '', 'season': -1, 'episode': -1, 'year': 0, 'type': 'unknown', 'file': ADDRESS}      # what Kodi 21.3 says on a second start
FILM = {'VideoPlayer.Title': 'A Film', 'VideoPlayer.Year': '2024', 'VideoPlayer.UniqueID(tmdb)': '7', 'Player.FilenameAndPath': ADDRESS}
EPISODE = {'VideoPlayer.TVShowTitle': 'A Show', 'VideoPlayer.Season': '1', 'VideoPlayer.Episode': '3', 'VideoPlayer.Year': '2024', 'Player.FilenameAndPath': ADDRESS}


class Fake(hold.Fake):
    def __init__(self, folder, item, labels):
        hold.Fake.__init__(self, folder)
        self.item, self.labels = item, labels

    def rpc(self, text):
        request = json.loads(text)
        if request['method'] == 'XBMC.GetInfoLabels':
            self.calls.append((request['method'], {}))
            return json.dumps({'result': {name: self.labels.get(name, '') for name in request['params']['labels']}})
        return hold.Fake.rpc(self, text)


class Menu(unittest.TestCase):
    """The menu's own search, which the search that starts by itself uses too."""

    def searched(self, item, labels):
        with tempfile.TemporaryDirectory() as folder:
            fake = Fake(folder, item, labels)
            del hold.FIND_CALLS[:]
            hold.drive(lambda menu: menu.search(), fake)
        self.calls = [method for method, _params in fake.calls]
        return hold.FIND_CALLS[-1][3:7] + (hold.FIND_CALLS[-1][8],) if hold.FIND_CALLS else None      # title, year, season, episode, TMDb number

    def test_a_film_started_again_is_searched_by_its_name(self):
        self.assertEqual(self.searched(AGAIN, FILM), ('A Film', 2024, None, None, '7'))

    def test_an_episode_started_again_is_searched_by_its_show_and_number(self):
        self.assertEqual(self.searched(AGAIN, EPISODE)[:4], ('A Show', 2024, 1, 3))

    def test_the_labels_of_the_film_before_are_not_taken(self):
        for labels in (dict(FILM, **{'Player.FilenameAndPath': 'plugin://watch/?tmdb=6'}), {}):
            self.assertEqual(self.searched(AGAIN, labels)[0], '')

    def test_nothing_is_asked_when_kodi_names_the_film(self):
        self.assertEqual(self.searched({'title': 'Film', 'year': 2019, 'file': ADDRESS, 'uniqueid': {}}, FILM)[:2], ('Film', 2019))
        self.assertNotIn('XBMC.GetInfoLabels', self.calls)


class Named(unittest.TestCase):
    def test_what_is_filled_in(self):
        named = lambda item, labels: subtitle_match.named_item(item, lambda names: labels)
        self.assertEqual(named(AGAIN, FILM), dict(AGAIN, title='A Film', year=2024, uniqueid={'tmdb': '7'}))
        self.assertEqual(named(AGAIN, EPISODE), dict(AGAIN, showtitle='A Show', season=1, episode=3, year=2024))
        for item in ({}, None, dict(AGAIN, file='')):      # nothing plays, or Kodi does not say which file
            self.assertEqual(named(item, dict(FILM, **{'Player.FilenameAndPath': ''})), item or {})
        self.assertEqual(named(AGAIN, None), AGAIN)

        def broken(names):
            raise ValueError('no answer')
        self.assertEqual(subtitle_match.named_item(AGAIN, broken), AGAIN)


class Hook(unittest.TestCase):
    """The check at the start of a video, which gives the same item to the captions made from a dub."""

    def test_it_has_the_name_and_the_episode_too(self):
        class Matcher:
            tries, done, state, dub_started = 0, False, None, False

            def step(self, playing, snapshot, select, publish):
                seen.append(snapshot())
        for labels, want in ((FILM, ('A Film', None, None)), (EPISODE, ('', 1, 3))):
            seen, fake = [], Fake('', AGAIN, labels)
            xbmc = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, LOGWARNING=2, executeJSONRPC=fake.rpc,
                                         Player=lambda: types.SimpleNamespace(isPlayingVideo=lambda: True, getPlayingFile=lambda: 'http://a/b.mkv', getTotalTime=lambda: 5400))
            gui = types.SimpleNamespace(Window=lambda ident: types.SimpleNamespace(setProperty=lambda *a: None, getProperty=lambda key: ''))
            waits = iter((False, True))
            with patch.object(subtitle_match, 'PlaybackMatcher', Matcher), patch.dict(sys.modules, xbmcvfs=types.SimpleNamespace(translatePath=lambda path: '')):
                subtitle_match.run(xbmc, gui, types.SimpleNamespace(waitForAbort=lambda seconds: next(waits)))
            self.assertEqual((seen[0]['item']['title'], seen[0]['video']['season'], seen[0]['video']['episode']), want)


if __name__ == '__main__':
    unittest.main()

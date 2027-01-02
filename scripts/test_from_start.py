"""Play from beginning starts at 0 although every other start of our own player begins at the saved place (from_start.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files  # noqa: E402

sys.path.insert(0, str(shared_files.LIB))
import from_start as f  # noqa: E402

WATCH = shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch'
ROOT, QUERY = 'plugin://plugin.video.kodi.ios.watch/', '?action=own_play&type=movie&tmdb=949&title=Heat+%26+Co&year=1995'


class Home(dict):
    def getProperty(self, name):
        return self.get(name, '')

    def setProperty(self, name, value):
        self[name] = value

    def clearProperty(self, name):
        self.pop(name, None)


class Chosen(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        for name, place in (('MyVideos99.db', 0), ('MyVideos131.db', 3651)):      # the newest is Kodi's
            base = sqlite3.connect(str(Path(self.folder, name)))
            base.execute('create table files(idFile integer primary key, idPath integer, strFilename text)')
            base.execute('create table bookmark(idBookmark integer primary key, idFile integer, timeInSeconds double, totalTimeInSeconds double, type integer)')
            base.execute('insert into files values(1,1,?)', (ROOT + QUERY,))
            if place:
                base.execute('insert into bookmark values(1,1,?,7200,1)', (place,))
            base.commit()
            base.close()
        self.home = Home()

    def test_kodis_place_follows_ours_for_every_address_of_the_title(self):
        """Laptop tester 2026-12-30: the question said 3639 s, the film began at 2909 (a dead link in between)."""
        helper = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=949'
        others = [ROOT + QUERY.replace('949', '9'), ROOT + '?action=own_play&type=episode&tmdb=949&season=1&episode=2', 'C:/Films/949.mkv', helper.replace('info=play', 'info=details')]
        base = sqlite3.connect(str(Path(self.folder, 'MyVideos131.db')))
        for n, address in enumerate([helper] + others, 2):
            base.execute('insert into files values(?,1,?)', (n, address))
            base.execute('insert into bookmark values(?,?,100,7200,1)', (n, n))
        base.commit()
        base.close()
        asked = []
        film = {'kind': 'movie', 'tmdb_id': '949', 'position': 2909, 'total': 7200}
        self.assertEqual(2, f.follow(film, self.folder, lambda *a: asked.append(a)))
        self.assertEqual({(m, p['file'], p['resume']['position'], p['resume']['total']) for m, p in asked},
                         {('Files.SetFileDetails', address, 2909, 7200) for address in (ROOT + QUERY, helper)})
        asked.clear()
        self.assertEqual(1, f.follow(dict(film, position=3653), self.folder, lambda *a: asked.append(a)), 'the one that is right already is left alone')
        self.assertEqual(asked[0][1]['file'], helper)
        asked.clear()
        f.follow(dict(film, position=7100), self.folder, lambda *a: asked.append(a), over=True)
        self.assertEqual([p['resume'] for _, p in asked], [{'position': 0, 'total': 0}] * 2)
        self.assertEqual(1, f.follow({'kind': 'episode', 'tmdb_id': '949', 'season': '1', 'episode': '2', 'position': 500, 'total': 2700}, self.folder, lambda *a: None))
        self.assertEqual(0, f.follow(dict(film, position=0), self.folder, lambda *a: None))
        self.assertEqual(0, f.follow(film, self.folder + '/none', lambda *a: None))

    def test_no_resume_for_an_address_kodi_has_a_place_for(self):
        self.assertTrue(f.chosen([ROOT, '7', QUERY, 'resume:false'], self.folder))

    def test_everything_else_is_no_such_choice(self):
        for argv in ([ROOT, '7', QUERY, 'resume:true'], [ROOT, '7', QUERY], [ROOT, '7', QUERY + '&ios_choose=1', 'resume:false']):      # answered Resume; an old caller; no place, so not asked
            self.assertFalse(f.chosen(argv, self.folder))
        self.assertFalse(f.chosen([ROOT, '7', QUERY, 'resume:false'], self.folder + '/none'))

    def test_a_start_by_the_app_itself_is_none(self):
        with mock.patch.object(f, 'place_of', lambda address, folder: 99):
            for word in f.OWN:
                self.assertFalse(f.chosen([ROOT, '7', QUERY + '&' + word + '2', 'resume:false'], self.folder))

    def test_a_damaged_database_is_none(self):
        Path(self.folder, 'MyVideos131.db').write_bytes(b'not a database at all, only some text of more than a hundred bytes ' * 3)
        self.assertFalse(f.chosen([ROOT, '7', QUERY, 'resume:false'], self.folder))

    def test_the_answer_goes_from_the_first_step_to_the_second(self):
        f.look(self.home, [ROOT, '7', QUERY, 'resume:false'], 'movie:949::', self.folder, now=lambda: 1000)
        f.look(self.home, [ROOT, '8', '?action=own_play&imdb=tt1', 'resume:false'], 'movie:949::', self.folder, first=False, now=lambda: 1030)      # TMDb Helper hands over
        self.assertTrue(f.wanted(self.home, 'movie:949::', lambda: 1040))
        self.assertFalse(f.wanted(self.home, 'movie:5::', lambda: 1040))
        self.assertFalse(f.wanted(self.home, 'movie:949::', lambda: 99999))
        f.look(self.home, [ROOT, '9', '?info=play', 'resume:false'], 'movie:949::', self.folder, now=lambda: 1050)      # opened anew, nothing asked
        self.assertFalse(f.wanted(self.home, 'movie:949::', lambda: 1051))

    def test_resume_from_ends_an_older_answer(self):
        for argv, later in (([ROOT, '7', QUERY, 'resume:true'], 5), ([ROOT, '7', QUERY + '&x=1', 'resume:false'], f.STEP + 1)):      # answered the other way; opened again later, nothing asked
            f.look(self.home, [ROOT, '7', QUERY, 'resume:false'], 'movie:949::', self.folder, now=lambda: 1000)
            f.look(self.home, argv, 'movie:949::', self.folder, first=False, now=lambda later=later: 1000 + later)
            self.assertFalse(f.wanted(self.home, 'movie:949::', lambda: 1070), argv)

    def test_outside_kodi_nobody_asked(self):
        with mock.patch.dict(sys.modules, {'xbmcgui': None}):
            self.assertFalse(f.kodi_wants('movie:949::'))


class Used(unittest.TestCase):
    def test_our_own_player_starts_at_0(self):
        import own_play
        entry = {'position': 3651, 'total': 7200}
        module = types.SimpleNamespace(record=lambda *a, **k: 'movie:949::', load=lambda read: {'items': {'movie:949::': entry}})
        for wants, offset in ((False, 3651), (True, 0)):
            with mock.patch.object(own_play, '_continue', lambda: (module, None, None)), mock.patch.object(own_play, 'art_for', lambda v: {}), \
                    mock.patch.object(f, 'kodi_wants', lambda key, clear=False, wants=wants: wants and key == 'movie:949::'):
                self.assertEqual(own_play.remember({'type': 'movie', 'title': 'Heat', 'tmdb': '949'}), offset)

    def test_the_remembered_link_starts_at_0(self):
        import test_fast_stream      # its film and its stand-ins
        self.assertTrue(test_fast_stream)
        source = (WATCH / 'resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8')
        body = source[source.index('def fast_stream('):]
        self.assertLess(body.index('if _from_start(item_key):position=0.0'), body.index('play(handle if handle'))

    def test_both_ways_in_look_before_anything_opens(self):
        dialog = (WATCH / 'resources/lib/ios_watch_dialog.py').read_text(encoding='utf-8')
        body = dialog[dialog.index('def fast_copy('):dialog.index('def episode_tap(')]
        self.assertLess(body.index('from_start.look('), body.index('_fast_local(handle'))
        default = (WATCH / 'default.py').read_text(encoding='utf-8')
        self.assertLess(default.index('from_start.look('), default.index('ios_watch_dialog.fast_stream('))


if __name__ == '__main__':
    unittest.main()

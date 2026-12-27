"""Watched ticks and progress bars on the episode rows come from Kodi's own video database: a page's list is not given them by Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'windows'))
import showcache

URL = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=%s&season=%s&episode=%s'


def row(show, season, episode):
    return {'url': URL % (show, season, episode), 'infolabels': {'playcount': None, 'episode': episode}, 'infoproperties': {'tmdb_id': str(show)}}


def database(folder, name, files):
    db = sqlite3.connect(os.path.join(folder, name))
    db.execute('CREATE TABLE files (idFile INTEGER PRIMARY KEY, strFilename TEXT, playCount INTEGER)')
    db.execute('CREATE TABLE bookmark (idFile INTEGER, timeInSeconds REAL, totalTimeInSeconds REAL, type INTEGER)')
    for n, (url, played, resume) in enumerate(files, 1):
        db.execute('INSERT INTO files VALUES (?, ?, ?)', (n, url, played))
        if resume:
            db.execute('INSERT INTO bookmark VALUES (?, ?, ?, 1)', (n,) + resume)
    db.commit()
    db.close()


class Marks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = {'kind': 'episodes', 'items': [row(5, 1, 1), row(5, 1, 2), row(5, 1, 3)]}

    def test_watched_and_stopped_episodes_are_marked_on_their_rows(self):
        database(self.tmp.name, 'MyVideos1.db', [('old', 1, None)])
        database(self.tmp.name, 'MyVideos131.db', [(URL % (5, 1, 1), 1, None), (URL % (5, 1, 2), None, (600.0, 2400.0)), (URL % (55, 1, 3), 1, None),
                                                   ('plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=5', 1, None)])
        marks = showcache.kodi_marks(self.data, self.tmp.name)
        self.assertEqual(marks, {('1', '1'): (1, 0, 0), ('1', '2'): (0, 600.0, 2400.0)})
        rows = [showcache.with_mark(d, marks.get(showcache._episode_of(d['url']))) for d in self.data['items']]
        self.assertEqual(rows[0]['infolabels']['playcount'], 1)
        self.assertEqual((rows[1]['infoproperties']['ResumeTime'], rows[1]['infoproperties']['TotalTime']), (600.0, 2400.0))
        self.assertIsNone(rows[2]['infolabels']['playcount'])          # another show's third episode is not this one's
        self.assertIsNone(self.data['items'][0]['infolabels']['playcount'])   # the saved listing itself is left as it was

    def test_no_database_means_no_marks_and_no_error(self):
        self.assertEqual(showcache.kodi_marks(self.data, self.tmp.name), {})
        self.assertEqual(showcache.kodi_marks(self.data, os.path.join(self.tmp.name, 'gone')), {})
        self.assertEqual(showcache.kodi_marks({'items': []}, self.tmp.name), {})


class SeasonRows(unittest.TestCase):
    def test_the_groups_folder_is_not_a_season(self):
        url = 'plugin://plugin.video.themoviedb.helper/?info=%s&tmdb_type=tv&tmdb_id=5'
        data = {'kind': 'seasons', 'items': [{'url': url % 'episodes&season=1'}, {'url': url % 'episodes&season=0'}, {'url': url % 'episode_groups'}]}
        self.assertEqual(showcache.season_rows(data), data['items'][:2])
        self.assertEqual(len(data['items']), 3)                                     # the saved listing is left as it was
        self.assertEqual(showcache.season_rows(dict(data, kind='episodes')), data['items'])


class Tick(unittest.TestCase):
    def test_the_episode_row_shows_its_tick_from_the_play_count(self):
        """ListItem.IsPlayed is never set on a page's own list, so the shared tick alone would stay hidden."""
        for folder in ('bundled-bootstrap/resources/lib', 'windows/ui'):
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / folder))
        import show
        source = Path(show.__file__).read_text(encoding='utf-8')
        self.assertIn(".replace(p.BADGE['watched'], TICK)", source)
        self.assertIn(show.p.BADGE['watched'], show.p.episode_badges(0, 0, 352, 198))          # what is replaced is still there to replace
        self.assertTrue(show.TICK.endswith('Integer.IsGreater(ListItem.PlayCount,0)'))


if __name__ == '__main__':
    unittest.main()

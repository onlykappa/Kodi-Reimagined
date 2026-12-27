import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_pipeline as pipeline  # noqa: E402
import own_play  # noqa: E402
import source_match  # noqa: E402


class RuntimeForTheFit(unittest.TestCase):
    """The bitrate test ranks a file as heavy when size over length is above the connection's limit; on Windows the length is TMDb's own, not a guess of 45 or 110 minutes."""

    def lookup(self, os_name, values, answer):
        asked = []

        def tmdb_get(path, query, key, get=None):
            asked.append(path)
            return answer

        with mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name=os_name)), mock.patch.object(source_match, 'tmdb_key', lambda: 'k'), \
                mock.patch.object(source_match, 'tmdb_get', tmdb_get):
            thread, box = own_play.start_runtime_lookup(values)
            if thread is not None:
                thread.join(2)
        return box, asked

    def test_a_film_asks_tmdb_for_its_own_length(self):
        box, asked = self.lookup('nt', {'type': 'movie', 'tmdb': '603'}, {'runtime': 136})
        self.assertEqual((box, asked), ({'seconds': 136 * 60}, ['/movie/603']))

    def test_an_episode_asks_for_that_episode(self):
        box, asked = self.lookup('nt', {'type': 'episode', 'tmdb': '1396', 'season': '2', 'episode': '5'}, {'runtime': 47})
        self.assertEqual((box, asked), ({'seconds': 47 * 60}, ['/tv/1396/season/2/episode/5']))

    def test_other_systems_start_nothing_and_keep_the_guess(self):
        box, asked = self.lookup('posix', {'type': 'movie', 'tmdb': '603'}, {'runtime': 136})
        self.assertEqual((box, asked), ({}, []))

    def test_an_odd_or_missing_length_is_ignored(self):
        for answer in ({}, {'runtime': 0}, {'runtime': 9000}, {'runtime': 'x'}, None):
            self.assertEqual(self.lookup('nt', {'type': 'movie', 'tmdb': '1'}, answer)[0], {})

    def test_no_tmdb_id_asks_nothing(self):
        self.assertEqual(self.lookup('nt', {'type': 'movie'}, {'runtime': 100}), ({}, []))

    def test_the_fit_uses_the_real_length_and_is_no_longer_a_guess(self):
        request = {'media_type': 'movie'}
        fit = own_play.connection_fit(request, runtime=136 * 60)
        self.assertEqual((fit['runtime'], fit['guessed']), (136 * 60, False))
        self.assertTrue(own_play.connection_fit(request)['guessed'])

    def test_a_long_film_is_not_judged_by_a_short_guess(self):
        item = {'quality': '1080p', 'size': 20 * 1073741824, 'cache': pipeline.CACHED, 'name': 'Film.2160p'}
        with mock.patch.object(pipeline, 'size_gb', lambda i: 20.0):
            guess = pipeline.make_fit({'media_type': 'movie'}, limit=16.0)
            real = pipeline.make_fit({'media_type': 'movie'}, limit=16.0, runtime=190 * 60)
            self.assertEqual((pipeline.heavy(item, guess), pipeline.heavy(item, real)), (1, 0))      # 20 GB over 110 min is 26 Mbit/s, over its real 190 min 15 Mbit/s


if __name__ == '__main__':
    unittest.main()

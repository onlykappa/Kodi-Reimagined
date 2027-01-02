"""Repair system part 8 (1.4): the last title that worked, then one popular now, then the fixed ones; at most three, with pauses; a missing one rests."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import hosted_providers as hp
import source_match
import stream_providers as sp
import test_titles
import title_log

NOW = 1_800_000_000
FIXED = sp.titles_for('movie')
HOT = {'type': 'movie', 'title': 'New Film', 'year': '2026', 'tmdb': '1'}


class Order(follow.Folders):
    def order(self, trending=(HOT,)):
        return [v['tmdb'] for v in test_titles.order(self.data, 'debrid:x', 'movie', FIXED, lambda: list(trending), now=NOW)]

    def note(self, ident, found, ago=0):
        title_log.record(self.data, 'debrid:x', [(ident, 'movie', found)], NOW - ago)

    def test_first_time_is_the_popular_one_then_the_fixed(self):
        self.assertEqual(self.order()[:3], ['1', '949', '603'])
        self.assertEqual(self.order(trending=()), [v['tmdb'] for v in FIXED])

    def test_what_worked_last_comes_first_and_what_was_missing_rests(self):
        self.note('603', 4, ago=100)
        self.note('949', 0, ago=50)
        self.assertEqual(self.order(), ['603', '1', '27205'])
        self.note('1', 0, ago=10)
        self.assertNotIn('1', self.order())
        self.assertEqual(self.order()[0], '603')
        self.assertIn('949', [v['tmdb'] for v in test_titles.order(self.data, 'debrid:x', 'movie', FIXED, None, now=NOW + test_titles.SOON + 100)])

    def test_a_popular_title_that_worked_is_found_again_by_its_kept_name(self):
        test_titles.remember(self.data, 'movie', [HOT])
        self.note('1', 3, ago=10)
        self.assertEqual(self.order(trending=())[:2], ['1', '949'])
        test_titles.clear(self.data)
        self.assertEqual(self.order(trending=())[0], '949')
        self.assertEqual(os.listdir(self.data).count(test_titles.FILE), 0)

    def test_everything_missing_still_leaves_something_to_ask(self):
        for values in FIXED:
            self.note(values['tmdb'], 0)
        self.assertEqual(self.order(trending=()), [v['tmdb'] for v in FIXED])

    def test_this_weeks_titles_by_kind_and_only_real_ids(self):
        answers = {'/trending/movie/week': {'results': [{'id': 5, 'title': 'A', 'release_date': '2026-01-01'}, {'id': 6, 'title': 'No date'}]},
                   '/trending/tv/week': {'results': [{'id': 7, 'name': 'B', 'first_air_date': '2025-01-01'},
                                                     {'id': 8, 'name': 'C', 'first_air_date': '2024-01-01', 'original_language': 'ja', 'genre_ids': [16]}]},
                   '/movie/5/external_ids': {'imdb_id': 'tt5'}, '/movie/9/external_ids': {}}
        with mock.patch.object(source_match, 'tmdb_get', side_effect=lambda path, query, key, get=None: answers.get(path)):
            self.assertEqual([v['tmdb'] for v in test_titles.popular('movie', key='k')], ['5'])
            self.assertEqual([v['tmdb'] for v in test_titles.popular('episode', key='k')], ['7'])
            self.assertEqual((test_titles.popular('anime', key='k')[0]['tmdb'], test_titles.popular('anime', key='k')[0]['anime']), ('8', '1'))
            self.assertEqual(test_titles.with_imdb({'type': 'movie', 'tmdb': '5'}, key='k')['imdb'], 'tt5')
            self.assertNotIn('imdb', test_titles.with_imdb({'type': 'movie', 'tmdb': '9'}, key='k'))
        with mock.patch.object(test_titles, 'popular', side_effect=OSError):
            self.assertEqual(test_titles.choose(self.data, 'debrid:x', 'movie', FIXED), list(FIXED))


class Checked(follow.Folders):
    def test_at_most_three_with_a_pause_between_and_the_page_names_the_one_used(self):
        many = [dict(HOT, tmdb=str(n), title='F%d' % n) for n in range(1, 7)]
        clock, asked, real = [0.0], [], sp.check

        class Site:      # it answers, and has none of them
            name = 'eztv'
            applies = staticmethod(lambda request: True)
            check_recent = staticmethod(lambda get, request: None)
            plan = staticmethod(lambda request: ['https://site.example/' + request['title']])
            parse = staticmethod(lambda text, request: [])

        def fetch(url, seconds):
            asked.append((url.rsplit('/', 1)[1], clock[0]))
            return ''

        def sleep(seconds):
            clock[0] += seconds
        with mock.patch.object(sp, 'sample_for', return_value=('movie', {})), mock.patch.object(test_titles, 'choose', return_value=many), \
                mock.patch('torrent_gate.may_search', return_value=True), \
                mock.patch.object(sp, 'check', lambda *a, **k: real(*a, clock=lambda: clock[0], sleep=sleep, **k)):
            record = sp.run_check(self.root, 'eztv', Site(), fetch, now=NOW)
        self.assertEqual((record['tried'], record['test_title'], [title for title, _ in asked]), (3, 'F3', ['F1', 'F2', 'F3']))
        self.assertTrue(all(later - at >= sp.TITLE_PAUSE - .001 for (_, at), (_, later) in zip(asked, asked[1:])), asked)
        self.assertEqual([r[0] for r in title_log.load(self.data)['debrid:eztv']].count('1'), 1)
        self.assertIn('movie:1', test_titles.known(self.data))

    def test_the_free_sites_start_with_the_popular_one_and_the_archive_does_not(self):
        for key, first in (('sootio', 'New Film'), ('archive', 'Night of the Living Dead')):
            asked = []
            with mock.patch.object(hp, '_ask', side_effect=lambda k, request, *a, **kw: asked.append(request) or (1, 'working', 0)), \
                    mock.patch.object(hp, 'not_asked_because', return_value=''), mock.patch.object(test_titles, 'popular', return_value=[HOT]), \
                    mock.patch.object(test_titles, 'with_imdb', side_effect=lambda v: v):
                _why, record = hp.check(self.data, key, now=NOW)
            self.assertEqual(record['title'], first, key)


if __name__ == '__main__':
    unittest.main()

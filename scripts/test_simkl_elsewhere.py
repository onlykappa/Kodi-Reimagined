"""Started on one device, shown on the others (Sir, 2026-12-30): a film or an episode Simkl keeps a place for is put into Continue Watching here, at that place.
Made-up Simkl and TMDb answers only: nothing is signed in and nothing leaves this PC."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import calendar
import json
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_simkl_sync as base                       # noqa: E402  the pretend Simkl, the pretend files; it sets the paths
import ios_continue                                  # noqa: E402
import simkl_api                                     # noqa: E402
import simkl_settings as st                          # noqa: E402
import simkl_sync as sy                              # noqa: E402
import simkl_titles                                  # noqa: E402
import simkl_worker                                  # noqa: E402

NOW = calendar.timegm((2026, 12, 30, 12, 0, 0))


def at(minutes_ago):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(NOW - minutes_ago * 60))


def film(tmdb, progress, ago=10):
    row = {'kind': 'movie', 'ids': {'tmdb': tmdb}, 'progress': progress, 'season': None, 'episode': None}
    if ago is not None:
        row['paused_at'] = at(ago)
    return row


def show(tmdb, season, episode, progress, ago=10):
    return {'kind': 'episode', 'ids': {'tmdb': tmdb}, 'progress': progress, 'season': season, 'episode': episode, 'paused_at': at(ago)}


class Elsewhere(base.Base):
    def setUp(self):
        super().setUp()
        self.asked = []

    def details(self, row):
        self.asked.append(row['ids']['tmdb'])
        if row['kind'] == 'movie':
            return {'title': 'A Film', 'tvshowtitle': '', 'year': '1999', 'art': {'poster': 'p.jpg'}, 'total': 6000.0}
        return {'title': 'The One', 'tvshowtitle': 'A Show', 'year': '2011', 'art': {'tvshow.poster': 's.jpg'}, 'total': 3000.0}

    def pull(self, *rows):
        self.api.playing = list(rows)
        return sy.pull_resume(self.p, self.api, self.store, details=self.details, now=NOW)

    def row(self):
        return ios_continue.entries(self.data())

    def test_a_film_and_an_episode_started_elsewhere_stand_in_the_row_at_their_place(self):
        self.assertEqual(self.pull(film(603, 25.0, ago=60), show(1399, 1, 2, 50.0, ago=5)), 2)
        items = self.data()['items']
        self.assertEqual(items['movie:603::'], {'kind': 'movie', 'tmdb_id': '603', 'title': 'A Film', 'tvshowtitle': '', 'year': '1999', 'art': {'poster': 'p.jpg'},
                                                'position': 1500, 'total': 6000, 'played': NOW - 3600})
        self.assertEqual((items['episode:1399:1:2']['position'], items['episode:1399:1:2']['tvshowtitle'], items['episode:1399:1:2']['season']), (1500, 'A Show', '1'))
        self.assertEqual([e['kind'] for e in self.row()], ['episode', 'movie'])      # newest first
        self.assertNotIn('current', self.data())                                     # nothing is taken to be playing
        self.assertEqual(self.store.changed, 2)
        self.asked.clear()
        self.assertEqual(self.pull(film(603, 25.0, ago=60), show(1399, 1, 2, 50.0, ago=5)), 0)      # known now: nothing is asked again
        self.assertEqual(self.asked, [])

    def test_its_link_plays_it_and_resumes_there(self):
        self.pull(film(603, 25.0))
        entry = self.data()['items']['movie:603::']
        self.assertIn('tmdb_id=603', ios_continue.play_url(entry))
        self.assertEqual(ios_continue.resume_of(self.files.read, 'movie:603::'), (1500.0, 6000.0))

    def test_watched_and_barely_started_titles_are_not_added(self):
        self.assertEqual(self.pull(film(1, 80.0), film(2, 95.0), film(3, 0.0), film(4, 0.5)), 0)      # 0.5 % of 100 minutes is half a minute
        self.assertEqual(self.data()['items'], {})
        self.assertEqual(self.asked, [4])

    def test_resume_points_off_brings_nothing(self):
        st.set(self.p, 'resume', False)
        self.assertEqual(self.pull(film(603, 25.0)), 0)
        self.assertEqual((self.data()['items'], self.asked), ({}, []))

    def test_without_the_details_nothing_is_added(self):
        self.api.playing = [film(603, 25.0)]
        self.assertEqual(sy.pull_resume(self.p, self.api, self.store), 0)
        self.assertEqual(sy.pull_resume(self.p, self.api, self.store, details=lambda row: None), 0)
        self.assertEqual(self.data()['items'], {})

    def test_a_title_removed_here_stays_away_until_it_is_watched_again(self):
        self.pull(film(603, 25.0, ago=60))
        ios_continue.hide(self.files.read, self.files.write, 'movie:603::', now=lambda: NOW - 1800)
        self.pull(film(603, 25.0, ago=60))
        self.assertEqual(self.row(), [])
        self.assertEqual(self.pull(film(603, 40.0, ago=2)), 1)      # watched on the other device after that
        self.assertEqual([(e['tmdb_id'], e['position']) for e in self.row()], [('603', 2400)])

    def test_a_removed_title_the_file_no_longer_holds_is_not_taken_in_again(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {}, 'hidden': {'movie:603::': NOW - 1800}}))
        self.assertEqual(self.pull(film(603, 25.0, ago=60), film(603, 25.0, ago=None)), 0)
        self.assertEqual(self.asked, [])

    def test_a_film_finished_here_is_not_brought_back_by_an_older_place(self):
        self.pull(film(603, 25.0, ago=120))
        data = self.data()
        data['current'] = 'movie:603::'
        data['items']['movie:603::']['position'] = 5900
        ios_continue.save(data, self.files.write)
        ios_continue.stopped(self.files.read, self.files.write, now=lambda: NOW - 3600)
        self.assertEqual(self.data()['items'], {})
        self.assertEqual(self.pull(film(603, 25.0, ago=120)), 0)
        self.assertEqual(self.pull(film(603, 10.0, ago=2)), 1)      # started again elsewhere since

    def test_a_film_simkl_says_was_watched_is_not_brought_back_by_an_older_place(self):
        self.store.mark_watched([{'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': at(30)}], now=NOW)
        self.assertEqual(self.pull(film(603, 25.0, ago=60)), 0)
        self.assertEqual(self.pull(film(603, 25.0, ago=5)), 1)

    def test_a_clock_a_little_behind_simkls_does_not_undo_a_removal(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {}, 'hidden': {'movie:603::': NOW - 600}}))
        self.assertEqual(self.pull(film(603, 25.0, ago=9.5)), 0)      # Simkl's time 30 s after the removal made here

    def test_a_title_finished_elsewhere_leaves_the_row_and_the_row_reloads(self):
        self.pull(film(603, 25.0, ago=60))
        self.store.changed = 0
        self.store.mark_watched([{'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': at(5)}], now=NOW)
        self.assertEqual((self.data()['items'], self.store.changed), ({}, 1))

    def test_an_episode_from_before_the_last_finished_one_is_left_out(self):
        self.files.write(ios_continue.STORE, json.dumps({'items': {}, 'show_done': {'tmdb:1399': NOW - 1800}}))
        self.assertEqual(self.pull(show(1399, 1, 2, 50.0, ago=60)), 0)
        self.assertEqual(self.pull(show(1399, 1, 3, 50.0, ago=5)), 1)

    def test_the_newer_place_wins_and_an_older_one_never_does(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'position': 3000, 'total': 6000, 'played': NOW - 3600}})
        self.assertEqual(self.pull(film(603, 70.0, ago=120)), 0)      # further on, but watched before this device's own play
        self.assertEqual(self.data()['items']['movie:603::']['position'], 3000)
        self.assertEqual(self.pull(film(603, 20.0, ago=10)), 1)       # gone back on the other device, later
        entry = self.data()['items']['movie:603::']
        self.assertEqual((entry['position'], entry['played']), (1200, NOW - 600))
        self.assertEqual(self.pull(film(603, 0.4, ago=1)), 0)         # an open that was stopped at once is no place
        self.assertEqual(self.data()['items']['movie:603::']['position'], 1200)

    def test_this_devices_own_stop_coming_back_changes_nothing(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'position': 1500, 'total': 6000, 'played': NOW - 600}})
        row = film(603, 25.1, ago=9.5)      # Simkl's note of the same stop, seconds later
        self.assertEqual(self.pull(row), 0)

    def test_a_title_only_chosen_here_takes_the_place_and_keeps_the_choice(self):
        self.seed(**{'movie:603::': {'kind': 'movie', 'tmdb_id': '603', 'title': '', 'position': 0, 'total': 0, 'played': NOW - 60, 'player': 'own'}})
        self.assertEqual(self.pull(film(603, 25.0, ago=3000)), 1)
        entry = self.data()['items']['movie:603::']
        self.assertEqual((entry['player'], entry['position'], entry['title']), ('own', 1500, 'A Film'))

    def test_only_the_newest_places_bring_titles_in(self):
        self.assertEqual(self.pull(*[film(n, 25.0, ago=n) for n in range(1, 41)]), sy.TAKEN_IN)
        self.assertEqual(sorted(self.asked), list(range(1, sy.TAKEN_IN + 1)))

    def test_one_title_that_fails_does_not_stop_the_rest(self):
        def details(row):
            if row['ids']['tmdb'] == 1:
                raise OSError('offline')
            return self.details(row)
        self.api.playing = [film(1, 25.0, ago=1), film(2, 25.0, ago=2)]
        self.assertEqual(sy.pull_resume(self.p, self.api, self.store, details=details, now=NOW), 1)

    def test_a_whole_cycle_marks_history_first(self):
        self.api.done = [{'kind': 'movie', 'ids': {'tmdb': 603}, 'season': None, 'episode': None, 'watched_at': at(30)}]
        self.api.playing = [film(603, 25.0, ago=60), film(604, 25.0, ago=60)]
        self.assertEqual(sy.run_cycle(self.p, self.api, self.store, now=NOW, details=self.details), 'done')
        self.assertEqual(sorted(self.data()['items']), ['movie:604::'])


class Rows(unittest.TestCase):
    def test_simkls_time_is_kept_when_it_gives_one(self):
        answer = [{'progress': 33.5, 'paused_at': '2026-12-30T11:00:00.000Z', 'movie': {'ids': {'tmdb': 603}}}, {'progress': 5, 'episode': {'season': 1, 'number': 1}, 'show': {'ids': {'tmdb': 7}}}]
        with mock.patch.object(simkl_api, '_call', lambda *a, **k: answer):
            rows = simkl_api.playback('nowhere')
        self.assertEqual(rows[0]['paused_at'], '2026-12-30T11:00:00.000Z')
        self.assertNotIn('paused_at', rows[1])
        self.assertEqual(sy._epoch(rows[0]['paused_at']), calendar.timegm((2026, 12, 30, 11, 0, 0)))


class Titles(unittest.TestCase):
    """simkl_titles against made-up TMDb answers."""

    def finder(self, answers):
        self.urls = []

        def get(url):
            self.urls.append(url)
            path = url.split('/3', 1)[1].split('?')[0]
            return json.dumps(answers[path])
        import reimagined_words
        with mock.patch.object(reimagined_words, 'tmdb_language', lambda: ''):
            details = simkl_titles.finder(key='made-up', get=get)
        return details, reimagined_words

    def ask(self, answers, row):
        details, words = self.finder(answers)
        with mock.patch.object(words, 'tmdb_language', lambda: ''):
            return details(row)

    def test_a_films_name_pictures_and_length(self):
        found = self.ask({'/movie/603': {'id': 603, 'title': 'A Film', 'release_date': '1999-03-30', 'runtime': 136, 'poster_path': '/p.jpg', 'backdrop_path': '/f.jpg'}}, film(603, 25.0))
        self.assertEqual((found['title'], found['year'], found['total'], sorted(found['art'])), ('A Film', '1999', 8160.0, ['fanart', 'poster']))

    def test_an_episodes_own_length_and_name_under_its_show(self):
        answers = {'/tv/1399': {'id': 1399, 'name': 'A Show', 'first_air_date': '2011-04-17', 'poster_path': '/s.jpg', 'episode_run_time': [45]},
                   '/tv/1399/season/1/episode/2': {'name': 'The One', 'runtime': 56}}
        found = self.ask(answers, show(1399, 1, 2, 50.0))
        self.assertEqual((found['title'], found['tvshowtitle'], found['year'], found['total'], list(found['art'])), ('The One', 'A Show', '2011', 3360.0, ['tvshow.poster']))
        answers['/tv/1399/season/1/episode/2'] = {'name': '', 'runtime': None}
        found = self.ask(answers, show(1399, 1, 2, 50.0))
        self.assertEqual((found['title'], found['total']), ('A Show', 2700.0))      # the show's usual length

    def test_no_length_or_no_answer_is_nothing(self):
        self.assertIsNone(self.ask({'/movie/603': {'id': 603, 'title': 'A Film', 'runtime': 0}}, film(603, 25.0)))
        self.assertIsNone(self.ask({}, film(603, 25.0)))
        self.assertIsNone(self.ask({}, dict(film(603, 25.0), ids={'imdb': 'tt1'})))
        self.assertEqual(self.urls, [])


class Reload(unittest.TestCase):
    def test_the_row_is_told_to_load_again_only_when_something_came(self):
        told = []
        gui = types.SimpleNamespace(Window=lambda number: types.SimpleNamespace(setProperty=lambda key, value: told.append((number, key, value))))
        with mock.patch.dict(sys.modules, {'xbmcgui': gui}):
            store = types.SimpleNamespace(changed=0)
            simkl_worker._reload_row(store, lambda: 5.0)
            self.assertEqual(told, [])
            store.changed = 2
            simkl_worker._reload_row(store, lambda: 5.0)
        self.assertEqual((told, store.changed), ([(10000, ios_continue.STAMP, '5000')], 0))


if __name__ == '__main__':
    unittest.main()

"""Version 1.3: film and show details follow the chosen language; English asks exactly what it asked before."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
sys.path.insert(0, str(shared_files.LIB))
sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import drivelibrary
import reimagined_language as language
import reimagined_words as words


def server(answers, asked):
    def get(url):
        asked.append(url)
        return json.dumps(answers['es' if 'language=es-ES' in url else 'en'])
    return get


class Details(unittest.TestCase):
    ANSWERS = {'es': {'id': 1, 'title': 'La película', 'overview': ''}, 'en': {'id': 1, 'title': 'The film', 'overview': 'A plot.'}}

    def test_english_asks_the_same_address_once(self):
        asked = []
        with mock.patch.object(words, 'tmdb_language', lambda: ''):
            words.tmdb(server(self.ANSWERS, asked), 'u?k=1')
        self.assertEqual(asked, ['u?k=1'])

    def test_the_chosen_language_and_english_where_a_text_is_missing(self):
        asked = []
        with mock.patch.object(words, 'tmdb_language', lambda: 'es-ES'):
            found = drivelibrary.movie_details('1', 'k', {}, server(self.ANSWERS, asked))
        self.assertEqual((found['name'], found['plot']), ('La película', 'A plot.'))
        self.assertIn('include_image_language=es%2Cen%2Cnull', asked[0])

    def test_a_title_saved_without_its_own_language_is_asked_once_more(self):
        """audio_language needs it; facts saved before 2026-12-30 lack it."""
        import own_play
        with tempfile.TemporaryDirectory() as profile:
            path = Path(profile, 'addon_data/service.kodi.ios.bootstrap/drive-library-art.json')
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({'show:1': {'name': 'Old', 'poster': 'p'}}), encoding='utf-8')
            asked = []

            def get(url):
                asked.append(url)
                if len(asked) == 1:
                    raise OSError('no network')
                return json.dumps({'id': 1, 'name': 'New', 'original_language': 'en'})
            ask = lambda **more: own_play.info_for({'tmdb': '1', 'type': 'episode'}, profile, 'k', get, **more)
            self.assertEqual((ask(cached_only=True)['name'], len(asked)), ('Old', 0))
            self.assertEqual(ask()['name'], 'Old')                                   # no network: the old facts stay
            self.assertEqual(json.loads(path.read_text(encoding='utf-8'))['show:1']['poster'], 'p')
            self.assertEqual(ask()['spoken'], 'en')
            self.assertEqual((ask()['name'], len(asked)), ('New', 2))                # and never again

    def test_episodes_are_filled_one_by_one(self):
        answers = {'es': {'episodes': [{'episode_number': 1, 'name': 'Uno', 'overview': ''}, {'episode_number': 2, 'name': 'Dos', 'overview': 'Trama'}]},
                   'en': {'episodes': [{'episode_number': 1, 'name': 'One', 'overview': 'Plot one'}, {'episode_number': 2, 'name': 'Two', 'overview': 'Plot two'}]}}
        with mock.patch.object(words, 'tmdb_language', lambda: 'es-ES'):
            found = drivelibrary.season('1', 1, 'k', {}, server(answers, []))
        self.assertEqual([(found[n]['title'], found[n]['plot']) for n in ('1', '2')], [('Uno', 'Plot one'), ('Dos', 'Trama')])


class Choice(unittest.TestCase):
    def test_only_which_title_each_download_is_survives_a_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'art.json')
            Path(path).write_text(json.dumps({'tv:a:': {'tmdb_id': '5', 'name': 'A', 'plot': 'p'}, 'movie:b:2000': {'tmdb_id': '6', 'name': 'B'},
                                              'season:5:1': {}, 'counts:5': {'1': 8}}), encoding='utf-8')
            language.forget_texts(path)
            self.assertEqual(json.loads(Path(path).read_text(encoding='utf-8')), {'tv:a:': {'tmdb_id': '5'}, 'counts:5': {'1': 8}})

    def test_every_language_has_a_place_in_the_helpers_list(self):
        self.assertEqual(set(language.HELPER_LANGUAGE), set(words.NATIVE))
        self.assertEqual(set(words.TMDB_CODES), set(words.NATIVE) - {words.ENGLISH})


if __name__ == '__main__':
    unittest.main()

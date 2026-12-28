"""Version 1.3: the one language change (service.kodi.windows.bootstrap/reimagined_language.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import os
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import reimagined_language as language
import set_specs
import reimagined_words as words

GERMAN = 'resource.language.de_de'
SPANISH = 'resource.language.es_es'

# the parts of TMDb Helper 6.18.1's lib/addon/plugin.py that the language hook needs
HELPER_PLUGIN = '''import re
KODIPLUGIN = KodiPlugin('plugin.video.themoviedb.helper')


def get_language():
    x = KODIPLUGIN.get_setting('language', 'int')
    return LANGUAGES[x] if x else 'en-US'
'''


class Kodi:
    LOGWARNING = 2

    def __init__(self, now=words.ENGLISH, installed=True, takes=True, arrives=True):
        self.now, self.installed, self.takes, self.arrives, self.calls = now, installed, takes, arrives, []
        self.settings = {'locale.audiolanguage': 'mediadefault', 'locale.subtitlelanguage': 'original', 'subtitles.languages': ['English']}

    def executeJSONRPC(self, text):
        call = json.loads(text)
        if call['method'] == 'Settings.GetSettingValue':
            return json.dumps({'result': {'value': self.settings.get(call['params']['setting'], self.now)}})
        if self.takes and call['params']['setting'] in self.settings:
            self.settings[call['params']['setting']] = call['params']['value']
        self.calls.append((call['params']['setting'], call['params']['value']))
        if self.takes and call['params']['setting'] == 'locale.language':
            self.now = call['params']['value']
        return json.dumps({'result': self.takes})

    box = False          # Kodi's own "Add-on required" box is up

    def getCondVisibility(self, condition):
        return self.box if condition == language.BOX else self.installed

    def getInfoLabel(self, _):
        return 'To use this feature you must download an add-on:[CR]German'

    def executebuiltin(self, command, wait=False):
        if command.startswith('InstallAddon'):
            self.calls.append((command, wait))
            self.box = True
        elif command == 'SendClick(10100,11)':
            self.box = False
            self.installed = self.installed or self.arrives
        self.ran = getattr(self, 'ran', []) + [command]

    def sleep(self, _):
        pass

    def log(self, *_):
        pass


class Picker:
    def __init__(self, pick):
        self.pick = pick

    def choose(self, title, rows, current, sub):
        self.shown = (title, [name for name, _ in rows], current)
        return self.pick


class Change(unittest.TestCase):
    def test_the_list_has_the_six_languages_and_marks_the_one_in_use(self):
        picker = Picker(3)
        self.assertEqual(language.ask(picker, Kodi()), GERMAN)
        self.assertEqual(picker.shown[1], [name for name, _ in set_specs.LANGUAGES])
        self.assertEqual(picker.shown[2], 0)
        self.assertEqual(set(words.NATIVE), {ident for _, ident in set_specs.LANGUAGES})

    def test_closing_the_list_or_picking_the_same_changes_nothing(self):
        self.assertIsNone(language.ask(Picker(-1), Kodi()))
        self.assertIsNone(language.ask(Picker(3), Kodi(now=GERMAN)))

    def test_apply_sets_the_language_and_lets_audio_and_subtitles_follow(self):
        kodi = Kodi(installed=False)
        self.assertTrue(language.apply(kodi, GERMAN))
        self.assertEqual(kodi.calls, [('InstallAddon(%s)' % GERMAN, False), ('locale.language', GERMAN),
                                      ('locale.audiolanguage', 'default'), ('locale.subtitlelanguage', 'default'), ('subtitles.languages', ['German'])])

    def test_film_details_are_changed_before_kodi_redraws_and_put_back_if_it_will_not_switch(self):
        for takes, expected in ((True, ['details German', 'locale.language']),
                                (False, ['details German', 'locale.language', 'locale.language', 'details English'])):
            kodi = Kodi(takes=takes)
            names = {GERMAN: 'German', words.ENGLISH: 'English'}
            with patch.object(language, 'details', lambda x, target: x.calls.append(('details ' + names[target], None))):
                language.apply(kodi, GERMAN)
            self.assertEqual([call[0] for call in kodi.calls][:len(expected)], expected)

    def test_an_empty_film_list_is_not_kept(self):
        import windows_payload
        saved = {}

        class Shared:
            def get_cache(self, name):
                return saved.get(name)

            def _set_cache(self, my_object, name):
                saved[name] = my_object

        with tempfile.TemporaryDirectory() as addons:
            path = Path(addons) / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/files/bcache.py'
            path.parent.mkdir(parents=True)
            path.write_text('class BasicCache(Shared):\n    def kodi_traceback(exc, log_msg):\n        kodi_traceback(exc, log_msg)\n', encoding='utf-8')
            windows_payload.keep_empty_lists_out(Path(addons))
            space = {'Shared': Shared}
            exec(path.read_text(encoding='utf-8'), space)
        cache = space['BasicCache']()
        cache._set_cache({'items': [], 'pages': 0}, 'failed')
        cache._set_cache({'items': [1]}, 'good')
        self.assertEqual(saved, {'good': {'items': [1]}})
        saved['old'] = {'items': [], 'pages': 0}
        self.assertIsNone(cache.get_cache('old'))
        self.assertEqual(cache.get_cache('good'), {'items': [1]})

    def test_thousands_are_written_as_the_language_writes_them(self):
        self.assertEqual(words.thousands(1615), '1,615')     # English, and anything without Kodi
        with patch.object(words, 't', lambda english, ctx='': '.' if ctx == 'thousands' else english):
            self.assertEqual(words.thousands(1234567), '1.234.567')

    def test_the_film_requests_change_language_without_being_made_again(self):
        import windows_payload
        with tempfile.TemporaryDirectory() as addons:
            api = Path(addons) / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api'
            (api / 'tmdb').mkdir(parents=True)
            (api / 'fanarttv').mkdir(parents=True)
            (api / 'tmdb/api.py').write_text(
                'class TMDbAPI:\n    genres = None\n\n    def __init__(self, language=get_language()):\n        self.language = language\n\n'
                '    @property\n    def mapper(self):\n        try:\n            return self._mapper\n        except AttributeError:\n'
                '            self._mapper = ItemMapper(self.language, self.genres)\n            return self._mapper\n', encoding='utf-8')
            (api / 'fanarttv/api.py').write_text("class F:\n    def __init__(self, language=get_language()):\n        self.language = language[:2] if language else 'en'\n", encoding='utf-8')
            plugin = Path(addons) / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/addon/plugin.py'
            plugin.parent.mkdir(parents=True)
            plugin.write_text(HELPER_PLUGIN, encoding='utf-8')
            windows_payload.follow_language(Path(addons))
            spoken = ['fr-FR']
            space = {'get_language': lambda: spoken[0], 'ItemMapper': lambda language, genres: language}
            exec((api / 'tmdb/api.py').read_text(encoding='utf-8'), space)
        requester = space['TMDbAPI']()
        self.assertEqual((requester.language, requester.mapper), ('fr-FR', 'fr-FR'))
        spoken[0] = 'de-DE'
        self.assertEqual((requester.language, requester.mapper), ('de-DE', 'de-DE'))

    def test_genre_names_are_asked_for_in_the_new_language_by_a_helper_that_was_already_running(self):
        """Kodi reads an add-on's settings once per Addon object. TMDb Helper keeps one object per interpreter, so after French to Spanish it asked for the genre
        names in French again and saved them for good. Real files: its settings and its ItemQueries.db, both in a temporary folder."""
        import sqlite3
        import types
        import windows_payload
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            plugin = folder / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/addon/plugin.py'
            for name, text in (('api/tmdb/api.py', 'class T:\n    def __init__(self, language=get_language()):\n        self.language = language\n\n    @property\n    def mapper(self):\n'
                                '        try:\n            return self._mapper\n        except AttributeError:\n            self._mapper = ItemMapper(self.language, self.genres)\n'
                                '            return self._mapper\n'),
                               ('api/fanarttv/api.py', "class F:\n    def __init__(self, language=get_language()):\n        self.language = language[:2] if language else 'en'\n"),
                               ('addon/plugin.py', HELPER_PLUGIN)):
                path = plugin.parents[1] / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8')
            windows_payload.follow_language(folder)
            saved = folder / 'settings.json'
            saved.write_text(json.dumps({'language': language.HELPER_LANGUAGE['resource.language.fr_fr']}), encoding='utf-8')

            class Addon:                    # as Kodi does it: read at the first question, kept after that
                def __init__(self, _ident):
                    self.read = None

                def getSettingInt(self, key):
                    self.read = self.read or json.loads(saved.read_text(encoding='utf-8'))
                    return self.read[key]

                def setSettingInt(self, key, value):
                    saved.write_text(json.dumps({key: value}), encoding='utf-8')

                def setSettingBool(self, key, value):
                    pass

            class KodiPlugin:
                def __init__(self, ident):
                    self._addon = Addon(ident)

                def get_setting(self, setting, mode='bool'):
                    return self._addon.getSettingInt(setting)

            seen = {}
            window = types.SimpleNamespace(getProperty=lambda key: seen.get(key, ''), setProperty=seen.__setitem__)
            data = folder / 'data/database_v6'
            data.mkdir(parents=True)
            database = sqlite3.connect(str(data / 'ItemQueries.db'))
            database.execute('CREATE TABLE genres (id INTEGER PRIMARY KEY, name TEXT, type INTEGER)')
            database.execute('CREATE TABLE expiry (id TEXT PRIMARY KEY, expiry INTEGER)')
            database.commit()
            names = {'fr-FR': 'Comédie', 'es-ES': 'Comedia', 'en-US': 'Comedy'}

            def genres():                   # its genres.py: what is saved, or TMDb's answer in get_language(), saved without a date
                row = database.execute('SELECT name FROM genres').fetchone()
                if not row:
                    row = (names[space['get_language']()],)
                    database.execute('INSERT INTO genres VALUES (35, ?, 3)', row)
                    database.commit()
                return row[0]

            places = {18: 'en-US', 20: 'es-ES', 27: 'fr-FR'}
            xbmcvfs = types.SimpleNamespace(translatePath=lambda path: str(folder / 'data') if path == language.HELPER_DATA else str(folder / 'none'))
            fakes = {'xbmcaddon': types.SimpleNamespace(Addon=Addon), 'xbmcgui': types.SimpleNamespace(Window=lambda _ident: window), 'xbmcvfs': xbmcvfs}
            with patch.dict(sys.modules, fakes):
                space = {'KodiPlugin': KodiPlugin, 'LANGUAGES': places}
                exec(plugin.read_text(encoding='utf-8'), space)     # the interpreter starts in French and lives on
                self.assertEqual(genres(), 'Comédie')
                language.details(Kodi(), SPANISH)
                self.assertEqual(space['_get_language'](), 'fr-FR')     # what it did before: still the old language
                self.assertEqual(genres(), 'Comedia')
                language.details(Kodi(), words.ENGLISH)
                self.assertEqual(genres(), 'Comedy')
            database.close()

    def test_a_row_answered_during_a_language_change_is_asked_for_again(self):
        import startup_loader
        self.assertEqual(startup_loader.LANGUAGE_STAMP, language.STAMP)
        self.assertIn("'%s'" % language.STAMP, (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8'))

    def test_a_settings_page_kodi_never_opened_just_ends(self):
        import types
        from unittest import mock
        import set_page
        opened = []

        class Window:
            def __init__(self, *args):
                pass

            def doModal(self):                  # a dialog is on top: Kodi returns at once, onInit never runs
                opened.append(self)

        xbmc = mock.MagicMock()
        xbmc.getCondVisibility.return_value = False
        xbmc.executeJSONRPC.return_value = '{}'
        xbmcvfs = mock.MagicMock()
        xbmcvfs.translatePath.return_value = tempfile.gettempdir()
        fakes = {'xbmc': xbmc, 'xbmcaddon': mock.MagicMock(), 'xbmcvfs': xbmcvfs, 'xbmcgui': types.SimpleNamespace(WindowXML=Window),
                 'set_extra': types.SimpleNamespace(allowed=lambda _xbmc: True)}
        with mock.patch.dict(sys.modules, fakes):
            set_page.show('interface')
        self.assertEqual(len(opened), 1)

    def test_an_answer_asked_for_in_the_old_language_is_not_saved_as_the_new_one(self):
        import windows_payload
        with tempfile.TemporaryDirectory() as addons:
            path = Path(addons) / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/items/database/baseitem_factories/concrete_classes/baseclass.py'
            path.parent.mkdir(parents=True)
            path.write_text('class Item:\n    def try_cached_data(self, return_data=False, return_queue=False):\n        online_data_mapped = self.online_data_mapped\n'
                            '        if not online_data_mapped:\n            return\n        return (self.language, online_data_mapped)\n'
                            '    def set_cached_data(self, item_id, language, delete_cascade=False):\n'
                            "        deletion = self.del_cached_data(item_id) if delete_cascade else None\n", encoding='utf-8')
            windows_payload.one_language_per_answer(Path(addons))
            space = {}
            exec(path.read_text(encoding='utf-8'), space)

        class Asked(space['Item']):
            language = 'fr-FR'
            switch = None

            @property
            def online_data_mapped(self):
                self.language = self.switch or self.language     # the change happens while TMDb is answering
                return 'text'

        self.assertEqual(Asked().try_cached_data(), ('fr-FR', 'text'))
        late = Asked()
        late.switch = 'de-DE'
        self.assertIsNone(late.try_cached_data())

        # a record is only filled where empty: one left in another language goes first, or its text stays for good
        removed = []

        class Stored(space['Item']):
            def __init__(self, language):
                self.stored = language

            def get_cached(self, table, item_id, key):
                return self.stored

            def del_cached_data(self, item_id):
                removed.append(item_id)

        for name, stored in (('new', None), ('same', 'de-DE'), ('other', 'fr-FR')):
            Stored(stored).set_cached_data(name, 'de-DE')
        self.assertEqual(removed, ['other'])

    def test_a_title_the_font_cannot_draw_is_asked_for_in_english(self):
        import windows_payload
        with tempfile.TemporaryDirectory() as addons:
            path = Path(addons) / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api/tmdb/api.py'
            path.parent.mkdir(parents=True)
            path.write_text("ATR_STANDARD = 0\n\n\nclass TMDb(Base):\n    def configure_request_kwargs(self, kwargs):\n        kwargs['region'] = None\n"
                            "        kwargs['language'] = 'de-DE'\n        return kwargs\n", encoding='utf-8')
            windows_payload.latin_titles(Path(addons))
            asked = []

            class Base:
                iso_language = 'de'
                answers = {'de-DE': {'results': [{'id': 1, 'name': '\u30c9\u30e9'}, {'id': 2, 'name': 'Die Br\u00fccke'}]},
                           'en-US': {'results': [{'id': 1, 'name': 'Doraemon'}, {'id': 2, 'name': 'The Bridge'}]}}

                def get_response_json(self, *args, **kwargs):
                    return self.get_api_request_json('de-DE')

                def get_request_url(self, *args, **kwargs):
                    return kwargs['language']

                def get_api_request_json(self, url):
                    asked.append(url)
                    return json.loads(json.dumps(self.answers[url]))

            space = {'Base': Base}
            exec(path.read_text(encoding='utf-8'), space)
        titles = [i['name'] for i in space['TMDb']().get_response_json('discover', 'tv')['results']]
        self.assertEqual((titles, asked), (['Doraemon', 'Die Br\u00fccke'], ['de-DE', 'en-US']))

    def test_the_saved_genre_names_are_thrown_away(self):
        import reimagined_language
        import sqlite3
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, 'database_07'))
            path = os.path.join(folder, 'database_07', 'ItemQueries.db')
            connection = sqlite3.connect(path)
            with connection:
                connection.execute('CREATE TABLE expiry(id TEXT PRIMARY KEY, expiry INTEGER)')
                connection.execute("INSERT INTO expiry VALUES ('genres', 1), ('other', 1)")
                connection.execute('CREATE TABLE genres(id INTEGER PRIMARY KEY, name TEXT)')
                connection.execute("INSERT INTO genres VALUES (18, 'Drama')")
            connection.close()
            reimagined_language.forget_genres(folder)
            connection = sqlite3.connect(path)
            left = [row[0] for row in connection.execute('SELECT id FROM expiry')]
            names = list(connection.execute('SELECT name FROM genres'))
            connection.close()
        self.assertEqual((left, names), (['other'], []))

    def test_saved_rows_of_the_old_language_are_thrown_away(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('r0123456789abcde.json', 'hero.home.json', 'stuck.txt'):
                (Path(folder) / name).write_text('{}', encoding='utf-8')
            language.forget_rows(folder)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ['stuck.txt'])
        language.forget_rows(str(Path(folder) / 'gone'))     # nothing saved yet

    def test_the_english_starter_rows_are_used_only_in_english(self):
        import startup_loader

        class Speaking:
            ISO_639_1 = 0

            def __init__(self, code):
                self.code = code

            def getLanguage(self, _):
                return self.code
        self.assertEqual(startup_loader.shipped_rows(Speaking('en'), lambda: {'a': 1}), {'a': 1})
        self.assertEqual(startup_loader.shipped_rows(Speaking('de'), lambda: {'a': 1}), {})

    def test_a_choice_made_by_hand_stays_and_english_gives_back_what_was_there(self):
        kodi = Kodi()
        kodi.settings['locale.audiolanguage'] = 'Japanese'
        with tempfile.TemporaryDirectory() as folder:
            record = str(Path(folder) / 'set.json')
            language.apply(kodi, GERMAN, record)
            self.assertEqual(kodi.settings, {'locale.audiolanguage': 'Japanese', 'locale.subtitlelanguage': 'default',
                                             'subtitles.languages': ['German']})
            kodi.settings['locale.subtitlelanguage'] = 'original'       # by hand, after our change
            language.apply(kodi, words.ENGLISH, record)
            self.assertEqual(kodi.settings, {'locale.audiolanguage': 'Japanese', 'locale.subtitlelanguage': 'original',
                                             'subtitles.languages': ['English']})

    def test_a_language_kodi_does_not_take_leaves_audio_and_subtitles_alone(self):
        kodi = Kodi(takes=False)
        self.assertEqual(language.apply(kodi, GERMAN), language.REFUSED)
        self.assertEqual(kodi.calls, [('locale.language', GERMAN), ('locale.language', words.ENGLISH)])

    def test_a_download_that_fails_changes_nothing_and_says_so_in_one_line(self):
        kodi, said = Kodi(installed=False, arrives=False), []

        class Box:
            def message(self, *words_shown):
                said.append(words_shown)

        self.assertFalse(language.change(kodi, Box(), GERMAN))
        self.assertEqual(kodi.calls, [('InstallAddon(%s)' % GERMAN, False)])
        self.assertEqual(said, [('Language', 'That language could not be downloaded. Check your connection and try again.', 'OK')])
        self.assertEqual(kodi.ran[-1], 'Dialog.Close(busydialognocancel,true)')

    def test_kodis_own_question_is_answered_before_our_busy_sign(self):
        class Slow(Kodi):
            waited = 0

            def sleep(self, _):
                self.waited += 1
                if self.waited == 5:       # the pack arrives a moment after the yes
                    self.installed = True

        kodi = Slow(installed=False, arrives=False)
        self.assertTrue(language.apply(kodi, GERMAN))
        self.assertLess(kodi.ran.index('SendClick(10100,11)'), kodi.ran.index('ActivateWindow(busydialognocancel)'))
        self.assertIn('Dialog.Close(busydialognocancel,true)', kodi.ran)

    def test_a_box_that_comes_late_takes_our_sign_down_and_is_still_answered(self):
        class Late(Kodi):
            looks = 0

            def executebuiltin(self, command, wait=False):
                Kodi.executebuiltin(self, command, wait)
                if command.startswith('InstallAddon'):
                    self.box = False

            def getCondVisibility(self, condition):
                if condition == language.BOX:
                    self.looks += 1
                    if self.looks == language.NO_BOX + 20:      # well after our sign went up
                        self.box = True
                return Kodi.getCondVisibility(self, condition)

        kodi = Late(installed=False)
        self.assertTrue(language.apply(kodi, GERMAN))
        ran = [c for c in kodi.ran if not c.startswith('InstallAddon')]
        self.assertEqual(ran, ['ActivateWindow(busydialognocancel)', 'Dialog.Close(busydialognocancel,true)', 'SendClick(10100,11)'])

    def test_a_no_to_a_box_we_did_not_answer_changes_nothing_and_says_nothing(self):
        class Other(Kodi):
            looks = 0

            def getInfoLabel(self, _):
                return 'something else'

            def getCondVisibility(self, condition):
                if condition == language.BOX:
                    self.looks += 1
                    return self.looks < 5          # up, then the person says no
                return False

        kodi = Other(installed=False)
        self.assertFalse(language.change(kodi, None, GERMAN))          # None: a message would fail here
        self.assertEqual(kodi.calls, [('InstallAddon(%s)' % GERMAN, False)])
        self.assertNotIn('SendClick(10100,11)', kodi.ran)


if __name__ == '__main__':
    unittest.main()

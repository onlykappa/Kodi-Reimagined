"""Windows: the app answers Elementum's Files: list (owner 2026-12-20: "this page should never show"; "largest file is awful")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows'))
import file_pick as fp

MOVIE = {'media_type': 'movie', 'title': 'Night of the Living Dead', 'year': 1968}
# The list the owner photographed on the PC (build 7f0811ea), plus the film itself on page 2.
CRITERION = ['Featurettes\\Dead Relics.mkv [97 MB]', 'Featurettes\\Interview - Duane Jones.mkv [254 MB]',
             'Featurettes\\Learning From Scratch.mkv [139 MB]', 'Featurettes\\Light in the Darkness - The Impact of.mkv [300 MB]',
             'Featurettes\\Limitations Into Virtues.mkv [116 MB]', 'Featurettes\\NBC Tomorrow (July 3, 1979) Excerpts.mkv [200 MB]',
             'Featurettes\\Night of Anubis.mkv [811 MB]', 'Featurettes\\TIFF 2012.mkv [528 MB]',
             'Featurettes\\Walter Reade Theater Q&A.mkv [400 MB]', 'Night of the Living Dead (1968).mkv [1.6 GB]',
             'Featurettes\\Venom and Eternity.mkv [90 MB]']


class Movie(unittest.TestCase):
    def test_the_film_is_picked_over_its_featurettes(self):
        self.assertEqual(fp.best(CRITERION, MOVIE), 9)

    def test_a_bigger_extra_never_wins(self):
        rows = ['Night of the Living Dead (1968).mkv [700 MB]', 'Extras/Night of Anubis - Workprint.mkv [2.4 GB]', 'Bonus/Commentary track.mkv [3 GB]']
        self.assertEqual(fp.best(rows, MOVIE), 0)

    def test_the_title_wins_over_size_in_a_collection(self):
        rows = ['Dawn of the Dead (1978).mkv [4.4 GB]', 'Night of the Living Dead (1968).mkv [1.6 GB]', 'Day of the Dead (1985).mkv [3.9 GB]']
        self.assertEqual(fp.best(rows, MOVIE), 1)

    def test_the_year_settles_two_films_of_the_same_name(self):
        rows = ['Night of the Living Dead (1990).mkv [2.1 GB]', 'Night of the Living Dead (1968).mkv [1.6 GB]']
        self.assertEqual(fp.best(rows, MOVIE), 1)

    def test_a_title_with_an_extra_word_is_still_the_film(self):
        rows = ['Interview with the Vampire (1994).mkv [2 GB]', 'Featurettes/Interview.mkv [300 MB]']
        self.assertEqual(fp.best(rows, {'media_type': 'movie', 'title': 'Interview with the Vampire', 'year': 1994}), 0)

    def test_samples_and_non_videos_are_never_picked(self):
        rows = ['Movie.2020.1080p-sample.mkv [40 MB]', 'Movie.2020.1080p.nfo [2 KB]', 'Movie.2020.1080p.mkv [5 GB]']
        self.assertEqual(fp.best(rows, {'media_type': 'movie', 'title': 'Movie', 'year': 2020}), 2)

    def test_only_extras_means_no_file(self):
        self.assertEqual(fp.best(CRITERION[:8], MOVIE), -1)


class Episode(unittest.TestCase):
    WANT = {'media_type': 'episode', 'title': 'Breaking Bad', 'season': 2, 'episode': 3}

    def test_the_exact_episode_of_a_season_pack(self):
        rows = ['Breaking.Bad.S02E01.1080p.mkv [2.1 GB]', 'Breaking.Bad.S02E03.1080p.mkv [2.0 GB]', 'Breaking.Bad.S02E13.1080p.mkv [2.2 GB]',
                'Breaking.Bad.S02E30.1080p.mkv [9 GB]']
        self.assertEqual(fp.best(rows, self.WANT), 1)

    def test_the_x_form_and_folders(self):
        rows = ['Season 2/Breaking Bad 2x02.mkv [1 GB]', 'Season 2/Breaking Bad 2x03.mkv [1 GB]']
        self.assertEqual(fp.best(rows, self.WANT), 1)

    def test_an_extra_of_the_same_episode_loses_to_the_episode(self):
        rows = ['Extras/Breaking.Bad.S02E03.Inside.Episode.mkv [300 MB]', 'Breaking.Bad.S02E03.mkv [1.9 GB]']
        self.assertEqual(fp.best(rows, self.WANT), 1)

    def test_no_file_of_that_episode_means_no_file(self):
        self.assertEqual(fp.best(['Breaking.Bad.S01E03.mkv [1 GB]'], self.WANT), -1)


class Question(unittest.TestCase):
    def test_only_the_files_question_is_answered(self):
        self.assertTrue(fp.is_files_question('LOCALIZE[30560];;'))
        self.assertTrue(fp.is_files_question('Files: '))
        self.assertFalse(fp.is_files_question('Choose a version'))

    def test_nothing_known_leaves_the_list_to_kodi(self):
        self.assertIsNone(fp.best(CRITERION, {}))
        self.assertIsNone(fp.best(CRITERION, {'media_type': 'episode', 'title': 'X'}))

    def test_an_old_request_is_not_used(self):
        class Home(dict):
            def getProperty(self, k): return self.get(k, '')
            def setProperty(self, k, v): self[k] = v
        home = Home()
        fp.publish(home, dict(MOVIE, purpose='stream'), now=1000)
        self.assertEqual(fp.want_of(home, now=1000 + 60)['title'], 'Night of the Living Dead')
        self.assertIsNone(fp.want_of(home, now=1000 + fp.FRESH + 1))

    def test_sizes_are_read(self):
        self.assertEqual(fp.parse('a.mkv [1.6 GB]'), ('a.mkv', int(1.6 * 1024 ** 3)))
        self.assertEqual(fp.parse('a.mkv'), ('a.mkv', 0))
        # the label Elementum sent on the PC (2026-12-20)
        self.assertEqual(fp.parse('Night of the Living Dead (1968) Criterion (1080p x265 10bit Tigole).mkv [COLOR lightyellow][3.2 GB][/COLOR]'),
                         ('Night of the Living Dead (1968) Criterion (1080p x265 10bit Tigole).mkv', int(3.2 * 1024 ** 3)))



class Hook(unittest.TestCase):
    def test_elementums_two_select_calls_ask_the_app_first(self):
        import tempfile
        sys.path.insert(0, str(ROOT / 'scripts'))
        import windows_payload
        rpc = (b"class ElementumRPCServer:\n"
               b"    def Dialog_Select(self, title, items):\n        dialog = xbmcgui.Dialog()\n        return dialog.select(getLocalizedLabel(title), items)\n\n"
               b"    def Dialog_Select_With_Options(self, title, items, autoclose, preselect):\n        dialog = xbmcgui.Dialog()\n"
               b"        return dialog.select(getLocalizedLabel(title), items, autoclose, preselect)\n\n"
               b"    def Dialog_Confirm(self, title, message):\n        dialog = xbmcgui.Dialog()\n        return int(dialog.yesno(title, message))\n\n"
               b"    def Dialog_Confirm_With_Timeout(self, title, message, focused, timeout):\n        dialog = xbmcgui.Dialog()\n        return int(dialog.yesno(title, message))\n\n"
               b"    def DialogProgress_Create(self, *args, **kwargs):\n        dialog = xbmcgui.DialogProgress()\n        return str(id(dialog))\n")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'plugin.video.elementum/resources/site-packages/elementum/rpc.py'
            path.parent.mkdir(parents=True)
            path.write_bytes(rpc)
            windows_payload.patch_file_pick(Path(folder))
            text = path.read_text()
        self.assertEqual(text.count('file_pick.rpc_choice(title, items, getLocalizedLabel(title))'), 2)
        compile(text, 'rpc.py', 'exec')
        self.assertLess(text.index('rpc_choice'), text.index('dialog = xbmcgui.Dialog()'))
        self.assertIn("Addon('service.kodi.ios.bootstrap').getAddonInfo('path')", text)
        self.assertNotIn('special://home', text)
        self.assertIn('file pick failed', text)
        self.assertEqual(text.count('file_pick.QuietProgress()'), 1)
        self.assertEqual(text.count('file_pick.rpc_confirm(title, message, getLocalizedLabel(message))'), 2)
        self.assertLess(text.index('rpc_confirm'), text.index('int(dialog.yesno(title, message))'))
        self.assertLess(text.index('QuietProgress'), text.index('dialog = xbmcgui.DialogProgress()'))

    def test_the_engines_buffering_box_answers_without_showing(self):
        now = [0.0]
        box = fp.QuietProgress(clock=lambda: now[0])
        box.update(5, 'Elementum', 'Buffering (0.06%)[CR]D:4kB/s')
        self.assertIn('Buffering (0.06%)', box.text)
        self.assertFalse(box.iscanceled())
        now[0] = 170.0
        box.update(5, 'Elementum', 'Buffering (0.06%)[CR]D:4kB/s')        # the same line: no progress
        self.assertFalse(box.iscanceled())
        now[0] = 181.0
        self.assertTrue(box.iscanceled())                                  # stalled for 3 minutes: the engine is told to stop
        moving = fp.QuietProgress(clock=lambda: now[0])
        for step in range(10):
            now[0] += 60
            moving.update(5, 'Elementum', 'Buffering (%d%%)' % step)
        self.assertFalse(moving.iscanceled())                              # a buffer that is filling is never cut
        gone = fp.QuietProgress(clock=lambda: now[0])
        gone.update(0, 'Elementum', 'Buffering (0.00%)')
        self.assertFalse(gone.iscanceled())
        gone.update(0, ' ', ' ', ' ')                                      # PC 2026-12-20: after the app deletes the torrent the line goes blank
        self.assertTrue(gone.iscanceled())
        paused = fp.QuietProgress(clock=lambda: now[0])
        paused.update(0, 'Elementum', 'Buffering (34.50%)')
        self.assertFalse(paused.iscanceled())
        paused.update(0, 'Paused (34.50%)', '(8.8 MB / 26 MB) - 1.6 GB')    # PC 2026-12-20: after Stop the app pauses the engine
        self.assertTrue(paused.iscanceled())
        box.close()
        box.hide()

class EngineQuestions(unittest.TestCase):
    """Owner 2026-12-20: Elementum asked "Keep downloading '<torrent>'? Yes (5 seconds) / No" after a stop. The app answers by its own rules."""
    NAME = 'Plan 9 From Outer Space (1957) [1080p] [BluRay] [YTS.MX]'

    def test_a_stream_stops_downloading(self):
        ids = {self.NAME.lower(): 'a' * 40}
        self.assertEqual(fp.confirm_answer('LOCALIZE[30146];;' + self.NAME, "Keep downloading '%s'?" % self.NAME, ids, set()), 0)

    def test_a_peer_download_the_app_started_keeps_going(self):
        ids = {self.NAME.lower(): 'a' * 40}
        self.assertEqual(fp.confirm_answer('LOCALIZE[30146];;' + self.NAME, "Keep downloading '%s'?" % self.NAME, ids, {'a' * 40}), 1)

    def test_an_unknown_torrent_is_not_kept(self):
        self.assertEqual(fp.confirm_answer('LOCALIZE[30146];;x', "Keep downloading 'x'?", {}, {'a' * 40}), 0)

    def test_files_are_never_deleted(self):
        self.assertEqual(fp.confirm_answer('LOCALIZE[30269];;' + self.NAME, "Delete downloaded files '%s'?" % self.NAME, {}, set()), 0)

    def test_other_questions_are_left_to_kodi(self):
        self.assertIsNone(fp.confirm_answer('LOCALIZE[30100]', 'Something else?', {}, set()))


class Languages(unittest.TestCase):
    """The engine translates its questions itself since 0.1.120: they come without their number."""
    PO = 'msgctxt "#%s"\nmsgid "x"\nmsgstr "%s"\n\n'

    def setUp(self):
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, rows in (('fr_fr', ('Fichiers: %s', "Continuer le téléchargement '%s'?", "Supprimer les fichiers téléchargés '%s'?", 'Mis en pause')),
                           ('de_de', ('Dateien: %s', "'%s' weiter herunterladen?", "Heruntergeladene Dateien '%s' löschen?", 'Pausiert')),
                           ('sv_se', ('Filer: %s', 'Fortsätt hämta \\"%s\\"?', '', 'Pausad'))):
            path = Path(folder.name) / ('resource.language.' + name) / 'strings.po'
            path.parent.mkdir()
            path.write_text(''.join(self.PO % row for row in zip((fp.FILES, fp.KEEP_DOWNLOADING, fp.DELETE_FILES, fp.PAUSED), rows)), encoding='utf-8')
        self.addCleanup(setattr, fp, '_texts', None)
        fp.texts(folder.name)

    def test_the_file_list_is_known_in_every_language(self):
        for title in ('Fichiers: Dune', 'Dateien: S2E3', 'Filer: Dune', 'Files: Dune', 'LOCALIZE[30560];;Dune'):
            self.assertTrue(fp.is_files_question(title), title)
        for title in ('Elementum', 'Choisir', '', 'Supprimer les fichiers: %s'):
            self.assertFalse(fp.is_files_question(title), title)

    def test_the_two_questions_and_the_name_in_them(self):
        name = "Bob's Film.2020 [x]"
        ids = {name.lower(): 'a' * 40}
        for text in ("Continuer le téléchargement '%s'?", "'%s' weiter herunterladen?", 'Fortsätt hämta "%s"?', "Keep downloading '%s'?"):
            self.assertEqual(fp.confirm_answer(text % name, text % name, ids, {'a' * 40}), 1, text)
            self.assertEqual(fp.confirm_answer(text % name, text % name, ids, set()), 0, text)
        for text in ("Supprimer les fichiers téléchargés '%s'?", "Heruntergeladene Dateien '%s' löschen?", "Delete downloaded files '%s'?"):
            self.assertEqual(fp.confirm_answer(text % name, text % name, ids, {'a' * 40}), 0, text)      # a download's files stay
            self.assertEqual(fp.confirm_answer(text % name, text % name, ids, set(), {'a' * 40}), 1, text)
        self.assertIsNone(fp.confirm_answer("Reprendre 'x'?", "Reprendre 'x'?", ids, {'a' * 40}))

    def test_a_paused_engine_ends_the_hidden_box(self):
        for text, over in (('Mis en pause (34.50%)', True), ('Pausiert (2%)', True), ('Paused (34.50%)', True), ('Tampon (3%)', False)):
            box = fp.QuietProgress(clock=lambda: 0)
            box.update(10, text)
            self.assertEqual(box.iscanceled(), over, text)


if __name__ == '__main__':
    unittest.main()

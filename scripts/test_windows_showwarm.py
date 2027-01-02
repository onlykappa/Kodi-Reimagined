import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import hometop  # noqa: E402
import precompile  # noqa: E402,F401
import show_warm as sw  # noqa: E402
import subtitle_key  # noqa: E402,F401


def show(tmdb):
    return {'info': {'mediatype': 'tvshow'}, 'ids': {'tmdb': tmdb}}


class Shows(unittest.TestCase):
    def test_first_shows_of_each_row_without_duplicates_or_movies(self):
        rows = [[show('1'), {'info': {'mediatype': 'movie'}, 'ids': {'tmdb': '9'}}, show('2')], [show('2'), show('3')]]
        self.assertEqual(sw.shows(rows), ['1', '2', '3'])
        self.assertEqual(sw.shows(rows, limit=2), ['1', '2'])

    def test_first_season_skips_specials(self):
        files = [{'season': 0, 'file': 'sp'}, {'season': 2, 'file': 'b'}, {'season': 1, 'file': 'a'}]
        self.assertEqual(sw.first_season(files), 'a')
        self.assertEqual(sw.first_season([{'season': 0, 'file': 'sp'}]), '')


class Run(unittest.TestCase):
    def test_warms_once_then_remembers(self):
        asked = []

        def rpc(path):
            asked.append(path)
            return [{'season': 1, 'file': 'S1'}] if 'seasons' in path else [{}] * 5
        with tempfile.TemporaryDirectory() as profile:
            self.assertEqual(sw.run(['7'], profile, rpc, lambda t: False, lambda: False), 1)
            self.assertEqual(len(asked), 2)
            self.assertEqual(sw.run(['7'], profile, rpc, lambda t: False, lambda: False), 0)

    def test_stops_while_a_video_plays(self):
        with tempfile.TemporaryDirectory() as profile:
            self.assertEqual(sw.run(['7'], profile, lambda p: [], lambda t: False, lambda: True), 0)


class HomeTop(unittest.TestCase):
    def test_each_tab_gets_its_own_hero(self):
        class X:
            def __init__(self, tab):
                self.tab, self.done = tab, []

            def getInfoLabel(self, label):
                return self.tab

            def executebuiltin(self, command):
                self.done.append(command)
        for tab, want in (('', 'SetFocus(4001)'), ('movies', 'SetFocus(14001)'), ('tv', 'SetFocus(24001)')):
            x = X(tab)
            hometop.run(x)
            self.assertEqual(x.done, [want])


class DownloadSheet(unittest.TestCase):
    def test_the_download_sheet_is_drawn_whole_so_its_buttons_are_on_screen(self):
        """PC #119 T103-T108: Pause / Cancel were below the 1080 screen."""
        import importlib.util
        spec = importlib.util.spec_from_file_location('column', Path(__file__).resolve().parents[1] / 'migration/windows/ui/column.py')
        column = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(column)
        self.assertTrue(column.PAGES['IOSLibraryItem.xml'].get('fit'))
        xml = ('<window><controls><control type="button" id="9201"><left>0</left><top>1932</top><width>10</width><height>134</height></control></controls></window>')
        out = column.wrap(xml, fit=True)
        self.assertIn('effect="zoom"', out)
        self.assertLessEqual((1932 + 134) * float(re.search(r'start="([\d.]+)"', out).group(1)) / 100, 1080.5)


class Precompile(unittest.TestCase):
    def test_compiles_only_tmdb_helper_and_script_modules_and_stops_on_exit(self):
        import os
        import precompile
        with tempfile.TemporaryDirectory() as addons:
            for name in ('plugin.video.themoviedb.helper', 'script.module.requests', 'plugin.video.other', 'skin.x'):
                os.mkdir(os.path.join(addons, name))
            seen, lines = [], []
            self.assertEqual(precompile.run(addons, lambda: False, lines.append, compile_dir=seen.append), 2)
            self.assertEqual([os.path.basename(x) for x in seen], ['plugin.video.themoviedb.helper', 'script.module.requests'])
            self.assertIn('2 add-ons compiled', lines[0])
            self.assertEqual(precompile.run(addons, lambda: True, lines.append, compile_dir=seen.append), 0)    # Kodi is closing

    def test_a_failure_is_logged_not_raised(self):
        import precompile
        lines = []
        self.assertEqual(precompile.run('/does/not/exist', lambda: False, lines.append), 0)
        self.assertIn('failed', lines[0])


class TabKey(unittest.TestCase):
    def test_tab_goes_to_the_pill_of_the_shown_tab_and_back_to_the_hero(self):
        class X:
            def __init__(self, tab, on_pill):
                self.tab, self.on_pill, self.done = tab, on_pill, []

            def getCondVisibility(self, c):
                return self.on_pill

            def getInfoLabel(self, label):
                return self.tab

            def executebuiltin(self, command):
                self.done.append(command)
        for tab, want in (('', 'SetFocus(101)'), ('movies', 'SetFocus(102)'), ('tv', 'SetFocus(104)')):
            x = X(tab, False)
            hometop.tabkey(x)
            self.assertEqual(x.done, [want])
        x = X('tv', True)
        hometop.tabkey(x)
        self.assertEqual(x.done, ['SetFocus(24001)'])           # from a pill: back to the hero

    def test_the_keymap_maps_tab_on_home_only(self):
        import xml.etree.ElementTree as ET
        root = ET.parse(Path(__file__).resolve().parents[1] / 'migration/windows/keymaps/desktop.xml').getroot()
        tabs = [(section.tag, key.text) for section in root for key in section.iter('tab')]
        self.assertEqual(tabs, [('Home', 'RunScript(service.kodi.windows.bootstrap,hometab)')])


class ShowCache(unittest.TestCase):
    def load(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('showcache', Path(__file__).resolve().parents[1] / 'migration/windows/showcache.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_only_tv_seasons_and_episodes_are_cached(self):
        sc = self.load()
        self.assertTrue(sc.cacheable('?info=seasons&tmdb_type=tv&tmdb_id=12'))
        self.assertTrue(sc.cacheable('?info=episodes&tmdb_type=tv&tmdb_id=12&season=1'))
        self.assertFalse(sc.cacheable('?info=trakt_calendar&tmdb_type=tv&tmdb_id=12'))
        self.assertFalse(sc.cacheable('?info=seasons&tmdb_type=movie&tmdb_id=12'))
        self.assertFalse(sc.cacheable('?info=seasons&tmdb_type=tv'))

    def test_forget_episodes_keeps_the_seasons(self):
        sc = self.load()
        with tempfile.TemporaryDirectory() as base:
            for name, kind in (('a.json', 'episodes'), ('b.json', 'seasons'), ('c.json', 'episodes')):
                (Path(base) / name).write_text(json.dumps({'kind': kind}))
            (Path(base) / 'bad.json').write_text('{')
            self.assertEqual(sc.forget_episodes(base), 3)             # two episode lists and the unreadable one
            self.assertEqual(sorted(p.name for p in Path(base).iterdir()), ['b.json'])
            self.assertEqual(sc.forget_episodes(base + '/missing'), 0)

    def test_prune_keeps_the_newest_listings(self):
        import os
        sc = self.load()
        with tempfile.TemporaryDirectory() as base:
            for n in range(5):
                path = Path(base) / ('%d.json' % n)
                path.write_text('{}')
                os.utime(path, (1000 + n, 1000 + n))
            self.assertEqual(sc.prune(base, keep=2), 3)
            self.assertEqual(sorted(p.name for p in Path(base).iterdir()), ['3.json', '4.json'])

    def test_the_package_hooks_tmdb_helper_once_and_ships_the_module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('windows_payload', Path(__file__).resolve().parent / 'windows_payload.py')
        payload = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        spec.loader.exec_module(payload)
        with tempfile.TemporaryDirectory() as addons:
            res = Path(addons) / 'plugin.video.themoviedb.helper/resources'
            res.mkdir(parents=True)
            (res / 'plugin.py').write_text("if __name__ == '__main__':\n    import sys\n    from tmdbhelper.lib.items.router import Router\n    Router(int(sys.argv[1]), sys.argv[2][1:]).run()\n")
            payload.add_showcache(Path(addons))
            text = (res / 'plugin.py').read_text()
            self.assertLess(text.index('showcache.serve'), text.index('from tmdbhelper'))
            self.assertTrue((res / 'showcache.py').is_file())
            (res / 'plugin.py').write_text('print(1)\n')
            with self.assertRaises(ValueError):
                payload.add_showcache(Path(addons))


class HelperSettings(unittest.TestCase):
    """Sir, 2026-12-23: plain names for TMDb Helper's two folders, no special:// path, typed keys as dots; nothing that is saved may change."""
    SETTING = '<setting id="%s" type="%s" label="%s" help=""><level>0</level>%s<control type="%s" format="%s">\n<heading>%s</heading>\n</control></setting>\n'
    WORDS = 'msgctxt "#32075"\nmsgid "TV"\nmsgstr ""\n\nmsgctxt "#32653"\nmsgid "Movies folder"\nmsgstr ""\n'

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('windows_payload', Path(__file__).resolve().parent / 'windows_payload.py')
        self.payload = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        spec.loader.exec_module(self.payload)
        rows = [('movies_library', 'path', '32653', '<default>special://profile/movies/</default>', 'button', 'path', '32653'), ('tvshows_library', 'path', '32075', '<default>special://profile/tvshows/</default>', 'button', 'path', '32075')]
        rows += [(key, 'string', '32001', '<default/><constraints><allowempty>true</allowempty></constraints>', 'edit', 'string', '32001') for key in self.payload.HELPER_KEYS]
        rows += [('mpaa_prefix', 'string', '32004', '<default>US</default>', 'edit', 'string', '32004')]
        self.page = '<settings version="1"><section id="x">' + ''.join(self.SETTING % row for row in rows) + '</section></settings>'

    def build(self, page, words=None):
        with tempfile.TemporaryDirectory() as addons:
            res = Path(addons) / 'plugin.video.themoviedb.helper/resources'
            (res / 'language/resource.language.en_gb').mkdir(parents=True)
            paths = (res / 'settings.xml', res / 'language/resource.language.en_gb/strings.po')
            for path, text in zip(paths, (page, words or self.WORDS)):
                path.write_bytes(text.encode('utf-8'))
            try:
                self.payload.plain_helper_settings(Path(addons))
            finally:
                self.after = [path.read_bytes().decode('utf-8') for path in paths]
        return self.after

    def test_names_and_dots_and_nothing_else(self):
        page, words = self.build(self.page)
        same = lambda text: [(s.get('id'), s.get('type'), s.findtext('default')) for s in ET.fromstring(text).iter('setting')]
        self.assertEqual(same(page), same(self.page))
        self.assertEqual(self.payload.helper_settings(page), self.payload.helper_settings(self.page))
        rows = {s.get('id'): s for s in ET.fromstring(page).iter('setting')}
        named = dict(re.findall(r'msgctxt "#(\d+)"\nmsgid "([^"]*)"', words))
        for ident, name in (('movies_library', 'Movies folder'), ('tvshows_library', 'TV shows folder')):
            self.assertEqual((named[rows[ident].get('label')], named[rows[ident].findtext('control/heading')], rows[ident].findtext('control/hidevalue')), (name, name, 'true'))
        self.assertEqual({i for i, s in rows.items() if s.findtext('control/hidden') == 'true'}, set(self.payload.HELPER_KEYS))
        self.assertTrue(words.startswith(self.WORDS.rstrip()))                      # the old names stay for everything else that uses them

    def test_a_saved_key_still_reads_back(self):
        saved = '<settings version="2"><setting id="omdb_apikey">made-up-1</setting></settings>'     # what Kodi saves: by id, as it is
        page = ET.fromstring(self.build(self.page)[0])
        for setting in ET.fromstring(saved):
            row = next(s for s in page.iter('setting') if s.get('id') == setting.get('id'))
            self.assertEqual((row.get('type'), row.find('control').get('type'), row.find('control').get('format'), setting.text), ('string', 'edit', 'string', 'made-up-1'))

    def test_an_unexpected_file_stops_the_build_untouched(self):
        for page, words in ((self.page.replace('id="omdb_apikey"', 'id="omdb"'), self.WORDS), (self.page.replace('type="button" format="path"', 'type="button" format="folder"'), self.WORDS),
                            (self.page, self.WORDS + 'msgctxt "#32991"\nmsgid "Taken"\nmsgstr ""\n')):
            with self.assertRaisesRegex(ValueError, 'TMDb Helper settings changed'):
                self.build(page, words)
            self.assertEqual(self.after, [page, words])


class WatchStop(unittest.TestCase):
    def test_a_stopped_video_drops_the_episode_lists(self):
        class Monitor:
            def __init__(self):
                self.n = 0

            def waitForAbort(self, t):
                self.n += 1
                return self.n > 4

        states = iter([True, True, False, False])

        class Xbmc:
            def getCondVisibility(self, c):
                return next(states)
        calls, lines = [], []
        sw.watch_stop(Xbmc(), Monitor(), 'base', lambda b: calls.append(b) or 2, lines.append)
        self.assertEqual(calls, ['base'])
        self.assertIn('2 saved episode lists', lines[0])


class QueuedBox(unittest.TestCase):
    def test_only_a_fresh_stamp_closes_a_box(self):
        import queued_box
        self.assertTrue(queued_box.due('100.0', 105.0))
        self.assertFalse(queued_box.due('100.0', 200.0))
        self.assertFalse(queued_box.due('', 105.0))
        self.assertFalse(queued_box.due('x', 105.0))


class ShowSeasonsHeader(unittest.TestCase):
    def test_no_zero_seasons(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import show
        text = show.variables()
        self.assertIn('Windows_Show_Seasons', text)
        own = text.split('<variable name="Windows_Show_Seasons">')[1].split('</variable>')[0]
        self.assertNotIn('NumItems', own)       # the list's own number has Specials and Groups in it: Breaking Bad said 7 Seasons
        self.assertRegex(own, r'ListItemAbsolute\(0\)\.Season,1\) \+ !Integer[^"]*">  \u00b7  1 [^<]+</value>')      # one season has its own word
        self.assertIn('<value>$VAR[Portrait_Show_Seasons,  \u00b7  ]</value>', own)       # the rest is counted once, for phones and PCs


class LibraryManagerFit(unittest.TestCase):
    def test_list_sized_by_bottom_gets_a_height_and_the_page_is_drawn_whole(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import column
        xml = '<window><controls><control type="grouplist" id="9300"><top>450</top><width>1080</width><bottom>0</bottom></control></controls></window>'
        out = column.wrap(xml, **column.PAGES['IOSLibraryFiles.xml'])
        self.assertIn('<height>1640</height>', out)
        self.assertNotIn('<bottom>', out)
        self.assertIn('zoom', out)


class HomePillsSideways(unittest.TestCase):
    def test_right_and_left_step_between_the_pills(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        import inspect
        from ui import home
        self.assertIn('def beside', inspect.getsource(home))        # shared with Library and Search since Version 1.4
        self.assertIn("sideways(index, 1, 'onright')", inspect.getsource(home))


class SubtitleKeyFlow(unittest.TestCase):
    def test_decide(self):
        import subtitle_key as sk
        self.assertEqual(sk.decide('later', None, False)[0], 'closing')
        self.assertEqual(sk.decide('open', None, False)[0], 'ask')
        self.assertEqual(sk.decide('paste', '  abc  ', False)[0], 'saved')
        self.assertEqual(sk.decide('paste', '', False)[0], 'ask')
        self.assertEqual(sk.decide('paste', None, False)[0], 'ask')

    def test_card_has_three_buttons_and_no_key_text(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import subtitlekey
        text = subtitlekey.window()
        for ident in (9831, 9832, 9833):
            self.assertIn('id="%d"' % ident, text)
        self.assertIn('Window.Property(SubKey.note)', text)

    def test_accounts_page_has_optional_with_trakt_and_subtitles(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import accountspage
        text = accountspage.page()
        self.assertIn('OPTIONAL', text)
        self.assertIn('id="9631"', text)
        self.assertIn('subtitlekey', text)
        self.assertLess(text.index('STORAGE'), text.index('OPTIONAL'))

    def test_first_run_has_seven_steps_in_four_groups(self):      # first-run-signin board, 2026-12-22 (was five steps in two groups)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import onboarding
        import reimagined_wordsui
        text = reimagined_wordsui.english(onboarding.navigate(onboarding.page()))
        for ident in range(9100, 9107):
            self.assertIn('id="%d"' % ident, text)
        for group in ('STREAMING', 'LIBRARY', 'WATCH HISTORY', 'MORE'):
            self.assertIn(group, text)
        self.assertIn('Subtitles', text)
        self.assertIn('Notifications', text)


class TraktCodeInAddress(unittest.TestCase):
    def test_open_link_carries_the_code(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows'))
        from ui import signin
        text = signin.window(signin.sd.TRAKT)
        self.assertIn('trakt.tv/activate/$INFO[Control.GetLabel(204)]', text)
        self.assertNotIn('trakt.tv/activate)', text)


class FocusWarm(unittest.TestCase):
    """WIN-155: the cursor resting on a show warms it; moving on before the dwell, a video, or a movie does not."""
    class Kodi:
        def __init__(self, stream):
            self.stream = iter(stream); self.now = ('', '')
        def next(self):
            self.now = next(self.stream)
        def getInfoLabel(self, label):
            kind, tmdb = self.now
            return kind if label == 'ListItem.DBType' else tmdb
        def getCondVisibility(self, text):
            return False

    class Monitor:
        def __init__(self, kodi):
            self.kodi = kodi
        def waitForAbort(self, seconds):
            try:
                self.kodi.next()
            except StopIteration:
                return True
            return False

    def run_with(self, stream):
        asked = []
        kodi = self.Kodi(stream)
        ticks = iter(range(1000))
        with tempfile.TemporaryDirectory() as profile:
            sw.focus_warm(kodi, self.Monitor(kodi), profile, lambda path: asked.append(path) or ([{'season': 1, 'file': 'S1'}] if 'seasons' in path else []), lambda t: None,
                          dwell=2, clock=lambda: next(ticks) * 0.5)
        return asked

    def test_a_show_under_the_cursor_is_warmed_once(self):
        show_ = ('tvshow', '55')
        asked = self.run_with([show_] * 12)
        self.assertEqual(len(asked), 2)   # seasons, then season 1

    def test_unchanged_focus_does_not_reopen_the_disk_marker_every_dwell(self):
        from unittest.mock import patch
        show_ = ('tvshow', '55')
        with patch.object(sw, 'run', return_value=0) as warm:
            self.run_with([show_] * 60)
        self.assertEqual(warm.call_count, 1)

    def test_a_cursor_that_moves_on_or_a_movie_warms_nothing(self):
        self.assertEqual(self.run_with([('tvshow', '1'), ('tvshow', '2'), ('tvshow', '3'), ('movie', '4')] * 3), [])


class PrecompilePackageCache(unittest.TestCase):
    def test_warm_package_skips_walk_and_compile_but_new_package_runs(self):
        import json
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            addons = root / 'addons'
            (addons / 'plugin.video.themoviedb.helper').mkdir(parents=True)
            manifest = root / 'windows-manifest.json'
            manifest.write_text(json.dumps({'files': {}}))
            marker = str(root / 'profile/precompile.json')
            compiled = []
            precompile.run(str(addons), lambda: False, lambda text: None, compile_dir=compiled.append, marker=marker)
            self.assertEqual(len(compiled), 1)
            with patch.object(precompile, 'pyc_count', side_effect=AssertionError('warm launch walked add-ons')):
                precompile.run(str(addons), lambda: False, lambda text: None, compile_dir=compiled.append, marker=marker)
            self.assertEqual(len(compiled), 1)
            manifest.write_text(json.dumps({'files': {'new.py': 'changed'}}))
            precompile.run(str(addons), lambda: False, lambda text: None, compile_dir=compiled.append, marker=marker)
            self.assertEqual(len(compiled), 2)

    def test_failed_compile_does_not_mark_the_package_warm(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            addons = root / 'addons'
            (addons / 'script.module.test').mkdir(parents=True)
            (root / 'windows-manifest.json').write_text('{}')
            marker = root / 'precompile.json'
            precompile.run(str(addons), lambda: False, lambda text: None, compile_dir=lambda folder: False, marker=str(marker))
            self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()

"""Roadmap 1C.4: TMDb Helper's details for the titles on screen are fetched in the background before Play is tapped."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'scripts'))
import details_warm as dw

WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py'


def movie(tmdb):
    return {'label': 'M' + tmdb, 'path': 'plugin://x', 'info': {'mediatype': 'movie'}, 'ids': {'tmdb': tmdb}}


def show(tmdb):
    return {'label': 'S' + tmdb, 'path': 'plugin://x', 'info': {'mediatype': 'tvshow'}, 'props': {'tmdb_id': tmdb}}


class Targets(unittest.TestCase):
    def test_hero_items_and_continue_records_become_targets(self):
        self.assertEqual(dw.from_item(movie('11')), {'tmdb_type': 'movie', 'tmdb_id': '11'})
        self.assertEqual(dw.from_item(show('22')), {'tmdb_type': 'tv', 'tmdb_id': '22'})
        for bad in (None, {}, {'info': {'mediatype': 'season'}, 'ids': {'tmdb': '1'}}, {'info': {'mediatype': 'movie'}, 'ids': {'tmdb': 'x'}}):
            self.assertIsNone(dw.from_item(bad))
        self.assertEqual(dw.from_continue({'kind': 'episode', 'tmdb_id': '33', 'season': '2', 'episode': '5'}),
                         {'tmdb_type': 'tv', 'tmdb_id': '33', 'season': '2', 'episode': '5'})
        self.assertEqual(dw.from_continue({'kind': 'movie', 'tmdb_id': '44'}), {'tmdb_type': 'movie', 'tmdb_id': '44'})
        self.assertIsNone(dw.from_continue({'kind': 'movie', 'tmdb_id': ''}))

    def test_continue_watching_comes_first_newest_first_then_the_first_three_of_each_hero(self):
        found = dw.collect([[movie('1'), movie('2'), movie('3'), movie('4')], [show('5')]],
                           [{'kind': 'movie', 'tmdb_id': '90', 'played': 1}, {'kind': 'movie', 'tmdb_id': '91', 'played': 9}])
        self.assertEqual([t['tmdb_id'] for t in found], ['91', '90', '1', '2', '3', '5'])

    def test_no_duplicates_and_a_limit(self):
        self.assertEqual(len(dw.collect([[movie('1'), movie('1')]], [{'kind': 'movie', 'tmdb_id': '1'}])), 1)
        many = [[movie(str(n)) for n in range(3)] for _ in range(1)]
        self.assertEqual(len(dw.collect(many * 6, [], limit=4)), 3)    # duplicates collapse
        self.assertEqual(len(dw.collect([[movie(str(n))] for n in range(30)], [], limit=5)), 5)

    def test_the_route_url_uses_the_helper_and_its_own_info_name(self):
        url = dw.url({'tmdb_type': 'tv', 'tmdb_id': '7', 'season': '1', 'episode': '2'})
        self.assertTrue(url.startswith('plugin://plugin.video.themoviedb.helper/?'))
        for part in ('info=ios_warm', 'tmdb_type=tv', 'tmdb_id=7', 'season=1', 'episode=2'):
            self.assertIn(part, url)


class Run(unittest.TestCase):
    def test_each_title_is_asked_once_per_ttl_and_never_during_a_video(self):
        with tempfile.TemporaryDirectory() as profile:
            asked, clock = [], [1000.0]
            targets = [{'tmdb_type': 'movie', 'tmdb_id': '1'}, {'tmdb_type': 'movie', 'tmdb_id': '2'}]
            kw = dict(run_plugin=asked.append, wait=lambda s: False, now=lambda: clock[0], pause=0)
            self.assertEqual(dw.run(targets, profile, busy=lambda: False, **kw), 2)
            self.assertEqual(dw.run(targets, profile, busy=lambda: False, **kw), 0)            # asked already
            clock[0] += dw.TTL + 1
            self.assertEqual(dw.run(targets[:1], profile, busy=lambda: False, **kw), 1)       # the TTL ran out
            self.assertEqual(dw.run([{'tmdb_type': 'movie', 'tmdb_id': '3'}], profile, busy=lambda: True, **kw), 0)
            self.assertEqual(len(asked), 3)
            self.assertTrue(all('info=ios_warm' in u for u in asked))

    def test_it_stops_when_kodi_exits_and_survives_a_damaged_marker(self):
        with tempfile.TemporaryDirectory() as profile:
            marker = Path(profile) / dw.MARKER
            marker.parent.mkdir(parents=True)
            marker.write_text('not json')
            asked = []
            n = dw.run([{'tmdb_type': 'movie', 'tmdb_id': str(i)} for i in range(5)], profile, asked.append, lambda s: True, lambda: False)
            self.assertEqual((n, len(asked)), (1, 1))


class Route(unittest.TestCase):
    def load(self):
        spec = importlib.util.spec_from_file_location('watch_warm', WATCH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_warm_details_builds_the_same_details_play_uses(self):
        m, built = self.load(), []

        class Details(object):
            def __init__(self, *args):
                built.append(args)

            @property
            def details(self):
                built.append('fetched')
                return object()
        self.assertTrue(m.warm_details({'tmdb_type': 'tv', 'tmdb_id': '7', 'season': '1', 'episode': '2'}, Details))
        self.assertEqual(built, [('tv', '7', '1', '2'), 'fetched'])
        built.clear()
        self.assertTrue(m.warm_details({'tmdb_type': 'movie', 'tmdb_id': '9'}, Details))
        self.assertEqual(built[0], ('movie', '9', None, None))

    def test_bad_requests_and_failures_are_quiet(self):
        m = self.load()

        class Broken(object):
            def __init__(self, *args):
                raise RuntimeError('synthetic')
        self.assertFalse(m.warm_details({'tmdb_type': 'movie', 'tmdb_id': '9'}, Broken))
        self.assertFalse(m.warm_details({'tmdb_type': 'person', 'tmdb_id': '9'}, Broken))
        self.assertFalse(m.warm_details({'tmdb_type': 'movie', 'tmdb_id': 'x'}, Broken))

    def test_the_build_adds_the_route_to_tmdb_helper_and_stops_when_the_anchor_moves(self):
        from build_import_review import patch_helper
        prefix = 'plugin.video.themoviedb.helper/'
        tmdb = ROOT / 'scripts'
        source = (Path(__file__).resolve().parent / 'test_import_builder.py').read_text()
        self.assertIn('patch_helper', source)           # the existing fixture builder lives there
        import test_import_builder as builder
        case = builder.BuilderTests()
        p, files = case.fixture()
        router = p + 'resources/tmdbhelper/lib/items/router.py'
        files[router] = (b"class Router:\n    def run(self):\n        if self.params.get('info') == 'play':\n            return self.play_player()\n"
                         b"        self.get_held_directory()\n    def play_player(self):\n"
                         b"        play_player(handle=self.handle if self.handle != -1 else None, **self.params)\n")
        out, changes = patch_helper(files, 'plugin.video.themoviedb.helper')
        text = out[router].decode()
        self.assertLess(text.index("'ios_warm'"), text.index("== 'play'"))
        compile(text, 'router.py', 'exec')
        self.assertTrue(any('titles on screen' in c for c in changes))
        p, files = case.fixture()
        files[router] = b"class Router:\n    def run(self):\n        self.get_held_directory()\n    def play_player(self):\n" \
                        b"        play_player(handle=self.handle if self.handle != -1 else None, **self.params)\n"
        with self.assertRaisesRegex(AssertionError, 'background details'):      # 6.22 lost four of our changes without a word
            patch_helper(files, 'plugin.video.themoviedb.helper')

    def test_the_build_removes_the_fixed_two_second_wait_before_every_play(self):
        from build_import_review import patch_helper
        import test_import_builder as builder
        case = builder.BuilderTests()
        p, files = case.fixture()
        path = p + 'resources/tmdbhelper/lib/player/action/reupdate.py'
        files[path] = (b"class R:\n    def run(self):\n        if not self.folder_path:\n            return\n"
                       b"        self.xbmc_monitor.waitForAbort(2)  # Wait a moment for kodi to update container properly\n"
                       b"        if self.is_current_folder_path:\n            return\n")
        out, changes = patch_helper(files, 'plugin.video.themoviedb.helper')
        text = out[path].decode()
        self.assertNotIn('waitForAbort', text)
        self.assertIn('if self.is_current_folder_path', text)
        compile(text, 'reupdate.py', 'exec')
        self.assertTrue(any('2 s wait' in c for c in changes))
        p, files = case.fixture()
        files[path] = b"class R:\n    def run(self):\n        self.xbmc_monitor.waitForAbort(3)\n"
        with self.assertRaisesRegex(AssertionError, '2 s wait'):
            patch_helper(files, 'plugin.video.themoviedb.helper')

    def test_an_empty_list_is_not_kept(self):
        from build_import_review import patch_helper
        import test_import_builder as builder
        case = builder.BuilderTests()
        p, files = case.fixture()
        path = p + 'resources/tmdbhelper/lib/items/directories/lists_default.py'
        files[path] = (b"class ListProperties:\n    def get_cached_items(self, *args, **kwargs):\n        return self.get_uncached_items(*args, **kwargs)\n\n"
                       b"    def get_uncached_items(self, *args, **kwargs):\n        return self.answer\n")
        out, _ = patch_helper(files, 'plugin.video.themoviedb.helper')
        space = {}
        exec(out[path].decode(), space)
        lists = space['ListProperties']()
        for lists.answer, kept in (({'items': [], 'pages': 0, 'count': 0}, None), (None, None), ({'items': [1], 'pages': 2}, {'items': [1], 'pages': 2}),
                                    ([], None), ([{'label': 'S1 E2'}], [{'label': 'S1 E2'}])):      # Airing next comes back as a plain list (sync/lists_airingnext.py)
            self.assertEqual(lists.get_cached_items(), kept)      # None is what the add-on's store hands back as nothing
        p, files = case.fixture()
        files[path] = b"class ListProperties:\n    pass\n"
        with self.assertRaisesRegex(AssertionError, 'empty lists'):
            patch_helper(files, 'plugin.video.themoviedb.helper')

    def test_windows_line_endings_are_read_like_the_others(self):
        from build_import_review import patch_helper
        import test_import_builder as builder
        p, files = builder.BuilderTests().fixture()
        path = p + 'resources/tmdbhelper/lib/player/action/reupdate.py'
        files[path] = (b"class R:\r\n    def run(self):\r\n        self.xbmc_monitor.waitForAbort(2)  # Wait a moment for kodi to update container properly\r\n        return\r\n")
        out, _ = patch_helper(files, 'plugin.video.themoviedb.helper')
        self.assertNotIn(b'waitForAbort', out[path])


if __name__ == '__main__':
    unittest.main()

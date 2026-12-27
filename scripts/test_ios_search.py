"""Board 12: the Search page's All results in MOVIES / TV SHOWS sections (ios_search.py in the watch add-on)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1] / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
spec = importlib.util.spec_from_file_location('ios_search', LIB / 'ios_search.py')
ios_search = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ios_search)


class Sections(unittest.TestCase):
    def test_headings_lead_each_section_and_empty_ones_go(self):
        out = ios_search.grouped([('movie', 'MOVIES', [{'label': 'The Maze Runner'}]), ('tv', 'TV SHOWS', [])])
        self.assertEqual(out, [('header', 'MOVIES'), ('item', 'movie', {'label': 'The Maze Runner'})])

    def test_each_section_keeps_its_best_few(self):
        out = ios_search.grouped([('movie', 'MOVIES', [{'label': str(n)} for n in range(20)]), ('tv', 'TV SHOWS', [{'label': 'a'}])])
        self.assertEqual([e[0] for e in out].count('item'), ios_search.PER_SECTION + 1)
        self.assertEqual(out[ios_search.PER_SECTION + 1], ('header', 'TV SHOWS'))

    def test_both_searches_asked_in_order(self):
        asked = []

        def rpc(text):
            path = json.loads(text)['params']['directory']
            asked.append(path)
            kind = 'movie' if 'tmdb_type=movie' in path else 'tv'
            return json.dumps({'result': {'files': [{'label': kind + ' hit'}]}})
        result = ios_search.fetch(rpc, 'maze runner')
        self.assertEqual([(k, t, [f['label'] for f in files]) for k, t, files in result],
                         [('movie', 'MOVIES', ['movie hit']), ('tv', 'TV SHOWS', ['tv hit'])])
        self.assertTrue(all('query=maze%20runner' in p for p in asked))

    def test_a_failed_search_is_an_empty_section(self):
        result = ios_search.fetch(lambda text: 'not json', 'x')
        self.assertEqual([files for _, _, files in result], [[], []])

    def test_tmdb_is_asked_directly_and_the_helper_only_when_that_fails(self):
        import io
        seen = []

        class Reply(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def web(url, timeout=0):
            seen.append(url)
            if '/search/tv' in url:
                raise OSError('offline')
            return Reply(json.dumps({'results': [{'id': 7, 'title': 'Zorro', 'release_date': '1998-07-17', 'poster_path': '/p.jpg', 'overview': 'x'}]}).encode())
        helper = []

        def rpc(text):
            helper.append(json.loads(text)['params']['directory'])
            return json.dumps({'result': {'files': [{'file': 'plugin://h/tv', 'label': 'Z show', 'filetype': 'directory'}]}})
        result = dict((kind, files) for kind, _, files in ios_search.fetch(rpc, 'zorro', urlopen=web, key='abc'))
        self.assertEqual(result['movie'][0]['file'], 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=7')
        self.assertEqual(result['movie'][0]['filetype'], 'file')
        self.assertEqual(result['movie'][0]['year'], 1998)
        self.assertTrue(result['movie'][0]['art']['poster'].endswith('/w500/p.jpg'))
        self.assertEqual(result['tv'][0]['file'], 'plugin://h/tv')        # the web request failed: TMDb Helper answered
        self.assertEqual(len(helper), 1)                                  # and was not asked for the movies
        self.assertTrue(all('api_key=abc' in u for u in seen))

    def test_without_a_key_the_helper_answers_as_before(self):
        helper = []
        ios_search.fetch(lambda t: helper.append(t) or '{}', 'x', urlopen=lambda *a, **k: 1 / 0, key='')
        self.assertEqual(len(helper), 2)


class SearchCache(unittest.TestCase):
    def test_a_query_is_kept_and_answered_from_the_saved_result(self):
        store = {}
        read = lambda p: store[p]
        write = lambda p, text: store.__setitem__(p, text)
        found = [('movie', 'MOVIES', [{'label': 'Casino', 'file': 'a'}]), ('tv', 'TV SHOWS', [])]
        ios_search.remember('Casino', found, 'f', 1000.0, read=read, write=write)
        again = ios_search.cached('casino', 'f', 1100.0, read=read)
        self.assertEqual(again[0][2][0]['label'], 'Casino')

    def test_an_old_or_empty_result_is_not_used(self):
        store = {}
        read = lambda p: store[p]
        write = lambda p, text: store.__setitem__(p, text)
        ios_search.remember('Casino', [('movie', 'MOVIES', [{'label': 'Casino'}])], 'f', 1000.0, read=read, write=write)
        self.assertIsNone(ios_search.cached('Casino', 'f', 1000.0 + ios_search.CACHE_SECONDS + 1, read=read))
        ios_search.remember('Nothing', [('movie', 'MOVIES', []), ('tv', 'TV SHOWS', [])], 'f', 1000.0, read=read, write=write)
        self.assertIsNone(ios_search.cached('Nothing', 'f', 1001.0, read=read))

    def test_only_the_newest_queries_are_kept(self):
        store = {}
        read = lambda p: store[p]
        write = lambda p, text: store.__setitem__(p, text)
        for n in range(ios_search.CACHE_KEEP + 5):
            ios_search.remember('q%d' % n, [('movie', 'MOVIES', [{'label': str(n)}])], 'f', 1000.0 + n, read=read, write=write)
        import json
        self.assertEqual(len(json.loads(store['f'])), ios_search.CACHE_KEEP)
        self.assertIsNone(ios_search.cached('q0', 'f', 1100.0, read=read))


if __name__ == '__main__':
    unittest.main()

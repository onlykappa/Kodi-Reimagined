"""Version 1.1: the Premiumize cloud as a Library source (premiumize_library.py), shaped like drivelibrary's listings. Fake folder/list answers; no service is contacted."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode = True
import more_token
import premiumize_library as pl

MB = 1024 * 1024
TREE = {
    '': [{'type': 'folder', 'id': 'f1', 'name': 'Society.of.the.Snow.2023.1080p.WEB-DL.x265'}, {'type': 'folder', 'id': 'f2', 'name': 'Breaking.Bad.S01.1080p.BluRay'},
         {'type': 'file', 'id': 'v1', 'name': 'The.Killer.2023.1080p.WEB.mkv', 'size': 4000 * MB}, {'type': 'file', 'id': 'x1', 'name': 'notes.txt', 'size': 10}],
    'f1': [{'type': 'file', 'id': 'v2', 'name': 'movie.mkv', 'size': 6000 * MB}, {'type': 'file', 'id': 's0', 'name': 'sample.mkv', 'size': 20 * MB}],
    'f2': [{'type': 'file', 'id': 'e1', 'name': 'Breaking.Bad.S01E01.Pilot.mkv', 'size': 900 * MB}, {'type': 'file', 'id': 'e2', 'name': 'S01E02.mkv', 'size': 900 * MB},
           {'type': 'folder', 'id': 'f3', 'name': 'Extras'}],
    'f3': [{'type': 'file', 'id': 'tr', 'name': 'trailer.mkv', 'size': 30 * MB}],
}


class Fake(object):
    def __init__(self, tree=TREE, fail=None):
        self.tree, self.fail, self.calls = tree, fail, []

    def __call__(self, method, url, data=None, headers=None):
        self.calls.append(url)
        if self.fail:
            raise self.fail
        if '/api/folder/list' in url:
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            return json.dumps({'status': 'success', 'content': self.tree.get((q.get('id') or [''])[0], [])}).encode()
        if '/api/item/details' in url:
            return json.dumps({'status': 'success', 'id': 'v2', 'link': 'https://cdn.example/v2.mkv'}).encode()
        raise AssertionError(url)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/'
        more_token.save('premiumize', {'access': 'K', 'method': 'apikey'}, self.p)


class Library(Case):
    def test_movies_come_from_loose_files_and_named_folders_not_samples_or_trailers(self):
        movies, drive_id = pl.listing('movie', self.p, request=Fake())
        self.assertEqual(drive_id, 'premiumize')
        self.assertEqual([(m['title'], m['year'], m['id']) for m in movies], [('Society of the Snow', '2023', 'v2'), ('The Killer', '2023', 'v1')])

    def test_shows_group_episodes_even_when_a_file_is_only_s01e02(self):
        shows, _ = pl.listing('tv', self.p, request=Fake())
        self.assertEqual([(s['title'], s['id']) for s in shows], [('Breaking Bad', 'pm:breakingbad')])
        eps, _ = pl.listing('tv', self.p, 'pm:breakingbad', request=Fake())
        self.assertEqual([(e['season'], e['episode'], e['id']) for e in eps], [('1', '1', 'e1'), ('1', '2', 'e2')])

    def test_the_second_open_uses_the_saved_list_and_fresh_scans_again(self):
        fake = Fake()
        pl.listing('movie', self.p, request=fake)
        n = len(fake.calls)
        pl.listing('tv', self.p, request=fake)
        self.assertEqual(len(fake.calls), n)
        pl.listing('movie', self.p, request=fake, fresh=True)
        self.assertGreater(len(fake.calls), n)

    def test_signed_out_lists_nothing_and_asks_nothing(self):
        more_token.clear('premiumize', self.p)
        fake = Fake()
        self.assertEqual(pl.listing('movie', self.p, request=fake), ([], None))
        self.assertEqual(fake.calls, [])

    def test_offline_keeps_the_last_list_but_a_fresh_ask_says_so(self):
        import urllib.error
        pl.listing('movie', self.p, request=Fake())
        down = Fake(fail=urllib.error.URLError('down'))
        movies, _ = pl.listing('movie', self.p, request=down, now=lambda: 9e12)
        self.assertEqual(len(movies), 2)
        with self.assertRaises(Exception):
            pl.listing('movie', self.p, request=down, fresh=True)

    def test_the_service_scans_only_when_the_list_is_old_and_signing_out_forgets_it(self):
        self.assertEqual(pl.refresh_stale(self.p, request=Fake()), ['premiumize'])
        self.assertEqual(pl.refresh_stale(self.p, request=Fake()), [])
        pl.forget(self.p)
        self.assertEqual(pl.held(self.p), {})

    def test_play_asks_premiumize_for_the_link_now(self):
        self.assertEqual(pl.resolve('v2', self.p, Fake()), 'https://cdn.example/v2.mkv')
        self.assertIn('action=pm_play&id=v2', pl.play_url('v2'))


if __name__ == '__main__':
    unittest.main()

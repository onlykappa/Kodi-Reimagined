import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
"""A site that gives Play real results is not called broken by Check (build 17: Pirate Bay, Torz, LimeTorrents and Kick4ss were)."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import independent_sites as sites  # noqa: E402
import stream_providers  # noqa: E402
import torrent_gate  # noqa: E402


def rows(name, digest):
    return json.dumps([{'name': name, 'info_hash': digest * 40, 'seeders': '9', 'size': '1000'}])


class AsPlayAsks(unittest.TestCase):
    def check(self, fetch):
        with mock.patch.object(torrent_gate, 'needed', return_value=False):
            return stream_providers.check(sites.Apibay(), fetch, sleep=lambda seconds: None)

    def test_the_newest_item_not_found_by_name_is_not_a_broken_search_when_a_known_film_is_found(self):
        def fetch(url, timeout):
            if 'precompiled' in url:
                return rows('Brand.New.Upload.2026', 'a')
            return rows('Heat 1995 1080p BluRay', 'b') if unquote(url).split('q=')[1].startswith('Heat') else rows('No results returned', '0')
        record = self.check(fetch)
        self.assertEqual((record['result'], record['state'], record['found'] > 0), ('Working', 'working', True))

    def test_a_redirect_written_in_lower_case_is_followed(self):
        asked = []

        def fetch(url, timeout):
            asked.append(url.split('/')[2])
            if 'limetorrents.lol' in url:
                raise HTTPError(url, 301, '', {'location': url.replace('.lol', '.fun')}, None)
            raise ValueError('page not needed here')
        with mock.patch.object(torrent_gate, 'needed', return_value=False):
            stream_providers.check(next(a for a in sites.SIMPLE if a.name == 'limetorrents'), fetch, sleep=lambda seconds: None)
        self.assertEqual(asked[:2], ['www.limetorrents.lol', 'www.limetorrents.fun'])

    def test_the_same_list_for_any_title_is_not_working(self):
        record = self.check(lambda url, timeout: rows('Some.Other.Film.2011.1080p', 'c'))
        self.assertEqual((record['state'], record['evidence']['matched']), ('unmatched', 0))

    def test_a_refusal_at_the_film_search_is_not_called_a_broken_search(self):
        def fetch(url, timeout):
            if 'precompiled' in url:
                return rows('Brand.New.Upload.2026', 'a')
            if unquote(url).split('q=')[1].startswith('Heat'):
                raise HTTPError(url, 403, '', {}, None)
            return rows('No results returned', '0')
        self.assertEqual(self.check(fetch)['result'], 'Refuses us')

    def test_a_list_that_cannot_be_read_and_no_film_is_not_working(self):
        record = self.check(lambda url, timeout: '<html>new layout</html>' if 'precompiled' in url else rows('No results returned', '0'))
        self.assertEqual((record['result'], record['state']), ('Site changed', 'failed'))

    def test_a_refusal_stays_a_refusal_and_nothing_more_is_asked(self):
        asked = []

        def fetch(url, timeout):
            asked.append(url)
            raise HTTPError(url, 403, '', {}, None)
        self.assertEqual((self.check(fetch)['result'], len(asked)), ('Refuses us', 1))


if __name__ == '__main__':
    unittest.main()

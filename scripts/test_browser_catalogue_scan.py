"""In-app coverage job limits and Stop, with fake pages/clock only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import unittest
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import browser_catalogue_scan as scan


class Scan(unittest.TestCase):
    def setUp(self):
        self.now, self.calls = 0, []

    def sleep(self, seconds):
        self.now += seconds

    def request(self, profile, url, seconds, cancel, permitted):
        self.calls.append((url, self.now))
        n = len(self.calls)
        return {'state': 'readable', 'rows': [{'torrent_hash': str(n) * 40}, {'torrent_hash': str(n + 1) * 40}],
                'next_url': 'https://uindex.org/search.php?c=0&p=' + str(n + 1) if n < 5 else None}

    def run_scan(self, **kwargs):
        return scan.run('isolated-profile', request=self.request, clock=lambda: self.now, sleep=self.sleep, **kwargs)

    def test_five_pages_follow_actual_links_with_two_second_gaps_and_dedup(self):
        result = self.run_scan(pages=5)
        self.assertEqual((result['pages'], result['requests'], result['unique_hashes'], result['complete']), (5, 5, 6, True))
        self.assertTrue(all(b[1] - a[1] >= 1.999 for a, b in zip(self.calls, self.calls[1:])))

    def test_chosen_page_cap_is_not_a_complete_site_claim(self):
        result = self.run_scan(pages=3)
        self.assertEqual((result['pages'], result['reason'], result['complete']), (3, 'page-cap', False))

    def test_stop_between_pages_never_requests_another(self):
        result = self.run_scan(pages=5, cancel=lambda: bool(self.calls))
        self.assertEqual((len(self.calls), result['reason']), (1, 'stopped'))

    def test_closed_permission_never_requests_a_page(self):
        self.run_scan(permitted=lambda: False)
        self.assertEqual(self.calls, [])

    def test_changed_search_or_external_next_link_is_not_followed(self):
        for next_url in ('https://example.invalid/search.php?p=2', 'https://uindex.org/search.php?search=changed&p=2'):
            self.calls = []

            def request(*args):
                self.calls.append(args[1])
                return {'state': 'readable', 'rows': [{'torrent_hash': '1' * 40}], 'next_url': next_url}

            result = scan.run('isolated-profile', request=request, clock=lambda: self.now, sleep=self.sleep)
            self.assertEqual(len(self.calls), 1)
            self.assertFalse(result['complete'])

    def test_rejected_next_link_is_not_claimed_as_end_of_list(self):
        result = scan.run('isolated-profile', request=lambda *args: {'state': 'readable', 'rows': [], 'next_rejected': True})
        self.assertFalse(result['complete'])
        self.assertEqual(result['reason'], 'unapproved-next-page')

    def test_refusal_stops_without_retrying(self):
        calls = []
        def request(*args):
            calls.append(1)
            return {'state': 'verification-needed', 'rows': []}
        result = scan.run('isolated-profile', request=request)
        self.assertEqual((len(calls), result['reason']), (1, 'verification-needed'))


if __name__ == '__main__':
    unittest.main()

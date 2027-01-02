"""Offline regression coverage for approved UIndex lists and catalog browsing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import unittest
import types
from unittest import mock
from pathlib import Path
import shared_files

sys.path.insert(0, str(shared_files.LIB))
from provider_candidate_uindex import UIndex, unique, Featured
import independent_sites as sites
import uindex_browse


def html(digest='1' * 40, seeders=5):
    return ('<table><tr><td><a class="uk-link" title="Example 2020" href="/view/1">Example</a>'
            '<a href="magnet:?xt=urn:btih:%s">Magnet</a></td>'
            '<td class="c-seed">%d</td><td class="c-size">1 GB</td></tr></table>') % (digest, seeders)


class Lists(unittest.TestCase):
    def test_configured_chrome_is_optional_for_normal_public_list_searches(self):
        with mock.patch('browser_native_bridge.existing', return_value=object()):
            urls = []
            rows = UIndex().collect(lambda url: urls.append(url) or html(), {})
        self.assertEqual(len(urls), 4)
        self.assertFalse(any('search.php' in url for url in urls))
        self.assertEqual(len(rows), 1)

    def test_enabled_once(self):
        self.assertEqual(sites.SITES.count('uindex'), 1)

    def test_four_public_lists_include_year_and_all_time(self):
        adapter = UIndex()
        urls = []
        rows = adapter.collect(lambda url: urls.append(url) or html(), {})
        self.assertEqual(len(urls), 4)
        self.assertIn('https://uindex.org/top.php?t=1y', urls)
        self.assertIn('https://uindex.org/top.php?t=all', urls)
        self.assertFalse(any('search.php' in url for url in urls))
        self.assertEqual(len(rows), 1)

    def test_hash_dedup_keeps_best_seed_count(self):
        rows = UIndex().parse(html(seeders=2) + html(seeders=8), {})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['seeders'], 8)

    def test_different_encodes_remain_distinct(self):
        self.assertEqual(len(UIndex().parse(html() + html('2' * 40), {})), 2)

    def test_no_forty_row_cutoff_before_matching(self):
        text = ''.join(html('%040x' % i) for i in range(1, 101))
        self.assertEqual(len(UIndex().parse(text, {})), 100)

    def test_featured_is_catalog_not_source_rows(self):
        text = ('<a class="fm-card" href="/search.php?search=Example+2020&amp;c=1">Example</a>'
                '<a href="/featured.php?p=32">32</a>')
        urls = []
        rows, last = uindex_browse.read('/featured.php', lambda url: urls.append(url) or text)
        self.assertEqual((len(rows), last, len(urls)), (1, 32, 1))
        self.assertEqual(rows[0]['name'], 'Example 2020')
        self.assertNotIn('torrent_hash', rows[0])

    def test_untrusted_featured_link_is_ignored(self):
        parser = Featured()
        parser.feed('<a class="fm-card" href="https://example.org/secret">Bad</a>')
        self.assertEqual(parser.rows, [])

    def test_browse_rejects_unknown_route(self):
        with self.assertRaises(ValueError):
            uindex_browse.read('/private', lambda url: self.fail('unexpected request'))

    def test_movie_episode_and_anime_choose_their_category_with_four_requests(self):
        for request, category in [({'media_type': 'movie'}, '1'),
                                  ({'media_type': 'episode'}, '2'),
                                  ({'media_type': 'episode', 'anime': True}, '7')]:
            urls = UIndex().plan(request)
            self.assertEqual(len(urls), 4)
            self.assertIn('https://uindex.org/top.php?c=' + category + '&t=all', urls)

    def test_browse_menu_opens_lists_and_returns_to_provider_settings(self):
        dialog = mock.Mock()
        dialog.select.side_effect = [3, 9, 2, 6]  # yearly; anime/all-time; settings
        rows = [{'name': 'Example', 'torrent_hash': '1' * 40}]
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=lambda: dialog)}), \
             mock.patch.object(uindex_browse, 'load', return_value=(rows, 0)) as load, \
             mock.patch.object(uindex_browse, 'show_rows') as show:
            self.assertTrue(uindex_browse.run())
        self.assertEqual([c.args[0] for c in load.call_args_list],
                         ['/top.php?t=1y', '/top.php?c=7&t=all'])
        self.assertEqual(show.call_count, 2)

    def test_featured_next_previous_and_refused_release_leave_browser_usable(self):
        dialog = mock.Mock()
        dialog.select.side_effect = [5, 1, 1, 0, -1, -1]
        film = {'name': 'Example 2020', 'path': '/search.php?search=Example+2020&c=1'}
        # First page -> next -> previous -> film (refused) -> back -> back.
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=lambda: dialog)}), \
             mock.patch.object(uindex_browse, 'load', side_effect=[([film], 2), ([film], 2),
                                                                 ([film], 2), None, ([film], 2)]) as load:
            self.assertFalse(uindex_browse.run())
        self.assertEqual([c.args[0] for c in load.call_args_list],
                         ['/featured.php', '/featured.php?p=2', '/featured.php',
                          film['path'], '/featured.php'])

    def test_back_from_menu_sends_nothing(self):
        dialog = mock.Mock()
        dialog.select.return_value = -1
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=lambda: dialog)}), \
             mock.patch.object(uindex_browse, 'load') as load:
            self.assertFalse(uindex_browse.run())
        load.assert_not_called()

    def test_gate_refusal_sends_nothing(self):
        import torrent_gate
        import provider_addresses
        with mock.patch.dict(sys.modules, {'xbmc': mock.Mock(), 'xbmcgui': mock.Mock()}), \
             mock.patch.object(torrent_gate, 'ask', return_value=False), \
             mock.patch.object(provider_addresses, 'public_fetch') as fetch:
            self.assertIsNone(uindex_browse.load('/'))
        fetch.assert_not_called()



class Sizes(unittest.TestCase):
    def test_a_size_in_bytes_is_shown_as_megabytes_or_gigabytes(self):
        self.assertEqual([uindex_browse.size_text(v) for v in (2566242959.36, 734003200, 0)], ['2.4 GB', '700 MB', 'not named'])


class CheckTriesAFilm(unittest.TestCase):
    def test_the_lists_already_read_are_searched_for_the_test_film_without_a_further_request(self):
        import stream_providers
        page, asked = html().replace('Example 2020', 'Heat 1995 1080p BluRay'), []
        import torrent_gate
        with mock.patch.object(torrent_gate, 'needed', return_value=False):
            record = stream_providers.check(UIndex(), lambda url, timeout: asked.append(url) or page, sleep=lambda seconds: None)
        self.assertEqual((len(asked), record['tried'] > 0, record['evidence']['matched'] > 0), (4, True, True))


class SecondPress(unittest.TestCase):
    def test_a_press_right_after_the_start_is_not_a_stop(self):
        sys.path.insert(0, str(shared_files.BOOT))
        import providers_board
        self.assertEqual([providers_board.pressed_twice({'began': 100.0}, clock=lambda: at) for at in (101.5, 102.5)], [True, False])
        self.assertFalse(providers_board.pressed_twice({}, clock=lambda: 0.1))

if __name__ == '__main__':
    unittest.main()

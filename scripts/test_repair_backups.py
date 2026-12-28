"""Repair system part 7 (1.4): torrents found before are tried when, and only when, the normal search finds nothing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib, os, sys, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import backup_links
import independent_sites
import own_pipeline
import source_contract as contract
import torrent_gate

NOW = 1_800_000_000
FILM = own_pipeline.request_from_params({'type': 'movie', 'title': 'Heat', 'year': '1995', 'tmdb': '949'})
EPISODE = own_pipeline.request_from_params({'type': 'episode', 'title': 'Breaking Bad', 'year': '2008', 'tmdb': '1396', 'season': '1', 'episode': '2'})


def row(n, name='Heat 1995 1080p BluRay', **more):
    return dict({'torrent_hash': '%040x' % n, 'name': name, 'size': 2 * 1024 ** 3, 'seeders': n, 'site': 'eztv',
                 'magnet': 'magnet:?xt=urn:btih:%040x&tr=http://tracker/SECRET' % n, 'url': 'https://debrid.example/dl/TOKEN'}, **more)


class Store(follow.Folders):
    def add(self, rows, request=FILM, now=NOW):
        backup_links.add(self.data, backup_links.title_key(request), rows, now)

    def test_only_hash_name_and_numbers_are_kept(self):
        self.add([row(5), row(6, name='see https://x.example/token')])
        with open(backup_links.path(self.data), 'rb') as handle:
            raw = handle.read()
        for secret in (b'TOKEN', b'SECRET', b'http'):
            self.assertNotIn(secret, raw)
        got = backup_links.candidates(FILM, self.data)
        self.assertEqual([(c['torrent_hash'], c['magnet'], c['seeders']) for c in got], [('%040x' % 5, 'magnet:?xt=urn:btih:%040x' % 5, 5)])

    def test_each_film_and_episode_has_its_own_and_the_title_check_still_holds(self):
        self.assertEqual((backup_links.title_key(FILM), backup_links.title_key(EPISODE)), ('movie:949', 'episode:1396:1:2'))
        self.add([row(1), row(2, name='Casino 1995 1080p')])
        self.add([row(3, name='Breaking Bad S01E02 720p'), row(4, name='Breaking Bad S01E03 720p')], EPISODE)
        self.assertEqual([c['seeders'] for c in backup_links.candidates(FILM, self.data)], [1])
        self.assertEqual([c['seeders'] for c in backup_links.candidates(EPISODE, self.data)], [3])
        self.assertEqual(backup_links.title_key(dict(FILM, tmdb='', expected={'titles': ['Heat']})), '')

    def test_a_failed_one_is_left_out_for_a_day_and_found_again_brings_it_back(self):
        self.add([row(1), row(2)])
        backup_links.failed('%040x' % 2, self.data, now=NOW)
        titles = backup_links.title_key(FILM)
        self.assertEqual(len(backup_links.stored(self.data, titles, NOW + 10)), 1)
        self.assertEqual(len(backup_links.stored(self.data, titles, NOW + backup_links.SKIP + 10)), 2)
        self.add([row(2)], now=NOW + 20)
        self.assertEqual(len(backup_links.stored(self.data, titles, NOW + 30)), 2)

    def test_limits_the_longest_unseen_go_first(self):
        with mock.patch.object(backup_links, 'PER_TITLE', 3), mock.patch.object(backup_links, 'LIMIT', 5):
            for n in range(1, 6):
                self.add([row(n)], now=NOW + n)
            self.assertEqual(sorted(c['seeders'] for c in backup_links.candidates(FILM, self.data)), [3, 4, 5])
            self.add([row(n, name='Breaking Bad S01E02 720p') for n in range(10, 13)], EPISODE, now=NOW + 9)
            self.assertEqual(sorted(c['seeders'] for c in backup_links.candidates(FILM, self.data)), [4, 5])

    def test_twenty_thousand_links_stay_small_and_quick(self):
        db = backup_links._open(self.data)
        with db:
            names = ['A Film Name With Some Length %d 1995 1080p BluRay x264-GROUP' % n for n in range(backup_links.LIMIT)]
            db.executemany('INSERT INTO links (id, title, link, kind, name, size, quality, seeders, title_name, year, first, last, state, checked) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                           [(n + 1, 'episode:%d:12:%d' % (100000 + n // 20, n % 20), backup_links._pack('%040x' % (n + 2 ** 150)), 'torrent', names[n], 2.0e9, '1080p', 9,
                             'A Film Name With Some Length', '1995', NOW, NOW, 'working', NOW) for n in range(backup_links.LIMIT)])
            db.executemany('INSERT INTO sources VALUES (?,?,?,?,1)', [(n + 1, p, NOW, NOW) for n in range(backup_links.LIMIT) for p in ('torrentdownload', 'limetorrents', 'kick4ss')])
        db.close()
        size = backup_links.size(self.data)
        self.assertLess(size, backup_links.MAX_BYTES, size)
        began = time.time()
        self.add([row(99999999)])
        backup_links.candidates(FILM, self.data)
        total, page = backup_links.page(self.data, offset=10000)
        self.assertEqual((total, len(page)), (backup_links.LIMIT, backup_links.PAGE))
        self.assertLess(time.time() - began, 2)

    def test_what_the_pages_need_every_provider_once_with_dates(self):
        self.add([row(1, sites=['eztv', 'kick4ss'])], now=NOW)
        backup_links.add(self.data, 'movie:949', [row(1)], NOW + 50, ('Heat', '1995'))
        total, rows = backup_links.page(self.data)
        one = rows[0]
        self.assertEqual((total, one['title'], one['title_name'], one['year'], one['state'], one['checked'], one['first'], one['last']),
                         (1, 'movie:949', 'Heat', '1995', 'working', NOW + 50, NOW, NOW + 50))
        self.assertEqual([(p['name'], p['first'], p['last'], p['times']) for p in one['providers']], [('eztv', NOW, NOW + 50, 2), ('kick4ss', NOW, NOW, 1)])
        self.assertEqual((backup_links.page(self.data, provider='kick4ss')[0], backup_links.page(self.data, provider='rutor')[0], backup_links.page(self.data, state='broken')[0]), (1, 0, 0))
        backup_links.remove(self.data, '%040x' % 1)
        self.assertEqual(backup_links.page(self.data), (0, []))
        self.assertEqual(backup_links.providers_of(self.data, 'movie:949', '%040x' % 1), [])

    def test_a_switched_off_provider_supplies_nothing_unless_another_gave_it_too(self):
        self.add([row(1), row(2, sites=['eztv', 'kick4ss'])])
        got = backup_links.candidates(FILM, self.data, off={'eztv'})
        self.assertEqual([(c['torrent_hash'], c['site']) for c in got], [('%040x' % 2, 'kick4ss')])
        self.assertEqual(backup_links.candidates(FILM, self.data, off={'eztv', 'kick4ss'}), [])

    def test_only_an_answer_about_the_torrent_marks_it(self):
        import alldebrid
        import integrated_stream
        import more_debrid
        import torbox
        about = (integrated_stream._dead(RuntimeError('x')), integrated_stream._dead(ValueError('x')), torbox.Problem('x', 'DOWNLOAD_NOT_CACHED'))
        other = (alldebrid.Problem('x', 'AUTH_BAD_APIKEY'), alldebrid.Problem('x', 'NO_SERVER'), alldebrid.Problem('x', 'MAGNET_TOO_MANY_ACTIVE'),
                 alldebrid.Problem('x', 'MAGNET_NO_SERVER'), alldebrid.Problem('x'), alldebrid.Busy('x'), torbox.Busy('x'), more_debrid.Problem('x', '429'), more_debrid.Busy('x'),
                 TimeoutError('x'), OSError('down'), RuntimeError('no link'), ValueError('bad reply'))
        self.assertEqual([backup_links.about_torrent(e) for e in about], [True] * len(about))
        for error in other:
            self.assertFalse(backup_links.about_torrent(error), repr(error))

    def test_play_marks_a_dead_one_and_nothing_else(self):
        import integrated_stream
        items = [row(1), row(2)]
        for error, left in ((OSError('down'), 2), (integrated_stream._dead(ValueError('This version has no matching video')), 1)):
            backup_links.clear(self.data)
            self.add(items)

            def resolve(item, request, token, cancel=None, timeout=0):
                if item['seeders'] == 2:
                    raise error
                return 'https://x/video'
            with mock.patch.object(backup_links, 'folder_now', return_value=self.data):
                result = own_pipeline.resolve([dict(items[1]), dict(items[0])], FILM, 't', resolve)
            self.assertEqual(result.kind, own_pipeline.PLAY)
            self.assertEqual(len(backup_links.stored(self.data, 'movie:949')), left, repr(error))

    def test_clear_and_a_broken_file(self):
        self.add([row(1)])
        self.assertTrue(backup_links.clear(self.data))
        self.assertEqual((backup_links.candidates(FILM, self.data), backup_links.size(self.data), backup_links.clear(self.data)), ([], 0, True))
        with open(backup_links.path(self.data), 'wb') as handle:
            handle.write(b'not a database at all' * 50)
        self.add([row(1)])
        backup_links.failed('%040x' % 1, self.data)
        self.assertEqual(backup_links.candidates(FILM, self.data), [])


class Files(follow.Folders):
    URL = 'https://archive.org/download/some-item/Heat%201995.mp4'

    def scan(self, search, checked=lambda url, referer, fetch: {'url': url, 'headers': {}, 'size': 1, 'type': 'video/mp4'}):
        import archive_sources

        def fetch(url, **kw):
            if 'advancedsearch' in url:
                return {'body': search() , 'status': 200}
            raise AssertionError(url)
        with mock.patch.object(backup_links, 'folder_now', return_value=self.data):
            return archive_sources.scan(FILM, fetch=fetch, check=checked, gate=True, profile=self.data)

    def test_only_a_plain_archive_address_is_kept_and_it_is_checked_again(self):
        for url in (self.URL + '?token=1', 'https://cdn.example/x.mp4', 'https://archive.org/details/x'):
            backup_links.note_file(FILM, {'url': url}, self.data)
        self.assertEqual(backup_links.files(FILM, self.data), [])
        backup_links.note_file(FILM, {'url': self.URL, 'name': 'Heat 1995.mp4', 'quality': '720p'}, self.data)

        def down():
            raise OSError('down')
        found = self.scan(down)
        self.assertEqual((found['url'], found['name'], found['site']), (self.URL, 'Heat 1995.mp4', 'archive'))
        self.assertIsNotNone(self.scan(lambda: '{"response": {"docs": []}}'))
        self.assertIsNone(self.scan(down, checked=lambda *a: None))          # gone: not offered


class Search(follow.Folders):
    def search(self, found, outcome=contract.OK, gate_ok=True, cancel=None):
        class Gate:
            def ok(self):
                return gate_ok

            def guard(self, fetch):
                return fetch

        @contextlib.contextmanager
        def session(fetch):
            yield Gate()
        with mock.patch.object(torrent_gate, 'search', session), mock.patch.object(independent_sites, '_search_all', return_value=(outcome, found, {})), \
                mock.patch.object(backup_links, 'folder_now', return_value=self.data), mock.patch.object(independent_sites, '_remember'):
            result = independent_sites.search_all(FILM, cancel=cancel)
        for thread in __import__('threading').enumerate():
            if thread.name == 'backup-links':
                thread.join(5)
        return result

    def test_what_a_search_found_is_there_when_the_next_one_finds_nothing(self):
        self.assertEqual(self.search([row(7)])[1], [row(7)])                     # a normal search is what it was
        outcome, rows, _report = self.search([], contract.OFFLINE)
        self.assertEqual((outcome, [(r['torrent_hash'], r['backup']) for r in rows]), (contract.OK, [('%040x' % 7, True)]))
        self.assertEqual(self.search([], contract.EMPTY)[1][0]['torrent_hash'], '%040x' % 7)
        self.assertEqual(self.search([row(8)])[1], [row(8)])                     # never mixed into a search that found something

    def test_never_past_a_closed_gate_or_a_cancel(self):
        self.search([row(7)])
        self.assertEqual(self.search([], contract.EMPTY, gate_ok=False)[1], [])
        self.assertEqual(self.search([], contract.CANCELED)[1], [])
        self.assertEqual(self.search([], contract.EMPTY, cancel=lambda: True)[1], [])

    def test_every_site_that_gave_a_link_is_kept_on_it(self):
        import inspect
        self.assertIn("item['sites'] = sorted(", inspect.getsource(independent_sites._search_all))


if __name__ == '__main__':
    unittest.main()

"""The history behind "sources known" (link_history.py): each link once, nothing private in the file, and no part in any search."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, subprocess, sys, tempfile, threading, time, unittest
from unittest import mock
import shared_files
ROOT = str(shared_files.BOOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
import link_history as h

HASH = 'a' * 40
ROW = {'torrent_hash': HASH, 'site': 'yts', 'title': 'Secret Title 1999', 'magnet': 'magnet:?xt=urn:btih:' + HASH}
HOSTED = {'url': 'https://files.example/get/movie.mkv?token=SECRET', 'site': '111477', 'headers': {'Cookie': 'KEY'}, 'name': 'Secret Title'}


class History(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def test_the_same_link_again_only_updates_and_two_providers_count_once(self):
        h.add(self.folder, h.links_of([ROW]), now=100)
        h.add(self.folder, h.links_of([ROW]), now=200)
        h.add(self.folder, h.links_of([dict(ROW, torrent_hash=HASH.upper())], 'knaben'), now=300)
        self.assertEqual(list(h.load(self.folder).values()), [[100, 300, 3, ['knaben', 'yts']]])
        self.assertEqual((h.total(self.folder), h.total(self.folder, ['knaben']), h.total(self.folder, ['rutor'])), (1, 1, 0))

    def test_nothing_private_is_written(self):
        h.note(self.folder, [ROW, HOSTED]).join()
        with open(h.path(self.folder), encoding='utf-8') as handle:
            text = handle.read()
        for private in (HASH, 'magnet', 'SECRET', 'Secret', 'files.example', 'movie.mkv', 'KEY', 'http'):
            self.assertNotIn(private, text)
        self.assertEqual(h.total(self.folder), 2)
        self.assertEqual(h.identity(url=HOSTED['url']), h.identity(url=HOSTED['url'].replace('SECRET', 'OTHER')))     # a new token is the same link

    def test_a_hosted_file_at_a_new_address_is_the_same_file(self):
        row = {'url': 'https://files.example/a1b2/movie.mkv', 'name': 'Movie.2021.1080p.mkv', 'size': 5000, 'site': '4khdhub'}
        h.add(self.folder, h.links_of([row]), now=1)
        h.add(self.folder, h.links_of([dict(row, url='https://other.example/zz99/movie.mkv')]), now=2)
        self.assertEqual(h.total(self.folder), 1)
        h.add(self.folder, h.links_of([dict(row, size=6000)]), now=3)
        self.assertEqual(h.total(self.folder), 2)

    def test_a_swap_that_keeps_failing_leaves_no_file_behind(self):
        real = os.replace
        def refuse(*args):
            raise OSError('in use')
        os.replace = refuse
        try:
            h.add(self.folder, [('yts', 'k')])
        finally:
            os.replace = real
        self.assertEqual(os.listdir(self.folder), [])

    def test_the_limit_drops_the_longest_unseen(self):
        real, h.LIMIT = h.LIMIT, 3
        try:
            for n in range(5):
                h.add(self.folder, [('yts', 'k%d' % n)], now=100 + n)
            h.add(self.folder, [('yts', 'k2')], now=500)
            h.add(self.folder, [('yts', 'new')], now=600)
        finally:
            h.LIMIT = real
        self.assertEqual(sorted(h.load(self.folder)), ['k2', 'k4', 'new'])

    def test_the_total_only_goes_up(self):
        real, h.LIMIT = h.LIMIT, 3
        try:
            h.add(self.folder, [('yts', 'k%d' % n) for n in range(3)], now=1)
            h.add(self.folder, [('yts', 'k0')], now=2)      # seen again: no new link
            self.assertEqual(h.total(self.folder), 3)
            h.add(self.folder, [('yts', 'n%d' % n) for n in range(2)], now=3)      # the oldest make room, the number goes on
        finally:
            h.LIMIT = real
        self.assertEqual((h.total(self.folder), len(h.load(self.folder))), (5, 3))
        with open(h.path(self.folder), 'w', encoding='utf-8') as handle:      # a file from before the number was kept
            handle.write('{"links":{"a":[1,1,1,["yts"]],"b":[1,1,1,["yts"]]}}')
        self.assertEqual(h.total(self.folder), 2)

    def test_two_saves_in_one_clock_tick_show_the_new_total(self):
        real, h.LIMIT = h.LIMIT, 3
        self.addCleanup(setattr, h, 'LIMIT', real)
        tick = time.time_ns() + 60 * 10 ** 9      # one time for both saves, and never long ago, however slow this machine is
        h.add(self.folder, [('yts', 'k%d' % n) for n in range(3)], now=1)
        os.utime(h.path(self.folder), ns=(tick, tick))
        size = os.path.getsize(h.path(self.folder))
        self.assertEqual((h.total(self.folder), h.total(self.folder, ['yts'])), (3, 3))
        h.add(self.folder, [('abc', 'n%d' % n) for n in range(2)], now=2)
        os.utime(h.path(self.folder), ns=(tick, tick))
        self.assertEqual(os.path.getsize(h.path(self.folder)), size)      # nothing outside tells the two apart
        self.assertEqual((h.total(self.folder), h.total(self.folder, ['yts'])), (5, 1))

    def test_a_file_that_rests_is_read_once(self):
        h.add(self.folder, [('yts', 'k')], now=1)
        os.utime(h.path(self.folder), (time.time() - 60,) * 2)
        with mock.patch.object(h, '_read', wraps=h._read) as read:
            self.assertEqual([h.total(self.folder) for _ in range(5)], [1] * 5)
        self.assertEqual(read.call_count, 1)

    def test_a_missing_or_broken_file_starts_empty(self):
        self.assertEqual((h.total(self.folder), h.load(self.folder)), (0, {}))
        for junk in ('{broken', '[]', '{"links":[1]}', '{"links":{"k":"v"}}'):
            with open(h.path(self.folder), 'w', encoding='utf-8') as handle:
                handle.write(junk)
            self.assertEqual(h.total(self.folder), 0, junk)
            h.add(self.folder, [('yts', 'k')], now=1)
            self.assertEqual(h.total(self.folder), 1, junk)

    def test_two_writers_lose_nothing(self):
        def writer(name):
            for n in range(25):
                h.add(self.folder, [(name, '%s%d' % (name, n))])
        threads = [threading.Thread(target=writer, args=(name,)) for name in ('a', 'b')]
        code = 'import sys; sys.path.insert(0, sys.argv[1]); import link_history as h; [h.add(sys.argv[2], [("c", "c%d" % n)]) for n in range(25)]'
        other = subprocess.Popen([sys.executable, '-B', '-c', code, os.path.join(ROOT, 'resources', 'lib'), self.folder])
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        other.wait(60)
        self.assertEqual(h.total(self.folder), 75)
        self.assertEqual(os.listdir(self.folder), [h.FILE])

    def test_a_search_gives_the_same_result_when_the_history_fails(self):
        import independent_sites as s
        import own_pipeline, torrent_gate
        request = own_pipeline.request_from_params({'type': 'movie', 'title': 'Heat', 'year': '1995', 'tmdb': '949', 'imdb': 'tt0113277'})
        result = ('ok', [dict(ROW)], {'yts': 'ok'})
        real = h.note, s._search_all, torrent_gate.needed
        s._search_all = lambda *args: ('ok', [dict(ROW)], {'yts': 'ok'})
        torrent_gate.needed = lambda profile=None: False
        try:
            self.assertEqual(s.search_all(request, fetch=lambda url, timeout: ''), result)
            def fail(*args, **kw):
                raise RuntimeError('full disk')
            h.note = fail
            self.assertEqual(s.search_all(request, fetch=lambda url, timeout: ''), result)
        finally:
            h.note, s._search_all, torrent_gate.needed = real

    def test_without_a_folder_nothing_is_written(self):
        self.assertIsNone(h.note('', [ROW]))
        self.assertEqual(h.total(''), 0)


if __name__ == '__main__':
    unittest.main()

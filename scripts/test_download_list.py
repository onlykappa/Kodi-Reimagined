"""The list of downloads to this device (pc_downloads.py): several writers at once, a full disk, Cancel at a bad moment, two titles with one file name, a long line, links that ran out;
and the file itself: two files are never mixed, a web page or a part of a film never counts as the film. Made-up service and server, no internet. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
LIB = str(shared_files.LIB)
sys.path.insert(0, LIB)
import own_download  # noqa: E402
import pc_downloads as pc  # noqa: E402


def another_python():
    """The module as a page of its own has it: Kodi gives every script and the service their own Python, so nothing in memory is shared."""
    spec = importlib.util.spec_from_file_location('pc_downloads_%d' % time.monotonic_ns(), os.path.join(LIB, 'pc_downloads.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Answer(io.BytesIO):
    def __init__(self, data, status=200, **headers):
        io.BytesIO.__init__(self, data)
        self.status, self.headers = status, {name.replace('_', '-'): str(value) for name, value in headers.items()}


def refused(code, **headers):
    return urllib.error.HTTPError('https://made-up.example/secret', code, 'no', {name.replace('_', '-'): value for name, value in headers.items()}, io.BytesIO(b''))


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.p, self.base = os.path.join(folder.name, 'profile'), os.path.join(folder.name, 'films')
        os.makedirs(self.p)
        self.told, self.asked = [], []

    def add(self, title='Example', request=None, kind='movie', **more):
        return pc.add(self.p, {'name': title, 'torrent_hash': 'a' * 40}, dict(request or {}), kind, title, **more)

    def go(self, open_url, resolve=None, **more):
        job = pc.next_job(self.p)
        return job and pc.run_one(self.p, job, resolve or (lambda item, request: 'https://made-up.example/a.mkv'), open_url=open_url, notify=lambda *a: self.told.append(a), base=self.base, **more)

    def jobs(self):
        return pc.load(self.p)['jobs']

    def files(self):
        return sorted(name for _, _, names in os.walk(self.base) for name in names)

    def saved(self):
        with open(self.jobs()[-1]['path'], 'rb') as handle:
            return handle.read()


class TheList(Case):
    def test_many_writers_lose_nothing(self):
        """Pages and the service add, and the running download writes its progress."""
        first = self.add('First')
        failed = []

        def work(number):
            module = another_python()
            for n in range(8):
                module.add(self.p, {'name': 'x'}, {}, 'movie', 'Film %d %d' % (number, n))
                module.update(self.p, first['id'], **{'mark%d' % number: n})
        threads = [threading.Thread(target=lambda n=n: failed.append(1) if work(n) else None) for n in range(4)]
        [thread.start() for thread in threads]
        [thread.join(30) for thread in threads]
        jobs = self.jobs()
        self.assertEqual(len(jobs), 33)
        self.assertEqual(len({job['id'] for job in jobs}), 33)
        self.assertEqual([jobs[0].get('mark%d' % n) for n in range(4)], [7] * 4)

    def test_two_in_the_same_moment_have_their_own_numbers(self):
        self.add('A', now=5)
        with pc.changing(self.p) as data:
            data['jobs'].pop()
        self.assertNotEqual(self.add('B', now=5)['id'], self.add('C', now=5)['id'])
        self.assertNotIn(self.add('D', now=5)['id'], [job['id'] for job in self.jobs()[:-1]])

    def test_a_file_that_cannot_be_read_right_now_is_not_replaced_by_an_empty_list(self):
        self.add('A')
        real, said = open, []

        def busy(path, mode='r', *a, **k):
            if str(path).endswith(pc.NAME) and len(said) < 200:
                said.append(1)
                raise PermissionError(13, 'in use')
            return real(path, mode, *a, **k)
        with mock.patch('builtins.open', busy), mock.patch.object(time, 'sleep', lambda s: None):
            self.assertRaises(OSError, self.add, 'B')
        self.assertEqual([job['title'] for job in self.jobs()], ['A'])

    def test_a_broken_file_is_kept_aside(self):
        with open(os.path.join(self.p, pc.NAME), 'w') as handle:
            handle.write('{"jobs": [{"id": "1", ')
        self.add('B')
        self.assertEqual([job['title'] for job in self.jobs()], ['B'])
        self.assertTrue(os.path.isfile(os.path.join(self.p, pc.NAME + '.broken')))

    def test_a_list_that_cannot_be_saved_is_not_called_queued(self):
        with mock.patch.object(pc, 'atomic_replace', side_effect=OSError(errno.ENOSPC, 'full')):
            job = own_download._to_pc(self.p, {'name': 'x'}, {}, 'movie', 'Example', '', '', lambda *a: self.told.append(a))
        self.assertEqual(job['status'], 'failed')
        self.assertTrue(self.told[0][0].startswith("Couldn't"), self.told)
        self.assertEqual([name for name in os.listdir(self.p) if name.startswith('.pcdl')], [])
        self.assertEqual(self.jobs(), [])

    def test_a_long_line_keeps_every_unfinished_download(self):
        first = self.add('First')
        pc.pause(self.p, first['id'])
        for n in range(70):
            self.add('Film %d' % n)
        self.assertEqual(len(self.jobs()), 71)
        for job in self.jobs()[1:]:
            pc.update(self.p, job['id'], status='failed')
        self.add('Last')
        self.assertEqual(self.jobs()[0]['id'], first['id'])
        self.assertLessEqual(len(self.jobs()), 62)

    def test_two_titles_with_one_file_name_do_not_share_a_file(self):
        bodies = {'A:B': b'one' * 9, 'A?B': b'two' * 9}
        for title in bodies:
            self.add(title)
        for title in bodies:
            self.assertEqual(self.go(lambda url, headers=None, start=0: Answer(bodies[title], Content_Length=27)), 'done')
        found = []
        for job in self.jobs():
            with open(job['path'], 'rb') as handle:
                found.append(handle.read())
        self.assertEqual(found, list(bodies.values()))

    def test_two_films_of_one_name_are_two_films(self):
        """The Thing (1982) and The Thing (2011)."""
        self.add('Example', {'tmdb': '1', 'year': 1982})
        self.assertFalse(self.add('Example', {'tmdb': '2', 'year': 2011}).get('duplicate'))
        self.assertTrue(self.add('Example', {'tmdb': '2', 'year': 2011}).get('duplicate'))
        for body in (b'old', b'new'):
            self.assertEqual(self.go(lambda url, headers=None, start=0: Answer(body, Content_Length=3)), 'done')
        self.assertEqual(self.files(), ['Example (2011).mkv', 'Example.mkv'])

    def test_the_specials_have_their_own_files(self):
        for number in (1, 2):
            pc.add(self.p, {'name': 'a'}, {'title': 'Show'}, 'episode', 'Show', season=0, episode=number)
        jobs = pc.load(self.p)['jobs']
        self.assertEqual(len(jobs), 2)
        self.assertEqual([os.path.basename(pc.target('episode', 'Show', j['season'], j['episode'], '.mkv', self.p)) for j in jobs], ['Show S00E01.mkv', 'Show S00E02.mkv'])

    def test_one_damaged_entry_does_not_stop_the_line(self):
        for bad in ('broken', None, [], float('inf'), 1e300, {}):
            with self.subTest(bad):
                jobs = [{'id': 'x', 'status': 'queued', 'title': 'X', 'kind': 'movie', 'not_before': bad, 'sent': bad, 'total': bad, 'rate': bad, 'percent': bad},
                        {'id': 'y', 'status': 'queued', 'title': 'Y', 'kind': 'movie'}]
                pc._save(self.p, {'jobs': jobs})
                self.assertIn(pc.next_job(self.p)['id'], ('x', 'y'))
                self.assertEqual([row['id'] for row in pc.active_rows(self.p)], ['pc:x', 'pc:y'])

    def test_episode_one_and_01_are_the_same(self):
        self.add('Show', kind='episode', season='1', episode='1')
        self.assertTrue(self.add('Show', kind='episode', season='01', episode='01').get('duplicate'))


class BadMoments(Case):
    BODY = b'\x1a\x45\xdf\xa3\0' + b'v' * 400000

    def cancelling(self, how):
        """A server during whose answer the person presses Cancel; `how(answer)` is what the read does then."""
        case = self

        class Slow(Answer):
            def read(self, size=-1):
                data = Answer.read(self, 200000)
                if self.tell() > 200000 or not data:
                    pc.cancel(case.p, case.jobs()[0]['id'])
                    return how(data)
                return data
        return lambda url, headers=None, start=0: Slow(self.BODY, Content_Length=len(self.BODY))

    def stays_cancelled(self, open_url):
        self.add()
        self.go(open_url)
        self.assertEqual(self.jobs()[0]['status'], 'cancelled')
        self.assertEqual(self.files(), [])
        self.assertIsNone(pc.next_job(self.p))

    def test_cancel_at_the_last_block(self):
        self.stays_cancelled(self.cancelling(lambda data: data))

    def test_cancel_while_the_line_breaks(self):
        def broken(data):
            raise ConnectionResetError('gone')
        self.stays_cancelled(self.cancelling(broken))

    def test_pause_while_the_line_breaks_keeps_the_half_file(self):
        self.add()

        class Slow(Answer):
            def read(slow, size=-1):
                data = Answer.read(slow, 200000)
                if slow.tell() > 200000:
                    pc.pause(self.p, self.jobs()[0]['id'])
                    raise ConnectionResetError('gone')
                return data
        self.assertEqual(self.go(lambda url, headers=None, start=0: Slow(self.BODY, Content_Length=len(self.BODY))), 'paused')
        self.assertIn('Example.mkv.part', self.files())

    def test_cancel_with_the_whole_part_there(self):
        self.add()
        os.makedirs(os.path.join(self.base, 'Movies'))
        part = os.path.join(self.base, 'Movies', 'Example.mkv.part')
        with open(part, 'wb') as handle:
            handle.write(self.BODY)
        pc._write_note(part, pc.source_of(self.jobs()[0]['item']), len(self.BODY), '')

        def resolve(item, request):
            pc.cancel(self.p, self.jobs()[0]['id'])
            return 'https://made-up.example/a.mkv'
        self.go(None, resolve)
        self.assertEqual((self.jobs()[0]['status'], self.files()), ('cancelled', []))

    def test_a_link_that_ran_out_is_asked_for_once_more(self):
        self.add()
        links = ['https://made-up.example/old.mkv', 'https://made-up.example/new.mkv']

        def open_url(url, headers=None, start=0):
            self.asked.append(url)
            if 'old' in url:
                raise refused(403)
            return Answer(b'film', Content_Length=4)
        resolve = lambda item, request: links.pop(0)
        self.assertEqual([self.go(open_url, resolve), self.go(open_url, resolve)], ['queued', 'done'])
        self.assertEqual(self.saved(), b'film')

    def test_a_link_that_never_works_fails_after_the_second(self):
        self.add()

        def open_url(url, headers=None, start=0):
            raise refused(403)
        self.assertEqual([self.go(open_url), self.go(open_url), self.go(open_url)], ['queued', 'failed', None])

    def test_a_service_that_asks_for_a_wait_gets_it(self):
        self.add()

        def open_url(url, headers=None, start=0):
            raise refused(429, Retry_After='120')
        self.assertEqual(self.go(open_url), 'waiting')
        now = time.time()
        self.assertIsNone(pc.next_job(self.p, now + 100))
        self.assertIsNotNone(pc.next_job(self.p, now + 121))


class TheFile(Case):
    """save(): what counts as the film."""
    def half(self, have=b'AAAA', size=8, etag=''):
        path = os.path.join(self.base, 'film.mkv')
        os.makedirs(self.base, exist_ok=True)
        with open(path + '.part', 'wb') as handle:
            handle.write(have)
        pc._write_note(path + '.part', 'one', size, etag)
        return path

    def save(self, path, open_url):
        size = pc.save('https://made-up.example/a.mkv', path, open_url, source='one')
        with open(path, 'rb') as handle:
            data = handle.read()
        self.assertEqual(size, len(data))
        return data

    def server(self, body, **more):
        """A server that knows Range; `more`: other headers of its answers (None takes one away)."""
        def open_url(url, headers=None, start=0):
            self.asked.append(start)
            said = {'Content_Length': len(body) - start}
            if start:
                said['Content_Range'] = 'bytes %d-%d/%d' % (start, len(body) - 1, len(body))
            said.update(more if start or 'fresh' in more else {})
            said.pop('fresh', None)
            return Answer(body[start:], 206 if start else 200, **{name: value for name, value in said.items() if value is not None})
        return open_url

    def test_another_file_of_the_same_size_is_never_glued_on(self):
        for more in ({}, {'Content_Range': None}, {'ETag': 'W/"x"'}):
            with self.subTest(more):
                self.assertEqual(self.save(self.half(), self.server(b'BBBBBBBB', **more)), b'BBBBBBBB')

    def test_the_same_file_goes_on_also_with_another_mark(self):
        """A fresh link of the same file has another ETag."""
        body = bytes(range(200))
        self.assertEqual(self.save(self.half(body[:100], 200, '"a"'), self.server(body, ETag='"b"')), body)
        self.assertNotIn(0, self.asked)

    def test_a_range_that_ends_early_is_not_the_rest(self):
        def open_url(url, headers=None, start=0):
            if start:
                return Answer(b'ABCDEFGH'[start:6], 206, Content_Range='bytes %d-5/8' % start, Content_Length=6 - start)
            return Answer(b'ABCDEFGH', Content_Length=8)
        self.assertEqual(self.save(self.half(b'ABCD'), open_url), b'ABCDEFGH')

    def test_a_web_page_is_not_a_film(self):
        page = b'\n<html><body>Please sign in</body></html>'
        for kind in ('text/html; charset=utf-8', 'application/octet-stream', ''):
            with self.subTest(kind):
                path = self.half()
                self.assertRaises(pc.WrongFile, pc.save, 'https://made-up.example/a.mkv', path, lambda *a: Answer(page, Content_Type=kind, Content_Length=len(page)), source='two')
                self.assertFalse(os.path.exists(path))
                with open(path + '.part', 'rb') as handle:
                    self.assertEqual(handle.read(), b'AAAA')      # what was there is not thrown away for a page

    def test_a_download_answered_with_a_page_is_not_saved(self):
        self.add()
        page = lambda url, headers=None, start=0: Answer(b'<!DOCTYPE html><title>login</title>', Content_Length=35)
        self.assertEqual([self.go(page), self.go(page)], ['queued', 'failed'])
        self.assertEqual([name for name in self.files() if name.endswith('.mkv')], [])

    def test_a_part_nobody_asked_for_is_not_the_film(self):
        path = os.path.join(self.base, 'film.mkv')
        self.assertRaises(IOError, pc.save, 'https://made-up.example/a.mkv', path, lambda *a: Answer(b'ABCD', 206, Content_Range='bytes 0-3/100', Content_Length=4))
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.save(path, lambda *a: Answer(b'ABCD', 206, Content_Range='bytes 0-3/4', Content_Length=4)), b'ABCD')      # the whole one, said that way

    def test_nothing_is_not_a_film(self):
        path = os.path.join(self.base, 'film.mkv')
        self.assertRaises(IOError, pc.save, 'https://made-up.example/a.mkv', path, lambda *a: Answer(b''))
        self.assertFalse(os.path.exists(path))

    def test_more_than_was_said_is_not_the_film(self):
        path = os.path.join(self.base, 'film.mkv')
        self.assertRaises(IOError, pc.save, 'https://made-up.example/a.mkv', path, lambda *a: Answer(b'ABCDEF', Content_Length=4))
        self.assertFalse(os.path.exists(path))

    def test_without_a_size_the_server_is_asked_whether_there_is_more(self):
        body = b'ABCDEFGH'

        def cut(url, headers=None, start=0):
            return Answer(body[start:], 206, Content_Range='bytes %d-7/8' % start) if start else Answer(body[:5])

        def whole(url, headers=None, start=0):
            if start:
                raise refused(416)
            return Answer(body)
        path = os.path.join(self.base, 'film.mkv')
        self.assertRaises(IOError, pc.save, 'https://made-up.example/a.mkv', path, cut)
        self.assertEqual(self.save(path, whole), body)

    def test_a_new_link_with_another_ending_goes_on_with_the_same_half_file(self):
        self.add()
        body = bytes(range(256)) * 2000
        links = ['https://made-up.example/a.mkv', 'https://made-up.example/a.mp4']

        class Cut(Answer):
            def read(self, size=-1):
                if self.tell():
                    raise ConnectionResetError('gone')
                return Answer.read(self, 300000)

        def open_url(url, headers=None, start=0):
            self.asked.append(start)
            if url.endswith('.mkv'):
                return Cut(body, Content_Length=len(body))
            return Answer(body[start:], 206 if start else 200, Content_Length=len(body) - start, **({'Content_Range': 'bytes %d-%d/%d' % (start, len(body) - 1, len(body))} if start else {}))
        with mock.patch.object(pc, 'dropped', lambda error: False), mock.patch.object(pc.device_words, 'here', lambda text: text):
            self.go(open_url, lambda item, request: links.pop(0))
        pc.retry(self.p, self.jobs()[0]['id'])
        self.assertEqual(self.go(open_url, lambda item, request: links.pop(0)), 'done')
        self.assertEqual(self.saved(), body)
        self.assertGreater(self.asked[-1], 0)
        self.assertEqual(len(self.files()), 1)


if __name__ == '__main__':
    unittest.main()

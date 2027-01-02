"""Downloads of hosted files (hosted_download.py, and the queue in pc_downloads.py) against a small web server on this PC: a web page instead of the film, a wrong length, another size after
a break, a site that asks for a wait or says no, a dropped line, a full disk, Cancel, a restart, Drive chosen. Made-up title, no internet. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.server
import json
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import hosted_download as hd  # noqa: E402
import hosted_shelf  # noqa: E402
import hosted_sources as hs  # noqa: E402
import own_download as od  # noqa: E402
import own_pipeline  # noqa: E402
import pc_downloads as pc  # noqa: E402

FILM = {'media_type': 'movie', 'title': 'Example Film', 'year': 2024, 'tmdb': '1'}


def film(seconds=6000, size=900000, mark=b'x', tail=False):
    """An MP4 whose own header says how long it is (at its end with `tail`)."""
    box = b'\0\0\0\x6cmoov\0\0\0\x6cmvhd' + b'\0' * 12 + struct.pack('>II', 1000, seconds * 1000)
    start = b'\0\0\0\x18ftypisom' + b'\0' * 12
    if tail:
        return start + mark * (size - len(start) - len(box)) + box
    return start + box + mark * (size - len(start) - len(box))


class Site(object):
    """Files by path; `say[path]` = (status, headers) instead of the file; `cut`: bytes sent before the line drops, once."""
    def __init__(self):
        self.files, self.say, self.cut, self.asked = {}, {}, 0, []
        self.gets = {}      # as `say`, but only when the file itself is asked for: the look at one byte is still answered
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                site.asked.append((self.path, self.headers.get('Range'), self.headers.get('Referer')))
                data = site.files.get(self.path)
                status, extra = site.say.get(self.path) or (site.gets.get(self.path) if self.headers.get('Range') != 'bytes=0-0' else None) or (0, {})
                if status or data is None:
                    self.send_response(status or 404)
                    for name, value in extra.items():
                        self.send_header(name, value)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                said = self.headers.get('Range')
                begin, _, stop = said[6:].partition('-') if said else ('0', '', '')
                part = data[int(begin):int(stop) + 1 if stop else None]
                self.send_response(206 if said else 200)
                if said:
                    self.send_header('Content-Range', 'bytes %s-%d/%d' % (begin, int(begin) + len(part) - 1, len(data)))
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Content-Length', str(len(part)))
                self.end_headers()
                if site.cut and len(part) > site.cut:
                    part, site.cut = part[:site.cut], 0
                try:
                    self.wfile.write(part)
                except OSError:
                    pass

            def log_message(self, *a):
                pass
        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url(self, path):
        return 'http://127.0.0.1:%d%s' % (self.server.server_port, path)


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile, self.base = os.path.join(folder.name, 'profile'), os.path.join(folder.name, 'films')
        os.makedirs(self.profile)
        self.site = Site()
        self.addCleanup(self.site.server.server_close)
        self.addCleanup(self.site.server.shutdown)
        self.told, self.searched = [], []
        self.fresh = self.anew = None
        hs._file_waits.clear()
        for owner, name, value in ((hs, 'public', lambda url: True), (hs, 'MIN_BYTES', 1000), (pc, 'CHUNK', 1 << 16), (pc, 'HEAD', 1 << 12)):
            change = mock.patch.object(owner, name, value)
            change.start()
            self.addCleanup(change.stop)

    def put(self, path, data, **more):
        self.site.files[path] = data
        return dict({'url': self.site.url(path), 'headers': {'Referer': 'https://page.example/'}, 'size': len(data), 'quality': '1080p', 'name': 'Example.Film.2024%s' % path,
                     'site': 'made-up', 'ref': {'row': path}}, **more)

    def add(self, *files):
        return pc.add(self.profile, hd.with_others(list(files), files[0]), dict(FILM), 'movie', 'Example Film')

    def go(self, length=6000, cancel=None):
        """One turn of the queue, as pc_downloads_worker does it."""
        job = pc.next_job(self.profile)
        if job is None:
            return None

        def link(item, request):
            return hd.link(item, request, last=not job.get('alternates'), again=lambda ref, asked: self.fresh, search=lambda *a: self.searched.append(1) or self.anew)
        self.logged = getattr(self, 'logged', [])
        return pc.run_one(self.profile, job, link, log=self.logged.append, open_url=hd.open_url, notify=lambda *a: self.told.append(a), base=self.base, cancel=cancel,
                          judge=lambda request: hd.judge(request, types.SimpleNamespace(seconds=lambda: length, kind='movie')))

    def job(self):
        return pc.load(self.profile)['jobs'][-1]

    def files(self):
        return sorted(name for _, _, names in os.walk(self.base) for name in names)


class Order(Case):
    def test_hosted_files_are_first_with_p2p_off_and_after_the_peers_with_it_on(self):
        import free_http
        import p2p_switch
        for on in (False, True):
            with mock.patch.object(free_http, 'p2p_state', lambda profile=None: 'on' if on else 'off'), mock.patch.object(p2p_switch, 'windows', lambda: True):
                self.assertEqual(hd.first(self.profile), not on)


class Queue(Case):
    def test_a_good_film_is_saved_whole_with_the_sites_headers(self):
        data = film()
        self.add(self.put('/a.mp4', data))
        self.assertEqual(self.go(), 'done')
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), data)
        self.assertEqual(self.files(), ['Example Film.mp4'])
        self.assertEqual({asked[2] for asked in self.site.asked}, {'https://page.example/'})
        self.assertNotIn('127.0.0.1', json.dumps(self.job()))      # the link does not stay behind

    def test_a_web_page_is_not_a_film(self):
        self.add(self.put('/a.mp4', b'<html>sorry</html>' * 2000), self.put('/b.mp4', film()))
        self.assertEqual([self.go(), self.go()], ['next', 'done'])
        self.assertEqual(self.files(), ['Example Film.mp4'])

    def test_every_kind_of_film_file_is_known_by_its_first_bytes(self):
        """List 227 (2026-12-31): NightOfTheLivingDead_DVD9.mpg, 5.7 GB, "not a video" after a second."""
        packets = lambda before, step: (before + b'\x47' + b'\x55' * (step - len(before) - 1)) * 4
        films = {'mkv': b'\x1a\x45\xdf\xa3', 'mp4': b'\0\0\0\x18ftypisom', 'mov': b'\0\0\0\x08wide', 'avi': b'RIFF\0\0\0\0AVI LIST', 'mpg': b'\0\0\1\xba\x44\0\4\0', 'mpeg': b'\0\0\1\xb3\x2c',
                 'wmv': b'\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9', 'flv': b'FLV\x01\x05\0\0\0\x09', 'ogv': b'OggS\0\2' + b'\0' * 22 + b'\x80theora\3\2', 'ts': packets(b'', 188), 'm2ts': packets(b'\0\0\3\x21', 192)}
        for kind, head in films.items():
            with self.subTest(kind=kind):
                self.assertTrue(hd.is_video(head + b'\0' * 64))
                self.assertTrue(hd.savable({'name': 'Example.' + kind, 'url': 'https://x.example/a', 'head': head[:8]}))
        for head in (b'', b'<html><body>sorry', b'<!DOCTYPE html>', b'{"error": "quota"}', b'Too many requests, come back later', b'\0' * 40000 + b'\1CD001', b'Rar!\x1a\7\0', b'PK\3\4' + b'\0' * 60,
                     b'RIFF\0\0\0\0WAVEfmt ', b'ID3\3\0' + b'\0' * 60, b'OggS\0\2' + b'\0' * 22 + b'\1vorbis', b'G' + b'\0' * 600, b'%PDF-1.4'):
            with self.subTest(no_film=head[:12]):
                self.assertFalse(hd.is_video(head))

    def test_a_dvds_film_is_saved_whole(self):
        data = b'\0\0\1\xba\x44\0\4\0' + bytes(range(256)) * 4000
        self.add(self.put('/a.mpg', data))
        self.assertEqual(self.go(), 'done')
        self.assertEqual(self.files(), ['Example Film.mpg'])      # it was called .mkv
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), data)

    def test_every_search_says_that_it_is_for_a_download(self):
        asked = []
        begin = lambda request, **more: asked.append(request.get('to_save')) or None
        with mock.patch.object(hs, 'start', begin):
            hd.start({}, dict(FILM), None, {}, lambda: False, {}, self.profile, None)
            hd.Season(lambda: False, {}, self.profile).look(dict(FILM))
            try:
                hd._search({}, dict(FILM))
            except Exception:      # noqa: BLE001 - nothing was found
                pass
        self.assertEqual(asked, [True] * 3)

    def test_what_cannot_be_saved_is_not_offered(self):
        for name, url, head, good in (('Example.Film.DVD9.ISO', 'https://x.example/1', b'', False), ('Example Film', 'https://x.example/Example%20Film.iso?key=1', b'', False),
                                      ('Example.Film.mkv', 'https://x.example/1', b'\0' * 8, False), ('Example.Film.mkv', 'https://x.example/1', b'<!DOCTYP', False),
                                      ('Example.Film.ISO.Rip.mkv', 'https://x.example/1', b'', True), ('Example.Film.ts', 'https://x.example/1', b'\x47\x40\0\x10\0\0\xb0\x0d', True)):
            with self.subTest(name=name, head=head):
                self.assertEqual(hd.savable({'name': name, 'url': url, 'head': head}), good)

    def test_an_image_first_lets_the_sources_go_on(self):
        import hosted_shelf
        image, real = ({'name': 'Example.Film.2024.' + kind, 'url': 'https://x.example/a.' + kind, 'quality': '1080p', 'size': 5 << 30} for kind in ('iso', 'mkv'))
        for later in (real, None):
            with self.subTest(another=bool(later)):
                shelf = hosted_shelf.Shelf()
                shelf.lanes = 1

                def lane():
                    if shelf.go_on(lambda: False) and later:
                        shelf.add(later)
                    shelf.lanes = 0
                threading.Thread(target=lane, daemon=True).start()
                scan = types.SimpleNamespace(shelf=shelf, wait=lambda seconds, check=None: dict(image), stop=shelf.closed.set)
                queued, offered = [], []

                def choose(rows):
                    offered.extend(row['name'] for row in rows)
                    return rows[0]['quality']
                with mock.patch.object(hd, 'queue', lambda profile, item, request, notice: queued.append(item['name'])):
                    done = hd.start({}, dict(FILM), choose, {}, lambda: False, {'hosted': lambda request: scan}, self.profile, None)
                self.assertEqual((done, offered, queued), (True, [real['name']], [real['name']]) if later else (False, [], []))

    def test_another_length_is_not_the_film(self):
        for tail in (False, True):
            with self.subTest(length_at_the_end=tail):
                self.add(self.put('/a.mp4', film(1200, tail=tail)))
                self.assertEqual(self.go(), 'failed')
                self.assertEqual(self.files(), [])
        self.assertTrue(self.told)

    def test_a_folder_that_cannot_be_used_is_said_at_once(self):
        """The first live download, 2026-12-30, ended after silent tries with "Choose another source": a disk that says no was taken for a cut line."""
        with open(self.base, 'wb') as handle:      # a file stands where the folder should be
            handle.write(b'x')
        self.add(self.put('/a.mp4', film()), self.put('/b.mp4', film()))
        self.assertEqual(self.go(), 'failed')
        self.assertEqual((self.job()['source'], len(self.job()['alternates']), self.site.asked), (1, 1, []))      # the file is not to blame, and no site was asked
        self.assertNotIn('another source', str(self.told))
        self.assertIn('folder', self.logged[-1])

    def test_a_file_another_program_holds_for_a_moment_is_tried_again(self):
        held = PermissionError(13, 'in use', 'C:/x')
        held.winerror = 32
        self.assertEqual((pc.local(held), pc.dropped(held)), (False, True))
        held.winerror = 5
        self.assertEqual((pc.local(held), pc.dropped(held)), (True, False))

    def test_every_failure_leaves_one_line_in_the_log(self):
        page, short, gone, away = self.put('/a.mp4', b'<html>sorry</html>' * 2000), self.put('/b.mp4', film(1200)), self.put('/c.mp4', film()), self.put('/d.mp4', film())
        self.site.gets['/c.mp4'] = (403, {})
        for item, words in ((page, ('WrongFile', 'a web page')), (short, ('WrongFile', 'too short')), (gone, ('HTTPError', '403')), (dict(away, url='http://127.0.0.1:9/d.mp4'), ('no answer',))):
            self.logged = []
            self.add(item)
            self.go()
            self.assertEqual(len(self.logged), 1, words)
            for word in words + ('hosted', 'file 1 of 1', str(item['size'])):
                self.assertIn(word, self.logged[0])
            self.assertNotIn('127.0.0.1', self.logged[0])
            self.assertNotIn('Example', self.logged[0])
            pc.update(self.profile, self.job()['id'], status='cancelled')

    def test_a_lower_quality_is_said_and_the_same_one_is_not(self):
        """HOME PC, 2026-12-30: 24.7 GB was asked for, 1.8 GB was saved, and the notice said only "Saved"."""
        page = b'<html></html>' * 1000
        for asked, other, said in (('4k', '720p', 'Example Film \u00b7 4K \u2192 720p \u00b7 0 MB \u00b7 in Library'), ('4k', '4k', 'Example Film \u00b7 in Library')):
            self.told = []
            self.add(self.put('/a.mp4', page, quality=asked), self.put('/b.mp4', film(), quality=other))
            self.assertEqual([self.go(), self.go()], ['next', 'done'])
            self.assertEqual(self.told[-1][1], said)
            os.remove(self.job()['path'])

    def test_it_is_said_after_try_again_and_a_third_file_too(self):
        job = {'item': {'quality': '4k'}, 'alternates': [{'quality': '1080p'}, {'quality': '720p'}], 'source': 1}
        import download_fallback as fb
        for _ in range(2):
            job['item'] = dict(job['item'], **fb.advance(job))
        self.assertEqual((job['asked'], fb.lower(job)), ('4k', '4K \u2192 720p'))
        self.assertEqual(fb.lower({'item': {'quality': '720p'}}), '')

    def test_three_files_at_most(self):
        page = b'<html></html>' * 1000
        self.add(*[self.put('/%d.mp4' % n, page) for n in range(5)])
        self.assertEqual([self.go(), self.go(), self.go(), self.go()], ['next', 'next', 'failed', None])

    def test_a_dropped_line_goes_on_from_there_on_every_device(self):
        data = film()
        self.site.cut = 400000
        self.add(self.put('/a.mp4', data))
        self.assertEqual(self.go(), 'queued')
        self.assertEqual(self.go(), 'done')
        self.assertTrue(any(asked[1] and asked[1].endswith('-') and asked[1] != 'bytes=0-' for asked in self.site.asked), self.site.asked)
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), data)

    def half(self):
        """A half film; its link has run out since."""
        data = film(mark=b'1')
        self.site.cut = 400000
        self.add(self.put('/a.mp4', data))
        self.assertEqual(self.go(), 'queued')
        self.site.say['/a.mp4'] = (403, {})
        return data

    def test_a_link_that_ran_out_is_replaced_by_a_fresh_one_of_the_same_file(self):
        data = self.half()
        self.fresh = self.put('/new-link.mp4', data)
        self.assertEqual(self.go(), 'done')
        self.assertEqual(self.searched, [])
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), data)
        self.assertGreater(int([asked[1] for asked in self.site.asked if asked[0] == '/new-link.mp4'][-1][6:-1]), 0)

    def test_another_size_is_never_glued_on(self):
        self.half()
        other = film(size=950000, mark=b'2')
        self.anew = self.put('/other.mp4', other)
        self.assertEqual(self.go(), 'done')
        self.assertEqual(self.searched, [1])
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), other)

    def test_no_fresh_link_takes_the_next_file_without_a_search(self):
        first, second = self.put('/a.mp4', film()), self.put('/b.mp4', film())
        self.site.say['/a.mp4'] = (404, {})
        self.add(first, second)
        self.assertEqual([self.go(), self.job()['status']], ['done', 'done'])
        self.assertEqual(self.searched, [])

    def test_a_refused_last_file_is_searched_for_once_more(self):
        """HOME PC, 2026-12-31: E04 of a season failed with 403. The host answers the look at one byte and refuses the file itself, so nothing was searched."""
        self.site.gets['/a.mp4'] = (403, {})
        other = film(size=950000, mark=b'2')
        self.add(self.put('/a.mp4', film()))
        self.anew = self.put('/other.mp4', other)
        self.assertEqual([self.go(), self.go()], ['next', 'done'])
        self.assertEqual(self.searched, [1])
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), other)

    def test_it_is_searched_for_once_only_and_again_after_try_again(self):
        self.site.gets.update({'/a.mp4': (403, {}), '/other.mp4': (403, {})})
        self.add(self.put('/a.mp4', film()))
        self.anew = self.put('/other.mp4', film(size=950000))
        self.assertEqual([self.go(), self.go(), self.go()], ['next', 'failed', None])
        self.assertEqual(self.searched, [1])
        self.assertTrue(pc.retry(self.profile, self.job()['id']))
        self.assertEqual([self.go(), self.go()], ['next', 'failed'])
        self.assertEqual(self.searched, [1, 1])

    def test_a_refused_file_with_another_one_left_needs_no_search(self):
        self.site.gets['/a.mp4'] = (403, {})
        self.add(self.put('/a.mp4', film()), self.put('/b.mp4', film()))
        self.assertEqual([self.go(), self.go(), self.searched], ['next', 'done', []])

    def test_after_a_refusal_the_search_takes_another_file_first(self):
        same = {'url': 'https://a.example/a.mkv', 'size': 900000, 'quality': '1080p'}
        other = dict(same, url='https://b.example/b.mkv', size=5)
        scan = types.SimpleNamespace(wait=lambda seconds: dict(same, alternatives=[other]), stop=lambda: None)
        with mock.patch.object(hs, 'start', lambda *a, **k: scan):
            for link, wanted in (('', other), ('https://a.example/old', same)):
                self.assertEqual(hd._search({'bytes': 900000, 'quality': own_pipeline.bucket_of('1080p'), 'url': link}, dict(FILM))['url'], wanted['url'])

    def test_a_wait_is_kept_and_others_go_first(self):
        self.site.say['/a.mp4'] = (429, {'Retry-After': '600'})
        self.add(self.put('/a.mp4', film()))
        self.assertEqual(self.go(), 'waiting')
        row = pc.active_rows(self.profile)[0]
        self.assertIn(time.strftime('%H:%M', time.localtime(self.job()['not_before'])), row['line'])
        asked = len(self.site.asked)
        self.assertIsNone(self.go())      # not before its time, also not with Start now
        pc.start_now(self.profile, self.job()['id'])
        self.assertIsNone(self.go())
        self.assertEqual(len(self.site.asked), asked)
        pc.add(self.profile, hd.with_others([self.put('/b.mp4', film())], self.put('/b.mp4', film())), dict(FILM), 'movie', 'Another Film')
        hs._file_waits.clear()      # in the test every site has the same name
        self.assertEqual(self.go(), 'done')
        self.site.say.clear()
        self.assertEqual(pc.next_job(self.profile, now=time.time() + 601)['title'], 'Example Film')

    def test_a_wait_in_the_middle_keeps_the_half_file(self):
        data = self.half()
        self.site.say['/a.mp4'] = (429, {'Retry-After': '1'})
        self.assertEqual(self.go(), 'waiting')
        self.assertIn('Example Film.mp4.part', self.files())
        self.site.say.clear()
        time.sleep(1.1)
        self.assertEqual(self.go(), 'done')
        with open(self.job()['path'], 'rb') as handle:
            self.assertEqual(handle.read(), data)

    def test_a_full_disk_pauses_and_says_so_on_every_device(self):
        self.add(self.put('/a.mp4', film()))
        with mock.patch.object(shutil, 'disk_usage', lambda folder: types.SimpleNamespace(free=pc.SPARE)):
            self.assertEqual(self.go(), 'paused')
        self.assertTrue(pc.full(self.job()))
        self.assertEqual(len(self.told), 1)
        pc.resume(self.profile, self.job()['id'])
        self.assertEqual(self.go(), 'done')

    def test_cancel_cleans_up_and_a_restart_goes_on(self):
        self.half()
        pc.cancel(self.profile, self.job()['id'])
        self.assertEqual(self.files(), [])
        self.site.say.clear()
        self.site.cut = 400000
        self.add(self.put('/a.mp4', film()))
        self.assertEqual(self.go(), 'queued')
        pc.update(self.profile, self.job()['id'], status='working')      # Kodi was closed in the middle
        pc.recover(self.profile)
        self.assertEqual(self.go(), 'done')

    def test_a_line_that_stays_away_keeps_the_half_file_for_try_again(self):
        self.half()
        with mock.patch.object(hs, 'default_fetch', lambda *a, **k: {'status': 0, 'headers': {}, 'body': '', 'error': 'URLError'}):
            results = [self.go() for _ in range(pc.DROPS)]      # the cut before was the first of the five
        self.assertEqual((results[0], results[-1]), ('queued', 'failed'))
        self.assertIn('Example Film.mp4.part', self.files())

    def broken_off(self, *others):
        """A download that broke off after a part."""
        self.site.cut = 400000
        self.add(self.put('/a.mp4', film()), *others)
        self.go()
        self.assertTrue(os.path.isfile(self.job()['part']))
        return os.path.getsize(self.job()['part'])

    def test_a_server_that_is_down_for_a_while_does_not_cost_the_half_file(self):
        size = self.broken_off()
        self.site.gets['/a.mp4'] = (500, {})
        last = 'queued'
        while last == 'queued':
            last = self.go()
        self.assertEqual(last, 'failed')
        self.assertEqual(os.path.getsize(self.job()['part']), size)
        self.site.gets.clear()
        pc.retry(self.profile, self.job()['id'])
        self.assertEqual(self.go(), 'done')
        self.assertIn('/a.mp4', [path for path, said, _ in self.site.asked if said and said != 'bytes=0-0'])      # from there on, not from the beginning

    def test_with_another_file_left_that_one_has_its_turn(self):
        self.broken_off(self.put('/b.mp4', film(mark=b'y')))
        self.site.gets['/a.mp4'] = (500, {})
        last = 'queued'
        while last == 'queued':
            last = self.go()
        self.assertEqual((last, self.go()), ('next', 'done'))

    def test_a_wait_counts_for_every_download_from_that_site(self):
        for header, tail in (({'Retry-After': '600'}, False), ({'Retry-After': '600'}, True)):
            with self.subTest(tail=tail):
                hs._file_waits.clear()
                del self.site.asked[:]
                self.site.gets.clear()
                pc._save(self.profile, {'jobs': []})
                self.add(self.put('/a.mp4', film(tail=tail)))
                pc.add(self.profile, hd.item_of(self.put('/b.mp4', film(mark=b'y'))), dict(FILM, title='Other', tmdb='2'), 'movie', 'Other')
                if tail:
                    with mock.patch.object(pc, 'CHUNK', 1 << 14):      # the film comes, the look at its end is refused
                        real = self.site.files['/a.mp4']
                        opened = hd.open_url
                        def ends(url, headers=None, start=0):
                            if start:
                                self.site.gets['/a.mp4'] = (429, header)
                            return opened(url, headers, start)
                        with mock.patch.object(hd, 'open_url', ends):
                            self.go()
                    self.assertTrue(real)
                else:
                    self.site.gets['/a.mp4'] = (429, header)
                    self.assertEqual(self.go(), 'waiting')
                before = len(self.site.asked)
                self.assertEqual(self.go(), 'waiting')
                self.assertEqual(len(self.site.asked), before)      # not even one byte is asked of it

    def test_a_new_search_never_gives_another_quality(self):
        same_size = {'url': 'https://b.example/b.mkv', 'size': 900000, 'quality': '720p', 'name': 'B', 'headers': {}}
        right = dict(same_size, url='https://c.example/c.mkv', size=5, quality='1080p')
        for found, wanted in ((dict(same_size, alternatives=[right]), right['url']), (same_size, None)):
            scan = types.SimpleNamespace(wait=lambda seconds: found, stop=lambda: None)
            with mock.patch.object(hs, 'start', lambda *a, **k: scan):
                got = hd._search({'bytes': 900000, 'quality': own_pipeline.bucket_of('1080p')}, dict(FILM))
            self.assertEqual((got or {}).get('url'), wanted)

    def test_only_public_addresses_are_opened(self):
        with mock.patch.object(hs, 'public', lambda url: False):
            self.add(self.put('/a.mp4', film()))
            self.assertRaises(hd.Gone, hd.open_url, self.site.url('/a.mp4'))


class Button(Case):
    """own_download.start_one with nobody signed in."""
    def press(self, files, answer='', destination='pc', p2p_card=None):
        shelf = hosted_shelf.Shelf(5)
        for item in (files or [])[1:]:
            shelf.add(item)
        self.stopped = []
        scan = types.SimpleNamespace(shelf=shelf, wait=lambda seconds, check=None: files[0] if files else None, stop=lambda: self.stopped.append(1))
        self.cards, self.lines, self.gate = [], [], []

        def choose(rows):
            self.cards.append([(row['quality'], round(row['size'] * (1 << 30))) for row in rows])
            return answer
        deps = {'request': dict(FILM), 'pool': [], 'chooser': (choose, lambda: None, {'sheet': None}), 'profile': self.profile, 'notice': lambda *a: self.told.append(a),
                'hosted': lambda request: scan if files is not None else None, 'log': self.lines.append}
        with mock.patch.object(od, '_destination', lambda *a, **k: destination), mock.patch.object(od, '_closed', lambda deps, pool: self.gate.append(1) or True):
            return od.start_one({'type': 'movie', 'title': 'Example Film'}, deps)

    def test_the_same_card_then_the_queue(self):
        full, small = self.put('/a.mp4', film()), self.put('/b.mp4', film(size=500000), quality='720p')
        self.assertTrue(self.press([full, small], answer='720p'))
        self.assertEqual(sorted(self.cards[0]), [('1080p', 900000), ('720p', 500000)])
        self.assertEqual((self.job()['item']['quality'], self.job()['alternates']), ('720p', []))      # never a bigger one than was chosen
        self.assertEqual(self.stopped, [1])
        self.assertEqual(self.go(), 'done')

    def test_nothing_is_searched_for_torrents(self):
        import independent_sites
        with mock.patch.object(independent_sites, 'search_all', lambda *a, **k: self.fail('a torrent site was asked')):
            self.assertTrue(self.press([self.put('/a.mp4', film())]))

    def test_drive_chosen_is_saved_here_and_says_so(self):
        self.press([self.put('/a.mp4', film())], destination='drive')
        self.assertIn(hd.ALWAYS_HERE, self.told[0][1])
        self.assertEqual(self.job()['destination'], 'pc')

    def test_cancel_queues_nothing(self):
        self.assertTrue(self.press([self.put('/a.mp4', film())], answer=own_pipeline.CANCEL))
        self.assertEqual(pc.load(self.profile)['jobs'], [])

    def test_no_hosted_file_says_so_and_asks_nothing_about_p2p(self):
        """With P2P off nothing else is searched, so nothing else is offered as a question (Advisor 2026-12-30); with it on the torrent search follows, on the PC."""
        import free_http
        import p2p_switch
        for on in (False, True):
            self.said = []
            with mock.patch.object(free_http, 'p2p_state', lambda profile=None: 'on' if on else 'off'), mock.patch.object(p2p_switch, 'windows', lambda: True), \
                    mock.patch.object(od, '_no_sources', lambda *a: self.said.append(1) or True):
                self.assertTrue(self.press([]))
            torrents = on and os.name == 'nt'
            self.assertEqual((self.gate, self.said), ([1], []) if torrents else ([], [1]))
        self.assertEqual(pc.load(self.profile)['jobs'], [])

    def test_with_every_provider_off_the_card_of_before_explains_it(self):
        import hosted_providers
        with mock.patch.object(hosted_providers, 'all_off', lambda profile=None: True):
            self.assertTrue(self.press(None))
        self.assertEqual(self.gate, [1] if os.name == 'nt' else [])

    def test_no_log_line_names_the_file_or_its_address(self):
        self.press([self.put('/a.mp4', film())])
        self.assertTrue(self.lines)
        self.assertFalse([line for line in self.lines if '127.0.0.1' in line or 'Example' in line])


class SeasonButton(Case):
    """Full season and several ticked episodes with nobody signed in and P2P off (PC, 2026-12-31: P2P was asked for before any free file was looked for)."""
    def press(self, episodes, numbers, answer='', destination='pc', waits=None, owned=(), **more):
        self.cards, self.lines, self.gate, self.asked, self.stopped = [], [], [], [], []

        def scan(request):
            number = int(request['episode'])
            self.asked.append(number)
            files = episodes.get(number) or []
            shelf = hosted_shelf.Shelf(5)
            for item in files[1:]:
                shelf.add(item)
            return types.SimpleNamespace(shelf=shelf, wait=lambda seconds, check=None: files[0] if files else None, stop=lambda: self.stopped.append(number))

        def choose(rows):
            self.cards.append({row['quality']: (row['episodes'], round(row['size'])) for row in rows})
            return answer
        deps = dict({'request_for': lambda n: {'media_type': 'episode', 'show_title': 'Example Show', 'title': 'Example Show', 'season': 1, 'episode': n, 'tmdb': '7'}, 'pool': [], 'hosted': scan,
                     'chooser': (choose, lambda: None, {'sheet': None}), 'profile': self.profile, 'notice': lambda *a: self.told.append(a), 'log': self.lines.append}, **more)
        with mock.patch.object(od, '_destination', lambda *a, **k: destination), mock.patch.object(od, '_closed', lambda deps, pool: self.gate.append(1) or True):
            return od.start_season({'type': 'episode', 'title': 'Example Show', 'season': '1', 'tmdb': '7'}, numbers, owned, deps=deps)

    def test_try_again_without_internet_starts_the_same_season(self):
        """iPhone, 2026-12-31: the card said that there was no internet, and its Try again did nothing: it asked for one episode, without its number."""
        import os
        import why_not
        phone = types.SimpleNamespace(**dict({name: getattr(os, name) for name in dir(os)}, name='posix'))
        files, line, taps, closed = {}, [False], [], []
        sheet = types.SimpleNamespace(cancelled=lambda: False, set_sub=lambda text: None, end=lambda how: None, wait_closed=lambda: None, close=lambda: closed.append(1))

        def say(why, facts, values, card, last, again=None):
            taps.append(why)
            files.update({n: [self.file(n)] for n in (1, 2, 3)})
            line[0] = True      # the internet is back, and they tap Try again
            again()

        def choose(rows):
            self.cards.append(rows)
            return '1080p'
        with mock.patch.object(od, 'os', phone), mock.patch.object(why_not, 'say', say):
            self.assertTrue(self.press(files, [1, 2, 3], owned=[3], offline=lambda: not line[0], chooser=(choose, lambda: None, {'sheet': sheet})))
        self.assertEqual((taps, len(closed), len(self.cards)), (['offline'], 1, 1))
        self.assertEqual(sorted(self.asked), [1, 1, 2, 2])
        self.assertEqual(self.jobs(), [(1, '1080p', 0), (2, '1080p', 0)])

    def file(self, number, quality='1080p', size=700000):
        return self.put('/e%d-%s.mp4' % (number, quality), film(size=size), quality=quality)

    def jobs(self):
        return [(int(job['episode']), job['item']['quality'], len(job['alternates'])) for job in pc.load(self.profile)['jobs']]

    def test_every_episode_is_queued_with_one_card_and_one_notice(self):
        self.assertTrue(self.press({n: [self.file(n)] for n in range(1, 6)}, [1, 2, 3, 4, 5]))
        self.assertEqual(self.jobs(), [(n, '1080p', 0) for n in range(1, 6)])
        self.assertEqual([list(card) for card in self.cards], [['1080p']])
        self.assertEqual(self.cards[0]['1080p'][0], 5)
        self.assertEqual(self.told, [('Example Show season 1', '5 episodes queued')])      # Best match: no one quality is named
        self.assertEqual((self.gate, sorted(self.stopped)), ([], [1, 2, 3, 4, 5]))

    def test_an_episode_without_a_file_is_named(self):
        self.assertTrue(self.press({1: [self.file(1)], 3: [self.file(3)]}, [1, 2, 3]))
        self.assertEqual([job[0] for job in self.jobs()], [1, 3])
        self.assertIn('not found yet: E02', self.told[-1][1])
        self.assertEqual(self.gate, [])

    def test_no_file_for_any_episode_says_so_and_asks_nothing_about_p2p(self):
        """As for one film (Advisor, 2026-12-31). Only with every provider switched off does the card of before explain it."""
        import hosted_providers
        for off in (False, True):
            said = []
            with mock.patch.object(od, '_no_sources', lambda *a: said.append(1) or True), mock.patch.object(hosted_providers, 'all_off', lambda profile=None: off), \
                    mock.patch.object(hd, 'first', lambda profile=None: True):
                self.assertTrue(self.press({}, [1, 2]))
            self.assertEqual((sorted(self.asked), self.cards, self.jobs()), ([1, 2], [], []))
            card = off and os.name == 'nt'
            self.assertEqual((self.gate, said), ([1], []) if card else ([], [1]))

    def test_the_quality_asked_for_else_the_next_one_down(self):
        self.assertTrue(self.press({1: [self.file(1), self.file(1, '720p', 500000)], 2: [self.file(2), self.file(2, 'sd', 400000)], 3: [self.file(3)]}, [1, 2, 3], answer='720p'))
        self.assertEqual(self.jobs(), [(1, '720p', 0), (2, 'sd', 0), (3, '1080p', 0)])      # a bigger one only when there is nothing else
        self.assertEqual(len(self.told), 2)      # one line about the other quality, one for the season

    def test_drive_chosen_is_said_once(self):
        self.press({1: [self.file(1)], 2: [self.file(2)]}, [1, 2], destination='drive')
        self.assertEqual([hd.ALWAYS_HERE in text for _, text in self.told], [True])

    def test_cancel_queues_nothing_and_asks_nothing_more(self):
        self.assertTrue(self.press({1: [self.file(1)]}, [1], answer=own_pipeline.CANCEL))
        self.assertEqual((self.jobs(), self.told, self.gate), ([], [], []))
        self.assertTrue(self.press({}, [1, 2, 3], cancel=lambda: True))
        self.assertEqual((self.asked, self.gate), ([], []))

    def test_with_p2p_on_the_order_of_before_stays(self):
        import free_http
        for on in (False, True):
            with mock.patch.object(free_http, 'p2p_state', lambda profile=None: 'on' if on else 'off'), mock.patch.object(hd.Season, 'look', lambda season, request: self.asked.append(9) or []), \
                    mock.patch.object(od, '_no_sources', lambda *a: True), mock.patch.object(od, '_no_folder', lambda *a: False), mock.patch.dict('sys.modules'):
                deps = {'request_for': lambda n: {'media_type': 'episode', 'show_title': 'Example Show', 'season': 1, 'episode': n}, 'pool': [], 'chooser': (None, lambda: None, {'sheet': None}), 'profile': self.profile,
                        'notice': lambda *a: None, 'log': lambda text: None}
                self.asked = []
                with mock.patch.object(od, '_closed', lambda deps, pool: True):
                    self.assertTrue(od.start_season({'title': 'Example Show', 'season': '1'}, [1], deps=deps))
            self.assertEqual(self.asked, [] if on else [9])

    def test_no_log_line_names_a_file_or_its_address(self):
        self.press({1: [self.file(1)]}, [1])
        self.assertTrue(self.lines)
        self.assertFalse([line for line in self.lines if '127.0.0.1' in line or 'Example' in line])


if __name__ == '__main__':
    unittest.main()

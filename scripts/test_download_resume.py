"""A half-finished download (pc_downloads.save and run_one) against a small real web server on this PC: it carries on only when it is the same file of the same source."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import http.server
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import pc_downloads as pc

ONE, TWO = b'1' * 1400, b'2' * 1400
A, B = {'torrent_hash': 'a' * 40}, {'torrent_hash': 'b' * 40}


def put(path, data):
    with open(path, 'wb') as file:
        file.write(data)


class Server(object):
    """One film at any address. `cut`: how many bytes are sent before the line drops. `ranges` False: a server that always sends it all."""
    def __init__(self, data, etag='"one"'):
        self.data, self.etag, self.cut, self.ranges, self.asked = data, etag, None, True, []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked = self.headers.get('Range')
                outer.asked.append(asked)
                start, whole = int(asked[6:-1]) if asked and outer.ranges else 0, len(outer.data)
                if start and start >= whole:
                    self.send_response(416)
                    self.send_header('Content-Range', 'bytes */%d' % whole)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                self.send_response(206 if start else 200)
                if start:
                    self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, whole - 1, whole))
                self.send_header('Content-Length', str(whole - start))
                if outer.etag:
                    self.send_header('ETag', outer.etag)
                self.end_headers()
                self.wfile.write(outer.data[start:whole if outer.cut is None else start + outer.cut])

            def log_message(self, *args):
                pass
        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.link = 'http://127.0.0.1:%d/film.mkv' % self.httpd.server_port
        threading.Thread(target=self.httpd.serve_forever, args=(0.02,), daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p, self.base = os.path.join(tmp.name, 'profile'), os.path.join(tmp.name, 'Kodi Downloads')
        self.path = os.path.join(self.base, 'Movies', 'Sintel.mkv')
        self.part = self.path + '.part'
        self.server = Server(ONE)
        self.addCleanup(lambda: self.server.close())
        self.notes = []
        for patch in (mock.patch.object(os, 'name', 'posix'), mock.patch.object(pc, 'no_room', return_value=False)):      # the phone
            patch.start()
            self.addCleanup(patch.stop)

    def other(self, *args, **kwargs):
        self.server.close()
        self.server = Server(*args, **kwargs)

    def job(self, item=A):
        return pc.add(self.p, item, {}, 'movie', 'Sintel')

    def run_job(self, job):
        return pc.run_one(self.p, pc.get(self.p, job['id']), lambda item, request: self.server.link, notify=lambda head, text: self.notes.append((head, text)), base=self.base)

    def half(self, job, size=500):
        """The line drops after `size` bytes."""
        self.server.cut = size
        self.assertEqual(self.run_job(job), 'queued')
        self.assertEqual(os.path.getsize(self.part), size)
        self.server.cut = None
        self.server.asked.clear()

    def saved(self):
        with open(self.path, 'rb') as film:      # no Path here: Python 3.11 makes none while os.name is another system's
            return film.read()

    def left(self):
        return sorted(os.listdir(os.path.dirname(self.path)))


class SameSource(Case):
    def test_the_same_file_carries_on_and_leaves_only_the_film(self):
        job = self.job()
        self.half(job)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked, self.left()), (ONE, ['bytes=250-'], ['Sintel.mkv']))

    def test_a_new_address_for_the_same_source_carries_on(self):
        job = self.job()
        self.half(job)
        self.other(ONE)                                  # debrid services give a new link each time
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=250-']))

    def test_a_server_without_a_file_mark_goes_by_the_size(self):
        self.other(ONE, etag=None)
        job = self.job()
        self.half(job)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=250-']))

    def test_a_server_that_always_sends_it_all(self):
        job = self.job()
        self.half(job)
        self.server.ranges = False
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=250-']))


class NeverMixed(Case):
    def test_another_source_starts_again(self):
        job = self.job()
        self.half(job)
        pc.update(self.p, job['id'], item=B)
        self.other(TWO, etag='"one"')                    # as bad as it gets: same size and same file mark
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (TWO, [None]))

    def test_a_changed_file_mark_starts_again(self):
        job = self.job()
        self.half(job)
        self.other(TWO, etag='"two"')
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (TWO, ['bytes=250-', None]))

    def test_a_changed_size_starts_again(self):
        self.other(ONE, etag=None)
        job = self.job()
        self.half(job)
        self.other(TWO + b'2', etag=None)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (TWO + b'2', ['bytes=250-', None]))

    def test_a_half_file_from_before_the_update_starts_again(self):
        job = self.job()
        os.makedirs(os.path.dirname(self.path))
        put(self.part, TWO[:500])           # an older version kept no note about it
        pc.update(self.p, job['id'], part=self.part, sent=500, total=1400, percent=35)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, [None]))

    def test_a_spoiled_note_starts_again(self):
        job = self.job()
        self.half(job)
        for text in ('{', '[]', '{"size": "x"}'):
            put(self.part, TWO[:500])
            put(self.part + '.json', text.encode('utf-8'))
            pc.update(self.p, job['id'], status='queued')
            self.assertEqual(self.run_job(job), 'done')
            self.assertEqual(self.saved(), ONE)
            os.remove(self.path)

    def test_cancel_takes_the_note_away_too(self):
        job = self.job()
        self.half(job)
        self.assertTrue(pc.cancel(self.p, job['id']))
        self.assertEqual(self.left(), [])

    def test_the_note_holds_no_address(self):
        self.half(self.job())
        with open(self.part + '.json', encoding='utf-8') as handle:
            kept = handle.read()
        self.assertIn('1400', kept)
        self.assertNotIn('127.0.0.1', kept)


class AtTheEnd(Case):
    """Kodi can stop after the last byte and before the film gets its name."""
    def whole_part(self, extra=b''):
        job = self.job()
        self.half(job)
        put(self.part, ONE + extra)
        return job

    def test_a_complete_half_file_gets_its_name_without_asking_the_server(self):
        job = self.whole_part()
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked, self.left()), (ONE, [], ['Sintel.mkv']))

    def test_a_complete_half_file_of_another_source_is_not_taken(self):
        job = self.whole_part()
        pc.update(self.p, job['id'], item=B)
        self.other(TWO)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (TWO, [None]))

    def test_a_half_file_larger_than_the_film_starts_again(self):
        job = self.whole_part(b'22')
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, [None]))

    def test_there_is_no_more_starts_again_once(self):
        job = self.job()
        self.half(job, 900)
        self.other(TWO[:800])                            # the file became shorter than what is held: the server answers 416
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (TWO[:800], ['bytes=450-', None]))

    def test_a_job_that_failed_on_it_in_an_older_version_works_with_try_again(self):
        job = self.job()
        os.makedirs(os.path.dirname(self.path))
        put(self.part, ONE)
        pc.update(self.p, job['id'], status='failed', error='HTTPError', part=self.part, sent=1400, total=1400)
        self.assertTrue(pc.retry(self.p, job['id']))
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.left()), (ONE, ['Sintel.mkv']))


class OnThePC(Case):
    """Windows, a film from a debrid service: a cut connection is carried on like on the phone."""
    def setUp(self):
        super(OnThePC, self).setUp()
        patch = mock.patch.object(os, 'name', 'nt')
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_cut_connection_carries_on_from_the_half_file(self):
        job = self.job()
        self.half(job)
        self.assertEqual(pc.get(self.p, job['id'])['drops'], 1)
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked, self.left()), (ONE, ['bytes=250-'], ['Sintel.mkv']))

    def test_a_line_that_stays_away_fails_after_the_tries_and_keeps_the_half_file(self):
        job = self.job()
        self.half(job)
        self.server.cut = 0
        for n in range(pc.DROPS - 1):
            self.assertEqual(self.run_job(job), 'queued')
        self.assertEqual(self.run_job(job), 'failed')
        self.assertTrue(os.path.getsize(self.part) > 0)


class AnOldFailedRow(Case):
    """Remove on a failed row, while a newer try of the same title is in the list: the half file is the newer one's too."""
    def old_and_new(self):
        old = self.job()
        self.half(old)
        pc.update(self.p, old['id'], status='failed', error='HTTPError')
        new = self.job()
        self.assertNotEqual(new['id'], old['id'])
        return old, new

    def test_removing_it_leaves_the_half_file_to_a_newer_try_that_waits(self):
        old, new = self.old_and_new()
        self.assertTrue(pc.remove(self.p, old['id']))
        self.assertEqual(self.run_job(new), 'done')
        self.assertEqual((self.saved(), self.server.asked, self.left()), (ONE, ['bytes=250-'], ['Sintel.mkv']))

    def test_removing_it_leaves_the_half_file_to_a_newer_try_that_runs_or_is_paused(self):
        for status in ('working', 'paused'):
            old, new = self.old_and_new()
            self.server.cut = 300
            self.assertEqual(self.run_job(new), 'queued')      # it went on with the half file, so the list names that file on its row too
            self.server.cut = None
            held = os.path.getsize(self.part)
            pc.update(self.p, new['id'], status=status)
            self.assertTrue(pc.remove(self.p, old['id']))
            self.assertEqual((os.path.isfile(self.part) and os.path.getsize(self.part), status), (held, status))
            pc.cancel(self.p, new['id'])

    def test_removing_it_takes_the_half_file_when_no_other_try_is_left(self):
        old, new = self.old_and_new()
        pc.cancel(self.p, new['id'])
        put(self.part, ONE[:500])      # Cancel took it; a half file that is there again belongs to the old row alone
        self.assertTrue(pc.remove(self.p, old['id']))
        self.assertEqual(self.left(), [])


class PhoneFull(Case):
    FULL = 'Not enough free space on this iPhone.'

    def fill(self, job):
        self.half(job)
        with mock.patch.object(pc, 'no_room', return_value=True):
            return self.run_job(job)

    def test_it_pauses_keeps_the_half_file_and_says_why(self):
        job = self.job()
        self.assertEqual(self.fill(job), 'paused')
        self.assertEqual((pc.get(self.p, job['id'])['status'], os.path.getsize(self.part)), ('paused', 500))
        self.assertEqual(self.notes, [("Couldn't save to this iPhone", 'Sintel: ' + self.FULL)])
        row = pc.active_rows(self.p)[0]
        self.assertEqual((row['paused'], row['line']), (True, 'Paused \u00b7 ' + self.FULL))
        self.assertIsNone(pc.next_job(self.p))            # it does not try again and again by itself

    def test_resume_carries_on_when_there_is_room_again(self):
        job = self.job()
        self.fill(job)
        self.server.asked.clear()
        self.assertTrue(pc.resume(self.p, job['id']))
        self.assertNotIn(self.FULL, pc.active_rows(self.p)[0]['line'])
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=250-']))

    def test_the_disk_itself_says_full_while_writing(self):
        class Full(object):
            status, headers, sent = 200, {'Content-Length': '1400', 'ETag': '"one"'}, 0

            def read(self, n):
                self.sent += 1
                if self.sent > 1:
                    raise OSError(errno.ENOSPC, 'No space left on device')
                return ONE[:700]
        job = self.job()
        ended = pc.run_one(self.p, job, lambda item, request: 'https://x/f.mkv', open_url=lambda *a: Full(), notify=lambda *a: None, base=self.base)
        self.assertEqual((ended, os.path.getsize(self.part)), ('paused', 700))
        pc.resume(self.p, job['id'])
        self.assertEqual(self.run_job(job), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=350-']))

    def test_asking_for_the_film_again_goes_on_with_it(self):
        self.fill(self.job())
        self.server.asked.clear()
        again = self.job()
        self.assertNotIn('duplicate', again)
        self.assertEqual(len(pc.load(self.p)['jobs']), 1)
        self.assertEqual(self.run_job(again), 'done')
        self.assertEqual((self.saved(), self.server.asked), (ONE, ['bytes=250-']))

    def test_a_download_the_person_paused_is_still_not_queued_twice(self):
        job = self.job()
        pc.pause(self.p, job['id'])
        self.assertTrue(self.job().get('duplicate'))

    def test_cancelled_while_it_fills_up_stays_cancelled(self):
        job = self.job()
        self.half(job)

        def full(folder, need):
            pc.cancel(self.p, job['id'])
            return True
        with mock.patch.object(pc, 'no_room', side_effect=full):
            self.assertEqual(self.run_job(job), 'cancelled')
        self.assertEqual((pc.get(self.p, job['id'])['status'], self.left()), ('cancelled', []))


if __name__ == '__main__':
    unittest.main()

"""Downloads that go on outside Kodi (android_downloads.py), with a made-up Android: no Android, no network, made-up titles."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT), str(ROOT / 'migration/android/bootstrap')]
import android_downloads as ad  # noqa: E402
import pc_downloads as pc  # noqa: E402

FILM = b'\x1aE\xdf\xa3\x00' + b'film' * 5000
LINK = 'https://files.example/film.mkv'


class Android:
    """Its download service: writes the file piece by piece, whether Kodi is open or not."""
    def __init__(self):
        self.rows, self.starts, self.deaf, self.next = {}, [], False, 1

    def _hear(self):
        if self.deaf:
            raise RuntimeError('no answer')

    def start(self, url, headers, part, title, wifi):
        self._hear()
        assert not os.path.exists(part), 'Android refuses a file that is there'
        number, self.next = self.next, self.next + 1
        self.rows[number] = {'state': 'waiting', 'sent': 0, 'reason': 0, 'part': part}
        self.starts.append({'url': url, 'headers': headers, 'title': title, 'wifi': wifi, 'part': part})
        return number

    def ask(self, number):
        self._hear()
        return dict(self.rows[number]) if number in self.rows else None

    def find(self, part):
        self._hear()
        return [number for number, row in self.rows.items() if row['part'] == part]

    def remove(self, number):
        self._hear()
        row = self.rows.pop(number, None)
        if row and os.path.exists(row['part']):
            os.remove(row['part'])

    # what happens on the phone
    def fetch(self, count=None, data=FILM):
        for row in self.rows.values():
            if row['state'] in ('waiting', 'running'):
                have = data[:len(data) if count is None else count]
                Path(row['part']).write_bytes(have)
                row.update(sent=len(have), state='done' if count is None else 'running')

    def fail(self, reason):
        for row in self.rows.values():
            row.update(state='failed', reason=reason)
            if os.path.exists(row['part']):
                os.remove(row['part'])


class Outside(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir, self.base = os.path.join(folder.name, 'state'), os.path.join(folder.name, 'films')
        os.makedirs(self.dir)
        self.android, self.old, self.said, self.links = Android(), [], [], []
        self.steps, self.closing = [], False
        for patch in (mock.patch.object(pc, '_phone', lambda: True), mock.patch.object(pc, 'on_mobile', lambda: False), mock.patch.object(pc, 'no_room', lambda *a, **k: False)):
            patch.start()
            self.addCleanup(patch.stop)
        self.kodi()

    def kodi(self):
        """Kodi (again) opened: nothing is remembered but the files."""
        self.closing = False
        self.hands = ad.Hands(self.dir, self.android, old=self.old_way, sleep=self.second)

    def old_way(self, *args):
        self.old.append(args[1])
        self.assertEqual([row for row in self.android.rows.values() if row['part'] == args[1] + '.part'], [], 'two would write one file')
        return pc.__dict__['_real_save'](*args)

    def second(self, _):
        if not self.steps:
            self.fail('nothing happens any more')
        self.steps.pop(0)()

    def add(self, title='Example', **more):
        return pc.add(self.dir, {'name': title, 'torrent_hash': more.pop('source', 'a' * 40)}, dict(more), 'movie', title)['id']

    def open_url(self, url, headers=None, start=0):
        return types.SimpleNamespace(status=200, headers={'Content-Length': str(len(FILM)), 'Content-Type': 'video/x-matroska'}, read=io.BytesIO(FILM).read, close=lambda: None)

    def run_job(self, ident, *steps, link=LINK, open_url=None):
        self.steps = list(steps)

        def resolve(item, request):
            self.links.append(link)
            return link
        with mock.patch.object(pc, 'save', self.hands.save):
            return pc.run_one(self.dir, pc.get(self.dir, ident), resolve, open_url or self.open_url, lambda head, text: self.said.append(head), self.base, lambda: self.closing)

    def close(self):
        self.closing = True

    def films(self):
        return sorted(path.name for path in Path(self.base).rglob('*') if path.is_file())

    def get(self, ident):
        return pc.get(self.dir, ident)

    def test_android_fetches_it_and_it_gets_its_name(self):
        ident = self.add()
        seen = []
        self.assertEqual(self.run_job(ident, lambda: self.android.fetch(9000), lambda: seen.append(self.films()), self.android.fetch), 'done')
        self.assertTrue(all(name.endswith(('.part', '.part.json')) for name in seen[0]), seen)      # the Library never lists half a film
        self.assertEqual(Path(self.get(ident)['path']).read_bytes(), FILM)
        self.assertEqual((len(self.films()), self.old, self.hands.notes()), (1, [], {}))

    def test_it_goes_on_while_kodi_is_closed_and_is_there_at_the_next_start(self):
        ident = self.add()
        self.assertEqual(self.run_job(ident, lambda: self.android.fetch(9000), self.close), 'queued')
        self.android.fetch()      # Kodi is closed
        self.kodi()
        pc.recover(self.dir)
        self.assertEqual(self.hands.settle(lambda head, text: self.said.append(text)), 1)
        self.assertEqual((self.get(ident)['status'], Path(self.get(ident)['path']).read_bytes()), ('done', FILM))
        self.assertEqual((len(self.links), len(self.android.starts), len(self.said)), (1, 1, 1))      # nobody was asked for a link again
        self.assertEqual(self.hands.settle(), 0)

    def test_still_running_at_the_next_start_is_followed_not_begun_again(self):
        ident = self.add()
        self.run_job(ident, lambda: self.android.fetch(9000), self.close)
        self.kodi()
        self.assertEqual(self.hands.settle(), 0)
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')
        self.assertEqual((len(self.android.starts), self.old), (1, []))

    def test_its_link_ran_out_while_kodi_was_closed(self):
        ident = self.add()
        self.run_job(ident, self.close)
        self.android.fail(403)
        self.kodi()
        self.hands.settle()
        self.assertEqual(self.run_job(ident, self.android.fetch, link=LINK + '?new'), 'done')
        self.assertEqual([one['url'] for one in self.android.starts], [LINK, LINK + '?new'])

    def test_a_link_that_runs_out_under_way_gets_a_new_one(self):
        ident = self.add()
        self.assertEqual(self.run_job(ident, lambda: self.android.fail(410)), 'queued')
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')

    def test_kodi_ended_before_the_number_was_saved(self):
        ident = self.add()
        path = pc.target('movie', 'Example', '', '', '.mkv', self.base)
        os.makedirs(os.path.dirname(path))
        self.android.start(LINK, {}, path + '.part', 'x', False)
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')
        self.assertEqual((len(self.android.starts), len(self.android.rows)), (2, 1))      # the lost one was stopped

    def test_kodi_ended_in_the_middle_of_handing_over_and_android_is_silent(self):
        ident = self.add()

        def dies(*args):
            Android.start(self.android, *args)
            raise SystemExit      # Kodi is gone: the number is lost
        with mock.patch.object(self.android, 'start', dies), self.assertRaises(SystemExit):
            self.run_job(ident)
        self.kodi()
        pc.recover(self.dir)
        self.android.deaf = True
        self.run_job(ident)
        self.assertEqual(self.old, [])      # Android may be writing that file
        self.android.deaf = False
        pc.update(self.dir, ident, status='queued')
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')
        self.assertEqual(len(self.android.rows), 1)

    def test_a_number_that_cannot_be_saved_means_the_old_way(self):
        ident = self.add()
        with mock.patch.object(self.hands, '_keep', lambda part, note: note is None):
            self.assertEqual(self.run_job(ident), 'done')
        self.assertEqual((len(self.old), self.android.rows), (1, {}))

    def test_pause_stops_android_and_says_that_nothing_is_left(self):
        ident = self.add()
        with mock.patch.object(pc.time, 'time', side_effect=iter(range(1000, 9000)).__next__):
            self.assertEqual(self.run_job(ident, lambda: self.android.fetch(9000), lambda: None, lambda: pc.pause(self.dir, ident)), 'paused')
        self.assertEqual((self.android.rows, self.films(), self.get(ident)['percent'], self.get(ident)['sent']), ({}, [], 0, 0))

    def test_cancelled_while_nobody_follows_it(self):
        ident = self.add()
        self.run_job(ident, self.close)
        self.kodi()
        pc.cancel(self.dir, ident)
        self.hands.settle()
        self.assertEqual((self.android.rows, self.hands.notes(), self.films()), ({}, {}, []))

    def test_taken_away_in_androids_list_is_cancelled_and_not_begun_again(self):
        ident = self.add()
        self.assertEqual(self.run_job(ident, self.android.rows.clear), 'cancelled')
        self.assertEqual((len(self.android.starts), self.old, self.hands.notes()), (1, [], {}))

    def test_no_room_under_way(self):
        ident = self.add()
        self.assertEqual(self.run_job(ident, lambda: self.android.fetch(9000), lambda: self.android.fail(ad.NO_ROOM)), 'paused')
        job = self.get(ident)
        self.assertEqual((pc.full(job), job['total'], job['percent']), (True, len(FILM), 0))

    def test_no_room_is_said_before_it_is_handed_over(self):
        ident = self.add()
        with mock.patch.object(pc, 'no_room', lambda *a, **k: True):
            self.assertEqual(self.run_job(ident), 'paused')
        self.assertEqual(self.android.starts, [])

    def test_a_reason_only_android_knows_means_the_old_way(self):
        ident = self.add()
        self.assertEqual(self.run_job(ident, lambda: self.android.fail(1008)), 'done')
        self.assertEqual(len(self.old), 1)

    def test_a_short_file_or_a_web_page_is_never_the_film(self):
        for bad in (FILM[:-1], b'<html>' + b' ' * (len(FILM) - 6)):
            ident = self.add(title='Bad %d' % len(bad))
            self.assertIn(self.run_job(ident, lambda: self.android.fetch(data=bad)), ('queued', 'failed'))
            self.assertEqual((self.films(), self.android.rows), ([], {}))

    def test_what_stays_the_old_way(self):
        """A link that needs a key in its headers, one without https, a half file that is here."""
        for number, link in enumerate((LINK + '|Authorization=Bearer x', LINK + '|Cookie=a', 'http://files.example/film.mkv')):
            self.assertEqual(self.run_job(self.add(title='Old %d' % number), link=link), 'done')
        ident = self.add(title='Half')
        part = pc.target('movie', 'Half', '', '', '.mkv', self.base) + '.part'
        os.makedirs(os.path.dirname(part), exist_ok=True)
        Path(part).write_bytes(FILM[:9000])
        pc._write_note(part, 'a' * 40, len(FILM), '')
        self.assertEqual(self.run_job(ident), 'done')
        self.assertEqual((len(self.old), self.android.starts), (4, []))

    def test_a_plain_header_goes_along_and_no_link_is_kept(self):
        ident = self.add()
        self.run_job(ident, self.close, link=LINK + '|User-Agent=Kodi')
        self.assertEqual(self.android.starts[0]['headers'], {'User-Agent': 'Kodi'})
        self.assertNotIn('files.example', Path(self.dir, ad.NAME).read_text())

    def test_an_automatic_one_waits_for_wifi_with_android_until_a_person_taps_it(self):
        ident = self.add(auto=True)
        self.run_job(ident, self.close)
        self.assertTrue(self.android.starts[0]['wifi'])
        self.kodi()
        pc.start_now(self.dir, ident)
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')
        self.assertEqual([one['wifi'] for one in self.android.starts], [True, False])

    def test_another_source_never_mixes_with_the_first(self):
        ident = self.add()
        self.run_job(ident, lambda: self.android.fetch(9000), self.close)
        pc.update(self.dir, ident, item={'name': 'Example', 'torrent_hash': 'b' * 40})
        self.kodi()
        self.assertEqual(self.run_job(ident, self.android.fetch), 'done')
        self.assertEqual((len(self.android.starts), len(self.android.rows)), (2, 1))

    def test_android_that_does_not_answer_never_gets_a_second_writer(self):
        ident = self.add()
        self.run_job(ident, lambda: self.android.fetch(9000), self.close)
        self.kodi()
        self.android.deaf = True
        self.assertEqual(self.hands.settle(), 0)
        self.assertEqual(self.run_job(ident, *[lambda: None] * ad.SILENT), 'queued')
        self.assertEqual((self.old, len(self.hands.notes())), ([], 1))

    def test_android_that_never_answers_is_the_old_way(self):
        self.android.deaf = True
        self.assertEqual(self.run_job(self.add()), 'done')
        self.assertEqual(len(self.old), 1)

    def test_it_is_not_in_the_app_before_the_trial(self):
        import android_payload
        self.assertIn('android_downloads.py', android_payload.NOT_PACKED_YET)
        self.assertFalse(set(android_payload.NOT_PACKED_YET) & set(android_payload.OWN))
        self.assertFalse([1 for swaps in (android_payload.DOWNLOADS, android_payload.FIXES) for swap in swaps for name in android_payload.NOT_PACKED_YET if name[:-3] in swap[-1]])


pc.__dict__['_real_save'] = pc.save
if __name__ == '__main__':
    unittest.main()

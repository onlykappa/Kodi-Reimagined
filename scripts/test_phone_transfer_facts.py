"""The phone's Transfers page (board mobile-15): why a download waits, what failed, what went on after a restart; and an automatic episode that waits for Wi-Fi in the list.
Made-up titles, temporary folders, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import errno
import os
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import shared_files

sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT)]
import background  # noqa: E402
import cache_tune  # noqa: E402
import pc_downloads as pc  # noqa: E402
import pc_downloads_worker as worker  # noqa: E402
import transfer_rows  # noqa: E402
import transfers  # noqa: E402
import transfers_page as tp  # noqa: E402
import work_state  # noqa: E402

GB = 1024 ** 3


class Phone(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = folder.name
        self.dir = os.path.join(self.top, 'addon_data', 'service.kodi.ios.bootstrap')
        os.makedirs(self.dir)
        self.mobile = False
        for patch in (mock.patch.object(pc, '_phone', lambda: True), mock.patch.object(pc, 'default_root', lambda *a: self.top), mock.patch.object(cache_tune, 'on_mobile', lambda: self.mobile)):
            patch.start()
            self.addCleanup(patch.stop)

    def add(self, episode='1', auto=False, **fields):
        job = pc.add(self.dir, {'name': 'Example'}, dict({'poster': 'p.jpg'}, **({'auto': True} if auto else {})), 'episode', 'Example Show', '1', episode)
        if fields:
            pc.update(self.dir, job['id'], **fields)
        return job['id']

    def get(self, ident):
        return pc.get(self.dir, ident)

    def model(self):
        rows = [dict(row, step='Saving') for row in pc.active_rows(self.dir)]
        return transfers.with_failed(work_state.build({'torrents': rows}, time.time()), self.top)

    def page(self, opened=False):
        """What the page shows, exactly as transfers.Page.refresh puts it together on a phone."""
        model = self.model()
        props, pct, kind, others = transfers.page_state({'jobs': {}, 'finished': []}, time.time(), '', [], model)
        shown = transfers.model_job(model, kind) if kind else None
        props.update(tp.phone(shown, [transfers.model_job(model, k) for k in others], opened))
        return props, shown, model


class WiFi(Phone):
    def test_an_automatic_one_waits_and_goes_on_by_itself(self):
        automatic, tapped = self.add('1', auto=True), self.add('2')
        self.assertNotIn('auto', self.get(automatic)['request'])
        self.mobile = True
        self.assertEqual(pc.next_job(self.dir)['id'], tapped)
        self.mobile = False
        self.assertEqual(pc.next_job(self.dir)['id'], automatic)

    def test_every_tap_makes_it_an_ordinary_one(self):
        taps = {'resume': lambda i: pc.pause(self.dir, i) and pc.resume(self.dir, i), 'start now': lambda i: pc.start_now(self.dir, i),
                'again': lambda i: pc.update(self.dir, i, status='failed') and pc.retry(self.dir, i), 'asked for': lambda i: self.add(self.get(i)['episode'])}
        self.mobile = True
        for number, (name, tap) in enumerate(taps.items(), 1):
            ident = self.add(str(number), auto=True)
            self.assertIsNone(pc.next_job(self.dir), name)
            self.assertTrue(tap(ident), name)
            self.assertEqual(pc.next_job(self.dir)['id'], ident, name)
            pc.cancel(self.dir, ident)

    def test_another_ones_start_now_does_not_make_it_ordinary(self):
        automatic, tapped = self.add('1', auto=True), self.add('2')
        pc.start_now(self.dir, tapped)
        self.assertTrue(self.get(automatic)['auto'])

    def test_a_running_one_steps_back_when_the_phone_leaves_wifi(self):
        ident = self.add('1', auto=True)
        asked = []

        def run_one(folder, job, resolve, notify=None, cancel=None, **more):
            pc.update(folder, job['id'], status='working')
            asked.append(cancel())
            self.mobile = True
            clock[0] += worker.EVERY
            asked.append(cancel())
            pc.update(folder, job['id'], status='queued')
            return 'queued'
        clock = [100.0]
        with mock.patch.object(pc, 'run_one', run_one), mock.patch.object(worker, 'time', types.SimpleNamespace(monotonic=lambda: clock[0])):
            worker.one(self.dir, lambda line: None, lambda: False)
            self.assertEqual(asked, [False, True])
            self.assertIsNone(worker.one(self.dir, lambda line: None, lambda: False))
        self.assertNotIn('broke', self.get(ident))

    def test_the_list_says_so_and_the_phone_may_sleep(self):
        self.add('1', auto=True)
        self.mobile = True
        rows = pc.active_rows(self.dir)
        self.assertEqual((rows[0]['hold'], rows[0]['line']), ('wifi', 'Paused \u00b7 waiting for Wi-Fi'))
        self.assertEqual(background.reason(rows, [], False), '')
        line = transfer_rows.queued_rows(self.model())[0]
        self.assertIn('waiting for Wi-Fi', line['line'])
        self.assertTrue(transfer_rows.can_start_now(line))

    def test_windows_never_waits(self):
        self.add('1', auto=True)
        self.mobile = True
        with mock.patch.object(pc, '_phone', lambda: False):
            self.assertIsNotNone(pc.next_job(self.dir))
            self.assertNotIn('hold', pc.active_rows(self.dir)[0])


class Page(Phone):
    def test_no_room_says_what_to_free_and_never_paused_by_you(self):
        self.add(status='paused', error=pc.ROOM, total=3 * GB, percent=40, sent=GB)
        with mock.patch('shutil.disk_usage', return_value=types.SimpleNamespace(free=GB)):
            props, shown, _ = self.page()
        self.assertEqual((shown['hold'], shown['needs']), ('room', 2 * GB + pc.SPARE))
        self.assertEqual((props['chip'], props['box.title'], props['can.where'], props['pause.label']), ('No room', 'Not enough room on this phone', 'true', 'Try again'))
        self.assertNotIn('Paused by you', props['line'])
        self.assertTrue(transfer_rows.pause(self.top, shown))
        self.assertEqual(self.get(shown['id'][3:])['status'], 'queued')

    def test_cancel_on_a_full_phone_removes_the_half_file(self):
        part = os.path.join(self.top, 'z.part')
        with open(part, 'wb') as handle:
            handle.write(b'1' * 1000)
        ident = self.add(status='paused', error=pc.ROOM, total=3 * GB, percent=40, sent=GB, part=part)
        props, shown, _ = self.page()
        self.assertEqual((shown['hold'], props['can.cancel']), ('room', 'true'))
        self.assertTrue(props['note'].endswith('Cancel deletes the part that was saved.'), props['note'])
        self.assertTrue(transfer_rows.cancel(self.top, shown))
        self.assertFalse(os.path.exists(part))
        self.assertIsNone(self.page()[1])
        row = transfer_rows.history(self.top)[0]
        self.assertEqual((self.get(ident)['status'], row['status'], row['percent']), ('cancelled', 'Cancelled', 40))

    def test_what_is_here_counts_and_enough_room_needs_nothing(self):
        part = os.path.join(self.top, 'x.part')
        with open(part, 'wb') as handle:
            handle.write(b'1' * 1000)
        job = {'part': part, 'total': 5000}
        self.assertEqual(pc.needs(job, lambda folder: types.SimpleNamespace(free=100)), 4000 + pc.SPARE - 100)
        self.assertEqual(pc.needs(job, lambda folder: types.SimpleNamespace(free=GB)), 0)
        self.assertEqual(pc.needs({'part': part}), 0)

    def test_the_size_is_known_even_when_not_a_byte_came(self):
        ident = self.add()
        error = OSError(errno.ENOSPC, 'full')
        error.total = 3 * GB
        with mock.patch.object(pc, 'save', side_effect=error):
            self.assertEqual(pc.run_one(self.dir, self.get(ident), lambda item, request: 'https://files.example/a.mkv', base=self.top), 'paused')
        self.assertEqual(self.get(ident)['total'], 3 * GB)

    def test_a_cut_line_stays_a_card(self):
        self.add('1', drops=1)
        props, shown, model = self.page()
        self.assertEqual((shown['hold'], props['chip']), ('connection', 'Waiting for a connection'))
        self.assertEqual(transfer_rows.queued_rows(model), [])

    def test_a_failed_one_can_be_tried_again_or_removed(self):
        part = os.path.join(self.top, 'y.part')
        with open(part, 'wb') as handle:
            handle.write(b'1')
        ident = self.add(status='failed', reason='The site said no.', source=3, percent=30, part=part, ended=time.time())
        props, shown, _ = self.page()
        self.assertEqual({k: shown[k] for k in ('failed', 'tried', 'reason', 'kept', 'poster')}, {'failed': True, 'tried': 3, 'reason': 'The site said no.', 'kept': True, 'poster': 'p.jpg'})
        self.assertEqual((props['chip'], props['cancel.label'], props['box.text']), ('Failed', 'Remove', 'The site said no. Kodi tried 3 sources.'))
        self.assertTrue(transfer_rows.pause(self.top, shown))
        self.assertEqual(self.get(ident)['status'], 'queued')
        self.assertTrue(os.path.isfile(part))      # it goes on from there
        pc.update(self.dir, ident, status='failed')
        self.assertTrue(transfer_rows.cancel(self.top, shown))
        self.assertEqual((self.get(ident)['status'], os.path.isfile(part)), ('cancelled', False))
        self.assertIsNone(self.page()[1])

    def test_an_old_failure_is_only_in_history(self):
        self.add(status='failed', ended=time.time() - 2 * pc.FAILED_SHOWN)
        self.assertEqual(pc.failed_rows(self.dir), [])

    def test_the_reason_is_kept_in_plain_words(self):
        ident = self.add()

        def resolve(item, request):
            raise ValueError('The service did not give a link.')
        said = []
        self.assertEqual(pc.run_one(self.dir, self.get(ident), resolve, notify=lambda head, text: said.append(text), base=self.top), 'failed')
        self.assertTrue(self.get(ident)['reason'])
        self.assertTrue(said[0].endswith(self.get(ident)['reason']), (said, self.get(ident)['reason']))

    def test_what_was_running_went_on_after_the_restart(self):
        killed, closed, waiting = self.add('1', status='working'), self.add('2', broke=True), self.add('3')
        pc.recover(self.dir)
        self.assertEqual([bool(self.get(i).get('carried')) for i in (killed, closed, waiting)], [True, True, False])
        pc.update(self.dir, killed, status='working')
        props, shown, _ = self.page(opened=True)
        self.assertEqual((props['chip'], props['box.title']), ('Carried on', 'Picked up where they stopped'))
        self.assertEqual(self.page(opened=False)[0]['box.title'], '')
        pc.update(self.dir, killed, status='done')
        pc.recover(self.dir)
        self.assertFalse(self.get(closed).get('carried'))      # it did not run since: nothing went on this time

    def test_history_has_the_picture_and_how_far_it_came(self):
        self.add('1', status='failed', percent=30, ended=time.time())
        self.add('2', status='done', ended=time.time() - 5)
        rows = transfer_rows.history(self.top)
        self.assertEqual([(r['poster'], r['percent']) for r in rows], [('p.jpg', 30), ('p.jpg', 100)])
        props = transfers.history_properties(rows)
        self.assertEqual((props['hist.1.poster'], props['hist.1.pct'], props['hist.3.poster'], props['hist.3.pct']), ('p.jpg', '30', '', ''))


if __name__ == '__main__':
    unittest.main()

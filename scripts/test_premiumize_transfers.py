import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import premiumize_transfers as pt


class Transfers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name

    def listing(self, *transfers):
        return lambda method, path: {'transfers': list(transfers)}

    def test_a_sent_transfer_shows_its_percent_then_ends(self):
        pt.add(self.p, 'abc', 'movie', 'Sintel')
        self.assertEqual(pt.active_rows(self.p)[0]['line'], 'Sending to Premiumize cloud')
        self.assertEqual(pt.poll(self.p, self.listing({'id': 'abc', 'status': 'running', 'progress': 0.42})), [])
        row = pt.active_rows(self.p)[0]
        self.assertEqual((row['title'], row['progress'], row['line']), ('Sintel', 42, 'Sending to Premiumize cloud \u00b7 42%'))
        ended = pt.poll(self.p, self.listing({'id': 'abc', 'status': 'finished', 'progress': 1}))
        self.assertEqual([(j['title'], how) for j, how in ended], [('Sintel', 'done')])
        self.assertEqual(pt.active_rows(self.p), [])

    def test_a_cached_item_is_finished_on_the_first_look(self):
        pt.add(self.p, 'x', 'episode', 'Show', 1, 2)
        ended = pt.poll(self.p, self.listing({'id': 'x', 'status': 'finished', 'progress': 1}))
        self.assertEqual(pt.label(ended[0][0]), 'Show \u00b7 S01 E02')

    def test_an_unlisted_transfer_is_dropped_without_a_finished_notice(self):
        pt.add(self.p, 'gone', 'movie', 'Old')
        self.assertEqual(pt.poll(self.p, self.listing()), [])
        self.assertEqual(pt.active_rows(self.p), [])

    def test_errors_end_it_as_failed_and_a_network_failure_changes_nothing(self):
        pt.add(self.p, 'bad', 'movie', 'Bad')
        pt.add(self.p, 'ok', 'movie', 'Fine')

        def down(method, path):
            raise OSError('offline')
        self.assertEqual(pt.poll(self.p, down), [])
        self.assertEqual(len(pt.active_rows(self.p)), 2)
        ended = pt.poll(self.p, self.listing({'id': 'bad', 'status': 'error', 'progress': 0, 'message': 'x'}, {'id': 'ok', 'status': 'waiting', 'progress': 0.1}))
        self.assertEqual([(j['title'], how) for j, how in ended], [('Bad', 'failed')])
        self.assertEqual([r['title'] for r in pt.active_rows(self.p)], ['Fine'])

    def test_no_id_is_not_tracked_and_nothing_open_asks_nothing(self):
        self.assertIsNone(pt.add(self.p, '', 'movie', 'X'))

        def never(method, path):
            raise AssertionError('asked')
        self.assertEqual(pt.poll(self.p, never), [])


if __name__ == '__main__':
    unittest.main()

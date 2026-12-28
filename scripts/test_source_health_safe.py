"""The shared source-health file under several writers (Version 1.4, provider upgrade): merged under a lock, never replaced with less, cleaned on reading."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import email.utils
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import file_lock                                                       # noqa: E402
import quiet                                                           # noqa: E402
import source_health                                                   # noqa: E402


class Saving(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = str(self.folder / 'source-health.json')

    def test_concurrent_health_records_preserve_other_sources(self):
        keys = ['torrentio', 'comet', 'pov', 'prism', 'jacktook', 'otaku']
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda key: source_health.Health(self.path).record(key, 'refused', 120), keys))
        saved = source_health.Health(self.path)
        self.assertEqual(set(saved.data), set(keys))
        self.assertTrue(all(saved.state(key) == 'cooldown' for key in keys))

    def test_transient_windows_replace_denial_retries_without_losing_or_doubling_updates(self):
        source_health.Health(self.path).record('pov', 'offline')
        original, attempts = source_health.os.replace, []

        def replace(part, target):
            if str(target) == self.path:
                attempts.append(part)
                if len(attempts) < 3:
                    raise PermissionError('synthetic sharing violation')
            return original(part, target)

        with mock.patch.object(source_health.os, 'replace', replace):
            source_health.Health(self.path).record('jacktook', 'refused', 120)
        data = source_health.Health(self.path).data
        self.assertEqual(set(data), {'pov', 'jacktook'})
        self.assertEqual(data['jacktook']['fails'], 1)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(list(self.folder.glob('.health-*')), [])

    def test_transient_read_denial_does_not_replace_existing_health_with_empty_state(self):
        health = source_health.Health(self.path)
        health.record('pov', 'offline')
        original, denied = open, []

        def read(*args, **kwargs):
            if str(args[0]) == self.path and not denied:
                denied.append(True)
                raise PermissionError('synthetic read denial')
            return original(*args, **kwargs)

        with mock.patch.object(source_health, 'open', read, create=True):
            health.record('jacktook', 'refused', 120)
        self.assertEqual(set(source_health.Health(self.path).data), {'pov', 'jacktook'})

    def test_a_file_that_stays_busy_is_said_in_the_log_and_the_wait_still_counts_here(self):
        source_health.Health(self.path).record('pov', 'offline')
        health, lines = source_health.Health(self.path), []
        held, done = threading.Event(), threading.Event()

        def hold():
            with file_lock.exclusive(self.path + '.lock', blocking=False):
                held.set()
                done.wait(10)

        other = threading.Thread(target=hold)
        other.start()
        self.addCleanup(other.join)
        self.addCleanup(done.set)
        self.assertTrue(held.wait(5))
        xbmc = types.SimpleNamespace(log=lambda line, level=0: lines.append(line), LOGINFO=1)
        quiet._SEEN.clear()
        with mock.patch.object(source_health, 'SAVE_SECONDS', .05), mock.patch.dict(sys.modules, {'xbmc': xbmc}):
            health.record('swarm:0123456789abcdef0123456789abcdef01234567', 'refused', 3600)
        self.assertEqual(health.state('swarm:0123456789abcdef0123456789abcdef01234567'), 'cooldown')
        self.assertEqual(len(lines), 1)
        self.assertIn('source health not saved for swarm', lines[0])
        self.assertNotIn('0123456789abcdef', lines[0])
        self.assertEqual(set(json.loads(Path(self.path).read_text(encoding='utf-8'))), {'pov'})      # the other writer's file is untouched

    def test_corrupt_health_types_do_not_break_scheduling(self):
        Path(self.path).write_text(json.dumps({'pov': {'until': 'broken', 'fails': 'bad', 'kind': ['bad']}}), encoding='utf-8')
        health = source_health.Health(self.path)
        self.assertEqual(health.state('pov'), 'unknown')
        health.record('pov', 'offline')
        self.assertEqual(health.state('pov'), 'cooldown')

    def test_cleaning_keeps_what_the_account_modules_store(self):
        now = time.time()
        Path(self.path).write_text(json.dumps({'debrid': {'ok': now, 'auth': 'AUTH_BAD_APIKEY', 'premium': False, 'paid_once': True, 'other': 'dropped'},
                                               'torbox': {'ok': now, 'auth': 'not a code', 'premium': 'yes'}}), encoding='utf-8')
        source_health.Health(self.path).record('pov', 'offline')
        data = source_health.Health(self.path).data
        self.assertEqual({k: data['debrid'][k] for k in ('auth', 'premium', 'paid_once')}, {'auth': 'AUTH_BAD_APIKEY', 'premium': False, 'paid_once': True})
        self.assertNotIn('other', data['debrid'])
        self.assertNotIn('auth', data['torbox'])
        self.assertNotIn('premium', data['torbox'])

    def test_retry_after_is_read_as_seconds_or_a_date_from_either_kind_of_error(self):
        error = RuntimeError('private URL must not be parsed')
        error.response = types.SimpleNamespace(status_code=429, headers={'Retry-After': '120'})
        self.assertEqual(source_health.retry_after(error), 120)
        error.response.headers = {'retry-after': email.utils.formatdate(time.time() + 120, usegmt=True)}
        self.assertGreaterEqual(source_health.retry_after(error), 118)
        error.response.headers = {'Retry-After': '999999999'}
        self.assertEqual(source_health.retry_after(error), 86400)

    def test_a_clear_that_cannot_get_the_file_in_time_says_so_and_does_not_crash(self):
        for error in (BlockingIOError, PermissionError, OSError):
            with mock.patch.object(file_lock, 'exclusive', side_effect=error('synthetic')), mock.patch.object(quiet, 'note') as note:
                self.assertTrue(source_health.Health(self.path).forget('pov'))
            self.assertIsInstance(note.call_args[0][1], error)


if __name__ == '__main__':
    unittest.main()

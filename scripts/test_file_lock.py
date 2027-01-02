"""Real processes must serialize profile updates on Linux and Windows."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import multiprocessing
import sys
import tempfile
import unittest
from pathlib import Path
import shared_files

sys.path.insert(0, str(shared_files.LIB))
from file_lock import exclusive, replace


def increment(folder):
    path = Path(folder) / 'counter'
    for _ in range(30):
        with exclusive(str(path) + '.lock'):
            value = int(path.read_text())
            path.write_text(str(value + 1))


def try_locked(path, queue):
    try:
        with exclusive(path, blocking=False):
            queue.put('acquired')
    except BlockingIOError:
        queue.put('busy')


class ProfileLock(unittest.TestCase):
    def test_processes_do_not_lose_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'counter'
            path.write_text('0')
            processes = [multiprocessing.get_context('spawn').Process(target=increment, args=(folder,)) for _ in range(4)]
            for process in processes:
                process.start()
            for process in processes:
                process.join(30)
                if process.is_alive():
                    process.terminate()
                    process.join()
                    self.fail('profile lock deadlocked')
                self.assertEqual(process.exitcode, 0)
            self.assertEqual(path.read_text(), '120')

    def test_nonblocking_contention(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'lock')
            context = multiprocessing.get_context('spawn')
            queue = context.Queue()
            with exclusive(path):
                process = context.Process(target=try_locked, args=(path, queue))
                process.start()
                try:
                    self.assertEqual(queue.get(timeout=10), 'busy')
                finally:
                    process.join(10)
                    if process.is_alive():
                        process.terminate()
                        process.join()
                self.assertEqual(process.exitcode, 0)
            queue.close()

    def test_exception_releases_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'lock')
            with self.assertRaises(ValueError):
                with exclusive(path):
                    raise ValueError('cancelled update')
            with exclusive(path):
                pass

    def test_preparation_imports_without_posix_modules(self):
        import prepare_downloads, driveupload, debrid_drive, episode_watch
        self.assertTrue(callable(prepare_downloads.check_request))
        self.assertTrue(callable(driveupload.transfer_lock))


REAL_REPLACE = __import__('os').replace


class AtomicReplace(unittest.TestCase):
    """Windows refuses to replace a file a reader has open (ISSUE: season upload made a 4th folder, PR 102 run 48430316840)."""
    def busy(self, times):
        calls = {'n': 0}
        def flaky(source, target):
            calls['n'] += 1
            if calls['n'] <= times:
                error = PermissionError(13, 'in use')
                error.winerror = 32
                raise error
            return REAL_REPLACE(source, target)
        return calls, flaky

    def test_windows_waits_out_a_reader_then_replaces(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / 'a', Path(folder) / 'b'
            a.write_text('new'); b.write_text('old')
            calls, flaky = self.busy(3)
            naps = []
            with patch.object(os, 'replace', flaky):
                replace(a, b, windows=True, sleep=naps.append)
            self.assertEqual((b.read_text(), calls['n'], len(naps)), ('new', 4, 3))

    def test_windows_gives_up_after_the_deadline(self):
        import os
        from unittest.mock import patch
        ticks = iter([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        calls, flaky = self.busy(99)
        with patch.object(os, 'replace', flaky):
            with self.assertRaises(PermissionError):
                replace('a', 'b', windows=True, clock=lambda: next(ticks), sleep=lambda s: None)
        self.assertEqual(calls['n'], 3)    # clock 0 sets the 3 s deadline; tries at 1 and 2 retry, the one at 3 raises

    def test_posix_and_other_errors_raise_at_once(self):
        import os
        from unittest.mock import patch
        calls, flaky = self.busy(99)
        with patch.object(os, 'replace', flaky):
            with self.assertRaises(PermissionError):
                replace('a', 'b', windows=False)
        self.assertEqual(calls['n'], 1)
        def missing(source, target):
            raise FileNotFoundError(2, 'gone')
        with patch.object(os, 'replace', missing):
            with self.assertRaises(FileNotFoundError):
                replace('a', 'b', windows=True, sleep=lambda s: self.fail('must not wait'))


class RealReader(unittest.TestCase):
    """A real open reader, not a mock: on Windows the first os.replace is refused (DEC-WIN-002)."""
    def test_replace_succeeds_while_a_reader_holds_the_target_open(self):
        import threading, time
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / 'a', Path(folder) / 'b'
            a.write_text('new'); b.write_text('old')
            opened, done = threading.Event(), threading.Event()
            def reader():
                with open(b, 'rb') as handle:
                    opened.set()
                    done.wait(5)
                    handle.read()
            thread = threading.Thread(target=reader)
            thread.start()
            opened.wait(5)
            threading.Timer(0.3, done.set).start()
            try:
                replace(a, b)
            finally:
                done.set()
                thread.join(5)
            self.assertEqual(b.read_text(), 'new')


class RawReplaceRatchet(unittest.TestCase):
    """Raw os.replace in shared code can fail on Windows when a page reads the file (DEC-WIN-002).

    A start-up wrapper cannot cover page scripts (separate interpreters), so each
    file moves to file_lock.replace when it is reached. This list may only shrink.
    """
    def test_raw_replace_calls_only_shrink(self):
        import json, re
        root = Path(__file__).resolve().parents[1]
        lib = shared_files.LIB
        baseline = json.loads((Path(__file__).with_name('windows_replace_baseline.json')).read_text())
        found = {}
        for path in sorted(lib.rglob('*.py')):
            if path.name in ('file_lock.py', 'setup_copy.py'):      # setup_copy also runs outside Kodi, without our other files: its _move waits for a reader itself
                continue
            count = len(re.findall(r'\bos\.replace\(', path.read_text(encoding='utf-8')))
            if count:
                found[path.relative_to(lib).as_posix()] = count
        grew = {k: v for k, v in found.items() if v > baseline.get(k, 0)}
        shrank = {k: v for k, v in baseline.items() if found.get(k, 0) < v}
        self.assertEqual(grew, {}, 'new raw os.replace: use file_lock.replace')
        self.assertEqual(shrank, {}, 'converted: lower scripts/windows_replace_baseline.json')


if __name__ == '__main__':
    unittest.main()

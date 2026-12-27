"""Cross-process advisory lock and atomic replace for shared profile updates on POSIX and Windows.

The lock file persists; deleting it would allow two processes to lock different
files at the same path. Windows locks byte zero; POSIX retains whole-file flock.
"""
import contextlib
import errno
import os
import time


@contextlib.contextmanager
def exclusive(path, blocking=True):
    with open(path, 'a+b') as guard:
        if os.name == 'nt':
            import msvcrt
            # locking() can lock beyond EOF. Always use the same byte and retry
            # contention only (LK_LOCK itself gives up after ten seconds).
            guard.seek(0)
            while True:
                try:
                    msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as error:
                    if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    if not blocking:
                        raise BlockingIOError(error.errno, str(error)) from error
                    time.sleep(0.05)
            try:
                yield
            finally:
                guard.seek(0)
                msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(guard, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            try:
                yield
            finally:
                fcntl.flock(guard, fcntl.LOCK_UN)


REPLACE_SECONDS = 3.0
_BUSY = (5, 32, 33)   # Windows: access denied, sharing violation, lock violation


def _windows():
    return os.name == 'nt'


def replace(source, target, windows=None, clock=time.monotonic, sleep=time.sleep):
    """os.replace that waits out a reader on Windows.

    Windows refuses to replace a file another thread or process has open for
    reading (PermissionError) and Python opens files without delete sharing, so a
    page reading the state file while the service saves it made the save fail.
    A busy target is retried for up to REPLACE_SECONDS; any other error, and any
    error on POSIX (where replace never waits on readers), is raised at once.
    """
    if windows is None:
        windows = _windows()
    deadline = clock() + REPLACE_SECONDS
    delay = 0.01
    while True:
        try:
            return os.replace(source, target)
        except PermissionError as error:
            busy = getattr(error, 'winerror', None) in _BUSY or error.errno == errno.EACCES
            if not windows or not busy or clock() >= deadline:
                raise
            sleep(delay)
            delay = min(delay * 2, 0.2)

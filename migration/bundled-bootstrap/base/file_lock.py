"""Cross-process advisory lock and atomic replace for shared profile updates on POSIX and Windows.

The lock file persists; deleting it would allow two processes to lock different
files at the same path. Windows locks byte zero; POSIX retains whole-file flock.
"""
import contextlib
import errno
import os
import sys
import threading
import time

_held = threading.local()


@contextlib.contextmanager
def exclusive(path, blocking=True, wait=None):
    """`wait`: at most this many seconds, then TimeoutError and nothing is done. Without it a caller waits as long as it takes."""
    until = None if wait is None else time.monotonic() + wait
    with open(path, 'a+b') as guard:
        if sys.platform == 'win32':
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
                    if until is not None and time.monotonic() >= until:
                        raise TimeoutError(errno.ETIMEDOUT, 'somebody else still has the file') from error
                    time.sleep(0.05)
            try:
                yield
            finally:
                guard.seek(0)
                msvcrt.locking(guard.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            while True:
                try:
                    fcntl.flock(guard, fcntl.LOCK_EX | (0 if blocking and until is None else fcntl.LOCK_NB))
                    break
                except BlockingIOError as error:
                    if not blocking or until is None:
                        raise
                    if time.monotonic() >= until:
                        raise TimeoutError(errno.ETIMEDOUT, 'somebody else still has the file') from error
                    time.sleep(0.05)
            try:
                yield
            finally:
                fcntl.flock(guard, fcntl.LOCK_UN)


@contextlib.contextmanager
def mine(path, wait=None):
    """exclusive(), but a thread that has this file already comes in again instead of waiting for itself."""
    held = _held.__dict__.setdefault('paths', set())
    name = os.path.normcase(os.path.abspath(path))
    if name in held:
        yield
        return
    with exclusive(path, wait=wait):
        held.add(name)
        try:
            yield
        finally:
            held.discard(name)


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

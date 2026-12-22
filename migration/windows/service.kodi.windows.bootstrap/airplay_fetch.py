"""Gets a streamed video onto the disk over several connections at once, for the AirPlay remux (owner, 2026-12-15: "it needs to be soooo much faster").

Measured on build 152 with a 1.9 GB Better Call Saul episode: ffmpeg reading the link over one connection took 236 s (7.7 MB/s) before the TV could start, 216 s from the tap
to the picture on the TV. A debrid server limits each connection, not the whole line, so the same file is read here in 8 MB pieces by 8 connections and written in place; ffmpeg then
remuxes the local copy in seconds. Falls back (returns False) when the link does not answer ranges, is small, or fails: the remux then reads the link itself as before.
Never logs the address."""
import errno
import os
import shutil
import threading
import time
import urllib.request

WORKERS = 8
PIECE = 8 * 1024 * 1024
MINIMUM = 64 * 1024 * 1024      # a smaller file is quicker to read straight from the link
SAY_EVERY = 10.0
HALVE_EVERY = 4.0


def size_of(source, timeout=15):
    """-> (bytes, True) when the link answers a Range request and says how big the file is, else (0, False)."""
    try:
        request = urllib.request.Request(source, headers={'Range': 'bytes=0-0', 'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            span = answer.headers.get('Content-Range') or ''
            if getattr(answer, 'status', 200) == 206 and '/' in span:
                total = int(span.rsplit('/', 1)[1])
                return (total, True) if total > 0 else (0, False)
    except Exception:
        pass
    return 0, False


def eligible(source, local_ok=False):
    """A plain web link. Loopback (the app's own Drive and relay paths) is not one, unless a test says so."""
    low = str(source or '').lower()
    return low.startswith(('http://', 'https://')) and '|' not in low and (local_ok or ('127.0.0.1' not in low and 'localhost' not in low))


def fetch(source, dest, log=lambda text: None, cancelled=None, workers=WORKERS, piece=PIECE, minimum=MINIMUM, since=lambda: 0.0, local_ok=False):
    """Downloads the whole link to `dest`. True when the file is whole; False (and `dest` removed) on any failure, a cancel, or a link that cannot be read in pieces."""
    if not eligible(source, local_ok):
        return False
    total, ranged = size_of(source)
    if not ranged or total < minimum:
        return False
    try:
        free = shutil.disk_usage(os.path.dirname(os.path.abspath(dest)) or '.').free
    except OSError:
        free = None
    if free is not None and free < total + 512 * 1024 * 1024:      # owner 2026-12-15, build 154: a full disk (140 MB free) made every write fail, which read as "refused", and the copy crawled for minutes
        log('fetch: the disk has %d MB free, the copy needs %d MB: not enough room' % (free // 1048576, total // 1048576))
        return False
    cancelled = cancelled or threading.Event()
    pieces = (total + piece - 1) // piece
    state = {'next': 0, 'done': 0, 'bytes': 0, 'failed': False, 'allowed': max(1, min(workers, pieces)), 'refusals': 0, 'retry': [], 'halved': 0.0}
    lock = threading.Lock()
    began = time.monotonic()
    try:
        with open(dest, 'wb') as handle:
            handle.truncate(total)
    except OSError as error:
        log('fetch: no room or no access for the local copy (%s)' % type(error).__name__)
        return False

    def worker(number):
        try:
            handle = open(dest, 'r+b')
        except OSError:
            state['failed'] = True
            return
        with handle:
            while not state['failed'] and not cancelled.is_set():
                with lock:
                    if number >= state['allowed']:      # the link refused too many at once: this connection stands down
                        return
                    if state['retry']:
                        index = state['retry'].pop()
                    else:
                        index = state['next']
                        state['next'] += 1
                if index >= pieces:      # nothing new to take: wait in case another connection hands a piece back
                    with lock:
                        finished = state['done'] >= pieces
                    if finished:
                        return
                    time.sleep(0.2)
                    continue
                start, end = index * piece, min(total, (index + 1) * piece) - 1
                got = 0
                try:
                    request = urllib.request.Request(source, headers={'Range': 'bytes=%d-%d' % (start, end), 'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(request, timeout=30) as answer:
                        if getattr(answer, 'status', 200) != 206:
                            raise OSError('not a partial answer')
                        at = start
                        while at <= end:
                            block = answer.read(min(1 << 20, end - at + 1))
                            if not block:
                                raise OSError('short read')
                            handle.seek(at)
                            handle.write(block)
                            at += len(block)
                            got += len(block)
                            with lock:
                                state['bytes'] += len(block)
                    with lock:
                        state['done'] += 1
                except Exception as error:   # noqa: BLE001
                    if getattr(error, 'errno', None) == errno.ENOSPC:      # the disk filled up while writing: not the link's fault, no point asking for fewer connections
                        with lock:
                            if not state['failed']:
                                log('fetch: the disk is full')
                            state['failed'] = True
                        return
                    with lock:
                        state['bytes'] -= got
                        state['retry'].append(index)
                        state['refusals'] += 1
                        code = getattr(error, 'code', None)
                        stamp = time.monotonic()
                        if state['allowed'] > 1 and stamp - state['halved'] > HALVE_EVERY:      # a refusal (429, 403, 5xx, a closed connection): half the connections, and the piece goes back. Once per few seconds: the link refuses the connections over its limit all at once, and halving for each of them took 8 down to 1 although it allowed 3 or 4 (build 154: 4 to 5 MB/s on one connection)
                            state['halved'] = stamp
                            state['allowed'] = max(1, state['allowed'] // 2)
                            log('fetch: refused (%s), down to %d connection(s)' % (code or type(error).__name__, state['allowed']))
                        elif state['allowed'] == 1 and state['refusals'] > 6 + 2 * pieces // 100:      # one connection and still failing: give up, ffmpeg reads the link itself
                            state['failed'] = True
                            return
                    time.sleep(1.0)

    threads = [threading.Thread(target=worker, args=(n,), daemon=True) for n in range(max(1, min(workers, pieces)))]
    for thread in threads:
        thread.start()
    last = began
    while any(thread.is_alive() for thread in threads):
        time.sleep(0.25)
        now = time.monotonic()
        if now - last >= SAY_EVERY:
            last = now
            log('timeline +%.1f s: fetch: %d of %d MB, %.1f MB/s so far' % (since(), state['bytes'] // 1048576, total // 1048576, state['bytes'] / 1048576 / max(0.1, now - began)))
    ok = state['done'] == pieces and not state['failed'] and not cancelled.is_set()
    took = time.monotonic() - began
    if ok:
        log('timeline +%.1f s: fetch: whole, %d MB in %.1f s (%.1f MB/s, %d connections to start, %d at the end, %d refusals)' % (since(), total // 1048576, took, total / 1048576 / max(0.1, took), len(threads), state['allowed'], state['refusals']))
        return True
    log('fetch: %s after %.1f s' % ('cancelled' if cancelled.is_set() else 'failed', took))
    try:
        os.remove(dest)
    except OSError:
        pass
    return False

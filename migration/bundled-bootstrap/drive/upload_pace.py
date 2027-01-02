"""Paces Google Drive uploads so they do not fill the router's queue (owner, 2026-11-30, build 854 log 031a5658: 3-8 MB/s for twelve minutes, then 0.1-0.5 MB/s with pieces cut to 1 MB; his
speed test: 43.6 Mbps up but 1172 ms of delay under upload load).

A line that is kept full for seconds at a time lets the router queue a second or more of data; one connection then moves only about window / delay, and the app's own answer to slow
pieces (shrinking them) adds a round trip per piece. Here a piece is sent as short bursts of SUB bytes with a rest after each, so the line is busy DUTY of the time and the queue stays
empty. It wraps the HTTP sender (driveupload.sender), so every upload piece goes through it: a piece asking to send bytes a-b is cut into consecutive requests of Content-Range
bytes a-(a+SUB-1), ... and the last answer is returned, exactly what one request would have returned. Anything that is not a Drive resumable PUT is passed on untouched.

Not paced: a line slower than FLOOR (nothing to protect), and the AllDebrid copies (the native copier sends its own pieces).
"""
import re
import time

MB = 1048576
SUB = 4 * MB          # one burst
DUTY = 0.75           # share of the time the line is busy
FLOOR = 1.0 * MB      # bytes/s: slower than this is not paced
FAST = 12.0 * MB      # bytes/s (about 100 Mbit/s): a burst this quick is not followed by a rest (owner, 407/262 Mbit/s line: no cap of ours on a fast line); a collapse afterwards still drains
DRAIN = 5.0           # extra rest when a burst ran at under a quarter of the best recent one (the queue is full)
REST_MAX = 4.0
RANGE = re.compile(r'^bytes (\d+)-(\d+)/(\d+|\*)$')
PERSISTED = re.compile(r'bytes=0-(\d+)')


class Pace(object):
    def __init__(self):
        self.best = 0.0

    def rest_for(self, size, elapsed):
        """Seconds to rest after a burst of `size` bytes that took `elapsed` seconds."""
        if elapsed <= 0:
            return 0.0
        rate = size / elapsed
        self.best = max(rate, self.best * 0.98)
        if rate < FLOOR:
            return 0.0
        rest = 0.0 if rate >= FAST else min(REST_MAX, elapsed * (1.0 / DUTY - 1.0))
        if elapsed >= 3 and rate < 0.25 * self.best:
            rest += DRAIN
        return rest


def persisted_end(headers):
    """The last byte Drive says it holds (a 308's Range header), or -1."""
    for key, value in (headers or {}).items():
        if str(key).lower() == 'range':
            found = PERSISTED.search(str(value))
            return int(found.group(1)) if found else -1
    return -1


def paced(send, pace=None, clock=time.monotonic, sleep=time.sleep):
    pace = pace or Pace()

    def wrapper(method, url, body, headers):
        match = RANGE.match((headers or {}).get('Content-Range', '')) if method == 'PUT' and body and len(body) > SUB else None
        if not match:
            return send(method, url, body, headers)
        first, total, size, at, result = int(match.group(1)), match.group(3), len(body), 0, None
        while at < size:
            part = body[at:at + SUB]
            sub = dict(headers)
            sub['Content-Range'] = 'bytes %d-%d/%s' % (first + at, first + at + len(part) - 1, total)
            if 'Content-Length' in sub:
                sub['Content-Length'] = str(len(part))
            began = clock()
            result = send(method, url, part, sub)
            took = clock() - began
            at += len(part)
            if result[0] != 308 or at >= size:
                return result    # done, failed, or the last burst: the caller sees what one request would have said
            if persisted_end(result[1]) != first + at - 1:
                return result    # Drive kept fewer bytes than were sent: the caller works out where to go on, as before
            wait = pace.rest_for(len(part), took)
            if wait > 0:
                sleep(wait)
        return result
    return wrapper

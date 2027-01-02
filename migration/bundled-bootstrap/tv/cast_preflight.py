"""Is the movie's link fast enough to cast? (owner, 2026-12-05, iPhone 16 log d4a26dc8: a 20 GB 4K film arrived at 0.3-1 MB/s, so the TV played 30 seconds and failed.)

Casting converts on the phone in 6-second pieces, so the link has to deliver each piece in under 6 seconds: its speed has to be about the film's own bitrate (file size over
running time). A short ranged read before the TV is asked measures the link; if it is clearly too slow the person is told at once, with a smaller version suggested, instead of
after 30 seconds of failing. Free of Kodi: `fetch` is passed in.
"""
import time

WANT = 3 * 1048576        # bytes read to measure
BUDGET = 4.0              # seconds the read may take
MARGIN = 1.5              # a link slower than this many times the needed speed is too slow: the cast reads video and audio together over the one link,
                          # and owner logs a75121c1/c16d6969/f2c222da (debrid, 1.1-1.5 MB/s for a 1.3 MB/s film) took 36-95 s to start or never did
MIN_NEED = 1048576        # a film needing under 1 MB/s (about 8 Mbps) is never measured: small files and 1080p copes
MIN_BYTES = 262144        # fewer bytes than this in the budget is a stalled link, not a measurement


def fetch(url, timeout=BUDGET, want=WANT, clock=time.monotonic, at=0):
    """(bytes read, seconds, total size of the file or 0). Ranged read of `want` bytes at byte `at` (0: the start); never raises (a failure is 0 bytes)."""
    import urllib.request
    began = clock()
    got, total = 0, 0
    try:
        request = urllib.request.Request(url.split('|', 1)[0], headers={'Range': 'bytes=%d-%d' % (at, at + want - 1), 'User-Agent': 'Kodi'})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            span = response.headers.get('Content-Range') or ''
            if '/' in span:
                tail = span.rsplit('/', 1)[1]
                total = int(tail) if tail.isdigit() else 0
            elif response.status == 200:
                total = int(response.headers.get('Content-Length') or 0)
            while got < want and clock() - began < timeout:
                block = response.read(min(65536, want - got))
                if not block:
                    break
                got += len(block)
    except Exception:
        pass
    return got, max(clock() - began, 0.001), total


def check(url, duration, probe=fetch, position=0, note=None):
    """None when it need not (or cannot) be judged, else {'rate','need','slow'} in bytes per second.
    ISSUE-773 (owner log a048629b, an AllDebrid film resumed at 27:26): the check left no line at all, and it read the file's start, which Kodi had already cached. It now
    reads where the film will be played from (`position` seconds in; the start when 0) and says through `note(text)` why it could not judge."""
    say = note or (lambda text: None)
    try:
        duration = float(duration)
    except (TypeError, ValueError):
        say('link check: not judged (no running time)')
        return None
    if duration <= 60 or not url:
        say('link check: not judged (running time %.0f s)' % duration)
        return None
    try:
        position = max(0.0, min(float(position or 0), duration))
    except (TypeError, ValueError):
        position = 0.0
    got, seconds, total = probe(url)
    if position > 30 and total:
        at = int(total * position / duration) // 65536 * 65536
        got, seconds, total = probe(url, at=min(at, max(0, total - WANT)))
    if not total:
        say('link check: not judged (the link did not say how big the file is; read %d bytes in %.1f s)' % (got, seconds))
        return None
    need = total / duration
    if need < MIN_NEED and got < WANT // 2:   # a small film is judged by a real measurement only: a server that is slow to begin is not a slow link
        say('link check: not judged (the film needs only %.1f MB/s and %d bytes came)' % (need / 1048576, got))
        return None
    rate = got / seconds
    return {'rate': rate, 'need': need, 'slow': got < MIN_BYTES or rate < need * MARGIN}


def words(result):
    """One plain sentence for the card: what the link gives, what the film needs."""
    return ('Reading this movie is too slow to cast: the link gives %s and it needs about %.1f MB/s. A smaller version (1080p or 720p) usually works.'
            % ('about %.1f MB/s' % (result['rate'] / 1048576) if result['rate'] >= 52429 else 'less than 0.1 MB/s', result['need'] / 1048576))

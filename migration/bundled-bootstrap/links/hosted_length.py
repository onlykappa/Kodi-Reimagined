"""Is this hosted file as long as the film or episode asked for? (Sir, build 1384: a 64 minute "Behind the Scenes" was played for a film of 166 minutes.)
The file's own header gives its length (the cache holds it already: no request to its server), TMDb the length it should have. Anything unknown says nothing: a good file is
never refused for it. Python 3.8, no Kodi imports."""
import re
import struct
import threading

SHORT, LONG = {'movie': 0.6, 'episode': 0.5}, 2.5      # a shorter cut or credits left off is fine; half a film or two and a half of it is another file
LEAST = 600                                            # seconds: a short film's listed length says too little
HEAD = 16384                                           # bytes at a file's front in which its own title and length stand
READING = 1.0                                          # seconds: the longest the rest of them is waited for
WAIT = 2.0                                             # the longest a play waits for TMDb here


def of_file(head, tail=b''):
    """Seconds, from the first (and last) bytes of a Matroska / WebM or MP4 file; 0 when they do not say."""
    try:
        return _matroska(head) if head[:4] == b'\x1a\x45\xdf\xa3' else _mp4(head) or _mp4(tail)
    except Exception:      # noqa: BLE001 - a header that cannot be read is an unknown length
        return 0


def _infos(head):
    """The children of each place that may be the file's Info. Its name also stands in the table of contents before it (nearly every real file has one): the first place alone
    said "unknown" for all of those."""
    import link_warm as w
    at = head.find(b'\x15\x49\xa9\x66')
    while at >= 0:
        size = w._vint(head, at + 4)
        if size:
            start = at + 4 + size[1]
            yield w._children(head, start, min(start + size[0], len(head)))
        at = head.find(b'\x15\x49\xa9\x66', at + 1)


def _matroska(head):
    return next((seconds for seconds in map(lambda info: _seconds(head, info), _infos(head)) if seconds), 0)


def title(head):
    """What a Matroska file calls itself, or ''."""
    try:
        for info in _infos(head) if head[:4] == b'\x1a\x45\xdf\xa3' else ():
            for ident, a, b in info:
                if ident == 0x7BA9:
                    return head[a:b].rstrip(b'\0').decode('utf-8', 'replace')
    except Exception:      # noqa: BLE001
        pass
    return ''


def head_of(response, began=b''):
    """The front of a video that is being read, at most HEAD bytes: nothing more is asked of its server, and a slow one is not waited for."""
    import time
    data, end = began, time.monotonic() + READING
    try:
        while (data[:4] == b'\x1a\x45\xdf\xa3' or data[4:8] == b'ftyp' or len(data) < 8) and len(data) < HEAD and time.monotonic() < end:
            more = response.read1(HEAD - len(data))
            if not more:
                break
            data += more
    except Exception:      # noqa: BLE001 - what is there counts
        pass
    return data


def another(head, request, known=None):
    """Why this file is not the title asked for, by what its own front says ('too short', 'bonus'), or ''. (Laptop, 2026-12-31: the bonus disc of a film, 50 minutes, was the best
    fit for a film of 169: only the file itself said so.) A file as long as the title is the title, whatever it calls itself."""
    if not head or not request:
        return ''
    try:
        import stremio_filters
        real, name = of_file(head), title(head)
        label = stremio_filters.label_reason({'name': name}, request) if name else ''
        if not real:
            return label
        known = known or Known(request)
        expected = known.seconds()
        off = wrong(real, expected, known.kind)
        return 'too ' + off if off else label if not expected or expected < LEAST else ''
    except Exception:      # noqa: BLE001 - a good file is never refused for a look that failed
        return ''


def index_at(head, size):
    """Where the index of an MP4 begins when it stands behind the picture data, by the file's first bytes; 0: at the front, not an MP4, or not known."""
    place = 0
    while head[4:8] == b'ftyp' and place + 16 <= len(head):
        length, kind = struct.unpack('>I4s', head[place:place + 8])
        if length == 1:
            length = struct.unpack('>Q', head[place + 8:place + 16])[0]
        if kind == b'mdat':
            return place + length if length > 16 and place + length < size else 0
        if kind == b'moov' or length < 8:
            return 0
        place += length
    return 0


def index_to(head, size):
    """Where the index of an MP4 ends when it stands in front of the picture data, by the file's first bytes; 0: at the end, not an MP4, or not known."""
    place = 0
    while head[4:8] == b'ftyp' and place + 16 <= len(head):
        length, kind = struct.unpack('>I4s', head[place:place + 8])
        if kind == b'moov':
            return place + length if length > 16 and place + length < size else 0
        if kind == b'mdat' or length < 8:
            return 0
        place += length
    return 0


def index_of(head, size):
    """What film_index.py needs to know of a checked file: {'index_at': place}, {'index_to': place} or {}."""
    at = index_at(head, size)
    to = 0 if at else index_to(head, size)
    return {'index_at': at} if at else {'index_to': to} if to else {}


def _seconds(head, info):
    import link_warm as w
    scale, length = 1000000, 0
    for ident, a, b in info:
        if ident == 0x2AD7B1:
            scale = w._uint(head, a, b) or scale
        elif ident == 0x4489 and b - a in (4, 8):
            length = struct.unpack('>f' if b - a == 4 else '>d', head[a:b])[0]
    return _sane(length * scale / 1e9)


def _mp4(data):
    at = data.find(b'mvhd')
    if at < 0:
        return 0
    if data[at + 4]:      # version 1: 64-bit times
        scale, length = struct.unpack('>IQ', data[at + 24:at + 36])
    else:
        scale, length = struct.unpack('>II', data[at + 16:at + 24])
    return _sane(length / float(scale)) if scale else 0


def _sane(seconds):
    return seconds if 1 <= seconds < 100 * 3600 else 0


def wrong(found, known, kind='movie'):
    """'short' / 'long' when the file cannot be the title; '' when it can be, or when either length is unknown."""
    if not found or not known or known < LEAST:
        return ''
    return 'short' if found < known * SHORT.get(kind, 0.5) else 'long' if found > known * LONG else ''


def _ask(request):
    import source_match
    tmdb = str(request.get('tmdb') or '')
    if not re.fullmatch(r'\d{1,9}', tmdb):
        return 0
    if (request.get('media_type') or 'movie') == 'movie':
        path = '/movie/%s' % tmdb
    else:
        path = '/tv/%s/season/%d/episode/%d' % (tmdb, int(request['season']), int(request['episode']))
    return int((source_match.tmdb_get(path, {}, source_match.tmdb_key()) or {}).get('runtime') or 0) * 60


class Known(object):
    """The length the title should have, asked for in the background while the file is still being looked for."""
    def __init__(self, request, ask=_ask):
        self.kind = 'movie' if (request.get('media_type') or 'movie') == 'movie' else 'episode'
        self.value, self.done = 0, threading.Event()

        def run():
            try:
                self.value = int(ask(request) or 0)
            except Exception:      # noqa: BLE001
                pass
            self.done.set()
        threading.Thread(target=run, daemon=True).start()

    def seconds(self, wait=WAIT):
        self.done.wait(wait)
        return self.value

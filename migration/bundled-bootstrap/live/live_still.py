"""A picture of what a live channel is showing, without playing it. Kodi's own image://video@ thumbnail does not open http streams (rig, 2026-12-08: it sends a HEAD request and
stops), so the page downloads one short piece of the stream to a file in the profile and Kodi makes the thumbnail from that LOCAL file. No extra program is added.
Data per picture: the first MAX_BYTES of one HLS segment of the lowest-quality variant. Only for the channels on screen, a few at a time, kept LIFE seconds."""
import hashlib
import os
import re
import time
from urllib.parse import quote, urljoin

MAX_BYTES = 700000       # the start of one segment: its first keyframe is inside it, and Kodi decodes a cut-off piece
LIFE = 600
KEEP_FILES = 60
TIMEOUT = 8


def path_for(profile, stream):
    return os.path.join(profile, 'live_stills', hashlib.sha1(stream.encode('utf-8')).hexdigest()[:16] + '.ts')


def cached(profile, stream, now=None):
    """The saved piece for this stream when it is younger than LIFE, else ''."""
    now = time.time() if now is None else now
    p = path_for(profile, stream)
    try:
        return p if now - os.path.getmtime(p) < LIFE and os.path.getsize(p) > 0 else ''
    except OSError:
        return ''


def art_url(path):
    return 'image://video@%s/' % quote(path, safe='')


def _read(opener, url, limit, rng=False):
    headers = {'User-Agent': 'Kodi-iOS'}
    if rng:
        headers['Range'] = 'bytes=0-%d' % (limit - 1)
    with opener(url, headers, TIMEOUT) as r:
        return r.read(limit)


def pick_segment(text, base):
    """From a playlist: the address of the media to download. A master playlist gives its lowest-bandwidth variant (to fetch next, flag 'playlist'); a media playlist gives
    its second-to-last segment (the last may still be being written). Returns (url, kind) or ('', '')."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    variants, last = [], None
    for l in lines:
        if l.startswith('#EXT-X-STREAM-INF'):
            m = re.search(r'BANDWIDTH=(\d+)', l)
            last = int(m.group(1)) if m else 10 ** 12
        elif not l.startswith('#'):
            if last is not None:
                variants.append((last, l))
                last = None
    if variants:
        return urljoin(base, min(variants)[1]), 'playlist'
    segs = [l for l in lines if not l.startswith('#')]
    if not segs:
        return '', ''
    return urljoin(base, segs[-2] if len(segs) > 1 else segs[-1]), 'segment'


def fetch(profile, stream, opener, now=None):
    """Download one piece of the stream into the profile; returns its path or '' (never raises: a channel that cannot be read just keeps its logo)."""
    now = time.time() if now is None else now
    if cached(profile, stream, now):
        return path_for(profile, stream)
    try:
        url, kind = stream, ''
        if '.m3u8' in stream.lower().split('?')[0]:
            for _ in range(3):
                url, kind = pick_segment(_read(opener, url, 400000).decode('utf-8', 'replace'), url)
                if kind != 'playlist':
                    break
            if kind != 'segment':
                return ''
            data = _read(opener, url, MAX_BYTES, rng=True)
        else:
            data = _read(opener, url, MAX_BYTES, rng=True)
        if len(data) < 20000:
            return ''
        dest = path_for(profile, stream)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + '.part'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, dest)
        prune(profile)
        return dest
    except Exception:
        return ''


def prune(profile):
    folder = os.path.join(profile, 'live_stills')
    try:
        files = sorted((os.path.getmtime(os.path.join(folder, n)), n) for n in os.listdir(folder))
    except OSError:
        return
    for _t, name in files[:-KEEP_FILES]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass

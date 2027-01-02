"""Stream health (DEC-104): what the app has learned about each stream address, kept in live_tv.json under `health` ({address hash: [last ok, fails in a row, last fail]}).
It orders the sources of one channel (the best first, a dead one last until it is retried a day later) and it is how "automatic fallback" remembers. No Kodi imports.
Two ways in: a real play (ok / failed within the wait), and `probe()`, a light check that a playlist address answers with a playlist that has a picture to play; a probe
never counts as proof that sound and picture work (scripts/verify_stream.py does that, off the phone)."""
import hashlib
import re
import time

import live_tv as lt

RETRY_AFTER = 24 * 3600         # a dead address is tried again after a day
PROBE_FRESH = 30 * 60           # an address is probed at most this often


def key(url):
    return hashlib.sha1(str(url).encode('utf-8')).hexdigest()[:12]


def state(health, url, now=None):
    """0 = fine or unknown, 1 = failed recently, 2 = dead (failed DEAD_AFTER times in a row, less than a day ago)."""
    now = time.time() if now is None else now
    rec = (health or {}).get(key(url))
    if not rec:
        return 0
    ok, fails, last = float(rec[0]), int(rec[1]), float(rec[2])
    if fails >= lt.DEAD_AFTER and now - last < RETRY_AFTER:
        return 2
    return 1 if fails and last > ok and now - last < 600 else 0


def record(profile, url, ok, now=None):
    now = time.time() if now is None else now
    with lt.change(profile) as data:
        health = data.setdefault('health', {})
        rec = health.get(key(url), [0, 0, 0])
        health[key(url)] = [now, 0, rec[2]] if ok else [rec[0], int(rec[1]) + 1, now]
        if len(health) > 4000:                                     # never grow without bound: drop the oldest
            for k in sorted(health, key=lambda k: max(health[k][0], health[k][2]))[:500]:
                health.pop(k, None)


def probe(url, request, now=None, seen=None):
    """True when `url` answers with an HLS playlist that has a variant or a segment (follows a master playlist once). A direct media address (not .m3u8) counts as unknown (None)."""
    if '.m3u8' not in url.lower().split('?')[0] and 'm3u8' not in url.lower():
        return None
    try:
        text = request(url)[:600000].decode('utf-8', 'replace')
        if not text.lstrip().startswith('#EXTM3U'):
            return False
        if '#EXT-X-STREAM-INF' in text:
            sub = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith('#')]
            if not sub:
                return False
            from urllib.parse import urljoin
            text = request(urljoin(url, sub[0]))[:600000].decode('utf-8', 'replace')
        return bool(re.search(r'#EXTINF', text))
    except Exception:
        return False

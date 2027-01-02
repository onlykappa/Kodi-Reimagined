"""Pick which sports sources to look at first, then rank them by what the look found (owner, 2026-12-05).

Two steps, free of Kodi so they are tested here:
  1. guess(): a cheap score from what the scraper already knows without opening the stream: how many people are watching it right
     now, whether it says HD, the language, and this phone's own record (sports_stream_health). It only sets the order of checking.
  2. sports_source_check (already there) reads each playlist's picture size and bitrate and times the first seconds. Then rank(): measured
     result first (Ready > Slow > Not checked > Failed); inside a state the picture, then bitrate, then speed, then the guess.
"""
import math
import re

import sports_source_check as check

READY, SLOW, UNCHECKED, FAILED = 'ready', 'slow', 'unchecked', 'failed'
STATE_ORDER = {READY: 0, SLOW: 1, UNCHECKED: 2, FAILED: 3}
STATE_OF = {check.WORKING: READY, check.SLOW: SLOW, check.UNTESTED: UNCHECKED, check.DEAD: FAILED}
LANGS_PREFERRED = ('english', 'en')
_VIEWERS = re.compile(r'(\d[\d,\.]*)\s*(k?)\s*viewers?', re.I)
_HEIGHT = re.compile(r'(\d{3,4})\s*p\b', re.I)


def viewers(source):
    """People watching right now, when the provider says so ('Stream 1 [English, HD, 1,234 viewers]'); 0 when it does not."""
    name = str((source or {}).get('name') or '')
    m = _VIEWERS.search(name)
    if not m:
        return int(source.get('viewers') or 0) if isinstance(source, dict) and str(source.get('viewers') or '').isdigit() else 0
    n = float(m.group(1).replace(',', ''))
    return int(n * 1000) if m.group(2) else int(n)


def claimed_height(source):
    """Picture height the provider claims (480/720/1080); 'HD' alone counts as 720, 'SD' as 480; 0 when unsaid."""
    name = str((source or {}).get('name') or '')
    m = _HEIGHT.search(name)
    if m:
        return int(m.group(1))
    low = name.lower()
    if 'hd' in low.replace('hdr', ''):
        return 720
    return 480 if 'sd' in low else 0


def tier(height):
    """1080p and above 3, 720p 2, 480p 1, below or unknown 0: streams in one tier compare by how many are watching."""
    return 3 if height >= 1000 else 2 if height >= 700 else 1 if height >= 450 else 0


def guess(source, record=None):
    """Higher means look at it sooner. Viewers count most (a stream nobody watches is usually dead), then the claimed picture, then this phone's record."""
    people = viewers(source)
    score = math.log10(people + 1) * 10          # 1 viewer 3, 100 viewers 20, 10,000 viewers 40
    score += claimed_height(source) / 100        # 720p adds 7
    name = str((source or {}).get('name') or '').lower()
    if any(w in name for w in LANGS_PREFERRED):
        score += 3
    record = record or {}
    worked, failed = int(record.get('ok') or 0), int(record.get('fail') or 0)
    if worked + failed:
        score += 20 * (worked - failed) / (worked + failed + 2)   # a long good record beats a single lucky play
    return round(score, 3)


def order_for_check(sources, records=None):
    """The sources, most promising first. Stable: ties keep the order the scraper gave."""
    records = records or {}
    ranked = sorted(enumerate(sources), key=lambda p: (-guess(p[1], records.get(p[1].get('id'))), p[0]))
    return [s for _, s in ranked]


def rank(sources, results, records=None):
    """Final order from what sports_source_check measured. results: {source key: {'state': working|slow|dead|untested, 'height', 'kbps', 'ratio'}}; a source
    with no result is Not checked. Working > Slow > Not checked > Failed; inside a state: the picture tier, then the people watching, then the exact picture, bitrate, speed and the guess.
    Returns (ordered sources, keys that moved up from where they were)."""
    records = records or {}

    def key(pair):
        i, s = pair
        r = results.get(check.source_key(s)) or {}
        state = STATE_OF.get(r.get('state'), UNCHECKED)
        height = int(r.get('height') or 0) or claimed_height(s)
        # Owner, 2026-12-05: the people watching rank a stream too ("that could be how sources are ranked"). Order: how it checked, then the picture tier (1080, 720, 480, below),
        # then how many are watching, then the exact height, the measured speed and the first-seconds ratio, then the earlier guess.
        return (STATE_ORDER[state], -tier(height), -viewers(s), -height, -int(r.get('kbps') or 0), -float(r.get('ratio') or 0), -guess(s, records.get(s.get('id'))), i)

    ordered = [s for _, s in sorted(enumerate(sources), key=key)]
    before = {check.source_key(s): i for i, s in enumerate(sources)}
    moved = {check.source_key(s) for i, s in enumerate(ordered) if before[check.source_key(s)] > i}
    return ordered, moved

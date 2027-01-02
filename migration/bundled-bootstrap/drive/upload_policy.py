"""When the phone-to-Drive upload may run (owner, 2026-12-07, log ee23c441: a Drive upload ran through two stream openings on cellular, 0.1 MB/s, and the cache could not fetch its first block).

Uploads wait (a resumable piece is kept) while
- the phone is on cellular (the owner's "Resume now" in Library status overrides it),
- a stream is being chosen or opened (the choice sheet's title hint, the play's opening mark) or a video is playing or buffering.
Plain Python; the service reads the properties and the link and passes them in.
"""
import json
import time

HINT_FRESH = 60.0      # the choice sheet sets KodiIOS.TitleHint when it opens; a tap on a source follows within this
OPENING_LIMIT = 120.0  # slowdown.OPENING_LIMIT


def _age(raw, now):
    try:
        t = float((json.loads(raw) or {}).get('t') or 0) if raw else 0.0
    except (ValueError, TypeError, AttributeError):
        return None
    return now - t if t else None


def _hint_age(raw, now):
    try:
        t = float((json.loads(raw) or {}).get('time') or 0) if raw else 0.0
    except (ValueError, TypeError, AttributeError):
        return None
    return now - t if t else None


def wait_reason(link, play_reason='', open_raw='', hint_raw='', forced=0.0, now=None):
    """'' when an upload may go on, else 'cellular', 'playing' or 'opening'."""
    now = time.time() if now is None else now
    if play_reason in ('video', 'buffering'):
        return 'playing'
    age = _age(open_raw, now)
    if age is not None and 0 <= age < OPENING_LIMIT:
        return 'opening'
    hint = _hint_age(hint_raw, now)
    if hint is not None and 0 <= hint < HINT_FRESH:
        return 'opening'
    if link == 'cellular' and not (forced and now < forced):
        return 'cellular'
    return ''


WORDS = {'cellular': 'Drive uploads wait for Wi-Fi (cellular)', 'playing': 'Drive uploads wait while a video plays', 'opening': 'Drive uploads wait while a stream opens'}

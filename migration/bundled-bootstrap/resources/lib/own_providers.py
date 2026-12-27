"""The data behind Settings > Providers: which of our own scrapers (own_sources.EXTRACTORS) exist, whether each is on, and what the last manual check of each
really found. Nothing here is sample data:

* the list is read from own_sources.EXTRACTORS, so a scraper added there appears here and one removed disappears;
* "off" is stored here and own_sources.find() leaves an off scraper alone (so the switch changes what a search asks);
* a check runs the scraper's own events() and streams() through the phone's fetch and stores what came back (counts, time, the site's HTTP answer);
* a scraper never checked says "Not checked", with no numbers.

A check is manual only (owner, 2026-12-05): nothing here runs on its own. Pure Python; the page is providers_page.py."""
from file_lock import replace as atomic_replace
import json
import os
import re
import time
from reimagined_words import t

FILE = 'own-providers.json'
LIVE_BACK = 4 * 3600      # a game that started within this many seconds ago is "on now" for a check
LIVE_SOON = 15 * 60       # or starts within this many (the same window the search itself uses)
TRY = 2                   # games a check resolves streams for, at most
BLOCKED = (401, 403, 429)

# The site each scraper reads. Names the owner would recognise; never shown with the word "scraper".
NAMES = {
    'a': 'StreamsCenter', 'b': 'Streamed', 'c': 'FawaNews', 'd': 'TopSurge', 'e': 'StreamsEast', 'g': 'StreamEast', 'h': 'OnDemand',
    'i': 'StreamEast (ga)', 'j': 'Kingdome', 'k': 'StreamFree', 'l': 'LiveTV', 'm': 'CdnLive', 'n': 'CrackStreams', 'o': 'RockyLive',
    'p': 'SportsBite', 'q': 'ReedStreams', 'r': 'StreamEast feed',
}
IDLE = 'idle'


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


def load(profile):
    try:
        with open(path(profile), encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def save(profile, data):
    target = path(profile)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = target + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    atomic_replace(tmp, target)


def profile_dir():
    """The Kodi profile folder on the phone; '' off the phone."""
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile')
    except Exception:
        return ''


def off_keys(profile=None):
    """Keys the owner turned off. Read by own_sources.find() on every search; any problem reading means none are off."""
    profile = profile_dir() if profile is None else profile
    if not profile:
        return set()
    try:
        return {k for k, v in load(profile).items() if v.get('off')}
    except Exception:
        return set()


def set_off(profile, key, off):
    data = load(profile)
    data.setdefault(key, {})['off'] = bool(off)
    save(profile, data)


def name_of(extractor):
    return NAMES.get(extractor.key) or type(extractor).__name__


def reason_of(error):
    """Plain words for why a request failed. The site's own reply (the HTTP number) is the only code shown."""
    code = getattr(error, 'code', None)
    if code in BLOCKED:
        return t('The site refused this phone (HTTP %d).') % code, code
    if isinstance(code, int):
        return t('The site answered with an error (HTTP %d).') % code, code
    kind = type(error).__name__
    if kind in ('timeout', 'TimeoutError') or 'timed out' in str(error).lower():
        return t('The site did not answer in time.'), 0
    if kind in ('URLError', 'ConnectionError', 'gaierror', 'SSLError'):
        return t('Kodi could not reach the site.'), 0
    if kind in ('JSONDecodeError', 'ValueError', 'KeyError', 'IndexError', 'AttributeError', 'TypeError'):
        return t('The site answered, but not in a form Kodi can read. It may have changed.'), 0
    return t('The check failed (%s).') % kind, 0


def is_on(event, now):
    start = event.get('start')
    return start is not None and -LIVE_SOON <= now - start <= LIVE_BACK


def leagues_of(events):
    seen = []
    for event in events:
        league = re.sub(r'\s+', ' ', str(event.get('league') or '')).strip()
        if league and league not in seen:
            seen.append(league)
    return seen[:8]


def check(extractor, fetch, now=None, clock=time.monotonic):
    """One manual check of one scraper. Returns the record to store; never raises.
    state: 'working' (a playlist that really answered was found for a game on now), 'listing' (the listing answered but no game was on now, so nothing could be tried),
    'broken' (games were on and none gave a playlist), 'blocked' (the site refused the phone), 'failed' (anything else)."""
    now = time.time() if now is None else now
    started = clock()
    record = {'at': int(now), 'state': 'failed', 'listed': 0, 'on': 0, 'tried': 0, 'playable': 0, 'first': 0.0, 'leagues': [], 'reason': '', 'http': 0}
    try:
        events = extractor.events(fetch)
    except Exception as error:
        record['reason'], record['http'] = reason_of(error)
        record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
        return record
    events = [e for e in events or [] if isinstance(e, dict)]
    live = [e for e in events if is_on(e, now)]
    undated = [e for e in events if e.get('start') is None]
    record.update(listed=len(events), on=len(live), leagues=leagues_of(events), dated=len(undated) < len(events))
    if not live and undated:        # a listing that gives no start times (so "on now" cannot be known): try its first games, and say so on the page
        live = undated
    if not live:
        record['state'] = 'listing'
        record['reason'] = t('No game was on right now, so no stream could be tried.') if events else t('The site listed no games.')
        return record
    last_error = None
    for event in live[:TRY]:
        record['tried'] += 1
        began = clock()
        try:
            streams = extractor.streams(event, fetch)
        except Exception as error:
            last_error = error
            continue
        if streams:
            record['playable'] += 1
            if not record['first']:
                record['first'] = round(clock() - began, 1)
    if record['playable']:
        record['state'] = 'working'
    else:
        record['state'] = 'broken'
        if last_error is not None:
            record['reason'], record['http'] = reason_of(last_error)
            if record['http'] in BLOCKED:
                record['state'] = 'blocked'
        else:
            record['reason'] = t('Games were on, but no stream could be opened for them.')
    return record


def rows(extractors, profile, now=None):
    """What the page lists: one dict per scraper, in the order of own_sources.EXTRACTORS. `state` is working / listing / broken / blocked / failed / unchecked / off."""
    stored = load(profile)
    out = []
    for extractor in extractors:
        record = dict(stored.get(extractor.key) or {})
        off = bool(record.get('off'))
        state = IDLE if not record.get('at') else record.get('state', 'failed')
        if state == IDLE:
            state = 'unchecked'
        out.append({'key': extractor.key, 'name': name_of(extractor), 'off': off, 'state': 'off' if off else state, 'check': state, 'record': record})
    return out


def totals(listed):
    """The four numbers at the top of the page, counted from the rows: all, working, need a look, not checked. Off ones are counted in `off`, nowhere else."""
    on = [r for r in listed if not r['off']]
    return {
        'all': len(listed),
        'working': sum(1 for r in on if r['state'] == 'working'),
        'listing': sum(1 for r in on if r['state'] == 'listing'),     # the listing answered but nothing was on, so nothing was tried: not counted as working
        'attention': sum(1 for r in on if r['state'] in ('broken', 'blocked', 'failed')),
        'unchecked': sum(1 for r in on if r['state'] == 'unchecked'),
        'off': len(listed) - len(on),
    }

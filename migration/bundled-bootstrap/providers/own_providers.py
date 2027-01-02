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
SURE_FROM, SURE_TO = 5 * 60, 2.5 * 3600
LIMIT = 45                # seconds: no further game is started once one check has taken this long
TRY = 3                   # games a check tries, at most: it stops at the first that gives a stream (the same rule for every provider, Sir 2026-12-27)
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


def surely_on(event, now):
    """Begun and not over yet: only then does "no stream" say something about the site. A page opens its player some minutes after the start, and a game is over long before LIVE_BACK."""
    if event.get('live_only') or event.get('live'):
        return True
    start = event.get('start')
    return start is not None and SURE_FROM <= now - start <= SURE_TO


def leagues_of(events):
    seen = []
    for event in events:
        league = re.sub(r'\s+', ' ', str(event.get('league') or '')).strip()
        if league and league not in seen:
            seen.append(league)
    return seen[:8]


def ends_check(error):
    """True when another try must not follow: the site refused or asked to wait, or nothing answered (no connection, no time, Stop)."""
    import source_contract
    if source_contract.classify(error) == source_contract.CANCELED:
        return True
    code = getattr(error, 'code', None)
    if isinstance(code, int):
        import source_health
        if source_health.retry_after(error):
            return True
        return code in (401, 402, 403, 407, 429, 451)
    return isinstance(error, OSError)


def check(extractor, fetch, now=None, clock=time.monotonic, stop=None):
    """One manual check of one scraper. Returns the record to store; never raises.
    state: 'working' (a playlist that really answered was found for a game on now), 'listing' (the listing answered but no game was on now, so nothing could be tried),
    'broken' (games were on and none gave a playlist), 'blocked' (the site refused the phone), 'failed' (anything else)."""
    now = time.time() if now is None else now
    started = clock()
    record = {'at': int(now), 'state': 'failed', 'listed': 0, 'on': 0, 'tried': 0, 'playable': 0, 'first': 0.0, 'leagues': [], 'reason': '', 'http': 0}
    import check_verdict
    import source_contract
    proof = record['evidence'] = {'http': 0, 'listed': 0, 'on': 0, 'tried': 0, 'stage': 'none', 'seconds': 0.0}

    def failed_as(error):
        code = getattr(error, 'code', 0) if isinstance(getattr(error, 'code', 0), int) else 0
        proof.update(http=code, seconds=round(clock() - started, 1), tried=record['tried'])
        record['verdict'] = check_verdict.of_exception(error, source_contract.classify(error), code)
    try:
        extractor.seen = None
        events = extractor.events(fetch)
    except Exception as error:
        record['reason'], record['http'] = reason_of(error)
        record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
        failed_as(error)
        return record
    events = [e for e in events or [] if isinstance(e, dict)]
    live = [e for e in events if is_on(e, now)]
    undated = [e for e in events if e.get('start') is None]
    seen = getattr(extractor, 'seen', None) or {}                  # what the listing looked like (own_sources._saw)
    listed = max(len(events), seen.get('games', 0))              # some readers hand over only the games on now: all the site names are counted
    record.update(listed=listed, on=len(live), leagues=leagues_of(events), dated=len(undated) < len(events) or listed > len(events))
    proof.update(http=200, listed=listed, on=len(live), stage='listing', seconds=round(clock() - started, 1))
    if not live and undated:        # a listing that gives no start times (so "on now" cannot be known): try its first games, and say so on the page
        live = undated
    if not listed and seen and not seen['form']:                   # it answered with something else than the page we read: not an empty day
        record['state'], record['verdict'] = 'failed', check_verdict.CHANGED
        record['reason'] = t('The site answered, but not in a form Kodi can read. It may have changed.')
        return record
    if not live:
        record['state'] = 'listing'
        record['reason'] = t('No game was on right now, so no stream could be tried.') if listed else t('The site listed no games.')
        return record
    live.sort(key=lambda event: not surely_on(event, now))      # those first; the order stays otherwise
    last_error = None
    refused, asked, answered = [], [0], [0]      # a site's own code often swallows an error: the requests are watched here

    def watched(url, *args, **options):
        asked[0] += 1
        try:
            response = fetch(url, *args, **options)
        except Exception as error:
            if getattr(error, 'code', None) is not None:
                answered[0] += 1
                if ends_check(error):
                    refused.append(error)
            raise
        answered[0] += 1
        return response
    for event in live[:TRY]:
        if stop and stop():
            record['kind'] = 'canceled'
            return record
        if record['tried'] and clock() - started >= LIMIT:
            record['kind'], record['reason'] = 'time-limit', t('The check ran out of time before it could try everything.')
            return record
        record['tried'] += 1
        began = clock()
        asked[0], answered[0] = 0, 0
        try:
            streams = extractor.streams(event, watched)
        except Exception as error:
            last_error = error
            if ends_check(error):
                record['reason'], record['http'] = reason_of(error)
                record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
                failed_as(error)
                return record
            continue
        if answered[0]:      # how far it got: the game's page, its player, the stream itself
            reached = 'player' if answered[0] > 1 else 'page'
            proof['stage'] = reached if proof['stage'] != 'player' else 'player'
        proof.update(tried=record['tried'], seconds=round(clock() - started, 1))
        if streams:
            proof['stage'] = 'stream'
            record['playable'] += 1
            record['first'] = round(clock() - began, 1)
            break
        if refused:                               # refused or asked to wait on the way to a stream: nothing more is asked
            record['reason'], record['http'] = reason_of(refused[0])
            record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
            failed_as(refused[0])
            return record
        if asked[0] and not answered[0]:          # nothing at all answered: no connection
            record['reason'], record['verdict'] = t('Kodi could not reach the site.'), check_verdict.NO_ANSWER
            return record
    if record['playable']:
        record['state'] = 'working'
    else:
        record['state'], record['verdict'] = 'broken', check_verdict.NO_STREAM
        if last_error is not None:
            record['reason'], record['http'] = reason_of(last_error)
            if record['http'] in BLOCKED:
                record['state'], record['verdict'] = 'blocked', check_verdict.REFUSES
        else:
            n = record['tried']
            record['reason'] = (t('Games were on, but no stream could be opened for any of the %d tried.') % n if n >= TRY
                                else t('Only one game was there to try, and no stream could be opened for it.') if n == 1
                                else t('Only %d games were there to try, and no stream could be opened for them.') % n)
            if not any(surely_on(event, now) for event in live[:n]):      # nothing proven against the site: "No games", not "Failed"
                record['state'], record['verdict'] = 'listing', ''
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

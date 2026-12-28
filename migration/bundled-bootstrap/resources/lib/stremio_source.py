"""stremio_source: a bundled-provider client for a Stremio-protocol aggregator (the protocol adapter stremio_addon.py plus what a built-in source needs).
It is the last resort of the free HTTP pathway. No debrid service may be signed in. Sootio requires P2P off; 111477 also supports hosted-first with P2P on. No setting, no address entry.

ENDPOINTS holds CANDIDATE followed by the operator's 111477 addon (stremio_111477.py). Sir decided on 2026-12-25 that Sootio stays on for 1.3 as an automatic last resort (no release without Sir's yes). Additional coverage, shared-service capacity
and third-party terms are NOT established (docs/SOURCE-PROVIDER-RIGHTS-REVIEW.md). With ENDPOINTS empty nothing here makes a request.

CANDIDATE is the existing integration: the developer's public instance sooti.info with an explicit, minimal HTTP-only configuration (no debrid key, no proxy).
Only providers that have been verified to answer are switched on: Internet Archive (answered on 2026-12-25). Every other Sootio HTTP provider is left off because its coverage
is unverified, and the ones that need a browser, Tor, FlareSolverr or the server's byte relays are never candidates. With only the Internet Archive on, this source adds NO
coverage beyond our native Internet Archive source (archive_sources.py), which also supplies subtitles: it is a second way to the same films, not more films.
The instance is a shared server run by one developer: no third-party terms are published (nothing found; that is not a prohibition), its rate limits are per IP (stream route 300 per
hour per the code, a shared 400-request window seen in response headers, resolve 80 per 10 minutes seen in response headers), and the first request for a title can come back empty.
111477 is a subsequent fallback only, never a directory scrape: two listed candidates, non-feature filtering, sequential validation until one succeeds, one worker, no TMDb key. Account and P2P state are checked before either endpoint; 111477 permits both known P2P states. This branch's wiring is fixture-tested;
release-build playback, mobile behavior, service capacity and catalogue distribution rights are not established by those fixtures.

What it does with an endpoint's `streams`:
  * drops torrents, donation / externalUrl entries, YouTube, usenet, archives (stremio_addon.parse_streams); keeps behaviorHints.proxyHeaders and subtitles as supplied;
  * does not treat notWebReady as a verdict: it looks at the real URL, the protocol, the headers and where the bytes come from;
  * resolves a stream URL by BEHAVIOUR, never by host name alone: a ranged read that is answered with a redirect is followed (at most MAX_HOPS, every hop https and public,
    no loops); one that is answered with media bytes by the endpoint's OWN origin is a media relay and is dropped; bytes from any other origin are a direct file;
  * checks the final file as Kodi will read it (a ranged read and the open-ended read), and returns {url, headers, size, type, quality, name, site, subtitles, kind};
  * never logs an address: words and counts only.
Retries are OFF by default (Policy.attempts == 1). A Policy can allow more, strictly inside one total timeout, with cancellation, the endpoint's own rate headers and a request budget;
a refusal (403, 429, a challenge) never retries and rests the endpoint. Python 3.8, no Kodi imports."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import stremio_111477

CANDIDATE = ('https://sooti.info', {'DebridServices': [{'provider': 'httpstreaming', 'httpInternetArchive': True}]})
ENDPOINTS = (CANDIDATE, stremio_111477.ENDPOINT)      # native -> Sootio Archive -> operator addon; 111477 requires loaded HTTP/1.1 and signed-out debrid; P2P on/off supported
AGGREGATE = False   # False: ask the endpoint only when the native sources found nothing. True: always ask, so its extra candidates join the native ones (alternatives)

WANT = 3             # verified files to collect before stopping (best first)
MAX_HOPS = 3
TOTAL_SECONDS = 20.0
STEP_SECONDS = 8.0
LOOKUP_SECONDS = 4.0      # the one question to TMDb for a title that came without an IMDb id
REST_SECONDS = 900      # how long an endpoint rests after it refused or limited us when it did not say how long (Retry-After says)
MAX_REST_SECONDS = 86400      # an endpoint's own Retry-After is honoured up to a day; a larger or unreadable one is not trusted
MAX_STREAMS = 12
HLS_TYPES = ('application/vnd.apple.mpegurl', 'application/x-mpegurl', 'audio/mpegurl', 'audio/x-mpegurl')
MEDIA_TYPES = ('video/', 'application/octet-stream', 'application/x-matroska', 'binary/octet-stream')

_rest = {}
_lock = threading.Lock()


def retry_after(headers, now=None):
    """Seconds an endpoint asked us to wait (the Retry-After header: whole seconds or an HTTP date), 1 to MAX_REST_SECONDS; None when absent or unreadable."""
    value = str((headers or {}).get('retry-after') or '').strip()
    if not value:
        return None
    try:
        if value.isdigit():
            seconds = int(value)
        else:
            import email.utils
            when = email.utils.parsedate_to_datetime(value)
            if when.tzinfo is None:
                import datetime
                when = when.replace(tzinfo=datetime.timezone.utc)
            seconds = int(when.timestamp() - (time.time() if now is None else now))
    except Exception:      # noqa: BLE001
        return None
    return max(1, min(MAX_REST_SECONDS, seconds))


def rest_endpoint(base, seconds, clock=time.monotonic, store=''):
    """No request to this endpoint (its stream list or any file it named) for `seconds`. Only this endpoint: the native sources and any other endpoint go on.
    `store` (state_path()): the rest is also saved there, so a new interpreter or a restart of Kodi does not forget it."""
    seconds = min(seconds, MAX_REST_SECONDS)
    with _lock:
        _rest[base] = max(_rest.get(base, 0), clock() + seconds)
    if store:
        def note(record, now):
            if seconds > _rest_left(record, now):
                record['rest'] = [now, seconds]
        _update(store, base, note)


# ---- what survives a new interpreter and a restart: times only ------------------------------------------------------------------------------

STATE_NAME = 'stremio_limits.json'
CLOCK_SLACK = 300      # seconds the PC clock may step back before a saved time counts as written by another clock and is dropped


def wall():
    """Time of day (saved times must mean the same after a restart; the in-memory ones use the monotonic clock)."""
    return time.time()


def state_path(profile=None):
    """The one small file in the app's data folder ('' outside Kodi: memory only)."""
    import free_http
    folder = free_http.data_folder(profile)
    return os.path.join(folder, STATE_NAME) if folder else ''


def _key(base):
    return hashlib.sha256(base.encode('utf-8')).hexdigest()[:16]      # not even the server's name is written


def _load(store):
    try:
        with open(store, encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:      # noqa: BLE001 - missing or unreadable: nothing is remembered, a play is never broken
        return {}


def _update(store, base, change):
    """Read, let `change(record, now)` alter this endpoint's record, write it back whole. -> change's answer, or None when it could not be done."""
    part = '%s.%d.%d.part' % (store, os.getpid(), threading.get_ident())
    try:
        with _lock:
            data = _load(store)
            record = data.get(_key(base))
            record = record if isinstance(record, dict) else {}
            answer = change(record, wall())
            data[_key(base)] = record
            os.makedirs(os.path.dirname(store), exist_ok=True)
            with open(part, 'w', encoding='utf-8') as handle:
                json.dump(data, handle, separators=(',', ':'))
            for last in (False, False, False, True):      # Windows refuses while another thread reads it: a few quick tries, never a wait a play would notice
                try:
                    os.replace(part, store)
                    break
                except PermissionError:
                    if last:
                        raise
                    time.sleep(0.05)
        return answer
    except Exception:      # noqa: BLE001 - a file that cannot be written only means the next interpreter does not know
        try:
            os.remove(part)
        except OSError:
            pass
        return None


def _rest_left(record, now):
    """Seconds still to rest by the saved record: never more than a day; a time from the future (the clock was set back) is not trusted."""
    try:
        since, seconds = record['rest']
        seconds = min(float(seconds), MAX_REST_SECONDS)
        if now < since - CLOCK_SLACK:
            return 0
        return max(0, min(seconds, since + seconds - now))
    except Exception:      # noqa: BLE001
        return 0


def saved_rest(store, base):
    record = _load(store).get(_key(base)) if store else None
    return _rest_left(record, wall()) if isinstance(record, dict) else 0


def saved_take(store, base, budget):
    """The request budget across interpreters: False when `budget.limit` requests were already saved in the last `budget.window` seconds. A file that fails allows it."""
    def take(record, now):
        try:
            asked = [t for t in record.get('asked') or [] if -CLOCK_SLACK <= now - t < budget.window]
        except Exception:      # noqa: BLE001
            asked = []
        room = len(asked) < budget.limit
        if room:
            asked.append(now)
        record['asked'] = asked[-budget.limit:]
        return room
    return _update(store, base, take) is not False


class Policy(object):
    """Retry policy, off by default. attempts: stream requests for one title (1 = no retry). gap: seconds between them. total: the whole ask, strictly. min_remaining: do not retry
    when the endpoint's rate header says fewer requests are left than this."""
    def __init__(self, attempts=1, gap=3.0, total=TOTAL_SECONDS, min_remaining=20):
        self.attempts, self.gap, self.total, self.min_remaining = max(1, int(attempts)), float(gap), float(total), int(min_remaining)


class Budget(object):
    """At most `limit` requests per `window` seconds to one endpoint, whatever the policy says."""
    def __init__(self, limit=10, window=600.0, clock=time.monotonic):
        self.limit, self.window, self.clock, self.times = limit, window, clock, []

    def take(self):
        now = self.clock()
        self.times = [t for t in self.times if now - t < self.window]
        if len(self.times) >= self.limit:
            return False
        self.times.append(now)
        return True


_budgets = {}


def budget_for(base):
    with _lock:
        return _budgets.setdefault(base, Budget())


# ---- small pure helpers -----------------------------------------------------------------------------------------------------------------

def host_of(url):
    return (urllib.parse.urlsplit(str(url or '')).hostname or '').lower()


def origin_of(url):
    parts = urllib.parse.urlsplit(str(url or ''))
    return '%s://%s' % (parts.scheme, (parts.netloc or '').lower())


def local(url, allow_local):
    parts = urllib.parse.urlsplit(str(url or ''))
    return bool(allow_local) and parts.scheme in ('http', 'https') and (parts.hostname or '') in ('127.0.0.1', 'localhost', '::1', '[::1]') and not parts.username


def acceptable(url, allow_local=False):
    """https and a public address (hosted_sources.public), or this computer when a test says so. No credentials, no control characters."""
    import hosted_sources
    text = str(url or '')
    if len(text) > 4096 or re.search(r'[\r\n\x00|]', text):
        return False
    return hosted_sources.public(text) or local(text, allow_local)


TRANSIENT = re.compile(r'(?i)^(token|signature|sig|expires?|exp|e|st|md5|hdnts|policy|key-pair-id|x-amz-[a-z-]+|x-goog-[a-z-]+|googleaccessid|awsaccesskeyid)$')


def normal_url(url):
    """The address with only signing parameters (tokens, signatures, expiry times) taken out. Every other query parameter stays: ?id=1 and ?id=2 are different files."""
    parts = urllib.parse.urlsplit(str(url or ''))
    if not parts.hostname:
        return ''
    kept = sorted((k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if not TRANSIENT.match(k))
    return '%s%s?%s' % (parts.hostname.lower(), urllib.parse.unquote(parts.path), urllib.parse.urlencode(kept))


def identity_keys(item):
    """What establishes that two results are the same file: the same address (signing parameters aside), on any hop of the way to the file. A redirect chain counts every
    address on it, so a result reached through the addon's redirect and the same file reached directly by a native source match. A file name and a size are NOT enough on their own:
    different hosts, different files, or mirrors can share both, so they stay as separate candidates."""
    keys = set()
    for url in [item.get('url')] + list(item.get('chain') or []):
        key = normal_url(url)
        if key:
            keys.add('u:' + key)
    return keys


def merge(native, extra):
    """native first (kept whole), then the extra results that share no address with anything already kept. -> list. Distinct candidates are always kept."""
    kept, seen = [], set()
    for item in list(native or []) + list(extra or []):
        keys = identity_keys(item)
        if keys and keys & seen:
            continue
        seen |= keys
        kept.append(item)
    return kept


# ---- the network (injected in tests) ----------------------------------------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def default_probe(url, headers=None, byte_range=None, timeout=STEP_SECONDS, read=1):
    """One request, redirects NOT followed. -> {status, headers (lower-case), location, body (at most `read` bytes, text), error}. Never raises."""
    out = {'status': 0, 'headers': {}, 'location': '', 'body': '', 'error': ''}
    asked = {'User-Agent': 'KodiReimagined', 'Accept': '*/*'}
    asked.update(headers or {})
    if byte_range:
        asked['Range'] = byte_range
    try:
        response = urllib.request.build_opener(_NoRedirect).open(urllib.request.Request(url, headers=asked), timeout=timeout)
        out['status'] = response.status
        out['headers'] = dict((k.lower(), v) for k, v in response.getheaders())
        out['body'] = response.read(read).decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        out['status'] = error.code
        out['headers'] = dict((k.lower(), v) for k, v in error.headers.items())
        out['location'] = out['headers'].get('location', '')
        try:
            out['body'] = error.read(read).decode('utf-8', 'replace')
        except Exception:      # noqa: BLE001
            pass
    except Exception as error:      # noqa: BLE001
        out['error'] = type(error).__name__
    return out


# ---- resolving one stream URL by behaviour ----------------------------------------------------------------------------------------------

class Rejected(Exception):
    """`why` is a plain word for the log; never an address. `rest`: seconds the whole endpoint must rest (it is limiting us: a 429, a busy 503 with Retry-After, a challenge), else None."""
    def __init__(self, why, rest=None):
        Exception.__init__(self, why)
        self.why, self.rest = why, rest


def limited_for(response):
    """Seconds the endpoint must rest when this answer says it is limiting us (429; 503 with Retry-After; a Cloudflare challenge): its Retry-After, else REST_SECONDS. None otherwise."""
    headers = response.get('headers') or {}
    status = response.get('status') or 0
    if status == 429 or (status == 503 and headers.get('retry-after')) or 'cf-mitigated' in headers:
        return retry_after(headers) or REST_SECONDS
    return None


def _kind_of(response):
    kind = (response.get('headers') or {}).get('content-type', '').split(';')[0].strip().lower()
    return kind


def _response_note(response, hops):
    """Only fixed labels and counts: never log a URL, raw header, body or title."""
    kind = _kind_of(response)
    known = HLS_TYPES + MEDIA_TYPES + ('video/mp4', 'video/x-matroska', 'video/webm',
                                      'application/mp4', 'text/html', 'application/xhtml+xml',
                                      'application/json', 'text/json', 'text/plain')
    shown = kind if kind in known else ('missing' if not kind else 'other')
    value = (response.get('headers') or {}).get('content-range', '')
    ranged = 'valid' if re.fullmatch(r'bytes \d+-\d+/\d+', value) else ('missing' if not value else 'other')
    body = (response.get('body') or '').lstrip().lower()
    hint = ('empty' if not body else 'html' if body.startswith(('<!doctype html', '<html')) else
            'json-like' if body.startswith(('{', '[')) else 'other')
    return 'type=%s range=%s redirects=%d body=%s' % (shown, ranged, hops, hint)


def resolve(url, headers, endpoint_origin, probe=default_probe, cancel=None, allow_local=False, min_bytes=0):
    """Follow a stream URL to the file Kodi will open. -> {url, size, type, kind, hops} with kind 'direct' | 'redirect' | 'hls'; raises Rejected(why).
    The decision is made from what the server DOES: a 3xx is a redirect endpoint; media bytes from the addon's own origin are a relay (dropped); media bytes from another
    origin are the file. A web page, JSON, an error or a challenge is none of those."""
    current, hops, seen, chain = url, 0, set(), [url]
    while True:
        if cancel and cancel():
            raise Rejected('canceled')
        if not acceptable(current, allow_local):
            raise Rejected('address not https and public')
        if current in seen:
            raise Rejected('redirect loop')
        seen.add(current)
        response = probe(current, headers, 'bytes=0-0', STEP_SECONDS, 2048)
        status = response.get('status') or 0
        if 'cf-mitigated' in (response.get('headers') or {}):
            raise Rejected('challenge', rest=limited_for(response))
        if status == 429 or (status == 503 and (response.get('headers') or {}).get('retry-after')):
            raise Rejected('limited %d' % status, rest=limited_for(response))      # the host is limiting us: the endpoint rests, no other candidate of it is asked
        if status in (301, 302, 303, 307, 308):
            target = urllib.parse.urljoin(current, response.get('location') or '')
            if not response.get('location'):
                raise Rejected('redirect without a target')
            hops += 1
            if hops > MAX_HOPS:
                raise Rejected('too many redirects')
            current = target
            chain.append(target)
            continue
        if status in (401, 403, 429):
            raise Rejected('refused %d' % status)
        kind = _kind_of(response)
        if status in (200, 206) and (kind in HLS_TYPES or urllib.parse.urlsplit(current).path.lower().endswith('.m3u8')):
            if '#EXTM3U' not in (response.get('body') or '')[:64]:
                raise Rejected('not a playlist')
            if origin_of(current) == endpoint_origin:
                raise Rejected('relay')
            return {'url': current, 'size': 0, 'type': kind or 'application/vnd.apple.mpegurl', 'kind': 'hls', 'hops': hops, 'chain': chain}
        total = re.search(r'/(\d+)$', (response.get('headers') or {}).get('content-range', ''))
        if status == 206 and total and (kind.startswith(MEDIA_TYPES) or kind == ''):
            size = int(total.group(1))
        elif status == 200 and kind.startswith(MEDIA_TYPES):
            raise Rejected('no range support')      # Kodi seeks: a file that cannot be read in parts is not offered
        else:
            raise Rejected('not media (%s; %s)' % (status or response.get('error') or 'no answer', _response_note(response, hops)))
        if origin_of(current) == endpoint_origin:
            raise Rejected('relay')      # the addon's own server is carrying the bytes
        if size < min_bytes:
            raise Rejected('too small')
        return {'url': current, 'size': size, 'type': kind or 'video/octet-stream', 'kind': 'redirect' if hops else 'direct', 'hops': hops, 'chain': chain}


def open_read(final, headers, probe=default_probe):
    """The read Kodi makes: open-ended. Answers 200 or 206 with a media type, one byte read."""
    response = probe(final, headers, 'bytes=0-', STEP_SECONDS, 1)
    rest = limited_for(response)
    if rest is not None:
        raise Rejected('limited %s' % (response.get('status') or 'challenge'), rest=rest)
    kind = _kind_of(response)
    return response.get('status') in (200, 206) and not kind.startswith(('text/', 'application/json')) and 'cf-mitigated' not in (response.get('headers') or {})


def endpoint_probe(probe, options, cancel=None, deadline=None, clock=time.monotonic):
    """Enforce the shared play deadline and the endpoint's conservative quota policy.
    A documented daily-plan failure rests 111477 until the next UTC reset plus
    one minute. That is a local policy, not a claim the server sent Retry-After.
    The original response and its headers are never mutated.
    """
    def checked(url, headers=None, byte_range=None, timeout=STEP_SECONDS, read=1):
        if (cancel and cancel()) or (deadline is not None and clock() >= deadline):
            return {'status': 0, 'headers': {}, 'body': '', 'error': 'stopped'}
        if deadline is not None:
            timeout = min(timeout, max(0.001, deadline - clock()))
        response = probe(url, headers, byte_range, timeout, max(read, 8192) if options.get('plan_limit_reset_utc') else read)
        body = response.get('body') or ''
        if (options.get('plan_limit_reset_utc') and response.get('status') == 429 and
                re.search(r'\b1027\b', body) and 'plan limit' in body.lower() and
                not (response.get('headers') or {}).get('retry-after')):
            response = dict(response, headers=dict(response.get('headers') or {}))
            response['headers']['retry-after'] = str(min(MAX_REST_SECONDS, int(86400 - wall() % 86400) + 60))
        return response
    return checked


# ---- the IMDb id the endpoint is asked by -------------------------------------------------------------------------------------------------

def imdb_of(value):
    value = str(value or '')
    return value if re.fullmatch(r'tt\d{5,9}', value) else ''


def imdb_from_tmdb(request, cancel=None, until=None, clock=time.monotonic):
    """The IMDb id of the film, or of the SHOW, for the TMDb id the request already carries (Continue Watching and Next Episode links have only that one); '' when it cannot be had.
    Never a search by title, so never a guess. The app's own TMDb helper and its cache; at most LOOKUP_SECONDS, never past `until`, and a cancel ends the wait at once."""
    tmdb = str(request.get('tmdb') or '')
    if not re.fullmatch(r'\d{1,9}', tmdb):
        return ''
    kind = 'movie' if (request.get('media_type') or 'movie') == 'movie' else 'tv'
    end = clock() + LOOKUP_SECONDS
    if until is not None:
        end = min(end, until)
    answer = []

    def look():
        try:
            import source_match
            found = source_match.tmdb_get('/%s/%s/external_ids' % (kind, tmdb), {}, source_match.tmdb_key())
            answer.append(imdb_of((found or {}).get('imdb_id')))
        except Exception:      # noqa: BLE001
            answer.append('')

    worker = threading.Thread(target=look, daemon=True)      # its own thread: a connection that hangs cannot hold the play past the limit
    worker.start()
    while worker.is_alive() and clock() < end and not (cancel and cancel()):
        worker.join(0.05)
    return answer[0] if answer and not (cancel and cancel()) else ''


def has_budget(store, base, budget):
    """True while a request could still be taken (nothing is taken here)."""
    if len([t for t in budget.times if budget.clock() - t < budget.window]) >= budget.limit:
        return False
    record = _load(store).get(_key(base)) if store else None
    try:
        return len([t for t in record.get('asked') or [] if -CLOCK_SLACK <= wall() - t < budget.window]) < budget.limit
    except Exception:      # noqa: BLE001 - nothing saved, or not readable
        return True


# ---- asking one endpoint ----------------------------------------------------------------------------------------------------------------

def stream_url(base, config, request):
    """<base>/<url-encoded JSON config>/stream/<movie|series>/<imdb[:season:episode]>.json, the shape the addon's own configure page builds."""
    import stremio_addon
    kind = stremio_addon.TYPES.get(request.get('media_type') or 'movie')
    imdb = str(request.get('imdb') or '')
    if not re.fullmatch(r'tt\d{5,9}', imdb):
        raise stremio_addon.AddonError('unsupported', 'no IMDb id for this title')
    if kind == 'series':
        try:
            imdb += ':%d:%d' % (int(request['season']), int(request['episode']))
        except (KeyError, TypeError, ValueError):
            raise stremio_addon.AddonError('unsupported', 'no season and episode')
    path = urllib.parse.quote(json.dumps(config, separators=(',', ':')), safe='') + '/' if config else ''
    return '%s/%sstream/%s/%s.json' % (base.rstrip('/'), path, kind, urllib.parse.quote(imdb, safe=':'))


def _sleep_checked(seconds, cancel, sleep, clock, deadline):
    end = min(clock() + seconds, deadline)
    while clock() < end:
        if cancel and cancel():
            return False
        sleep(min(0.25, max(0.0, end - clock())))
    return not (cancel and cancel())


def ask(endpoint, request, fetch, cancel=None, clock=time.monotonic, sleep=time.sleep, policy=None, say=None, allow_local=False, store='', identify=None, until=None):
    """-> (candidates, notes) from one endpoint. Stream request(s) inside one total timeout. Never raises. `fetch(url, headers=, timeout=)` is hosted_sources.default_fetch-shaped."""
    import hosted_sources
    import stremio_addon
    base, config = endpoint[:2]
    policy = policy or Policy()
    say = say or (lambda text: None)
    deadline = clock() + policy.total
    if until is not None:
        deadline = min(deadline, until)
    budget = budget_for(base)
    with _lock:
        resting = _rest.get(base, 0) > clock()
    if resting or saved_rest(store, base):
        say('endpoint resting')
        return [], ['resting']
    if identify and not imdb_of(request.get('imdb')):      # looked up only here: the endpoint would otherwise be asked now
        if cancel and cancel():
            return [], ['canceled']
        if not has_budget(store, base, budget):
            say('request budget used')
            return [], ['budget']
        limit = deadline if until is None else min(deadline, until)
        if clock() >= limit:
            say('out of time')
            return [], ['total timeout']
        request = identify(request, limit)
        if until is not None and clock() >= until:
            say('out of time')
            return [], ['total timeout']
    try:
        asked = stream_url(base, config, request)
    except stremio_addon.AddonError as error:
        say('not asked (%s)' % error.kind)
        return [], [error.kind]
    notes, candidates = [], []
    for attempt in range(1, policy.attempts + 1):
        if cancel and cancel():
            return [], ['canceled']
        if clock() >= deadline:
            notes.append('total timeout')
            break
        if not budget.take() or (store and not saved_take(store, base, budget)):
            say('request budget used')
            notes.append('budget')
            break
        response = fetch(asked, headers={'Accept': 'application/json'}, timeout=max(1.0, min(STEP_SECONDS, deadline - clock())))
        status = response.get('status') or 0
        if status in (401, 403, 429, 503) or hosted_sources.challenged(response) or (response.get('headers') or {}).get('retry-after'):
            seconds = retry_after(response.get('headers')) or REST_SECONDS      # the endpoint's own Retry-After when it gave one
            rest_endpoint(base, seconds, clock, store)
            say('endpoint refused or limited (%s); resting %d s, no retry' % (status or 'no answer', seconds))
            return [], ['refused']
        if status != 200:
            say('endpoint status %s' % (status or response.get('error') or 'none'))
            notes.append('status')
            break
        try:
            parsed, skipped = stremio_addon.parse_streams(response.get('body') or '', request, 'addon', allow_not_web_ready=True)
        except stremio_addon.AddonError as error:
            say('answer not usable (%s)' % error.kind)
            notes.append('layout')
            break
        notes.append('skipped ' + ','.join('%s=%d' % kv for kv in sorted(skipped.items())) if skipped else 'none skipped')
        if parsed:
            candidates = parsed
            break
        remaining = (response.get('headers') or {}).get('ratelimit-remaining')
        if attempt >= policy.attempts:
            break
        if remaining is not None and str(remaining).isdigit() and int(remaining) < policy.min_remaining:
            say('empty answer, not retried (rate headers low)')
            break
        if not _sleep_checked(policy.gap, cancel, sleep, clock, deadline) or clock() >= deadline:
            break
        say('empty answer, one more ask')
    return candidates[:MAX_STREAMS], notes


def picker_candidates(found):
    """The verified results as the existing picker's candidates (provider_fallback.picker_items): sizes in gigabytes, the file address and its headers kept."""
    return [{'name': item.get('name') or 'Addon stream', 'quality': item.get('quality') or '', 'size': (item.get('size') or 0) / float(1 << 30), 'url': item['url'],
             'headers': dict(item.get('headers') or {}), 'provider': 'addon', 'info': 'addon', 'cached': True, 'subtitles': list(item.get('subtitles') or [])} for item in found or []]


VERIFY_WORKERS = 3      # candidates checked at once (each check is a real round trip: the first answer decides, so they are not made one after another)


GRACE_SECONDS = 1.5      # after the best verified file is known: how long the checks already running may still finish


def verify(candidates, origin, probe, cancel, allow_local, floor, want, dropped, workers=VERIFY_WORKERS, on_limited=None):
    """-> the verified results, best (first-ranked) first, at most `want`. The candidates are checked `workers` at a time and the answer is released as soon as the best one that
    verified is known: every candidate ranked above it has finished (failed), so the order of quality is the one the sequential check gave, only sooner. A cancel returns what is
    verified so far. Worker threads are daemons that stop picking up work once the answer is out; `dropped` counts the reasons for the ones that failed.
    A candidate refused because the host is LIMITING us (Rejected.rest: a 429, a busy 503, a challenge) ends the checks of every candidate of this endpoint at once: `on_limited(seconds)`
    is told (it rests the endpoint), no further candidate is started; the ones already in flight finish."""
    import threading
    cond = threading.Condition()
    total = len(candidates)
    if not total:
        return []
    count = max(1, min(workers, total))
    state = {'next': count, 'stop': False, 'active': count}      # the first `count` candidates are claimed up front: they are always checked, side by side
    results = [None] * total      # None: not done yet, False: refused, a dict: verified

    def decided():
        """True when the best verified candidate is known: all the ones ranked above it have finished."""
        for item in results:
            if item is None:
                return False
            if item:
                return True
        return True      # everything finished, nothing verified

    def work(index):
        while True:
            candidate = candidates[index]
            why, limit_seen = '', None
            try:
                found = resolve(candidate['url'], candidate.get('headers') or {}, origin, probe, cancel, allow_local, floor)
                if found['kind'] != 'hls' and not open_read(found['url'], candidate.get('headers') or {}, probe):
                    raise Rejected('open-ended read refused')
                item = {'url': found['url'], 'headers': dict(candidate.get('headers') or {}), 'size': found['size'], 'type': found['type'], 'kind': found['kind'],
                        'quality': candidate.get('quality') or '', 'name': candidate.get('name') or '', 'site': 'addon',
                        'subtitles': list(candidate.get('subtitles') or []), 'web_ready': candidate.get('web_ready', True), 'chain': found.get('chain') or []}
            except Rejected as error:
                item, why = False, error.why
                limit_seen = error.rest
            except Exception as error:      # noqa: BLE001 - one bad candidate is a refused one, not a failed scan
                item, why = False, 'error ' + type(error).__name__
            with cond:
                results[index] = item
                state['active'] -= 1
                if item is False:
                    dropped[why] = dropped.get(why, 0) + 1
                if limit_seen is not None:      # the host is limiting us: this endpoint rests and none of its other candidates is asked
                    state['limited'] = max(state.get('limited') or 0, limit_seen)
                    state['stop'] = True
                    if on_limited:
                        try:
                            on_limited(limit_seen)
                        except Exception:      # noqa: BLE001
                            pass
                if item or decided():
                    # A lower-ranked verified file is enough to stop new work.
                    # Already-running higher-ranked checks still decide the order.
                    state['stop'] = True
                cond.notify_all()
                if state['stop'] or state['next'] >= total or (cancel and cancel()):
                    return
                index = state['next']
                state['next'] += 1
                state['active'] += 1

    threads = [threading.Thread(target=work, args=(first,), daemon=True) for first in range(count)]
    for thread in threads:
        thread.start()
    with cond:
        while True:
            if cancel and cancel():
                break
            if state.get('limited') and state['active'] <= 0:
                break      # limited: nothing else is started, the ones in flight are over
            if decided():
                if state['active'] <= 0 or time.monotonic() - state.setdefault('decided_at', time.monotonic()) >= GRACE_SECONDS:      # real time: a grace must end even under a test's fake clock
                    break      # the checks already under way get a moment to finish: their files are the alternatives if the first one fails to open
            cond.wait(0.1)
        state['stop'] = True
        return [item for item in results if item][:want]


def scan(request, endpoints=None, fetch=None, probe=default_probe, cancel=None, log=None, clock=time.monotonic, sleep=time.sleep, policy=None, profile=None, has_debrid=None,
         allow_local=False, min_bytes=None, want=WANT, workers=VERIFY_WORKERS, deadline=None, notes=None):
    """-> list of verified results (each {url, headers, size, type, quality, name, site, subtitles, kind}), best first, duplicates removed. Never raises.
    No debrid sign-in: Sootio needs P2P off; p2p_allowed endpoints also run with P2P on. Unknown account/P2P state, or no endpoints: [] with no request
    at all. `profile`: the app's data folder (tests). has_debrid=True closes it too; False never opens it. Stops after `want` verified files.
    A request without an IMDb id gets it from TMDb just before the endpoint would be asked (imdb_from_tmdb), and never past `deadline` (a `clock` time: the end of the play's wait)."""
    import free_http
    import hosted_sources
    say = (lambda text: log('stremio: ' + text)) if log else (lambda text: None)
    try:
        state, why = (free_http.EXCLUDED, 'a debrid service is signed in') if has_debrid else free_http.fallback_check(profile)
        endpoints = ENDPOINTS if endpoints is None else endpoints
        if state != free_http.OK:
            # Owner: 111477 also belongs to hosted-first when P2P is on.
            # Sootio keeps its stricter P2P-off policy. Unreadable state fails closed.
            if (has_debrid or free_http.literal_sign_in(profile) != 'signed_out' or
                    free_http.p2p_state(profile) != 'on'):
                say('fallback off (%s)' % why)
                return []
            endpoints = [endpoint for endpoint in endpoints
                         if len(endpoint) > 2 and endpoint[2].get('p2p_allowed')]
        if not endpoints:
            return []
        fetch = fetch or hosted_sources.default_fetch
        floor = hosted_sources.MIN_BYTES if min_bytes is None else min_bytes
        out = []
        store = state_path(profile)
        looked = []

        def identify(asking, until):      # once for all endpoints; a copy, so what our own sources were given stays as it was
            if not looked:
                looked.append(imdb_from_tmdb(asking, cancel, until, clock))
                say('IMDb id from TMDb' if looked[0] else 'no IMDb id from TMDb')
            return dict(asking, imdb=looked[0]) if looked[0] else asking
        for endpoint in endpoints:
            if cancel and cancel():
                return out
            if len(out) >= want or (deadline is not None and clock() >= deadline):
                break
            options = endpoint[2] if len(endpoint) > 2 else {}
            import hosted_providers
            owned = '111477' if options.get('site') == '111477' else 'sootio' if endpoint[0] == CANDIDATE[0] else ''
            if owned and not hosted_providers.is_on(owned, profile):
                say('%s is off' % hosted_providers.NAMES[owned])
                continue
            origin = origin_of(endpoint[0])
            candidates, _notes = ask(endpoint, request, fetch, cancel, clock, sleep, policy, say, allow_local, store, identify, deadline)
            if options.get('site') == '111477':
                import stremio_111477
                refused = stremio_111477.notice(candidates)
                if refused == 'blocked':      # not rested: turning the VPN off and pressing again must work straight away
                    say('111477 blocks this connection (VPN, hosting or datacenter address): hosted files need the VPN off')
                    if notes is not None:
                        notes['vpn_refused'] = True
                    continue
                if refused:
                    rest_endpoint(endpoint[0], stremio_111477.REFILL_SECONDS, clock, store)
                    say('111477 says slow down; resting %d s' % stremio_111477.REFILL_SECONDS)
                    continue
            if options.get('filter_non_feature'):
                import stremio_filters
                candidates, skipped_features = stremio_filters.primary_candidates(candidates, request)
                if skipped_features:
                    say('non-feature entries skipped: ' + ', '.join('%s x%d' % kv for kv in sorted(skipped_features.items())))
            if options.get('max_candidates'):
                candidates = candidates[:int(options['max_candidates'])]
            dropped = {}
            if cancel and cancel():
                return out
            if deadline is not None and clock() >= deadline:
                break
            # Three at a time, the answer released as soon as the best verified one is known (a cold title cost 33 s checked one after another, 8 of 8)
            verified = verify(candidates, origin, endpoint_probe(probe, options, cancel, deadline, clock), cancel, allow_local, floor, max(0, want - len(out)), dropped, workers=min(workers, int(options.get('workers') or workers)),
                              on_limited=lambda seconds, base=endpoint[0]: (rest_endpoint(base, seconds, clock, store), say('endpoint limited the file request; resting %d s, no other candidate asked' % seconds)))
            for item in verified:
                item['site'] = options.get('site') or 'addon'
            out.extend(verified)
            if cancel and cancel():
                return out
            source = '111477' if options.get('site') == '111477' else 'Sootio' if endpoint[0] == CANDIDATE[0] else 'addon'
            try:
                import provider_recovery
                journal = provider_recovery.Recovery(os.path.join(os.path.dirname(store), provider_recovery.FILE)) if store else provider_recovery.Recovery()
                key = '111477' if source == '111477' else 'sootio'
                resting = saved_rest(store, endpoint[0])
                outcome = 'ok' if verified else 'refused' if resting else 'unsupported' if dropped else 'empty'
                journal.outcome(key, outcome, wall() + resting if resting else 0)
            except Exception:
                pass
            say('%s: %d of %d verified%s' % (source, len(verified), len(candidates), (' (dropped: ' + ', '.join('%s x%d' % kv for kv in sorted(dropped.items())) + ')') if dropped else ''))
            if out and not AGGREGATE:
                break      # fallback-only: a successful earlier endpoint costs no later request
        return merge([], out)
    except Exception as error:      # noqa: BLE001
        say('error %s' % type(error).__name__)
        return []

"""stremio_source: a bundled-provider client for a Stremio-protocol aggregator (the protocol adapter stremio_addon.py plus what a built-in source needs).
It is the last resort of the free HTTP pathway. No debrid service may be signed in. Sootio (its web files only) and 111477 are asked with P2P on too, any other server with P2P off only. No setting, no address entry.

ENDPOINTS holds CANDIDATE followed by the operator's 111477 addon (stremio_111477.py). Sir decided on 2026-12-25 that Sootio stays on for 1.3 as an automatic last resort (no release without Sir's yes). Additional coverage, shared-service capacity
and third-party terms are NOT established (docs/SOURCE-PROVIDER-RIGHTS-REVIEW.md). With ENDPOINTS empty nothing here makes a request.

CANDIDATE uses the developer's current public instance sooti.click with an explicit, minimal HTTP-only configuration (no debrid key, no proxy).
The owner-approved thirteen HTTP sources are configured explicitly, with individual switches and cooldowns. This does not establish that every source has playable files.
No local browser, Tor, FlareSolverr or account headers are used. Only documented anonymous Sootio 111477/Vadapav byte-relay paths are admitted, after both range checks.
The instance is a shared server run by one developer: no third-party terms are published (nothing found; that is not a prohibition), its rate limits are per IP (stream route 300 per
hour per the code, a shared 400-request window seen in response headers, resolve 80 per 10 minutes seen in response headers), and the first request for a title can come back empty.
111477 is a fallback only, never a directory scrape: two listed candidates, non-feature filtering, sequential validation until one succeeds, one worker, no TMDb key. Windows asks it before Sootio. Account and P2P state are checked before either endpoint; 111477 permits both known P2P states. This branch's wiring is fixture-tested;
release-build playback, mobile behavior, service capacity and catalogue distribution rights are not established by those fixtures.

What it does with an endpoint's `streams`:
  * drops torrents, donation / externalUrl entries, YouTube, usenet, archives (stremio_addon.parse_streams); keeps behaviorHints.proxyHeaders and subtitles as supplied;
  * does not treat notWebReady as a verdict: it looks at the real URL, the protocol, the headers and where the bytes come from;
  * resolves a stream URL by BEHAVIOUR, never by host name alone: a ranged read that is answered with a redirect is followed (at most MAX_HOPS, every hop https and public,
    no loops); same-origin media is dropped except for the documented, explicitly approved Sootio relay paths; other public origins are direct files;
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
import web_name
import stremio_111477
from file_lock import replace as atomic_replace
import sootio_http

CANDIDATE = ('https://sooti.click', sootio_http.configuration())
ENDPOINTS = (CANDIDATE, stremio_111477.ENDPOINT)      # Windows reorders the operator first; both require signed-out debrid; 111477 supports P2P on/off
AGGREGATE = False   # False: ask the endpoint only when the native sources found nothing. True: always ask, so its extra candidates join the native ones (alternatives)

WANT = 3             # verified files to collect before stopping (best first)
MAX_HOPS = 3
TOTAL_SECONDS = 20.0
STEP_SECONDS = 8.0
SOOTIO_STEP_SECONDS = 20.0      # one answer of Sootio's own address, which looks the file up first: 9.3 s to a file, 15.6 s to a real 404 (coder 3, 2026-12-31). A file host has STEP_SECONDS
SOOTIO_LIST_SECONDS = 12.0      # its list: one ran into 8 s
LOOKUP_SECONDS = 4.0      # the one question to TMDb for a title that came without an IMDb id
REST_SECONDS = 900      # how long an endpoint rests after it refused or limited us when it did not say how long (Retry-After says)
MAX_REST_SECONDS = 86400      # an endpoint's own Retry-After is honoured up to a day; a larger or unreadable one is not trusted
MAX_STREAMS = 12
HLS_TYPES = ('application/vnd.apple.mpegurl', 'application/x-mpegurl', 'audio/mpegurl', 'audio/x-mpegurl')
MEDIA_TYPES = ('video/', 'application/octet-stream', 'application/x-matroska', 'binary/octet-stream')

_rest = {}
_lock = threading.Lock()


def configured_endpoints(profile=None):
    """Apply repaired service origins without changing user config or other sites."""
    import hosted_service_address
    import hosted_providers
    out = []
    for endpoint in ENDPOINTS:
        if endpoint[0] == CANDIDATE[0]:
            selected = sootio_http.enabled(profile)
            if not hosted_providers.is_on('sootio', profile) or not selected:
                continue
            options = dict(endpoint[2] if len(endpoint) > 2 else {}, site='sootio',
                           allowed_upstreams=selected, filter_non_feature=True)
            endpoint = (hosted_service_address.base(profile), sootio_http.configuration(selected), options)
        out.append(endpoint)
    return out


def ahead(endpoints):
    """The servers for a search nobody has pressed Play for: without 111477, Sootio without its own way to it (its relay), and with fewer file checks."""
    out = []
    for endpoint in endpoints:
        options = endpoint[2] if len(endpoint) > 2 else {}
        if options.get('site') == '111477':
            continue
        if options.get('site') == 'sootio' or endpoint[0] == CANDIDATE[0]:
            selected = [key for key in (options.get('allowed_upstreams') or sootio_http.enabled()) if key != '111477']
            if not selected:
                continue
            endpoint = (endpoint[0], sootio_http.configuration(selected), dict(options, site='sootio', allowed_upstreams=selected, max_checks=AHEAD_CHECKS))
        out.append(endpoint)
    return out


def windows_endpoints(profile=None):
    """Operator first in the Windows fallback; leave six seconds for Sootio."""
    import hosted_providers
    import free_http
    endpoints = configured_endpoints(profile)
    operator = [e for e in endpoints if len(e) > 2 and e[2].get('site') == '111477']
    remaining = [e for e in endpoints if e not in operator]
    reserve = 6 if free_http.p2p_state(profile) != 'unknown' and any(
        len(e) > 2 and e[2].get('site') == 'sootio' and hosted_providers.is_on('sootio', profile)
        and not saved_rest(state_path(profile), e[0]) and _rest.get(e[0], 0) <= time.monotonic()
        for e in remaining) else 0
    return [(e[0], e[1], dict(e[2], reserve_after=reserve)) for e in operator] + remaining


def used_up(options, resting):
    """True when this rest is the site's own number of requests for today (endpoint_probe, 1027): it ends one minute after midnight UTC."""
    return bool(resting and options.get('plan_limit_reset_utc') and abs((wall() + resting) % 86400 - 60) < 5)


def day_over(response, options):
    """The site's own number of requests for today is spent, for everybody (Cloudflare 1027): the answer with the wait until one minute after midnight UTC; any other answer as it is."""
    body = response.get('body') or ''
    if not (options.get('plan_limit_reset_utc') and response.get('status') == 429 and re.search(r'\b1027\b', body) and 'plan limit' in body.lower()
            and not (response.get('headers') or {}).get('retry-after')):
        return response
    return dict(response, headers=dict(response.get('headers') or {}, **{'retry-after': str(min(MAX_REST_SECONDS, int(86400 - wall() % 86400) + 60))}))


def first_today(store, base, seconds, options, say):
    """One log line a day: at what local time the site's day was first found spent (Sir, 2026-12-31, to learn the pattern)."""
    if not used_up(options, seconds):
        return
    def note(record, now):
        day, record['spent'] = record.get('spent'), int(now // 86400)
        return day != record['spent']
    if not store or _update(store, base, note):
        clock_ = lambda when: time.strftime('%H:%M', time.localtime(when))
        say('%s used up for today, first met at %s local time, back at %s' % (options.get('site') or 'a site', clock_(wall()), clock_(wall() + seconds)))


def word_for(verified, listed, dropped, notes, resting, options):
    """What the source journal says about this search, or '' for nothing: how the site did, never what we did ourselves."""
    import source_contract as contract
    if verified:
        return contract.OK
    if resting:
        return contract.USED_UP if used_up(options, resting) else contract.REFUSED
    if listed:      # it answered and was read; its files did not open
        return contract.TIMEOUT if dropped and all('timeout' in why.lower() for why in dropped) else contract.EMPTY
    if 'layout' in notes:
        return contract.UNSUPPORTED
    if 'status' in notes:
        return contract.OFFLINE
    if 'total timeout' in notes:
        return contract.TIMEOUT
    if {'budget', 'canceled', 'unsupported'} & set(notes):      # our own limit, or a title we have no number for
        return ''
    return contract.EMPTY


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
                    atomic_replace(part, store)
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

def short_name(host):
    """A host's bare name for the log ('pixeldrain'), never its address."""
    return (str(host or '').split('.')[-2:] or [''])[0]


class FileHosts(object):
    """One search's file hosts that said no: a 403, a 429 or a bot check, never a dead link or a fault of the server. Such a host is asked nothing more for an hour, and for a day when it refuses again within the day (Sir, 2026-12-31: respect every limit).
    One that answers a 403 but serves another file in the same search refuses single files only: it goes on. `own`: Sootio itself, whose 429 has its own rule (rest_endpoint). Kept in the saved file, so the next play knows; a check that is left out costs no request."""
    HOUR, DAY, RESTS = 3600, 86400, 'its host rests'

    def __init__(self, probe, store, say, clock=time.monotonic, own=''):
        self.ask, self.store, self.say, self.clock, self.own, self.good, self.limited, self.lock = probe, store, say, clock, own, set(), set(), threading.Lock()

    def key(self, host):
        from stream_recovery import host_of as family
        return 'file host ' + (family('https://%s/' % host) or host)

    def __call__(self, url, *args, **options):
        host = host_of(url)
        key = self.key(host)
        if key not in self.good and (_rest.get(key, 0) > self.clock() or saved_rest(self.store, key)):
            raise Rejected(self.RESTS)
        response = self.ask(url, *args, **options)
        status = response.get('status') or 0
        if status == 429 or 'cf-mitigated' in (response.get('headers') or {}):
            if host != self.own:
                self.refused(key, host, limited_for(response) or 0)
        elif status == 403:
            self.refused(key, host)
        elif 200 <= status < 400:
            self.serves(key)
        return response

    def refused(self, key, host, asks=None):
        """`asks`: the seconds it asks for itself (a 429, a bot check); None: a 403."""
        with self.lock:
            if asks is not None:
                self.good.discard(key)
                self.limited.add(key)
            if key in self.good or _rest.get(key, 0) > self.clock():      # the second of two checks that ran side by side is no second refusal
                return

            def note(record, now):
                before = [at for at in record.get('refused') or [] if 0 <= now - at < self.DAY]
                seconds = self.DAY if before else max(self.HOUR, min(asks or 0, self.DAY))
                record['refused'], record['rest'] = (before + [now])[-5:], [now, seconds]
                return seconds
            seconds = (_update(self.store, key, note) if self.store else None) or self.HOUR
            with _lock:
                _rest[key] = self.clock() + seconds
        self.say('file host %s refused; nothing more is asked there for %s' % (short_name(host), 'a day' if seconds == self.DAY else 'an hour' if seconds == self.HOUR else '%d minutes' % (seconds // 60)))

    def serves(self, key):
        with self.lock:
            if key in self.good or key in self.limited:
                return
            self.good.add(key)
            with _lock:
                rested = _rest.pop(key, None)

            def note(record, now):
                record.pop('rest', None)
                record['refused'] = (record.get('refused') or [])[:-1]
            if rested and self.store:
                _update(self.store, key, note)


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
    kept, owners = [], {}
    for item in list(native or []) + list(extra or []):
        keys = identity_keys(item)
        matches = [row for row in kept if any(owners.get(key) is row for key in keys)]
        if matches:
            owner = matches[0]
            merged = matches + [item]
            owner['source_services'] = sorted({str(service) for row in merged for service in
                (list(row.get('source_services') or []) + ([row['site']] if row.get('site') else []))})
            owner['http_upstreams'] = sorted({value for row in merged for value in sootio_http.sources(row)})
            for row in matches[1:]:
                kept.remove(row)
            for key, previous in list(owners.items()):
                if any(previous is row for row in matches):
                    owners[key] = owner
        else:
            owner = item
            kept.append(owner)
        for key in keys:
            owners[key] = owner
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
        response = urllib.request.build_opener(_NoRedirect).open(web_name.request(url, headers=asked), timeout=timeout)
        out['status'] = response.status
        out['headers'] = dict((k.lower(), v) for k, v in response.getheaders())
        front = response.read(read)
        out['body'] = front.decode('utf-8', 'replace')
        if out['status'] == 206 and read > 1:      # what the file says about itself comes with the same answer
            import hosted_length
            out['head'] = hosted_length.head_of(response, front)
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
    def __init__(self, why, rest=None, host=''):
        Exception.__init__(self, why)
        self.why, self.rest, self.host = why, rest, host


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


def resolve(url, headers, endpoint_origin, probe=default_probe, cancel=None, allow_local=False, min_bytes=0, relay_paths=()):
    """Follow a stream URL to the file Kodi will open. -> {url, size, type, kind, hops} with kind 'direct' | 'redirect' | 'hls'; raises Rejected(why).
    The decision is made from what the server DOES: a 3xx is a redirect endpoint; media bytes from the addon's own origin are a relay (dropped); media bytes from another
    origin are the file. A web page, JSON, an error or a challenge is none of those.
    Asked with the read Kodi makes (open-ended): its answer names the size too, so a file costs one request, not two (a slow server took 5 to 8 s for both, 2026-12-30)."""
    current, hops, seen, chain = url, 0, set(), [url]
    while True:
        if cancel and cancel():
            raise Rejected('canceled')
        if not acceptable(current, allow_local):
            raise Rejected('address not https and public')
        if current in seen:
            raise Rejected('redirect loop')
        seen.add(current)
        response = probe(current, headers, 'bytes=0-', STEP_SECONDS, 2048)
        status = response.get('status') or 0
        if status == 200 and _kind_of(response).startswith(MEDIA_TYPES) and not (response.get('body') or '').startswith('#EXTM3U'):      # it plays, but does it answer for a part of the file?
            response = probe(current, headers, 'bytes=0-0', STEP_SECONDS, 2048)
            status = response.get('status') or 0
        if response.get('cooldown_seconds'):
            raise Rejected('host cooldown', rest=response['cooldown_seconds'], host=host_of(current))
        if 'cf-mitigated' in (response.get('headers') or {}):
            raise Rejected('challenge', rest=limited_for(response), host=host_of(current))
        if status == 429 or (status == 503 and (response.get('headers') or {}).get('retry-after')):
            raise Rejected('limited %d' % status, rest=limited_for(response), host=host_of(current))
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
            raise Rejected('refused %d by %s' % (status, short_name(host_of(current))))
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
        own_relay = origin_of(current) == endpoint_origin
        if own_relay and not any(urllib.parse.urlsplit(current).path.startswith(path) for path in relay_paths):
            raise Rejected('relay')      # the addon's own server is carrying the bytes
        if size < min_bytes:
            raise Rejected('too small')
        return {'url': current, 'size': size, 'type': kind or 'video/octet-stream', 'kind': 'relay' if own_relay else 'redirect' if hops else 'direct', 'hops': hops, 'head': response.get('head'), 'chain': chain}


def endpoint_probe(probe, options, cancel=None, deadline=None, clock=time.monotonic):
    """Enforce the shared play deadline and the endpoint's conservative quota policy.
    A documented daily-plan failure rests 111477 until the next UTC reset plus
    one minute. That is a local policy, not a claim the server sent Retry-After.
    The original response and its headers are never mutated.
    """
    def checked(url, headers=None, byte_range=None, timeout=STEP_SECONDS, read=1):
        if (cancel and cancel()) or (deadline is not None and clock() >= deadline):
            return {'status': 0, 'headers': {}, 'body': '', 'error': 'stopped'}
        import hosted_service_address
        limit = SOOTIO_STEP_SECONDS if options.get('site') == 'sootio' and host_of(url) in hosted_service_address.HOSTS else STEP_SECONDS
        if limit > STEP_SECONDS:
            timeout = max(timeout, limit)
        if deadline is not None:
            timeout = min(timeout, max(0.001, deadline - clock()))
        import hosted_sources
        wait = hosted_sources.file_host_wait(url)
        if wait:
            return {'status': 0, 'headers': {}, 'body': '', 'error': 'host-cooldown', 'cooldown_seconds': wait}
        def transport(asked, headers=None, byte_range=None, timeout=timeout):
            return probe(asked, headers, byte_range, timeout, max(read, 8192) if options.get('plan_limit_reset_utc') else read)
        try:
            response = hosted_sources.bounded_fetch(transport, cancel,
                deadline if deadline is not None else clock() + timeout, clock, step_cap=limit)(url,
                    headers=headers, byte_range=byte_range, timeout=timeout)
        except hosted_sources.Stop:
            return {'status': 0, 'headers': {}, 'body': '', 'error': 'stopped'}
        if cancel and cancel():      # an answer that came inside the limit is used (bounded_fetch refuses a later one)
            return {'status': 0, 'headers': {}, 'body': '', 'error': 'stopped'}
        response = day_over(response, options)
        wait = limited_for(response)
        if wait:
            hosted_sources.wait_for_file_host(url, wait)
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
            # A film's page names it too, and that page is read (and kept a week) at the start of every play for the film's length.
            found = source_match.tmdb_get('/movie/%s' % tmdb if kind == 'movie' else '/tv/%s/external_ids' % tmdb, {}, source_match.tmdb_key())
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
    return requests_left(store, base, budget) > 0


def requests_left(store, base, budget):
    """How many requests could still be taken now (nothing is taken here)."""
    used = len([t for t in budget.times if budget.clock() - t < budget.window])
    record = _load(store).get(_key(base)) if store else None
    try:
        used = max(used, len([t for t in record.get('asked') or [] if -CLOCK_SLACK <= wall() - t < budget.window]))
    except Exception:      # noqa: BLE001 - nothing saved, or not readable
        pass
    return budget.limit - used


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


def _releases_number(request):
    """anime_match.release_number for the request, or None."""
    try:
        import anime_match
        return anime_match.release_number(request.get('expected'), int(request['season']), int(request['episode']))
    except Exception:
        return None


def ask(endpoint, request, fetch, cancel=None, clock=time.monotonic, sleep=time.sleep, policy=None, say=None, allow_local=False, store='', identify=None, until=None):
    """-> (candidates, notes) from one endpoint. Stream request(s) inside one total timeout. Never raises. `fetch(url, headers=, timeout=)` is hosted_sources.default_fetch-shaped."""
    import hosted_sources
    import stremio_addon
    base, config = endpoint[:2]
    options = endpoint[2] if len(endpoint) > 2 else {}
    full_http = base == CANDIDATE[0] or options.get('site') == 'sootio'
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
    notes, candidates, empty = [], [], False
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
        response = fetch(asked, headers={'Accept': 'application/json'}, timeout=max(.001, min(SOOTIO_LIST_SECONDS if full_http else STEP_SECONDS, deadline - clock())))
        if (cancel and cancel()) or clock() >= deadline:
            return [], ['canceled' if cancel and cancel() else 'total timeout']
        response = day_over(response, options)
        status = response.get('status') or 0
        if status in (401, 403, 429, 503) or hosted_sources.challenged(response) or (response.get('headers') or {}).get('retry-after'):
            seconds = retry_after(response.get('headers')) or REST_SECONDS      # the endpoint's own Retry-After when it gave one
            rest_endpoint(base, seconds, clock, store)
            say('endpoint refused or limited (%s); resting %d s, no retry' % (status or 'no answer', seconds))
            first_today(store, base, seconds, options, say)
            return [], ['refused']
        if status != 200:
            say('endpoint status %s' % (status or '%s%s' % (response.get('error') or 'none', ' (%s)' % response['reason'] if response.get('reason') else '')))
            notes.append('status')
            if full_http and response.get('reason') in ('secure connection broken off', 'connection reset'):
                rest_endpoint(base, REST_SECONDS, clock, store)      # it never got as far as an answer: left alone for a while, the server after it gets the time
                say('resting %d s' % REST_SECONDS)
            break
        try:
            parsed, skipped = stremio_addon.parse_streams(response.get('body') or '', request, 'addon', allow_not_web_ready=True,
                max_streams=sootio_http.MAX_ROWS if full_http else stremio_addon.MAX_STREAMS)
        except stremio_addon.AddonError as error:
            say('answer not usable (%s)' % error.kind)
            notes.append('layout')
            break
        notes.append('skipped ' + ','.join('%s=%d' % kv for kv in sorted(skipped.items())) if skipped else 'none skipped')
        if parsed:
            candidates = sootio_http.select(merge([], parsed)) if full_http else parsed
            break
        remaining = (response.get('headers') or {}).get('ratelimit-remaining')
        empty = not (remaining is not None and str(remaining).isdigit() and int(remaining) < policy.min_remaining)      # answered, nothing, and room to ask
        if attempt >= policy.attempts:
            break
        if remaining is not None and str(remaining).isdigit() and int(remaining) < policy.min_remaining:
            say('empty answer, not retried (rate headers low)')
            break
        if not _sleep_checked(policy.gap, cancel, sleep, clock, deadline) or clock() >= deadline:
            break
        say('empty answer, one more ask')
    other = _releases_number(request) if empty and not candidates else None
    if other and clock() < deadline and not (cancel and cancel()):      # releases may give this season another number (Bleach 17): one more question
        say('nothing under that number, asking once more as season %d episode %d' % other)
        candidates, again = ask(endpoint, dict(request, season=other[0], episode=other[1]), fetch, cancel, clock, sleep, Policy(total=policy.total), say,
                                allow_local, store, None, deadline)
        return candidates, notes + again
    return candidates[:sootio_http.MAX_CANDIDATES if full_http else MAX_STREAMS], notes


def picker_candidates(found):
    """The verified results as the existing picker's candidates (provider_fallback.picker_items): sizes in gigabytes, the file address and its headers kept."""
    return [{'name': item.get('name') or 'Addon stream', 'quality': item.get('quality') or '', 'size': (item.get('size') or 0) / float(1 << 30), 'url': item['url'],
             'headers': dict(item.get('headers') or {}), 'provider': 'addon', 'info': 'addon', 'cached': True, 'subtitles': list(item.get('subtitles') or [])} for item in found or []]


LINES = {'2160p': 2160, '4k': 2160, '1440p': 1440, '1080p': 1080, '720p': 720, '480p': 480}
HEAVY_GB = 15.0      # a free host gives about 20 Mbit/s: a bigger file stops and starts, so it comes after the lighter ones


def best_first(candidates):
    """The best picture first; the server's own order between equals. Too heavy for a free host (or 2160p with no size named): after the others, never left out."""
    import release_kind

    def place(item):
        lines, size = LINES.get(str(item.get('quality') or '').lower(), 0), item.get('size') or 0
        return (release_kind.stereo(item), size > HEAVY_GB or (lines >= 2160 and not size), -lines)      # two pictures in one: last
    return sorted(candidates, key=place)


def within(candidates, most):
    """-> (the ones to check, at most `most`, in their order; the rest). No quality takes more than half of the places while another one waits."""
    import own_pipeline
    taken, count = set(), {}
    for half in (True, False):
        for number, item in enumerate(candidates):
            key = own_pipeline.bucket_of(item.get('quality') or 'sd')
            if number not in taken and len(taken) < most and not (half and count.get(key, 0) >= most // 2):
                taken.add(number)
                count[key] = count.get(key, 0) + 1
    return [item for n, item in enumerate(candidates) if n in taken], [item for n, item in enumerate(candidates) if n not in taken]


def known_by(candidate):
    """What a listed file is known by in the next search: its address may be another one then."""
    return '%s|%s|%s' % (candidate.get('name') or candidate.get('url'), candidate.get('quality') or '', candidate.get('size') or '')


AHEAD_CHECKS = 8          # files of Sootio's list looked at for an open page or the next episode, and for a Play: when none opened all 26 were asked (Sir, 2026-12-31: respect every limit;
PLAY_CHECKS = 12          # in that day's logs a film's files were there after 3 to 5)
VERIFY_WORKERS = 3      # candidates checked at once (each check is a real round trip: the first answer decides, so they are not made one after another)


SOOTIO_SECONDS = 4.0      # at least this much for its list while another server waits behind it
NEXT_SECONDS = 6.0        # what is kept for that server; the rest of the time is Sootio's (one request, so STEP_SECONDS at most)
ONLY_WORKERS = 5          # the same for a lost stream: the screen is dark, and only the files of its one quality are looked at (laptop, 2026-12-31: 23.5 s, nine files of all qualities)
NOT_ITS_FAULT = ('stopped', 'canceled', 'left out', 'host cooldown', 'limited', FileHosts.RESTS)      # why a check ended without a word about the file
SLOW_SECONDS = 3.0        # a source whose links have been open this long without an answer no longer holds every place
SPARE_SECONDS = 8.0      # the one more look at an unchecked candidate, when the file handed over does not open
GRACE_SECONDS = 1.5      # after the best verified file is known: how long the checks already running may still finish


def verify(candidates, origin, probe, cancel, allow_local, floor, want, dropped, workers=VERIFY_WORKERS, on_limited=None, untried=None, request=None,
           relay_paths=None, permitted=None, isolate_limits=False, on_source_limited=None, checking=None, alone=False):
    """-> the verified results, best (first-ranked) first, at most `want`. The candidates are checked `workers` at a time and the answer is released as soon as the best one that
    verified is known: every candidate ranked above it has finished (failed), so the order of quality is the one the sequential check gave, only sooner. A cancel returns what is
    verified so far. Worker threads are daemons that stop picking up work once the answer is out; `dropped` counts the reasons for the ones that failed.
    A candidate refused because the host is LIMITING us (Rejected.rest: a 429, a busy 503, a challenge) ends the checks of every candidate of this endpoint at once: `on_limited(seconds)`
    is told (it rests the endpoint), no further candidate is started; the ones already in flight finish.
    `checking(candidate)`: told which ones are looked at now (the card shows their boxes at once, hosted_shelf.offer), and `checking(candidate, True)`
    when it is no file. A good one is handed over by the caller.
    `alone`: a server that wants one request at a time (111477): the next file waits for the first, however long that takes. Laptop, 2026-12-30: the second request, 3 s after the
    first, was answered with a 429, and the first file, still being checked, was given up for it."""
    import threading
    import hosted_shelf
    import own_pipeline
    cond = threading.Condition()
    total = len(candidates)
    if not total:
        return []
    count = max(1, min(workers, total))
    from stream_recovery import host_of as family
    leave = frozenset((request or {}).get('leave_hosts') or ())      # hosts a lost stream may not come from again
    state = {'stop': False, 'active': 0, 'blocked_sources': set(), 'slow': set(), 'extra': 0}
    began = {}      # candidate number -> when its check started
    groups = [tuple(sootio_http.sources(item)) or (host_of(item.get('url')),) for item in candidates]
    results = [None] * total      # None: not done yet, False: refused, a dict: verified

    def wished(number):
        """Somebody has tapped this candidate's quality and waits for it."""
        wish = hosted_shelf.wish(checking)
        return bool(wish) and bool(candidates[number].get('quality')) and own_pipeline.bucket_of(candidates[number]['quality']) == wish

    def decided():
        """True when the best verified candidate is known: all the ones ranked above it have finished."""
        if any(item and wished(number) for number, item in enumerate(results)):
            return True
        for number, item in enumerate(results):
            if item is None and state['stop'] and number not in began:
                continue      # passed over (its source keeps us waiting) and no longer looked at
            if item is None and state['stop'] and time.monotonic() - began[number] >= SLOW_SECONDS:
                continue      # a good file is known: it does not wait out a better-ranked link that stays silent (GRACE_SECONDS is still given)
            if item is None:
                return False
            if item:
                return True
        return True      # everything finished, nothing verified

    def take():
        """The next one to check: the best left, but one of a source that keeps us waiting only when the others have none."""
        left = [number for number in range(total) if number not in began]
        left.sort(key=lambda number: not wished(number))
        index = next((number for number in left if not set(groups[number]) & state['slow']), left[0] if left else None)
        if index is not None:
            began[index] = time.monotonic()
            state['active'] += 1
            if checking:
                checking(candidates[index])
        return index

    def make_room():
        """Every place is held by sources that do not answer while another one waits: one more place for that one (at most as many as there are)."""
        now = time.monotonic()
        busy = [number for number in began if results[number] is None]
        waiting = [number for number in busy if now - began[number] >= SLOW_SECONDS]
        for number in waiting:
            state['slow'].update(groups[number])
        if alone or state['stop'] or not waiting or len(waiting) < len(busy) or state['extra'] >= count:
            return
        lingering = min(now - began[number] for number in waiting) >= 2 * SLOW_SECONDS      # all of them for long: also one more of the same source (Inception, 2026-12-31: three links held the places for 8 s each, nothing in 23 s)
        if any(number not in began and (lingering or not set(groups[number]) & state['slow']) for number in range(total)):
            state['extra'] += 1
            index = take()
            try:
                threading.Thread(target=work, args=(index,), daemon=True).start()
            except RuntimeError:      # no more threads: it waits like before
                began.pop(index)
                state['active'] -= 1
                state['extra'] = count

    def work(index):
        while True:
            candidate = candidates[index]
            why, limit_seen, limit_host = '', None, ''
            group = sootio_http.sources(candidate)

            def stopped():
                with cond:
                    blocked = bool(set(group) & state['blocked_sources'])
                return bool((cancel and cancel()) or blocked or (permitted and not permitted(candidate)))

            def checked_probe(*args, **kwargs):
                if stopped():
                    return {'status': 0, 'headers': {}, 'body': '', 'error': 'stopped'}
                return probe(*args, **kwargs)
            try:
                if stopped():
                    raise Rejected('stopped')
                paths = relay_paths(candidate) if relay_paths else ()
                extra = {'relay_paths': paths} if paths else {}
                transport = checked_probe if permitted or isolate_limits else probe
                found = resolve(candidate['url'], candidate.get('headers') or {}, origin, transport, stopped, allow_local, floor, **extra)
                if stopped():
                    raise Rejected('stopped')
                if family(found['url']) in leave:
                    raise Rejected('left out')
                import hosted_memory
                if hosted_memory.unopened({'file': found}):
                    raise Rejected('Kodi could not open it')
                if request and request.get('to_save'):
                    import hosted_download
                    if hosted_download.unsavable(request, {'url': found['url'], 'head': found.get('head')}):
                        raise Rejected('left out, no film file')
                if request:      # the file's own name, at the end of the way: an add-on may list an extra under the film's title
                    import stremio_filters
                    wrong = stremio_filters.non_feature_reason({'name': urllib.parse.unquote(urllib.parse.urlsplit(found['url']).path.rsplit('/', 1)[-1])}, request)
                    if not wrong:
                        import hosted_length
                        wrong = hosted_length.another(found.get('head'), request)
                    if wrong:
                        raise Rejected('another video: ' + wrong)
                if stopped():
                    raise Rejected('stopped')
                item = {'url': found['url'], 'headers': dict(candidate.get('headers') or {}), 'size': found['size'], 'type': found['type'], 'kind': found['kind'],
                        'quality': candidate.get('quality') or '', 'name': candidate.get('name') or '', 'site': 'addon',
                        'subtitles': list(candidate.get('subtitles') or []), 'web_ready': candidate.get('web_ready', True), 'chain': found.get('chain') or []}
                import hosted_length
                item.update(hosted_length.index_of(found.get('head') or b'', found['size']))
                if candidate.get('http_upstreams'):
                    item['http_upstreams'] = sootio_http.sources(candidate)
            except Rejected as error:
                item, why = False, error.why
                limit_seen, limit_host = error.rest, error.host
            except Exception as error:      # noqa: BLE001 - one bad candidate is a refused one, not a failed scan
                item, why = False, 'error ' + type(error).__name__
            if item is False and not why.startswith(NOT_ITS_FAULT) and not (cancel and cancel()):
                import hosted_memory
                hosted_memory.note(known_by(candidate), silent=why.startswith('error ') or why.startswith('not media (') and not why[11:12].isdigit())      # no status: nobody answered
            with cond:
                results[index] = item
                state['active'] -= 1
                if item is False:
                    dropped[why] = dropped.get(why, 0) + 1
                    if checking:
                        checking(candidates[index], True)
                    if 'timeout' in why.lower():
                        state['slow'].update(groups[index])
                if limit_seen is not None:
                    isolated = isolate_limits and group and limit_host != host_of(origin)
                    if isolated:
                        state['blocked_sources'].update(group)
                    else:
                        state['limited'] = max(state.get('limited') or 0, limit_seen)
                        state['stop'] = True
                    try:
                        if isolated and on_source_limited:
                            on_source_limited(candidate, limit_seen)
                        elif on_limited:
                            on_limited(limit_seen)
                    except Exception:
                        pass
                if item or decided():
                    # A lower-ranked verified file is enough to stop new work.
                    # Already-running higher-ranked checks still decide the order.
                    state['stop'] = True
                cond.notify_all()
                if state['stop'] or (cancel and cancel()):
                    return
                index = take()
                if index is None:
                    return

    with cond:
        threads = [threading.Thread(target=work, args=(take(),), daemon=True) for _ in range(count)]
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
            make_room()
            cond.wait(0.1)
        state['stop'] = True
        if untried is not None:
            untried.extend(candidates[number] for number in range(total) if number not in began)      # listed, never looked at
        return [results[number] for number in sorted(range(total), key=lambda number: not wished(number)) if results[number]][:want]


def _beside(alone, first, rest, cancel, clock, notes, say):
    """Sootio, which a phone asks first, has all the time that is left; when it has named nothing after SOOTIO_SECONDS the servers after it are asked beside it, and the first file
    counts. -> the files, or None when no thread could be had (then one after another)."""
    turn, over, named = threading.Condition(), threading.Event(), threading.Event()
    answers, own_notes = {}, {}
    stopped = lambda: over.is_set() or bool(cancel and cancel())

    def go(name, some, listed=None):
        def work():
            try:
                found = alone(some, stopped, own_notes[name], listed)
            except Exception:      # noqa: BLE001 - scan() never raises; a side that ended must be seen to have ended
                found = []
            with turn:
                answers[name] = found
                turn.notify_all()
        own_notes[name] = {'checking': notes['checking']} if (notes or {}).get('checking') else {}
        threading.Thread(target=work, name='kodi-outside-' + name, daemon=True).start()
    try:
        go('first', [first], named)
    except RuntimeError:
        return None
    began, second = clock(), False
    with turn:
        while not stopped():
            won = next((name for name in ('first', 'rest') if answers.get(name)), None)
            if won or ('first' in answers and 'rest' in answers):
                break
            if not second and ('first' in answers or (not named.is_set() and clock() - began >= SOOTIO_SECONDS)):
                second = True
                if 'first' not in answers:
                    say('nothing named after %d s, the next server is asked beside it' % SOOTIO_SECONDS)
                try:
                    go('rest', rest)
                except RuntimeError:      # no thread to spare: it is asked when Sootio has ended
                    second = 'first' in answers
                    if second:
                        answers['rest'] = None      # told apart below
                        break
            turn.wait(.05)
        over.set()
        won = next((name for name in ('first', 'rest') if answers.get(name)), None)
        late = answers.get('rest', ()) is None
    if notes is not None:
        for name in ('rest', 'first'):
            notes.update((key, value) for key, value in own_notes.get(name, {}).items() if key != 'spare' or name == won)
    if won:
        return answers[won]
    return alone(rest, cancel, notes if notes is not None else {}) if late and not (cancel and cancel()) else []


def scan(request, endpoints=None, fetch=None, probe=default_probe, cancel=None, log=None, clock=time.monotonic, sleep=time.sleep, policy=None, profile=None, has_debrid=None,
         allow_local=False, min_bytes=None, want=WANT, workers=VERIFY_WORKERS, deadline=None, notes=None, more=None, only_more=False, after_debrid=False, named=None):
    """-> list of verified results (each {url, headers, size, type, quality, name, site, subtitles, kind}), best first, duplicates removed. Never raises.
    No debrid sign-in, or `after_debrid`: a service was asked and had nothing. Sootio (its HTTP sources only) and 111477 run with P2P on and off, any other server with P2P off only.
    A torrent row is never used (stremio_addon.parse_streams). Unknown account/P2P state, or no endpoints: [] with no request at all. `profile`: the app's data folder (tests). has_debrid=True closes it too; False never opens it. Stops after `want` verified files.
    A request without an IMDb id gets it from TMDb just before the endpoint would be asked (imdb_from_tmdb), and never past `deadline` (a `clock` time: the end of the play's wait).
    `more` (a quality card): more(files) hands files over, -> the qualities the card still misses (hosted_shelf); then one listed file is checked for each of those.
    `only_more`: another source has the first file, so nothing is checked but the missing qualities. 111477 allows few requests and is never asked for more."""
    import free_http
    import hosted_memory
    import hosted_sources
    say = (lambda text: log('stremio: ' + text)) if log else (lambda text: None)
    try:
        state, why = (free_http.EXCLUDED, 'a debrid service is signed in') if has_debrid and not after_debrid else free_http.http_only_check(profile, after_debrid)
        endpoints = configured_endpoints(profile) if endpoints is None else endpoints
        if state == free_http.OK and not any((e[2].get('site') if len(e) > 2 else '') == 'sootio' or e[0] == CANDIDATE[0] for e in endpoints):
            import hosted_providers
            if not hosted_providers.is_on('sootio', profile):
                say('%s is off' % hosted_providers.NAMES['sootio'])
            elif not sootio_http.enabled(profile):
                say('%s: every site of it is off or resting' % hosted_providers.NAMES['sootio'])
        if state != free_http.OK:      # an unreadable state fails closed
            say('fallback off (%s)' % why)
            return []
        if after_debrid or free_http.fallback_check(profile)[0] != free_http.OK:      # P2P on, or after a debrid service: only the servers known to name web files alone
            endpoints = [endpoint for endpoint in endpoints if endpoint[0] == CANDIDATE[0]
                         or (len(endpoint) > 2 and (endpoint[2].get('p2p_allowed') or endpoint[2].get('site') == 'sootio'))]
        if stremio_111477.theirs((request or {}).get('leave_hosts')):      # it held this very film back: not asked again for it
            endpoints = [e for e in endpoints if (e[2].get('site') if len(e) > 2 else '') != '111477']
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
        def alone(some, stopped, own_notes, named=None):      # one side of the race below
            return _scan_alone(request, endpoints=some, fetch=fetch, probe=probe, cancel=stopped, log=log, clock=clock, sleep=sleep, policy=policy, profile=profile, has_debrid=has_debrid,
                        allow_local=allow_local, min_bytes=min_bytes, want=want, workers=workers, deadline=deadline, notes=own_notes, more=more, after_debrid=after_debrid, named=named)
        for number, endpoint in enumerate(endpoints):
            if (endpoint[2].get('site') if len(endpoint) > 2 else '') == 'sootio' and endpoints[number + 1:] and deadline is not None and not only_more and not AGGREGATE:
                raced = _beside(alone, endpoint, endpoints[number + 1:], cancel, clock, notes, say)
                if raced is not None:
                    return raced
            if cancel and cancel():
                return out
            if len(out) >= want or (deadline is not None and clock() >= deadline):
                break
            options = endpoint[2] if len(endpoint) > 2 else {}
            source_deadline = deadline
            if deadline is not None:
                source_deadline = deadline - max(0, min(6, float(options.get('reserve_after') or 0)))
                if clock() >= source_deadline:
                    say('out of time for this endpoint; reserved fallback remains')
                    continue
            import hosted_providers
            owned = options.get('site') if options.get('site') in ('111477', 'sootio') else 'sootio' if endpoint[0] == CANDIDATE[0] else ''
            if owned and not hosted_providers.is_on(owned, profile):
                say('%s is off' % hosted_providers.NAMES[owned])
                continue
            origin = origin_of(endpoint[0])
            until = source_deadline
            if owned == 'sootio' and endpoint is not endpoints[-1]:      # its share: a server that hangs must not use up the time of the one after it
                until = clock() + SOOTIO_SECONDS
                if source_deadline is not None:
                    left = source_deadline - clock()
                    until = min(source_deadline, clock() + max(SOOTIO_SECONDS, left - min(NEXT_SECONDS, left / 3)))
            candidates, told = ask(endpoint, request, fetch, cancel, clock, sleep, policy, say, allow_local, store, identify, until)
            if named is not None and candidates:
                named.set()
            if owned == 'sootio':
                selected = options.get('allowed_upstreams')
                filtered = []
                for candidate in candidates:
                    if not sootio_http.account_free(candidate):
                        continue
                    declared = sootio_http.sources(candidate)
                    if selected is not None and declared and not set(declared) & set(selected):
                        continue
                    if not declared and selected is not None and len(selected) == 1:
                        candidate = dict(candidate, http_upstreams=list(selected), source_attribution='isolated-configuration')
                    if sootio_http.sources(candidate) and not any(hosted_providers.is_on(sootio_http.hosted_key(k), profile) for k in sootio_http.sources(candidate)):
                        continue
                    filtered.append(candidate)
                candidates = filtered
            if owned == 'sootio' and notes is not None:
                notes['sootio_http'] = {'considered': sootio_http.counts(candidates)}
            if only_more and owned == '111477':
                continue
            if options.get('site') == '111477':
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
            import stremio_filters      # every endpoint: Sootio's "Behind the Scenes" was played as the film (Sir, build 1384)
            candidates, skipped_features = stremio_filters.primary_candidates(candidates, request)
            if skipped_features:
                say('non-feature entries skipped: ' + ', '.join('%s x%d' % kv for kv in sorted(skipped_features.items())))
            if request.get('to_save'):
                import hosted_download
                candidates = [c for c in candidates if not hosted_download.unsavable(request, c)]
            only = hosted_memory.only(request)
            if only:
                import own_pipeline
                candidates = [c for c in candidates if own_pipeline.bucket_of(c.get('quality') or 'sd') == only]
            if owned == 'sootio':
                candidates = (hosted_memory.without if request.get('second') else hosted_memory.last)(best_first(candidates), known_by)
            else:      # the site's own order, a 3D version last: 111477 stops at the first file that opens (row 129)
                import release_kind
                candidates = sorted(candidates, key=lambda c: release_kind.stereo(c, [request.get('title') or '']))
            if candidates:
                say('listed: ' + ', '.join('%s %s' % (c.get('quality') or '?', '%.1f GB' % c['size'] if c.get('size') else 'size unknown') for c in candidates[:6]))
            if options.get('max_candidates'):
                candidates = candidates[:int(options['max_candidates'])]
            listed_later, checks, ask_file = [], 0, probe
            if owned == 'sootio':
                ask_file = FileHosts(probe, store, say, clock, host_of(endpoint[0]))
                checks = int(options.get('max_checks') or PLAY_CHECKS)
                if not only_more:
                    candidates, listed_later = within(candidates, checks)
            dropped = {}
            if cancel and cancel():
                return out
            if source_deadline is not None and clock() >= source_deadline:
                continue
            def source_permitted(candidate):
                if not hosted_providers.is_on('sootio', profile):
                    return False
                upstreams = sootio_http.sources(candidate)
                return not upstreams or any(hosted_providers.is_on(sootio_http.hosted_key(key), profile)
                    and not saved_rest(store, sootio_http.limit_key(endpoint[0], key)) for key in upstreams)

            def source_limited(candidate, seconds):
                for key in sootio_http.sources(candidate):
                    rest_endpoint(sootio_http.limit_key(endpoint[0], key), seconds, clock, store)
                    hosted_providers.note_file_wait(profile, sootio_http.hosted_key(key), seconds)

            verification = {'alone': True} if owned == '111477' else {}
            if owned == 'sootio':
                verification.update(relay_paths=lambda candidate: sootio_http.relay_paths(candidate, origin),
                                    permitted=source_permitted, isolate_limits=True, on_source_limited=source_limited)
            # Three at a time, the answer released as soon as the best verified one is known (a cold title cost 33 s checked one after another, 8 of 8)
            untried = []
            limited = lambda seconds, base=endpoint[0], options=options: (rest_endpoint(base, seconds, clock, store), first_today(store, base, seconds, options, say), say(
                'used up for today by all its visitors, back at %s; no other candidate asked' % time.strftime('%H:%M', time.localtime(wall() + seconds)) if used_up(options, seconds)
                else 'endpoint limited the file request; resting %d s, no other candidate asked' % seconds))
            if only_more:
                untried = list(candidates)
            began = clock()
            verified = [] if only_more else verify(candidates, origin, endpoint_probe(ask_file, options, cancel, source_deadline, clock), cancel, allow_local, floor, max(0, want - len(out)), dropped, workers=min(max(workers, ONLY_WORKERS if only and owned == 'sootio' else 0), int(options.get('workers') or 99)),
                              on_limited=limited, untried=untried, request=request, **dict(verification, **({'checking': notes['checking']} if (notes or {}).get('checking') else {})))
            asked_for = len(candidates) - len(untried)
            untried += listed_later
            if cancel and cancel():      # only a cancel drops a verified file: one known just after the time limit is kept, and the limit still stops the next request
                return out
            site = options.get('site') or 'addon'

            def labelled(item, site=site, owned=owned):      # the switch and history names of a verified file
                item['site'] = site
                item['source_services'] = [site]
                if owned == 'sootio':
                    upstreams = sootio_http.sources(item)
                    if len(upstreams) == 1:
                        item['site'] = sootio_http.hosted_key(upstreams[0])
                return item

            for item in verified:
                labelled(item)
            if owned == 'sootio' and notes is not None:
                notes['sootio_http']['verified'] = sootio_http.counts(verified)
            if verified and untried and notes is not None:
                def spare(shut=(), rest=untried, origin=origin, options=options, limited=limited, verification=verification, labelled=labelled):      # when the file handed over does not open: one more look, at the unchecked ones only
                    left = [c for c in rest if '.'.join(host_of(c['url']).split('.')[-2:]) not in shut]
                    found = verify(left, origin, endpoint_probe(probe, options, None, clock() + SPARE_SECONDS, clock), None, allow_local, floor, 1, {}, workers=1, on_limited=limited, request=request, **verification)
                    return [labelled(dict(item)) for item in found]
                notes['spare'] = spare
            out.extend(verified)
            if cancel and cancel():
                return out
            if more and owned != '111477' and (verified or only_more):
                import own_pipeline
                import hosted_shelf
                missing, todo, checking = more(verified), list(own_pipeline.BUCKETS), (notes or {}).get('checking')
                while todo:
                    if endpoint is endpoints[-1] or out:      # nobody is asked after this one: what it may still give is known
                        hosted_shelf.say_left(checking, {key for key in todo if key in missing and any(c.get('quality') and own_pipeline.bucket_of(c['quality']) == key for c in untried)})
                    wish = hosted_shelf.wish(checking)
                    key = todo.pop(todo.index(wish) if wish in todo else 0)
                    listed = [c for c in untried if c.get('quality') and own_pipeline.bucket_of(c['quality']) == key][:min(hosted_sources.MORE_ROWS, max(0, checks - asked_for)) if owned == 'sootio' else hosted_sources.MORE_ROWS]
                    if key not in missing or not listed or (cancel and cancel()) or (source_deadline is not None and clock() >= source_deadline) or saved_rest(store, endpoint[0]):
                        continue
                    asked_for += len(listed)
                    untried[:] = [c for c in untried if all(c is not one for one in listed)]      # the spare look does not ask for them again
                    further = verify(listed, origin, endpoint_probe(ask_file, options, cancel, source_deadline, clock), cancel, allow_local, floor, 1, dropped, workers=1,
                                     on_limited=limited, request=request, **dict(verification, **({'checking': notes['checking']} if (notes or {}).get('checking') else {})))
                    if further and not (cancel and cancel()):
                        out.extend(labelled(item) for item in further)
                        missing = more(further)
            source = '111477' if owned == '111477' else 'Sootio' if owned == 'sootio' else 'addon'
            try:
                import provider_recovery
                journal = provider_recovery.Recovery(os.path.join(os.path.dirname(store), provider_recovery.FILE)) if store else provider_recovery.Recovery()
                key = '111477' if source == '111477' else 'sootio'
                resting = saved_rest(store, endpoint[0])
                outcome = word_for(verified, candidates, dropped, told, resting, options)
                if outcome and not only_more:      # asked for further qualities only: that says nothing about the source
                    journal.outcome(key, outcome, wall() + resting if resting else 0)
            except Exception:
                pass
            say('%s: %d of %d verified in %.1f s%s' % (source, len(verified), len(candidates), clock() - began, (' (dropped: ' + ', '.join('%s x%d' % kv for kv in sorted(dropped.items())) + ')') if dropped else ''))
            if out and not AGGREGATE:
                break      # fallback-only: a successful earlier endpoint costs no later request
        return merge([], out)
    except Exception as error:      # noqa: BLE001
        say('error %s' % type(error).__name__)
        return []


_scan_alone = scan      # for the two sides of _beside

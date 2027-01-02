"""Hosted sources (first cut): a movie or episode played straight from a free file host, found by reading ordinary public web pages. Kodi-free; `fetch` is injected.

Owner, 2026-12-24: "press a film without a debrid service and it scans the websites before offering P2P". No account, no VPN, no torrent traffic.
Automatic: it runs only when nobody is signed in to a streaming service (own_play.start_hosted), before the P2P offer; with one signed in nothing here is touched.
There is no setting. It is on by default; it is turned off only for testing, by env KODIIOS_HOSTED=0 (or off / false / no), or a file `hosted_sources.off` in the Kodi profile folder.

One site so far, 4KHDHub. Its chain, as measured by the 2026-12-24 probe (10 Current/4KHDHub Step 0 probe results.md):
    search page -> title page (download rows) -> gate page (a script-obfuscated redirect) -> HubCloud page -> button page -> one file host button
    -> a 1-byte Range request must answer 206 with a total size and a video/binary type. Only then is the file offered.
A row whose files are gone (Pixeldrain "not found"), or whose button is another web page, is skipped and the next row is tried.
Failures are words (`why`), never a link: addresses and tokens are not logged. A Cloudflare challenge page is not worked around: the site rests for 15 minutes.
The page shapes and the gate's hiding scheme were read from Sootio's public source (Apache-2.0) and checked on the live pages; no code is copied.
Python 3.8 (Kodi on Windows): no str.removeprefix, no dict union, no builtin generics, nothing newer than 3.8."""
import base64
import codecs
import html
import ipaddress
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import web_name

ENV = 'KODIIOS_HOSTED'
OFF_FLAG = 'hosted_sources.off'      # testing only: this file in the Kodi profile folder turns the route off
BASES = ('https://4khdhub.lol',)          # the title pages' own address; the gate and the file hosts are read from the pages, never written here
UA = web_name.NAME      # our own name, never a browser's (web_name.py)
SCAN_SECONDS = 30        # the whole scan (native sites, then the Stremio-protocol fallback), in the background, and the HARD END of the free route's wait: the card says "may take up to 30 seconds" (Sir, 2026-12-25; measured: 18 of 18 finds within 23 s)
SLOW_START_SECONDS = 10  # a server that held a film back a moment ago (request slow_hosts) is asked after the others, or this late when they are still looking
LATE_SCAN_SECONDS = 30    # the scan that follows a debrid service that had nothing: the same hard end
NONE_MEMORY_SECONDS = 600       # a clean "nothing found" is remembered this long, in memory only (never written to a file: it records what someone looked for)
HOLD_SECONDS = 25        # how long the play waits for it once the torrent search is over
LAST_START_SECONDS = 0.0   # how long our own sites go first (4 s, then 1.5 s on 2026-12-30). In no film timed that day did they have a file by then: the outside servers were asked every time,
WORTH_WAITING = 1.5        # only later. `times:` in the log counts their requests, and says when our own sites did have one within this time: then the wait would have saved them.
STEP_SECONDS = 12        # one request
MAX_ROWS = 6             # download rows tried per title
ROW_WAIT = 1.5           # seconds a row is waited for before the next one is opened beside it; a site that answers quickly is asked one row after another, as before
ROWS_AT_ONCE = 3         # rows open at the same time at most (PC, 2026-12-30: rows of 10.5 and 11.2 s used up the 30 s, two were never opened)
MORE_ROWS = 2            # rows tried for each further quality the card shows
MAX_BUTTONS = 3          # file buttons tried per row
MAX_BODY = 3 * 1024 * 1024
MIN_BYTES = 50 * 1024 * 1024      # anything smaller is not a film or an episode
SMALL_PAGE = 30000       # a challenge interstitial is small; a normal title page is far bigger
REST_SECONDS = 15 * 60
REFUSED_ROWS = 2         # rows of one play that a host leaves without an answer: the rest of the rows is not read any more
REFUSED_FILES = 4        # the same for rows whose file it refuses (403): it refuses single files and sends others to the same request (coder 3, 2026-12-31; 5 of 9 rows were never opened)
HOST_REST_SECONDS = 10 * 60      # and how long those files are passed over without a request. Only those: the host refuses single files (2026-12-31: one episode, and served the next in the same minute)
HEAVY_GB = {'movie': 15.0, 'episode': 6.0}      # bigger rows are tried last (a phone or a slow line struggles), never dropped
CHALLENGE = ('just a moment', 'cf_chl', 'cf-turnstile', 'verify_turnstile', 'challenge-platform', 'security check')
SKIP_HOSTS = ('t.me', 'google.com', 'tinyurl.com', 'one.one.one.one', 'snvhost.com', 'hdhub4u.ms', 'winexch.com')
FOREIGN = re.compile(r'(?i)\b(hindi|tamil|telugu|malayalam|kannada|bengali|punjabi|marathi|korean|japanese|chinese|french|german|spanish|russian|italian|portuguese|turkish|thai|arabic|urdu)\b')
QUALITY_ORDER = {'1080p': 0, '720p': 1, '2160p': 2, '480p': 3}

_host_rest = {}          # (file host (family), the row's gate, or the film or episode) -> time that row's file, or any file of that film or episode, may be asked for again there
_rest = {}               # site -> time it may be asked again (a challenge page was seen)
SAID_NO = ('quota', 'human check')      # refusal() words that are about us, not about one file: nothing more is asked of that host for this title (Sir's iPhone, 2026-12-31: four rows asked for a quota page)
_file_waits = {}         # file-host -> monotonic Retry-After deadline, this interpreter
_lock = threading.Lock()
_HTTP_SLOTS = threading.BoundedSemaphore(10)  # three rows, the Archive, the outside servers' list and their checks at the same time; canceled socket calls cannot grow an unbounded thread pool


class Stop(Exception):
    """The play was canceled or the time is spent."""


class Refused(Exception):
    """A Cloudflare challenge page or a refusal: not worked around, the site rests."""


def enabled(env=None, profile=None):
    """On by default (no setting). Off only when env KODIIOS_HOSTED is 0 / off / false / no, or the testing file is in the profile folder. '1' / on stay on."""
    env = os.environ if env is None else env
    value = str(env.get(ENV) or '').strip().lower()
    if value in ('0', 'off', 'false', 'no'):
        return False
    if value in ('1', 'true', 'on', 'yes'):
        return True
    try:
        return not (bool(profile) and os.path.exists(os.path.join(profile, OFF_FLAG)))
    except Exception:
        return True


def public(url):
    """Only public https addresses are ever contacted (every redirect is checked too)."""
    parts = urllib.parse.urlsplit(str(url or ''))
    host = (parts.hostname or '').lower()
    if parts.scheme != 'https' or not host or host == 'localhost' or host.endswith(('.local', '.internal')) or parts.username or parts.password:
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast)


def host_of(url):
    return (urllib.parse.urlsplit(str(url or '')).hostname or '').lower()


def file_host_wait(url):
    with _lock:
        return max(0, _file_waits.get(host_of(url), 0) - time.monotonic())


def wait_for_file_host(url, seconds):
    with _lock:
        now = time.monotonic()
        for host in list(_file_waits):
            if _file_waits[host] <= now:
                _file_waits.pop(host, None)
        if len(_file_waits) < 1024 or host_of(url) in _file_waits:
            _file_waits[host_of(url)] = max(_file_waits.get(host_of(url), 0), now + min(86400, max(1, seconds)))


def reason_of(error):
    """Why a request got no answer at all, as one fixed word: never an address."""
    import socket
    import ssl
    cause = getattr(error, 'reason', None)
    cause = cause if isinstance(cause, BaseException) else error
    if isinstance(cause, socket.gaierror):
        return 'name not found'
    if isinstance(cause, ssl.SSLCertVerificationError):
        return 'certificate'
    if isinstance(cause, ssl.SSLError):
        return 'secure connection broken off'
    if isinstance(cause, (socket.timeout, TimeoutError)):
        return 'timeout'
    if isinstance(cause, ConnectionRefusedError):
        return 'connection refused'
    if isinstance(cause, ConnectionResetError):
        return 'connection reset'
    return 'other'


def family(url):
    """The host's family: every file of one service has a sub-domain of its own."""
    return '.'.join(host_of(url).split('.')[-2:])


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not public(newurl):
            raise urllib.error.URLError('redirect to a non-public address')
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)


def default_fetch(url, headers=None, byte_range=None, timeout=STEP_SECONDS):
    """-> {status, headers (lower-case keys), body (text pages only), final, error}. Never raises. No cookies. Of a media body one byte is read, or, asked as Kodi asks (bytes=0-), its front ('head': what
    the file says about itself, hosted_length)."""
    out = {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': ''}
    if not public(url):
        out['error'] = 'blocked'
        return out
    asked = {'User-Agent': UA, 'Accept': '*/*', 'Accept-Language': 'en-US,en;q=0.5'}
    asked.update(headers or {})
    if byte_range:
        asked['Range'] = byte_range
    safe = urllib.parse.quote(url, safe=":/?&=%#@+,;~!*()'[]$")       # spaces and brackets in file names
    try:
        response = urllib.request.build_opener(_Redirects).open(web_name.request(safe, headers=asked), timeout=timeout)
        out['status'], out['final'] = response.status, response.geturl()
        out['headers'] = dict((k.lower(), v) for k, v in response.getheaders())
        kind = out['headers'].get('content-type', '')
        if byte_range or not kind.startswith(('text/', 'application/json', 'application/xhtml')):
            front = response.read(1)
            if byte_range == 'bytes=0-' and out['status'] == 206:
                import hosted_length
                out['head'] = hosted_length.head_of(response, front)
        else:
            out['body'] = response.read(MAX_BODY).decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        out['status'] = error.code
        out['headers'] = dict((k.lower(), v) for k, v in error.headers.items())
        try:
            out['body'] = error.read(2048 if byte_range else 8192).decode('utf-8', 'replace')
        except Exception:
            pass
    except Exception as error:       # noqa: BLE001
        out['error'], out['reason'] = type(error).__name__, reason_of(error)
    return out


def challenged(response):
    """Cloudflare's own header, or its interstitial: a marker word on an error status or on a small page. A big ordinary page that merely mentions a word is not one."""
    if 'cf-mitigated' in (response.get('headers') or {}):
        return True
    body = response.get('body') or ''
    if not any(mark in body.lower() for mark in CHALLENGE):
        return False
    return response.get('status') in (403, 429, 503) or len(body) < SMALL_PAGE


# ----- reading the pages (pure functions, tested on small made-up pages) -------------------------------------------------------------------

def norm(text):
    return re.sub(r'[^a-z0-9]+', ' ', html.unescape(str(text or '')).lower()).strip()


def text_of(fragment):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html.unescape(str(fragment or '')))).strip()


def parse_cards(page):
    cards = []
    for tag in re.findall(r'<a\b[^>]*movie-card[^>]*>.*?</a>', page or '', re.S):
        href = re.search(r'href="([^"]+)"', tag)
        name = re.search(r'movie-card-title[^>]*>([^<]+)<', tag)
        meta = re.search(r'movie-card-meta[^>]*>(.*?)</', tag, re.S)
        formats = text_of(' '.join(re.findall(r'movie-card-format[^>]*>(.*?)</', tag, re.S))).lower()
        if href and name:
            year = re.search(r'(\d{4})', text_of(meta.group(1)) if meta else '')
            cards.append({'href': html.unescape(href.group(1)), 'title': norm(name.group(1)), 'year': int(year.group(1)) if year else None,
                          'series': 'series' in formats or '-series-' in href.group(1)})
    return cards


def pick_card(cards, titles, year, series):
    """The one card whose title is the wanted title (not a look-alike), of the right kind, with the year within one (a card without a year passes on title alone)."""
    wanted = set(norm(t) for t in titles if norm(t))
    for card in cards:
        if card['title'] not in wanted or card['series'] != series:
            continue
        if series or not year or card['year'] is None or abs(card['year'] - int(year)) <= 1:
            return card
    return None


def _row(segment, name_hint=''):
    gate = [h for h, t in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', segment, re.S) if 'hubcloud' in t.lower()]
    if not gate:
        return None
    label = text_of(segment)
    size = re.search(r'(\d+(?:\.\d+)?)\s*(GB|MB)', label, re.I)
    gb = (float(size.group(1)) / (1024.0 if size.group(2).upper() == 'MB' else 1.0)) if size else 0.0
    quality = re.search(r'(2160p|1080p|720p|480p)', label + ' ' + name_hint)
    return {'gate': html.unescape(gate[0]), 'gb': gb, 'quality': quality.group(1) if quality else '', 'label': label[:160]}


def parse_rows(page, series, season=1, episode=1, also=None):
    """Download rows of a title page: movie rows, or the rows of one episode (S01E01 in the file name) inside their season block.
    A row that names a foreign language and not English is left out. `also`: the (season, episode) releases use where they count the season otherwise
    (anime_match.release_number); rows named that way are taken before TMDb's, which may be an older series' episode by the same number."""
    if series and also:
        rows = parse_rows(page, series, also[0], also[1])
        if rows:
            return rows
    rows = []
    if not series:
        starts = [m.start() for m in re.finditer(r'<div[^>]*class="[^"]*download-item\b', page or '')]
        for i, start in enumerate(starts):
            row = _row(page[start: starts[i + 1] if i + 1 < len(starts) else start + 6000])
            if row:
                rows.append(row)
    else:
        blocks = [m.start() for m in re.finditer(r'<div[^>]*class="[^"]*season-item\b', page or '')] or [0]
        for b, begin in enumerate(blocks):
            block = page[begin: blocks[b + 1] if b + 1 < len(blocks) else len(page)]
            heading = text_of(block[:700])
            starts = [m.start() for m in re.finditer(r'<div[^>]*class="[^"]*episode-download-item\b', block)]
            for i, start in enumerate(starts):
                segment = block[start: starts[i + 1] if i + 1 < len(starts) else start + 3000]
                if not re.search(r'S%02dE%02d(?!\d)' % (int(season), int(episode)), segment, re.I):
                    continue
                row = _row(segment, heading)
                if row:
                    row['label'] = (row['label'] + ' ' + heading)[:220]
                    rows.append(row)
    return [r for r in rows if not (FOREIGN.search(r['label']) and 'english' not in r['label'].lower())]


def order_rows(rows, series, prefer=''):
    """Best first. `prefer`: the quality kept for this season (the card's words: 4k, 1080p, 720p, sd); its rows go in front."""
    limit = HEAVY_GB['episode' if series else 'movie']
    import release_kind
    order = sorted(rows, key=lambda r: (release_kind.three_d(r.get('label')), QUALITY_ORDER.get(r['quality'], 4), 1 if r['gb'] > limit else 0, -r['gb'] if r['gb'] <= limit else r['gb']))
    if prefer:
        import own_pipeline
        order.sort(key=lambda r: own_pipeline.bucket_of(r['quality']) != prefer)
    return order


def _b64(text):
    text = str(text or '').strip()
    return base64.b64decode(text + '=' * (-len(text) % 4)).decode('utf-8', 'replace')


def decode_gate(page):
    """The gate page hides its target in script calls: s('o','..') and ck('_wp_http_N','..') values, joined, then base64, base64, rot13, base64, JSON {o: base64(url)}."""
    parts = re.findall(r"s\('o','([A-Za-z0-9+/=]+)'|ck\('_wp_http_\d+','([^']+)'", page or '')
    joined = ''.join(a or b for a, b in parts)
    if not joined:
        return ''
    try:
        data = json.loads(_b64(codecs.encode(_b64(_b64(joined)), 'rot13')))
        return _b64(data.get('o') or '').strip()
    except Exception:
        return ''


def find_button_page(page):
    found = re.search(r'https://[a-z0-9.-]+/hubcloud\.php[^\s\'"<>]*', html.unescape(page or ''))
    return html.unescape(found.group(0)) if found else ''


def host_tier(href):
    """0 for other hosts (R2, cloudflarestorage and the rest), 1 for workers.dev (it fronts Google Drive and can refuse an open-ended read), 2 for Pixeldrain (its files were gone in 11 of 11 probe tries)."""
    host = host_of(href)
    if 'pixeldrain' in host:
        return 2
    if host == 'workers.dev' or host.endswith('.workers.dev'):
        return 1
    return 0


def parse_buttons(page):
    """File buttons of the button page, best first: other hosts (R2 first) before workers.dev, Pixeldrain last; inside a host tier FSLv2, FSL, "Download File", others."""
    out = []
    for href, inner in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page or '', re.S):
        href = html.unescape(href)
        label = text_of(inner).encode('ascii', 'ignore').decode().strip()
        if not href.startswith('https://') or host_of(href) in SKIP_HOSTS or '/tg/' in href or '/drive/admin' in href or re.search(r'TBOX|Telegram', label, re.I):
            continue
        if re.search(r'FSL|PixelServer|Download File|BuzzServer|S3 |10Gbps|Server', label, re.I) or re.search(r'workers\.dev|hubcdn|r2\.dev|pixeldrain|cloudflarestorage', href):
            rank = 0 if re.search(r'FSLv?\s?2', label, re.I) else 1 if re.search(r'FSL', label, re.I) else 2 if 'Download File' in label else 4 if re.search(r'pixel', label + href, re.I) else 3
            out.append(((host_tier(href), rank), label, href))
    out.sort(key=lambda b: b[0])
    return [(label, href) for _, label, href in out]


def pixeldrain_api(url):
    import pixeldrain
    return pixeldrain.file_url(url) or url


REASONS = (('quota', r'quota|too many users|limit exceeded|download limit|bandwidth'), ('our name', r'\b1010\b|browser.s signature|user.?agent'), ('country', r'\b1009\b|country|region'),
           ('link ran out', r'expired|signaturedoesnotmatch|invalid signature|token'), ('address', r'\b100[678]\b|ip address|vpn|proxy'), ('human check', r'captcha|challenge|just a moment'),
           ('no access', r'accessdenied|access denied|forbidden|not authorized'))


def refusal(response):
    """Why a file host said no, as one fixed word for the log: never its own text."""
    if 'cf-mitigated' in (response.get('headers') or {}):
        return 'human check'
    body = str(response.get('body') or '').lower()
    return next((word for word, marks in REASONS if re.search(marks, body)), 'other' if body.strip() else 'nothing said')


REFUSED_WORD = 'the full read is refused'
REFUSALS = (REFUSED_WORD, 'no video (403)', 'no video (429)', 'no video (503)')      # what a host says when it does not serve us; a file that is gone (404) says nothing about its host


def without_hosts(fetch, hosts):
    """The same fetch for one scan, which reads no file of these hosts (family): a lost stream's third try (stream_recovery.py). Pages are read as ever."""
    hosts = frozenset(hosts or ())
    if not hosts:
        return fetch

    def read(url, *args, **kwargs):
        if kwargs.get('byte_range') and family(url) in hosts:
            return {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': 'left out'}
        return fetch(url, *args, **kwargs)
    return read


def check_file(url, referer, fetch, expect_gb=0.0, gate=None, why=None):
    """One byte, asked as a Range request: 206 with a total size, not a web page. -> {url, headers, size, type} or None.
    A direct entry point of the free HTTP pathway: with the pathway not eligible (gate False, or None and free_http.check says no) it makes no request. A Pixeldrain link is first asked the free /info answer."""
    import free_http
    import pixeldrain
    if not free_http.allowed(gate):
        return None
    asked = pixeldrain_api(url)
    host = host_of(asked)
    with _lock:
        if _file_waits.get(host, 0) > time.monotonic():
            return None

    def read_file(byte_range):
        response = fetch(asked, headers=dict(headers, Accept='*/*'), byte_range=byte_range)
        status = response.get('status') or 0
        if status in (403, 429, 503):
            import stremio_source
            wait = stremio_source.retry_after(response.get('headers'))
            if wait or status == 429:
                with _lock:
                    _file_waits[host] = time.monotonic() + (wait or REST_SECONDS)
        return response
    headers = {'Referer': referer, 'User-Agent': UA}
    info = None
    if pixeldrain.is_pixeldrain(url):
        info = pixeldrain.known(url, fetch, headers={'Referer': referer, 'User-Agent': UA})
        if info['state'] == pixeldrain.FAIL:
            return None      # the free /info answer says gone, walled by a captcha, refused, or not a video: no byte is asked
        if info['state'] == pixeldrain.OK and expect_gb and not (0.5 * expect_gb <= info['size'] / float(1 << 30) <= 2.0 * expect_gb):
            return None
    response = read_file('bytes=0-0')
    kind = (response.get('headers') or {}).get('content-type', '').split(';')[0].strip().lower()
    total = re.search(r'/(\d+)$', (response.get('headers') or {}).get('content-range', ''))
    size = int(total.group(1)) if total else 0
    why = [] if why is None else why      # one plain word per refused file, for the log
    if response.get('status') != 206 or size < MIN_BYTES or kind.startswith('text/') or 'json' in kind:
        why.append('no answer (%s)' % (response.get('reason') or response['error']) if response.get('error') else 'no video (%s)' % (response.get('status') or 0) + (': ' + refusal(response) if response.get('status') == 403 else ''))
        return None
    if info and info['state'] == pixeldrain.OK and info['size'] != size:
        return None      # /info and the file disagree about its size: not a file to trust
    gb = size / float(1 << 30)
    if expect_gb and not (0.5 * expect_gb <= gb <= 2.0 * expect_gb):
        why.append('other size')
        return None      # the row said one size and the file is another: not what the page promised
    # Kodi opens a file with an open-ended "bytes=0-" request, not "bytes=0-0". Some hosts (workers.dev fronts Google Drive) answer the bounded
    # read and refuse the open one with a quota page, so the open read is checked too (one byte is read, never more).
    opened = read_file('bytes=0-')
    opened_kind = (opened.get('headers') or {}).get('content-type', '').split(';')[0].strip().lower()
    if opened.get('status') not in (200, 206) or opened_kind.startswith('text/') or 'json' in opened_kind or opened_kind.startswith('application/xhtml'):
        why.append(REFUSED_WORD + ' (%s)' % (opened.get('status') or opened.get('reason') or opened.get('error') or 0) + (': ' + refusal(opened) if opened.get('status') == 403 or opened_kind.startswith('text/') else ''))
        return None
    import hosted_length
    index = hosted_length.index_of(opened.get('head') or b'', size)      # here, for every source: the Archive's own files never had it (18 s to the picture, laptop 2026-12-31)
    return dict({'url': asked, 'headers': headers, 'size': size, 'type': kind}, **dict({'head': opened['head']} if opened.get('head') else {}, **index))


# ----- the scan ---------------------------------------------------------------------------------------------------------------------------

def play_url(found):
    """The address Kodi opens: the file plus the same two headers the check used, so the file Kodi asks for is the file that was verified."""
    headers = sorted((found.get('headers') or {}).items())
    if not headers:
        return found['url']      # a file that needs no header opens as its plain address (no trailing bar)
    return found['url'] + '|' + '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in headers)


def wanted(request):
    series = request.get('media_type') != 'movie'
    exp = request.get('expected') or {}
    titles = list(exp.get('titles') or [])
    if not titles:
        titles = [request.get('show_title') or request.get('title') if series else request.get('title')] + list(request.get('aliases') or [])
    titles = [t for t in titles if norm(t)][:5]
    year = request.get('year') if not series else None
    if not titles or (not series and not year):
        return None
    try:
        season, episode = int(request.get('season') if request.get('season') is not None else exp.get('season')), int(request.get('episode') if request.get('episode') is not None else exp.get('episode'))
    except (TypeError, ValueError):
        season = episode = 0
    if series and not (season >= 0 and episode > 0):
        return None
    also = None
    if series:
        try:
            import anime_match
            also = anime_match.release_number(exp, season, episode)
        except Exception:
            also = None
    return {'series': series, 'titles': titles, 'year': year, 'season': season, 'episode': episode, 'also': also}


def _guard(cancel, deadline, clock):
    if (cancel and cancel()) or clock() >= deadline:
        raise Stop()


def bounded_fetch(fetch, cancel, deadline, clock=time.monotonic, step_cap=STEP_SECONDS):
    """Bound one logical HTTP call and ignore late replies; no follow-up on Stop.

    A socket/DNS call can outlive its timeout. The caller stops waiting at its
    deadline; the daemon can only finish that in-flight call, not another step.
    """
    if isinstance(getattr(fetch, 'hosted_deadline', None), (int, float)) and callable(getattr(fetch, 'hosted_inner', None)):
        deadline = min(deadline, fetch.hosted_deadline)
        prior = fetch.hosted_cancel
        cancel = (lambda asked=cancel, before=prior: bool((asked and asked()) or (before and before())))
        fetch = fetch.hosted_inner

    def bounded(url, **options):
        _guard(cancel, deadline, clock)
        left = deadline - clock()
        timeout = min(step_cap, float(options.get('timeout') or step_cap), left)
        options['timeout'] = max(.001, timeout)
        wall_end, step_end = time.monotonic() + left, time.monotonic() + timeout
        done, result = threading.Event(), {}
        slots = _HTTP_SLOTS
        if not slots.acquire(False):
            return {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': 'Busy'}

        def work():
            try:
                _guard(cancel, deadline, clock)
                result['value'] = fetch(url, **options)
            except Exception as error:
                result['error'] = error
            finally:
                result['at'], result['wall'] = clock(), time.monotonic()      # when the answer came
                slots.release()
                done.set()
        try:
            threading.Thread(target=work, name='hosted-http-step', daemon=True).start()
        except Exception:
            slots.release()
            raise
        while not done.wait(.02):
            if done.is_set():
                break
            _guard(cancel, deadline, clock)
            if time.monotonic() >= wall_end:
                raise Stop()
            if time.monotonic() >= step_end:
                return {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': 'TimeoutError'}
        # Judged by when the answer came, not by when this thread got round to it: one that came inside the limit is never thrown away.
        if (cancel and cancel()) or result['at'] >= deadline or result['wall'] >= wall_end:
            raise Stop()
        if result['wall'] >= step_end:
            return {'status': 0, 'headers': {}, 'body': '', 'final': url, 'error': 'TimeoutError'}
        if 'error' in result:
            raise result['error']
        return result['value']
    bounded.hosted_inner, bounded.hosted_deadline, bounded.hosted_cancel = fetch, deadline, cancel
    return bounded


def _get(fetch, url, cancel, deadline, clock, **kw):
    _guard(cancel, deadline, clock)
    response = bounded_fetch(fetch, cancel, deadline, clock)(url, **kw)
    if challenged(response):
        raise Refused()
    return response


class Moved(Exception):
    """The address or the layout did not answer (search or title page failed, or no cards at all): look for the site again, once."""


_domains = {}      # one own_domains.Domains for the process: its cache (a day) and its failure memory (hours), as the sports sites keep them


def _domain_fetch(fetch):
    """own_domains asks for (final_url, text); this adapts the scan's own fetch. A non-200 answer is an empty page, which own_domains rejects."""
    def adapter(url, headers=None, timeout=None):
        try:
            response = fetch(url, headers=headers or {}, timeout=timeout)
        except Stop:
            adapter.stopped = True
            raise
        if (response or {}).get('status') != 200:
            return url, ''
        return (response.get('final') or url), (response.get('body') or '')
    adapter.stopped = False
    return adapter


ADDRESS_FILE = 'hosted-address.json'


def _kept_address():
    """(read, write) of the address found last, for a day and across restarts. Every Play is a Python of its own that knew nothing of the one before: eight guesses at the site's address
    went out with each film, 7 of its 8 requests (laptop log, 2026-12-31). Only host names and times, no title. None outside Kodi: memory only."""
    import proven_addresses
    folder = proven_addresses.folder()
    if not folder:
        return None
    place = os.path.join(folder, ADDRESS_FILE)

    def fine(host, when):
        return isinstance(host, str) and proven_addresses._HOST.fullmatch(host) and isinstance(when, (int, float)) and when <= time.time()

    def read():
        try:
            with open(place, encoding='utf-8') as handle:
                data = json.loads(handle.read(65537))
            good, bad = data.get('good') or {}, data.get('bad') or {}
            return {'good': {site: list(row) for site, row in good.items() if len(row) == 2 and fine(*row)}, 'bad': {host: when for host, when in bad.items() if fine(host, when)}}
        except Exception:      # noqa: BLE001 - missing or unreadable: it is looked up as before
            return {}

    def write(state):
        import file_lock
        os.makedirs(folder, exist_ok=True)
        part = '%s.%d.%d.part' % (place, os.getpid(), threading.get_ident())
        with open(part, 'w', encoding='utf-8') as handle:
            json.dump({'good': state['good'], 'bad': state['bad']}, handle, separators=(',', ':'))
        file_lock.replace(part, place)
    return read, write


def site_base(fetch, force=False):
    """The address to read 4khdhub from now: the resolver's (own_domains, the same way the sports sites follow their moves), else the fallback in BASES.
    force: the cached address was refused, so look again (the resolver skips addresses that failed in the last hours)."""
    try:
        import own_domains
        if not _domains:
            import proven_addresses
            _domains['d'] = own_domains.Domains(_domain_fetch(fetch), state=_kept_address(), proven=lambda site: proven_addresses.known(proven_addresses.folder(), 'free:' + site))
        resolver = _domains['d']
        reader = resolver.fetch = _domain_fetch(fetch)
        failed = dict(resolver.state['bad'])
        if force:
            resolver.forget('4khdhub')
        host = ''
        if not force and resolver.max_try > 1:      # the likeliest address alone first: the guesses cost seven requests and are needed only when it has moved
            most, resolver.max_try = resolver.max_try, 1
            try:
                host = resolver.resolve('4khdhub')
            finally:
                resolver.max_try = most
        host = host or ('' if reader.stopped else resolver.resolve('4khdhub'))
        if host:
            return 'https://' + host
        if reader.stopped:      # the page was left or the time was up: that says nothing about an address, and it would be passed over for hours
            resolver.state['bad'] = failed
            resolver.save()
    except Exception:       # noqa: BLE001 - a resolver problem is never a scan error; the fallback is used
        pass
    return BASES[0] if BASES else ''


def _read_site(base, want, fetch, cancel, deadline, clock, say, tell=None, **told):
    card = None
    for title in want['titles'][:2]:
        found = _get(fetch, '%s/?s=%s' % (base, urllib.parse.quote_plus(title)), cancel, deadline, clock)
        if found.get('status') != 200:
            say('search status %s' % (found.get('status') or found.get('error')))
            raise Moved()
        cards = parse_cards(found.get('body') or '')
        if not cards:
            say('search had no cards')
            raise Moved()
        card = pick_card(cards, want['titles'], want['year'], want['series'])
        if card:
            break
    if not card:
        return None
    page_url = base + card['href'] if card['href'].startswith('/') else card['href']
    if not page_url.startswith(base):
        return None
    page = _get(fetch, page_url, cancel, deadline, clock)
    if page.get('status') != 200:
        say('title page status %s' % (page.get('status') or page.get('error')))
        raise Moved()
    kept = (want['prefer'],) if want.get('prefer') else ()
    rows = order_rows(parse_rows(page.get('body') or '', want['series'], want['season'], want['episode'], want.get('also')), want['series'], *kept)
    if want.get('film'):      # what a file calls itself, and its length, are held against it
        rows = [dict(row, film=want['film']) for row in rows]
    rows = [dict(row, of=(page_url, want['season'], want['episode'])) for row in rows]      # one page has every episode: a refusal is for this one (_walk)
    say('rows %d' % len(rows))
    if want.get('only'):
        import own_pipeline
        rows = [row for row in rows if own_pipeline.bucket_of(row['quality'] or 'sd') == want['only']]
    import hosted_memory
    rows = (hosted_memory.without if want.get('second') else hosted_memory.last)(rows, lambda row: row['gate'])
    return _open_rows(rows, page_url, fetch, cancel, deadline, clock, say, tell, **told)


def _open_rows(rows, page_url, fetch, cancel, deadline, clock, say, tell=None, checking=None):
    """The first good file of a title's rows, best row first. A row that keeps us waiting (ROW_WAIT) does not hold the next one; what is still open is given up once a file is found.
    With `tell` the card is waiting for a tap: then it goes on, for one verified file of every quality the card still misses, at most MORE_ROWS rows each (tell() says which are missing).
    `checking(row)`: the row that is opened now gets its box on the card at once, `checking(row, True)`: it is no file (hosted_shelf.offer)."""
    import queue

    import hosted_shelf
    import own_pipeline
    refused, tried, opened = {}, {}, []      # refused: host family -> rows of this play it refused or left without an answer
    came, over, walking = queue.Queue(), threading.Event(), []
    first, active, begun, left = None, 0, 0.0, list(rows[:MAX_ROWS])

    def ended():
        return over.is_set() or bool(cancel and cancel())

    def look(row, *over_):
        if checking and row['quality'] and row['gb']:
            checking({'url': row['gate'], 'quality': row['quality'], 'size': row['gb'], 'name': row['label'][:90]}, *over_)

    def walk(row):
        try:
            came.put((row, _walk(row, page_url, fetch, ended, deadline, clock, say, refused), None))
        except Exception as error:      # noqa: BLE001 - raised again below, in the lane's own thread
            came.put((row, None, error))

    def wanted_still(row):
        if first is None:
            return True
        key = own_pipeline.bucket_of(row['quality'])
        if not row['quality'] or key not in tell() or tried.get(key, 0) >= MORE_ROWS:
            return False
        tried[key] = tried.get(key, 0) + 1
        return True
    try:
        while True:
            hosted_shelf.say_left(checking, {own_pipeline.bucket_of(one['quality'] or 'sd') for one in left + walking + (rows[MAX_ROWS:] if first is None else [])})
            shut = max(list(refused.values()) or [0]) >= REFUSED_ROWS
            if shut and not first:
                say('the file host refuses its files or does not answer; the other rows are left alone')
            if shut or first and not tell():
                return first
            if left and not active:
                _guard(cancel, deadline, clock)
            if left and active < ROWS_AT_ONCE and (not active or time.monotonic() - begun >= ROW_WAIT and not ended() and clock() < deadline):      # at the limit an open row may still hand over its file
                wish = hosted_shelf.wish(checking)      # somebody waits for this quality: its rows first
                row = left.pop(next((n for n, one in enumerate(left) if wish and own_pipeline.bucket_of(one['quality'] or 'sd') == wish), 0))
                if wanted_still(row):
                    opened.append(row)
                    look(row)
                    active, begun = active + 1, time.monotonic()
                    walking.append(row)
                    try:
                        threading.Thread(target=walk, args=(row,), name='hosted-row', daemon=True).start()
                    except RuntimeError:      # no more threads: here, one after another
                        walk(row)
                continue
            if not active:
                return first
            try:
                row, found, error = came.get(timeout=.05)
            except queue.Empty:
                if cancel and cancel() and not first:      # Back: the open row is not waited for
                    raise Stop()
                continue
            active -= 1
            walking.remove(row)
            if not found:
                look(row, True)
                if not error and not ended():      # a search that was stopped says nothing about the file
                    import hosted_memory
                    hosted_memory.note(row['gate'], silent=bool(row.get('silent')))
            if error:
                raise error
            if found:
                found.update(quality=row['quality'] or '', name=row['label'][:90], site='4khdhub')
                if first is None:
                    first, left = found, [one for one in rows if all(one is not had for had in opened)]      # the other qualities: any row not looked at yet
                if not tell:
                    return first
                still = [one['gate'] for one in walking]
                tell(found, still) if still else tell(found)
    finally:
        over.set()
        if first is None and len(opened) < len(rows):
            say('%d of %d rows were not opened' % (len(rows) - len(opened), len(rows)))


def scan_4khdhub(want, fetch, cancel, deadline, clock, say, tell=None, **told):
    """Reads the site from its current address; a failed search or title page (or a search with no cards at all) makes the resolver look again, once. Then it gives up quietly."""
    for attempt in (1, 2):
        base = site_base(fetch, force=attempt == 2)
        if not base:
            say('4khdhub: no address')
            return None
        try:
            return _read_site(base, want, fetch, cancel, deadline, clock, say, *((tell,) if tell else ()), **told)
        except Moved:
            say('4khdhub: no answer at %s' % base if attempt == 1 else '4khdhub: still no answer, giving up for now')
            try:
                _domains.get('d') and _domains['d'].forget('4khdhub')
            except Exception:       # noqa: BLE001
                pass
    return None


def _walk(row, page_url, fetch, cancel, deadline, clock, say, refused=None):
    fetch = bounded_fetch(fetch, cancel, deadline, clock)
    gate = _get(fetch, row['gate'], cancel, deadline, clock, headers={'Referer': page_url})
    target = decode_gate(gate.get('body')) if gate.get('status') == 200 else ''
    if not target or not public(target):
        row['silent'] = not gate.get('status')      # hosted_memory: no answer is no word about the file
        say('row: gate not read')
        return None
    hub = _get(fetch, target, cancel, deadline, clock, headers={'Referer': row['gate']})
    row['silent'] = not hub.get('status')
    if row['silent'] and not (cancel and cancel()):      # silent, not refused: the title's other rows lead to the same file site, 12 s each (tester, 2026-12-31: 4 rows, 30 s)
        say('row: no answer from the file site (%s)' % (hub.get('reason') or hub.get('error') or 'timeout'))
        if refused is not None and hub.get('error') != 'Busy':      # Busy: our own limit of open requests, it was never asked
            refused[family(target)] = refused.get(family(target), 0) + 1
        return None
    if hub.get('status') != 200:
        say('row: file site status %s' % hub.get('status'))
        return None
    button_page = find_button_page(hub.get('body'))
    if not button_page or not public(button_page):
        say('row: no button page')
        return None
    buttons = _get(fetch, button_page, cancel, deadline, clock, headers={'Referer': target})
    row['silent'] = not buttons.get('status')
    candidates = parse_buttons(buttons.get('body')) if buttons.get('status') == 200 else []
    why, hosts, full = [], [], False
    for _label, link in candidates[:MAX_BUTTONS]:
        _guard(cancel, deadline, clock)
        host = family(link)
        with _lock:
            shut = _host_rest.get((host, row.get('of')), 0) > clock()
            resting = shut or _host_rest.get((host, row['gate']), 0) > clock()
        before = len(why)
        if resting:
            why.append('host resting')
        else:
            checked = check_file(link, button_page, fetch, row['gb'], gate=True, why=why)      # the pathway was checked at the scan's entry
            if checked:
                import hosted_length
                head = checked.pop('head', None)
                wrong = hosted_length.another(head, row.get('film'))
                if not wrong and (row.get('film') or {}).get('to_save'):
                    import hosted_download
                    wrong = 'no film file' if hosted_download.unsavable(row['film'], dict(checked, head=head)) else ''
                import hosted_memory
                if not wrong and not hosted_memory.unopened({'file': checked}):
                    return checked
                why.append('another video: ' + wrong if wrong else 'Kodi could not open it')
            if any(word.startswith(REFUSALS) and word.endswith(SAID_NO) for word in why[before:]):
                shut = True
                with _lock:
                    _host_rest[host, row.get('of')] = clock() + HOST_REST_SECONDS
        full = full or shut
        if resting or any(word.startswith(REFUSALS) for word in why[before:]):
            hosts.append(host)
        if len(why) == before:
            why.append('not a file to play')
    row['silent'] = row['silent'] or any(word.startswith('no answer') for word in why)
    if refused is not None and len(set(hosts)) == 1 and len(hosts) == len(candidates[:MAX_BUTTONS]):      # every file of this row is on the one host that refuses
        refused[hosts[0]] = refused.get(hosts[0], 0) + (REFUSED_ROWS if full else REFUSED_ROWS / float(REFUSED_FILES))
        with _lock:
            if _host_rest.get((hosts[0], row['gate']), 0) <= clock():
                _host_rest[hosts[0], row['gate']] = clock() + HOST_REST_SECONDS
    say('row: no playable file (%d buttons)%s' % (len(candidates), ': ' + ', '.join(why) if why else ''))
    return None


_NONE = {}      # title key -> (when, who): the scans of this run of Kodi that ended cleanly with nothing (the 10-minute memory)
_BAD_WORDS = ('error', 'refused', 'resting', 'blocked', 'timeout', 'status', 'stopped', 'limited', 'not used', 'not asked', 'urlerror', 'out of time')


def memory_key(request):
    request = request or {}
    series = request.get('media_type') != 'movie'
    ident = str(request.get('tmdb') or request.get('imdb') or '') or '%s|%s' % (norm(request.get('show_title') or request.get('title') or ''), request.get('year') or '')
    season, episode = (str(request.get('season') or ''), str(request.get('episode') or '')) if series else ('', '')
    return (('series' if series else 'movie'), ident, season, episode)


def _asked_as(who):
    """A switch changed on the Providers page voids an old "nothing" too."""
    import hosted_providers
    return (who, tuple(sorted(hosted_providers.off_keys())))


def note_none(request, who='', now=time.time):
    with _lock:
        _NONE[memory_key(request)] = (now(), _asked_as(who))


def recently_none(request, who='', now=time.time):
    """True when a scan for this title ended cleanly with nothing in the last NONE_MEMORY_SECONDS under the same accounts (`who`: the signed-in services and the P2P state; a change of either
    makes the old answer void)."""
    with _lock:
        entry = _NONE.get(memory_key(request))
        if entry and now() - entry[0] > NONE_MEMORY_SECONDS:
            _NONE.pop(memory_key(request), None)
            entry = None
    return bool(entry and entry[1] == _asked_as(who))


def forget_memory():
    with _lock:
        _NONE.clear()


def remember(folder, rows):
    """The history behind "sources known" (link_history.py): after the search, never part of it."""
    try:
        import link_history
        link_history.note(folder, [dict(row, sites=sorted(value for value in (set(row.get('source_services') or []) |
            set(row.get('sites') or []) | {('sootio' if row.get('site') == 'addon' else row.get('site'))}) if value))
            for row in rows if row])
    except Exception:
        pass


def scan(request, fetch=None, cancel=None, log=None, clock=time.monotonic, seconds=SCAN_SECONDS, now=time.time, profile=None, has_debrid=None, outcome=None,
         last_resort=True, shelf=None, after_debrid=False, part='', note=True):
    """-> {url, headers, size, type, quality, name, site} for the first verified file, or None. Never raises. `log(text)` gets counts and words only.
    `outcome` (a dict, optional) gets 'clean_none': True only when nothing was found AND nothing went wrong on the way (no cancel, no time-out, no refusal, error or resting site),
    and 'vpn_refused' the moment a source says it blocks this connection.
    `part`: '111477' that one server alone, 'rest' everybody else ('' all of them). `note` False: the files are not written to the link history (nobody pressed Play yet)."""
    flags = {'bad': False}
    outer = log

    def watched(text):      # the same log, watched: a line that tells of trouble makes this "nothing" not a clean one
        if any(word in str(text).lower() for word in _BAD_WORDS):
            flags['bad'] = True
        if outer:
            outer(text)
    started = clock()
    notes = outcome if outcome is not None else {}
    found = _scan(request, fetch, cancel, watched, clock, seconds, now, profile, has_debrid, last_resort, notes, shelf=shelf, after_debrid=after_debrid, part=part, note=note)
    if found and note:
        remember(profile, [found] + list(found.get('alternatives') or []))
    if notes.get('vpn_refused'):
        flags['bad'] = True
    if outcome is not None:
        outcome['clean_none'] = bool(found is None and not flags['bad'] and not (cancel and cancel()) and clock() - started < seconds - 3)      # a search that ran to its end (or a step cut by it) is not a clean nothing
    return found


HANDOVER_SECONDS = 0.4      # after the time limit: how long a lane that is just ending may take to hand over what it verified


def _side_by_side(lanes, stopped, deadline, clock, say, notes, all_of_them=False, shelf=None, ended=None):
    """Every source at the same time, each still one request after another -> the first file that is good; when two are ready the earlier lane's, the other as an alternative.
    all_of_them: wait for every lane (the add-on's files as alternatives). lanes: [(name, work(own notes) -> file or None, late)]. A lane with `late` seconds waits that long, less when every lane before it has already ended with nothing."""
    import hosted_shelf
    cond = threading.Condition()
    answers, own, over = {}, [{} for _ in lanes], []      # over: the lanes that have ended; `ended()` is called with the last one
    if shelf is not None:
        shelf.lanes = len(lanes)

    def teller(index):
        """A lane's way to hand over a file and go on: tell(file) -> the qualities still missing (empty: stop looking); tell() only asks which those are."""
        def tell(found=None, still=()):      # still: the listed files this lane goes on checking; their boxes stay (a tapped one said "did not start" while it was being checked)
            if found:
                shelf.add(found)
                shelf.only(index, still)
                with cond:
                    if not answers.get(index):
                        answers[index] = found
                        cond.notify_all()
            return shelf.missing() if shelf.go_on(stopped) else set()
        return tell

    def before_are_done():
        return all(i in answers for i, lane in enumerate(lanes) if not lane[2])

    def run(index):
        name, work, late = lanes[index]
        found = None
        try:
            with cond:
                end = clock() + late
                while late and not stopped() and clock() < end and not before_are_done():
                    cond.wait(0.1)
                needless = not all_of_them and any(answers.values())
            if shelf is not None:
                own[index]['tell'] = teller(index)
                own[index]['checking'] = hosted_shelf.Lane(shelf, index)      # the listed file it looks at now gets its box at once
                if needless and shelf.go_on(stopped) and shelf.missing():      # not asked for a first file: asked only when the card wants more qualities
                    needless, own[index]['extra'] = False, True
            if needless:
                say('%s not asked: a file was found before its turn' % {'addon': 'outside servers'}.get(name, name))
            elif not stopped() and clock() < deadline:
                found = work(own[index])
                if shelf is not None:
                    shelf.add(found)
        except Stop:
            say('stopped')
        except Exception as error:      # noqa: BLE001
            say('%s error %s' % (name, type(error).__name__))
        with cond:
            answers[index] = found or answers.get(index)      # a lane that failed while looking for more keeps what it handed over
            cond.notify_all()
            if shelf is not None:
                shelf.offer(index)
                with shelf.lock:
                    shelf.left.pop(index, None)
                    shelf.lanes -= 1
            over.append(index)
            last = len(over) == len(lanes)
        if last and ended:
            ended()

    for index in range(len(lanes)):
        threading.Thread(target=run, args=(index,), daemon=True).start()
    with cond:
        while len(answers) < len(lanes) and (all_of_them or not any(answers.values())) and not stopped() and clock() < deadline:
            cond.wait(0.1)
        # The time is up and nothing is in hand: a lane may hold a verified file whose other server hung until the limit. It gets a moment to hand it over;
        # nothing new is asked (every request checks the limit).
        handover = time.monotonic() + HANDOVER_SECONDS
        while len(answers) < len(lanes) and not any(answers.values()) and not stopped() and clock() >= deadline and time.monotonic() < handover:
            cond.wait(0.05)
        ready = [answers[i] for i in sorted(answers) if answers[i]]
    for item in own:
        if item.get('vpn_refused'):
            notes['vpn_refused'] = True
    if not ready or stopped():
        return None
    first, others = dict(ready[0]), list(ready[0].get('alternatives') or [])
    if len(ready) > 1:
        import stremio_source
        for item in ready[1:]:
            others.extend([item] + list(item.get('alternatives') or []))
            if item.get('spare'):
                first.setdefault('spare', item['spare'])
        others = stremio_source.merge([first], others)[1:]      # the same file found twice is no second file
    if others:
        first['alternatives'] = others
    return first


class Times(object):
    """The seconds of every request of a scan, per source, for one log line (Windows, 2026-12-30: the card took 19 and 24 s and nothing said why). Never an address."""
    MOST = 14      # requests named per source

    def __init__(self, clock):
        self.clock, self.began, self.rows, self.lock = clock, clock(), {}, threading.Lock()
        self.own = None      # when our own sites had their first file

    def ours(self, found):
        if found and self.own is None:
            self.own = self.clock() - self.began
        return found

    def watch(self, name, fetch):
        def timed(url, *args, **options):
            word = 'file' if args or options.get('byte_range') else 'search' if '/?s=' in str(url) else 'page'
            start, good = self.clock(), False
            try:
                response = fetch(url, *args, **options)
                good = (response or {}).get('status') in (200, 206)
                return response
            finally:
                with self.lock:
                    self.rows.setdefault(name, []).append('%s %.1f%s' % (word, self.clock() - start, '' if good else ' failed'))
        return timed

    def total(self):
        """What the whole search cost, said once when its last source has ended (scripts/site_requests.py adds a log up per hour)."""
        with self.lock:
            return 'asked in all: ' + (', '.join('%s %d' % (name, len(rows)) for name, rows in sorted(self.rows.items())) or 'nothing')

    def line(self, found):
        with self.lock:
            parts = ['%s (%d): %s' % (name, len(rows), ', '.join(rows[:self.MOST])) for name, rows in sorted(self.rows.items())]
            outside = len(self.rows.get('addon') or ())
        if outside:
            parts.append('outside servers asked at once, %d requests%s' % (outside, '' if self.own is None or self.own > WORTH_WAITING else ', our own sites had a file after %.1f s' % self.own))
        return 'times: %s after %.1f s | %s' % ('first file' if found else 'nothing', self.clock() - self.began, ' | '.join(parts) or 'no request')


AHEAD = 'ahead'      # part: a search made before anybody presses Play (an open page, the next episode): every source but 111477


def _scan(request, fetch, cancel, log, clock, seconds, now, profile, has_debrid, last_resort=True, notes=None, windows=None, shelf=None, after_debrid=False, part='', note=True):
    import free_http
    say = (lambda text: log('hosted: ' + text)) if log else (lambda text: None)
    state, why = free_http.check(profile, has_debrid)
    if state != free_http.OK:
        say('free HTTP files not used (%s)' % why)      # the whole pathway: no search, no link, no file check, no fallback
        return None
    fetch = fetch or default_fetch
    want = wanted(request or {})
    if want:
        want['film'] = request
    if not want:
        say('not asked (title not identified)')
        return None
    deadline = clock() + seconds
    windows = os.name == 'nt' if windows is None else windows
    over = threading.Event()      # a file was taken (or the time is up): nobody starts another request

    def stopped():
        return over.is_set() or bool(cancel and cancel())

    times = Times(clock)

    def asks(name):      # no request outlives the search, whatever the socket does
        return without_hosts(bounded_fetch(times.watch(name, fetch), cancel, deadline, clock), (request or {}).get('leave_hosts'))

    if (request or {}).get('prefer'):
        want = dict(want, prefer=request['prefer'])
    import hosted_memory
    if hosted_memory.only(request):
        want = dict(want, only=hosted_memory.only(request), second=bool(request.get('second')))
    if shelf is not None:
        shelf.end = time.monotonic() + seconds

    def own_site(_notes):
        with _lock:
            resting = _rest.get('4khdhub', 0) > now()
        import hosted_providers      # board settings-23: the owner's switch; an off provider is never asked
        if not hosted_providers.is_on('4khdhub', profile):
            say('4khdhub is off')
        elif resting:
            say('4khdhub resting')
        else:
            try:
                tell = _notes.get('tell')
                more = (lambda found=None, still=(): tell(times.ours(found), still),) if tell else ()
                return times.ours(scan_4khdhub(want, asks('4khdhub'), stopped, deadline, clock, say, *more, **({'checking': _notes['checking']} if _notes.get('checking') else {})))
            except Refused:
                with _lock:
                    _rest['4khdhub'] = now() + REST_SECONDS
                say('4khdhub refused (challenge page); resting, not worked around')
        return None

    def archive(_notes):      # public-domain and openly shared films and shows: no account, plain HTTP (archive_sources.py)
        import archive_sources
        return times.ours(archive_sources.scan(request, fetch=asks('archive'), cancel=stopped, log=log, clock=clock, seconds=max(2.0, deadline - clock()), gate=True, profile=profile))

    import stremio_111477
    held = stremio_111477.theirs((request or {}).get('slow_hosts'))

    def addon(own_notes, last=None):      # `last`: True only 111477, False only the others, None all of them; the outside servers (stremio_source.py: Sootio, then 111477), with no debrid service signed in or after one that had nothing; each has its own switch, rest and request budget there
        import stremio_source
        options = {'after_debrid': True} if after_debrid else {}
        if windows:      # Windows asks the operator's server first, then Sootio; each keeps its own account and P2P gate
            import hosted_providers
            plan = stremio_source.windows_endpoints(profile)
            if any((not (e[2] if len(e) > 2 else {}).get('site') or hosted_providers.is_on(e[2]['site'], profile)) and
                   (free_http.p2p_state(profile) == 'off' or (e[2] if len(e) > 2 else {}).get('p2p_allowed')) for e in plan):
                options['endpoints'] = plan
        if part and not note or part == AHEAD:      # nobody has pressed Play for this: 111477 is not asked by way of Sootio either (Sir, 2026-12-31), and Sootio less
            options['endpoints'] = stremio_source.ahead(options.get('endpoints') or stremio_source.configured_endpoints(profile))
        if last is not None:
            options['endpoints'] = [e for e in options.get('endpoints') or stremio_source.configured_endpoints(profile) if last == ((e[2] if len(e) > 2 else {}).get('site') == '111477')]
            if not options['endpoints']:
                return None
        def as_one(files):
            merged = stremio_source.merge([], files)
            if not merged:
                return None
            best = dict(merged[0], alternatives=merged[1:])
            best.setdefault('site', 'addon')
            if own_notes.get('spare'):
                best['spare'] = own_notes['spare']      # a listed file nobody has looked at yet: checked only when this one does not open
            return best
        tell = own_notes.get('tell')
        if tell:
            options.update(more=lambda files=None: tell(as_one(files) if files else None), only_more=bool(own_notes.get('extra')))
        return as_one(stremio_source.scan(request, fetch=asks('addon'), cancel=stopped, log=log, clock=clock, deadline=deadline, notes=own_notes,
                                          probe=times.watch('addon files', stremio_source.default_probe), **options))

    lanes = [('4khdhub', own_site, 0.0), ('archive', archive, 0.0)]      # the approved order: it decides when two are ready
    every = False
    if last_resort:
        try:
            import stremio_source
            every = bool(stremio_source.AGGREGATE)
            if part == '111477':
                lanes, every = [('111477', lambda own_notes: addon(own_notes, True), 0.0)], True
            elif stremio_source.ENDPOINTS and part:
                lanes.append(('addon', lambda own_notes: addon(own_notes, False), 0.0 if every else LAST_START_SECONDS))
            elif stremio_source.ENDPOINTS:
                if held:
                    say('111477 held a film back a moment ago: it is asked last')
                    lanes.append(('addon', lambda own_notes: addon(own_notes, False), 0.0 if every else LAST_START_SECONDS))
                    lanes.append(('111477', lambda own_notes: addon(own_notes, True), SLOW_START_SECONDS))
                else:
                    lanes.append(('addon', addon, 0.0 if every else LAST_START_SECONDS))
        except Exception as error:      # noqa: BLE001
            say('addon error %s' % type(error).__name__)
    else:
        say('outside servers left out by the caller')
    found = _side_by_side(lanes, stopped, deadline, clock, say, notes if notes is not None else {}, every, shelf, lambda: say(times.total()))
    say(times.line(found))
    if shelf is not None and found and note:
        shelf.kept = lambda item: remember(profile, [item])      # files verified from here on; scan() remembers the answer itself
    if shelf is None or not found:
        over.set()      # with a shelf the sources go on until the card has what it asked for (Scan.stop ends them)
    if not found and not (cancel and cancel()) and clock() >= deadline:
        say('out of time')      # a "nothing" after this is not a clean one (_BAD_WORDS)
    say('found a playable file' if found else 'nothing playable')
    return found


class Scan(object):
    """The scan running beside the torrent search."""
    def __init__(self, request, fetch=None, cancel=None, log=None, clock=time.monotonic, profile=None, has_debrid=None, seconds=SCAN_SECONDS, memory=None, last_resort=True, after_debrid=False, part='', note=True):
        self.found = None
        self.part, self.note = part, note
        self.outcome = {}      # what the scan found out on the way, filled while it runs
        self.profile, self.has_debrid = profile, has_debrid
        self.seconds, self.memory = seconds, memory      # memory: the `who` the clean-nothing answer is filed under (None: not remembered)
        self.last_resort = last_resort      # False: the outside servers are not asked
        self.after_debrid = after_debrid      # a debrid service was asked and had nothing: of the outside servers only the two that name plain web files (free_http.http_only_check)
        self.log = log
        self._cancel = cancel
        import hosted_shelf
        self.shelf = hosted_shelf.Shelf(seconds)      # the other qualities, when a card asks for them
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(request, fetch, cancel, clock), daemon=True)
        self._thread.start()

    @property
    def vpn_refused(self):
        return bool(self.outcome.get('vpn_refused'))

    def _run(self, request, fetch, cancel, clock):
        outcome = self.outcome
        self.found = scan(request, fetch=fetch, cancel=lambda: self._stop.is_set() or bool(cancel and cancel()), log=self.log, clock=clock, profile=self.profile, has_debrid=self.has_debrid,
                          seconds=self.seconds, outcome=outcome, last_resort=self.last_resort, shelf=self.shelf, after_debrid=self.after_debrid,
                          **dict({'part': self.part} if self.part else {}, **({} if self.note else {'note': False})))
        if self.memory is not None and self.found is None and outcome.get('clean_none') and not self._stop.is_set():
            note_none(request, self.memory)

    def busy(self):
        """Is anybody still looking?"""
        return self._thread.is_alive() or self.shelf.looking()

    def wait(self, seconds=HOLD_SECONDS, check=None, offers=False):
        """The found file, or None when the scan is not done in `seconds`, was stopped, or the play was cancelled. Polls in short slices so a cancel is not held up by a request still in flight
        (the scan thread is a daemon and gives up by itself at its own step timeout).
        offers: a card is there to open, so a listed file that is still being checked (`checking`) ends the wait too."""
        def asked():      # `check`: the caller's own cancel (Back / Cancel on the card). Asked from THIS thread only, never from the scan's worker; one that fails counts as no cancel
            if check is None:
                return False
            try:
                return bool(check())
            except Exception:      # noqa: BLE001
                return False
        end = time.monotonic() + max(0.0, seconds)
        while self._thread.is_alive():
            left = end - time.monotonic()
            if left <= 0 or self._stop.is_set() or (self._cancel and self._cancel()):
                return None
            if asked():
                self.stop()
                return None
            if offers:
                first = next(iter(self.shelf.boxes().values()), None)
                if first:
                    return first
            self._thread.join(min(0.1 if offers else 0.2, left))
        if self._stop.is_set() or (self._cancel and self._cancel()):      # a cancel in the very moment the scan finished: the file is not handed over
            return None
        if asked():
            self.stop()
            return None
        return self.found

    def stop(self):
        self._stop.set()
        self.shelf.closed.set()


def start(request, fetch=None, cancel=None, log=None, profile=None, has_debrid=None, after_debrid=False, memory=None, part='', note=True):
    """None (no thread, no request) unless the free HTTP pathway is eligible: no debrid service signed in AND P2P off (or P2P on: hosted first). after_debrid=True is the late entry
    (own_play, only once debrid has really ended with nothing): the same scan under a 30 s budget (with Sootio and 111477 since 2026-12-31: every system uses all of its own sources), the answer filed under `memory` when it ends cleanly with nothing."""
    import free_http
    import hosted_providers
    if hosted_providers.all_off(profile):      # every provider switched off: no thread, no request
        return None
    seconds = SCAN_SECONDS
    if after_debrid:
        if free_http.after_debrid(profile, True)[0] != free_http.OK:
            return None
        has_debrid, seconds = False, LATE_SCAN_SECONDS      # the scan's own checks see debrid as ended
    elif not free_http.eligible(profile, has_debrid):
        return None
    if log is None:      # the app passes no log here: say it in Kodi's own log so a scan can be read afterwards (words and counts only)
        def log(text):
            try:
                import own_pipeline
                own_pipeline.line(None, text)
            except Exception:      # noqa: BLE001
                pass
    return Scan(request, fetch=fetch, cancel=cancel, log=log, profile=profile, has_debrid=has_debrid, seconds=seconds, memory=memory,
                part=part, note=note, after_debrid=after_debrid)      # said to the outside servers' own gate as well: a service is signed in, and only the two may be asked


def next_file(found, only=''):
    """-> a function that gives the next file to try as {url, subtitles, quality, size}, or None: first the ones already verified, then the add-on's unchecked one (checked at that moment).
    `limited` (hosts that asked for a pause) are passed over: another file on the same server would only ask it again.
    `only`: the quality the person tapped; a file of another quality is never taken in its place."""
    import own_pipeline
    others = list(found.get('alternatives') or [])
    spares = [found['spare']] if found.get('spare') else []

    def give(limited=()):
        shut = {family(url) for url in limited}
        while others or spares:
            if not others:
                others.extend(spares.pop()(shut) or [])
                continue
            item = others.pop(0)
            if family(item['url']) not in shut and (not only or own_pipeline.bucket_of(item.get('quality')) == only):
                return {'url': play_url(item), 'subtitles': list(item.get('subtitles') or []), 'quality': item.get('quality') or '', 'size': (item.get('size') or 0) / float(1 << 30),
                        'checked': checked(item)}
        return None
    return give


def checked(found):
    """The file alone, as it goes along with a play: a stream that is lost half way looks at it first (stream_recovery). In memory only."""
    return {k: found[k] for k in ('url', 'headers', 'size', 'type', 'quality', 'name', 'site', 'subtitles', 'index_at', 'index_to') if found.get(k)}


def others_of(found):
    """The other checked files of this quality on other hosts: what a film goes on with when its host holds it back (stream_spare)."""
    return [checked(item) for item in found.get('alternatives') or [] if family(item['url']) != family(found['url'])][:3]


BETTER_SECONDS = 2.0      # so long "Best match" waits for a better file that is still being checked when it has a checked one


def second_look(scan_, shelf, quality, stopped, log=None):
    """Nobody who is looking has a good file of the tapped quality left: every site is asked once more for this quality alone, without the files that were none a moment ago (`scan_.look`,
    own_play). -> True when the shelf has one now."""
    import own_pipeline
    look = getattr(scan_, 'look', None)
    if look is None or stopped():
        return False
    own_pipeline.line(log, 'hosted: the tapped quality is looked for at every site')
    other = look(quality)
    if other is None:
        return False
    try:
        while not stopped():
            busy = other.busy()      # before the files are read
            with other.shelf.lock:
                files = list(other.shelf.files)
            found = [item for item in files if own_pipeline.bucket_of(item.get('quality')) == quality]
            if other.found and not found:
                shelf.add(other.found)
            for item in found:
                shelf.add(item)
            if quality in shelf.boxes(checked=True):
                return True
            if not busy:
                return False
            time.sleep(0.05)
        return False
    finally:
        other.stop()


def play_result(scan_, previous, log=None, hold=HOLD_SECONDS, check=None, ask=None, rank=None, failed=(), again=None, judge=None):
    """own_play: nobody is signed in and the torrent search ended (no sources, none to stream, or only peers). A verified hosted file replaces that result with a normal
    PLAY result; otherwise `previous` is returned untouched. A cancel stops the scan and is never turned into a play.
    `ask(rows)` (with `rank(items)`): the quality card debrid and P2P use -> a quality, None for Best match, or CANCEL; what is tapped is what plays.
    The card opens with the file that is being checked. One that is no file after all: another quality is never taken in its place, `again(rows, quality)` asks once more.
    `judge(file)`: maybe another show of the same name. Such a file plays when its own box is tapped, never by itself and never in place of a sure one."""
    import own_pipeline
    if scan_ is None:
        return previous
    if previous.kind not in (own_pipeline.NO_SERVICE, own_pipeline.NONE, own_pipeline.FAILED):
        scan_.stop()        # played another way, or canceled: the scan is not wanted any more
        return previous
    shelf = getattr(scan_, 'shelf', None)

    def wait(**more):
        return scan_.wait(hold, **dict({} if check is None else {'check': check}, **more))      # `check` only when the caller has a card that can be cancelled

    def nothing():
        gone = left()      # Back in the very moment the last check ended: silence, not "nothing found"
        scan_.stop()
        if gone:
            return own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
        own_pipeline.line(log, 'hosted: no hosted file, the usual answer follows')
        return previous

    def left():      # Back or Cancel on the card, while a tapped file is still being checked
        try:
            return shelf.closed.is_set() or bool(check and check())
        except Exception:      # noqa: BLE001
            return False
    found = wait(offers=True) if ask is not None and shelf is not None else wait()
    if not found:
        return nothing()
    shelf = getattr(scan_, 'shelf', None)      # hosted_ahead.Ready takes another one while it waits
    picked = wanted_ = ''
    if shelf is not None:
        shelf.judge = judge
    if judge is not None and (ask is None or shelf is None):      # nobody can be asked
        others = list(found.get('alternatives') or []) or [item for item in getattr(shelf, 'files', ()) if item['url'] != found['url']]
        one = [item for item in [found] + others if not judge(item)]
        if not one:
            own_pipeline.line(log, 'hosted: maybe a different show, not started by itself')
            return nothing()
        found = dict(found, **{k: v for k, v in one[0].items() if k != 'alternatives'}) if one[0] is found else dict(one[0])
        found.update(alternatives=one[1:], spare=None)

    def settled():
        """The answer names a box: one that is in doubt was taken as that, any other stays with sure files."""
        shelf.sure = judge is not None and bool(rows) and answer != own_pipeline.CANCEL and not hosted_shelf.chosen(rows, answer, failed).get('doubt')
    if ask is not None and shelf is not None:
        try:
            import hosted_shelf
            early = bool(found.get('checking'))
            if early:
                own_pipeline.line(log, 'hosted: the card opens while its first file is checked')
            else:
                shelf.add(found)
            rows = hosted_shelf.Rows(shelf, rank)
            answer = ask(rows) if rows else None
            settled()

            patience = []      # "Best match", a checked file in hand: until when a better one that is still being checked is waited for

            def enough():
                if not answer and not patience and shelf.boxes(checked=True):
                    patience.append(time.monotonic() + BETTER_SECONDS)
                return bool(not answer and patience and time.monotonic() >= patience[0])

            def late():
                return left() or enough()

            def only_checked():
                if enough():
                    rows[:] = [one for one in rows if not one['file'].get('checking')] or list(rows)
            while True:
                if answer == own_pipeline.CANCEL or (early and left()):
                    scan_.stop()
                    return own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
                if answer == own_pipeline.NOBODY:
                    return nothing()
                only_checked()
                if rows and not early:      # the card opened on a checked file, and what is taken now is another source's that is still being checked, or was one until this moment:
                    early = answer in own_pipeline.BUCKETS and answer not in shelf.boxes(checked=True) or bool(hosted_shelf.chosen(rows, answer, failed)['file'].get('checking'))
                if early:      # it is waited for, with Back, and never swapped for another quality (the bare loop here never ended: "Opening" for good, a core at 100 %)
                    tapped = answer or (hosted_shelf.chosen(rows, None, failed)['quality'] if rows else '')
                    shown = shelf.boxes().get(answer, {}).get('size') or 0      # what the tapped box said
                    import film_index
                    film_index.begin(shelf.boxes().get(tapped), slowly=True)      # an index at the file's end is fetched while the file is looked at once more
                    good = bool(tapped) and shelf.settle(tapped, late)
                    if not good and answer:
                        good = second_look(scan_, shelf, answer, left, log)
                    if good and answer:
                        size = shelf.boxes(checked=True)[answer].get('size') or 0
                        if hosted_shelf.other_size(shown, size):      # Sir, 2026-12-31: the next version plays by itself, whatever its size
                            own_pipeline.line(log, 'hosted: another file of the tapped quality plays (%.1f GB, the box said %.1f)' % (size / float(1 << 30), shown / float(1 << 30)))
                    if not good:
                        shelf.sure = False      # the card asks again, also about what is in doubt
                    there = good or shelf.any_box(left)
                    if left():
                        continue
                    if not there:
                        return nothing()
                    rows.fill()
                    only_checked()
                    if not good:
                        if not answer and not (rows and rows[0].get('doubt')):      # Best match: the next best, by itself
                            settled()
                            continue
                        own_pipeline.line(log, 'hosted: the tapped quality is no file after all, asked again')
                        if again is None:
                            return nothing()
                        answer = again(rows, answer or tapped)
                        settled()
                        continue
                    if not rows:
                        continue
                if rows:
                    row_ = hosted_shelf.chosen(rows, answer, failed)
                    if row_['file'].get('checking'):      # Best match: a better one came up for checking in this moment
                        continue
                    picked, wanted_ = row_['quality'], answer or ''
                    found = dict(row_['file'], alternatives=shelf.others(row_['file']), spare=shelf.spare)
                break
            if early:
                scan_.wait(1)      # it ends by itself now and notes the link; stop() before that would lose the note
        except Exception as error:      # noqa: BLE001 - the card is a choice, never a reason to lose the file in hand
            own_pipeline.line(log, 'hosted: quality card failed:%s' % type(error).__name__)
            if found.get('checking'):
                found = wait()
                if not found:
                    return nothing()
    if shelf is not None:
        scan_.stop()      # what plays is settled: nothing more is asked
    own_pipeline.line(log, 'hosted: playing a hosted file (%s, %.1f GB)' % (found.get('quality') or '?', found['size'] / float(1 << 30)))
    quality = picked or found.get('quality') or ''
    return own_pipeline.Result(own_pipeline.PLAY, url=play_url(found), item={'name': '', 'quality': quality, 'size': found['size'] / float(1 << 30),
                                                                         'source': 'hosted', 'subtitles': list(found.get('subtitles') or []),
                                                                         'checked': dict(checked(found), **({'doubt': True} if judge is not None and judge(found) else {})), 'others': others_of(found), 'next_file': next_file(found, only=wanted_), 'known': getattr(scan_, 'known', None)}, quality=quality, wanted=wanted_)

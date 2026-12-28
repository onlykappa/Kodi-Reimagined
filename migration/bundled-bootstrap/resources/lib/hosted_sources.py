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

ENV = 'KODIIOS_HOSTED'
OFF_FLAG = 'hosted_sources.off'      # testing only: this file in the Kodi profile folder turns the route off
BASES = ('https://4khdhub.lol',)          # the title pages' own address; the gate and the file hosts are read from the pages, never written here
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
SCAN_SECONDS = 30        # the whole scan (native sites, then the Stremio-protocol fallback), in the background, and the HARD END of the free route's wait: the card says "may take up to 30 seconds" (Sir, 2026-12-25; measured: 18 of 18 finds within 23 s)
LATE_SCAN_SECONDS = 30    # the scan that follows a debrid service that had nothing: the same hard end
NONE_MEMORY_SECONDS = 600       # a clean "nothing found" is remembered this long, in memory only (never written to a file: it records what someone looked for)
HOLD_SECONDS = 25        # how long the play waits for it once the torrent search is over
STEP_SECONDS = 12        # one request
MAX_ROWS = 6             # download rows tried per title
MAX_BUTTONS = 3          # file buttons tried per row
MAX_BODY = 3 * 1024 * 1024
MIN_BYTES = 50 * 1024 * 1024      # anything smaller is not a film or an episode
SMALL_PAGE = 30000       # a challenge interstitial is small; a normal title page is far bigger
REST_SECONDS = 15 * 60
HEAVY_GB = {'movie': 15.0, 'episode': 6.0}      # bigger rows are tried last (a phone or a slow line struggles), never dropped
CHALLENGE = ('just a moment', 'cf_chl', 'cf-turnstile', 'verify_turnstile', 'challenge-platform', 'security check')
SKIP_HOSTS = ('t.me', 'google.com', 'tinyurl.com', 'one.one.one.one', 'snvhost.com', 'hdhub4u.ms', 'winexch.com')
FOREIGN = re.compile(r'(?i)\b(hindi|tamil|telugu|malayalam|kannada|bengali|punjabi|marathi|korean|japanese|chinese|french|german|spanish|russian|italian|portuguese|turkish|thai|arabic|urdu)\b')
QUALITY_ORDER = {'1080p': 0, '720p': 1, '2160p': 2, '480p': 3}

_rest = {}               # site -> time it may be asked again (a challenge page was seen)
_lock = threading.Lock()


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


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not public(newurl):
            raise urllib.error.URLError('redirect to a non-public address')
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)


def default_fetch(url, headers=None, byte_range=None, timeout=STEP_SECONDS):
    """-> {status, headers (lower-case keys), body (text pages only), final, error}. Never raises. No cookies. A media body is never read past one byte."""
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
        response = urllib.request.build_opener(_Redirects).open(urllib.request.Request(safe, headers=asked), timeout=timeout)
        out['status'], out['final'] = response.status, response.geturl()
        out['headers'] = dict((k.lower(), v) for k, v in response.getheaders())
        kind = out['headers'].get('content-type', '')
        if byte_range or not kind.startswith(('text/', 'application/json', 'application/xhtml')):
            response.read(1)
        else:
            out['body'] = response.read(MAX_BODY).decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        out['status'] = error.code
        out['headers'] = dict((k.lower(), v) for k, v in error.headers.items())
        try:
            out['body'] = error.read(200000).decode('utf-8', 'replace')
        except Exception:
            pass
    except Exception as error:       # noqa: BLE001
        out['error'] = type(error).__name__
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


def parse_rows(page, series, season=1, episode=1):
    """Download rows of a title page: movie rows, or the rows of one episode (S01E01 in the file name) inside their season block.
    A row that names a foreign language and not English is left out."""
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


def order_rows(rows, series):
    limit = HEAVY_GB['episode' if series else 'movie']
    return sorted(rows, key=lambda r: (QUALITY_ORDER.get(r['quality'], 4), 1 if r['gb'] > limit else 0, -r['gb'] if r['gb'] <= limit else r['gb']))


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


def check_file(url, referer, fetch, expect_gb=0.0, gate=None):
    """One byte, asked as a Range request: 206 with a total size, not a web page. -> {url, headers, size, type} or None.
    A direct entry point of the free HTTP pathway: with the pathway not eligible (gate False, or None and free_http.check says no) it makes no request. A Pixeldrain link is first asked the free /info answer."""
    import free_http
    import pixeldrain
    if not free_http.allowed(gate):
        return None
    asked = pixeldrain_api(url)
    headers = {'Referer': referer, 'User-Agent': UA}
    info = None
    if pixeldrain.is_pixeldrain(url):
        info = pixeldrain.known(url, fetch, headers={'Referer': referer, 'User-Agent': UA})
        if info['state'] == pixeldrain.FAIL:
            return None      # the free /info answer says gone, walled by a captcha, refused, or not a video: no byte is asked
        if info['state'] == pixeldrain.OK and expect_gb and not (0.5 * expect_gb <= info['size'] / float(1 << 30) <= 2.0 * expect_gb):
            return None
    response = fetch(asked, headers=dict(headers, Accept='*/*'), byte_range='bytes=0-0')
    kind = (response.get('headers') or {}).get('content-type', '').split(';')[0].strip().lower()
    total = re.search(r'/(\d+)$', (response.get('headers') or {}).get('content-range', ''))
    size = int(total.group(1)) if total else 0
    if response.get('status') != 206 or size < MIN_BYTES or kind.startswith('text/') or 'json' in kind:
        return None
    if info and info['state'] == pixeldrain.OK and info['size'] != size:
        return None      # /info and the file disagree about its size: not a file to trust
    gb = size / float(1 << 30)
    if expect_gb and not (0.5 * expect_gb <= gb <= 2.0 * expect_gb):
        return None      # the row said one size and the file is another: not what the page promised
    # Kodi opens a file with an open-ended "bytes=0-" request, not "bytes=0-0". Some hosts (workers.dev fronts Google Drive) answer the bounded
    # read and refuse the open one with a quota page, so the open read is checked too (one byte is read, never more).
    opened = fetch(asked, headers=dict(headers, Accept='*/*'), byte_range='bytes=0-')
    opened_kind = (opened.get('headers') or {}).get('content-type', '').split(';')[0].strip().lower()
    if opened.get('status') not in (200, 206) or opened_kind.startswith('text/') or 'json' in opened_kind or opened_kind.startswith('application/xhtml'):
        return None
    return {'url': asked, 'headers': headers, 'size': size, 'type': kind}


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
    return {'series': series, 'titles': titles, 'year': year, 'season': season, 'episode': episode}


def _guard(cancel, deadline, clock):
    if (cancel and cancel()) or clock() > deadline:
        raise Stop()


def _get(fetch, url, cancel, deadline, clock, **kw):
    _guard(cancel, deadline, clock)
    response = fetch(url, **kw)
    if challenged(response):
        raise Refused()
    return response


class Moved(Exception):
    """The address or the layout did not answer (search or title page failed, or no cards at all): look for the site again, once."""


_domains = {}      # one own_domains.Domains for the process: its cache (a day) and its failure memory (hours), as the sports sites keep them


def _domain_fetch(fetch):
    """own_domains asks for (final_url, text); this adapts the scan's own fetch. A non-200 answer is an empty page, which own_domains rejects."""
    def adapter(url, headers=None, timeout=None):
        response = fetch(url, headers=headers or {}, timeout=timeout)
        if (response or {}).get('status') != 200:
            return url, ''
        return (response.get('final') or url), (response.get('body') or '')
    return adapter


def site_base(fetch, force=False):
    """The address to read 4khdhub from now: the resolver's (own_domains, the same way the sports sites follow their moves), else the fallback in BASES.
    force: the cached address was refused, so look again (the resolver skips addresses that failed in the last hours)."""
    try:
        import own_domains
        if not _domains:
            import proven_addresses
            _domains['d'] = own_domains.Domains(_domain_fetch(fetch), proven=lambda site: proven_addresses.known(proven_addresses.folder(), 'free:' + site))
        resolver = _domains['d']
        resolver.fetch = _domain_fetch(fetch)
        if force:
            resolver.forget('4khdhub')
        host = resolver.resolve('4khdhub')
        if host:
            return 'https://' + host
    except Exception:       # noqa: BLE001 - a resolver problem is never a scan error; the fallback is used
        pass
    return BASES[0] if BASES else ''


def _read_site(base, want, fetch, cancel, deadline, clock, say):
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
    rows = order_rows(parse_rows(page.get('body') or '', want['series'], want['season'], want['episode']), want['series'])
    say('rows %d' % len(rows))
    for row in rows[:MAX_ROWS]:
        found = _walk(row, page_url, fetch, cancel, deadline, clock, say)
        if found:
            found.update(quality=row['quality'] or '', name=row['label'][:90], site='4khdhub')
            return found
    return None


def scan_4khdhub(want, fetch, cancel, deadline, clock, say):
    """Reads the site from its current address; a failed search or title page (or a search with no cards at all) makes the resolver look again, once. Then it gives up quietly."""
    for attempt in (1, 2):
        base = site_base(fetch, force=attempt == 2)
        if not base:
            say('4khdhub: no address')
            return None
        try:
            return _read_site(base, want, fetch, cancel, deadline, clock, say)
        except Moved:
            say('4khdhub: no answer at %s' % base if attempt == 1 else '4khdhub: still no answer, giving up for now')
            try:
                _domains.get('d') and _domains['d'].forget('4khdhub')
            except Exception:       # noqa: BLE001
                pass
    return None


def _walk(row, page_url, fetch, cancel, deadline, clock, say):
    gate = _get(fetch, row['gate'], cancel, deadline, clock, headers={'Referer': page_url})
    target = decode_gate(gate.get('body')) if gate.get('status') == 200 else ''
    if not target or not public(target):
        say('row: gate not read')
        return None
    hub = _get(fetch, target, cancel, deadline, clock, headers={'Referer': row['gate']})
    button_page = find_button_page(hub.get('body')) if hub.get('status') == 200 else ''
    if not button_page or not public(button_page):
        say('row: no button page')
        return None
    buttons = _get(fetch, button_page, cancel, deadline, clock, headers={'Referer': target})
    candidates = parse_buttons(buttons.get('body')) if buttons.get('status') == 200 else []
    for _label, link in candidates[:MAX_BUTTONS]:
        _guard(cancel, deadline, clock)
        checked = check_file(link, button_page, fetch, row['gb'], gate=True)      # the pathway was checked at the scan's entry
        if checked:
            return checked
    say('row: no playable file (%d buttons)' % len(candidates))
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
        link_history.note(folder, [dict(row, site='sootio' if row.get('site') == 'addon' else row.get('site')) for row in rows if row])
    except Exception:
        pass


def scan(request, fetch=None, cancel=None, log=None, clock=time.monotonic, seconds=SCAN_SECONDS, now=time.time, profile=None, has_debrid=None, outcome=None,
         last_resort=True):
    """-> {url, headers, size, type, quality, name, site} for the first verified file, or None. Never raises. `log(text)` gets counts and words only.
    `outcome` (a dict, optional) gets 'clean_none': True only when nothing was found AND nothing went wrong on the way (no cancel, no time-out, no refusal, error or resting site),
    and 'vpn_refused' the moment a source says it blocks this connection."""
    flags = {'bad': False}
    outer = log

    def watched(text):      # the same log, watched: a line that tells of trouble makes this "nothing" not a clean one
        if any(word in str(text).lower() for word in _BAD_WORDS):
            flags['bad'] = True
        if outer:
            outer(text)
    started = clock()
    notes = outcome if outcome is not None else {}
    found = _scan(request, fetch, cancel, watched, clock, seconds, now, profile, has_debrid, last_resort, notes)
    if found:
        remember(profile, [found] + list(found.get('alternatives') or []))
    if notes.get('vpn_refused'):
        flags['bad'] = True
    if outcome is not None:
        outcome['clean_none'] = bool(found is None and not flags['bad'] and not (cancel and cancel()) and clock() - started < seconds - 3)      # a search that ran to its end (or a step cut by it) is not a clean nothing
    return found


def _scan(request, fetch, cancel, log, clock, seconds, now, profile, has_debrid, last_resort=True, notes=None):
    import free_http
    say = (lambda text: log('hosted: ' + text)) if log else (lambda text: None)
    state, why = free_http.check(profile, has_debrid)
    if state != free_http.OK:
        say('free HTTP files not used (%s)' % why)      # the whole pathway: no search, no link, no file check, no fallback
        return None
    fetch = fetch or default_fetch
    want = wanted(request or {})
    if not want:
        say('not asked (title not identified)')
        return None
    deadline = clock() + seconds
    found = None
    with _lock:
        resting = _rest.get('4khdhub', 0) > now()
    import hosted_providers      # board settings-23: the owner's switch; an off provider is never asked
    if not hosted_providers.is_on('4khdhub', profile):
        say('4khdhub is off')
    elif resting:
        say('4khdhub resting')
    else:
        try:
            found = scan_4khdhub(want, fetch, cancel, deadline, clock, say)
        except Refused:
            with _lock:
                _rest['4khdhub'] = now() + REST_SECONDS
            say('4khdhub refused (challenge page); resting, not worked around')
        except Stop:
            say('stopped')
            return None
        except Exception as error:      # noqa: BLE001
            say('error %s' % type(error).__name__)
    if not found and not (cancel and cancel()) and deadline - clock() <= 2:
        say('out of time before the Internet Archive')      # a "nothing" after this is not a clean one (_BAD_WORDS)
    if not found and not (cancel and cancel()) and deadline - clock() > 2:
        try:      # the Internet Archive (public-domain and openly shared films and shows): no account, plain HTTP (archive_sources.py)
            import archive_sources
            found = archive_sources.scan(request, fetch=fetch, cancel=cancel, log=log, clock=clock, seconds=max(2.0, deadline - clock()), gate=True, profile=profile)
        except Exception as error:      # noqa: BLE001
            say('archive error %s' % type(error).__name__)
    try:      # the outside fallback server (stremio_source.py: sooti.info, Internet Archive only). Asked only when our own sources found nothing, with no debrid service signed in and P2P off
        import stremio_source
        if last_resort and stremio_source.ENDPOINTS and (stremio_source.AGGREGATE or not found) and not (cancel and cancel()) and deadline - clock() <= 2:
            say('out of time before the add-on')
        if last_resort and stremio_source.ENDPOINTS and (stremio_source.AGGREGATE or not found) and not (cancel and cancel()) and deadline - clock() > 2:
            extra = stremio_source.scan(request, fetch=fetch, cancel=cancel, log=log, clock=clock, deadline=deadline, notes=notes)
            merged = stremio_source.merge([found] if found else [], extra)
            if merged:
                found = dict(merged[0], alternatives=merged[1:])
                found.setdefault('site', 'addon')
    except Exception as error:      # noqa: BLE001
        say('addon error %s' % type(error).__name__)
    say('found a playable file' if found else 'nothing playable')
    return found


class Scan(object):
    """The scan running beside the torrent search."""
    def __init__(self, request, fetch=None, cancel=None, log=None, clock=time.monotonic, profile=None, has_debrid=None, seconds=SCAN_SECONDS, memory=None, last_resort=True):
        self.found = None
        self.outcome = {}      # what the scan found out on the way, filled while it runs
        self.profile, self.has_debrid = profile, has_debrid
        self.seconds, self.memory = seconds, memory      # memory: the `who` the clean-nothing answer is filed under (None: not remembered)
        self.last_resort = last_resort      # False: the outside fallback server is never asked
        self.log = log
        self._cancel = cancel
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(request, fetch, cancel, clock), daemon=True)
        self._thread.start()

    @property
    def vpn_refused(self):
        return bool(self.outcome.get('vpn_refused'))

    def _run(self, request, fetch, cancel, clock):
        outcome = self.outcome
        self.found = scan(request, fetch=fetch, cancel=lambda: self._stop.is_set() or bool(cancel and cancel()), log=self.log, clock=clock, profile=self.profile, has_debrid=self.has_debrid,
                          seconds=self.seconds, outcome=outcome, last_resort=self.last_resort)
        if self.memory is not None and self.found is None and outcome.get('clean_none') and not self._stop.is_set():
            note_none(request, self.memory)

    def wait(self, seconds=HOLD_SECONDS, check=None):
        """The found file, or None when the scan is not done in `seconds`, was stopped, or the play was cancelled. Polls in short slices so a cancel is not held up by a request still in flight
        (the scan thread is a daemon and gives up by itself at its own step timeout)."""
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
            self._thread.join(min(0.2, left))
        if self._stop.is_set() or (self._cancel and self._cancel()):      # a cancel in the very moment the scan finished: the file is not handed over
            return None
        if asked():
            self.stop()
            return None
        return self.found

    def stop(self):
        self._stop.set()


def start(request, fetch=None, cancel=None, log=None, profile=None, has_debrid=None, after_debrid=False, memory=None):
    """None (no thread, no request) unless the free HTTP pathway is eligible: no debrid service signed in AND P2P off (or P2P on: hosted first). after_debrid=True is the late entry
    (own_play, only once debrid has really ended with nothing): the same scan under a 30 s budget (our own sources only), the answer filed under `memory` when it ends cleanly with nothing."""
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
                last_resort=not after_debrid)      # after debrid a service is signed in by definition: that is never hidden from the fallback's gate


def play_result(scan_, previous, log=None, hold=HOLD_SECONDS, check=None):
    """own_play: nobody is signed in and the torrent search ended (no sources, none to stream, or only peers). A verified hosted file replaces that result with a normal
    PLAY result; otherwise `previous` is returned untouched. A cancel stops the scan and is never turned into a play."""
    import own_pipeline
    if scan_ is None:
        return previous
    if previous.kind not in (own_pipeline.NO_SERVICE, own_pipeline.NONE, own_pipeline.FAILED):
        scan_.stop()        # played another way, or canceled: the scan is not wanted any more
        return previous
    found = scan_.wait(hold) if check is None else scan_.wait(hold, check=check)      # `check` only when the caller has a card that can be cancelled
    if not found:
        scan_.stop()
        own_pipeline.line(log, 'hosted: no hosted file, the usual answer follows')
        return previous
    own_pipeline.line(log, 'hosted: playing a hosted file (%s, %.1f GB)' % (found.get('quality') or '?', found['size'] / float(1 << 30)))
    return own_pipeline.Result(own_pipeline.PLAY, url=play_url(found), item={'name': '', 'quality': found.get('quality') or '', 'size': found['size'] / float(1 << 30),
                                                                         'source': 'hosted', 'subtitles': list(found.get('subtitles') or [])}, quality=found.get('quality') or '')

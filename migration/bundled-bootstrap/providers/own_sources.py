"""Our own sports sources (DEC-088, owner 2026-12-05): ask a few sports sites ourselves for the streams of ONE game, no add-on in between.

Free of Kodi, and free of any network code of its own: every request goes through an injected `fetch(url, headers=None) -> (final_url, text)`, so the host tests
run on hand-written fixtures. OFF by default (see enabled()); nothing in the live Sports provider calls this yet.

Flow for one ESPN game: each extractor lists its events, the one event that is THIS game is picked (same league, same two teams, start within
sports_merge.SAME_GAME_WITHIN, game not stale; two different matches are never guessed between), its streams are resolved to plain HLS addresses that
answered with a playlist, and they come back as source dicts of the shape the game page already knows (id, addon, quality, language, play, also) plus
`viewers` where the site says so. The site's name never reaches a source's visible fields: addon is the neutral "Own", and the page shows "Source N" anyway.

`play` is {"e": "OwnSources", "l": {"address": "<hls>|Referer=..&Origin=..&User-Agent=.."}}: not a Crew or Loop route, so sports_source_probe.checkable() is true and
the page may look at it before Play. LIVE BEHAVIOUR IS UNPROVEN: see docs/SCRAPERS.md.
"""
import base64
import calendar
import hashlib
import html as html_lib
import json
import os
import re
import threading
import http.cookiejar
import urllib.request
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from urllib.parse import urlencode, urljoin, urlsplit, quote

import sports_independent as si
import sports_jet
import sports_match
import sports_merge
import sports_source_rank

NAME = 'OwnSources'
ADDON = 'Own'
ENV = 'KODIIOS_OWN_SOURCES'
SETTING = 'own_sources'
TIMEOUT = 12          # seconds one extractor may take in all (listing plus resolving)
STEP = 6              # seconds one request may take
YIELD_WHEN = None     # Windows service only (sports_prefetch sets it): returns True while the person is using the screen, so the background search lets the key handling go first
YIELD_CAP = 4.0       # most seconds one request waits for the person to stop (the search is never abandoned: it goes on after the cap)
YIELD_STEP = 0.05
YIELD_PAUSE = 0.004   # a few ms between requests so Kodi's one interpreter is free for keys


def polite():
    """Called before each request of a background search. With no YIELD_WHEN (the phone, the game page's own search) it does nothing at all."""
    ask = YIELD_WHEN
    if ask is None:
        return
    try:
        waited = 0.0
        while waited < YIELD_CAP and ask():
            time.sleep(YIELD_STEP)
            waited += YIELD_STEP
        time.sleep(YIELD_PAUSE)
    except Exception:
        pass


def _below_normal():
    """Windows: this scraper thread runs a notch under the others (THREAD_PRIORITY_BELOW_NORMAL) while the background search yields. Never raises."""
    if YIELD_WHEN is None or os.name != 'nt':
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -1)
    except Exception:
        pass
MAX_SOURCES = 8
PER_EXTRACTOR = 5     # streams resolved per extractor
TWIN = 120            # two listings of one game whose starts differ by less than this are one listing seen twice
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile Safari/604.1'
_M3U8 = re.compile(r'''https?:(?:\\?/){2}[^\s"'<>]+?\.m3u8(?:[?&][^\s"'<>\\]*)?''', re.I)
_IFRAME = re.compile(r'<iframe\b[^>]*\bsrc\s*=\s*["\']([^"\']+)', re.I)
_BAD_IFRAME = ('getbanner', 'ad.html', 'doubleclick', 'googlesyndication')


def enabled(env=None, setting=None):
    """On unless the env switch KODIIOS_OWN_SOURCES or the setting `own_sources` (a callable returning its text) says 0/false/off/no.
    Owner, 2026-12-05: our scrapers are to replace The Crew and The Loop, so they are asked with them on the phone (an env variable cannot be set there).
    Every source is asked in its own thread and a failure is a log line, so being on cannot break a page."""
    env = os.environ if env is None else env
    for value in (env.get(ENV), setting(SETTING) if callable(setting) else None):
        if str(value or '').strip().lower() in ('0', 'false', 'off', 'no'):
            return False
    return True


def _trace(text):
    """One log line from inside Kodi (counts and error names only, never an address); nothing outside it."""
    try:
        import xbmc
        xbmc.log(text, xbmc.LOGINFO)
    except Exception:
        pass


def host_of(url):
    return (urlsplit(str(url or '')).hostname or '').lower()


def with_headers(address, referer):
    """Kodi's 'address|Header=value&...' form (what sports_source_probe.split_address reads)."""
    parts = urlsplit(referer or address)
    origin = '%s://%s' % (parts.scheme, parts.netloc) if parts.scheme and parts.netloc else ''
    headers = {'User-Agent': UA}
    if referer:
        headers['Referer'] = referer
    if origin:
        headers['Origin'] = origin
    return address + '|' + urlencode(headers, quote_via=quote)


def hls_in(text, base):
    """First .m3u8 address written in a page (also JSON-escaped), made absolute; '' when none."""
    text = (text or '').replace('\\u0026', '&').replace('\\/', '/')
    found = _M3U8.search(text)
    if not found:
        return ''
    return urljoin(base, found.group(0))


def is_playlist(text):
    return str(text or '').lstrip().startswith('#EXTM3U')


TAIFOOD = 'taifood:'    # an embed address that names an issuer reference (own_taifood), not a page


def walk(fetch, url, referer, hops=5):
    """Follow an embed page chain (iframe after iframe) to a playlist that really answered as one. -> (hls address, referer it needs, the playlist body) or None.
    The body is the answer that proved it: a verified source carries it, so nothing refetches it (an edge grant answers only its first 1-3 requests).
    Written from reading the embed chain of the StreamsCenter and Streamed scrapers; only plain pages, no helper that decodes anything."""
    if str(url).startswith(TAIFOOD):          # an issuer reference: a fresh address is minted on every walk (they are short-lived), then fetched like any playlist
        import own_taifood
        address = own_taifood.mint(str(url)[len(TAIFOOD):])
        if not address:
            return None
        try:
            playlist_url, playlist = fetch(address, {'Referer': own_taifood.HOST + '/'})
        except Exception:
            return None
        return (playlist_url, own_taifood.HOST + '/', playlist) if is_playlist(playlist) else None
    for _ in range(hops):
        try:
            final, body = fetch(url, {'Referer': referer})
        except Exception:
            return None
        if is_playlist(body):
            return final, referer, body
        grant = re.search(r'https?://[^\s"\']+?/sh/access/[^\s"\']+?\.json', body or '')       # an edge grant: the same path ending .m3u8 is the playlist
        address = (grant.group(0).rsplit('.', 1)[0] + '.m3u8') if grant else hls_in(body, final)
        if address:
            try:
                playlist_url, playlist = fetch(address, {'Referer': final})
            except Exception:
                return None
            return (playlist_url, final, playlist) if is_playlist(playlist) else None
        frames = [urljoin(final, f.replace('&amp;', '&')) for f in _IFRAME.findall(body or '') if not any(b in f.lower() for b in _BAD_IFRAME)]
        if not frames:
            return None
        url, referer = frames[0], final
    return None


class StreamsCenter:
    """streamcenter.st: listing /game-cards/embed, a game's /watch page names its embed sources, each resolves through an embed chain. No viewer counts."""
    key = 'a'

    def events(self, fetch):
        pages = []

        def get(url):
            pages.append(fetch(url, {'Referer': si.BASE + '/'}))
            return pages[-1]
        items = si.StreamsCenter(get=get).get_items()
        _saw(self, any('game-card' in str(p[1]) for p in pages), len(items))
        return [{'title': i.title, 'league': i.league, 'start': sports_jet.epoch_of(i.starttime), 'ref': i.links[0].address} for i in items if i.links]

    def streams(self, event, fetch):
        address = event['ref']
        if not address.startswith(si.BASE + '/watch/'):
            return []
        game_id = address.rsplit('/', 1)[-1]
        _, page = fetch(address, {'Referer': si.BASE + '/'})
        out = []
        for source_id, provider in dict.fromkeys(si.source_entries(page)):
            api = si.BASE + '/api/stream-link/%s/%s/%s' % (quote(provider, safe=''), quote(game_id, safe=''), quote(source_id, safe=''))
            found = walk(fetch, api, address)
            if found:
                out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': api, 'embed_referer': address, 'viewers': 0, 'quality': '', 'language': ''})
            if len(out) >= PER_EXTRACTOR:
                break
        return out


class Streamed:
    """streamed.pk: JSON API. /api/matches/all-today/popular lists matches (id, title, category, date in ms, sources [{source, id}]); /api/stream/<source>/<id> lists
    its streams (streamNo, language, hd, viewers, embedUrl). Embeds on the hosts below need a decoding helper this layer does not have yet: they are skipped, not guessed."""
    key = 'b'
    BASE = 'https://streamed.pk'
    NEEDS_HELPER = ('embed.st', 'embedsports.top', 'pooembed', 'embedindia')

    def _json(self, fetch, path):
        _, text = fetch(self.BASE + path, {'Referer': self.BASE + '/', 'Accept': 'application/json'})
        return json.loads(text)

    def events(self, fetch):
        try:
            sports = {s['id']: s['name'] for s in self._json(fetch, '/api/sports')}
        except Exception:
            sports = {}
        out = []
        listed = self._json(fetch, '/api/matches/all-today/popular')
        _saw(self, isinstance(listed, list), len(listed))
        for m in listed:
            try:
                date = int(m.get('date') or 0)
                out.append({'title': str(m['title']), 'league': sports.get(m.get('category'), str(m.get('category') or '')), 'start': date // 1000 if date else None,
                            'ref': [(s['source'], s['id']) for s in m.get('sources') or [] if s.get('source') and s.get('id')]})
            except (KeyError, TypeError, ValueError):
                continue
        return out

    def streams(self, event, fetch):
        listed = []
        for source, source_id in event['ref'][:3]:
            try:
                listed.extend(x for x in self._json(fetch, '/api/stream/%s/%s' % (quote(str(source), safe=''), quote(str(source_id), safe=''))) if isinstance(x, dict) and x.get('embedUrl'))
            except Exception:
                continue
        listed.sort(key=lambda x: -int(x.get('viewers') or 0))
        out = []
        for entry in listed:
            embed = str(entry['embedUrl'])
            if any(h in embed for h in self.NEEDS_HELPER):
                continue
            found = walk(fetch, embed, self.BASE + '/')
            if found:
                out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': embed, 'embed_referer': self.BASE + '/', 'viewers': int(entry.get('viewers') or 0), 'quality': '720p' if entry.get('hd') else '',
                            'language': sports_jet.language_of(entry.get('language') or '')})
            if len(out) >= PER_EXTRACTOR:
                break
        return out


class FawaNews:
    """fawanews.sc (owner reports it plays on the phone): the front page lists what is on now ("Team A vs Team B --- CH 1"), with no start time and no reliable league,
    so a listing matches only a game ESPN says is live, by its two teams. An event page writes its stream in three pieces (var d1 + d2 + d3): a plain HLS playlist on a
    host of its own, no grant, no wrapper: a direct address."""
    key = 'c'
    BASE = 'http://www.fawanews.sc/'

    def events(self, fetch):
        self.BASE = base_of('fawanews', FawaNews.BASE.rstrip('/')).rstrip('/') + '/'
        _, page = fetch(self.BASE, {'Referer': self.BASE})
        out = []
        for block in re.split(r'<div class="user-item\b', page)[1:]:
            href = re.search(r'href="([^"#?]+\.html)"', block)
            name = re.search(r'user-item__name">([^<]+)<', block)
            if not href or not name or href.group(1).startswith(('http:', 'https:', '//')):
                continue
            title = re.split(r'\s+-{2,}', html_lib.unescape(name.group(1)).strip())[0].strip()
            playing = re.search(r'user-item__playing">([^<]*)<', block)
            out.append({'title': title, 'league': (html_lib.unescape(playing.group(1)).strip() if playing else ''), 'start': None, 'live_only': True,
                        'ref': urljoin(self.BASE, quote(href.group(1)))})
        _saw(self, 'user-item' in page, len(out))
        return out

    def streams(self, event, fetch):
        _, page = fetch(event['ref'], {'Referer': self.BASE})
        values = dict(re.findall(r'var\s+d([123])\s*=\s*["\']([^"\']*)["\']', page))
        if set(values) != {'1', '2', '3'}:
            return []
        address = urljoin(self.BASE, ''.join(values[k] for k in ('1', '2', '3')))
        if not si.public_url(address):
            return []
        final, body = fetch(address, {'Referer': self.BASE})
        if not is_playlist(body):
            return []
        return [{'address': final, 'referer': self.BASE, 'body': body, 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''}]


class TopSurge:
    """cdnsport.ru lists the matches (start time in UTC, status); topsurge.st lists their channels. A channel is a page on a stream host whose `api/player.php?id=N` answers
    {"url": <player page>}; that page writes a signed playlist address (srcBase). Only the channels of the vertex host are followed: the other host (nexa) sits behind
    a bot challenge. The signed playlist is a direct address (it was not on air at the time of writing, so its playback is unproven)."""
    key = 'd'
    FEED = 'https://cdnsport.ru/data.json'
    CHANNELS = 'https://topsurge.st/api_proxy.php'
    HOSTS = ('s3.vertex.st',)

    def events(self, fetch):
        _, text = fetch(self.FEED, {'Referer': 'https://cdnsport.ru/'})
        out = []
        for m in _listed(self, json.loads(text), 'matches'):
            try:
                start = int(m['timestamp']) // 1000
                title = '%s vs %s' % (m['team1'].strip(), m['team2'].strip()) if m.get('team2') else ''
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            if title and str(m.get('status')).lower() in ('live', 'scheduled', 'upcoming'):
                out.append({'title': title, 'league': m.get('league') or '', 'start': start, 'ref': (m['team1'], m['team2'])})
        return out

    def streams(self, event, fetch):
        _, text = fetch(self.CHANNELS, {'Referer': 'https://topsurge.st/'})
        want = {self._norm(event['ref'][0]) + ' vs ' + self._norm(event['ref'][1]), self._norm(event['ref'][1]) + ' vs ' + self._norm(event['ref'][0])}
        out = []
        for match in json.loads(text).get('matches') or []:
            if self._norm(match.get('matchstr')) not in want:
                continue
            for channel in match.get('channels') or []:
                for link in channel.get('links') or []:
                    parts = urlsplit(str(link))
                    if parts.scheme != 'https' or parts.hostname not in self.HOSTS:
                        continue
                    found = self._resolve(link, fetch)
                    if found:
                        language = 'English' if str(channel.get('language') or '').upper() in ('GB', 'US', 'EN', 'UK', 'IE', 'AU', 'CA') else ''
                        out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': '', 'embed_referer': '', 'viewers': 0,
                                    'quality': sports_jet.quality_of(channel.get('name') or ''), 'language': language})
                    if len(out) >= PER_EXTRACTOR:
                        return out
        return out

    @staticmethod
    def _norm(text):
        return ' '.join(str(text or '').lower().split())

    def _resolve(self, link, fetch):
        parts = urlsplit(link)
        base = '%s://%s/' % (parts.scheme, parts.netloc)
        channel = re.search(r'(?:^|&)id=(\d{1,6})\b', parts.query)
        if not channel:
            return None
        try:
            _, api = fetch(base + 'api/player.php?id=' + channel.group(1), {'Referer': link})
            player = json.loads(api).get('url')
            if not player or urlsplit(player).scheme != 'https':
                return None
            final, page = fetch(player, {'Referer': base})
            playlist = hls_in(page, final)
            if not playlist:
                return None
            referer = '%s://%s/' % tuple(urlsplit(final)[:2])
            final_playlist, body = fetch(playlist, {'Referer': referer})
        except Exception:
            return None
        return (final_playlist, referer, body) if is_playlist(body) else None




_DOMAINS = [None]      # own_domains.Domains of this Kodi session (set by sources_for_game); None in tests: the address written in the extractor is used


def _rules(extractor):
    """The values that break when a site changes; a signed rules file may give others (reader_rules.py)."""
    import reader_rules
    return reader_rules.rules_for('sports:' + extractor.key, extractor.RULES)


def _on_site(path):
    """A link found on a page is put behind the site's own address, so it must be a plain path there."""
    return path.startswith('/') and not path.startswith('//')


# extractor key -> its name in own_domains.SITES, for those that ask base_of() where their site is now
SITE_OF = {'c': 'fawanews', 'e': 'streamseast', 'g': 'streameast_cool', 'h': 'ondemand', 'i': 'streameast_ga', 'j': 'kingdome', 'k': 'streamfree', 'l': 'livetv',
           'o': 'rockylive', 'p': 'sportsbite'}


def resolver():
    """The one own_domains.Domains of this Kodi session: a search, a check and a repair read a site at the same address."""
    if _DOMAINS[0] is None:
        import own_domains
        import proven_addresses
        _DOMAINS[0] = own_domains.Domains(real_fetch, proven=lambda site: proven_addresses.known(proven_addresses.folder(), 'sports:' + site))
    return _DOMAINS[0]


def base_of(site, default):
    """https://<current address of the site> (own_domains), or `default` when no resolver is set or none of its candidates serves the site."""
    resolver = _DOMAINS[0]
    host = resolver.resolve(site) if resolver is not None else ''
    return ('https://' + host) if host else default


def _saw(extractor, form, games):
    """What the listing looked like, for a check (own_providers.check): was it in the form we read, and how many games it named, also those not on yet. A search does not use it."""
    extractor.seen = {'form': bool(form), 'games': int(games)}


def _listed(extractor, data, key):
    """The list (or groups) under `key` of a JSON answer, [] when it has none; `form` says whether the answer had it at all."""
    value = data.get(key) if isinstance(data, dict) else None
    _saw(extractor, isinstance(value, (list, dict)), 0)
    return value or []


def unpack(html):
    """The player pages of streamseast hide their script in an eval(function(h,u,n,t,e,r){...}("<cipher>",_,"<alphabet>",offset,base,_)) packer: the cipher is groups of
    alphabet letters, split by the alphabet letter at index `base`, each group a number in base `base` whose value minus `offset` is one character. Pure arithmetic,
    nothing is executed. '' when the page has no packer."""
    found = re.search(r'eval\(function\(h,u,n,t,e,r\)\{.+?\}\("([^"]+)",\d+,"([^"]+)",(\d+),(\d+),\d+\)', html or '', re.S)
    if not found:
        return ''
    cipher, alphabet, offset, base = found.group(1), found.group(2), int(found.group(3)), int(found.group(4))
    if not 2 <= base < len(alphabet):
        return ''
    digit, out = {c: i for i, c in enumerate(alphabet)}, []
    try:
        for group in cipher.split(alphabet[base]):
            if group:
                value = 0
                for c in group:
                    value = value * base + digit[c]
                out.append(chr(value - offset))
    except (KeyError, ValueError, OverflowError):
        return ''
    return ''.join(out)


class StreamsEast:
    """streamseast (.ws forwards to the live domain, .fans since 2026-12): one page per sport lists its games as `<a class="gm" href="/match/<id>-<slug>" data-ts="<epoch>"
    data-api="up|ft|..">` with the two team names in bold. A game's page names one embed page (more behind tabs, `data-s`); the embed hides its player script in a packer
    that is plain arithmetic (`unpack`), and once the game is on the script names a plain HLS playlist: a direct address, no grant, no wrapper. A game asks only its own sport."""
    key = 'e'
    BASE = 'https://streamseast.fans'
    PAGES = {'NBA': 'nba', 'NFL': 'nfl', 'NHL': 'nhl', 'MLB': 'mlb', 'UFC': 'ufc', 'F1': 'f1'}
    MAX_FRAMES = 3
    RULES = {'mark': 'class="gm', 'card': r'(<a\b[^>]*\bclass="gm\b[^>]*>)(.*?)</a>', 'link': r'href="(/match/[^"#?]+)"', 'time': r'data-ts="(\d{9,11})"',
             'team': r'<span class="tm\b[^>]*>.*?<b>(.*?)</b>', 'league': r'class="lb">([^<]*)<'}

    def page_of(self, game):
        if game.get('league') in self.PAGES:
            return self.PAGES[game['league']]
        return 'soccer' if str(game.get('sport') or '').lower().startswith(('soccer', 'football')) else ''

    def events_for(self, game, fetch):
        page = self.page_of(game)
        return self.events(fetch, [page] if page else [])

    def events(self, fetch, pages=None):
        out, form = [], False
        self.BASE = base_of('streamseast', StreamsEast.BASE)
        rules = _rules(self)
        for page in (list(self.PAGES.values()) + ['soccer'] if pages is None else pages):
            final, text = fetch('%s/%s' % (self.BASE, page), {'Referer': self.BASE + '/'})
            root = '%s://%s' % tuple(urlsplit(final)[:2])
            form = form or 'id="sched"' in text or rules['mark'] in text
            for tag, block in re.findall(rules['card'], text, re.S):
                href, start = re.search(rules['link'], tag), re.search(rules['time'], tag)
                teams = [html_lib.unescape(re.sub(r'<[^>]+>', '', x)).strip() for x in re.findall(rules['team'], block, re.S)]
                league = re.search(rules['league'], block)
                if not href or not _on_site(href.group(1)) or not start or len(teams) != 2 or not all(teams) or 'data-api="ft"' in tag:
                    continue
                out.append({'title': ' vs '.join(teams), 'league': html_lib.unescape(league.group(1)).strip() if league else page, 'start': int(start.group(1)), 'ref': root + href.group(1)})
        _saw(self, form, len(out))
        return out

    def streams(self, event, fetch):
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        out = []
        frames = _IFRAME.findall(page) + re.findall(r'<iframe\b[^>]*\bdata-s\s*=\s*["\']([^"\']+)', page, re.I)
        frames = [urljoin(final, html_lib.unescape(f)) for f in frames]
        for frame in [f for f in dict.fromkeys(frames) if host_of(f) != host_of(final) and si.public_url(f)][:self.MAX_FRAMES]:
            embed, text = fetch(frame, {'Referer': final})
            address = hls_in(unpack(text), embed)       # before the game the script says there is no stream yet
            if not address or not si.public_url(address):
                continue
            playlist_url, playlist = fetch(address, {'Referer': embed})
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': embed, 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''})
        return out


class StreamEastCool:
    """streameast.cool: the front page lists events as `li.f1-podium--item` with a "LIVE" pill on those on air (no start time, so only a live ESPN game is matched, by
    its teams). An event page names one embed page (gooz...); the embed writes its playlist address as a plain base64 string handed to window.atob(...) (no key, no
    cipher: the page is the whole answer); the playlist is a multi-quality HLS list."""
    key = 'g'
    BASE = 'https://streameast.cool'
    RULES = {'mark': 'f1-podium', 'card': r'<li[^>]*f1-podium--item.*?</li>', 'live': r'card-live-pill', 'link': r'href="(https://[^"]+)"',
             'name': r'f1-podium--driver[^>]*>(.*?)</span>\s*(?:<span|</a>)', 'league': r'f1-podium--rank[^>]*>([^<]*)<'}

    def events(self, fetch):
        self.BASE = base_of('streameast_cool', StreamEastCool.BASE)
        _, page = fetch(self.BASE + '/', {'Referer': self.BASE + '/'})
        out = []
        rules = _rules(self)
        cards = re.findall(rules['card'], page, re.S)
        _saw(self, rules['mark'] in page, len(cards))
        for block in cards:
            if not re.search(rules['live'], block):
                continue
            href = re.search(rules['link'], block)
            name = re.search(rules['name'], block, re.S)
            league = re.search(rules['league'], block)
            if not href or not name or host_of(href.group(1)) != host_of(self.BASE):
                continue
            title = html_lib.unescape(re.sub(r'<[^>]+>', '', name.group(1))).strip()
            out.append({'title': title, 'league': html_lib.unescape(league.group(1)).strip() if league else '', 'start': None, 'live_only': True, 'ref': href.group(1)})
        return out

    def streams(self, event, fetch):
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        out = []
        for frame in dict.fromkeys(f for f in _IFRAME.findall(page) if f.startswith('https://') and host_of(f) != host_of(self.BASE)):
            embed, text = fetch(frame, {'Referer': final})
            coded = re.search(r"atob\(\s*['\"]([A-Za-z0-9+/=]{16,400})['\"]\s*\)", text)
            if not coded:
                continue
            try:
                address = base64.b64decode(coded.group(1)).decode('ascii')
            except (ValueError, UnicodeDecodeError):
                continue
            if not address.startswith('https://') or not si.public_url(address):
                continue
            playlist_url, playlist = fetch(address, {'Referer': embed})
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': embed, 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''})
        return out


class OnDemand:
    """ondemand.st: a JSON API lists every event (`/papi/api/streams`: categories of streams with id, name, league, home/away team names, starts_at epoch seconds, status,
    viewers); `/papi/extract-url/<id>` answers with a signed HLS playlist address (`hlsUrl`, a short token in its query). Plain JSON, no helper, no decoding."""
    key = 'h'
    BASE = 'https://ondemand.st'

    def events(self, fetch):
        self.BASE = base_of('ondemand', OnDemand.BASE)
        _, body = fetch(self.BASE + '/papi/api/streams', {'Referer': self.BASE + '/'})
        data = json.loads(body)
        out = []
        for category in _listed(self, data, 'streams'):
            for item in category.get('streams') or []:
                teams = item.get('teams') or {}
                home, away = (teams.get('home') or {}).get('name') or '', (teams.get('away') or {}).get('name') or ''
                title = '%s vs %s' % (home, away) if home and away else str(item.get('name') or '')
                if not item.get('id') or not title or item.get('always_live'):
                    continue
                out.append({'title': title, 'league': str(item.get('league') or category.get('category') or ''), 'start': item.get('starts_at') or None,
                            'live': item.get('status') == 'live', 'viewers': int(item.get('viewers') or 0), 'ref': str(item['id'])})
        return out

    def streams(self, event, fetch):
        _, body = fetch('%s/papi/extract-url/%s' % (self.BASE, quote(event['ref'], safe='')), {'Referer': self.BASE + '/'})
        data = json.loads(body)
        address = data.get('hlsUrl') if data.get('success') else ''
        if not address or not si.public_url(address):
            return []
        playlist_url, playlist = fetch(address, {'Referer': self.BASE + '/'})
        if not is_playlist(playlist):
            return []
        return [{'address': playlist_url, 'referer': self.BASE + '/', 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''}]  # the site counts people per game, not per stream: copying that onto its one stream said 'N watching' about the wrong thing (ISSUE-632)


class StreamEastGa:
    """v2.streameast.ga: the address forwards through a single-sign-on handoff (auth.streamea.st sets a cookie, then sends you back), which loops forever without cookies:
    that is all the "redirect loop" was, so `real_fetch` keeps an in-memory cookie jar like any browser. The front page lists events as `a.m-card`, those on air with a
    LIVE pill and a start epoch in `data-time`; an event page names an embed (wikisport.info/strm/N.php), which names a player page whose script holds a plain
    `const streamUrls=[...m3u8?st=..&e=..]` list: signed HLS addresses, no decoding."""
    key = 'i'
    BASE = 'https://v2.streameast.ga'
    RULES = {'mark': 'm-card', 'card': r'<a class="m-card[^"]*m-card--live[^"]*" href="(/[^"]+)"[^>]*?data-time="(\d+)".*?m-card__title">([^<]*)',
             'listed': r'<a class="m-card[ "]'}

    def events(self, fetch):
        self.BASE = base_of('streameast_ga', StreamEastGa.BASE)
        _, page = fetch(self.BASE + '/', {'Referer': self.BASE + '/'})
        out = []
        rules = _rules(self)
        for href, when, title in re.findall(rules['card'], page, re.S):
            if not _on_site(href) or not when.isdigit():
                continue
            out.append({'title': html_lib.unescape(title).strip(), 'league': href.strip('/').split('/')[0], 'start': int(when), 'ref': self.BASE + href})
        _saw(self, rules['mark'] in page, len(re.findall(rules['listed'], page)))
        return out

    def streams(self, event, fetch):
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        out = []
        for frame in dict.fromkeys(f for f in _IFRAME.findall(page) if f.startswith('https://') and 'sso-frame' not in f and host_of(f) != host_of(self.BASE)):
            found = walk(fetch, frame.replace('&amp;', '&'), final)
            if found:
                out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''})
        return out


class Kingdome:
    """kingdome.li: `/api/matches` is plain JSON (categories of matches with `kick` ISO time, `match` title and the embed page `url`). The embed page's script builds the
    playlist as `https://<media host>/<channel>?x=.m3u8` (the channel is the last part of the embed path) and answers it without any header or cookie. Its segments are
    PNG images (stego-wrapped MPEG-TS; own_segment._strip_png recovers it, checked: 100 % sync bytes) so the stream goes through own_proxy: `embed` is the playlist address
    itself, which own_proxy.walk accepts when it answers as a playlist."""
    key = 'j'
    BASE = 'https://kingdome.li'

    def events(self, fetch):
        self.BASE = base_of('kingdome', Kingdome.BASE)
        _, body = fetch(self.BASE + '/api/matches', {'Referer': self.BASE + '/'})
        out = []
        listed = json.loads(body)
        _saw(self, isinstance(listed, list), 0)
        for category in listed:
            for m in category.get('matches') or []:
                try:
                    start = calendar.timegm(time.strptime(m['kick'], '%Y-%m-%dT%H:%M:%SZ'))
                except (KeyError, ValueError):
                    continue
                if str(m.get('url') or '').startswith('https://') and m.get('match'):
                    out.append({'title': str(m['match']), 'league': str(category.get('category') or '').replace('-', ' '), 'start': start, 'ref': m['url']})
        return out

    def streams(self, event, fetch):
        embed, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        host = re.search(r"src\s*=\s*['\"](https://[^'\"/]+/)['\"]\s*\+\s*ch\s*\+\s*['\"]\?x=\.m3u8", page)
        channel = re.sub(r'[^A-Za-z0-9_-]', '', urlsplit(event['ref']).path.rsplit('/', 1)[-1])
        if not host or not channel or not si.public_url(host.group(1)):
            return []
        address = '%s%s?x=.m3u8' % (host.group(1), channel)
        playlist_url, playlist = fetch(address, {'Referer': embed})
        if not is_playlist(playlist):
            return []
        return [{'address': playlist_url, 'referer': embed, 'body': playlist, 'embed': address, 'embed_referer': embed, 'viewers': 0, 'quality': '', 'language': ''}]


class StreamFree:
    """streamfree.top: `/api/v1/streams` is plain JSON (name, league, `match_timestamp`, `iframe` = the embed page on the player host). The embed page itself states the
    rest in the open: `const _0x = {"<variant>": {_t,_ta,_e,_s,_sa}}` (the signed-address parameters, `_e` an expiry epoch, hours ahead) and a call to
    `/get-stream-key/<key>` whose answer names the server (`externalcdn` -> `/live-externalcdn/<variant>/index.m3u8`, another name -> `/live-cdn/...`, `origin` -> `/live/...`).
    Nothing is executed or decoded: the parameters are read from the page's JSON and the address is built the way the page's own script builds it. Segments are WebP/PNG
    wrapped MPEG-TS on an image CDN, so the stream goes through own_proxy (`embed` = the signed playlist address; the proxy re-reads it before `_e`)."""
    key = 'k'
    BASE = 'https://streamfree.top'
    SERVER_PATH = {'externalcdn': '/live-externalcdn/', 'origin': '/live/'}

    def events(self, fetch):
        self.BASE = base_of('streamfree', StreamFree.BASE)
        _, body = fetch(self.BASE + '/api/v1/streams', {'Referer': self.BASE + '/', 'Accept': 'application/json'})
        out = []
        for s in _listed(self, json.loads(body), 'streams'):
            iframe = str(s.get('iframe') or '')
            if s.get('name') and iframe.startswith('https://') and isinstance(s.get('match_timestamp'), int):
                out.append({'title': str(s['name']), 'league': str(s.get('league') or s.get('category') or ''), 'start': s['match_timestamp'], 'ref': iframe})
        return out

    def streams(self, event, fetch):
        embed, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        variant = re.sub(r'[^A-Za-z0-9_-]', '', urlsplit(event['ref']).path.rsplit('/', 1)[-1])
        table = re.search(r'const _0x = (\{.*?\})\s*(?:;|\n)', page, re.S)
        key = re.search(r"/get-stream-key/([A-Za-z0-9_-]+)", page)
        if not (variant and table and key):
            return []
        try:
            params = json.loads(table.group(1))[variant]
        except (ValueError, KeyError, TypeError):
            return []
        origin = '%s://%s' % urlsplit(embed)[:2]
        _, answer = fetch(origin + '/get-stream-key/' + key.group(1), {'Referer': embed, 'Accept': 'application/json'})
        info = json.loads(answer)
        if info.get('is_external') and info.get('external_url'):
            address = str(info['external_url'])          # the page plays an outside address as it is
        else:
            server = str(info.get('server_name') or 'origin')
            prefix = self.SERVER_PATH.get(server, '/live-cdn/')
            query = '_t=%s&_ta=%s&_e=%s&_s=%s&_sa=%s' % tuple(str(params.get(k) or '') for k in ('_t', '_ta', '_e', '_s', '_sa'))
            address = '%s%s%s/index.m3u8?%s' % (origin, prefix, variant, query)
        if not si.public_url(address) or time.time() > int(params.get('_e') or 0) - 60:
            return []
        try:
            playlist_url, playlist = fetch(address, {'Referer': embed})
        except urllib.error.HTTPError as error:
            if error.code in (403, 404):      # this channel has no feed on air (the site lists matches before and after theirs): not a site-wide refusal
                return []
            raise
        if not is_playlist(playlist):
            return []
        return [{'address': playlist_url, 'referer': embed, 'body': playlist, 'embed': address, 'embed_referer': embed, 'viewers': 0, 'quality': '', 'language': ''}]


class LiveTV:
    """livetv.sx: the English front page lists what is on now (`a.live` links to `/enx/eventinfo/<id>_<slug>/`, title "Home &ndash; Away"; no usable kick-off or league there,
    so these match by their two teams, live games only). An event page lists its links as `webplayer2.php?t=<type>&c=<channel>&eid=&lid=...`; for type `tvope` that page
    iframes `<player host>/p2p/?id=<channel>`, whose page states in the open `window.__p2pPlayer = {"stream": "//<cdn>/hls/stream<name>/index.m3u8?cst=<token>"}`: a plain HLS
    playlist with plain MPEG-TS segments (checked: no PNG wrapper). Nothing is decoded or executed; other link types (`ifr`, `alieztv`) are not read."""
    key = 'l'
    BASE = 'https://livetv.sx'
    LINKS = 3      # channel links read per event: a few, not every mirror
    RULES = {'card': r'<a class="live" href="(/enx/eventinfo/[^"]+)">([^<]+)</a>', 'listed': r'href="(/enx/eventinfo/[^"]+)"',
             'link': r'href="(/webplayer2\.php\?t=tvope&[^"]+)"'}

    def events(self, fetch):
        self.BASE = base_of('livetv', LiveTV.BASE)
        _, page = fetch(self.BASE + '/enx/', {'Referer': self.BASE + '/'})
        out, seen = [], set()
        rules = _rules(self)
        for href, title in re.findall(rules['card'], page):
            if _on_site(href) and href not in seen and '&ndash;' in title:
                seen.add(href)
                out.append({'title': html_lib.unescape(title).replace(' – ', ' vs '), 'league': '', 'start': None, 'live_only': True, 'ref': self.BASE + href})
        named = set(re.findall(rules['listed'], page))
        _saw(self, named, len(named))
        return out

    def streams(self, event, fetch):
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/enx/'})
        out = []
        for href in [h for h in dict.fromkeys(re.findall(_rules(self)['link'], page)) if _on_site(h)][:self.LINKS]:
            _, player = fetch(self.BASE + html_lib.unescape(href), {'Referer': final})
            frame = next((f for f in _IFRAME.findall(player) if '/p2p/' in f), '')
            frame = ('https:' + frame) if frame.startswith('//') else frame
            if not frame.startswith('https://'):
                continue
            embed, body = fetch(frame, {'Referer': self.BASE + '/'})
            found = re.search(r'window\.__p2pPlayer\s*=\s*(\{.*?\});', body, re.S)
            try:
                stream = str(json.loads(found.group(1)).get('stream') or '') if found else ''
            except ValueError:
                stream = ''
            stream = ('https:' + stream) if stream.startswith('//') else stream
            if not stream.startswith('https://') or not si.public_url(stream):
                continue
            playlist_url, playlist = fetch(stream, {'Referer': embed})
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': embed, 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': 0, 'quality': '', 'language': ''})
            time.sleep(0.3)
        return out


class CdnLive:
    """cdnlivetv.tv: a documented public API on its free plan (`api.cdnlivetv.tv/api/v1/events/sports/?user=cdnlivetv&plan=free`): events by sport (golf, motorsport and UFC
    included) with their start in UTC and the channels that carry them. A channel's player page writes its playlist address as a few base64 strings joined in the page's
    own script (no key, no cipher: decoding them is the whole step); the playlist is an HLS list. Only events that name channels are listed."""
    key = 'm'
    API = 'https://api.cdnlivetv.tv/api/v1/events/sports/?user=cdnlivetv&plan=free'
    BASE = 'https://cdnlivetv.tv'
    MAX_CHANNELS = 3

    def events(self, fetch):
        _, body = fetch(self.API, {'Referer': self.BASE + '/'})
        try:
            groups = _listed(self, json.loads(body), 'cdn-live-tv') or {}
        except (ValueError, AttributeError):
            _saw(self, False, 0)
            return []
        out = []
        for sport, items in groups.items():
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict) or item.get('status') == 'CANC' or not item.get('channels') or not item.get('event'):
                    continue
                try:
                    start = calendar.timegm(time.strptime(str(item.get('start')), '%Y-%m-%d %H:%M'))
                except ValueError:
                    start = None
                out.append({'title': str(item['event']), 'league': ('%s %s' % (item.get('tournament') or '', sport)).strip(), 'start': start,
                            'ref': [(c.get('url'), c.get('channel_name') or '', c.get('viewers') or 0) for c in item['channels'] if c.get('url')]})
        return out

    @staticmethod
    def address_in(page):
        """The playlist address a player page spells out: `var a='..'; var b='..'; var c=f(a)+f(b);` with f a url-safe base64 decoder. '' when it is not written that way."""
        parts = dict(re.findall(r"var (\w+)\s*=\s*'([A-Za-z0-9_-]{2,})'\s*;", page or ''))
        joined = re.search(r'var \w+\s*=\s*(\w+\(\w+\)(?:\s*\+\s*\w+\(\w+\))+)\s*;', page or '')
        if not joined:
            return ''
        text = ''
        for name in re.findall(r'\((\w+)\)', joined.group(1)):
            piece = parts.get(name)
            if piece is None:
                return ''
            try:
                text += base64.urlsafe_b64decode(piece + '=' * (-len(piece) % 4)).decode('utf-8')
            except (ValueError, UnicodeDecodeError):
                return ''
        return text if text.startswith('https://') and '.m3u8' in text else ''

    def streams(self, event, fetch):
        out = []
        for url, name, viewers in event['ref']:
            if len(out) >= self.MAX_CHANNELS:
                break
            if host_of(url) != host_of(self.BASE):
                continue
            try:
                player, page = fetch(url, {'Referer': self.BASE + '/'})
                address = self.address_in(page)
                if not address or not si.public_url(address):
                    continue
                playlist_url, playlist = fetch(address, {'Referer': player})
            except Exception:
                continue
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': player, 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': int(viewers or 0),
                            'quality': sports_jet.quality_of(name), 'language': sports_jet.language_of(name)})
        return out


class CrackStreams:
    """crackstreams.st (the methstreams / foxtrend family): a sport page lists events as `<a class="ev ... is-live" href="/event/..." title=".." data-start="epoch">`; an event
    page names up to a few feeds (`.../event/<slug>/main/N`); a feed page embeds a relay page which embeds the issuer's player (own_taifood.HOST/embed-noads/<ref>). The issuer
    (own_taifood) hands out a short-lived 1080p playlist for <ref>, so the source is `taifood:<ref>`: own_proxy asks for a fresh address on every refresh. Events carry a start
    time and both teams, so they are matched by those alone (`any_league`)."""
    key = 'n'
    BASE = 'https://crackstreams.st'
    # Owner 2026-12-15 ("no sources for college games"): the site has no college pages, it lists college basketball on its NBA page and college football on its NFL page (checked
    # live: Duke, UConn and Ole Miss on /NBA, Tulsa on /NFL). A college game asked for no page, so the site answered "no match" for every one of them.
    PAGES = {'NBA': 'NBA', 'NFL': 'NFL', 'MLB': 'MLB', 'NHL': 'NHL', 'F1': 'F1', 'UFC': 'MMA-Boxing', 'PGA': 'Golf', 'LPGA': 'Golf', 'NCAAB': 'NBA', 'NCAAF': 'NFL'}
    MAX_FEEDS = 3
    _EVENT = re.compile(r'<a\b[^>]*href="(/event/[^"#?]+)"[^>]*>', re.S)

    def page_of(self, game):
        if game.get('league') in self.PAGES:
            return self.PAGES[game['league']]
        sport = str(game.get('sport') or '').lower()
        return 'Soccer' if sport.startswith(('soccer', 'football')) else ('Golf' if sport == 'golf' else ('F1' if sport == 'motorsport' else ''))

    def events_for(self, game, fetch):
        page = self.page_of(game)
        return self.events(fetch, ['home'] + ([page] if page else []))

    def events(self, fetch, pages=None):
        out, seen, form = [], set(), False
        for page in (['home'] + list(dict.fromkeys(self.PAGES.values())) + ['Soccer'] if pages is None else pages):
            final, text = fetch('%s/%s' % (self.BASE, page), {'Referer': self.BASE + '/'})
            for tag in re.findall(r'<a\b[^>]*href="/event/[^"#?]+"[^>]*>', text, re.S):
                href = re.search(r'href="([^"]+)"', tag).group(1)
                title = re.search(r'title="([^"]+)"', tag)
                start = re.search(r'data-start="(\d{9,11})"', tag)
                if href in seen or not title or not start:
                    continue
                seen.add(href)
                live = 'is-live' in tag      # the site's own start time can be an hour or two off ESPN's: a game on now is matched by its two teams alone
                out.append({'title': html_lib.unescape(title.group(1)).strip(), 'league': page if page != 'home' else '', 'start': None if live else int(start.group(1)),
                            'live_only': live, 'any_league': True, 'live': live, 'ref': self.BASE + href})
            form = form or '/event/' in text
        _saw(self, form, len(out))
        return out

    def streams(self, event, fetch):
        if not event.get('live'):
            return []
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        feeds = list(dict.fromkeys(f for f in re.findall(r'href="(https://[^"]+/event/[^"]+/main/\d+)"', page) if si.public_url(f)))[:self.MAX_FEEDS]
        out = []
        _trace('crackstreams: %d feed page(s) on the event page (%d bytes)' % (len(feeds), len(page or '')))
        for feed in feeds:
            try:
                ref = self.issuer_ref(feed, final, fetch)
                if not ref:
                    _trace('crackstreams: a feed page named no issuer player')
                    continue
                import own_taifood
                address = own_taifood.mint(ref)
                if not address:
                    continue
                playlist_url, playlist = fetch(address, {'Referer': own_taifood.HOST + '/'})
            except Exception as error:
                try:
                    heads = getattr(error, 'headers', None)
                    seen = ' server=%s cf=%s' % ((heads.get('server') if heads else '') or '-', (heads.get('cf-mitigated') or heads.get('cf-ray') or '-') if heads else '-')
                    body = (error.read(160) or b'').decode('utf-8', 'replace').replace('\n', ' ')[:100] if hasattr(error, 'read') else ''
                except Exception:
                    seen, body = '', ''
                _trace('crackstreams: a feed failed (%s %s)%s %s' % (type(error).__name__, str(getattr(error, 'reason', '') or error)[:60], seen, body))
                continue
            if not is_playlist(playlist):
                _trace('crackstreams: the minted address answered something that is not a playlist')
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': own_taifood.HOST + '/', 'body': playlist, 'embed': TAIFOOD + ref, 'embed_referer': own_taifood.HOST + '/',
                            'viewers': 0, 'quality': sports_jet.quality_of(playlist), 'language': ''})
        return out

    @staticmethod
    def issuer_ref(url, referer, fetch, hops=4):
        """Follow a feed page's frames until one is the issuer's player; its reference is the path after /embed/ or /embed-noads/. '' when the chain ends elsewhere."""
        import own_taifood
        for _ in range(hops):
            final, body = fetch(url, {'Referer': referer})
            for frame in _IFRAME.findall(body or '') + re.findall(r"""\.src\s*=\s*["'](https://[^"']+)["']""", body or ''):
                frame = urljoin(final, frame.replace('&amp;', '&'))
                if own_taifood.issuer(frame):
                    return own_taifood.ref_of(frame)
            frames = [urljoin(final, f.replace('&amp;', '&')) for f in _IFRAME.findall(body or '') if si.public_url(urljoin(final, f))]
            frames += [f for f in re.findall(r"""\.src\s*=\s*["'](https://[^"']+)["']""", body or '') if si.public_url(f)]
            if not frames:
                return ''
            url, referer = frames[0], final
        return ''


class RockyLive:
    """rockylive.st, now rockyvideo.st: the front page lists its games as `<a class="event-card .." data-fav-title data-fav-league data-fav-start="<epoch>" href="/watch/<id>/..">`.
    A game's page has a button per source (`data-source-url`, a page of the site itself) and that page frames the player. A frame of the taifood issuer names the reference
    own_taifood mints a fresh playlist for, so own_proxy mints again on every refresh; any other frame is followed like every embed chain (walk)."""
    key = 'o'
    BASE = 'https://rockyvideo.st'
    MAX_STREAMS = 3

    def events(self, fetch):
        self.BASE = base_of('rockylive', RockyLive.BASE)
        final, page = fetch(self.BASE + '/', {'Referer': self.BASE + '/'})
        out, seen = [], set()
        for tag in re.findall(r'<a\b[^>]*\bdata-fav-start=[^>]*>', page, re.S):
            value = dict(re.findall(r'([a-z-]+)="([^"]*)"', tag))
            href, title = value.get('href', ''), html_lib.unescape(value.get('data-fav-title', '')).strip()
            if not href.startswith('/watch/') or href in seen or not title or not re.fullmatch(r'\d{9,11}', value.get('data-fav-start', '')):
                continue
            seen.add(href)
            out.append({'title': title.replace(' - ', ' vs ', 1), 'league': html_lib.unescape(value.get('data-fav-league', '')).strip(), 'start': int(value['data-fav-start']),
                        'ref': urljoin(final, href)})
        _saw(self, 'data-fav-start=' in page or 'class="rv-index"' in page, len(out))
        return out

    def streams(self, event, fetch):
        import own_taifood
        final, page = fetch(event['ref'], {'Referer': self.BASE + '/'})
        out = []
        for path in list(dict.fromkeys(re.findall(r'data-source-url="(/[^"]+)"', page)))[:self.MAX_STREAMS]:
            url = urljoin(final, html_lib.unescape(path))
            try:
                embed, body = fetch(url, {'Referer': final})
            except Exception:
                continue
            frame = next((urljoin(embed, html_lib.unescape(f)) for f in _IFRAME.findall(body)), '')
            if not si.public_url(frame):
                continue
            ref = own_taifood.ref_of(frame)
            found = walk(fetch, TAIFOOD + ref if ref else frame, embed)
            if found:
                again, referer = (TAIFOOD + ref, own_taifood.HOST + '/') if ref else (frame, embed)
                out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': again, 'embed_referer': referer, 'viewers': 0,
                            'quality': sports_jet.quality_of(found[2]), 'language': ''})
        return out


class SportsBite:
    """sportsbite.org: one JSON list (`/api/forestgump/matches`: days of events with title, start, category, `is_live`, and a list of streams, each an embed page of the site itself).
    An embed page writes its playlist path as `var source = window.atob("<base64>")`, a plain path on the same site: no key, no cipher. The playlist is a multi-quality HLS list."""
    key = 'p'
    BASE = 'https://sportsbite.org'
    MAX_STREAMS = 3

    def events(self, fetch):
        self.BASE = base_of('sportsbite', SportsBite.BASE)
        _, body = fetch(self.BASE + '/api/forestgump/matches', {'Referer': self.BASE + '/'})
        try:
            days = _listed(self, json.loads(body), 'days')
        except (ValueError, AttributeError):
            _saw(self, False, 0)
            return []
        out = []
        for day in days:
            for item in (day.get('events') or []) if isinstance(day, dict) else []:
                if not isinstance(item, dict) or not item.get('title') or not item.get('streams'):
                    continue
                try:
                    start = calendar.timegm(time.strptime(str(item.get('start'))[:19], '%Y-%m-%dT%H:%M:%S'))
                except ValueError:
                    start = None
                live = bool(item.get('is_live'))
                out.append({'title': html_lib.unescape(str(item['title'])).strip(), 'league': ('%s %s' % (item.get('category') or '', item.get('tournament_slug') or '')).strip(),
                            'start': None if live else start, 'live_only': live, 'any_league': True, 'live': live,
                            'ref': [(x.get('manifest_url'), x.get('quality') or '', x.get('language') or '', x.get('viewers') or 0) for x in item['streams']
                                    if isinstance(x, dict) and x.get('manifest_url') and x.get('status', 'online') == 'online']})
        return out

    def streams(self, event, fetch):
        if not event.get('live'):
            return []
        out = []
        for embed, quality, language, viewers in event['ref']:
            if len(out) >= self.MAX_STREAMS:
                break
            if not isinstance(embed, str) or host_of(embed) != host_of(self.BASE):
                continue
            try:
                final, page = fetch(embed, {'Referer': self.BASE + '/'})
                coded = re.search(r'var source\s*=\s*window\.atob\(\s*["\']([A-Za-z0-9+/=_-]{8,600})["\']\s*\)', page)
                if not coded:
                    continue
                path = base64.b64decode(coded.group(1) + '=' * (-len(coded.group(1)) % 4)).decode('ascii')
                address = urljoin(final, path)
                if not si.public_url(address) or host_of(address) != host_of(self.BASE):
                    continue
                playlist_url, playlist = fetch(address, {'Referer': final})
            except Exception:
                continue
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': final, 'body': playlist, 'embed': '', 'embed_referer': '', 'viewers': int(viewers or 0),
                            'quality': sports_jet.quality_of(playlist) or sports_jet.quality_of(quality), 'language': language if language in ('English', 'Spanish') else ''})
        return out


class ReedStreams:
    """reedstreams.pk: its API (`api.reedstreams.link/api/matches/live`) lists the games on now with teams, start (epoch ms) and sources; the sources that point at the taifood
    issuer name its reference in their embed address (`.../embed/<ref>`), so they are minted like RockyLive's (own_taifood) and own_proxy mints again on every refresh. Sources
    on other hosts are left alone."""
    key = 'q'
    API = 'https://api.reedstreams.link/api/matches/live'
    BASE = 'https://reedstreams.pk'
    MAX_STREAMS = 3

    def events(self, fetch):
        import own_taifood
        _, body = fetch(self.API, {'Referer': self.BASE + '/'})
        try:
            listed = json.loads(body)
        except ValueError:
            _saw(self, False, 0)
            return []
        _saw(self, isinstance(listed, list), len(listed) if isinstance(listed, list) else 0)
        out = []
        for item in listed if isinstance(listed, list) else []:
            if not isinstance(item, dict) or not item.get('title') or not isinstance(item.get('date'), int):
                continue
            refs = []
            for source in item.get('sources') or []:
                address = str(source.get('embedUrl') or '') if isinstance(source, dict) else ''
                ref = own_taifood.ref_of(address)
                if ref:
                    refs.append((ref, str(source.get('name') or '')))
            if refs:
                out.append({'title': html_lib.unescape(str(item['title'])).strip(), 'league': '%s %s' % (item.get('league_name') or '', item.get('category') or ''),
                            'start': item['date'] // 1000, 'any_league': True, 'ref': refs})
        return out

    def streams(self, event, fetch):
        import own_taifood
        out = []
        for ref, name in event['ref']:
            if len(out) >= self.MAX_STREAMS:
                break
            address = own_taifood.mint(ref)
            if not address:
                continue
            try:
                playlist_url, playlist = fetch(address, {'Referer': own_taifood.HOST + '/'})
            except Exception:
                continue
            if is_playlist(playlist):
                out.append({'address': playlist_url, 'referer': own_taifood.HOST + '/', 'body': playlist, 'embed': TAIFOOD + ref, 'embed_referer': own_taifood.HOST + '/',
                            'viewers': 0, 'quality': sports_jet.quality_of(playlist) or sports_jet.quality_of(name), 'language': sports_jet.language_of(name)})
        return out


class GolyGoals:
    """The game feed behind gostreameast.one and golygoals.com (own_strm: cdn.strm-api.org, decoded by us). One request lists every game with its embeds (StreamEast's and
    StreamCenter's own embed pages), flagged live or not and timed in epoch milliseconds, so games are matched by teams and time like the other listings. Each embed is
    walked to a playlist; the StreamEast ones hand it over as a plain base64 string to window.atob(...)."""
    key = 'r'      # was 'h', the same as OnDemand: their results, rest timers and source ids shared one slot (ISSUE-627)

    def events(self, fetch):
        import own_strm
        _, text = fetch('%s?t=%s' % (own_strm.FEED, time.strftime('%Y%m%d%H%M', time.gmtime())), {'Referer': own_strm.SITE})
        out = []
        listed = _listed(self, own_strm.decode(text), 'matches')
        _saw(self, self.seen['form'], sum(1 for m in listed if not m.get('finished')))
        for m in listed:
            streams = [x for x in (m.get('streams') or []) if isinstance(x, dict)]
            if not m.get('live') or m.get('finished') or not streams:
                continue
            stamp = m.get('timestamp')
            start = stamp / 1000.0 if isinstance(stamp, (int, float)) and stamp > 10 ** 11 else sports_jet.epoch_of(m.get('starts_at') or '')
            out.append({'title': str(m.get('title') or ''), 'league': str(m.get('sport_name') or ''), 'start': start, 'ref': str(m.get('id')), 'streams': streams})
        return out

    @staticmethod
    def _address(stream):
        for key in ('real_url', 'embed_url'):
            url = str(stream.get(key) or '')
            if url.startswith('https://') and host_of(url) not in ('golygoals.com', 'www.golygoals.com') and si.public_url(url):
                return url
        return ''

    def streams(self, event, fetch):
        import own_strm
        out = []
        for stream in event.get('streams') or []:
            if stream.get('web_url') is None and stream.get('origin') == 'generated' and any(self._address(s) == self._address(stream) for s in out):
                continue
            embed = self._address(stream)
            if not embed or any(x['embed'] == embed for x in out):
                continue
            found = walk(fetch, embed, own_strm.SITE)
            if not found:
                try:
                    final, text = fetch(embed, {'Referer': own_strm.SITE})
                    coded = re.search(r"atob\(\s*['\"]([A-Za-z0-9+/=]{16,400})['\"]\s*\)", text)
                    address = base64.b64decode(coded.group(1)).decode('ascii') if coded else ''
                    if address.startswith('https://') and si.public_url(address):
                        playlist_url, playlist = fetch(address, {'Referer': final})
                        found = (playlist_url, final, playlist) if is_playlist(playlist) else None
                except Exception:
                    found = None
            if found:
                out.append({'address': found[0], 'referer': found[1], 'body': found[2], 'embed': embed, 'embed_referer': own_strm.SITE, 'viewers': 0, 'quality': '',
                            'language': str(stream.get('language') or '')})
            if len(out) >= PER_EXTRACTOR:
                break
        return out


EXTRACTORS = (StreamsCenter, FawaNews, TopSurge, StreamsEast, StreamEastCool, OnDemand, StreamEastGa, Kingdome, StreamFree, LiveTV, CdnLive, CrackStreams, RockyLive, SportsBite, ReedStreams, GolyGoals)      # Streamed is closed (docs/SCRAPERS.md): kept as code, not asked


EVENT_DAYS = 3 * 86400    # a golf week or a race weekend: the site's start and ESPN's first session can be days apart
_FILLER = {'the', 'of', 'at', 'in', 'de', 'and', 'live', 'stream', 'streams', 'watch', 'online', 'free', 'hd', 'vs', 'v', 'round', 'rd', 'day',
           'formula', '1', 'f1', 'grand', 'prix', 'gp', 'championship', 'tour', 'golf', 'pga', 'lpga', 'tournament', 'race', 'qualifying', 'quali',
           'practice', 'sprint', 'fp1', 'fp2', 'fp3', 'session', 'free', 'final', 'finals'}
_SESSION_WORDS = (('practice', 'practice'), ('fp1', 'practice'), ('fp2', 'practice'), ('fp3', 'practice'), ('qualifying', 'qualifying'), ('quali', 'qualifying'),
                  ('sprint', 'sprint'), ('race', 'race'))
_SPORT_CUES = {'Golf': ('golf', 'pga', 'lpga', 'masters', 'open', 'tour'), 'Motorsport': ('motorsport', 'f1', 'formula', 'grand prix', ' gp', 'motogp', 'nascar', 'indycar')}


def _event_words(text):
    return {w for w in sports_merge.tokens(text) if w not in _FILLER and not (w.isdigit() and len(w) == 4)}


def _sessions(text):
    low = ' %s ' % re.sub(r'[^a-z0-9 ]+', ' ', str(text or '').lower())
    return {kind for word, kind in _SESSION_WORDS if ' %s ' % word in low}


def event_game(game):
    """True for a game ESPN lists as one event (a golf tournament, a race weekend): its title is a single name, with no second team."""
    return not str((game.get('home') or {}).get('name') or '').strip()


def _event_in_time(game, now=None):
    """A live tournament or race weekend may be days old; an upcoming one is looked for only inside sports_match.EARLY, like any game."""
    now = time.time() if now is None else now
    start = game.get('start') or 0
    if game.get('state') == 'live':
        return bool(start) and 0 <= now - start <= 6 * 86400
    return sports_match.status(game, now) == 'upcoming'


def event_matches(game, event, now=None):
    """Owner, 2026-12-05: golf and F1 must be included. A site's event is this tournament or race weekend when it is the same sport, shares a distinctive word of the
    name (a venue or a tournament: 'vegas', 'sentry'), starts within EVENT_DAYS (or is listed as on now while ESPN says the game is live), and, when both name a
    session (practice, qualifying, sprint, race), names the same one."""
    title = str(event.get('title') or '')
    low = ' %s ' % title.lower()
    cues = _SPORT_CUES.get(game.get('sport'), ())
    league_text = ' %s %s ' % (str(event.get('league') or '').lower(), low)
    if sports_jet.league_of(event.get('league'), title)[0] != game.get('league') and not any(c in league_text for c in cues):
        return False
    start = event.get('start')
    if start:
        if abs(start - (game.get('start') or 0)) > EVENT_DAYS:
            return False
    elif not (event.get('live_only') and game.get('state') == 'live'):
        return False
    if not (_event_words(game.get('title') or (game.get('away') or {}).get('name')) & _event_words(title)):
        return False
    wanted, named = _sessions(game.get('clock')), _sessions(title)
    return not (wanted and named and not (wanted & named))


def fight_game(game):
    return str(game.get('sport') or '').lower().startswith(('combat', 'mma', 'boxing', 'fight')) or game.get('league') in ('UFC', 'MMA', 'BOXING')


def fight_matches(game, event):
    """A fight listed with last names only: both fighters' last names are words of the event title, the time (when the site gives one) is within a day of the card's start,
    and, for a site that lists what is on now with no time, the game is live."""
    words = set(sports_merge.tokens(event.get('title')))
    last = [(sports_merge.tokens((game.get(side) or {}).get('name')) or [''])[-1] for side in ('away', 'home')]
    if not all(last) or not all(name in words for name in last):
        return False
    start = event.get('start')
    if start:
        return abs(start - (game.get('start') or 0)) <= 86400
    return bool(event.get('live_only')) and game.get('state') == 'live'


def pick(game, events, now=None):
    """The events that are this game. Same league, same two teams (either order: sites differ on who is listed first), start within
    sports_merge.SAME_GAME_WITHIN; an event with no start is never matched, except a `live_only` listing (a site that lists what is on now, with no time and no
    reliable league), which matches only a game ESPN says is live, by its two teams. Several different matches (a doubleheader, a lookalike) -> none, never
    closest-wins; one match listed twice (starts under TWIN apart, or two timeless listings) -> all of them, their streams joined."""
    if event_game(game):      # golf, F1: no two teams to compare, the event's own name decides; a tournament runs for days, so ESPN's 8 hour live limit does not apply
        if not _event_in_time(game, now):
            return []
        espn = str(game.get('id') or '').rsplit(':', 1)[-1]
        return [e for e in events if (e.get('espn') and e['espn'] == espn) or event_matches(game, e, now)]
    if sports_match.status(game, now) == 'stale':
        return []
    found = []
    espn = str(game.get('id') or '').rsplit(':', 1)[-1]
    for event in events:
        if event.get('espn') and event['espn'] == espn:        # the site names the ESPN event: no guessing from team names
            found.append(event)
            continue
        pair = sports_jet.teams(event.get('title'))
        start = event.get('start')
        if fight_game(game) and fight_matches(game, event):          # 'UFC Fight Night: Adesanya vs. Kopylov' is ESPN's Israel Adesanya against Roman Kopylov
            found.append(event)
            continue
        timeless = bool(event.get('live_only')) and not start and game.get('state') == 'live'
        if not pair or not (start or timeless):
            continue
        if not timeless and not event.get('any_league') and sports_jet.league_of(event.get('league'), event.get('title'))[0] != game.get('league'):
            continue
        away, home = {'name': pair[0]}, {'name': pair[1]}
        for a, h in ((away, home), (home, away)):
            if sports_merge.same_game(game, {'league': game.get('league'), 'start': start or game.get('start'), 'away': a, 'home': h}):
                found.append(event)
                break
    if len(found) > 1 and any(abs((e.get('start') or 0) - (found[0].get('start') or 0)) >= TWIN for e in found[1:]):
        return []
    return found


def _windows():
    return os.name == 'nt'


class Breaker:
    """Per-site circuit breaker: after FAILS failures in a row (a listing that errors, times out, or answers 403/429/5xx) the site is left alone for REST seconds, doubling
    up to REST_MAX, so a blocked or dead site is never hammered. A listing that answered (even with no match) closes it."""
    FAILS, REST, REST_MAX = 3, 60.0, 900.0

    def __init__(self, clock=time.time):
        self.clock, self.lock, self.state = clock, threading.Lock(), {}

    def allow(self, key):
        with self.lock:
            return self.clock() >= self.state.get(key, (0, 0.0, 0.0))[1]

    def ok(self, key):
        with self.lock:
            self.state.pop(key, None)

    def fail(self, key, error=None):
        with self.lock:
            count, _, rest = self.state.get(key, (0, 0.0, self.REST / 2))
            count += 1
            rate = getattr(error, 'code', None) in (403, 429)        # an answer that says no: rest at once
            if _windows() and not rate:                                # Windows (PC #125): a site that answers with something unreadable or cannot be reached rests at once too
                import urllib.error
                rate = isinstance(error, urllib.error.URLError) or type(error).__name__ == 'JSONDecodeError'      # by its name: Kodi's Pythons share one such class
            if count >= self.FAILS or rate:
                rest = min(self.REST_MAX, rest * 2)
                self.state[key] = (count, self.clock() + rest, rest)
            else:
                self.state[key] = (count, 0.0, rest)

    def forgive(self, keys):
        """The last failure of these was not theirs."""
        with self.lock:
            for key in keys:
                count, _, rest = self.state.get(key, (0, 0.0, self.REST / 2))
                if count > 1:
                    self.state[key] = (count - 1, 0.0, max(self.REST / 2, rest / 2))
                else:
                    self.state.pop(key, None)


BREAKER = Breaker()
LIVE_SOON = 15 * 60        # a game is walked only when live or starting within this many seconds: a channel that is not on air is not asked for


LISTING_KEEP = 25      # seconds a site's list of events is kept for the next game's search
_LISTINGS, _LISTING_LOCK = {}, threading.Lock()


def _listing(extractor, game, fetch):
    """The extractor's events for this game. With the real network the list is kept for LISTING_KEEP seconds and shared: every game's search asked every site for its whole list (OnDemand
    330 KB, CdnLive 216 KB, three or four pages for crackstreams) and a page search ran beside the prefetch's, so the same lists were fetched again and again (owner 2026-12-15: sources
    should be found faster). One fetch at a time per list: a second search waits for the first and reads its answer. Fakes in tests are never cached."""
    def fresh():
        return extractor.events_for(game, fetch) if hasattr(extractor, 'events_for') else extractor.events(fetch)
    if fetch is not real_fetch:
        return fresh()
    key = (extractor.key, extractor.page_of(game) if hasattr(extractor, 'page_of') else '')
    with _LISTING_LOCK:
        entry = _LISTINGS.setdefault(key, {'lock': threading.Lock(), 'at': 0, 'events': None, 'base': None})
    with entry['lock']:
        if entry['events'] is not None and time.time() - entry['at'] < LISTING_KEEP:
            if entry['base']:
                extractor.BASE = entry['base']      # listing a site sets its live address on the instance, the stream step reads it
            return entry['events']
        events = fresh()
        entry['events'], entry['at'], entry['base'] = events, time.time(), getattr(extractor, 'BASE', None)
        return events


def one_extractor(extractor, game, fetch, now, note, breaker=None, state=None):
    """Sources of one extractor for the game: [] on no match, ambiguity or any failure (a failure is a note, never an exception)."""
    breaker = BREAKER if breaker is None else breaker
    state = {} if state is None else state
    _below_normal()
    if game.get('state') != 'live' and (game.get('start') or 0) - now > LIVE_SOON:
        state[extractor.key] = 'early'
        note('%s: not live yet' % extractor.key)
        return []
    if not breaker.allow(extractor.key):
        state[extractor.key] = 'resting'
        note('%s: resting' % extractor.key)
        return []
    try:
        listed = _listing(extractor, game, fetch)
        breaker.ok(extractor.key)
        events = pick(game, listed, now)
        if not events:
            state[extractor.key] = 'answered'
            note('%s: no match' % extractor.key)
            return []
        out, seen = [], set()
        for event in events:
            for s in extractor.streams(event, fetch):
                if s['address'] not in seen:
                    seen.add(s['address'])
                    out.append(s)
        state[extractor.key] = 'answered'
        note('%s: %d streams' % (extractor.key, len(out)))
        return out
    except Exception as error:
        import urllib.error
        state[extractor.key] = 'no connection' if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError) else 'failed'
        breaker.fail(extractor.key, error)
        code = getattr(error, 'code', None)   # an HTTP answer's number (403 blocked, 429 asked too often, 5xx the site is down): the type name alone never said which
        note('%s: failed (%s%s)' % (extractor.key, type(error).__name__, ' %d' % code if isinstance(code, int) else ''))
        return []


def source_of(game, stream, key, n):
    # `embed` + `embed_referer` are what own_proxy re-walks for a fresh grant on every playlist refresh; `address` is only the address this walk found (its grant is single-use).
    play = {'e': NAME, 'l': {'address': with_headers(stream['address'], stream.get('referer')), 'embed': stream.get('embed') or '', 'embed_referer': stream.get('embed_referer') or ''}}
    ident = 'own-' + hashlib.sha1(('%s|%s|%s' % (game.get('id'), key, stream['address'].split('?')[0])).encode()).hexdigest()[:10]
    return {'id': ident, 'addon': ADDON, 'quality': stream.get('quality') or '', 'language': stream.get('language') or '', 'tag': '', 'also': [], 'alts': [],
            'viewers': int(stream.get('viewers') or 0), 'play': json.dumps(play, separators=(',', ':'))}


WORKERS_MIN = 4       # scrapers running at once, at least
WORKERS_MAX = 16 if os.name == 'nt' else 8   # ... and at most (the iPhone 7 refused new threads at about 38 alive; Windows has room: PC #125 hot fix 1, all 14 at once)
LATE = 25.0           # Windows: how long to keep listening for slow scrapers when fewer than 3 sources came by the cut, and how long a late answer is still added to the list (PC #125 hot fix 2)
SPARE = 2             # places beyond those for sites that hang: their threads live on until their request ends, so they keep counting
THREAD_BUDGET = 30 if os.name != 'nt' else 400   # threads alive, counting the scrapers, that a search aims to stay under (Windows: Kodi alone has 20 to 60 alive, which left the search 4 scrapers at once, queued in rounds of 4: first answers 7 to 13 s)


def thread_names(threading, top=8):
    """' (name x n, ...)' for the log: which kinds of thread are alive when a search starts, so a thread limit can be traced to who holds the threads."""
    try:
        names = {}
        for t in threading.enumerate():
            named = re.search(r'\((.+)\)', t.name or '')      # Python 3.10+ names a thread 'Thread-12 (target)'
            key = named.group(1) if named else (re.sub(r'[-_ ]?\d+.*$', '', t.name or '') or 'thread')
            target = getattr(t, '_target', None)             # 'run x11, watch x10' said nothing: the module makes them tell apart (ISSUE-696)
            module = str(getattr(target, '__module__', '') or '').rsplit('.', 1)[-1]
            if module and module not in ('threading', '__main__', 'service') and key in ('run', 'watch', 'publish', 'serve_forever', 'loop', 'worker'):
                key = module + '.' + key
            names[key] = names.get(key, 0) + 1
        return ' (' + ', '.join('%s x%d' % item for item in sorted(names.items(), key=lambda item: -item[1])[:top]) + ')'
    except Exception:
        return ''


def find(game, fetch, extractors=None, timeout=TIMEOUT, now=None, note=lambda text: None, step=STEP, proxy=None, breaker=None, emit=None, skip=(), checked=None, failed=None):
    """Source dicts for one ESPN game, most promising first. Never raises; [] when nothing matched. `fetch(url, headers=None, timeout=None)` is injected.
    Extractors run in parallel; one that is not done after `timeout` seconds is left behind and counted as failed. `emit(sources)`, when given, is called with
    everything found so far each time one extractor finishes, so a page can show the first results at once and let the rest stream in.
    `checked(key)`: this one answered (also with "no match"). `failed(key)`: it did not, or was not asked now (resting, not live yet): somebody should ask it again soon."""
    now = time.time() if now is None else now
    if extractors is None:         # the owner's switches on Settings > Providers: a scraper turned off is not asked (and not counted as failed)
        import own_providers
        off = own_providers.off_keys()
        extractors = [e for e in EXTRACTORS if e.key not in off]
        if off:
            note('off: %s' % ','.join(sorted(off)))
    extractors = [e() if isinstance(e, type) else e for e in extractors]
    if skip:   # scrapers another page's search already asked for this game: not asked again (sports_asked)
        left = [e for e in extractors if e.key not in skip]
        note('already checked: %d of %d scrapers' % (len(extractors) - len(left), len(extractors)))
        extractors = left
    if not extractors:
        return []

    def done_with(key):
        if checked is not None:
            try:
                checked(key)
            except Exception:
                pass

    def not_answered(key):
        if failed is not None:
            try:
                failed(key)
            except Exception:
                pass
    state = {}      # key -> 'answered', 'failed', 'no connection', 'resting' or 'early' (one_extractor)

    def bound_for(extractor):
        started = []

        def bound(url, headers=None, _fetch=fetch):
            started.append(time.time())
            if started[-1] - started[0] >= timeout:      # it lost its place: no further request of its own
                raise TimeoutError('this site had its time')
            polite()
            return _fetch(url, headers, step)
        return bound

    def build(finished):
        sources = []
        for e in extractors:
            for s in finished.get(e.key, []):
                if proxy is not None and s.get('body') and s.get('embed'):     # the first playlist body is handed on, not fetched again
                    proxy.seed(s['embed'], s['embed_referer'], s['address'], s['body'])
                sources.append(source_of(game, s, e.key, len(sources)))
        return sports_source_rank.order_for_check(sources)[:MAX_SOURCES]

    import threading
    alive = threading.active_count()
    note('search: %d threads alive%s' % (alive, thread_names(threading)))
    # Owner log 65351c47 (iPhone 7, build 1074): 17 threads were alive when the search began, the scrapers took it to 38, and the phone refused the next thread ("can't start new
    # thread"): the live crests and the game refresh failed. Every scraper is still asked (nothing is trimmed); only how many run at once follows the room left, the rest queue.
    workers = max(WORKERS_MIN, min(len(extractors), WORKERS_MAX, THREAD_BUDGET - alive))
    pool = ThreadPoolExecutor(max_workers=workers + SPARE)      # the hard limit; how many run at once is counted below
    # Every scraper has `timeout` seconds of its own, counted from its start. One that is over them gives its place to the next in the queue (its thread ends by itself when its request
    # does): a few sites that hang used to keep the others out until the time was over, and the log called those "timed out" though they were never asked (Sir, 2026-12-30).
    finished, ranked = {}, []
    began, pending, queue, refused = {}, set(), list(extractors), 0
    hard = time.time() + timeout + step * ((len(extractors) - 1) // workers) + min(timeout, step) / 4.0      # the whole search: one time, a step for each further round, and a little
    taken, taking = set(), threading.Lock()

    def once(e):      # a refused thread leaves its job in the pool's line: whoever comes first asks the site, the other one does nothing
        with taking:
            if id(e) in taken:
                return None
            taken.add(id(e))
        return one_extractor(e, game, bound_for(e), now, note, breaker, state=state)

    def told(done):
        nonlocal ranked
        ranked = build(finished)
        if done and emit is not None and ranked:
            try:
                emit(ranked)
            except Exception:
                pass

    def ended(key):
        (done_with if state.get(key, 'answered') == 'answered' else not_answered)(key)
    try:
        # Owner logs b6d7dc5c vs 2a5e5f82 (2026-12-06): on the iPhone 7, after Elementum's engine had been started, the system refused new threads ("can't start new thread", a RuntimeError)
        # at the second submit, find() raised, and the game showed no sources, while the same build on the other phone found 17 sites. A refused thread now only means fewer scrapers
        # run at once: the rest run one after another in this thread.
        futures = {}
        late = LATE if _windows() else 0.0
        end = time.time() + timeout
        while True:
            clock_ = time.time()
            while queue and clock_ < hard and len(pending) < workers + SPARE and sum(1 for f in pending if clock_ - began[f] < timeout) < workers:
                e = queue.pop(0)
                try:
                    f = pool.submit(once, e)
                except RuntimeError:
                    if not refused:
                        note('thread limit: %d scrapers started, %d waiting (%d threads alive)' % (len(futures), len(queue) + 1, threading.active_count()))
                    refused += 1
                    answer = once(e)
                    if answer is not None:
                        finished[e.key] = answer
                        ended(e.key)
                        told(True)
                    clock_ = time.time()
                    continue
                futures[f], began[f] = e, time.time()
                pending.add(f)
                end = min(hard, max(end, began[f] + timeout))
            clock_ = time.time()
            limit = end if (len(ranked) >= 3 or not late) else end + late
            if (not pending and (not queue or clock_ >= hard)) or clock_ >= limit and (not queue or clock_ >= hard):
                break
            free = limit
            if queue and clock_ < hard:      # when the next place comes free
                free = min([hard] + ([began[f] + timeout for f in pending if clock_ - began[f] < timeout] if len(pending) < workers + SPARE else []))
            done, pending = wait(pending, timeout=max(0.0, free - clock_), return_when=FIRST_COMPLETED)
            for f in done:
                finished[futures[f].key] = f.result()
                ended(futures[f].key)
            if done:
                told(True)
        for e in queue:
            not_answered(e.key)
            note('%s: not asked, the search was over' % e.key)
        for f in pending:
            not_answered(futures[f].key)
            note('%s: %s' % (futures[f].key, 'late, still listening' if late and emit is not None else 'timed out'))
        down = [key for key, word in state.items() if word == 'no connection']
        if len(down) >= 3 and 'answered' not in state.values():      # nobody could be reached: that is this device's own line, not so many broken sites
            (BREAKER if breaker is None else breaker).forgive(down)
            note('no connection to any site: none of them is rested for it')
        if late and emit is not None and pending:
            keep_open = True
            _late_answers(pool, set(pending), futures, finished, ended, build, emit, late, note)
    finally:
        if not locals().get('keep_open'):
            _shutdown(pool)
    return ranked


def _shutdown(pool):
    try:
        pool.shutdown(wait=False, cancel_futures=True)
    except TypeError:   # Python 3.8 (Kodi on Windows) has no cancel_futures
        pool.shutdown(wait=False)


def _late_answers(pool, pending, futures, finished, done_with, build, emit, seconds, note):
    """Windows (PC #125: 'h/d/j/g: 1 streams, c: 2, p: 3, l: 3' arrived 7 to 20 s after the cut and were thrown away): the scrapers still running when find() returns are
    listened to for `seconds` more; each answer is added to the list through emit(), so the page lists it and its source check picks it up. One daemon thread; never raises."""
    def listen():
        try:
            stop = time.time() + seconds
            left = set(pending)
            while left and time.time() < stop:
                done, left = wait(left, timeout=max(0.0, stop - time.time()), return_when=FIRST_COMPLETED)
                for f in done:
                    try:
                        finished[futures[f].key] = f.result()
                    except Exception:
                        continue
                    done_with(futures[f].key)
                    note('%s: late answer added' % futures[f].key)
                if done:
                    ranked = build(finished)
                    if ranked:
                        try:
                            emit(ranked)
                        except Exception:
                            pass
            for f in left:
                note('%s: timed out' % futures[f].key)
        finally:
            _shutdown(pool)
    try:
        t = threading.Thread(target=listen, name='kodi-own-late-answers', daemon=True)
        t.start()
    except RuntimeError:
        _shutdown(pool)


def sources_for(game, fetch=None, env=None, setting=None, **kw):
    """The switch in front of find(): [] (and no request at all) unless enabled()."""
    if not enabled(env, setting):
        return []
    import own_proxy
    kw.setdefault('proxy', own_proxy.shared())
    return find(game, fetch or real_fetch, **kw)


_JAR = http.cookiejar.CookieJar()          # in memory only, for this Kodi session: some sites bounce through a cookie handoff and loop without one
import own_tls
_OPENER = urllib.request.build_opener(si.PublicRedirect(), urllib.request.HTTPCookieProcessor(_JAR), *own_tls.handlers())
PAGE_MAX = 2 * 1024 * 1024    # a few sites' pages are 1.4 MB (streamseast); still capped


def real_fetch(url, headers=None, timeout=STEP):
    """The phone's fetch: public addresses only, redirects checked, 2 MB cap."""
    if not si.public_url(url):
        raise ValueError('invalid source address')
    referer = (headers or {}).get('Referer') or si.BASE + '/'
    ref = urlsplit(referer)
    origin = ref.scheme + '://' + ref.netloc if ref.scheme in ('http', 'https') and ref.netloc else si.BASE
    url = quote(url, safe="%/:=&?~#+!$,;'@()*[]")      # a listing can name a game with letters outside ASCII (Monchengladbach) in its path; the request line must be ASCII
    request = urllib.request.Request(url, headers={'User-Agent': UA, 'Referer': referer, 'Origin': origin})
    with _OPENER.open(request, timeout=timeout) as response:
        final = response.geturl()
        if not si.public_url(final):
            raise ValueError('invalid redirect')
        data = response.read(PAGE_MAX + 1)
        if len(data) > PAGE_MAX:
            raise ValueError('source response too large')
        return final, data.decode('utf-8', 'replace')


def sources_for_game(game, emit=None, skip=(), checked=None, failed=None):
    """What the Sports provider calls (sports_provider.real, only when enabled()): the shared proxy for sources that need it, the phone's fetch, a log line per site
    (counts only, never an address)."""
    import own_proxy
    if not enabled():
        return []
    resolver()
    return find(game, real_fetch, proxy=own_proxy.shared(), emit=emit, note=_log, skip=skip, checked=checked, failed=failed)


def _log(text):
    try:
        import xbmc
        xbmc.log('Kodi iOS Sports own: ' + text, xbmc.LOGINFO)
    except ImportError:
        pass

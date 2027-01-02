"""Independent site adapters and their merge (roadmap step 9). Plain Python, no Kodi imports.

Each adapter is one site family: `plan(request)` -> request URLs, `parse(text, request)` -> rows [{'name','torrent_hash','seeders','size'}].
search_all() asks every applicable adapter at once (bounded), verifies each row with provider_fallback.verified (the same strict identity
rules as every route), merges and de-duplicates by info hash, and reports one typed outcome per site. A failing site never blocks or
changes the others: adapters share no state and no host. The sites stay external dependencies; nothing here talks to a debrid service.

Fixtures in the tests are synthetic pages in each site's documented format, not live responses.
"""
import html
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import independent_search
import provider_fallback
import source_contract
import torrent_gate
import source_provenance

MAX_ROWS = 40
EARLY_CANDIDATES = 5      # once this many verified candidates are in, ...
GRACE = 0.5               # (owner, 2026-12-06: build 1069 took 3.6 s, 1.5 s of it grace) ... the rest get this many seconds more, then the search returns (a slow site no longer holds up the others)
EXTRA_SECONDS = 3.0       # a site's third and later questions are only started this soon after its first
MORE_QUESTIONS = 2        # a site searched by name is asked this many more times at most, for a show the releases number differently
MAX_WORKERS = 24          # every site is asked at once (owner, log 1fecf60d: with 4 workers 17 of 22 sites were still queued, never asked, when the search stopped; each call is one small request)
HEALTHY_PEERS, GOOD_COUNT = 5, 3   # the search stops early only once this many sources have this many peers ...
PATIENT = 6.0             # Windows can fall back to P2P after this wait.
PHONE_PATIENT = 12.0      # The phone waits longer for stronger rows, but not past this once there is anything at all (own_prefetch.take waits 15 s).
OFF, RESTING, OTHER_KIND = 'off', 'resting', 'other-kind'      # why a site was not asked: switched off, cooling down after faults, or it has no titles of this kind
HASH = re.compile(r'[0-9a-fA-F]{40}')


def _title(request):
    exp = provider_fallback.expected(request)
    return re.sub(r'[^A-Za-z0-9\s.-]+', '', (exp.get('titles') or [''])[0].replace('&', 'and')).strip(), exp


def _num(value, default=0.0):
    try:
        number = float(value)
        return number if number == number and number >= 0 else default
    except (TypeError, ValueError):
        return default


def _hash(value):
    value = str(value or '').strip().lower()
    return value if HASH.fullmatch(value) and set(value) != {'0'} else ''


def _tails(title, tail, exp, request):
    """The words to ask. An episode of one huge season (source_match.LONG_SEASON) is asked by its bare number too: "S01E1547" is in no release's name.
    `search_words` (the releases' own numbering, anime_match.more_queries) are asked as they stand."""
    if request.get('search_words'):
        return [request['search_words']]
    tails = [tail, str(exp['long'])] if request.get('media_type') == 'episode' and exp.get('long') else [tail]
    return [('%s %s' % (title, words)).strip() for words in tails]


# ---- apibay (The Pirate Bay's public JSON API): movies and episodes ----
class Apibay:
    name, host = 'apibay', 'https://apibay.org'
    extra_optional = True

    def applies(self, request):
        return True

    def plan(self, request):
        title, exp = _title(request)
        tail = ('S%02dE%02d' % (int(exp['season']), int(exp['episode']))) if request.get('media_type') == 'episode' else str(exp.get('year') or '')
        return ['%s/q.php?q=%s&cat=0' % (self.host, urllib.parse.quote(words)) for words in _tails(title, tail, exp, request)]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError('layout changed')
        rows = []
        for item in data[:MAX_ROWS]:
            if not isinstance(item, dict) or 'name' not in item:
                raise ValueError('layout changed')
            found = _hash(item.get('info_hash'))
            if found:                       # the "No results returned" placeholder has an all-zero hash
                rows.append({'name': str(item['name']), 'torrent_hash': found, 'seeders': int(_num(item.get('seeders'))), 'size': _num(item.get('size'))})
        return rows


# ---- YTS public API: movies only ----
class Yts:
    name, host = 'yts', 'https://movies-api.accel.li'

    def applies(self, request):
        return request.get('media_type') == 'movie'

    def plan(self, request):
        title, exp = _title(request)
        term = request.get('imdb') or title
        return ['%s/api/v2/list_movies.json?query_term=%s&limit=20' % (self.host, urllib.parse.quote(str(term)))]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or data.get('status') != 'ok' or not isinstance(data.get('data'), dict):
            raise ValueError('layout changed')
        rows = []
        for movie in (data['data'].get('movies') or [])[:MAX_ROWS]:
            title = re.sub(r'[^A-Za-z0-9\s-]+', '', str(movie.get('title') or '')).strip().replace(' ', '.')
            for torrent in movie.get('torrents') or []:
                found = _hash(torrent.get('hash'))
                quality = str(torrent.get('quality') or '')
                if found and title and movie.get('year'):
                    kind = {'web': 'WEB', 'bluray': 'BluRay'}.get(str(torrent.get('type') or '').lower(), 'WEB')
                    rows.append({'name': '%s.%s.%s.%s.x264-YTS' % (title, movie['year'], quality, kind), 'torrent_hash': found,
                                 'seeders': int(_num(torrent.get('seeds'))), 'size': _num(torrent.get('size_bytes'))})
        return rows


# ---- EZTV JSON API: episodes, looked up by IMDb id ----
class Eztv:
    name, host = 'eztv', 'https://eztvx.to'

    def applies(self, request):
        return request.get('media_type') == 'episode' and bool(re.fullmatch(r'tt\d{5,9}', str(request.get('imdb') or '')))

    def plan(self, request):
        return ['%s/api/get-torrents?imdb_id=%s&limit=100' % (self.host, str(request['imdb'])[2:])]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('torrents', []), list):
            raise ValueError('layout changed')
        want = (str(request.get('season')), str(request.get('episode')))
        rows = []
        for item in data.get('torrents', [])[:MAX_ROWS * 5]:
            if (str(item.get('season')), str(item.get('episode'))) != want:
                continue                    # the site's own numbers must agree before the name is even looked at
            found = _hash(item.get('hash'))
            name = str(item.get('filename') or item.get('title') or '')
            if found and name:
                rows.append({'name': name, 'torrent_hash': found, 'seeders': int(_num(item.get('seeds'))), 'size': _num(item.get('size_bytes'))})
        return rows


# ---- Knaben public search API: an index over many trackers (an aggregator, not a single site) ----
class Knaben:
    name, host = 'knaben', 'https://api.knaben.org'
    extra_optional = True

    def applies(self, request):
        return True

    def plan(self, request):
        title, exp = _title(request)
        episode = request.get('media_type') == 'episode'
        tail = ('S%02dE%02d' % (int(exp['season']), int(exp['episode']))) if episode else str(exp.get('year') or '')
        return ['%s/v2/search?dead&o=date&c=%s&q=%s' % (self.host, '2000000' if episode else '3000000', urllib.parse.quote_plus(words))
                for words in _tails(title, tail, exp, request)]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('hits'), list):
            raise ValueError('layout changed')
        rows = []
        for item in data['hits'][:MAX_ROWS]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('hash'))
            if found and item.get('title'):
                rows.append({'name': str(item['title']), 'torrent_hash': found, 'seeders': int(_num(item.get('seeders'))), 'size': _num(item.get('bytes')), 'origin_sites': source_provenance.reported(item), 'reported_upstreams': source_provenance.reported_labels(item)})
        return rows


UNITS = {'b': 1, 'kb': 1 << 10, 'kib': 1 << 10, 'mb': 1 << 20, 'mib': 1 << 20, 'gb': 1 << 30, 'gib': 1 << 30, 'tb': 1 << 40, 'tib': 1 << 40}


def _size(text):
    found = re.search(r'([\d.,]+)\s*([KMGT]?i?B)\b', str(text or ''), re.I)
    return float(found.group(1).replace(',', '')) * UNITS[found.group(2).lower()] if found else 0.0


def _text(fragment):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', fragment or ''))).strip()


def _words(request):
    """'Title S02E05' for an episode, 'Title 2024' for a film (the query words every HTML site gets)."""
    if request.get('search_words'):      # asked again by the releases' own numbering (anime_match.more_queries)
        return request['search_words']
    title, exp = _title(request)
    tail = ('S%02dE%02d' % (int(exp['season']), int(exp['episode']))) if request.get('media_type') == 'episode' else str(exp.get('year') or '')
    return ('%s %s' % (title, tail)).strip()


def _count(match):
    return int(match.group(1).replace(',', '')) if match else 0


class _Html:
    """Shared parts of the HTML list-page families: the page must contain the family's marker or it is `layout changed`."""
    marker = ''

    def applies(self, request):
        return True

    def rules(self):
        """The values that break when a site changes; a signed rules file may give others (reader_rules.py)."""
        import reader_rules
        return reader_rules.rules_for('p2p:' + self.name, self.RULES)

    def check(self, text):
        mark = self.rules()['mark'] if getattr(self, 'RULES', None) else self.marker      # not every family takes part in reader_rules.py
        if not isinstance(text, str) or mark not in text:
            raise ValueError('layout changed')

    def _url(self, words, host=None):
        return (host or self.host) + self.rules()['path'].replace('{q}', words)

    def _rows(self, text, link_group_hash=1, link_group_name=2):
        rows, rules = [], self.rules()
        for row in re.findall(rules['row'], text, re.S):
            link = re.search(rules['link'], row, re.S)
            if not link:
                continue
            found = _hash(link.group(link_group_hash))
            if found:
                rows.append({'name': _text(link.group(link_group_name)), 'torrent_hash': found,
                             'seeders': _count(re.search(rules['seeds'], row)),
                             'size': _size((re.search(rules['size'], row) or [None, ''])[1])})
        return rows[:MAX_ROWS]


# ---- Bitsearch (captured 2026-11-26): cards with the info hash in the torrent download link ----
class Bitsearch(_Html):
    name, host = 'bitsearch', 'https://bitsearch.eu'
    RULES = {'path': '/search?limit=100&q={q}', 'mark': 'torrent-result-card',
             'title': r'<h3[^>]*>.*?<a [^>]*>(.*?)</a>', 'link': r'/download/torrent/([0-9A-Fa-f]{40})', 'magnet': r'btih(?:&#x3D;|=|:)([0-9A-Fa-f]{40})',
             'seeds': r'<span class="font-medium">\s*(?:<span[^>]*data-swarm-field="seeders"[^>]*>)?\s*([\d,]+)\s*(?:</span>\s*)+<span>seeders',
             'size': r'fa-download"></i>\s*<span>([^<]+)</span>'}

    def plan(self, request):
        return [self._url(urllib.parse.quote_plus(_words(request)))]

    def parse(self, text, request):
        self.check(text)
        rows, rules = [], self.rules()
        for card in text.split(rules['mark'])[1:MAX_ROWS + 1]:
            title = re.search(rules['title'], card, re.S)
            link = re.search(rules['link'], card) or re.search(rules['magnet'], card)
            seeds = re.search(rules['seeds'], card)
            size = re.search(rules['size'], card)
            if title and link and _hash(link.group(1)):
                rows.append({'name': _text(title.group(1)), 'torrent_hash': _hash(link.group(1)), 'seeders': _count(seeds), 'size': _size(size.group(1)) if size else 0.0})
        return rows


# ---- TorrentDownload (captured 2026-11-26): rows whose link is /<40-hex hash>/<release-name> ----
class TorrentDownload(_Html):
    name, host = 'torrentdownload', 'https://www.torrentdownload.info'
    RULES = {'path': '/search?q={q}', 'mark': 'tt-name', 'row': r'<tr[^>]*>(.*?)</tr>', 'link': r'<a href="/([0-9A-Fa-f]{40})/[^"]*">(.*?)</a>',
             'seeds': r'class="(?:tdseed|green center)">\s*([\d,]+)\s*<', 'size': r'class="(?:tdnormal|nobr center)">\s*([\d.,]+\s*[KMGT]B)'}

    def plan(self, request):
        return [self._url(urllib.parse.quote_plus(_words(request)))]

    def parse(self, text, request):
        self.check(text)
        return self._rows(text)

    def parse_recent(self, text):
        """Official /feed_latest: recent releases, not a full-history search API."""
        if not isinstance(text, str) or '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
            raise ValueError('Unexpected feed')
        # Captured 2026-12-28: the server appends a script AFTER </rss>.
        # Read only the already returned RSS document; never execute the script.
        end = text.find('</rss>')
        if end < 0:
            raise ValueError('Unexpected feed')
        root = ET.fromstring(text[:end + 6])
        if root.tag != 'rss':
            raise ValueError('Unexpected feed')
        rows = []
        for item in list(root.iter('item'))[:200]:
            name, link = item.findtext('title') or '', item.findtext('link') or ''
            digest = re.search(r'(?:^|/)([0-9a-fA-F]{40})(?:/|$)', urllib.parse.urlsplit(link).path)
            body = item.findtext('description') or ''
            if digest and name.strip():
                seeds = re.search(r'\bSeeds:\s*([\d,]+)', body, re.I)
                rows.append({'name': name, 'torrent_hash': digest.group(1).lower(), 'size': _size(body),
                             'seeders': _count(seeds), 'seeders_known': seeds is not None,
                             'origin_sites': ['TorrentDownload'], 'catalog_scope': 'recent-feed'})
        return rows


# ---- LimeTorrents (captured 2026-11-26; the .lol host redirects to another domain): hash in the itorrents link ----
class Lime(_Html):
    name, host = 'limetorrents', 'https://www.limetorrents.lol'
    RULES = dict(TorrentDownload.RULES, path='/search/all/{q}/', link=r'/torrent/([0-9A-Fa-f]{40})\.torrent[^>]*>\s*</a>\s*<a href="[^"]*">(.*?)</a>')

    def plan(self, request):
        return [self._url(urllib.parse.quote(re.sub(r'\s+', '-', _words(request))))]

    def parse(self, text, request):
        self.check(text)
        return self._rows(text)


# ---- Kick4ss (captured 2026-11-26): the hash is inside the URL-encoded magnet of each row ----
class Kick(_Html):
    """Kickass Torrents. The same pages answer on several domains and the phone's connection is refused by some of them (HTTP 403 on kick4ss.com in the build 1057 log while the
    cloud container got 200), so the first domain that answers wins and is tried first next time (ISSUE-646). Checked 2026-12-06: each lists 60 rows with the hash in the link."""
    name, host = 'kick4ss', 'https://kickasstorrents.id'
    RULES = dict(TorrentDownload.RULES, path='/usearch/{q}/', mark='cellMainLink', link=r'btih(?:%3A|:)([0-9A-Fa-f]{40}).*?class="cellMainLink">(.*?)</a>')
    # .com is a registrar-expired page (captured 2026-12-28). Both .id and
    # kkat.net returned real rows. Keep the old address as historical metadata.
    retired_mirrors = ('https://kick4ss.com',)
    mirrors = ('https://kickasstorrents.id', 'https://kkat.net', 'https://kickasstorrents.bz', 'https://thekat.cc', 'https://kickasst.net', 'https://kick4ss.com')
    good = None

    def plan(self, request, host=None):
        return [self._url(urllib.parse.quote(_words(request)), host)]

    def parse(self, text, request):
        self.check(text)
        return self._rows(text)

    def order(self):
        """The domains, the one that worked last first."""
        return ((self.good,) if self.good and self.good not in self.retired_mirrors else ()) + tuple(
            h for h in self.mirrors if h != self.good and h not in self.retired_mirrors)


# ---- Nyaa RSS (captured 2026-11-26): anime releases; the info hash is in the feed ----
class Nyaa:
    name, host = 'nyaa', 'https://nyaa.si'
    NS = '{https://nyaa.si/xmlns/nyaa}'

    def applies(self, request):
        return request.get('media_type') == 'episode'

    extra_optional = True      # the second query may fail without losing what the first one found
    questions = 5              # a show the releases know under several names: at most 4 more, while there is time (EXTRA_SECONDS)
    numbered = True            # its plan() asks by the releases' numbering itself

    def plan(self, request):
        words = [_words(request)]
        exp = provider_fallback.expected(request)
        if exp.get('numbering'):   # releases number this episode differently (anime_match.py): ask by their numbering too
            import anime_match
            words += anime_match.search_queries(exp)
        return ['%s/?page=rss&q=%s' % (self.host, urllib.parse.quote_plus(w)) for w in words]

    def parse(self, text, request):
        if not isinstance(text, str) or '<rss' not in text[:500]:
            raise ValueError('layout changed')
        if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
            raise ValueError('layout changed')        # no entity tricks in a feed
        rows = []
        for item in ET.fromstring(text).iter('item'):
            found = _hash(item.findtext(self.NS + 'infoHash'))
            title = item.findtext('title')
            if found and title:
                rows.append({'name': _text(title), 'torrent_hash': found, 'seeders': int(_num(item.findtext(self.NS + 'seeders'))), 'size': _size(item.findtext(self.NS + 'size'))})
            if len(rows) >= MAX_ROWS:
                break
        return rows


# ---- Torrentio (captured 2026-11-26): one lookup by IMDb id that fans out over about ten trackers; the answer carries the info hash ----
class Torrentio:
    name, host = 'torrentio', 'https://torrentio.strem.fun'

    def applies(self, request):
        return bool(re.fullmatch(r'tt\d{5,9}', str(request.get('imdb') or '')))

    def plan(self, request):
        key = str(request['imdb'])
        if request.get('media_type') == 'episode':
            key += ':%d:%d' % (int(request['season']), int(request['episode']))
            return ['%s/stream/series/%s.json' % (self.host, key)]
        return ['%s/stream/movie/%s.json' % (self.host, key)]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('streams'), list):
            raise ValueError('layout changed')
        rows = []
        for item in data['streams'][:MAX_ROWS * 3]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('infoHash'))
            lines = str(item.get('title') or '').split('\n')
            hint = item.get('behaviorHints') if isinstance(item.get('behaviorHints'), dict) else {}
            name = (lines[0] if lines and lines[0] else str(hint.get('filename') or '')).strip()
            inside = str(hint.get('filename') or '').strip()      # the file in it: it may say the resolution when the release does not
            if not found or not name:
                continue
            tail = ' '.join(lines[1:])
            seeds = re.search(r'\U0001F464\s*([\d,]+)', tail)
            size = re.search(r'\U0001F4BE\s*([\d.,]+\s*[KMGT]B)', tail)
            rows.append({**({'file_name': inside} if inside and inside != name else {}), 'name': name, 'torrent_hash': found, 'seeders': _count(seeds), 'size': _size(size.group(1)) if size else 0.0, 'origin_sites': source_provenance.reported(item), 'reported_upstreams': source_provenance.reported_labels(item)})
        return rows[:MAX_ROWS]


# ---- torrents-csv (captured 2026-11-26): an open index published as a JSON search API ----
class TorrentsCsv:
    name, host = 'torrents-csv', 'https://torrents-csv.com'

    def applies(self, request):
        return True

    def plan(self, request):
        # its index matches the title words exactly: a film's year would hide every hit, so films are searched by title alone (the year is checked afterwards)
        words = _words(request) if request.get('media_type') == 'episode' else _title(request)[0]
        return ['%s/service/search?size=%d&q=%s' % (self.host, MAX_ROWS, urllib.parse.quote_plus(words))]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('torrents'), list):
            raise ValueError('layout changed')
        rows = []
        for item in data['torrents'][:MAX_ROWS]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('infohash'))
            if found and item.get('name'):
                rows.append({'name': str(item['name']), 'torrent_hash': found, 'seeders': int(_num(item.get('seeders'))), 'size': _num(item.get('size_bytes'))})
        return rows


# ---- Stremio-style indexers that answer like Torrentio: one lookup by IMDb id, the info hash in each stream ----
class _Stremio(Torrentio):
    """Same request shape and `streams` list as Torrentio. Details can sit in `title` or in `description`."""
    assumed_seeders = 0        # a service that lists no seeder count sets 1 (it only lists releases it found)

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('streams'), list):
            raise ValueError('layout changed')
        rows = []
        for item in data['streams'][:MAX_ROWS * 3]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('infoHash'))
            hint = item.get('behaviorHints') if isinstance(item.get('behaviorHints'), dict) else {}
            body = str(item.get('description') or item.get('title') or '')
            lines = body.split('\n')
            name = str(hint.get('filename') or '').strip()
            if not name:
                name = re.sub(r'^\U0001F4C4\s*', '', lines[0]).strip() if lines else ''
            if not found or not name:
                continue
            seeds = re.search(r'(?:\U0001F464|\U0001F465)\s*([\d,]+)', body) or re.search(r'([\d,]+)\s*seeders', body)
            size = re.search(r'\U0001F4BE\s*([\d.,]+\s*[KMGT]i?B)', body)
            rows.append({'name': name, 'torrent_hash': found, 'seeders': _count(seeds) or self.assumed_seeders, 'size': _size(size.group(1)) if size else _num(hint.get('videoSize')), 'origin_sites': source_provenance.reported(item), 'reported_upstreams': source_provenance.reported_labels(item)})
        return rows[:MAX_ROWS]


class TorrentsDb(_Stremio):
    name, host = 'torrentsdb', 'https://torrentsdb.com'


class Meteor(_Stremio):
    name, host = 'meteor', 'https://meteorfortheweebs.midnightignite.me'


# ---- Zilean (a public index of debrid-cached release names): one search by title (and year or season/episode), JSON list ----
class Zilean:
    name, host = 'zilean', 'https://zileanfortheweebs.midnightignite.me'

    def applies(self, request):
        return True

    def plan(self, request):
        title, exp = _title(request)
        query = 'Query=%s' % urllib.parse.quote(title)
        if request.get('media_type') == 'episode':
            query += '&Season=%d&Episode=%d' % (int(exp['season']), int(exp['episode']))
        elif exp.get('year'):
            query += '&Year=%s' % exp['year']
        return ['%s/dmm/filtered?%s' % (self.host, query)]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError('layout changed')
        rows = []
        for item in data[:MAX_ROWS]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('info_hash'))
            if found and item.get('raw_title'):
                # the index records no seeder count: a cached release is available, so it counts as 1 for the strict filter
                rows.append({'name': str(item['raw_title']), 'torrent_hash': found, 'seeders': 1, 'size': _num(item.get('size'))})
        return rows


# ---- Rutor (captured 2026-12-06): list rows with a magnet link, the size and the seeder count ----
class Rutor(_Html):
    name, host, marker = 'rutor', 'https://rutor.info', 'class="gai"'

    def check(self, text):
        if not isinstance(text, str) or ('class="gai"' not in text and 'class="tum"' not in text and 'torrent' not in text.lower()):
            raise ValueError('layout changed')

    def plan(self, request):
        return ['%s/search/0/0/000/0/%s' % (self.host, urllib.parse.quote(_words(request)))]

    def parse(self, text, request):
        self.check(text)
        rows = []
        for row in re.findall(r'<tr class="(?:gai|tum)">(.*?)</tr>', text, re.S):
            link = re.search(r'btih:([0-9A-Fa-f]{40})', row)
            name = re.search(r'<a href="/torrent/[^"]*">(.*?)</a>', row, re.S)
            seeds = re.search(r'arrowup\.gif"[^>]*/>&nbsp;([\d,]+)', row)
            size = re.search(r'<td align="right">([\d.,]+&nbsp;[KMGT]B)</td>', row)
            if link and name and _hash(link.group(1)):
                rows.append({'name': _text(name.group(1)), 'torrent_hash': _hash(link.group(1)), 'seeders': _count(seeds),
                             'size': _size(size.group(1).replace('&nbsp;', ' ')) if size else 0.0})
        return rows[:MAX_ROWS]


class Comet(_Stremio):
    name, host = 'comet', 'https://comet.stremio.ru'
    assumed_seeders = 1


# ---- StremThru's torrent index: one lookup by IMDb id (with season and episode), JSON with hash, name, size and seeders ----
class Torz:
    # moved: stremthru.stremio.ru answers 301 to this address (2026-12-28). The request carries the film's public id only, no account, key or token.
    name, host = 'torz', 'https://stremthrufortheweebs.midnightignite.me'

    def applies(self, request):
        return bool(re.fullmatch(r'tt\d{5,9}', str(request.get('imdb') or '')))

    def plan(self, request):
        key = str(request['imdb'])
        if request.get('media_type') == 'episode':
            key += ':%d:%d' % (int(request['season']), int(request['episode']))
        return ['%s/v0/torrents?sid=%s' % (self.host, key)]

    def parse(self, text, request):
        try:
            data = json.loads(text)
        except ValueError:
            return self._cut_short(text)
        items = (data.get('data') or {}).get('items') if isinstance(data, dict) else None
        if not isinstance(items, list):
            raise ValueError('layout changed')
        rows = []
        for item in items[:MAX_ROWS * 3]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('hash'))
            if found and item.get('name'):
                rows.append({'name': str(item['name']), 'torrent_hash': found, 'seeders': int(_num(item.get('seeders'))), 'size': _num(item.get('size'))})
        return rows[:MAX_ROWS]

    def _cut_short(self, text):
        """The answer lists every file of every torrent and can pass the page size limit: read the complete leading items instead of failing."""
        rows = []
        for found, name, size, seeds in re.findall(r'"hash":\s*"([0-9a-fA-F]{40})",\s*"name":\s*"([^"]*)",\s*"size":\s*(\d+).*?"seeders":\s*(\d+)', text, re.S):
            if _hash(found):
                rows.append({'name': html.unescape(name), 'torrent_hash': _hash(found), 'seeders': int(seeds), 'size': float(size)})
        if not rows:
            raise ValueError('layout changed')
        return rows[:MAX_ROWS]


# ---- Torznab feeds (an RSS answer with `torznab:attr` fields): BitMagnet's public index and Torlock ----
class _Torznab:
    assumed_seeders = 0

    def applies(self, request):
        return True

    def parse(self, text, request):
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            raise ValueError('layout changed')
        if root.tag != 'rss' or root.find('channel') is None:
            raise ValueError('layout changed')
        rows = []
        for item in root.iter('item'):
            attrs = {a.get('name'): a.get('value') for a in item.iter('{http://torznab.com/schemas/2015/feed}attr')}
            found = _hash(attrs.get('infohash')) or _hash(item.findtext('guid'))
            title = (item.findtext('title') or '').strip()
            if found and title:
                rows.append({'name': title, 'torrent_hash': found, 'seeders': int(_num(attrs.get('seeders'))) or self.assumed_seeders,
                             'size': _num(item.findtext('size') or attrs.get('size'))})
        return rows[:MAX_ROWS]


class BitMagnet(_Torznab):
    name, host = 'bitmagnet', 'https://bitmagnetfortheweebs.midnightignite.me'
    assumed_seeders = 1

    def applies(self, request):
        return bool(re.fullmatch(r'tt\d{5,9}', str(request.get('imdb') or '')))

    def plan(self, request):
        imdb = str(request['imdb'])
        if request.get('media_type') == 'episode':
            return ['%s/torznab/api?t=tvsearch&imdbid=%s&season=%d&ep=%d' % (self.host, imdb, int(request['season']), int(request['episode']))]
        return ['%s/torznab/api?t=movie&imdbid=%s' % (self.host, imdb)]


class Torlock(_Torznab):
    name, host = 'torlock', 'https://www.torlock.com'

    def plan(self, request):
        kind = 'tvsearch' if request.get('media_type') == 'episode' else 'movie'
        return ['%s/torznab/api?t=%s&q=%s' % (self.host, kind, urllib.parse.quote_plus(_words(request)))]


# ---- TorrentGalaxy (JSON post list): hash, name, size and seeders per post ----
class TorrentGalaxy:
    name, host = 'torrentgalaxy', 'https://torrentgalaxy.info'

    def applies(self, request):
        return True

    def plan(self, request):
        return ['%s/get-posts/keywords:%s:format:json/' % (self.host, urllib.parse.quote(_words(request)))]

    def parse(self, text, request):
        data = json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.get('results'), list):
            raise ValueError('layout changed')
        rows = []
        for item in data['results'][:MAX_ROWS]:
            if not isinstance(item, dict):
                raise ValueError('layout changed')
            found = _hash(item.get('h'))
            if found and item.get('n'):
                rows.append({'name': str(item['n']), 'torrent_hash': found, 'seeders': int(_num(item.get('se'))), 'size': _num(item.get('s'))})
        return rows


# ---- Torrentz2 (written from the site's documented list layout, not a capture: it did not answer from the sandbox, so the first phone log is the check) ----
class Torrentz2(_Html):
    name, host, marker = 'torrentz2', 'https://torrentz2.nz', '<dl'

    def plan(self, request):
        return ['%s/search?q=%s' % (self.host, urllib.parse.quote_plus(_words(request)))]

    def parse(self, text, request):
        self.check(text)
        rows = []
        for row in re.findall(r'<dl[^>]*>(.*?)</dl>', text, re.S):
            link = re.search(r'btih(?:%3A|:)([0-9A-Fa-f]{40})', row)
            cols = [_text(c) for c in re.findall(r'<span[^>]*>(.*?)</span>', row, re.S)]
            name = re.search(r'dn(?:=|%3D)([^&"\s]+)', row)
            title = _text(urllib.parse.unquote_plus(name.group(1))) if name else ''
            if link and _hash(link.group(1)) and title:
                rows.append({'name': title, 'torrent_hash': _hash(link.group(1)), 'seeders': _count(re.fullmatch(r'([\d,]+)', cols[3])) if len(cols) > 3 else 0,
                             'size': _size(cols[2]) if len(cols) > 2 else 0.0})
        return rows[:MAX_ROWS]


class Leet:
    """The 1337x list/detail adapter from independent_search, as one more family (its pages are not JSON)."""
    name, host = '1337x', independent_search.DOMAINS[0]

    def applies(self, request):
        return True


from provider_candidate_uindex import UIndex

SIMPLE = (UIndex(), Apibay(), Yts(), Eztv(), Knaben(), Bitsearch(), TorrentDownload(), Lime(), Kick(), Nyaa(), Torrentio(), TorrentsCsv(), TorrentsDb(), Meteor(), Zilean(), Rutor(), Comet(), Torz(), BitMagnet(), Torlock(), TorrentGalaxy(), Torrentz2())
from provider_native import adapters as native_adapters
SIMPLE += native_adapters()
SITES = tuple(a.name for a in SIMPLE) + (Leet.name,)
MAX_WORKERS = max(MAX_WORKERS, len(SITES))


def source_hosts():
    """{host name: source} for the sites our search asks. Names only: whoever reads this asks nothing with it (provider_network)."""
    return {urllib.parse.urlsplit(origin).hostname: a.name for a in SIMPLE for origin in (getattr(a, 'mirrors', None) or (a.host,))}
# family -> (media, transport, needs, notes): the coverage matrix kept in docs/SOURCE-COVERAGE.md
COVERAGE = {
    'uindex': ('movie+episode', 'public HTML lists', 'none', 'homepage and weekly/yearly/all-time top lists'),
    'apibay': ('movie+episode', 'public JSON API', 'none', 'remote index'),
    'yts': ('movie', 'public JSON API', 'none', 'remote index'),
    'eztv': ('episode (IMDb id)', 'public JSON API', 'none', 'remote index'),
    'knaben': ('movie+episode', 'public JSON API', 'none', 'aggregator over many trackers'),
    'bitsearch': ('movie+episode', 'HTML list page', 'none', 'remote index'),
    'torrentdownload': ('movie+episode', 'HTML list page', 'none', 'remote index'),
    'limetorrents': ('movie+episode', 'HTML list page (host redirects)', 'none', 'remote index'),
    'kick4ss': ('movie+episode', 'HTML list page', 'none', 'remote index'),
    'nyaa': ('episode (anime)', 'RSS feed', 'none', 'remote index'),
    'torrentio': ('movie+episode (IMDb id)', 'public JSON API', 'none', 'aggregator over about ten trackers'),
    'torrents-csv': ('movie+episode', 'public JSON API', 'none', 'open index'),
    'torrentsdb': ('movie+episode (IMDb id)', 'public JSON API', 'none', 'aggregator'),
    'meteor': ('movie+episode (IMDb id)', 'public JSON API', 'none', 'aggregator'),
    'zilean': ('movie+episode', 'public JSON API', 'none', 'open index of cached releases'),
    'rutor': ('movie+episode', 'HTML list page', 'none', 'remote index'),
    'comet': ('movie+episode (IMDb id)', 'public JSON API', 'none', 'aggregator'),
    'torz': ('movie+episode (IMDb id)', 'public JSON API', 'none', 'index of torrents found on the DHT network'),
    'bitmagnet': ('movie+episode (IMDb id)', 'public Torznab feed', 'none', 'index of torrents found on the DHT network'),
    'torlock': ('movie+episode', 'public Torznab feed', 'none', 'remote index'),
    'torrentgalaxy': ('movie+episode', 'public JSON API', 'none', 'remote index'),
    'torrentz2': ('movie+episode', 'HTML list page', 'none', 'remote index; layout from documentation, unconfirmed live'),
    '1337x': ('movie+episode', 'HTML list + detail pages', 'none', 'remote index; Cloudflare on mirrors'),
}


from provider_upstreams import PACK as PACK14
for _key, _spec in PACK14.items():
    if _key != 'dmm':
        COVERAGE[_key] = ('episode' if _spec[2] in ('anime', 'episode') else 'movie+episode',
                         'first-party discovery', 'configuration' if _key == 'mediafusion' else 'none',
                         'default off pending owner testing; unknown peers require cache proof')


def _trail(adapter, host, error, text=''):
    """One log line per domain that did not work (build 1062: Kick4ss said `unsupported` and the log could not tell which domain or what page came back). The domain and the answer's kind, and for a page
    that was not the expected one its <title> (a site's own words; never a URL, a query or an account)."""
    try:
        import re
        import source_contract
        import xbmc
        title = re.search(r'<title[^>]*>(.*?)</title>', text, re.S | re.I) if isinstance(text, str) else None
        xbmc.log('Kodi iOS own: mirror %s %s %s' % (adapter.name, host.split('//')[-1], source_contract.classify(error)) + (' title=%r' % re.sub(r'\s+', ' ', title.group(1)).strip()[:50] if title else ''), xbmc.LOGINFO)
    except Exception:
        pass


def _one(adapter, request, fetch, deadline, clock, cancel=None):
    """Rows for one adapter behind the torrent gate (torrent_gate.py), or raises. Gate closed: nothing is asked and the outcome is `offline`."""
    with torrent_gate.search(fetch) as gate:
        if not gate.ok():
            raise source_contract.Outcome(source_contract.OFFLINE)
        def guarded(url, seconds):
            if cancel and cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            return gate.guard(fetch)(url, seconds)
        guarded.gate_session = gate
        return _ask_one(adapter, request, guarded, deadline, clock, cancel)


def _ask_one(adapter, request, fetch, deadline, clock, cancel=None):
    """Rows for one adapter, or raises. Each adapter makes its own requests and nothing else. An adapter with `mirrors` (the same site on several domains) tries them in order until one
    answers; when none does, the last error is the answer (a refusal stays a refusal)."""
    if cancel and cancel():
        raise source_contract.Outcome(source_contract.CANCELED)
    if getattr(adapter, 'pack14', False):
        return adapter.run(request, fetch, deadline, clock, cancel)
    import provider_addresses
    import own_providers
    session = getattr(fetch, 'gate_session', None)
    if adapter.name == 'uindex' and request.get('browser_search') is True:
        import browser_native_bridge
        fetch = browser_native_bridge.routed_fetch(own_providers.profile_dir(), fetch, cancel,
            session.ok if session is not None else torrent_gate.may_search)
    fetch = provider_addresses.routed_fetch(adapter.name, fetch, own_providers.profile_dir())
    if getattr(adapter, 'public_lists', False):
        import provider_check
        proof = {'requests': 0}
        budget = provider_check.Budget(fetch, clock, cancel or (lambda: False), proof, site=adapter.name)
        if session is not None:
            budget.permission = session.ok
        budget.deadline = min(budget.deadline, deadline)
        return adapter.collect(budget.get, request)
    if getattr(adapter, 'mirrors', None):
        failure = None
        for host in adapter.order():
            if deadline - clock() < .5 and failure is not None:
                break
            text = ''
            try:
                rows = []
                for url in adapter.plan(request, host)[:2]:
                    text = fetch(url, max(.5, min(independent_search.FETCH_SECONDS, deadline - clock())))
                    rows.extend(adapter.parse(text, request))
                adapter.good = host
                return by_release_numbers(adapter, request, rows, lambda asking: adapter.plan(asking, host)[0], fetch, deadline, clock)
            except Exception as error:
                failure = error
                _trail(adapter, host, error, text)
        raise failure
    rows = []
    began = clock()
    for number, url in enumerate(adapter.plan(request)[:getattr(adapter, 'questions', 2)]):
        if number > 1 and (clock() - began >= EXTRA_SECONDS or deadline - clock() < .5):
            break                  # what is found so far must be in before the search ends
        try:
            text = fetch(url, max(.5, min(independent_search.FETCH_SECONDS, deadline - clock())))
            rows.extend(adapter.parse(text, request))
        except Exception:
            if number and getattr(adapter, 'extra_optional', False):
                break
            raise
    if getattr(adapter, 'numbered', False):
        return rows
    return by_release_numbers(adapter, request, rows, lambda asking: adapter.plan(asking)[0], fetch, deadline, clock)


def by_release_numbers(adapter, request, rows, url_for, fetch, deadline, clock):
    """`rows`, plus what the site gives when asked by the releases' own numbering (anime_match.more_queries: only for a show in the anime table whose
    ordinary answer holds little of the episode). A site asked by id has nothing else to ask. A failure here never loses what the site already gave."""
    if not (request.get('expected') or {}).get('numbering'):
        return rows
    try:
        import anime_match
        queries = anime_match.more_queries(provider_fallback.expected(request), [row['name'] for row in rows], MORE_QUESTIONS)
        asked, began = set(adapter.plan(request)), clock()
        for words in queries:
            left = min(EXTRA_SECONDS, deadline - clock() - .5)
            if left < .5 or clock() - began >= EXTRA_SECONDS:
                break
            url = url_for(dict(request, search_words=words))
            if url in asked:
                continue
            asked.add(url)
            rows = rows + adapter.parse(fetch(url, left), request)
    except Exception:
        pass
    return rows


def absorb(job, adapter, request, report, found, waits):
    """Fold one finished site into the report and the candidate list (an error becomes its typed outcome and its Retry-After)."""
    try:
        result = job.result()
    except Exception as error:
        report[adapter.name] = source_contract.classify(error)
        try:
            import source_health
            waits[adapter.name] = source_health.retry_after(error)
        except Exception:
            pass
        return
    if adapter.name == '1337x':
        outcome, items = result
        report[adapter.name] = outcome
        found.extend(items)
        return
    kept = provider_fallback.verified(result, request, independent_search.PROVIDER)     # seeders must be > 0: the hash is the handle
    report[adapter.name] = source_contract.OK if kept else source_contract.EMPTY
    for item in kept:
        item['magnet'] = 'magnet:?xt=urn:btih:' + item['torrent_hash']
        item['site'] = adapter.name
        found.append(source_contract.stamp(item))
    try:
        import provider_upstreams
        import own_providers
        provider_upstreams.Registry(own_providers.profile_dir()).observe(adapter.name,
            [name for item in kept for name in list(item.get('origin_sites', [])) + list(item.get('reported_upstreams', []))])
    except (OSError, ValueError, TypeError):
        pass


def good_enough(found):
    """True when GOOD_COUNT sources have HEALTHY_PEERS or more peers each: a swarm that can really stream. Five rows with one peer each are not enough to stop asking."""
    return sum(1 for item in found if int(item.get('seeders') or 0) >= HEALTHY_PEERS) >= GOOD_COUNT


_SINGLE = re.compile(r'(?<![a-z0-9])(?:s\d+[ ._-]*e|\d+x)\d+(?!\d|[ ._-]*e\d|[ ._]*-[ ._]*\d+\b)', re.I)


def _phone_enough(found, request):
    """Count different verified releases. Zilean lists cached releases; its one assumed peer is not a measured swarm.
    For an episode, a season pack can still be offered but is not a reason to stop looking for the episode itself."""
    strong = set()
    for item in found:
        if _num(item.get('seeders')) < HEALTHY_PEERS and item.get('site') != 'zilean':
            continue
        if request.get('media_type') == 'episode' and len(_SINGLE.findall(str(item.get('name') or ''))) != 1:
            continue
        key = str(item.get('torrent_hash') or '').lower()
        if key:
            strong.add(key)
            if len(strong) >= GOOD_COUNT:
                return True
    return False


def incomplete(report, found, request):
    """True when a phone's search ended with sites still silent and too few strong rows: such a list is not kept for later. A search that stopped because it had
    enough is complete. Windows keeps every list, as before."""
    return os.name != 'nt' and any(state in ('pending', source_contract.TIMEOUT) for state in (report or {}).values()) and not _phone_enough(found, request)


def search_all(request, fetch=independent_search.default_fetch, cancel=None, timeout=independent_search.TOTAL_SECONDS,
               clock=time.monotonic, disabled=(), health=None, on_early=None, on_discovered=None, patient=False, on_late=None, pace=None):
    """-> (outcome, candidates, {site: outcome}); the last one's `unasked` names the sites that were not asked, with the reason (OFF, RESTING, OTHER_KIND). `disabled` skips a site entirely (used by tests and a future setting). `on_early(found)` is called once, with the
    candidates in hand, when EARLY_CANDIDATES are in and the grace starts (own_pipeline checks them in the debrid cache while the slower sites finish).
    Optional on_discovered receives stored hashes missing from this live search,
    separately from playable candidates. Its host must perform availability checks.
    `patient`: every site is waited for up to `timeout` (a download: nobody waits for a picture).
    `on_late(rows)`: the search still ends early, but the sites that were still answering go on for the rest of `timeout`, behind the same gate and until `cancel`; it is called on a
    thread of its own with each site's new links, so an open quality card can grow.
    `pace()`: a search nobody waits for steps aside here, before each request and before its answer is read (search_ahead: while a page scrolls)."""
    if cancel and cancel():
        return source_contract.CANCELED, [], {}
    if not provider_fallback.eligible(request):
        return source_contract.UNSUPPORTED, [], {}
    if pace is not None:
        fetch = _paced(fetch, pace)
    passing = torrent_gate.search(fetch)
    gate = passing.__enter__()      # P2P on and a confirmed VPN, unless a debrid service is in use
    going = []                      # the sites still answering keep the pass; they give it back themselves
    try:
        if not gate.ok():
            return source_contract.OFFLINE, [], {}
        result = _search_all(request, gate, gate.guard(fetch), cancel, timeout, clock, disabled, health, on_early, patient, on_late, going)
        if result[0] == source_contract.CANCELED:
            return result
        kept = []
        if not result[1] and result[0] != source_contract.CANCELED and gate.ok() and not (cancel and cancel()):
            kept = _backups(request, disabled)      # only now, when the search found nothing (backup_links.py)
        if on_discovered and gate.ok() and result[0] != source_contract.CANCELED and not (cancel and cancel()):
            _catalogue_discover(request, list(result[1]) + list(kept), disabled, cancel, on_discovered)
        if cancel and cancel():
            return source_contract.CANCELED, [], result[2]
        if not gate.ok():
            return source_contract.OFFLINE, [], result[2]
        if going:
            try:
                threading.Thread(target=going[0], args=(lambda held=passing: held.__exit__(None, None, None),), name='kodi-late-sites', daemon=True).start()
                passing = None      # theirs from here on
            except RuntimeError:      # no thread to spare: they are stopped below
                pass
    finally:
        if passing is not None:
            for stop in going[1:]:      # nobody listens to the late sites: they make no further request
                stop()
            passing.__exit__(None, None, None)
    _remember(result[1])
    _keep(request, result[1])
    if kept:
        return source_contract.OK, kept, result[2]
    return result


def _paced(fetch, pace):
    def paced(*args, **more):
        pace()
        text = fetch(*args, **more)
        pace()
        return text
    if getattr(fetch, 'gate_session', None) is not None:
        paced.gate_session = fetch.gate_session
    return paced


def _catalogue_discover(request, found, disabled, cancel, receive):
    """Optional local metadata lane; never promotes a saved hash to a live result."""
    try:
        import shared_link_catalog
        import own_providers
        import stream_providers
        profile = own_providers.profile_dir()
        if profile:
            off = set(disabled) | set(stream_providers.off_keys())
            rows = shared_link_catalog.discover_missing(profile, request, current=found, off=off, cancel=cancel)
            if not (cancel and cancel()):
                receive(rows)
    except Exception:
        pass      # Optional storage/consumer errors cannot replace the live search.


def _backups(request, disabled=()):
    try:
        import backup_links
        import source_contract
        off = set(disabled)
        try:      # switched off on Settings > Providers: its links are not offered either
            import stream_providers
            off |= set(stream_providers.off_keys())
        except Exception:
            pass
        return [source_contract.stamp(c) for c in backup_links.candidates(request, off=off)]
    except Exception:
        return []


def _keep(request, found):
    try:
        import backup_links
        backup_links.note(request, found)
    except Exception:
        pass


def _remember(found):
    """After the results are in: the history behind "sources known" (link_history.py). Nothing here can change or hold up the search."""
    try:
        import link_history
        import own_providers
        link_history.note(link_history.folder_of(own_providers.profile_dir()), found)
    except Exception:
        pass
    try:
        import shared_link_catalog
        import own_providers
        profile = own_providers.profile_dir()
        if profile and found:
            shared_link_catalog.note(profile, found)
    except (OSError, ValueError, TypeError, sqlite3.Error):
        pass


class Report(dict):
    """{site: outcome} of the sites that were asked; `unasked`: {site: why} of the others."""
    unasked = {}


def _late_sites(jobs, found, request, deadline, clock, stop, stopping, gate, health, on_late, release):
    """The sites that were still answering when the search ended: each one's new links are handed over as they come. The pass is given back when the last request is over, also when
    the page is still busy with the rows."""
    left, once, given = [len(jobs)], threading.Lock(), []

    def give_back(ended=0):
        with once:
            left[0] -= ended
            if given or (ended and left[0]):
                return
            given.append(1)
        release()
    known, waiting = {str(item.get('torrent_hash') or '').lower() for item in found}, set(jobs)
    network = lambda: not gate.lost.is_set() and (bool(given) or gate.ok())      # the pass was good while they were asked: closing it afterwards takes no row away
    for job in jobs:
        job.add_done_callback(lambda job: give_back(1))
    try:
        while waiting and not stopping() and network() and clock() < deadline:
            done, waiting = wait(waiting, timeout=min(.25, max(.01, deadline - clock())), return_when=FIRST_COMPLETED)
            for job in done:
                report, waits, rows = {}, {}, []
                absorb(job, jobs[job], request, report, rows, waits)
                if stopping() or not network():
                    return
                if health is not None:
                    for site, outcome in report.items():
                        health.record(site, outcome, waits.get(site, 0))
                new = {}
                for item in rows:
                    key = str(item.get('torrent_hash') or '').lower()
                    if key not in known and (key not in new or (item.get('seeders') or 0) > (new[key].get('seeders') or 0)):
                        new[key] = dict(item, sites=[jobs[job].name])
                if new:
                    known.update(new)
                    fresh = sorted(new.values(), key=lambda item: -(item.get('seeders') or 0))
                    _remember(fresh)
                    on_late(fresh)
    except Exception:      # noqa: BLE001 - the search itself is long over; a page that has closed is no fault
        pass
    finally:
        stop.set()
        for job in waiting:
            job.cancel()
        give_back()


def _search_all(request, gate, fetch, cancel, timeout, clock, disabled, health, on_early, patient=False, on_late=None, going=None):
    deadline = clock() + max(0, float(timeout))
    cooling = {a.name for a in SIMPLE + (Leet(),) if health is not None and health.state(a.name) == 'cooldown'}
    disabled = tuple(disabled) + tuple(cooling)            # a source cooling down is not asked again until its cooldown ends
    try:
        import stream_providers
        disabled = disabled + tuple(stream_providers.off_keys())      # switched off on Settings > Providers
    except Exception:
        pass
    adapters = [a for a in SIMPLE if a.name not in disabled and a.applies(request)]
    unasked = {a.name: RESTING if a.name in cooling else OFF if a.name in disabled else OTHER_KIND for a in SIMPLE + (Leet(),)
               if a.name in disabled or (a.name != '1337x' and a not in adapters)}
    report, found, waits = Report(), [], {}
    report.unasked = unasked
    phone = os.name != 'nt'
    stop = threading.Event()

    def stopping():
        if not stop.is_set() and cancel and cancel():
            stop.set()
        return stop.is_set()

    def read(url, timeout):
        # Also covers the detail requests made by 1337x's own workers.
        if stopping():
            raise source_contract.Outcome(source_contract.CANCELED)
        left = deadline - clock()
        if left <= 0:
            raise source_contract.Outcome(source_contract.TIMEOUT)
        text = fetch(url, min(timeout, left))
        if stopping():
            raise source_contract.Outcome(source_contract.CANCELED)
        return text
    read.gate_session = getattr(fetch, 'gate_session', None)     # the workers share this search's pass (a pressed check, a debrid cloud search)

    pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    try:
        jobs = {pool.submit(_one, a, request, read, deadline, clock, stopping): a for a in adapters}
        if '1337x' not in disabled:
            jobs[pool.submit(lambda: independent_search.search(request, fetch=read, cancel=stopping, timeout=max(0, deadline - clock()), clock=clock))] = Leet()
        waiting, first_at, began = set(jobs), None, clock()
        while waiting:
            if stopping():
                break
            left = deadline - clock()
            if left <= 0 or not gate.ok():
                break
            if phone and found and not patient and clock() - began >= PHONE_PATIENT:
                break
            if first_at is not None and not patient and clock() - first_at >= GRACE:
                if phone:
                    if _phone_enough(found, request):
                        break
                elif good_enough(found) or clock() - began >= PATIENT:
                    break
            step = min(left, GRACE if first_at is None else .25)
            if phone and found and not patient:
                step = min(step, max(.01, PHONE_PATIENT - (clock() - began)))
            if cancel:
                step = min(step, .05)
            done, waiting = wait(waiting, timeout=step, return_when=FIRST_COMPLETED)
            if stopping():
                waiting.update(done)
                break
            for job in done:
                absorb(job, jobs[job], request, report, found, waits)
            if first_at is None and len(found) >= EARLY_CANDIDATES:
                first_at = clock()
                if on_early is not None:
                    try:
                        on_early(list(found))
                    except Exception:
                        pass
        canceled = stopping()
        on = on_late is not None and going is not None and bool(waiting) and not canceled and clock() < deadline and gate.ok()
        if not on:
            stop.set()                # running adapters must make no more requests, including mirrors and detail pages
        for job in waiting:
            on or job.cancel()
            # Late, not failed: a site still answering when we had enough (or when time ran out) is not penalised in health.
            report[jobs[job].name] = source_contract.TIMEOUT if clock() >= deadline else 'pending'
        if on:
            going.append(lambda release: _late_sites(dict((job, jobs[job]) for job in waiting), list(found), request, deadline, clock, stop, stopping, gate, health, on_late, release))
            going.append(lambda: (stop.set(), [job.cancel() for job in waiting]))
    except BaseException:
        on = False
        raise
    finally:
        if not on:
            stop.set()
        try:
            pool.shutdown(wait=False, **({} if on else {'cancel_futures': True}))
        except TypeError:   # Python 3.8 (Kodi on Windows) has no cancel_futures
            pool.shutdown(wait=False)
    if canceled or (cancel and cancel()):
        return source_contract.CANCELED, [], report
    if not gate.ok():                  # the VPN went while searching: what came in is dropped, and no site is marked down for it
        return source_contract.OFFLINE, [], report
    if health is not None:
        for site, outcome in report.items():
            health.record(site, outcome, waits.get(site, 0))
    best, gave = {}, {}
    for item in found:
        key = str(item.get('torrent_hash') or '').lower()
        gave.setdefault(key, set()).add(item.get('site') or '1337x')
        if key not in best or (item.get('seeders') or 0) > (best[key].get('seeders') or 0):
            best[key] = item
    merged = sorted(best.values(), key=lambda i: -(i.get('seeders') or 0))
    for item in merged:      # every site that gave this link, for the history (one row is offered)
        item['sites'] = sorted(gave[str(item.get('torrent_hash') or '').lower()])
    if merged:
        try:
            import provider_recovery
            failed = [key for key, result in report.items() if result in source_contract.OUTCOMES and result not in (source_contract.OK, source_contract.EMPTY, source_contract.CANCELED)]
            winner = merged[0].get('site') or '1337x'
            if failed:
                provider_recovery.default().event(winner, 'alternative', previous=failed[0])
        except Exception:
            pass
        return source_contract.OK, merged, report
    outcomes = set(report.values())
    if source_contract.EMPTY in outcomes or not outcomes:
        return source_contract.EMPTY, [], report
    # The most actionable failure wins, deterministically. A site nobody has an account for was never asked, so it speaks only when no other site failed.
    for kind in (source_contract.REFUSED, source_contract.UNSUPPORTED, source_contract.EXPIRED,
                 source_contract.TIMEOUT, source_contract.OFFLINE, source_contract.ACCOUNT_REQUIRED):
        if kind in outcomes:
            return kind, [], report
    return source_contract.OFFLINE, [], report

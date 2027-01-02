"""Balla's staged provider code pack. Importing never changes the active catalog.

Discovery only: no torrent download, debrid account operation or playback.
Beta integration calls search() alongside main search, supplying the existing
availability verifier for peer-unknown releases. Unknown peers are never invented.
"""
import base64
import html
import json
import math
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from urllib.parse import parse_qs, quote, quote_plus, urlencode, urlsplit

import independent_sites as legacy
import provider_upstreams as upstreams
import source_contract as contract

MAX_ROWS, MAX_BODY, MAX_REQUESTS = 40, 2 * 1024 * 1024, 10
MORE_ANIME, MORE_OTHER = 4, 2      # further questions for a show the releases number differently (anime_match.more_queries): anime sites, other sites
MORE_SECONDS = 3.0                 # they are started only this long after the first answer, and none may take longer
MAX_SHOW = 400       # rows read of a page that lists one whole show, before the asked episode is picked out of them
ANIME = {'animetosho', 'nekobt', 'tsukihime', 'subsplease', 'tokyotosho'}


def _number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else 0
    except (ValueError, TypeError, OverflowError):
        return 0


def _hash(value):
    value = str(value or '').strip()
    if value.startswith('magnet:?'):
        hashes = parse_qs(urlsplit(value).query).get('xt', [])
        value = next((h[9:] for h in hashes if h.lower().startswith('urn:btih:')), '')
    if re.fullmatch('[a-zA-Z2-7]{32}', value):
        try:
            value = base64.b32decode(value.upper()).hex()
        except ValueError:
            return ''
    return legacy._hash(value)


def _row(site, name, digest, size=0, peers=None):
    digest = _hash(digest)
    if not digest or not isinstance(name, str) or not name.strip() or len(name) > 2048:
        return None
    return {'name': html.unescape(name.strip()), 'torrent_hash': digest,
            'size': _number(size), 'seeders': int(_number(peers)),
            'seeders_known': peers is not None, 'site': site,
            'origin_sites': [upstreams.PACK[site][0]],
            'needs_availability_check': not peers or _number(peers) == 0}


def _json(text):
    return json.loads(text)


def _xml(text):
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('Unsafe feed')
    root = ET.fromstring(text)
    if root.tag.rsplit('}', 1)[-1] not in ('rss', 'feed'):
        raise ValueError('Unexpected feed')
    return root


def _wanted(name, request):
    """True when a release name fits the request. Only orders what is read first; _verify decides."""
    import provider_fallback
    import source_match
    try:
        return bool(source_match.check(name, provider_fallback.expected(request), result={'name': name})[0])
    except Exception:
        return False


def _first_wanted(rows, request):
    """At most MAX_ROWS rows, the ones that fit the request first: a site that lists a whole show, newest first, has the asked episode far down."""
    return sorted(rows, key=lambda row: not _wanted(row['name'], request))[:MAX_ROWS] if len(rows) > MAX_ROWS else rows


def _title(request):
    return str(request.get('show_title') or request.get('title') or '').strip()


def _asked_for(request):
    """What an anime site is searched for: the show's title, or a name or number the releases use (request['search_words'])."""
    return str(request.get('search_words') or '') or _title(request)


class Context:
    def __init__(self, site, fetch, request, deadline, cancel=lambda: False, clock=time.monotonic):
        self.site, self.fetch, self.request = site, fetch, request
        self.deadline, self.cancel, self.clock, self.requests = deadline, cancel, clock, 0
        self.origins = upstreams.inventory()[site]['origins']

    def check(self):
        if self.cancel():
            raise contract.Outcome(contract.CANCELED)
        if self.clock() >= self.deadline:
            raise TimeoutError('Provider deadline')

    def get(self, path, origin=None, seconds=7):
        self.check()
        origin = origin or self.origins[0]
        if not upstreams.approved_origin(origin, self.origins):
            raise ValueError('Unapproved origin')
        if not isinstance(path, str) or not path.startswith('/') or path.startswith('//') or '\\' in path:
            raise ValueError('Invalid discovery path')
        self.requests += 1
        if self.requests > MAX_REQUESTS:
            raise contract.Outcome(contract.UNSUPPORTED)
        text = self.fetch(origin + path, max(.001, min(seconds, self.deadline - self.clock())))
        self.check()
        if not isinstance(text, str) or len(text.encode('utf-8')) > MAX_BODY:
            raise ValueError('Unexpected discovery body')
        return text


class Adapter:
    name = ''

    def applies(self, request):
        if request.get('media_type') not in ('movie', 'episode') or not _title(request):
            return False
        if self.name in ANIME:
            return request.get('media_type') == 'episode' and bool(request.get('anime') or (request.get('expected') or {}).get('kind') == 'anime')
        return True

    def search(self, context):
        rows = self.parse(context.get(self.path(context.request)), context.request)
        return self.by_release_numbers(context, rows)

    def by_release_numbers(self, context, rows):
        """`rows`, plus what the site gives when asked by the releases' own numbering: only for a show in the anime table whose first answer holds
        little of the episode. A failure here never loses what the site already gave."""
        request = context.request
        if not (request.get('expected') or {}).get('numbering'):
            return rows
        try:
            import anime_match
            queries = anime_match.more_queries(legacy.provider_fallback.expected(request), [row['name'] for row in rows],
                                               MORE_ANIME if self.name in ANIME else MORE_OTHER)
            asked, began, more = {self.path(request)}, context.clock(), []
            for words in queries:
                left = min(MORE_SECONDS, context.deadline - context.clock() - .5)
                if left < .5 or context.clock() - began >= MORE_SECONDS:
                    break
                path = self.path(dict(request, search_words=words))
                if path in asked:
                    continue
                asked.add(path)
                more += self.parse(context.get(path, seconds=left), request)
        except Exception:
            pass
        return _first_wanted(rows + more, request) if more else rows


class AnimeTosho(Adapter):
    name = 'animetosho'

    def path(self, request):
        return '/api?t=search&q=' + quote_plus(_asked_for(request))

    def parse(self, text, request):
        rows = []
        for item in _xml(text).iter('item'):
            fields = {n.attrib.get('name'): n.attrib.get('value') for n in item.iter() if n.tag.endswith('attr')}
            row = _row(self.name, item.findtext('title'), fields.get('infohash'), fields.get('size'), fields.get('seeders'))
            if row:
                rows.append(row)
            if len(rows) >= MAX_ROWS:
                break
        return rows


class MediaFusion(Adapter):
    name = 'mediafusion'

    def __init__(self, configuration=''):
        self.configuration = str(configuration or '')

    def applies(self, request):
        return super().applies(request) and bool(re.fullmatch(r'tt\d{5,9}', str(request.get('imdb') or '')))

    def path(self, request):
        # Opaque configuration comes from the beta's existing provider settings,
        # never a source-embedded shared token or an arbitrary origin.
        if not self.configuration:
            raise contract.Outcome(contract.ACCOUNT_REQUIRED)
        if len(self.configuration) > 4096 or not re.fullmatch(r'[A-Za-z0-9_.~%-]+', self.configuration):
            raise ValueError('Invalid configuration')
        ident, kind = request['imdb'], 'movie'
        if request.get('media_type') == 'episode':
            ident += ':%d:%d' % (int(request['season']), int(request['episode']))
            kind = 'series'
        return '/%s/stream/%s/%s.json' % (self.configuration, kind, ident)

    def parse(self, text, request):
        data = _json(text)
        if not isinstance(data, dict) or not isinstance(data.get('streams'), list):
            raise ValueError('Unexpected streams')
        rows = []
        for item in data['streams'][:120]:
            if not isinstance(item, dict):
                continue
            if 'invalid_config' in str(item.get('url', '')):
                raise contract.Outcome(contract.ACCOUNT_REQUIRED)
            hint = item.get('behaviorHints') or {}
            body = str(item.get('description') or item.get('title') or '')
            name = hint.get('filename') or body.split('\n')[0].lstrip('\U0001f4c4 ')
            peers = re.search(r'(?:\U0001f464|\U0001f465)\s*([\d,]+)', body)
            size = re.search(r'\U0001f4be\s*([\d.,]+\s*[KMGT]i?B)', body)
            row = _row(self.name, name, item.get('infoHash'), legacy._size(size.group(1)) if size else hint.get('videoSize'),
                       peers.group(1).replace(',', '') if peers else None)
            if row:
                import source_provenance
                row['origin_sites'] = source_provenance.reported(item)
                row['reported_upstreams'] = source_provenance.reported_labels(item)
                rows.append(row)
        return rows[:MAX_ROWS]


class TheRarbg(Adapter):
    name = 'therarbg'
    fields = ('n', 'h', 'se', 's')

    def path(self, request):
        return '/get-posts/format:json:keywords:' + quote(legacy._words(request), safe='')

    def parse(self, text, request):
        data = _json(text)
        if not isinstance(data, dict) or not isinstance(data.get('results'), list):
            raise ValueError('Unexpected results')
        name, digest, peers, size = self.fields
        return [row for row in (_row(self.name, i.get(name), i.get(digest), i.get(size), i.get(peers))
                                for i in data['results'][:MAX_ROWS] if isinstance(i, dict)) if row]


class TorrentFunk(TheRarbg):
    name = 'torrentfunk'
    fields = ('name', 'infohash', 'seeds', 'size_bytes')

    def path(self, request):
        return '/api/search.json?' + urlencode({'limit': 100, 'sort': 'seeds',
                'category': '3' if request.get('media_type') == 'episode' else '1', 'q': legacy._words(request)})


class MagnetDL(Adapter):
    name = 'magnetdl'

    def path(self, request):
        return '/search/?q=%s&m=1' % quote_plus(legacy._words(request))

    def search(self, context):
        import provider_recovery
        journal = provider_recovery.default(getattr(context, 'profile', ''))
        failure = None
        for origin in context.origins:
            try:
                text = context.get(self.path(context.request), origin)
                if '<tr' not in text.lower():
                    raise ValueError('Unexpected search page')
                found = []
                for item in re.findall(r'<tr\b[^>]*>(.*?)</tr>', text, re.S | re.I)[:MAX_ROWS]:
                    # a row links its page more than once: a picture and an empty link first, then the one with the name
                    link = next((m for m in re.finditer(r'/single/(\d+)["\'][^>]*>(.*?)</a>', item, re.S) if legacy._text(m.group(2))), None)
                    cells = [legacy._text(v) for v in re.findall(r'<td\b[^>]*>(.*?)</td>', item, re.S | re.I)]
                    if link:
                        found.append((int(_number(cells[5].replace(',', ''))) if len(cells) > 5 else 0,
                                      link.group(1), legacy._text(link.group(2)), cells[4] if len(cells) > 4 else ''))
                out = []
                for peers, ident, name, size in sorted(found, key=lambda f: (_wanted(f[2], context.request), f[0]), reverse=True)[:8]:
                    if out and context.deadline - context.clock() < 2:
                        break                        # what was read counts: one slow page does not throw it away
                    detail = context.get('/single/' + ident, origin)
                    digest = re.search(r'Info Hash:</dt>\s*<dd>\s*([a-fA-F0-9]{40})', detail)
                    if digest:
                        row = _row(self.name, name, digest.group(1), legacy._size(size), peers)
                        if row:
                            out.append(row)
                journal.outcome(self.name, contract.OK if out else contract.EMPTY)
                return out
            except Exception as error:
                failure = error
                kind = contract.classify(error)
                if kind in (contract.CANCELED, contract.REFUSED, contract.ACCOUNT_REQUIRED, contract.TIMEOUT):
                    raise
                journal.outcome(self.name, kind)
        raise failure


class ShowRSS(Adapter):
    name = 'showrss'

    def applies(self, request):
        return super().applies(request) and request.get('media_type') == 'episode'

    def search(self, context):
        text = context.get('/browse')
        clean = lambda s: re.sub(r'[^a-z0-9]', '', str(s).lower())
        wanted = {clean(v) for v in [_title(context.request)] + list(context.request.get('aliases') or []) if isinstance(v, str)}
        ids = {m[0] for m in re.findall(r'<option\b[^>]*value=["\'](\d+)["\'][^>]*>(.*?)</option>', text, re.S | re.I)
               if clean(legacy._text(m[1])) in wanted}
        if not ids:
            return []
        if len(ids) != 1:
            raise ValueError('Ambiguous show identity')
        return self.parse(context.get('/show/%s.rss' % next(iter(ids))), context.request)

    def parse(self, text, request):
        return _first_wanted(_feed_rows(self.name, text, prefer_raw=True, limit=MAX_SHOW), request)


def _feed_rows(site, text, prefer_raw=False, limit=MAX_ROWS):
    rows = []
    for item in _xml(text).iter('item'):
        values = {node.tag.rsplit('}', 1)[-1]: node.text for node in item}
        name = values.get('raw_title') if prefer_raw else values.get('title')
        name = name or values.get('title')
        magnet = next((node.attrib.get('url') for node in item if str(node.attrib.get('url', '')).startswith('magnet:')), '')
        magnet = magnet or values.get('magnetURI') or values.get('magnet') or values.get('link')
        # Tokyo Toshokan puts its magnet in escaped HTML inside description,
        # while link points to a torrent file. Never download that file.
        if not _hash(magnet):
            description = html.unescape(values.get('description') or '')
            found = re.search(r'''href\s*=\s*["'](magnet:\?[^"']+)["']''', description, re.I)
            magnet = html.unescape(found.group(1)) if found else magnet
        row = _row(site, name, values.get('infoHash') or values.get('info_hash') or magnet,
                   legacy._size(values.get('size')), values.get('seeders'))
        if row:
            rows.append(row)
        if len(rows) >= limit:
            break
    return rows


class NekoBT(Adapter):
    name = 'nekobt'

    def path(self, request):
        # Bounded documented text endpoint; strict local identity matching follows.
        return '/api/v1/torrents/search?query=%s&limit=40' % quote_plus(_asked_for(request))

    def parse(self, text, request):
        data = _json(text)
        if not isinstance(data, dict) or data.get('error') or not isinstance(data.get('data'), dict):
            raise ValueError('Unexpected torrents')
        items = data['data'].get('results')
        if not isinstance(items, list):
            raise ValueError('Unexpected torrents')
        return [r for r in (_row(self.name, i.get('title'), i.get('infohash') or i.get('magnet'),
                                i.get('filesize'), i.get('seeders')) for i in items[:MAX_ROWS] if isinstance(i, dict)) if r]


class TsukiHime(Adapter):
    name = 'tsukihime'

    def path(self, request):
        return '/v1/search/torrents?q=%s&limit=100' % quote_plus(_asked_for(request))

    def parse(self, text, request):
        data = _json(text)
        if not isinstance(data, dict) or data.get('error') or not isinstance(data.get('results'), list):
            raise ValueError('Unexpected torrents')
        return [r for r in (_row(self.name, i.get('name'), i.get('btih'), i.get('totalsize'))
                            for i in data['results'][:MAX_ROWS] if isinstance(i, dict) and not i.get('is_adult')) if r]


class SubsPlease(Adapter):
    name = 'subsplease'

    def path(self, request):
        return '/api/?f=search&tz=UTC&s=' + quote_plus(_asked_for(request))

    def parse(self, text, request):
        data = _json(text)
        if data == []:
            return []
        if not isinstance(data, dict):
            raise ValueError('Unexpected releases')
        rows = []
        for item in list(data.values())[:MAX_SHOW]:
            if not isinstance(item, dict):
                continue
            show, episode = item.get('show'), str(item.get('episode') or '')
            if not show or not re.fullmatch(r'\d{1,4}(?:v\d)?', episode):
                continue
            for download in (item.get('downloads') or [])[:8]:
                if not isinstance(download, dict):
                    continue
                resolution = str(download.get('res') or '')
                if resolution not in ('480', '720', '1080', '2160'):
                    continue
                row = _row(self.name, '[SubsPlease] %s - %s (%sp)' % (show, episode, resolution), download.get('magnet'))
                if row:
                    rows.append(row)
        return _first_wanted(rows, request)


class TokyoTosho(Adapter):
    name = 'tokyotosho'

    def path(self, request):
        # Search-capable RSS route documented at the reviewed Round 2 a4k pin.
        return '/rss.php?' + urlencode({'terms': _asked_for(request), 'filter': '1,11', 'entries': 150})

    def parse(self, text, request):
        return _feed_rows(self.name, text)


def adapters(config=None):
    config = config or {}
    return (AnimeTosho(), MediaFusion(config.get('mediafusion', '')),
            TheRarbg(), TorrentFunk(),
            MagnetDL(), ShowRSS(), NekoBT(), TsukiHime(), SubsPlease(), TokyoTosho())


def _identity(request):
    import provider_fallback
    exp = provider_fallback.expected(request)
    supplied = request.get('expected') or {}
    if supplied.get('kind') == 'anime' and int(supplied.get('season') or 1) > 1 and not supplied.get('absolute'):
        # No guess that TMDb S2E3 is absolute episode 3.
        raise contract.Outcome(contract.UNSUPPORTED)
    return exp


def _verify(rows, request, availability=None, context=None):
    import provider_fallback
    import independent_search
    import source_match
    exp, out, seen = _identity(request), [], set()
    for row in rows[:MAX_ROWS]:
        digest = row['torrent_hash']
        if digest in seen or not source_match.check(row['name'], exp, result=row)[0]:
            continue
        seen.add(digest)
        item = provider_fallback.normalize(row, independent_search.PROVIDER)
        wanted = str(request.get('quality') or (request.get('profile') or {}).get('quality') or '').lower()
        wanted = provider_fallback.QUALITY.get(wanted)
        if not item or item['name'] in (request.get('excluded_names') or []):
            continue
        if (request.get('profile') or {}).get('strict_quality') and wanted and item['quality'] != wanted:
            continue
        item['available'] = item['seeders_known'] and item['seeders'] > 0
        if not item['available'] and availability:
            # The beta owns debrid/peer validation. Only an explicit verified
            # result may admit a seedless hash to its main playable candidates.
            if context:
                context.check()
            proof = availability(dict(item), request, deadline=context.deadline if context else None,
                                 cancel=context.cancel if context else (lambda: False))
            if context:
                context.check()
            if isinstance(proof, dict) and proof.get('verified') is True and proof.get('torrent_hash') == digest and proof.get('kind') in ('cached', 'peers'):
                if proof['kind'] == 'peers' and not _number(proof.get('seeders')):
                    out.append(item)
                    continue
                item['available'] = True
                item['availability'] = 'verified-by-host'
                if proof['kind'] == 'cached':
                    item['cached'] = True
                else:
                    item.update(seeders=int(_number(proof['seeders'])), seeders_known=True)
        out.append(item)
    return out


def search(request, fetch, profile='', config=None, enabled=(), cancel=lambda: False,
           timeout=12, clock=time.monotonic, availability=None):
    """Main-search integration seam: typed per-site outcomes and discovery results.

New pack entries are opt-in. 'ready' only contains peer-advertised or host-verified
results; peer-unknown rows remain in 'discovered'. The caller still resolves and
verifies playback. DMM's access-protection code is deliberately not ported.
"""
    import torrent_gate
    import stream_providers
    import source_health
    import provider_recovery
    deadline = clock() + max(0, min(30, float(timeout)))
    report = {}
    import provider_fallback
    if not provider_fallback.eligible(request):
        return {'status': contract.UNSUPPORTED, 'discovered': [], 'ready': [], 'sites': report}
    if cancel():
        return {'status': contract.CANCELED, 'discovered': [], 'ready': [], 'sites': report}
    health = source_health.Health(os_path(profile, source_health.NAME))
    journal = provider_recovery.default(profile)
    disabled = stream_providers.off_keys(profile)
    selected = [a for a in adapters(config) if a.name in enabled and a.name not in disabled
                and a.applies(request) and health.state(a.name) != 'cooldown']
    if 'dmm' in enabled:
        report['dmm'] = contract.UNSUPPORTED
    found = []
    with torrent_gate.search(fetch) as gate:
        if not gate.ok():
            return {'status': contract.OFFLINE, 'discovered': [], 'ready': [], 'sites': report}
        pool = ThreadPoolExecutor(max_workers=6)
        pending = {}
        def one(adapter):
            context = Context(adapter.name, gate.guard(fetch), request, deadline, cancel, clock)
            context.profile = profile
            context.check()
            rows = _verify(adapter.search(context), request, availability, context)
            context.check()
            return rows
        try:
            pending = {pool.submit(one, adapter): adapter.name for adapter in selected}
            while pending and clock() < deadline and not cancel() and gate.ok():
                done, _ = wait(tuple(pending), timeout=min(.1, max(.001, deadline - clock())), return_when=FIRST_COMPLETED)
                for job in done:
                    key = pending.pop(job)
                    try:
                        rows = job.result()
                        report[key] = contract.OK if rows else contract.EMPTY
                        found.extend(rows)
                        upstreams.Registry(profile).observe(key, [key])
                        health.record(key, report[key])
                    except Exception as error:
                        if cancel() or clock() >= deadline:
                            report[key] = contract.CANCELED if cancel() else contract.TIMEOUT
                            continue
                        report[key] = contract.classify(error)
                        health.record(key, report[key], source_health.retry_after(error))
            for job, key in pending.items():
                job.cancel()
                report[key] = contract.CANCELED if cancel() else contract.TIMEOUT
        finally:
            pool.shutdown(wait=False)
        lost_gate = not gate.ok()       # capture before this owned session closes
    if cancel():
        return {'status': contract.CANCELED, 'discovered': [], 'ready': [], 'sites': report}
    if lost_gate:
        return {'status': contract.OFFLINE, 'discovered': [], 'ready': [], 'sites': report}
    merged = {}
    for row in found:
        key = row['torrent_hash']
        if key not in merged:
            merged[key] = dict(row, sites=[row['site']])
        else:
            merged[key]['sites'] = sorted(set(merged[key]['sites'] + [row['site']]))
            if (row['available'], row['seeders']) > (merged[key]['available'], merged[key]['seeders']):
                merged[key].update(row, sites=merged[key]['sites'])
    ready = [r for r in merged.values() if r['available']]
    for key in report:
        journal.outcome(key, report[key])
    failed = next((kind for kind in (contract.REFUSED, contract.ACCOUNT_REQUIRED, contract.UNSUPPORTED, contract.TIMEOUT, contract.OFFLINE) if kind in report.values()), contract.EMPTY)
    return {'status': contract.OK if merged else failed, 'discovered': list(merged.values()),
            'ready': ready, 'sites': report}


def os_path(profile, name):
    import os
    return os.path.join(str(profile), 'addon_data/service.kodi.ios.bootstrap', name) if profile else ''


class MainAdapter:
    """Existing main-search adapter contract, including its manual Settings check."""
    pack14 = True

    def __init__(self, adapter, profile='', availability=None):
        self.adapter, self.name, self.profile = adapter, adapter.name, profile
        self.host = upstreams.PACK[self.name][1][0]
        self.availability = availability

    def applies(self, request):
        return self.adapter.applies(request)

    def run(self, request, fetch, deadline, clock, cancel=None):
        context = Context(self.name, fetch, request, deadline, cancel or (lambda: False), clock)
        context.profile = self.profile
        rows = _verify(self.adapter.search(context), request, self.availability, context)
        context.check()
        return [row for row in rows if row['available']]


def configure_catalog(profile='', config=None, availability=None):
    """Explicit registration for Round 2; importing never activates providers."""
    from provider_round2 import register
    return register(profile, config, availability)

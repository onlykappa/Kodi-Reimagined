"""Bounded reader/search/coverage checks. Python 3.8; no accounts or playback.

All traffic uses the caller's fetch. The budget includes requests made inside
an adapter, and pauses are inside the deadline. Recent-list support is explicit:
a site's homepage is never guessed to be a feed its search parser can read.
"""
import json
import re
import threading
import time
from urllib.parse import quote, quote_plus, urljoin, urlsplit

import check_verdict as verdicts
import source_contract as contract

MAX_REQUESTS, PAUSE, SECONDS = 4, 2.0, 20.0
RESULTS = verdicts.CHECK_RESULTS


class Limit(Exception):
    """A check exhausted its own budget; not evidence of a broken site."""


class SelfUnavailable(Exception):
    """A real latest row lacks the public id needed by an id-only search API."""


class Answer(str):
    def __new__(cls, text, url):
        value = str.__new__(cls, text)
        value.final_url = url
        return value


class Budget:
    def __init__(self, fetch, clock, cancel, proof, sleep=None, site='', profile=''):
        self.fetch, self.clock, self.cancel, self.proof = fetch, clock, cancel, proof
        self.sleep = sleep or time.sleep
        self.began = clock()
        self.deadline = self.began + SECONDS
        self.last = None
        self.lock = threading.Lock()
        self.cache = {}
        self.site, self.profile = site, profile
        self.last_origin = None
        self.verified = []

    def guard(self):
        import torrent_gate
        if self.cancel():
            raise contract.Outcome(contract.CANCELED)
        permission = getattr(self, 'permission', torrent_gate.may_ask_site)
        if not permission():
            raise contract.Outcome(contract.CANCELED)  # a lost gate must not overwrite a good saved result
        if self.clock() >= self.deadline:
            self.proof['budget_limited'] = True
            raise Limit('time')

    def get(self, url, seconds=None):
        import provider_addresses
        import provider_upstreams
        known = provider_upstreams.inventory().get(self.site, {}).get('origins', ())
        choices = provider_addresses.origins(self.site, self.profile, known) if self.profile else known
        asked = url
        part = urlsplit(url)
        if choices and 'https://' + part.netloc in known and choices[0] not in known:
            url = choices[0] + (part.path or '/') + ('?' + part.query if part.query else '')
        for _ in range(MAX_REQUESTS):
            try:
                answer = self._once(url, seconds)
                self.cache[asked] = answer
                return answer
            except Exception as error:
                if getattr(error, 'code', 0) not in (301, 302, 303, 307, 308):
                    raise
                # the headers arrive as a plain dict: a server that writes "location" was asked the old address until the limit (LimeTorrents)
                target = urljoin(url, next((v for k, v in dict(error.headers or {}).items() if k.lower() == 'location'), ''))
                dest = urlsplit(target)
                origin = 'https://' + (dest.hostname or '')
                if (dest.scheme != 'https' or dest.username or dest.password or dest.port not in (None, 443)
                        or dest.fragment or not provider_addresses.valid(self.site, origin)):
                    raise ValueError('Unverified redirect destination')
                self.proof['moved'] = True
                self.proof.setdefault('redirects', []).append({'from': 'https://' + part.netloc, 'to': origin})
                url, part = target, dest
        raise Limit('redirects')

    def _once(self, url, seconds=None):
        # The 1337x reader may use workers. Serialize its actual fetch calls too.
        with self.lock:
            self.guard()
            if self.proof['requests'] >= MAX_REQUESTS:
                self.proof['budget_limited'] = True
                raise Limit('requests')
            while self.last is not None and self.clock() - self.last < PAUSE:
                self.guard()
                self.sleep(min(.1, PAUSE - (self.clock() - self.last)))
            self.guard()
            left = self.deadline - self.clock()
            timeout = min(7.0, left, seconds if seconds is not None else 7.0)
            if timeout <= 0:
                raise Limit('time')
            self.last = self.clock()
            self.proof['requests'] += 1
            try:
                text = self.fetch(url, timeout)
            except Exception as error:
                self.last = self.clock()
                code = getattr(error, 'code', 0)
                if isinstance(code, int) and code:
                    self.proof['http'] = code
                    self.proof['reach'] = 'answered'
                raise
            self.guard()
            self.last = self.clock()
            if not isinstance(text, str) or len(text.encode('utf-8')) > 2 * 1024 * 1024:
                raise ValueError('Unexpected answer')
            self.proof.update(http=200, reach='answered')
            # fetch's existing text-only contract does not expose a success status.
            self.proof['http_source'] = 'text-fetch-success'
            if verdicts.bot_page(text):
                raise contract.Outcome(contract.REFUSED)
            self.cache[url] = text
            final = getattr(text, 'final_url', '')
            self.last_origin = {'origin': 'https://' + urlsplit(final).netloc,
                                'from': 'https://' + urlsplit(url).netloc} if final else None
            if self.last_origin:
                for moved in self.proof.get('redirects', []):
                    if moved['to'] == self.last_origin['origin']:
                        self.last_origin['from'] = moved['from']
            return text

    def confirm(self):
        if self.last_origin and self.last_origin not in self.verified:
            self.verified.append(dict(self.last_origin))

    def cached(self, url, seconds=None):
        self.guard()
        return self.cache[url] if url in self.cache else self.get(url, seconds)


def unread(site, budget):
    """Say what came back when a list page could not be read: UIndex sent an empty-looking page once (2026-12-28 11:09) and nothing was kept of it.
    Only a page whose address carries no search words is named: its size and its own heading."""
    for url, text in reversed(list(budget.cache.items())):
        if urlsplit(url).query:
            continue
        heading = re.search(r'<title[^>]*>(.*?)</title>', text[:20000], re.S | re.I)
        try:
            import xbmc
            xbmc.log('Kodi provider check: site=%s unread page bytes=%d heading=%s' % (site, len(text), ' '.join(heading.group(1).split())[:80] if heading else '-'), xbmc.LOGINFO)
        except Exception:
            pass
        return


def rows_with_hash(rows):
    """Reader proof needs a real name/hash, never a peer count or cache service."""
    return [row for row in rows if isinstance(row, dict) and isinstance(row.get('name'), str)
            and row['name'].strip() and isinstance(row.get('torrent_hash'), str)
            and re.fullmatch(r'[0-9a-fA-F]{40}', row['torrent_hash'])
            and set(str(row['torrent_hash']).lower()) != {'0'}]


def honest_empty(key, text):
    """Only a recognizable search shell with no result rows; not any empty HTML."""
    if not isinstance(text, str) or verdicts.bot_page(text):
        return False
    low = text.lower()
    if any(word in low for word in ('domain registration has', 'domain has expired', 'domain is for sale')):
        return False
    if key == 'kick4ss':
        shell = ('/usearch/' in low and '<form' in low and 'results page' in low)
        return shell and 'cellmainlink' not in low and not re.search(r'urn(?::|%3a)btih', low)
    return bool(re.search(r'\b(?:no results found|no torrents found|nothing found)\b', low)
                and '<form' in low and ('search' in low) and key in low)


def _client(adapter):
    return adapter.client() if getattr(adapter, 'pack14', False) else adapter


def recent(adapter, budget, request):
    """-> (rows, self-search callback, support note), or None for title fallback."""
    key, client = adapter.name, _client(adapter)
    host = getattr(adapter, 'host', '').rstrip('/')
    if hasattr(adapter, 'check_recent'):
        return adapter.check_recent(budget.get, request)
    if key == 'apibay':
        return adapter.parse(budget.get(host + '/precompiled/data_top100_recent.json'), request), None, 'Public recent JSON'
    if key == 'yts':
        data = json.loads(budget.get(host + '/api/v2/list_movies.json?sort_by=date_added&limit=20'))
        rows = adapter.parse(json.dumps(data), request)
        movies = (data.get('data') or {}).get('movies') or []
        details = {str(t.get('hash') or '').lower(): movie for movie in movies for t in movie.get('torrents', [])}
        def retrieve(row):
            movie = details.get(row['torrent_hash'].lower()) or {}
            own = dict(request, title=movie.get('title') or row['name'], imdb=movie.get('imdb_code') or '')
            own['expected'] = dict(own.get('expected') or {}, titles=[own['title']], year=movie.get('year'))
            return search(adapter, own, budget)
        return rows, retrieve, 'Public newest-movies JSON; self lookup uses the listed IMDb id'
    if key == 'eztv':
        data = json.loads(budget.get(host + '/api/get-torrents?limit=40'))
        if not isinstance(data, dict) or not isinstance(data.get('torrents'), list):
            raise ValueError('Unexpected recent episodes')
        rows, items = [], {}
        for item in data['torrents'][:40]:
            own = dict(request, season=item.get('season'), episode=item.get('episode'))
            parsed = adapter.parse(json.dumps({'torrents': [item]}), own)
            for row in parsed:
                rows.append(row)
                imdb = str(item.get('imdb_id') or '')
                if re.fullmatch(r'\d{5,9}', imdb):
                    items[row['torrent_hash']] = dict(own, imdb='tt' + imdb)
        rows.sort(key=lambda row: row['torrent_hash'] not in items)
        def retrieve(row):
            if row['torrent_hash'] not in items:
                raise SelfUnavailable('Recent episodes have no public IMDb lookup id; self search is untested.')
            return search(adapter, items[row['torrent_hash']], budget)
        return rows, retrieve, 'Public newest-episodes JSON'
    if key == 'subsplease':
        import provider_pack14
        data = json.loads(budget.get(host + '/api/?f=latest&tz=UTC'))
        rows = client.parse(json.dumps(data), request)
        details = {}
        for item in data.values() if isinstance(data, dict) else []:
            if isinstance(item, dict):
                for download in item.get('downloads') or []:
                    details[provider_pack14._hash(download.get('magnet'))] = item.get('show')
        def retrieve(row):
            own = dict(request, show_title=details.get(row['torrent_hash']) or row['name'])
            return search(adapter, own, budget)
        return rows, retrieve, 'Public latest-release JSON; self lookup uses the listed show name'
    if key == 'therarbg':
        return client.parse(budget.get(host + '/get-posts/format:json/'), request), None, 'Public recent-posts JSON'
    if key == 'animetosho':
        import provider_pack14
        return provider_pack14._feed_rows(key, budget.get(host + '/rss2')), None, 'Public latest RSS'
    if key == 'tokyotosho':
        text = budget.get(host + '/rss.php?filter=1%2C11&entries=150')
        return client.parse(text, request), None, 'Public latest RSS'
    if key == 'nyaa':
        return adapter.parse(budget.get(host + '/?page=rss'), request), None, 'Public latest RSS'
    if key == 'torrentdownload':
        return adapter.parse_recent(budget.get(host + '/feed_latest')), None, 'Official latest RSS; recent coverage only'
    if key == 'kick4ss':
        return adapter.parse(budget.get(host + '/new/'), request), None, 'Published newest-list link'
    if key == 'showrss':
        import provider_pack14
        page = budget.get(host + '/browse')
        # The site's own newest-show links, not a fabricated show id or account feed.
        ids = re.findall(r'''href=["'](?:https://showrss.info)?/browse/(\d+)["']''', page)
        if not ids:
            raise ValueError('Newest show list could not be read')
        url = host + '/show/' + ids[0] + '.rss'
        read = lambda text: provider_pack14._feed_rows('showrss', text, prefer_raw=True, limit=provider_pack14.MAX_SHOW)
        rows = read(budget.get(url))
        # showRSS searches by show selection. A fresh read tests retrieval, not a
        # nonexistent global/full-history text-search API. Name/hash must agree.
        return rows, lambda row: read(budget.get(url)), 'Show lookup and recent feed; no full-history text search'
    return None


def _self_request(row, original):
    name = row['name']
    request = dict(original)
    exp = dict(request.get('expected') or {})
    # Use the site's own complete release name, without appending a different
    # known title, year or episode to it. Never invent ids for an id-only API.
    request.update(title=name, show_title=name, aliases=[], year=None)
    exp.update(titles=[name], year=None, show_year=None)
    request['expected'] = exp
    return request


def self_search(adapter, row, request, budget):
    key = adapter.name
    if key == 'nyaa':
        return adapter.parse(budget.get(adapter.host + '/?page=rss&q=' + quote_plus(row['name'])), request)
    if key == 'kick4ss':
        text = budget.get(adapter.host + '/usearch/' + quote(row['name'], safe='') + '/')
        if honest_empty(key, text):
            return []
        return adapter.parse(text, request)
    if key == 'torrentdownload':
        return adapter.parse(budget.get(adapter.host + '/search?q=' + quote_plus(row['name'])), request)
    return search(adapter, _self_request(row, request), budget)


def search(adapter, request, budget, coverage=False):
    """Read raw candidates, not the playback adapter's availability filter."""
    import independent_search
    if adapter.name == '1337x':
        reading = {}
        outcome, rows = independent_search.search(request, fetch=budget.get,
                    timeout=max(.001, budget.deadline - budget.clock()), cancel=budget.cancel, seen=reading)
        if not rows and outcome not in (contract.OK, contract.EMPTY):
            if budget.proof.get('budget_limited'):
                raise Limit('worker budget')
            raise contract.Outcome(outcome)
        return rows
    client = _client(adapter)
    if getattr(adapter, 'pack14', False):
        import provider_pack14
        context = provider_pack14.Context(adapter.name, budget.cached if coverage else budget.get,
                    request, budget.deadline, cancel=budget.cancel, clock=budget.clock)
        return client.search(context)
    if getattr(adapter, 'public_lists', False):
        return adapter.collect(budget.cached if coverage else budget.get, request)
    urls = adapter.plan(request)
    rows = []
    for url in urls[:2]:
        budget.guard()
        text = budget.get(url)
        try:
            rows.extend(adapter.parse(text, request))
        except ValueError:
            if not honest_empty(adapter.name, text):
                raise
    return rows


def _reading(record, rows, budget):
    proof = record['evidence']
    proof['mark'] = True
    proof['entries'] += len(rows)
    if rows_with_hash(rows):
        proof['reader'] = 'working'
        budget.confirm()


def _result(record, label, state, verdict='', reason=''):
    record.update(result=label, state=state, verdict=verdict, reason=reason)


def _check(adapter, fetch, now=None, clock=time.monotonic, cancel=None, seen=None,
          titles=None, pick=None, sleep=None):
    import stream_providers as providers
    import independent_search
    import provider_fallback
    import own_pipeline
    import torrent_gate
    now = time.time() if now is None else now
    cancel = cancel or (lambda: False)
    proof = {'http': 0, 'moved': False, 'mark': False, 'entries': 0, 'matched': 0,
             'seeded': 0, 'seconds': 0.0, 'tried': 0, 'requests': 0,
             'reach': 'not-tested', 'reader': 'not-tested', 'search': 'not-tested',
             'coverage': 'not-tested', 'stage': 'reach'}
    record = {'at': int(now), 'state': 'failed', 'found': 0, 'first': 0.0, 'sample': '',
              'reason': '', 'http': 0, 'tried': 0, 'verdict': '', 'evidence': proof,
              'origin_sites': [], 'result_limit': 40, 'limited': False,
              'count_kind': 'unique-matching-results', 'check_version': 2,
              'result': 'No answer', 'completed': False, 'certainty': 'GUESS', 'kind': '', 'wait_until': 0}
    import own_providers
    budget = Budget(fetch, clock, cancel, proof, sleep, adapter.name, own_providers.profile_dir())
    label, request = providers.sample_for(adapter)
    if request is None:
        record['reason'] = 'Nothing to try it with.'
        return record
    record.update(sample=label, test_title=dict(providers.SAMPLES)[label]['title'])
    if not torrent_gate.may_ask_site():
        record.update(result='Needs setup', reason='Nothing has been sent.')
        return record
    if adapter.name == 'mediafusion' and not getattr(_client(adapter), 'configuration', ''):
        record.update(result='Needs setup', kind=contract.ACCOUNT_REQUIRED,
                      reason='Add your own account-free MediaFusion configuration first.', certainty='PROVEN')
        return record
    stage, recent_rows, kept, named = 'reader', [], [], []
    unfound = unreadable = False
    try:
        budget.guard()
        proof['stage'] = stage
        # The newest list is one way to prove a site. When it cannot be read, the known titles below still can (Kick4ss gave Play 40 rows).
        try:
            newest = recent(adapter, budget, request)
            if newest is not None:
                recent_rows, retrieve, note = newest
                recent_rows = rows_with_hash(recent_rows)
                record['recent_supported'] = True
                record['recent_note'] = note
                proof['recent_entries'] = len(recent_rows)
                _reading(record, recent_rows, budget)
                if recent_rows:
                    stage = proof['stage'] = 'search'
                    target = recent_rows[0]
                    try:
                        self_rows = (retrieve(target) if retrieve else self_search(adapter, target, request, budget))
                    except SelfUnavailable as error:
                        proof['search'] = 'not-supported'
                        record['recent_note'] += ' ' + str(error)
                        self_rows = None
                    if self_rows is not None:
                        if rows_with_hash(self_rows):
                            budget.confirm()
                        hashes = {row['torrent_hash'].lower() for row in rows_with_hash(self_rows)}
                        proof['self_found'] = target['torrent_hash'].lower() in hashes
                        proof['search'] = 'working' if proof['self_found'] else 'no-self-match'
                        if proof['self_found'] and getattr(adapter, 'public_lists', False):
                            proof['search'] = 'local-list-match'
                        if not proof['self_found']:
                            unfound = True      # not yet a verdict: Pirate Bay never finds its newest item by name and finds every known film
            else:
                record.update(recent_supported=False,
                              recent_note='No verified newest-list reader is configured; using known titles.')
        except SelfUnavailable:
            raise
        except ValueError as error:
            if 'redirect' in str(error):
                raise                # a redirect nobody verified is not an unread list
            unread(adapter.name, budget)
            unreadable = True
            record.update(recent_supported=False, recent_note='The newest list could not be read; using known titles.')
            recent_rows = []
        stage = proof['stage'] = 'coverage'
        for values in (pick or providers.titles_for(label)):
            if record['tried'] >= providers.TRIES:
                break
            budget.guard()
            if proof['requests'] >= MAX_REQUESTS and not getattr(adapter, 'public_lists', False):
                raise Limit('requests')      # a list reader matches the films in the lists it has already read: no further request
            request = own_pipeline.request_from_params(dict(values))
            if not (request and adapter.applies(request)):
                continue
            record['tried'] += 1
            record['test_title'] = values['title']
            rows = search(adapter, request, budget, coverage=True)
            _reading(record, rows, budget)
            # Matching is a local identity check. Zero/unknown peers are reader
            # success, not evidence that the site is broken. No debrid request.
            matches = provider_fallback.verified([dict(row, seeders=max(1, int(row.get('seeders') or 0)))
                                                  for row in rows_with_hash(rows)], request, independent_search.PROVIDER)
            kept = provider_fallback.verified(rows, request, independent_search.PROVIDER)
            taken = {str(row.get('torrent_hash') or '').lower() for row in kept} - {''}
            named = [row for row in rows if str(row.get('torrent_hash') or '').lower() in taken]      # the same release from a second site counts once, but both sites are named
            proof['matched'] += len(matches)
            proof['seeded'] += len(kept)
            if titles is not None:
                titles.append((values.get('tmdb'), label, len(kept)))
            if matches:
                proof['coverage'] = 'matched'
                proof['search'] = 'working'
                record['found'] = len(kept)
                if seen is not None:
                    seen.extend(kept)
                counted = all(row.get('seeders_known', True) for row in rows_with_hash(rows))
                _result(record, 'Working', 'working', '' if kept else verdicts.NO_SEEDERS if counted else verdicts.UNCOUNTED,
                        '' if kept else 'The reader and search work; these results have no reported seeders.')
                record.update(completed=True, certainty='PROVEN')
                break
        else:
            proof['coverage'] = 'no-test-title'
        if record['state'] != 'working':
            _result(record, 'Works but had no test title', 'unmatched',      # answered, but no row for a title: not counted as working
                    verdicts.NO_MATCH if proof['entries'] else verdicts.EMPTY,
                    'The site answered; no known test title matched. Coverage is not a reader failure.')
            record.update(completed=True, certainty='PROVEN' if proof['reader'] == 'working' else 'GUESS')
    except Limit:
        proof['budget_limited'] = True
        if record['tried']:
            proof['coverage'] = 'partial-no-match'
        record['kind'] = 'time-limit' if clock() >= budget.deadline else 'request-limit'
        if proof['reader'] == 'working':
            _result(record, 'Works but had no test title', 'unmatched', verdicts.NO_MATCH,
                    'The reader works. The request/time limit left part of the check untested.')
            record['certainty'] = 'PROVEN'
        else:
            record['reason'] = 'The check reached its request/time limit; no site failure was established.'
    except Exception as error:
        kind = contract.classify(error)
        record['kind'] = kind
        code = getattr(error, 'code', 0)
        code = code if isinstance(code, int) else 0
        if kind == contract.CANCELED:
            record['reason'] = 'Stopped. The previous saved result is kept.'
            return record
        if kind == contract.ACCOUNT_REQUIRED:
            _result(record, 'Needs setup', 'failed', '', 'This provider needs its own setup.')
        elif code in verdicts.REFUSAL_CODES or kind == contract.REFUSED:
            _result(record, 'Refuses us', 'blocked', verdicts.REFUSES,
                    'The site refused this request. No browser check was bypassed.')
        elif stage == 'coverage' and proof['mark']:
            proof['coverage'] = 'request-failed'
            _result(record, 'Works but had no test title', 'unmatched', verdicts.NO_MATCH,
                    'The site answered earlier; the coverage test could not finish. This does not establish a reader failure.')
        elif code >= 500 or kind in (contract.TIMEOUT, contract.OFFLINE):
            _result(record, 'No answer', 'failed', verdicts.NO_ANSWER,
                    'No answer. Comparison with two recently working providers is needed.')
            record['alone'] = True
        else:
            _result(record, 'Site changed', 'failed', verdicts.CHANGED,
                    'The endpoint or its response could not be read in the expected form.')
        record['certainty'] = 'PROVEN' if code or proof['reach'] == 'answered' else 'GUESS'
        try:
            import source_health
            wait = source_health.retry_after(error)
            if wait:
                record['wait_until'] = int(now + wait)
        except (ImportError, KeyError, AttributeError, TypeError, ValueError):
            pass
        record['completed'] = True
    finally:
        # Only when the films were really asked and answered: a refusal, a wait or no answer keeps its own verdict (it was overwritten by this one).
        if unfound and proof['coverage'] != 'matched' and record['tried'] and record.get('kind') in ('', 'request-limit'):
            _result(record, 'Search broken', 'broken', verdicts.NO_MATCH,
                    'The newest list was read, but its own item was not found by the bounded search.')
            record.update(completed=True, certainty='GUESS')
        if unreadable and not proof['entries'] and record['state'] == 'unmatched':      # nothing was ever read there
            _result(record, 'Site changed', 'failed', verdicts.CHANGED, 'The endpoint or its response could not be read in the expected form.')
        proof.update(seconds=round(max(0, clock() - budget.began), 1), tried=record['tried'], stage=stage)
        record['http'] = proof['http']
        record['verified_origins'] = budget.verified
        if record['state'] == 'working':
            record['first'] = proof['seconds']
        record['limited'] = max(len(recent_rows), record['found']) >= record['result_limit']
        import source_provenance
        record['origin_sites'] = source_provenance.names([name for row in kept + named for name in row.get('origin_sites') or []])
    return record


def check(adapter, fetch, **kwargs):
    """Keep the existing confirmed-VPN Session, including late-worker refusal."""
    import independent_search
    import provider_addresses
    import torrent_gate
    transport = fetch
    if fetch is independent_search.default_fetch:
        def transport(url, timeout):
            final, text = provider_addresses.public_fetch(url, timeout, follow_redirects=False)
            return Answer(text, final)
    with torrent_gate.search(fetch) as gate:
        return _check(adapter, gate.guard(transport), **kwargs)

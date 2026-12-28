"""Current address of each sports site (Kodi-free; `fetch` is injected). The sites change the END of their address now and then (streamseast.ws -> .dad, totalsporteks.st ->
totalsportekl.is); the original add-on kept a remote "updater" for that, which is not imported. This module finds the live address ourselves:

    owner's address, code address, an address a redirect gave, then the same brand on other endings (TLDS), at most MAX_TRY per site per run, tried in parallel with a
    short timeout; the first one whose PAGE CONTENT shows the site's markers wins (a 200 is not enough: parked pages answer 200).

The answer is cached for a day, failures are remembered for a few hours (never retried inside a run), every change of address is recorded (old, new, date) so it can be
written into docs/SCRAPERS.md, and `export_domains_json()` gives the {ExtractorClass: [domains]} map migration/own-extractors/ownextractors/extractor.py reads from
domains.json. A web search for a brand that moved to an address we cannot guess is not done here (the app has no search engine); `discover` is the hook for it
(brand -> candidate domains), and a person or an agent run adds what it finds to SITES[...]['known'] after checking the page.
Only public https addresses are ever contacted (the injected fetch checks every redirect)."""
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

DAY = 24 * 3600
FAIL_TTL = 6 * 3600
MAX_TRY = 8            # candidates contacted per site per run, the known ones first
TIMEOUT = 8            # seconds a candidate may take (a few sites need 5 s or more)
TLDS = ('st', 'ws', 'to', 'tv', 'net', 'com', 'su', 'li', 'me', 'pk', 'vg', 'gs', 'top', 'live', 'is', 'cc', 'io', 'app', 'sc', 'org', 'xyz')
PARKED = re.compile(r'^(?:ww\d+|www\d*)\.[^.]+\.[^.]+$|\bparked\b|domain (?:is )?for sale|sedoparking|hugedomains', re.I)


def has(*words):
    return lambda text: all(w.lower() in text.lower() for w in words) and len(text) > 2000


SITES = {
    # name: known addresses (owner's first, then the code's), brands for the same-brand-other-ending search, content check, extractor class names that read these
    'streamseast': {'known': ['streamseast.fans', 'streamseast.ws', 'streamseast.dad', 'streamseast.fit'], 'brands': ['streamseast'], 'check': lambda t: 'class="gm' in t and 'data-ts="' in t, 'classes': ['StreamsEast']},
    'streameast_org': {'known': ['stream-east.org'], 'brands': ['stream-east'], 'check': has('event-card', '/event/'), 'classes': []},
    'streameast_cool': {'known': ['streameast.cool', 'thestreameast.top'], 'brands': ['streameast'], 'check': has('f1-podium--item'), 'classes': ['IStreamEast']},
    'streameast_vg': {'known': ['streameast.vg', 'www.streameast.vg'], 'brands': ['streameast'], 'check': lambda t: '"t":"' in t and len(t) > 5000, 'classes': ['StreamEastVG']},
    'reedstreams': {'known': ['reedstreams.pk', 'reedstreams.to'], 'brands': ['reedstreams'], 'check': has('reedstreams'), 'classes': ['ReedStreams']},
    'ondemand': {'known': ['ondemand.st', 'damitv.st'], 'brands': ['ondemand', 'damitv'], 'check': has('ondemand'), 'classes': ['OnDemand']},
    'onhockey': {'known': ['onhockey.tv'], 'brands': ['onhockey'], 'check': lambda t: 'onhockey' in t.lower() and len(t) > 3000, 'classes': ['OnHockey']},
    'rockylive': {'known': ['rockyvideo.st', 'rockylive.st'], 'brands': ['rockyvideo', 'rockylive'], 'check': has('data-fav-start=', '/watch/'), 'classes': ['EmbedHD']},
    'cdnsport': {'known': ['cdnsport.ru'], 'brands': ['cdnsport'], 'check': lambda t: 'cdnsport' in t.lower() and len(t) > 3000, 'classes': ['LiveFeeds']},
    'topsurge': {'known': ['topsurge.st'], 'brands': ['topsurge'], 'check': lambda t: len(t) > 3000 and 'match' in t.lower(), 'classes': []},
    'fawanews': {'known': ['fawanews.sc'], 'brands': ['fawanews'], 'check': has('user-item'), 'classes': ['FawaNews']},
    'totalsportek': {'known': ['totalsportekl.is', 'totalsporteks.st', 'total-sportek.st', 'totalsporteke.st'], 'brands': ['totalsportek'], 'check': has('sportek'), 'classes': ['TotalSportek']},
    'roxiestreams': {'known': ['roxiestreams.info', 'roxiestreams.su', 'roxiestreams.cc'], 'brands': ['roxiestreams'], 'check': has('roxie'), 'classes': [], 'status_page': 'https://roxiestreams.cc/'},
    'buffstreams': {'known': ['mybuffstreams.plus'], 'brands': ['mybuffstreams', 'buffstreams'], 'check': has('buffstreams'), 'classes': []},
    'kingdome': {'known': ['kingdome.li', 'www.kingdome.li'], 'brands': ['kingdome'], 'check': lambda t: t.lstrip().startswith('[') and '"matches"' in t or ('kingdome' in t.lower() and len(t) > 3000), 'classes': ['Kingdome']},
    'livetv': {'known': ['livetv.sx'], 'brands': ['livetv'], 'check': has('livetv'), 'classes': ['LiveTV']},
    'sportsbite': {'known': ['sportsbite.org'], 'brands': ['sportsbite'], 'check': has('sportsbite'), 'classes': []},
    'daddylive': {'known': ['thedaddy.li'], 'brands': ['thedaddy'], 'check': has('daddy'), 'classes': []},
    'ntvstream': {'known': ['ntv.cx'], 'brands': ['ntv'], 'check': has('ntv'), 'classes': []},
    'fctv': {'known': ['www.fctv33go.quest'], 'brands': ['fctv33go'], 'check': has('fctv'), 'classes': []},
    'streamfree': {'known': ['streamfree.top'], 'brands': ['streamfree'], 'check': has('streamfree'), 'classes': ['StreamFree']},
    'crackstreams': {'known': ['crackstreams.io'], 'brands': ['crackstreams'], 'check': has('crack'), 'classes': []},
    'streameast_ga': {'known': ['v2.streameast.ga', 'streameast.ga'], 'brands': ['streameast'], 'check': has('streameast'), 'classes': ['StreamEast']},
    'streamcenter': {'known': ['streamcenter.st'], 'brands': ['streamcenter'], 'check': has('game-card'), 'classes': ['StreamsCenter']},
    '4khdhub': {'known': ['4khdhub.lol'], 'brands': ['4khdhub'], 'check': has('movie-card'), 'classes': []},      # hosted_sources.py (films and shows), not a sports site
}


def host_of(url):
    return (urlsplit(str(url or '')).hostname or '').lower()


def addresses_on(page_text, brand):
    """Host names a status page (a page that lists a brand's current addresses, like roxiestreams.cc) mentions for the brand: -> [host, ...] in page order."""
    seen = []
    for host in re.findall(r'(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,10})\b', page_text or '', re.I):
        host = host.lower()
        if brand.lower() in host and host not in seen:
            seen.append(host)
    return seen


def is_parked(host, text):
    """A parked / for-sale page: a tiny body, a ww17.* host, or the usual wording."""
    return len(text or '') < 400 or bool(PARKED.search(host or '')) or bool(PARKED.search((text or '')[:3000]))


def _new_mark(site, text):
    """A signed rules file (reader_rules.py) may give the site's reader a new page mark: a page carrying it is the site too."""
    try:
        import own_sources
        import reader_rules
        for extractor in own_sources.EXTRACTORS:
            built_in = getattr(extractor, 'RULES', {}).get('mark')
            if built_in and own_sources.SITE_OF.get(extractor.key) == site:
                mark = reader_rules.rules_for('sports:' + extractor.key, extractor.RULES)['mark']
                return mark != built_in and mark in text
    except Exception:      # noqa: BLE001
        pass
    return False


class Domains:
    def __init__(self, fetch, clock=time.time, state=None, sites=None, max_try=MAX_TRY, timeout=TIMEOUT, discover=None, tlds=TLDS, proven=None):
        """fetch(url, headers=None, timeout=None) -> (final_url, text). `state` is a dict the caller persists (read at start, written by `save` if given as a pair
        (read, write)); it holds {'good': {site: [domain, when]}, 'bad': {domain: when}, 'changes': [[site, old, new, date]]}."""
        self.proven = proven or (lambda site: [])       # site -> [(host, when)]: addresses a check proved before (proven_addresses.py), the newest first
        self.fetch, self.clock, self.sites, self.max_try, self.timeout, self.discover, self.tlds = fetch, clock, sites or SITES, max_try, timeout, discover, tlds
        self.read, self.write = state if isinstance(state, tuple) else (None, None)
        self.state = (self.read() if self.read else state) if state is not None else {}
        self.state = self.state if isinstance(self.state, dict) else {}
        for key, empty in (('good', {}), ('bad', {}), ('changes', [])):
            self.state.setdefault(key, empty)
        self.lock = threading.Lock()
        self.tried = {}               # site -> set of domains contacted in this run

    def candidates(self, site):
        spec = self.sites[site]
        out = []
        cached = self.state['good'].get(site)
        for d in ([cached[0]] if cached else []) + [host for host, _ in self.proven(site)] + list(spec['known']):
            out.append(d)
        if spec.get('status_page'):                           # the brand publishes its current addresses on a page of its own
            try:
                _, text = self.fetch(spec['status_page'], {'Referer': spec['status_page']}, self.timeout)
                out.extend(addresses_on(text, spec['brands'][0]))
            except Exception:
                pass
        for d in (self.discover(spec['brands'][0]) if self.discover else []) or []:
            out.append(host_of('https://' + d) or d)
        for brand in spec['brands']:
            for tld in self.tlds:
                out.append('%s.%s' % (brand, tld))
        seen, ordered = set(), []
        now = self.clock()
        for d in out:
            if d in seen:
                continue
            seen.add(d)
            if d in self.state['bad'] and now - self.state['bad'][d] < FAIL_TTL and d != (cached or [''])[0]:
                continue                                  # failed recently: not again yet
            ordered.append(d)
        return ordered[:self.max_try]

    def same_brand(self, site, host):
        return host in self.sites[site]['known'] or any(brand in host for brand in self.sites[site]['brands'])

    def check(self, site, domain):
        """-> final host when https://domain/ serves this site's page, else ''."""
        try:
            final, text = self.fetch('https://%s/' % domain, {'Referer': 'https://%s/' % domain}, self.timeout)
        except Exception:
            return ''
        host = host_of(final)
        if not host or is_parked(host, text):
            return ''
        return host if self.sites[site]['check'](text or '') or _new_mark(site, text or '') else ''

    def resolve(self, site, force=False):
        """The address (host name) that serves `site` now, '' when none of at most max_try candidates does."""
        now = self.clock()
        cached = self.state['good'].get(site)
        if force:                       # asked for by a repair: what failed earlier is asked once more
            with self.lock:
                for d in list(self.state['bad']):
                    if self.same_brand(site, d):
                        self.state['bad'].pop(d)
        proved = self.proven(site) if cached else []
        if proved and proved[0][0] != cached[0] and proved[0][1] > cached[1]:      # a check or a repair, maybe in another part of the app, has found a newer one
            cached = None
        if cached and not force and now - cached[1] < DAY:
            return cached[0]
        found = ''
        todo = self.candidates(site)
        pool = ThreadPoolExecutor(max_workers=max(1, min(4, len(todo))))
        try:
            futures = {pool.submit(self.check, site, d): d for d in todo}
            for f in as_completed(futures, timeout=self.timeout * 2 + 2):
                host = f.result()
                if host and (not force or self.same_brand(site, host)):      # a repair takes a new address only under the site's own name
                    found = host
                    break
        except Exception:
            pass
        finally:
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except TypeError:   # Python 3.8 (Kodi on Windows) has no cancel_futures
                pool.shutdown(wait=False)
        with self.lock:
            self.tried[site] = set(todo)
            if found:
                old = (cached or [''])[0] or self.sites[site]['known'][0]
                if old != found:
                    self.state['changes'].append([site, old, found, time.strftime('%Y-%m-%d', time.gmtime(now))])
                self.state['good'][site] = [found, now]
            else:
                for d in todo:
                    self.state['bad'][d] = now
            self.save()
        return found

    def forget(self, site):
        """An extractor failed on the cached address: look again next time."""
        with self.lock:
            self.state['good'].pop(site, None)
            self.save()

    def save(self):
        if self.write:
            try:
                self.write(self.state)
            except Exception:
                pass

    def export_domains_json(self):
        """{ExtractorClass: [domain, ...]} for the sites resolved so far, in the form ownextractors/extractor.py reads from domains.json."""
        out = {}
        for site, (domain, _) in self.state['good'].items():
            for cls in self.sites.get(site, {}).get('classes', []):
                out[cls] = [domain] + [d for d in self.sites[site]['known'] if d != domain][:2]
        return out

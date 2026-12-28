"""Find changed public site addresses from reviewed publisher metadata.

Returns a validated candidate for the beta's repair/router, not an implicit
change to the code-owned domain allowlist. No credentials or config are sent.
The injected public transport must validate DNS and every redirect before use.
"""
import json
import re
import time
from urllib.parse import urlsplit

import provider_upstreams
import source_contract as contract

PUBLISHER = 'https://raw.githubusercontent.com/Goldenfreddy0703/a4kScrapers/master/providerModules/a4kScrapers/urls.json'
MAX_BYTES, MAX_TRY = 512 * 1024, 6
EXCLUDED = ('dmm', 'mediafusion')


def _origin(value):
    try:
        p = urlsplit(value)
        host = (p.hostname or '').lower()
        if (p.scheme != 'https' or p.username or p.password or p.port not in (None, 443)
                or p.path not in ('', '/') or p.query or p.fragment
                or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,20}', host)
                or host.endswith(('.local', '.localhost', '.internal', '.test'))):
            return ''
        return 'https://' + host
    except (ValueError, TypeError):
        return ''


def _same_brand(site, origin, record):
    host = urlsplit(origin).hostname or ''
    compact = lambda value: re.sub('[^a-z0-9]', '', value.lower())
    brands = {compact(site), compact(record['name'])}
    for approved in record['origins']:
        labels = [v for v in (urlsplit(approved).hostname or '').split('.')[:-1] if v not in ('www', 'api', 'feed', 'feeds')]
        if labels:
            brands.add(compact(labels[0]))
    return any(compact(label) in brands for label in host.split('.')[:-1])


def candidates(site, text):
    """Only this provider's declared domains, not arbitrary URLs elsewhere."""
    known = provider_upstreams.inventory()
    if site not in known or site in EXCLUDED or not isinstance(text, str) or len(text.encode('utf-8')) > MAX_BYTES:
        return []
    data = json.loads(text)
    trackers = data.get('trackers') if isinstance(data, dict) else None
    if not isinstance(trackers, dict):
        raise ValueError('Unexpected address metadata')
    found = []
    for label, spec in list(trackers.items())[:128]:
        if provider_upstreams.canonical(label) != site or not isinstance(spec, dict):
            continue
        domains = spec.get('domains')
        for item in domains[:12] if isinstance(domains, list) else []:
            origin = _origin(item.get('base')) if isinstance(item, dict) else ''
            if origin and _same_brand(site, origin, known[site]) and origin not in found:
                found.append(origin)
    return found[:MAX_TRY]


class Moved(contract.Outcome):
    """The address answered by sending us on to another one: that one is a candidate, never used by itself."""
    def __init__(self, origin):
        super().__init__(contract.UNSUPPORTED)
        self.origin = origin


def make_probe(adapter, request, fetch_public):
    """Real parser + title/episode verifier for a proposed anonymous origin.

    fetch_public(url, timeout) -> (final_url, text), with public DNS and redirect
    validation supplied by the beta transport. It must not attach credentials.
    """
    adapter = getattr(adapter, 'adapter', adapter)
    def probe(origin, deadline, cancel):
        import provider_pack14
        allowed = _origin(origin)
        if not allowed:
            return False
        def read(url, timeout):
            if cancel():
                raise contract.Outcome(contract.CANCELED)
            final, text = fetch_public(url, timeout)
            p = urlsplit(final)
            landed = _origin('https://' + (p.netloc or '')) if p.scheme == 'https' else ''
            if not landed:
                raise contract.Outcome(contract.REFUSED)
            if landed != allowed:
                raise Moved(landed)
            return text
        if adapter.name in EXCLUDED:
            raise contract.Outcome(contract.UNSUPPORTED)
        context = provider_pack14.Context(adapter.name, read, request, deadline, cancel)
        context.origins = (allowed,)
        if adapter.name == '1337x':        # list and detail pages, read by its own module
            import independent_search
            errors = []
            def kept(url, seconds):
                try:
                    return read(url, seconds)
                except Exception as error:
                    errors.append(error)
                    raise
            outcome, rows = independent_search.search(request, fetch=kept, timeout=max(1, deadline - time.monotonic()), cancel=cancel, domains=(allowed,))
            if not rows and errors:        # it hands the reason back as a word: say here what really stood in the way
                raise errors[0]
            return outcome == contract.OK and bool(rows)
        if not callable(getattr(adapter, 'search', None)):
            # Existing public first-party adapters have plan/parse rather than
            # the new pack's search interface. Reuse their protocol unchanged.
            rows = []
            for url in adapter.plan(request)[:2]:
                p = urlsplit(url)
                text = context.get(p.path + ('?' + p.query if p.query else ''), allowed)
                rows.extend(adapter.parse(text, request))
            for row in rows:
                row.setdefault('seeders_known', True)
        else:
            rows = adapter.search(context)
        context.check()
        return bool(provider_pack14._verify(rows, request))
    return probe


def find(site, fetch_public, probe, cancel=lambda: False, timeout=12, clock=time.monotonic, profile=''):
    import torrent_gate
    import provider_addresses
    with torrent_gate.search(fetch_public, profile=provider_addresses.data_folder(profile)) as gate:
        if not gate.ok():
            return {'site': site, 'status': 'offline', 'origin': ''}
        def guarded_probe(*args):
            if not gate.ok():
                raise contract.Outcome(contract.OFFLINE)
            return probe(*args)
        return _find(site, gate.guard(fetch_public), guarded_probe, cancel, timeout, clock, profile)


def _find(site, fetch_public, probe, cancel=lambda: False, timeout=12, clock=time.monotonic, profile=''):
    """Known origins first, then where they send us on, then the ones proven before, then newly published ones; the same brand only, MAX_TRY probes.

    A 200, a brand name or empty JSON cannot establish identity: probe must match
    a real sample through the provider parser. Auth sites are excluded. Public
    metadata is data only and is never imported or executed as code.
    """
    records = provider_upstreams.inventory()
    if site not in records or site in EXCLUDED:
        return {'site': site if site in records else '', 'status': 'unsupported', 'origin': ''}
    deadline, tried = clock() + max(0, min(20, float(timeout))), set()
    def check():
        if cancel():
            raise contract.Outcome(contract.CANCELED)
        if clock() >= deadline:
            raise TimeoutError('Address search deadline')
    sent_on = []
    def follow():
        """Each address the ones asked so far sent us on to; one of those may send us on once more."""
        for origin in sent_on:
            result = attempt((origin,), 'redirect')
            if result:
                return result
        return None
    def attempt(origins, source):
        for origin in origins:
            check()
            if origin in tried or len(tried) >= MAX_TRY:
                continue
            tried.add(origin)
            try:
                if probe(origin, deadline, cancel):
                    check()
                    import provider_recovery
                    provider_recovery.default(profile).event(site, 'ready') if source == 'code' else None
                    return {'site': site, 'status': 'known-working' if source == 'code' else 'new-address-found',
                            'origin': origin, 'evidence': source, 'requires_routing': source != 'code'}
            except Moved as error:
                if _same_brand(site, error.origin, records[site]) and error.origin not in sent_on:
                    sent_on.append(error.origin)
            except Exception as error:
                if contract.classify(error) in (contract.REFUSED, contract.ACCOUNT_REQUIRED, contract.CANCELED):
                    raise
        return None
    check()
    result = attempt(records[site]['origins'][:2], 'code') or follow()
    if result:
        return result
    import provider_addresses
    import proven_addresses
    folder = provider_addresses.data_folder(profile)
    result = attempt([origin for origin in ('https://' + host for host, _ in (proven_addresses.known(folder, 'p2p:' + site) if folder else ()))
                      if _same_brand(site, origin, records[site])], 'proven') or follow()
    if result:
        return result
    check()
    if len(tried) < MAX_TRY:
        final, text = fetch_public(PUBLISHER, max(.001, min(5, deadline - clock())))
        check()
        if final != PUBLISHER:
            raise contract.Outcome(contract.REFUSED)
        result = attempt(candidates(site, text), PUBLISHER) or follow()
        if result:
            return result
    return {'site': site, 'status': 'not-found', 'origin': ''}

"""Opt-in Round 2 seams. No monkeypatch, page replacement or import activation.

The final beta must explicitly bind these functions at its current call sites.
"""
from urllib.parse import urlsplit

REVIEW_BASE = '76b54cf9162b999ba7a997258a6feebf12e16ae4'


def active_keys():
    import independent_sites
    return set(independent_sites.SITES)


def listed_rows(rows):
    """Remove only sites actually promoted to main; retain registry-only DMM."""
    active = active_keys()
    return [dict(row) for row in rows if row['key'] not in active]


def capacity(rows, minimum=44):
    """Provider rows plus their actual group headings; no guessed source count."""
    return max(minimum, len(rows) + len({r['group'] for r in rows}))


def register(profile='', config=None, availability=None):
    """Opt-in catalog only, for final integration/tests; defaults off and idempotent.

    Does not patch dispatchers, pages, backup adapters, health or network policy.
    NAMES/COVERS dictionaries retain identity for existing imported references.
    """
    import independent_sites as sites
    import stream_providers as catalog
    import provider_pack14 as pack
    import provider_upstreams as upstreams
    current = {a.name: a for a in sites.SIMPLE}
    additions = []
    for adapter in pack.adapters(config):
        if adapter.name not in current or getattr(current[adapter.name], 'pack14', False):
            current[adapter.name] = pack.MainAdapter(adapter, profile, availability)
            additions.append(adapter.name)
    sites.SIMPLE = tuple(current.values())
    sites.SITES = tuple(a.name for a in sites.SIMPLE) + ('1337x',)
    sites.MAX_WORKERS = min(40, max(sites.MAX_WORKERS, len(sites.SITES)))
    groups = []
    for heading, keys in catalog.GROUPS:
        extra = [key for key in additions if (
            'Search services' if upstreams.PACK[key][2] == 'search' else
            'Sites' if upstreams.PACK[key][2] == 'site' else 'Only some titles') == heading]
        groups.append((heading, tuple(dict.fromkeys(tuple(keys) + tuple(extra)))))
    catalog.GROUPS = tuple(groups)
    catalog.NAMES.update({key: upstreams.PACK[key][0] for key in additions})
    catalog.COVERS.update({key: 'Anime only' for key in additions if key in pack.ANIME})
    if 'showrss' in additions:
        catalog.COVERS['showrss'] = 'TV episodes only'
    for key in additions:
        sites.COVERAGE[key] = ('episode' if key in pack.ANIME or key == 'showrss' else 'movie+episode',
                               'prepared discovery client', 'provider-specific', 'on by default; beta acceptance pending')
    return {'providers': len(sites.SITES), 'registry_only': ['dmm'],
            'settings_slots': max(28, sum(len(keys) for _, keys in catalog.GROUPS) + len(catalog.GROUPS)),
            'requires_configuration': ['mediafusion']}


def policy(profile='', **kwargs):
    """Extend host recognition while inheriting Round 2 switches/server waits."""
    import provider_network
    import provider_upstreams
    class PackPolicy(provider_network.Policy):
        def registry(self):
            hosts = dict(super().registry())
            for key, row in provider_upstreams.inventory().items():
                if key in active_keys():
                    for origin in row['origins']:
                        host = urlsplit(origin).hostname
                        if host in hosts and hosts[host] != key:
                            raise ValueError('Conflicting provider host')
                        hosts[host] = key
            return hosts
    return PackPolicy(profile=profile, **kwargs)


def dispatch(adapter, request, fetch, deadline, clock, cancel=None):
    """Call inside the beta's existing torrent gate, preserving its old dispatcher."""
    import independent_sites
    import torrent_gate
    import source_contract
    with torrent_gate.search(fetch) as gate:
        if not gate.ok():
            raise source_contract.Outcome(source_contract.OFFLINE)
        if getattr(adapter, 'pack14', False):
            return adapter.run(request, gate.guard(fetch), deadline, clock, cancel)
        return independent_sites._ask_one(adapter, request, gate.guard(fetch), deadline, clock, cancel)


def repair_address(site, profile, fetch_public, probe, cancel=lambda: False, timeout=12):
    """Discovery only; respect Round 2 owner switches and outstanding server waits.

    Does not clear health, change trust, route an origin or announce a repair.
    The beta must supply anonymous public DNS/redirect-validated transport.
    """
    import stream_providers
    import provider_address_search
    if site in stream_providers.off_keys(profile):
        return {'site': site, 'status': 'off', 'origin': ''}
    record = stream_providers.load(profile).get(site, {})
    health = stream_providers.health_of(profile)
    until = stream_providers.asked_until(profile, site, record, health.clock())
    if until:
        return {'site': site, 'status': 'waiting', 'origin': '', 'until': until}
    return provider_address_search.find(site, fetch_public, probe, cancel=cancel, timeout=timeout, profile=profile)

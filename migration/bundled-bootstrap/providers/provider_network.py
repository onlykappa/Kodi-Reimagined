"""What the backup add-ons' own searches must respect: our provider switches and any wait a site asked for.

It refuses or records a search request; it never changes an address. Account and resolver traffic is outside it.
"""
import os
from urllib.parse import urlsplit

import provider_recovery
import source_contract
import source_health

ALIASES = {'piratebay': 'apibay', 'kickass': 'kick4ss', 'kickass2': 'kick4ss',
           'torrentscsv': 'torrents-csv', '1337x': '1337x'}


def canonical(name):
    if not isinstance(name, str):
        return None
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    return key if key in provider_recovery.names() else None


def allowed(name, profile=None):
    import stream_providers
    key = canonical(name)
    return key is None or key not in stream_providers.off_keys(profile)


class Policy:
    def __init__(self, profile='', health=None, recovery=None, fallback=None):
        self.profile = str(profile)
        self.fallback = fallback if fallback in ('pov', 'otaku', 'prism') else None
        self.failures = []
        self.successful_responses = 0
        self.health = health or source_health.default(os.path.join(self.profile, 'addon_data/service.kodi.ios.bootstrap'))
        self.recovery = recovery or provider_recovery.default(profile)

    def registry(self):
        import independent_sites
        import provider_addresses
        import provider_upstreams
        hosts = independent_sites.source_hosts()
        routes = provider_addresses.load(self.profile)
        for key, row in provider_upstreams.inventory().items():
            for origin in provider_addresses.origins(key, self.profile, row['origins'], data=routes):
                host = urlsplit(origin).hostname
                if host in hosts and hosts[host] != key:
                    raise ValueError('Conflicting provider address')
                hosts[host] = key
        return hosts       # names only; does not contact a site

    def source(self, url):
        try:
            p = urlsplit(url)
            return self.registry().get(p.hostname) if p.scheme in ('http', 'https') else None
        except (TypeError, ValueError):
            return None

    def check(self, url):
        """Raise instead of asking a source the person switched off, or one that asked us to wait."""
        key = self.source(url)
        if not key:
            return
        if not allowed(key, self.profile):
            raise source_contract.Outcome(source_contract.UNSUPPORTED)
        if self.health.path:
            self.health.data = self.health._load()
        if self.health.state(key) == 'cooldown':
            entry = self.health.data.get(key) or {}
            error = source_contract.Outcome(entry.get('kind'))
            error.headers = {'Retry-After': str(max(1, int(entry.get('until', 0) - self.health.clock())))}
            raise error

    def failed(self, url, error):
        key = self.source(url)
        outcome = source_contract.classify(error)
        if outcome == source_contract.CANCELED: return
        wait = source_health.retry_after(error)
        code = getattr(error, 'code', None) or getattr(error, 'status', None)
        self.failures.append({'kind': outcome, 'wait': wait, 'code': code if code in (401,402,403,404,407,410,429,451,500,502,503) else 0})
        self.failures = self.failures[-32:]
        if key:
            self.health.record(key, outcome, wait)
            self.recovery.outcome(key, outcome, (self.health.data.get(key) or {}).get('until', 0))
        elif self.fallback:
            # One unknown inner provider must not cool down an entire add-on.
            # The worker promotes the error only when every request failed.
            self.recovery.outcome(self.fallback, outcome)

    def response(self, url, status, headers=None):
        if isinstance(status,int) and 200 <= status < 300:
            self.successful_responses += 1
            return
        if status in (401, 402, 403, 404, 407, 410, 429, 451, 500, 502, 503):
            # Classify status without an exception message or request URL.
            class Failure(Exception):
                pass
            failure = Failure()
            failure.code, failure.headers = status, headers or {}
            self.failed(url, failure)

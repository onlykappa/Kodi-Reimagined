"""Lazy first-party clients for Balla's pack, through the existing search gate."""
import threading
import time
import provider_upstreams

READING = threading.local()      # what the last search in this thread read: a check wants to know it, the rows handed on hide it


class Native:
    pack14 = True

    def __init__(self, name):
        self.name = name
        self.host = provider_upstreams.PACK[name][1][0]

    def client(self):
        import own_providers
        import provider_pack14
        import provider_addresses
        config = provider_addresses.configuration(own_providers.profile_dir())
        return next(a for a in provider_pack14.adapters(config) if a.name == self.name)

    def applies(self, request):
        return self.client().applies(request)

    def run(self, request, fetch, deadline, clock=time.monotonic, cancel=None):
        import own_providers
        import torrent_gate
        import source_contract
        import provider_addresses
        with torrent_gate.search(fetch, profile=provider_addresses.data_folder(own_providers.profile_dir())) as gate:
            if not gate.ok():
                raise source_contract.Outcome(source_contract.OFFLINE)
            return self._run(request, gate.guard(fetch), deadline, clock, cancel)

    def _run(self, request, fetch, deadline, clock, cancel):
        import own_providers
        import provider_pack14
        import provider_addresses
        profile = own_providers.profile_dir()
        known = provider_upstreams.PACK[self.name][1]
        def read(url, seconds):
            from urllib.parse import urlsplit
            import provider_network
            provider_network.Policy(profile).check(url)
            origin = 'https://' + urlsplit(url).netloc
            if origin not in known:
                import torrent_gate
                with torrent_gate.search(fetch, profile=provider_addresses.data_folder(profile)) as gate:
                    return gate.guard(provider_addresses.public_fetch)(url, seconds)[1]
            return fetch(url, seconds)
        context = provider_pack14.Context(self.name, read, request, deadline, cancel or (lambda: False), clock)
        context.profile = profile
        context.origins = provider_addresses.origins(self.name, profile, context.origins)
        READING.last = None
        read_rows = self.client().search(context)
        rows = provider_pack14._verify(read_rows, request, context=context)
        READING.last = {'entries': len(read_rows), 'matched': len(rows), 'counted': any(r['seeders_known'] for r in rows)}
        context.check()
        unknown = [row for row in rows if not row['available']]
        if unknown:
            # Real cache proof only. This never starts a download or invents peers.
            import own_pipeline
            import debrid_pick
            pool = debrid_pick.services(provider_addresses.data_folder(profile))
            if pool:
                completed, checked = own_pipeline._capped(lambda: own_pipeline.check(unknown, pool), max(.001, deadline - clock()))
                context.check()
                if completed:
                    for row in checked:
                        if row.get('cache') == own_pipeline.CACHED:
                            row.update(available=True, cached=True)
        return [row for row in rows if row['available']]


def adapters():
    return tuple(Native(key) for key in provider_upstreams.PACK if key != 'dmm')

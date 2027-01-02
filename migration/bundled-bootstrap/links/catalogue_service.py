"""Lifetime owner for account-independent metadata and pinned Drive jobs. A phone runs the Drive save alone (run_saving): it has no page that asks for the other two."""
import catalogue_refresh
import catalogue_sync_worker
import provider_discovery


class Service:
    def __init__(self, profile, abort=lambda: False):
        self.profile, self.abort = profile, abort
        self.sources = None
        self.direct = catalogue_refresh.Worker(profile, abort)
        self.discovery = provider_discovery.Worker(profile, abort)
        self.sync = catalogue_sync_worker.Worker(profile, self.drive, self.account, abort)

    def attach_drive(self, factory, account):
        # Keep the same Worker during a transfer retry, including an active job.
        self.sources = (factory, account)

    def account(self):
        sources = self.sources
        return sources[1]() if sources else ''

    def drive(self, account):
        sources = self.sources
        if not sources:
            raise RuntimeError('Drive worker is not attached')
        return sources[0](account)

    def run_saving(self, wait, log=lambda message: None):
        import ticker
        jobs = ticker.Ticker(wait, log=log)
        jobs.add('saved links Drive save', 3, self.sync.step, first=3)
        jobs.run()

    def run(self, wait, log=lambda message: None):
        import ticker
        jobs = ticker.Ticker(wait, log=log)
        jobs.add('saved links direct refresh', 3, self.direct.step, first=3)
        jobs.add('provider source review', 3, self.discovery.step, first=3)
        jobs.add('saved links Drive save', 3, self.sync.step, first=3)
        jobs.run()

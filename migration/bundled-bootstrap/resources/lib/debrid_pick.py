"""Which debrid service does the work, and the automatic retry on the other one (owner, 2026-12-04: "if one is down, Kodi uses the other").

AllDebrid (`debrid`) and TorBox (`torbox`) are the two services. Both the stream resolver (integrated_stream) and the Drive download queue
(debrid_drive.step) used to build an AllDebrid client directly. They now ask this module for the signed-in services, in order, and run
their work on the first one; when that service fails in a way that says "this service cannot do it now" (offline, timed out, refused, or the
account was refused: source_contract OFFLINE / TIMEOUT / REFUSED / ACCOUNT_REQUIRED) the same item goes to the next signed-in service, with
nothing for the person to do. A "no" about the item itself (not cached, unsupported, expired, a torrent that failed to fetch) is NOT retried
elsewhere: the other service would say the same, and the person should see it.

Order: AllDebrid first (the app's first service, behaviour unchanged for people who only use it), then TorBox. A service whose recent calls
failed three times in a row and is still cooling down (`unavailable`, the shared source-health file) is moved to the END, never dropped: if both
look down one of them is still tried, so a recovered service heals the record.

What this cannot do (nothing here can be proven without the phone and a TorBox account): it cannot change what Umbrella does inside its own
resolver when Umbrella itself calls a debrid service; that is Umbrella's. A Drive job already fetching on one service keeps polling that service
(its id carries the service); only a NEW job, or a stream, moves to the other one. TorBox's "failed" download states are not documented in
torbox.py, so a TorBox torrent that never finishes ends through debrid_drive's stall rule (FETCH_STALL), not at once.
"""
import source_contract

FAILOVER = (source_contract.OFFLINE, source_contract.TIMEOUT, source_contract.REFUSED, source_contract.ACCOUNT_REQUIRED)
PREFIXES = (('tb:', 'torbox'), ('rd:', 'realdebrid'), ('pm:', 'premiumize'))     # Version 1.1: the tag a Drive-queue id or link carries for each service but AllDebrid
TORBOX_PREFIX = 'tb:'      # a TorBox torrent id or file link inside the Drive queue's saved state ('tb:<torrent>' / 'tb:<torrent>:<file>'); AllDebrid's stay bare


LABELS = {'debrid': 'AllDebrid', 'torbox': 'TorBox', 'realdebrid': 'Real-Debrid', 'premiumize': 'Premiumize'}


class Service(object):
    """One signed-in service: `make()` builds an api with add / status / files / unlock; `errors` are the exception types its client raises;
    `outcome(error)` types one; `down()` says its health file calls it unavailable."""
    def __init__(self, name, label, make, errors, outcome, down, unavailable=None):
        self.name, self.label, self.make, self.errors, self.outcome, self.down = name, label, make, errors, outcome, down
        self.unavailable = unavailable      # unavailable(health): the same test against a health store the caller holds

    def failover(self, error):
        return isinstance(error, self.errors) and self.outcome(error) in FAILOVER


def tag_name(text):
    """The service a saved id or link belongs to: 'torbox', 'realdebrid', 'premiumize', or 'debrid' (AllDebrid's are bare)."""
    for prefix, name in PREFIXES:
        if str(text).startswith(prefix):
            return name
    return 'debrid'


def tag_of(name):
    for prefix, other in PREFIXES:
        if other == name:
            return prefix
    return ''


def tagged(text):
    """True when the id or link carries another service's tag (not AllDebrid's)."""
    return tag_name(text) != 'debrid'


def _safe(fn, default=''):
    try:
        return fn()
    except Exception:
        return default


def services(profile=None, alldebrid_token=None, torbox_key=None, keys=True, validate_hosts=False, choose=True):
    """The signed-in services in order. Tokens are looked up here (never stored); the two keyword arguments let a caller that already holds
    a key (provider_fallback passes the AllDebrid one) or a test supply it. validate_hosts=True (the download service only) makes AllDebrid refuse a file host it does not list before an unlock is spent. keys=False only asks "is a key saved" (has()), for the callers that never
    build a client; the services it returns must not be made. choose=True applies the Accounts page's pill switches (debrid_choice): with two
    signed in, only the one that is on is returned, none when both are off. The Drive queue passes choose=False to look up a job's own service."""
    import alldebrid
    import debrid_account
    import debrid_token
    found = []
    key = alldebrid_token if alldebrid_token is not None else (_safe(lambda: debrid_token.get(profile)) if keys else ('-' if _safe(lambda: debrid_token.has(profile), False) else ''))
    if key:
        found.append(Service('debrid', 'AllDebrid', lambda: alldebrid.AllDebrid(key, observe=debrid_account.observer(), validate_hosts=validate_hosts),
                             (alldebrid.Problem, alldebrid.Busy), debrid_account.outcome_for, debrid_account.is_unavailable, debrid_account.unavailable))
    import torbox
    import torbox_account
    import torbox_token
    tkey = torbox_key if torbox_key is not None else (_safe(lambda: torbox_token.get(profile)) if keys else ('-' if _safe(lambda: torbox_token.has(profile), False) else ''))
    if tkey:
        found.append(Service('torbox', 'TorBox', lambda: TorBoxApi(torbox.TorBox(tkey, observe=torbox_account.observer())),
                             (torbox.Problem, torbox.Busy), torbox_account.outcome_for, torbox_account.is_unavailable, torbox_account.unavailable))
    import more_stream
    import more_token
    for word, label, client, api in (('realdebrid', 'Real-Debrid', more_stream.RealDebrid, more_stream.RealDebridApi), ('premiumize', 'Premiumize', more_stream.Premiumize, more_stream.PremiumizeApi)):
        # `word`, not `key`: the AllDebrid service above builds its client later from the name `key`, which a loop variable of that name would overwrite (5b bug: AllDebrid got 'premiumize' as its key)
        if not _safe(lambda: more_token.has(word, profile), False):
            continue
        found.append(Service(word, label, (lambda client=client, api=api, word=word: api(client(profile, observe=more_stream.observer(word)))),
                             (more_stream.Problem, more_stream.Busy), more_stream.outcome_for, (lambda word=word: more_stream.is_unavailable(word)),
                             (lambda health, word=word: more_stream.unavailable(health, word))))
    if choose:
        import debrid_choice
        found = debrid_choice.apply(found, profile)
    return found


def ordered(pool):
    """Healthy services first (their given order kept), the ones the health file calls unavailable after them."""
    return [s for s in pool if not _safe(s.down, False)] + [s for s in pool if _safe(s.down, False)]


def signed_in(profile=None):
    return bool(services(profile, keys=False))


SHARED = object()


def usable(profile=None, alldebrid_token=None, health=SHARED):
    """True when at least one signed-in service is not unavailable: streaming through a debrid service is worth trying. `health` is a
    source-health store the caller holds (None: no news, nothing is unavailable); by default the app's shared one."""
    return any(not _safe((lambda s=s: s.down()) if health is SHARED else (lambda s=s: s.unavailable(health)), False)
               for s in services(profile, alldebrid_token, keys=False))


def attempt(pool, work, log=lambda text: None):
    """Run `work(service)` on each service in turn until one answers. Returns (service, result). Only a failure that says "this service cannot do
    it now" moves on; anything else (a no about the item, a cancel) is raised at once. When every service fails the last error is raised."""
    last = None
    for service in ordered(pool):
        try:
            return service, work(service)
        except Exception as error:
            if not service.failover(error):
                raise
            last = error
            log('%s could not do this (%s); trying the next service' % (service.label, service.outcome(error)))
    if last is None:
        raise source_contract.Outcome(source_contract.ACCOUNT_REQUIRED)    # nobody is signed in
    raise last


class TorBoxApi(object):
    """torbox.TorBox with the four-call shape debrid_drive and integrated_stream use for AllDebrid: add -> (id, ready), status -> (code, fraction,
    words), files -> [(path, size, link)], unlock(link) -> (url, name, size). A link is 'tb:<torrent>:<file>'. Raises torbox.Problem / torbox.Busy."""
    def __init__(self, client):
        self.client = client
        self.names = {}

    def add(self, info_hash):
        ident, _ = self.client.add(info_hash)
        if not ident:
            import torbox
            raise torbox.Problem('TorBox did not accept this torrent.')
        try:
            ready = self.client.status(ident)[0]
        except Exception as error:        # listed a moment later: "not ready yet" is the safe answer; the next status call asks again
            import torbox
            if isinstance(error, torbox.Busy):
                raise
            ready = False
        return ident, ready

    def status(self, ident):
        import alldebrid
        ready, fraction, words = self.client.status(ident)
        return (alldebrid.READY if ready else 1), fraction, words

    def files(self, ident):
        out = []
        for path, size, file_id in self.client.files(ident):
            link = '%s%s:%s' % (TORBOX_PREFIX, ident, file_id)
            self.names[link] = (path, size)
            out.append((path, size, link))
        return out

    def created(self, ident):
        return self.client.created(ident)

    def delete(self, ident):
        return self.client.delete(ident)

    def unlock(self, link):
        ident, _, file_id = link[len(TORBOX_PREFIX):].partition(':')
        url = self.client.link(ident, file_id)
        if link not in self.names:        # a restarted app: the saved job has the link but this object has not listed the torrent yet
            self.files(ident)
        path, size = self.names.get(link, ('', 0))
        return url, path.rsplit('/', 1)[-1], size


class Pooled(object):
    """The api debrid_drive.step receives: AllDebrid's four calls, routed over every signed-in service. `add` picks the service (with the
    automatic retry on the other one) and tags the id; `status`, `files` and `unlock` follow the tag. A restart keeps working: ids and links
    saved by the AllDebrid-only builds have no tag and go to AllDebrid."""
    def __init__(self, pool, log=lambda text: None, allowed=None):
        self.pool, self.log, self.apis, self.label = pool, log, {}, 'AllDebrid'
        self.preferred = ''
        self.allowed = allowed      # service names a NEW add may use (the pill switches); None: all. Lookups for a running job use the whole pool.

    def _api(self, service):
        if service.name not in self.apis:
            self.apis[service.name] = service.make()
        return self.apis[service.name]

    def _by_tag(self, text):
        name = tag_name(text)
        for service in self.pool:
            if service.name == name:
                return service
        import alldebrid
        raise alldebrid.Problem('%s is not signed in any more; sign in again to carry on with this download.' % LABELS.get(name, 'AllDebrid'))

    def _raw(self, service, ident):
        """The id the service itself knows: TorBox, Real-Debrid and Premiumize ids are tagged here, AllDebrid's are bare."""
        prefix = tag_of(service.name)
        return str(ident)[len(prefix):] if prefix and str(ident).startswith(prefix) else ident

    def _wrapped(self, service, call):
        """The other services' own errors become the AllDebrid ones debrid_drive knows: a Problem ends the job with its words, a Busy is waited out."""
        try:
            return call(self._api(service))
        except Exception as error:
            if service.name != 'debrid' and isinstance(error, service.errors):
                import alldebrid
                if service.name == 'torbox':
                    import torbox
                    if isinstance(error, torbox.Problem):
                        raise alldebrid.Problem(str(error), getattr(error, 'code', None))
                else:
                    import more_stream
                    if isinstance(error, more_stream.Problem):
                        raise alldebrid.Problem(str(error), getattr(error, 'code', None))
                    busy = alldebrid.Busy(str(error))
                    busy.kind = getattr(error, 'kind', 'offline')
                    raise busy
            raise

    def prefer_service(self, name):
        """The service that said this torrent is cached goes first for the next add (DEC-103): it is instant there. The other one stays the automatic retry."""
        self.preferred = str(name or '')

    def _first(self):
        pool = self.pool if self.allowed is None else [s for s in self.pool if s.name in self.allowed]
        return sorted(pool, key=lambda s: s.name != self.preferred) if self.preferred else pool

    def add(self, info_hash):
        service, (ident, ready) = attempt(self._first(), lambda s: self._wrapped(s, lambda api: api.add(info_hash)), self.log)
        self.label = service.label
        prefix = tag_of(service.name)
        return (prefix + str(ident) if prefix else ident), ready

    def status(self, ident):
        service = self._by_tag(ident)
        raw = self._raw(service, ident)
        return self._wrapped(service, lambda api: api.status(raw))

    def files(self, ident):
        service = self._by_tag(ident)
        raw = self._raw(service, ident)
        return self._wrapped(service, lambda api: api.files(raw))

    def unlock(self, link):
        service = self._by_tag(link)
        return self._wrapped(service, lambda api: api.unlock(link))

    @property
    def account_key(self):
        """The AllDebrid account's private key (a hash of the token), or None. debrid_drive records it on a job only when AllDebrid's own (untagged) id was used."""
        for service in self.pool:
            if service.name == 'debrid':
                return getattr(self._api(service), 'account_key', None)
        return None

    def magnet_info(self, ident):
        """AllDebrid's record of one magnet; TorBox ids have none ({} means: no recovery)."""
        if tagged(ident):
            return {}
        return self._wrapped(self._by_tag(ident), lambda api: api.magnet_info(ident))

    def created(self, ident):
        """When the service first saw this torrent (epoch seconds), or None."""
        service = self._by_tag(ident)
        raw = self._raw(service, ident)
        return self._wrapped(service, lambda api: api.created(raw))

    def delete(self, ident):
        service = self._by_tag(ident)
        raw = self._raw(service, ident)
        return self._wrapped(service, lambda api: api.delete(raw))

    def restart(self, ident):
        if tagged(ident):
            raise ValueError('only an AllDebrid magnet can be restarted')
        return self._wrapped(self._by_tag(ident), lambda api: api.restart(ident))


def drive_api(profile=None, log=lambda text: None):
    """For debrid_drive.step: the signed-in services as one api."""
    import debrid_choice
    every = services(profile, validate_hosts=True, choose=False)
    return Pooled(every, log, allowed=debrid_choice.names(every, profile))

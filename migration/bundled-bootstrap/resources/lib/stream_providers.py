"""The data behind Settings > Providers > Streaming & downloads: our own movie and TV providers (independent_sites.SIMPLE plus 1337x), whether each is on for
streaming, and what the last check the owner started really found. Nothing here is sample data:

* the list is read from independent_sites, so a provider added there appears here and one removed disappears;
* "off" is stored here and independent_sites.search_all() skips an off provider (the switch changes what a search asks);
* a check asks the provider for one well-known title (a film or an episode, whichever it covers) through the phone's fetch and stores what came back
  (rows with a seeder, time, the site's HTTP answer); a provider never checked says "Not checked", with no numbers;
* a check is manual only (owner, 2026-12-05): nothing here runs on its own.

Downloads: the same providers will feed the download engine once Elementum is replaced (owner, 2026-12-06). Until then the page has the streaming switch only; the
record keeps a `dl_off` flag so the second switch needs no new storage. Pure Python; the page is providers_page.py."""
import json
import os
import time
from reimagined_words import t

FILE = 'stream-providers.json'
BLOCKED = (401, 403, 429)

# group -> (heading, keys). A provider is in exactly one group; the order here is the order on the page.
GROUPS = (
    ('Search services', ('torrentio', 'knaben', 'torrentsdb', 'meteor', 'comet', 'torz', 'zilean', 'bitmagnet', 'torrents-csv')),
    ('Sites', ('apibay', 'bitsearch', 'torrentdownload', 'limetorrents', 'kick4ss', 'rutor', 'torlock', 'torrentgalaxy', 'torrentz2', '1337x')),
    ('Only some titles', ('yts', 'eztv', 'nyaa')),
)
NAMES = {'torrentio': 'Torrentio', 'knaben': 'Knaben', 'torrentsdb': 'TorrentsDB', 'meteor': 'Meteor', 'comet': 'Comet', 'torz': 'Torz', 'zilean': 'Zilean',
         'bitmagnet': 'BitMagnet', 'torrents-csv': 'Torrents-CSV', 'apibay': 'Pirate Bay', 'bitsearch': 'Bitsearch', 'torrentdownload': 'TorrentDownload',
         'limetorrents': 'LimeTorrents', 'kick4ss': 'Kick4ss', 'rutor': 'Rutor', 'torlock': 'Torlock', 'torrentgalaxy': 'TorrentGalaxy',
         'torrentz2': 'Torrentz2', '1337x': '1337x', 'yts': 'YTS', 'eztv': 'EZTV', 'nyaa': 'Nyaa'}
COVERS = {'yts': 'Movies only', 'eztv': 'TV episodes only', 'nyaa': 'Anime only'}
SAMPLES = (('movie', {'type': 'movie', 'title': 'Heat', 'year': '1995', 'tmdb': '949', 'imdb': 'tt0113277'}),
           ('episode', {'type': 'episode', 'title': 'Breaking Bad', 'year': '2008', 'tmdb': '1396', 'imdb': 'tt0903747', 'season': '1', 'episode': '1'}),
           ('anime', {'type': 'episode', 'title': 'One Piece', 'year': '1999', 'tmdb': '37854', 'season': '1', 'episode': '1', 'anime': '1'}))


def name_of(key):
    return NAMES.get(key) or key


def order():
    """Every key once, in page order; a site present in independent_sites but missing from GROUPS goes last in Sites so it is never lost."""
    import independent_sites
    known = [k for _, keys in GROUPS for k in keys]
    extra = [s for s in independent_sites.SITES if s not in known]
    return known + extra


def groups():
    import independent_sites
    live = set(independent_sites.SITES)
    out = []
    for heading, keys in GROUPS:
        keys = [k for k in keys if k in live]
        if heading == 'Sites':
            keys += [s for s in independent_sites.SITES if s not in [k for _, g in GROUPS for k in g]]
        if keys:
            out.append((heading, keys))
    return out


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


def load(profile):
    try:
        with open(path(profile), encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def save(profile, data):
    target = path(profile)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = target + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    os.replace(tmp, target)


DEFAULT_OFF = ('kick4ss', 'torrentdownload')   # refused or too slow on the phone log (build 1047); on again from Settings > Providers


def is_off(record, key):
    """The owner's own switch wins; with none, a provider in DEFAULT_OFF starts off."""
    if 'off' in record:
        return bool(record['off'])
    return key in DEFAULT_OFF


def off_keys(profile=None):
    """Providers the owner turned off for streaming. Read by independent_sites.search_all on every search; any problem reading means none are off."""
    if profile is None:
        import own_providers
        profile = own_providers.profile_dir()
    if not profile:
        return set()
    try:
        data = load(profile)
        return {k for k in set(data) | set(DEFAULT_OFF) if is_off(data.get(k, {}), k)}
    except Exception:
        return set()


def set_off(profile, key, off):
    data = load(profile)
    data.setdefault(key, {})['off'] = bool(off)
    save(profile, data)


def reason_of(error):
    import own_providers
    return own_providers.reason_of(error)


def sample_for(adapter):
    """The first sample request this provider says it applies to, else None."""
    import own_pipeline
    for label, values in SAMPLES:
        request = own_pipeline.request_from_params(dict(values))
        if request and adapter.applies(request):
            return label, request
    return None, None


def check(adapter, fetch, now=None, clock=time.monotonic):
    """One manual check of one provider. Returns the record to store; never raises.
    state: 'working' (rows with a seeder came back), 'broken' (the site answered but gave none), 'blocked' (the site refused the phone), 'failed' (anything else)."""
    import independent_sites
    import provider_fallback
    import independent_search
    now = time.time() if now is None else now
    record = {'at': int(now), 'state': 'failed', 'found': 0, 'first': 0.0, 'sample': '', 'reason': '', 'http': 0}
    label, request = sample_for(adapter)
    if request is None:
        record['reason'] = t('Nothing to try it with.')
        return record
    record['sample'] = label
    record['test_title'] = dict(SAMPLES)[label]['title']
    import torrent_gate
    if not torrent_gate.may_search():
        record['reason'] = t('Nothing has been sent.')
        return record
    began = clock()
    rows = []
    try:
        if adapter.name == '1337x':
            outcome, items = independent_search.search(request, fetch=fetch, timeout=independent_search.TOTAL_SECONDS)
            kept = items or []
            import source_contract
            if not kept and outcome not in (source_contract.OK, source_contract.EMPTY):      # this one hands the reason back instead of raising
                record['kind'] = outcome
                record['state'] = 'blocked' if outcome == source_contract.REFUSED else 'failed'
                return record
        else:
            rows = independent_sites._one(adapter, request, fetch, clock() + independent_search.TOTAL_SECONDS, clock)
            kept = provider_fallback.verified(rows, request, independent_search.PROVIDER)
    except Exception as error:
        import source_contract
        import source_health
        record['reason'], record['http'] = reason_of(error)
        record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
        record['kind'] = source_contract.classify(error)
        wait = source_health.retry_after(error)
        if wait:
            record['wait_until'] = int(now + wait)
        return record
    import source_provenance
    record['found'] = len(kept)
    accepted = {item.get('torrent_hash') for item in kept if item.get('torrent_hash')}
    origins = [site for item in list(rows) + list(kept)
               if item in kept or item.get('torrent_hash') in accepted
               for site in source_provenance.names(item.get('origin_sites', []))]
    record['origin_sites'] = source_provenance.names(origins)
    record['result_limit'] = independent_sites.MAX_ROWS
    record['limited'] = len(rows) >= independent_sites.MAX_ROWS
    record['count_kind'] = 'unique-matching-results'
    if kept:
        record['state'] = 'working'
        record['first'] = round(clock() - began, 1)
    else:
        record['state'] = 'broken'
        record['reason'] = t('The site answered, but gave no source with a seeder for the test title.')
    return record


def services():
    """The providers that search many sites for us: their sites are not known, so they are never counted as sources."""
    return GROUPS[0][1]


def health_of(profile):
    import source_health
    return source_health.default(os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap'))


def asked_until(profile, key, record=None, now=None):
    """Until when this site asked us to wait (the last check's answer, or a search's); 0 when it did not."""
    now = time.time() if now is None else now
    record = load(profile).get(key, {}) if record is None else record
    until = max(record.get('wait_until') or 0, health_of(profile).asked(key, now))
    return until if until > now else 0


def run_check(profile, key, adapter, fetch, now=None):
    """Check one provider and store the answer. A site that asked us to wait is not asked before that; the stored record stays. -> record"""
    old = load(profile).get(key, {})
    if asked_until(profile, key, old, now):
        return old
    record = check(adapter, fetch, now=now)
    data = load(profile)
    record['off'] = is_off(data.get(key, {}), key)
    data[key] = record
    save(profile, data)
    import source_contract
    if record['state'] == 'working':
        health_of(profile).record(key, source_contract.OK)                 # it answered: any rest it had is over
    elif record.get('wait_until'):
        health_of(profile).record(key, source_contract.REFUSED, max(1, record['wait_until'] - record['at']))      # searches wait too
    return record


def repair(profile, key, adapter, fetch, now=None):
    """Repair: clear our own resting state and the stale saved result, then check once. It asks the same addresses a check does, and nothing before a wait the site
    asked for is over. -> (asked_until, record): asked_until is set when nothing was sent."""
    old = load(profile).get(key, {})
    until = asked_until(profile, key, old, now)
    if until or not health_of(profile).forget(key):
        return until or asked_until(profile, key, old, now), old
    data = load(profile)
    keep = {'off': data[key]['off']} if 'off' in data.get(key, {}) else {}
    data[key] = keep
    save(profile, data)
    return 0, run_check(profile, key, adapter, fetch, now=now)


def rows(profile):
    """One dict per provider in page order: key, name, group, off, state (working / broken / blocked / failed / unchecked / off), check, record."""
    stored = load(profile)
    import provider_recovery
    latest = {}
    for event in provider_recovery.default(profile).events():
        latest.setdefault(event['source'], event)
    health, now = health_of(profile), time.time()
    out = []
    for heading, keys in groups():
        for key in keys:
            record = dict(stored.get(key) or {})
            off = is_off(record, key)
            state = record.get('state', 'failed') if record.get('at') else 'unchecked'
            out.append({'key': key, 'name': name_of(key), 'group': heading, 'off': off, 'state': 'off' if off else state, 'check': state, 'record': record, 'recovery': latest.get(key),
                        'wait': max(health.asked(key, now), record.get('wait_until') or 0 if (record.get('wait_until') or 0) > now else 0)})
    return out


def totals(listed):
    on = [r for r in listed if not r['off']]
    return {'all': len(listed), 'working': sum(1 for r in on if r['state'] == 'working'),
            'attention': sum(1 for r in on if r['state'] in ('broken', 'blocked', 'failed')),
            'unchecked': sum(1 for r in on if r['state'] == 'unchecked'), 'off': len(listed) - len(on), 'listing': 0}


def file_stamp(profile):
    return path(profile)

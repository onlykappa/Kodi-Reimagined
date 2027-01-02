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
    ('Search services', ('torrentio', 'knaben', 'torrentsdb', 'meteor', 'comet', 'torz', 'zilean', 'bitmagnet', 'torrents-csv', 'mediafusion')),
    ('Sites', ('uindex', 'apibay', 'bitsearch', 'torrentdownload', 'limetorrents', 'kick4ss', 'rutor', 'torlock', 'torrentgalaxy', 'torrentz2', '1337x', 'therarbg', 'torrentfunk', 'magnetdl')),
    ('Only some titles', ('yts', 'eztv', 'nyaa', 'animetosho', 'showrss', 'nekobt', 'tsukihime', 'subsplease', 'tokyotosho')),
)
NAMES = {'uindex': 'UIndex', 'torrentio': 'Torrentio', 'knaben': 'Knaben', 'torrentsdb': 'TorrentsDB', 'meteor': 'Meteor', 'comet': 'Comet', 'torz': 'Torz', 'zilean': 'Zilean',
         'bitmagnet': 'BitMagnet', 'torrents-csv': 'Torrents-CSV', 'apibay': 'Pirate Bay', 'bitsearch': 'Bitsearch', 'torrentdownload': 'TorrentDownload',
         'limetorrents': 'LimeTorrents', 'kick4ss': 'Kick4ss', 'rutor': 'Rutor', 'torlock': 'Torlock', 'torrentgalaxy': 'TorrentGalaxy',
         'torrentz2': 'Torrentz2', '1337x': '1337x', 'yts': 'YTS', 'eztv': 'EZTV', 'nyaa': 'Nyaa'}
from provider_upstreams import PACK
NAMES.update({key: value[0] for key, value in PACK.items() if key != 'dmm'})
COVERS = {'yts': 'Movies only', 'eztv': 'TV episodes only', 'nyaa': 'Anime only', 'animetosho': 'Anime only', 'showrss': 'TV episodes only', 'nekobt': 'Anime only', 'tsukihime': 'Anime only', 'subsplease': 'Anime only', 'tokyotosho': 'Anime only'}
SAMPLES = (('movie', {'type': 'movie', 'title': 'Heat', 'year': '1995', 'tmdb': '949', 'imdb': 'tt0113277'}),
           ('episode', {'type': 'episode', 'title': 'Breaking Bad', 'year': '2008', 'tmdb': '1396', 'imdb': 'tt0903747', 'season': '1', 'episode': '1'}),
           ('anime', {'type': 'episode', 'title': 'Solo Leveling', 'year': '2024', 'tmdb': '127532', 'season': '1', 'episode': '1', 'anime': '1'}))


TITLE_PAUSE = 2  # seconds between two titles of one site (part 8: slow and polite)
TRIES = 3        # a check asks for up to this many titles, the next one only when the site answered and nothing matched
MORE = {'movie': ({'type': 'movie', 'title': 'The Matrix', 'year': '1999', 'tmdb': '603', 'imdb': 'tt0133093'},
                  {'type': 'movie', 'title': 'Inception', 'year': '2010', 'tmdb': '27205', 'imdb': 'tt1375666'}),
        'episode': ({'type': 'episode', 'title': 'Game of Thrones', 'year': '2011', 'tmdb': '1399', 'imdb': 'tt0944947', 'season': '1', 'episode': '1'},
                    {'type': 'episode', 'title': 'The Office', 'year': '2005', 'tmdb': '2316', 'imdb': 'tt0386676', 'season': '1', 'episode': '1'}),
        'anime': ({'type': 'episode', 'title': 'Jujutsu Kaisen', 'year': '2020', 'tmdb': '95479', 'season': '1', 'episode': '1', 'anime': '1'},
                  {'type': 'episode', 'title': 'One Piece', 'year': '1999', 'tmdb': '37854', 'season': '1', 'episode': '1', 'anime': '1'})}      # last: its releases rarely give a season


def titles_for(label):
    return ((dict(SAMPLES)[label],) + MORE[label])[:TRIES]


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


DEFAULT_OFF = ()      # every provider starts on, so a check includes it (Sir, 2026-12-27). A switch the owner set, on or off, is saved and stays
NEEDS_SETUP = ('mediafusion',)      # on, but nothing can be asked until the owner's own configuration is saved


def is_off(record, key):
    """The owner's own switch wins; with none, a provider in DEFAULT_OFF (now none) starts off."""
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
    """The first sample request this provider says it applies to, else None. A provider of anime only is tried with the anime sample alone: some accept any episode,
    and one tried with a live-action show answers with nothing and looks broken (Nyaa, 2026-12-27)."""
    import own_pipeline
    anime = COVERS.get(getattr(adapter, 'name', '')) == 'Anime only'
    for label, values in SAMPLES:
        if anime and label != 'anime':
            continue
        request = own_pipeline.request_from_params(dict(values))
        if request and adapter.applies(request):
            return label, request
    return None, None


def check(adapter, fetch, now=None, clock=time.monotonic, cancel=None, seen=None, titles=None, pick=None, sleep=None):
    """Manual reader/search/coverage check, preserving the existing saved fields."""
    import provider_check
    return provider_check.check(adapter, fetch, now=now, clock=clock, cancel=cancel,
                                seen=seen, titles=titles, pick=pick, sleep=sleep)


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


def run_check(profile, key, adapter, fetch, now=None, cancel=None, browser=False):
    """Check one provider and store the answer. A site that asked us to wait is not asked before that; the stored record stays. -> record"""
    old = load(profile).get(key, {})
    if asked_until(profile, key, old, now):
        return old
    seen, asked, pick = [], [], None
    folder = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
    label = sample_for(adapter)[0]
    import test_titles
    if label:
        pick = test_titles.choose(folder, 'debrid:' + key, label, titles_for(label))
    record = None
    browser_transport = False
    if key == 'uindex':
        import browser_page_results
        import browser_native_bridge
        if browser and browser_native_bridge.existing(profile) is not None:
            browser_transport = True
            import torrent_gate
            fetch = browser_native_bridge.routed_fetch(profile, fetch, cancel, torrent_gate.may_search)
        else:
            record = browser_page_results.check_record(profile, now=now, cancel=cancel)
    if record is None:
        record = check(adapter, fetch, now=now, seen=seen, titles=asked, pick=pick, **({'cancel': cancel} if cancel is not None else {}))
    if browser_transport:
        record.update(browser_native=True, network_comparison_eligible=False)
    try:
        import link_history
        link_history.note(link_history.folder_of(profile), seen, key)
    except Exception:
        pass
    if (cancel and cancel()) or record.get('kind') == 'canceled':
        return old
    data = load(profile)
    record = dict(data.get(key, {}), **record)  # preserve dl_off and other additive saved fields
    record.pop('starter', None)                 # checked here: no longer the result that came with the build (provider_starter)
    record['off'] = is_off(data.get(key, {}), key)
    import title_log
    used = {str(row[0]) for row in asked}
    test_titles.remember(folder, label, [v for v in pick or () if str(v.get('tmdb')) in used])
    if title_log.record(folder, 'debrid:' + key, asked, record['at']):
        record['hint'] = title_log.HINT
    data[key] = record
    save(profile, data)
    proof = record.get('evidence') or {}
    if (record.get('check_version') == 2 and proof.get('reader') == 'working'
            and (proof.get('search') == 'working' or proof.get('coverage') == 'matched')):
        import proven_addresses
        import provider_addresses
        for origin in record.get('verified_origins') or []:
            target, via = origin.get('origin', ''), origin.get('from', '')
            if provider_addresses.valid(key, target):
                proven_addresses.note_evidence(folder, 'p2p:' + key, target, via, now=record['at'])
                if via and via != target:
                    provider_addresses.remember(key, profile, {'status': 'new-address-found', 'origin': target, 'evidence': 'redirect'})
    import source_contract
    import provider_upstreams
    provider_upstreams.Registry(profile).observe(key, record.get('origin_sites') or [])
    if record.get('wait_until'):
        health_of(profile).record(key, source_contract.REFUSED, max(1, record['wait_until'] - record['at']))      # searches wait too
    elif record['state'] in ('working', 'unmatched'):
        health_of(profile).record(key, source_contract.OK)                 # it answered: any rest it had is over
    return record


def repair(profile, key, adapter, fetch, now=None, cancel=None):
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
    record = run_check(profile, key, adapter, fetch, now=now, cancel=cancel)
    if cancel and cancel() and not record.get('at'):
        save(profile, dict(load(profile), **{key: old}))      # stopped part way: what was known comes back
        return 0, old
    return 0, record


def set_up(profile, key):
    import provider_addresses
    return bool(provider_addresses.configuration(profile).get(key))


def rows(profile):
    """One dict per provider in page order: key, name, group, off, state (working / broken / blocked / failed / unchecked / off), check, record."""
    stored = load(profile)
    import provider_recovery
    import title_log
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
            if key in NEEDS_SETUP and not set_up(profile, key):
                state = 'setup'
            state = title_log.shown(state, record) if record.get('check_version') != 2 else state
            out.append({'key': key, 'name': name_of(key), 'group': heading, 'off': off, 'state': 'off' if off else state, 'check': state, 'record': record, 'recovery': latest.get(key),
                        'wait': max(health.asked(key, now), record.get('wait_until') or 0 if (record.get('wait_until') or 0) > now else 0)})
    return out


def totals(listed):
    on = [r for r in listed if not r['off']]
    return {'all': len(listed), 'working': sum(1 for r in on if r['state'] == 'working'),
            'attention': sum(1 for r in on if r['state'] in ('broken', 'blocked', 'failed', 'setup')),
            'unchecked': sum(1 for r in on if r['state'] == 'unchecked'), 'off': len(listed) - len(on), 'listing': 0}


def file_stamp(profile):
    return path(profile)

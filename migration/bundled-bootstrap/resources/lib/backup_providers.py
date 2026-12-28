"""The backup add-ons (POV, Otaku, Prism) as providers on Settings > Providers (Sir, 2026-12-27): an on/off switch, a saved Check and Repair.

Off means provider_fallback never asks that add-on: not to search, not to resolve a link (backup-providers.json; a file that cannot be read counts as all off).
A Check runs only when the person presses it, behind the same P2P / VPN gate as the torrent sites. It searches for one well-known title through the add-on's own
worker and stops: nothing is played, queued or resolved. `profile` is Kodi's userdata folder (special://profile/), as for stream_providers."""
import json
import os
import time

from reimagined_words import t

FILE = 'backup-providers.json'
KEYS = ('pov', 'otaku', 'prism')      # the order the chain asks them (provider_fallback.PROVIDERS)
NAMES = {'pov': 'POV', 'otaku': 'Otaku', 'prism': 'Prism'}
# Sites the backup add-ons search that our own 22 do not: listed on the page, never searched by us (Sir, 2026-12-27). (key, name, the add-ons that really ask it,
# the first one's page opens.) Prism's provider pack turns all of them on; Otaku asks AnimeTosho too. POV has some of them, switched off as it comes, so it is not named.
BRINGS = (('animetosho', 'AnimeTosho', ('prism', 'otaku')), ('mediafusion', 'MediaFusion', ('prism',)), ('therarbg', 'TheRARBG', ('prism',)),
          ('torrentfunk', 'TorrentFunk', ('prism',)), ('dmm', 'DMM', ('prism',)), ('magnetdl', 'MagnetDL', ('prism',)), ('showrss', 'ShowRSS', ('prism',)),
          ('nekobt', 'NekoBT', ('prism',)), ('tsukihime', 'TsukiHime', ('prism',)), ('subsplease', 'SubsPlease', ('prism',)), ('tokyotosho', 'TokyoTosho', ('prism',)))
CHECK_SECONDS = 30
BLOCKED = (401, 403, 429, 451)


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE) if profile else ''


def _profile(profile):
    if profile:
        return profile
    try:
        import own_providers
        return own_providers.profile_dir()
    except Exception:      # noqa: BLE001
        return ''


def _read(profile):
    """{key: record}; {} when nothing was saved; None when a saved file cannot be read."""
    where = path(profile)
    if not where:
        return {}
    for _attempt in (1, 2, 3):
        try:
            with open(where, encoding='utf-8') as handle:
                data = json.load(handle)
            return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else None
        except FileNotFoundError:
            return {}
        except PermissionError:      # Windows refuses a read for a moment while the file is being replaced
            time.sleep(.01)
        except (OSError, ValueError):
            return None
    return None


def load(profile):
    return _read(profile) or {}


def save(profile, data):
    from file_lock import replace
    where = path(profile)
    if not where:
        return
    os.makedirs(os.path.dirname(where), exist_ok=True)
    with open(where + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    replace(where + '.tmp', where)


def off_keys(profile=None):
    data = _read(_profile(profile))
    return set(KEYS) if data is None else {k for k in KEYS if data.get(k, {}).get('off')}


def is_on(key, profile=None):
    return key not in off_keys(profile)


def set_off(profile, key, off):
    data = _read(profile)
    if data is None:      # unreadable: everything counted as off, so the others stay off; only the one switched changes
        data = {k: {'off': True} for k in KEYS}
    data.setdefault(key, {})['off'] = bool(off)
    save(profile, data)


def sample_for(key):
    """(label, request): the same public test titles the torrent sites are checked with. Otaku only does anime episodes."""
    import own_pipeline
    import stream_providers
    label = 'anime' if key == 'otaku' else 'movie'
    request = dict(own_pipeline.request_from_params(dict(dict(stream_providers.SAMPLES)[label])) or {})
    request.update(purpose='download', profile={})      # what the chain asks them for
    request.pop('integrated_stream', None)
    return label, request


def check(profile, key, transport=None, now=None, clock=time.monotonic):
    """One manual check of one backup add-on. -> (why, record): why is a sentence when nothing was sent (and nothing is stored), else ''. Never raises.
    state: 'working' (it gave a source for the test title), 'broken' (it answered but gave none), 'blocked' (a site refused), 'failed' (anything else)."""
    import provider_fallback
    import source_contract
    import torrent_gate
    now = time.time() if now is None else now
    old = load(profile).get(key, {})
    if not is_on(key, profile):
        return t('It is off, so it is not asked.'), old
    if waiting(profile, key, old, now):
        return '', old
    if not torrent_gate.may_search():      # asked again for every add-on: the VPN can go between two of them
        return t('Nothing has been sent.'), old
    record = {'at': int(now), 'state': 'failed', 'found': 0, 'first': 0.0, 'sample': '', 'reason': '', 'http': 0}
    try:
        transport = transport or provider_fallback.KodiTransport(profile=profile)
        if not transport.available(key):
            record['kind'] = 'unconfigured'
        else:
            record['sample'], request = sample_for(key)
            began = clock()
            found = provider_fallback.verified(transport.search(key, request, provider_fallback.time.monotonic() + CHECK_SECONDS, None), request, key)
            record['found'] = len(found)
            record['state'] = 'working' if found else 'broken'
            if found:
                record['first'] = round(clock() - began, 1)
    except Exception as error:      # noqa: BLE001
        import source_health
        import stream_providers
        record['reason'], record['http'] = stream_providers.reason_of(error)
        record['state'] = 'blocked' if record['http'] in BLOCKED else 'failed'
        record['kind'] = source_contract.classify(error)
        wait = source_health.retry_after(error)
        if wait:
            record['wait_until'] = int(now + wait)
    data = load(profile)
    record['off'] = bool(data.get(key, {}).get('off'))
    data[key] = record
    save(profile, data)
    import stream_providers
    if record['state'] == 'working':
        stream_providers.health_of(profile).record(key, source_contract.OK)      # it answered: any rest it had is over
    elif record.get('wait_until'):
        stream_providers.health_of(profile).record(key, source_contract.REFUSED, max(1, record['wait_until'] - record['at']))
    return '', record


def waiting(profile, key, record=None, now=None):
    """Until when a site asked the add-on to wait (the last check's answer, or a search's); 0 when it did not."""
    import stream_providers
    record = load(profile).get(key, {}) if record is None else record
    return stream_providers.asked_until(profile, key, record, now)


def repair(profile, key, transport=None, now=None):
    """Clear our own resting state and the stale saved result, then check once. A wait a site asked for is kept."""
    import stream_providers
    old = load(profile).get(key, {})
    if not is_on(key, profile):
        return t('It is off, so it is not asked.'), old
    if waiting(profile, key, old, now) or not stream_providers.health_of(profile).forget(key):
        return '', old
    data = load(profile)
    data[key] = {'off': data[key]['off']} if 'off' in data.get(key, {}) else {}
    save(profile, data)
    return check(profile, key, transport=transport, now=now)


def listed_rows(profile):
    """The rows that only show what the add-ons bring: no switch, no check, off when every add-on that asks the site is off."""
    off_now = off_keys(profile)
    return [{'key': key, 'name': name, 'group': 'Sources they bring', 'backup': True, 'shown': True, 'through': through, 'page': through[0],
             'off': all(a in off_now for a in through), 'state': 'off' if all(a in off_now for a in through) else 'listed', 'check': '', 'record': {},
             'recovery': None, 'wait': 0} for key, name, through in BRINGS]


def rows(profile, now=None):
    """One dict per add-on in chain order, shaped like stream_providers.rows."""
    import stream_providers
    now = time.time() if now is None else now
    stored, off_now = load(profile), off_keys(profile)
    health = stream_providers.health_of(profile)
    out = []
    for key in KEYS:
        record = dict(stored.get(key) or {})
        off = key in off_now
        state = record.get('state', 'failed') if record.get('at') else 'unchecked'
        wait = max(health.asked(key, now), record.get('wait_until') or 0 if (record.get('wait_until') or 0) > now else 0)
        out.append({'key': key, 'name': NAMES[key], 'group': 'Backup add-ons', 'backup': True, 'off': off, 'state': 'off' if off else state, 'check': state,
                    'record': record, 'recovery': None, 'wait': wait})
    return out

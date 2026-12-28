"""The four free hosted-file providers as Settings > Providers shows them: the on/off switch and the last check the owner started (board settings-23, Sir, 2026-12-27).

* Off means never asked: hosted_sources (4KHDHub), archive_sources.scan (Internet Archive) and stremio_source.scan (Sootio, 111477) each ask is_on() before their first request.
* A check is manual only, asks for one public-domain film, and runs only when the app itself would be allowed to ask that provider (free_http's rules, unchanged).
* A wait a site asked for, or a rest after its check page, is kept: nothing is sent before it is over.

`folder` / `profile` is always the app's data folder (addon_data/service.kodi.ios.bootstrap); None means the running app's own. Pure Python."""
import json
import os
import time

from reimagined_words import t

FILE = 'hosted-providers.json'
KEYS = ('4khdhub', 'archive', 'sootio', '111477')      # the order they are tried in
NAMES = {'4khdhub': '4KHDHub', 'archive': 'Internet Archive', 'sootio': 'Sootio', '111477': '111477'}
KINDS = {'4khdhub': 'Website', 'archive': 'Open library', 'sootio': 'Service', '111477': 'Service'}
ONE_SOURCE = ('4khdhub', 'archive')      # the two services read places nobody tells us about: never counted as sources
SAMPLE = {'type': 'movie', 'title': 'Night of the Living Dead', 'year': '1968', 'tmdb': '10331', 'imdb': 'tt0063350'}      # public domain
CHECK_SECONDS = 30
BLOCKED = (401, 403, 429)


def _folder(profile):
    import free_http
    return free_http.data_folder(profile)


def path(profile=None):
    folder = _folder(profile)
    return os.path.join(folder, FILE) if folder else ''


def _read(profile):
    """{key: record}; {} when nothing was saved; None when a saved file cannot be read."""
    where = path(profile)
    if not where:
        return {}
    for attempt in (1, 2, 3):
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


def load(profile=None):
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
    """The providers that are off. A saved file that cannot be read counts as all off: an off provider is never asked by mistake."""
    data = _read(profile)
    return set(KEYS) if data is None else {k for k in KEYS if data.get(k, {}).get('off')}


def is_on(key, profile=None):
    return key not in off_keys(profile)


def all_off(profile=None):
    return off_keys(profile) >= set(KEYS)


def set_off(profile, key, off):
    data = _read(profile)
    if data is None:      # unreadable: everything counted as off, so the others stay off; only the one switched changes
        data = {k: {'off': True} for k in KEYS}
    data.setdefault(key, {})['off'] = bool(off)
    save(profile, data)


def not_asked_because(key, profile=None):
    """'' when the app would ask this provider as things stand now, else one plain sentence why not. The same rules a search follows."""
    import free_http
    if not is_on(key, profile):
        return t('It is off, so it is not asked.')
    if free_http.p2p_state(profile) == 'unknown':
        return t('Kodi cannot tell how P2P is set, so nothing was sent.')
    if key in ONE_SOURCE:
        return '' if free_http.debrid_state(profile) != 'unknown' else t('Kodi cannot tell whether a debrid service is signed in, so nothing was sent.')
    signed = free_http.literal_sign_in(profile)
    if signed == 'unknown':
        return t('Kodi cannot tell whether a debrid service is signed in, so nothing was sent.')
    if signed == 'signed_in':
        return t('%s is asked only when no debrid service is signed in.') % NAMES[key]
    if key == 'sootio' and free_http.p2p_state(profile) == 'on':
        return t('Sootio is asked only with P2P off.')
    return ''


def waiting(record, now=None):
    """Until when nothing may be sent, or 0."""
    now = time.time() if now is None else now
    until = (record or {}).get('until') or 0
    return until if until > now else 0


def _endpoint(key):
    import stremio_source
    return stremio_source.CANDIDATE if key == 'sootio' else stremio_source.stremio_111477.ENDPOINT


def _ask(key, request, profile, fetch, clock, notes):
    """-> (files found, state when nothing was, seconds to rest)."""
    import hosted_sources as hs
    say = lambda text: None
    if key == '4khdhub':
        base = hs.site_base(fetch)      # the address in use: a check never forces a new search for another one
        if not base:
            return 0, 'failed', 0
        try:
            found = hs._read_site(base, hs.wanted(request), fetch, None, clock() + CHECK_SECONDS, clock, say)
        except hs.Refused:
            return 0, 'resting', hs.REST_SECONDS
        except (hs.Moved, hs.Stop):
            return 0, 'failed', 0
        return (1, 'working', 0) if found else (0, 'broken', 0)
    if key == 'archive':
        import archive_sources
        found = archive_sources.scan(request, fetch=fetch, clock=clock, seconds=CHECK_SECONDS, gate=True, profile=profile)
        return (1, 'working', 0) if found else (0, 'broken', 0)
    import stremio_source
    endpoint = _endpoint(key)
    store = stremio_source.state_path(profile)
    rest = stremio_source.saved_rest(store, endpoint[0])
    if rest:
        return 0, 'resting', rest
    found = stremio_source.scan(request, endpoints=(endpoint,), fetch=fetch, clock=clock, deadline=clock() + CHECK_SECONDS, profile=profile, notes=notes)
    if found:
        return len(found), 'working', 0
    rest = stremio_source.saved_rest(store, endpoint[0])
    return 0, 'resting' if rest else 'broken', rest


def check(profile, key, fetch=None, now=None, clock=time.monotonic):
    """One check the owner asked for. -> (why nothing was sent or '', the stored record). Never raises."""
    import hosted_sources as hs
    import own_pipeline
    now = time.time() if now is None else now
    old = load(profile).get(key, {})
    why = not_asked_because(key, profile)
    if why or waiting(old, now):
        return why, old
    inner = fetch or hs.default_fetch
    seen = []

    def watched(url, **options):
        response = inner(url, **options)
        seen.append(response.get('status') or 0)
        return response
    request = own_pipeline.request_from_params(dict(SAMPLE))
    notes = {}
    began = clock()
    try:
        found, state, rest = _ask(key, request, profile, watched, clock, notes)
    except Exception:      # noqa: BLE001
        found, state, rest = 0, 'failed', 0
    if notes.get('vpn_refused'):
        state = 'vpn'
    elif state in ('broken', 'failed') and any(s in BLOCKED for s in seen):
        state = 'blocked'
    elif state == 'broken' and seen and not any(seen):
        state = 'failed'
    record = {'at': int(now), 'state': state, 'found': found, 'first': round(clock() - began, 1) if found else 0.0, 'title': SAMPLE['title']}
    if rest:
        record['until'] = int(now + rest)
    data = load(profile)
    if data.get(key, {}).get('off'):
        record['off'] = True
    data[key] = record
    save(profile, data)
    return '', record


def repair(profile, key, fetch=None, now=None):
    """Repair: drop the stale saved result and check once. A wait stays, and no other address is looked for. -> (why nothing was sent or '', record)."""
    old = load(profile).get(key, {})
    if waiting(old, now) or not_asked_because(key, profile):
        return not_asked_because(key, profile), old
    data = load(profile)
    data[key] = {'off': True} if old.get('off') else {}
    save(profile, data)
    return check(profile, key, fetch=fetch, now=now)


def rows(profile=None, now=None):
    """One dict per provider, in the order they are tried: key, name, kind, off, state, record, wait."""
    stored, off, now = load(profile), off_keys(profile), time.time() if now is None else now
    out = []
    for key in KEYS:
        record = stored.get(key) or {}
        state = record.get('state', 'failed') if record.get('at') else 'unchecked'
        out.append({'key': key, 'name': NAMES[key], 'kind': KINDS[key], 'off': key in off, 'state': 'off' if key in off else state, 'check': state, 'record': record,
                    'wait': waiting(record, now)})
    return out

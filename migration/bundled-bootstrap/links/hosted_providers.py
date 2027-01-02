"""Free hosted-file sources and the Sootio service control in Settings > Providers.

* Off means never asked: hosted_sources (4KHDHub), archive_sources.scan (Internet Archive) and stremio_source.scan (Sootio, 111477) each ask is_on() before their first request.
* A check (Sir's button, and once after an update) asks for up to three titles that suit the site, and runs only when the app itself would be allowed to ask that provider (free_http's rules, unchanged).
* A wait a site asked for, or a rest after its check page, is kept: nothing is sent before it is over.

`folder` / `profile` is always the app's data folder (addon_data/service.kodi.ios.bootstrap); None means the running app's own. Pure Python."""
import json
import os
import time
import tempfile

from reimagined_words import t
import sootio_http

FILE = 'hosted-providers.json'
KEYS = ('4khdhub', 'archive', 'sootio', '111477')      # stable display order; Windows playback prioritizes 111477 within the add-on fallback
NAMES = {'4khdhub': '4KHDHub', 'archive': 'Internet Archive', 'sootio': 'Sootio', '111477': '111477'}
KINDS = {'4khdhub': 'Website', 'archive': 'Open library', 'sootio': 'Service', '111477': 'Service'}
HTTP_KEYS = tuple(sootio_http.hosted_key(key) for key, _, _ in sootio_http.PROVIDERS)
EXTRA_HTTP = tuple(key for key in HTTP_KEYS if key not in KEYS)
KEYS += EXTRA_HTTP
NAMES.update({sootio_http.hosted_key(key): label for key, label, _ in sootio_http.PROVIDERS})
KINDS.update({key: 'Via Sootio' for key in EXTRA_HTTP})
ONE_SOURCE = ('4khdhub', 'archive')      # the two services read places nobody tells us about: never counted as sources
SAMPLE = {'type': 'movie', 'title': 'Night of the Living Dead', 'year': '1968', 'tmdb': '10331', 'imdb': 'tt0063350'}      # public domain
FILMS = (SAMPLE, {'type': 'movie', 'title': 'His Girl Friday', 'year': '1940', 'tmdb': '3085', 'imdb': 'tt0032599'},       # the Internet Archive: public domain only
         {'type': 'movie', 'title': 'Charade', 'year': '1963', 'tmdb': '4808', 'imdb': 'tt0056923'})
POPULAR = ({'type': 'movie', 'title': 'Dune', 'year': '2021', 'tmdb': '438631', 'imdb': 'tt1160419'},      # the other three: what people really ask them for
           {'type': 'episode', 'title': 'Stranger Things', 'year': '2016', 'tmdb': '66732', 'imdb': 'tt4574334', 'season': '1', 'episode': '1'},
           {'type': 'movie', 'title': 'Oppenheimer', 'year': '2023', 'tmdb': '872585', 'imdb': 'tt15398776'})


def titles_of(key):
    """The titles one check tries in turn: ones the site can have."""
    return FILMS if key == 'archive' else POPULAR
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
    temporary = ''
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=os.path.dirname(where),
                                         prefix=FILE + '.', suffix='.tmp', delete=False) as handle:
            temporary = handle.name
            json.dump(data, handle, separators=(',', ':'))
        replace(temporary, where)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)


def _update(profile, key, change):
    """Merge one record under the same cross-process lock used by every writer."""
    from file_lock import exclusive
    where = path(profile)
    if not where:
        return
    os.makedirs(os.path.dirname(where), exist_ok=True)
    with exclusive(where + '.lock'):
        data = _read(profile)
        if data is None:
            data = {k: {'off': True} for k in KEYS}
        old = data.get(key, {})
        data[key] = change(dict(old))
        if (data[key].get('at') or 0) > (old.get('at') or 0):      # a repair stopped half way puts the older one back, with its mark
            data[key].pop('starter', None)      # checked here: no longer the result that came with the build (provider_starter)
        save(profile, data)


def off_keys(profile=None):
    """The providers that are off. A saved file that cannot be read counts as all off: an off provider is never asked by mistake."""
    data = _read(profile)
    return set(KEYS) if data is None else {k for k in KEYS if data.get(k, {}).get('off')}


def is_on(key, profile=None):
    off = off_keys(profile)
    return key not in off and not (key in EXTRA_HTTP and 'sootio' in off)


def all_off(profile=None):
    off = off_keys(profile)
    return {'4khdhub', 'archive', '111477'} <= off and ('sootio' in off or set(HTTP_KEYS) <= off)


def set_off(profile, key, off):
    _update(profile, key, lambda old: dict(old, off=bool(off)))
    try:      # the Download buttons of a film and an episode follow at once
        import p2p_switch
        p2p_switch.show_download(_folder(profile))
    except Exception:      # noqa: BLE001 - the service looks again within seconds
        pass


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
    return ''


def waiting(record, now=None):
    """Until when nothing may be sent, or 0."""
    now = time.time() if now is None else now
    until = (record or {}).get('until') or 0
    return until if until > now else 0


def rest_until(profile, key, record=None, now=None):
    """Until when nothing is sent to this source, or 0: by its own record, or by what a play was told (stremio_source keeps that in a file of its own, and this page did not
    know it: a site that had used up its day still said "Working")."""
    now = time.time() if now is None else now
    until = waiting(record, now)
    if key == '111477':
        try:
            import stremio_source
            left = stremio_source.saved_rest(stremio_source.state_path(profile), stremio_source.stremio_111477.ENDPOINT[0])
            until = max(until, now + left if left else 0)
        except Exception as error:      # noqa: BLE001
            __import__('quiet').note('hosted rest', error)
    return until


def day_used_up(key, until):
    """Is this rest the site's own number of requests for the day (stremio_source.used_up)? It ends one minute after midnight, world time."""
    return key == '111477' and bool(until) and abs(until % 86400 - 60) < 5


def note_file_wait(profile, key, seconds):
    """A source's file host asked for a wait; keep every existing saved field."""
    if key not in KEYS:
        return
    now = time.time()
    _update(profile, key, lambda old: dict(old, at=old.get('at') or int(now),
        state=old.get('state') or 'waiting', file_host_wait=True,
        until=max(old.get('until') or 0, int(now + min(86400, max(1, seconds))))))


def _endpoint(key, profile=None, via_sootio=False):
    import stremio_source
    if key == 'sootio' or key in EXTRA_HTTP or via_sootio:
        import hosted_service_address
        enabled = sootio_http.enabled(profile) if key == 'sootio' else [sootio_http.upstream_for_hosted(key)]
        options = {'site': 'sootio', 'allowed_upstreams': enabled, 'filter_non_feature': True}
        if key != 'sootio':
            options['source_key'] = key
        return (hosted_service_address.base(profile), sootio_http.configuration(enabled), options)
    return stremio_source.stremio_111477.ENDPOINT


KEPT_FREE = 4      # requests of the shared allowance (stremio_source.Budget) that the app's own checks leave to the person


def room_for_own_check(profile, key):
    """False while a check that nobody asked for could take the last requests of the add-on's address. Most sites are read through one address with ten requests in ten minutes; after an
    install the round of own checks used all ten, and the next Play said "No hosted file found" without asking (seen 2026-12-31)."""
    import stremio_source
    base = _endpoint(key, profile, via_sootio=key in ('4khdhub', 'archive'))[0]
    left = stremio_source.requests_left(stremio_source.state_path(profile), base, stremio_source.budget_for(base))
    return left >= KEPT_FREE + len(titles_of(key))


def _ask_native(key, request, profile, fetch, clock, notes, seconds=CHECK_SECONDS, cancel=None):
    """-> (files found, state when nothing was, seconds to rest)."""
    import hosted_sources as hs
    say = lambda text: None
    if key == '4khdhub':
        until = clock() + seconds
        fetch = hs.bounded_fetch(fetch, cancel, until, clock)
        base = hs.site_base(fetch)      # the address in use: a check never forces a new search for another one
        if not base:
            return 0, 'failed', 0
        try:
            found = hs._read_site(base, hs.wanted(request), fetch, cancel, until, clock, say)
        except hs.Refused:
            return 0, 'resting', hs.REST_SECONDS
        except (hs.Moved, hs.Stop):
            return 0, 'failed', 0
        if found:
            hs.remember(profile, [dict(found, site=key)])
        return (1, 'working', 0) if found else (0, 'broken', 0)
    if key == 'archive':
        import archive_sources
        found = archive_sources.scan(request, fetch=fetch, clock=clock, seconds=seconds, gate=True, profile=profile, cancel=cancel)
        if found:
            hs.remember(profile, [dict(found, site=key)])
        return (1, 'working', 0) if found else (0, 'broken', 0)
    import stremio_source
    endpoint = _endpoint(key, profile)
    return _ask_endpoint(key, endpoint, request, profile, fetch, clock, notes, seconds, cancel)


def _ask_endpoint(key, endpoint, request, profile, fetch, clock, notes, seconds, cancel):
    import stremio_source
    import hosted_sources as hs
    store = stremio_source.state_path(profile)
    rest = stremio_source.saved_rest(store, endpoint[0])
    source_key = endpoint[2].get('source_key') if len(endpoint) > 2 else ''
    if source_key:
        upstream = sootio_http.upstream_for_hosted(source_key)
        rest = max(rest, stremio_source.saved_rest(store, sootio_http.limit_key(endpoint[0], upstream)))
    if rest:
        return 0, 'resting', rest
    budget = stremio_source.budget_for(endpoint[0])
    if not stremio_source.has_budget(store, endpoint[0], budget):
        notes['client_budget'] = True
        return 0, 'waiting', budget.window
    found = stremio_source.scan(request, endpoints=(endpoint,), fetch=fetch, clock=clock, deadline=clock() + seconds, profile=profile, notes=notes, cancel=cancel)
    if found:
        hs.remember(profile, [dict(row, site=key) for row in found])
        return len(found), 'working', 0
    rest = stremio_source.saved_rest(store, endpoint[0])
    return 0, 'resting' if rest else 'broken', rest


def _ask(key, request, profile, fetch, clock, notes, seconds=CHECK_SECONDS, cancel=None):
    """Existing native providers also try their isolated Sootio path if needed."""
    until = clock() + seconds
    primary = _ask_native(key, request, profile, fetch, clock, notes, seconds, cancel)
    if (key not in ('4khdhub', 'archive', '111477') or primary[1] == 'working'
            or (cancel and cancel()) or until - clock() <= 2 or not is_on('sootio', profile)):
        return primary
    import free_http
    if free_http.http_only_check(profile)[0] != free_http.OK:
        return primary
    notes['native_state'] = primary[1]
    extra = _ask_endpoint(key, _endpoint(key, profile, via_sootio=True), request, profile, fetch,
                          clock, notes, until - clock(), cancel)
    return extra if extra[1] == 'working' else primary


def step_of(url, options, title_page):
    """Which of 4KHDHub's steps a request is: search, title, gate, button or file-host. No address is kept or logged."""
    import pixeldrain
    if options.get('byte_range') or pixeldrain.is_pixeldrain(url):
        return 'file-host'
    if '/?s=' in url:
        return 'search'
    referer = (options.get('headers') or {}).get('Referer')
    if not referer:
        return 'title'
    return 'gate' if referer == title_page else 'button'


def verdict_of(key, state, kind, seen):
    """check_verdict's word for a free-files check; '' when it worked or was cut short."""
    import check_verdict
    if state in ('vpn', 'blocked', 'resting'):
        return check_verdict.REFUSES
    if state == 'working' or kind:
        return ''
    if seen and (not any(seen) or max(seen) >= 500):
        return check_verdict.NO_ANSWER
    if state == 'broken':
        return check_verdict.CHANGED if seen and set(seen) <= {404, 410} else check_verdict.NO_MATCH
    return check_verdict.CHANGED if seen else ''      # it answered, and the search could not use the answer


def check(profile, key, fetch=None, now=None, clock=time.monotonic, stop=None, seconds=CHECK_SECONDS):
    """One check the owner asked for. -> (why nothing was sent or '', the stored record). Never raises."""
    import hosted_sources as hs
    import own_pipeline
    now = time.time() if now is None else now
    old = load(profile).get(key, {})
    why = not_asked_because(key, profile)
    if why or rest_until(profile, key, old, now):
        return why, old
    inner = fetch or hs.default_fetch
    seen, refused, page = [], [], ['']      # refused: (step, number) of 4KHDHub's refusals, to tell its own pages from a file host

    def watched(url, **options):
        response = inner(url, **options)
        status = response.get('status') or 0
        seen.append(status)
        if key == '4khdhub':
            step = step_of(url, options, page[0])
            if step == 'title':
                page[0] = url
            if status in BLOCKED:
                refused.append((step, status))
        return response
    began = clock()                  # CHECK_SECONDS is for the whole check, not for each film
    inner = hs.bounded_fetch(inner, stop, began + seconds, clock)
    titles = titles_of(key)
    if key != 'archive' and fetch is None:      # the Archive stays with its public domain films
        import test_titles
        where, films = _folder(profile), tuple(v for v in titles if v['type'] == 'movie')
        first = tuple(test_titles.choose(where, 'hosted:' + key, 'movie', films)[:2])
        titles = (first + tuple(v for v in titles if v not in first))[:len(titles)]
        test_titles.remember(where, 'movie', first)
    asked = []
    found, state, rest, kind, tried, title, what = 0, 'failed', 0, '', 0, titles[0]['title'], titles[0]['type']
    for film in titles:
        if stop and stop():
            return '', old
        if tried:
            if stop and stop():
                return '', old       # stopped part way: what was known stays
            if clock() - began >= seconds:
                state, kind = 'failed', 'time-limit'
                break
        if tried and fetch is None:      # a pause between titles too
            import stream_providers
            began += stream_providers.TITLE_PAUSE
            time.sleep(stream_providers.TITLE_PAUSE)
        del seen[:]
        del refused[:]
        notes = {}
        tried, title, what = tried + 1, film['title'], film['type']
        try:
            found, state, rest = _ask(key, own_pipeline.request_from_params(dict(film)), profile, watched, clock, notes, max(.001, seconds - (clock() - began)), cancel=stop)
        except Exception:      # noqa: BLE001
            found, state, rest = 0, 'failed', 0
        file_host = bool(refused) and all(step == 'file-host' for step, _ in refused)      # the site answered; one file's host did not
        if notes.get('vpn_refused'):
            state = 'vpn'
        elif notes.get('client_budget') and not found:
            kind = 'request-budget'
            state, rest = 'waiting', rest or 600
        elif file_host and state == 'broken':
            break      # said as 'no match', and nothing more is asked
        elif state in ('broken', 'failed') and any(s in BLOCKED for s in seen):
            state = 'blocked'
        elif state == 'broken' and seen and not any(seen):
            state = 'failed'
        if state in ('working', 'broken'):       # it answered for this title (title_log.py)
            asked.append((film.get('tmdb'), film['type'], found))
        if state != 'broken':        # the next film only when the site answered and had nothing
            if state == 'failed' and tried > 1:
                kind = 'cut-short'
            break
        if clock() - began >= seconds:
            state, kind = 'failed', 'time-limit'
            break
    if stop and stop():
        return '', old
    record = {'at': int(now), 'state': state, 'found': found, 'first': round(clock() - began, 1) if found else 0.0, 'title': title, 'type': what, 'tried': tried, 'kind': kind, 'until': int(now + rest) if rest else 0}
    if kind:
        record['kind'] = kind
    record['evidence'] = {'http': max(seen) if seen else 0, 'seconds': round(clock() - began, 1), 'tried': tried}
    if notes.get('sootio_http'):
        record['evidence']['sootio_http'] = notes['sootio_http']
    if notes.get('client_budget'):
        record['evidence'].update(client_budget=True, certainty='PROVEN')
    if refused:
        record['evidence'].update(step=refused[-1][0], http=refused[-1][1])
        if all(step == 'file-host' for step, _ in refused):
            record['evidence'].update(provider_answered=True, file_host_refused=True, certainty='PROVEN')
    record['verdict'] = verdict_of(key, state, kind, seen)
    if rest:
        record['until'] = int(now + rest)
    if state == 'working' and key == '4khdhub':
        import proven_addresses
        proven_addresses.note(profile, 'free:4khdhub', hs.site_base(inner), now)
    import title_log
    if title_log.record(_folder(profile), 'hosted:' + key, asked, now):
        record['hint'] = title_log.HINT
    def complete(current):
        result = dict(current, **record)
        if 'off' in current:
            result['off'] = current['off']
        if current.get('file_host_wait') and waiting(current):
            result['until'] = max(result.get('until') or 0, current.get('until') or 0)
        return result
    _update(profile, key, complete)
    return '', record


def repair(profile, key, fetch=None, now=None, stop=None):
    """Recheck with reviewed service-address refresh; preserve fields and waits."""
    old = load(profile).get(key, {})
    if rest_until(profile, key, old, now) or not_asked_because(key, profile):
        return not_asked_because(key, profile), old
    if stop and stop():
        return '', old
    began, evidence = time.monotonic(), None
    if key == 'sootio' or key in EXTRA_HTTP:
        import hosted_service_address
        import hosted_sources
        import stremio_source
        base = hosted_service_address.base(profile)
        rest = stremio_source.saved_rest(stremio_source.state_path(profile), base)
        if key in EXTRA_HTTP:
            rest = max(rest, stremio_source.saved_rest(stremio_source.state_path(profile),
                sootio_http.limit_key(base, sootio_http.upstream_for_hosted(key))))
        if rest:
            note_file_wait(profile, key, rest)
            return '', load(profile).get(key, old)
        until = began + 6
        bounded = hosted_sources.bounded_fetch(fetch or hosted_sources.default_fetch, stop, until)
        try:
            evidence = hosted_service_address.refresh(profile, bounded, cancel=stop, until=until)
        except hosted_sources.Stop:
            evidence = {'status': 'time-limit', 'http': 0}
        if stop and stop():
            return '', old
        if evidence.get('status') in ('refused', 'address-review-needed', 'manifest-refused'):
            moment = time.time() if now is None else now
            record = dict(old, at=old.get('at') or int(moment), state=old.get('state') or 'blocked',
                          verdict=old.get('verdict') or 'refuses', repair_at=int(moment), repair_outcome='not-trusted',
                          until=int(moment + evidence.get('retry_after', 900)), address_repair=evidence)
            _update(profile, key, lambda current: dict(dict(current, **record), off=current.get('off', False)))
            return '', record
    why, record = check(profile, key, fetch=fetch, now=now, stop=stop,
                        seconds=max(.001, CHECK_SECONDS - (time.monotonic() - began)))
    if stop and stop():
        _update(profile, key, lambda current: dict(old, **({'off': current['off']} if 'off' in current else {})))
        return '', old
    if evidence is not None:
        outcome = 'repaired' if evidence.get('status') == 'service-reachable' else 'failed'
        moment = time.time() if now is None else now
        record = dict(record, address_repair=evidence, repair_outcome=outcome, repair_at=moment)
        _update(profile, key, lambda current: dict(current, address_repair=evidence, repair_outcome=outcome, repair_at=moment))
    else:
        outcome = 'repaired' if record.get('state') == 'working' else 'failed'
        moment = time.time() if now is None else now
        record = dict(record, repair_outcome=outcome, repair_at=moment)
        _update(profile, key, lambda current: dict(current, repair_outcome=outcome, repair_at=moment))
    if stop and stop() and not record.get('at'):
        return why, old
    return why, record


def rows(profile=None, now=None):
    """One dict per provider in stable display order: key, name, kind, off, state, record, wait."""
    stored, off, now = load(profile), off_keys(profile), time.time() if now is None else now
    out = []
    for key in KEYS:
        record = stored.get(key) or {}
        import title_log
        state = title_log.shown(record.get('state', 'failed') if record.get('at') else 'unchecked', record)
        out.append({'key': key, 'name': NAMES[key], 'kind': KINDS[key], 'off': key in off, 'state': 'off' if key in off else state, 'check': state, 'record': record,
                    'wait': waiting(record, now)})
    return out


def state(profile=None, now=None, checking=()):
    import hosted_backend
    return hosted_backend.get_state(profile, now, checking)


def repair_result(profile, key, fetch=None, now=None, stop=None):
    import hosted_backend
    return hosted_backend.repair(profile, key, fetch, now, stop)

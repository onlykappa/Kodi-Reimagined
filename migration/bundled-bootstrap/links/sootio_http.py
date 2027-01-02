"""Explicit account-free HTTP sources supported by the reviewed Sootio service.

Only public provider selectors are configured. No debrid, Usenet, proxy or keys.
Provider names are metadata claims; actual files still require live validation.
"""
PROVIDERS = (
    ('4khdhub', '4KHDHub', 'http4khdhub'),
    ('hdhub4u', 'HDHub4u', 'httpHDHub4u'),
    ('moviesdrive', 'MoviesDrive', 'httpMoviesDrive'),
    ('mallumv', 'MalluMv', 'httpMalluMv'),
    ('cinedoze', 'CineDoze', 'httpCineDoze'),
    ('vixsrc', 'VixSrc', 'httpVixSrc'),
    ('animeflix', 'AnimeFlix', 'httpAnimeFlix'),
    ('111477', '111477', 'http111477'),
    ('pixeldrain', 'Pixeldrain', 'httpPixeldrain'),
    ('mkvbase', 'MkvBase', 'httpMkvBase'),
    ('mkvdrama', 'MkvDrama', 'httpMkvDrama'),
    ('vadapav', 'Vadapav', 'httpVadapav'),
    ('internetarchive', 'Internet Archive', 'httpInternetArchive'),
)
MAX_ROWS = 520
MAX_CANDIDATES = 26
RELAY_PATHS = {'111477': ('/111477-relay/',), 'vadapav': ('/vadapav-relay/',)}


def hosted_key(value):
    key = provider(value)
    return 'archive' if key == 'internetarchive' else key


def enabled(profile=None):
    import hosted_providers
    import hosted_service_address
    import stremio_source
    base = hosted_service_address.base(profile)
    store = stremio_source.state_path(profile)
    return [key for key, _, _ in PROVIDERS if hosted_providers.is_on(hosted_key(key), profile)
            and not stremio_source.saved_rest(store, limit_key(base, key))]


def limit_key(base, key):
    return base + '#http:' + key


def relay_paths(row, origin):
    from urllib.parse import urlsplit
    import hosted_service_address
    if urlsplit(origin).hostname not in hosted_service_address.HOSTS:
        return ()
    return tuple(path for key in sources(row) for path in RELAY_PATHS.get(key, ()))


def account_free(row):
    allowed = {'user-agent', 'referer', 'origin', 'accept', 'accept-language', 'range'}
    return all(str(key).lower() in allowed for key in row.get('headers') or {})


def upstream_for_hosted(key):
    return 'internetarchive' if key == 'archive' else provider(key)


def configuration(enabled=None):
    """All reviewed HTTP sources by default; explicit isolation is for testing."""
    known = {key for key, _, _ in PROVIDERS}
    selected = known if enabled is None else set(enabled)
    if not selected <= known:
        raise ValueError('Unknown Sootio HTTP provider')
    service = {'provider': 'httpstreaming'}
    service.update({flag: key in selected for key, _, flag in PROVIDERS})
    return {'DebridServices': [service]}


def provider(value):
    clean = ''.join(c for c in str(value or '').casefold() if c.isalnum())
    return next((key for key, label, _ in PROVIDERS if clean in (key, ''.join(c for c in label.casefold() if c.isalnum()))), '')


def sources(row):
    return sorted({value for value in (provider(v) for v in row.get('http_upstreams') or []) if value})


def counts(rows):
    result = {}
    for row in rows:
        for key in sources(row) or ['unlabelled']:
            result[key] = result.get(key, 0) + 1
    return result


def select(rows, limit=MAX_CANDIDATES):
    """Round-robin known upstreams, preserving rank inside each source's list."""
    groups = {}
    for row in rows[:MAX_ROWS]:
        key = (sources(row) or ['unlabelled'])[0]
        groups.setdefault(key, []).append(row)
    result, index = [], 0
    while len(result) < limit:
        added = False
        for group in groups.values():
            if index < len(group):
                result.append(group[index])
                added = True
                if len(result) >= limit:
                    break
        if not added:
            break
        index += 1
    return result

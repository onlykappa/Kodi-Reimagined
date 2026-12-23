"""Simkl client (Version 1.1, "Simkl alongside Trakt"): OAuth2 device sign-in, marking what the person watches, scrobbling, resume points and a history import.
Plain Python 3.8 over an injectable `request(method, url, headers, body) -> (status, parsed_json)`; the default uses urllib with a 15 s timeout.
Sign-in is Simkl's current OAuth2 device flow (api.simkl.org/authentication, read 2026-12-22): POST /oauth2/device, then poll POST /oauth2/token. There is no client secret and no
redirect address: only the client id registered by the app's owner (simkl.com/settings/developer). None is set yet, so every call says so plainly and makes no request
(set SIMKL_CLIENT_ID below, or the environment variable of the same name, once registered).
The access token (valid 7 days) and refresh token (valid 180 days) live only in more_token under the key 'simkl'; they, and the client id, are never in a log, a notice or an exception message."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import more_token

API = 'https://api.simkl.com'
SIMKL_CLIENT_ID = '3a9c0c84b4209d8dc50a7c7dceeb436195928106ff394def96db891575b19446'     # public app id from simkl.com/settings/developer (not a secret; the device flow needs no secret)
KEY = 'simkl'
TIMEOUT = 15
WATCHED_AT = 80                  # Simkl marks an item watched when a scrobble stops at 80% or more
APP_NAME = 'kodi-reimagined'
APP_VERSION = '1.1'              # used when the add-on's own version cannot be asked (host tests)
SCOPE = 'media:read media:write'
DEVICE_GRANT = 'urn:ietf:params:oauth:grant-type:device_code'
REFRESH_BEFORE = 86400           # refresh the access token when less than a day of its 7 days is left
ACCESS_LIFETIME = 7 * 86400      # used when Simkl does not say how long a token lasts
FORM = 'application/x-www-form-urlencoded'
JSON = 'application/json'
_now = time.time                 # tests replace it
_version = []


class Problem(Exception):
    """A short plain-English message and a `kind`: 'not_set_up', 'sign_in_again', 'retry', 'network' or 'other'."""
    def __init__(self, message, kind='other'):
        super().__init__(message)
        self.kind = kind


def client_id():
    return SIMKL_CLIENT_ID or os.environ.get('SIMKL_CLIENT_ID', '')


def app_version():
    """The app's version for app-version and the User-Agent ('1.1' when Kodi cannot be asked)."""
    if not _version:
        found = ''
        try:
            import xbmcaddon
            found = str(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('version') or '')
        except Exception:
            found = ''
        _version.append(found.strip() or APP_VERSION)
    return _version[0]


def user_agent():
    return 'KodiReimagined/' + app_version()


def default_request(method, url, headers=None, body=None):
    head = {'User-Agent': user_agent(), 'Accept': JSON}
    head.update(headers or {})
    data = None
    if body is not None:
        if str(head.get('Content-Type', '')).startswith(FORM):
            data = urllib.parse.urlencode(body).encode('utf-8')
        else:
            data = json.dumps(body).encode('utf-8')
            head.setdefault('Content-Type', JSON)
    req = urllib.request.Request(url, data=data, method=method, headers=head)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    try:
        parsed = json.loads((raw or b'').decode('utf-8', 'replace')) if raw else None
    except ValueError:
        parsed = None
    return status, parsed


def _need_id():
    cid = client_id()
    if not cid:
        raise Problem('Simkl is not set up yet.', 'not_set_up')
    return cid


def _url(path, params=None):
    """Every Simkl call carries client_id, app-name and app-version in the address."""
    query = [('client_id', _need_id()), ('app-name', APP_NAME), ('app-version', app_version())] + list(params or [])
    return '%s%s?%s' % (API, path, urllib.parse.urlencode(query))


def _send(request, method, url, headers=None, body=None):
    """-> (status, json). Network failures become Problem('network'); nothing from the request is put in the message. Every call has the User-Agent."""
    head = {'User-Agent': user_agent(), 'Accept': JSON}
    head.update(headers or {})
    try:
        return (request or default_request)(method, url, head, body)
    except Problem:
        raise
    except Exception:
        raise Problem('Simkl could not be reached.', 'network')


def _check(status):
    if status == 401:
        raise Problem('Sign in to Simkl again.', 'sign_in_again')
    if status == 429 or status >= 500:
        raise Problem('Simkl is busy. Try again in a moment.', 'retry')
    if status >= 400:
        raise Problem('Simkl did not accept that.', 'other')


def _clean_ids(ids):
    out = {}
    for name in ('tmdb', 'imdb', 'tvdb', 'simkl', 'mal'):
        value = (ids or {}).get(name)
        if value not in (None, '', 0, '0'):
            out[name] = int(value) if name in ('tmdb', 'tvdb', 'simkl', 'mal') and str(value).isdigit() else value
    return out


def _error_of(data):
    return str(data.get('error') or '') if isinstance(data, dict) else ''


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _tokens_from(data):
    """{'access', 'refresh', 'expires_at'} from a token answer, or {} when it holds no access token."""
    if not isinstance(data, dict) or not data.get('access_token'):
        return {}
    lasts = _number(data.get('expires_in')) or ACCESS_LIFETIME
    return {'access': str(data['access_token']), 'refresh': str(data.get('refresh_token') or ''), 'expires_at': int(_now() + lasts)}


# ---- device sign-in --------------------------------------------------------------------------------

def start_device(request=None):
    """POST /oauth2/device (form: client_id, scope; no secret). -> {device_code, user_code, verification_url, verification_url_complete, expires_in, interval}."""
    cid = _need_id()
    status, data = _send(request, 'POST', _url('/oauth2/device'), {'Content-Type': FORM}, {'client_id': cid, 'scope': SCOPE})
    if status == 401 or _error_of(data) == 'invalid_client':
        raise Problem('Simkl is not set up yet.', 'not_set_up')
    _check(status)
    if not isinstance(data, dict) or not data.get('user_code') or not data.get('device_code'):
        raise Problem('Simkl gave an answer this app cannot read.', 'other')
    return {'device_code': str(data['device_code']), 'user_code': str(data['user_code']),
            'verification_url': data.get('verification_uri') or data.get('verification_url') or 'https://simkl.com/pin',
            'verification_url_complete': data.get('verification_uri_complete') or '',
            'expires_in': int(_number(data.get('expires_in')) or 900), 'interval': int(_number(data.get('interval')) or 5)}


def poll_device(device_code, request=None):
    """POST /oauth2/token (form: grant_type, client_id, device_code). -> (state, tokens): state 'waiting' | 'slow_down' | 'signed_in' | 'expired' | 'invalid_client' | 'error'.
    `tokens` ({access, refresh, expires_at}) is only filled for 'signed_in' and never goes into a message."""
    cid = _need_id()
    form = {'grant_type': DEVICE_GRANT, 'client_id': cid, 'device_code': str(device_code)}
    try:
        status, data = (request or default_request)('POST', _url('/oauth2/token'), {'Content-Type': FORM, 'User-Agent': user_agent(), 'Accept': JSON}, form)
    except Exception:
        return 'error', {}
    if status == 401:
        return 'invalid_client', {}
    if status == 429 or status >= 500:
        return 'error', {}
    if status >= 400:
        error = _error_of(data)
        if error == 'authorization_pending':
            return 'waiting', {}
        if error == 'slow_down':
            return 'slow_down', {}
        if error == 'invalid_client':
            return 'invalid_client', {}
        return 'expired', {}          # expired_token, access_denied or anything else: that code is finished
    tokens = _tokens_from(data)
    if tokens:
        return 'signed_in', tokens
    return 'waiting', {}


# ---- stored sign-in ------------------------------------------------------------------------------

def save_token(profile, token, account='', refresh='', expires_at=0):
    """Keeps the access token with its refresh token and expiry (and the account name). Saving a sign-in ends any 'sign in again' mark."""
    return more_token.save(KEY, {'access': token, 'refresh': refresh, 'expires_at': int(expires_at) if expires_at else None, 'account': account}, profile)


def signed_in(profile):
    return more_token.has(KEY, profile)


def needs_sign_in(profile):
    """True while Simkl refused the saved sign-in and it could not be renewed: Accounts and the Simkl page say 'Sign in again'."""
    return bool(more_token.read(KEY, profile).get('again'))


def _mark_again(profile):
    record = more_token.read(KEY, profile)
    if record:
        record['again'] = '1'
        more_token.save(KEY, record, profile)


def sign_out(profile):
    """Removes the Simkl sign-in only; other services' tokens stay."""
    return more_token.clear(KEY, profile)


def refresh(profile, request=None):
    """Swaps the refresh token for a new access token (POST /oauth2/token, grant_type=refresh_token; standard OAuth2, not shown on Simkl's pages: unverified).
    Refused -> the sign-in is marked 'sign in again' and Problem('sign_in_again') is raised. Returns the new access token."""
    cid = _need_id()
    record = more_token.read(KEY, profile)
    if not record.get('refresh'):
        raise Problem('Sign in to Simkl again.', 'sign_in_again')
    form = {'grant_type': 'refresh_token', 'refresh_token': record['refresh'], 'client_id': cid}
    status, data = _send(request, 'POST', _url('/oauth2/token'), {'Content-Type': FORM}, form)
    if status in (400, 401, 403):
        _mark_again(profile)
        raise Problem('Sign in to Simkl again.', 'sign_in_again')
    _check(status)
    tokens = _tokens_from(data)
    if not tokens:
        raise Problem('Simkl gave an answer this app cannot read.', 'other')
    if not more_token.save(KEY, {'access': tokens['access'], 'refresh': tokens['refresh'] or record['refresh'], 'expires_at': tokens['expires_at'],
                                 'account': record.get('account', '')}, profile):
        raise Problem('Simkl could not be reached.', 'network')
    return tokens['access']


def _access(profile, request, force=False):
    """The access token to use: renewed first when under a day is left (or `force`). A renewal that fails for a passing reason keeps the old token while it still works."""
    record = more_token.read(KEY, profile)
    token = record.get('access')
    if not token or record.get('again'):
        raise Problem('Sign in to Simkl first.' if not token else 'Sign in to Simkl again.', 'sign_in_again')
    expires = _number(record.get('expires_at'))
    if record.get('refresh') and (force or (expires and _now() >= expires - REFRESH_BEFORE)):
        try:
            return refresh(profile, request)
        except Problem as problem:
            if force or problem.kind in ('sign_in_again', 'not_set_up') or (expires and _now() >= expires):
                raise
    return token


def _call(profile, method, path, request=None, body=None, params=None):
    _need_id()
    url = _url(path, params)
    for attempt in (0, 1):
        token = _access(profile, request, force=attempt == 1)
        headers = {'Authorization': 'Bearer ' + token}
        if body is not None:
            headers['Content-Type'] = JSON
        status, data = _send(request, method, url, headers, body)
        if status == 401 and attempt == 0 and more_token.read(KEY, profile).get('refresh'):
            continue          # the token was refused: renew it once and send the same call again
        if status == 401:
            _mark_again(profile)
        _check(status)
        return data


# ---- account -------------------------------------------------------------------------------------

def account(profile, request=None):
    """The signed-in person's Simkl name ('' when Simkl does not say; the field name is unconfirmed, so both {user: {name}} and {name} are read)."""
    data = _call(profile, 'GET', '/users/settings', request)
    if not isinstance(data, dict):
        return ''
    user = data.get('user')
    return str((user if isinstance(user, dict) else {}).get('name') or data.get('name') or '')


# ---- marking watched -----------------------------------------------------------------------------

def add_history(profile, kind, ids, watched_at=None, season=None, episode=None, request=None):
    """Marks one thing watched. kind 'movie' or 'episode' (an episode needs season and episode numbers; `ids` are the show's)."""
    item = {'ids': _clean_ids(ids)}
    if watched_at:
        item['watched_at'] = watched_at
    if kind == 'movie':
        body = {'movies': [item]}
    elif kind in ('episode', 'show'):
        if season is None or episode is None:
            raise Problem('Simkl needs the season and episode.', 'other')
        entry = {'number': int(episode)}
        if watched_at:
            entry['watched_at'] = watched_at
        item.pop('watched_at', None)
        item['seasons'] = [{'number': int(season), 'episodes': [entry]}]
        body = {'shows': [item]}
    else:
        raise Problem('Simkl cannot mark that kind of item.', 'other')
    if not item['ids']:
        raise Problem('Simkl needs an id for this title.', 'other')
    return _call(profile, 'POST', '/sync/history', request, body)


def scrobble(profile, action, kind, ids, progress, season=None, episode=None, request=None):
    """action start|pause|stop; progress 0-100. A stop at 80% or more is marked watched by Simkl. Returns True when Simkl took it."""
    if action not in ('start', 'pause', 'stop'):
        raise Problem('Unknown scrobble action.', 'other')
    body = {'progress': round(max(0.0, min(100.0, float(progress or 0))), 1)}
    ident = {'ids': _clean_ids(ids)}
    if kind == 'movie':
        body['movie'] = ident
    else:
        body['show'] = ident
        body['episode'] = {'season': int(season or 0), 'number': int(episode or 0)}
    _call(profile, 'POST', '/scrobble/' + action, request, body)
    return True


def is_watched(progress):
    return float(progress or 0) >= WATCHED_AT


# ---- resume points and history -------------------------------------------------------------------

def _ids_of(block):
    return _clean_ids((block or {}).get('ids') or {})


def playback(profile, request=None):
    """-> [{kind, ids, progress, season, episode}] for what is partly watched."""
    data = _call(profile, 'GET', '/sync/playback', request)
    out = []
    for row in data if isinstance(data, list) else []:
        if not isinstance(row, dict):
            continue
        if row.get('movie'):
            out.append({'kind': 'movie', 'ids': _ids_of(row['movie']), 'progress': float(row.get('progress') or 0), 'season': None, 'episode': None})
        elif row.get('episode') or row.get('show'):
            episode = row.get('episode') or {}
            out.append({'kind': 'episode', 'ids': _ids_of(row.get('show')), 'progress': float(row.get('progress') or 0),
                        'season': episode.get('season'), 'episode': episode.get('number')})
    return out


def watched(profile, since=None, request=None):
    """-> [{kind, ids, season, episode, watched_at}]: completed movies and each watched episode (since = an ISO date for date_from)."""
    out = []
    for group in ('movies', 'shows'):
        data = _call(profile, 'GET', '/sync/all-items/' + group, request, params=[('date_from', str(since))] if since else None)
        for row in (data or {}).get(group) or [] if isinstance(data, dict) else []:
            if not isinstance(row, dict):
                continue
            if group == 'movies':
                if row.get('status') == 'completed':
                    out.append({'kind': 'movie', 'ids': _ids_of(row.get('movie')), 'season': None, 'episode': None,
                                'watched_at': row.get('last_watched_at') or ''})
                continue
            ids = _ids_of(row.get('show'))
            for season in row.get('seasons') or []:
                for ep in season.get('episodes') or []:
                    out.append({'kind': 'episode', 'ids': ids, 'season': season.get('number'), 'episode': ep.get('number'),
                                'watched_at': ep.get('watched_at') or row.get('last_watched_at') or ''})
    return out

"""Simkl client (Version 1.1, "Simkl alongside Trakt"): OAuth2 device sign-in, marking what the person watches, scrobbling, resume points and a history import.
Plain Python 3.8 over an injectable `request(method, url, headers, body) -> (status, parsed_json)`; the default uses urllib with a 15 s timeout.
Sign-in is Simkl's current OAuth2 device flow (api.simkl.org/authentication, read 2026-12-22): POST /oauth2/device, then poll POST /oauth2/token. There is no client secret and no
redirect address: only the client id registered by the app's owner (simkl.com/settings/developer). None is set yet, so every call says so plainly and makes no request
(set SIMKL_CLIENT_ID below, or the environment variable of the same name, once registered).
The access token (valid 7 days) and refresh token (valid 180 days) live only in more_token under the key 'simkl'; they, and the client id, are never in a log, a notice or an exception message."""
import calendar
import contextlib
import email.utils
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import web_name

import file_lock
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
CLOCK_SLACK = 60                 # seconds: a smaller difference between this device's clock and Simkl's is none
_ahead = [None]                  # seconds this device's clock is ahead of Simkl's; None until Simkl has answered


class Problem(Exception):
    """A short plain-English message and a `kind`: 'not_set_up', 'sign_in_again', 'retry', 'network', 'other_account' (somebody else signed in meanwhile) or 'other'."""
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


def _heard(headers):
    """Every answer carries the server's time (the Date header): how far this device's clock is off. An answer without one leaves what was known, or 0."""
    try:
        found = email.utils.parsedate((headers or {}).get('Date') or '')
        off = _now() - calendar.timegm(found) if found else None
    except (AttributeError, TypeError, ValueError, OverflowError):
        off = None
    if off is not None:
        _ahead[0] = off if abs(off) > CLOCK_SLACK else 0.0
    elif _ahead[0] is None:
        _ahead[0] = 0.0


def clock_ahead(profile=None):
    """Seconds this device's clock is ahead of Simkl's (below 0: behind). With a profile Simkl is asked when it has not answered since the app started; its Problem goes to the caller."""
    if _ahead[0] is None and profile is not None:
        _call(profile, 'GET', '/sync/activities')
    return _ahead[0] or 0.0


def clock_ahead_now(profile):
    """clock_ahead, asked of Simkl at this moment: the clock may have been put right while the app was open."""
    _call(profile, 'GET', '/sync/activities')
    return _ahead[0] or 0.0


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
    req = web_name.request(url, data=data, method=method, headers=head)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            status, raw = response.status, response.read()
            _heard(getattr(response, 'headers', None))
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
        _heard(error.headers)
    try:
        parsed = json.loads((raw or b'').decode('utf-8', 'replace')) if (raw or b'').strip() else None
    except ValueError:
        if status < 400:      # a page of the network's own, not Simkl's: "nothing was watched" would be a lie
            raise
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


def _check(status, data=None):
    if status == 400 and _error_of(data).upper() == 'RATE_LIMIT':      # no refusal: another write of this person is still being done (20 seconds at most; Simkl's scrobble page)
        raise Problem('Simkl is busy. Try again in a moment.', 'retry')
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

_mine = threading.local()


@contextlib.contextmanager
def bound(profile, mark):
    """Everything this thread asks inside is for the account `mark` stands for (whose()). When somebody else has signed in meanwhile it is not sent: Problem('other_account')."""
    before = getattr(_mine, 'mark', None)
    _mine.mark = (str(profile), mark)
    try:
        yield
    finally:
        _mine.mark = before


def _bound_to(profile):
    """(mark,) of bound(), or None."""
    found = getattr(_mine, 'mark', None)
    return found[1:] if found and found[0] == str(profile) else None


def _belongs(record, mark):
    return mark in (record.get('account_id'), record.get('sign')) if mark else not record.get('sign')


def _record(profile):
    """The sign-in that is kept now; a Problem when it is not the one this thread works for."""
    record, mine = more_token.read(KEY, profile), _bound_to(profile)
    if mine and not _belongs(record, mine[0]):
        raise Problem('Another Simkl account is signed in now.', 'other_account')
    return record


def _alone(profile):
    """Nobody else changes the sign-in meanwhile (pages and the service are Pythons of their own: a file)."""
    where = more_token.path(KEY, profile)
    if not where or not os.path.isdir(os.path.dirname(where)):
        return contextlib.nullcontext()
    return file_lock.exclusive(where + '.lock')


def _change(profile, record, **fields):
    """Writes `fields` on the sign-in `record` was read from. False when it has gone or is another one: what an answer says about one account is never written on the next."""
    with _alone(profile):
        now = more_token.read(KEY, profile)
        if not now or (now.get('sign') or now.get('refresh')) != (record.get('sign') or record.get('refresh')):
            return False
        return more_token.save(KEY, dict(now, **fields), profile)

def save_token(profile, token, account='', refresh='', expires_at=0):
    """Keeps the access token with its refresh token and expiry (and the account name). Saving a sign-in ends any 'sign in again' mark."""
    os.makedirs(os.path.dirname(more_token.path(KEY, profile)) or '.', exist_ok=True)
    with _alone(profile):
        return _save_token(profile, token, account, refresh, expires_at)


def _save_token(profile, token, account, refresh, expires_at):
    old = more_token.read(KEY, profile)
    same = old if old.get('access') == token else {}      # saved again with the name: still the same sign-in
    return more_token.save(KEY, {'access': token, 'refresh': refresh, 'expires_at': int(expires_at) if expires_at else None, 'account': account,
                                 'sign': same.get('sign') or os.urandom(8).hex(), 'account_id': same.get('account_id')}, profile)


def whose(profile):
    """What this device keeps for Simkl is marked with this: the account's number, or the sign-in's own mark until Simkl gave the number. None: a sign-in from before 1.5."""
    mine = _bound_to(profile)
    if mine:
        return mine[0]
    record = more_token.read(KEY, profile)
    return record.get('account_id') or record.get('sign')


def is_mine(profile, mark):
    """Does something marked so belong to the account that is signed in now?"""
    return _belongs(more_token.read(KEY, profile), mark)


def signed_in(profile):
    return more_token.has(KEY, profile)


def needs_sign_in(profile):
    """True while Simkl refused the saved sign-in and it could not be renewed: Accounts and the Simkl page say 'Sign in again'."""
    return bool(more_token.read(KEY, profile).get('again'))


def _mark_again(profile, record):
    if more_token.get(KEY, profile) == record.get('access'):      # not when it was renewed meanwhile
        _change(profile, record, again='1')


def sign_out(profile):
    """Removes the Simkl sign-in only; other services' tokens stay."""
    with _alone(profile):
        return more_token.clear(KEY, profile)


def refresh(profile, request=None):
    """Swaps the refresh token for a new access token (POST /oauth2/token, grant_type=refresh_token; standard OAuth2, not shown on Simkl's pages: unverified).
    Refused -> the sign-in is marked 'sign in again' and Problem('sign_in_again') is raised. Returns the new access token."""
    cid = _need_id()
    record = _record(profile)
    if not record.get('refresh'):
        raise Problem('Sign in to Simkl again.', 'sign_in_again')
    form = {'grant_type': 'refresh_token', 'refresh_token': record['refresh'], 'client_id': cid}
    status, data = _send(request, 'POST', _url('/oauth2/token'), {'Content-Type': FORM}, form)
    if status in (400, 401, 403):
        now = more_token.read(KEY, profile)
        if now.get('sign') == record.get('sign') and now.get('access') not in (None, record.get('access')):
            return now['access']      # another thread was first
        _mark_again(profile, record)
        raise Problem('Sign in to Simkl again.', 'sign_in_again')
    _check(status)
    tokens = _tokens_from(data)
    if not tokens:
        raise Problem('Simkl gave an answer this app cannot read.', 'other')
    if not _change(profile, record, access=tokens['access'], refresh=tokens['refresh'] or record['refresh'], expires_at=tokens['expires_at'], again=None):
        if not _belongs(more_token.read(KEY, profile), record.get('sign')):
            raise Problem('Another Simkl account is signed in now.', 'other_account')
        raise Problem('Simkl could not be reached.', 'network')
    return tokens['access']


def _access(profile, request, force=''):
    """The access token to use: renewed first when under a day is left (or when `force`, the token that was just refused, is still the one kept). A renewal that fails for a passing reason keeps the old token while it still works."""
    record = _record(profile)
    token = record.get('access')
    if force and token and token != force and not record.get('again'):
        return token      # renewed by another thread meanwhile; doing it again would end that one's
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
    token = ''
    for attempt in (0, 1):
        token = _access(profile, request, force=token)
        headers = {'Authorization': 'Bearer ' + token}
        if body is not None:
            headers['Content-Type'] = JSON
        status, data = _send(request, method, url, headers, body)
        if status == 401 and attempt == 0 and more_token.read(KEY, profile).get('refresh'):
            continue          # the token was refused: renew it once and send the same call again
        if status == 401:
            _mark_again(profile, dict(more_token.read(KEY, profile), access=token))
        _check(status, data)
        if method == 'GET':
            _record(profile)      # what this account answered is not for the next one
        return data


# ---- account -------------------------------------------------------------------------------------

def account(profile, request=None):
    """The signed-in person's Simkl name ('' when Simkl does not say; the field name is unconfirmed, so both {user: {name}} and {name} are read)."""
    record = more_token.read(KEY, profile)
    data = _call(profile, 'GET', '/users/settings', request)
    if not isinstance(data, dict):
        return ''
    number = (data.get('account') if isinstance(data.get('account'), dict) else {}).get('id')
    if number and record and record.get('account_id') != str(number):
        _change(profile, record, account_id=str(number))
    user = data.get('user')
    return str((user if isinstance(user, dict) else {}).get('name') or data.get('name') or '')


def know_account(profile, request=None):
    """The account's number is asked once for each sign-in (names are not one of a kind)."""
    if not more_token.read(KEY, profile).get('account_id'):
        account(profile, request)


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
        item['use_tmdb_seasons'] = True      # our numbers are TMDb's; without this Simkl reads them as its own, where an anime's second season is a title that starts at 1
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

def _rows_of(data, group=None):
    """The list in an answer (None and an empty one are none). Anything else is no answer: not "nothing was watched"."""
    found = data.get(group) if group and isinstance(data, dict) else data
    if found and not isinstance(found, list) or found and group and not isinstance(data, dict):
        raise Problem('Simkl gave an answer this app cannot read.', 'retry')
    return [row for row in found or [] if isinstance(row, dict)]


def activities(profile, request=None):
    """When anything last changed at Simkl for this person ('' when it does not say): the same as last time means there is nothing to ask for. Its cheapest question; the free plan
    has 500 a day for one person on all devices (resources/rate-limits, read 2026-12-30)."""
    data = _call(profile, 'GET', '/sync/activities', request)
    return str(data.get('all') or '') if isinstance(data, dict) else ''


def _ids_of(block):
    return _clean_ids((block or {}).get('ids') or {})


def playback(profile, request=None):
    """-> [{kind, ids, progress, season, episode, paused_at (when Simkl gives it)}] for what is partly watched."""
    data = _call(profile, 'GET', '/sync/playback', request)
    out = []
    for row in _rows_of(data):
        if row.get('movie'):
            out.append({'kind': 'movie', 'ids': _ids_of(row['movie']), 'progress': float(row.get('progress') or 0), 'season': None, 'episode': None})
        elif row.get('anime'):      # numbered as Simkl does (every season from 1); TheTVDB's numbers stand beside them, TMDb's are not given here
            episode = row.get('episode') or {}
            if episode.get('tvdb_season') is None or episode.get('tvdb_number') is None:
                continue
            out.append({'kind': 'episode', 'ids': _ids_of(row['anime']), 'progress': float(row.get('progress') or 0),
                        'season': episode['tvdb_season'], 'episode': episode['tvdb_number']})
        elif row.get('episode') or row.get('show'):
            episode = row.get('episode') or {}
            out.append({'kind': 'episode', 'ids': _ids_of(row.get('show')), 'progress': float(row.get('progress') or 0),
                        'season': episode.get('season'), 'episode': episode.get('number')})
        else:
            continue
        if row.get('paused_at'):
            out[-1]['paused_at'] = str(row['paused_at'])
    return out


def _among(parts, number):
    """Is the number in Simkl's list of numbers and [first, last] ranges?"""
    return any(part[0] <= number <= part[1] if isinstance(part, list) else part == number for part in parts or [])


def _told_by_tmdb(row, anime):
    """Each episode of a show's or an anime's row as TMDb numbers it -> [(ids, season, episode, Simkl's own entry)]. An episode it has no number for is left out: Simkl's
    own number would be another episode. Only a show without any TMDb number keeps its own."""
    title = row.get('show') or {}
    ids, others = _ids_of(title), (title.get('ext_ids') or {}).get('tmdb') or []
    every = [(season.get('number'), one) for season in row.get('seasons') or [] for one in season.get('episodes') or []]
    plain = not anime and not any(one.get('tmdb') for _, one in every)
    out = []
    for season, one in every:
        place = {'season': season, 'episode': one.get('number')} if plain else one.get('tmdb') or (one.get('tvdb') if anime else None)
        if not place:
            continue
        other = next((x for x in others if one.get('tmdb') and _among(x.get('seasons'), season) and (x.get('episodes') is None or _among(x['episodes'], one.get('number')))), None)
        if other is None and row.get('anime_type') == 'movie':      # its id is a film's
            continue
        out.append((_clean_ids({'tmdb': other.get('ext_id')}) if other else ids, place.get('season'), place.get('episode'), one))
    return out


def watched(profile, since=None, request=None):
    """-> [{kind, ids, season, episode, watched_at}]: completed movies and each watched episode of shows and anime, in TMDb's numbers (since = an ISO date for date_from).
    A film Simkl keeps as anime is not among them: its TMDb id can be the show's (guides/anime.md), so it could mark another film."""
    out = []
    for group in ('movies', 'shows', 'anime'):
        params = [('date_from', str(since))] if since else []
        if group != 'movies':      # without these Simkl gives a show's summary and no episodes (api.simkl.org, sync guide); full_seasons_tmdb: TMDb's numbers too
            params += [('extended', 'full,full_seasons_tmdb'), ('episode_watched_at', 'yes'), ('include_all_episodes', 'original')]      # 'yes' would also make up episodes nobody recorded
        data = _call(profile, 'GET', '/sync/all-items/' + group, request, params=params or None)
        for row in _rows_of(data, group):
            if group == 'movies':
                if row.get('status') == 'completed':
                    out.append({'kind': 'movie', 'ids': _ids_of(row.get('movie')), 'season': None, 'episode': None,
                                'watched_at': row.get('last_watched_at') or ''})
                continue
            if row.get('status') == 'plantowatch':
                continue
            for ids, season, number, ep in _told_by_tmdb(row, group == 'anime'):
                if not ep.get('watched_at'):      # no time of its own: not proven watched
                    continue
                out.append({'kind': 'episode', 'ids': ids, 'season': season, 'episode': number, 'watched_at': ep['watched_at']})
    return out

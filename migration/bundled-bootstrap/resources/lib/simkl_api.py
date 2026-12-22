"""Simkl client (Version 1.1, "Simkl alongside Trakt"): PIN sign-in, marking what the person watches, scrobbling, resume points and a history import.
Plain Python 3.8 over an injectable `request(method, url, headers, body) -> (status, parsed_json)`; the default uses urllib with a 15 s timeout.
Simkl needs a client id registered by the app's owner (simkl.com/settings/developer): none is set yet, so every call says so plainly and makes no request
(set SIMKL_CLIENT_ID below, or the environment variable of the same name, once registered).
The access token lives only in more_token under the key 'simkl'; it, and the client id, are never in a log, a notice or an exception message."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

import more_token

API = 'https://api.simkl.com'
SIMKL_CLIENT_ID = ''
KEY = 'simkl'
TIMEOUT = 15
WATCHED_AT = 80                  # Simkl marks an item watched when a scrobble stops at 80% or more
USER_AGENT = 'KodiIOS/1.0'



class Problem(Exception):
    """A short plain-English message and a `kind`: 'not_set_up', 'sign_in_again', 'retry', 'network' or 'other'."""
    def __init__(self, message, kind='other'):
        super().__init__(message)
        self.kind = kind


def client_id():
    return SIMKL_CLIENT_ID or os.environ.get('SIMKL_CLIENT_ID', '')


def default_request(method, url, headers=None, body=None):
    head = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    head.update(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        head.setdefault('Content-Type', 'application/json')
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


def _send(request, method, url, headers=None, body=None):
    """-> (status, json). Network failures become Problem('network'); nothing from the request is put in the message."""
    try:
        return (request or default_request)(method, url, headers or {}, body)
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


# ---- PIN sign-in ---------------------------------------------------------------------------------

def start_pin(request=None):
    """-> {user_code, verification_url, expires_in, interval}."""
    cid = _need_id()
    url = '%s/oauth/pin?client_id=%s' % (API, urllib.parse.quote(cid))
    status, data = _send(request, 'GET', url)
    _check(status)
    if not isinstance(data, dict) or not data.get('user_code'):
        raise Problem('Simkl gave an answer this app cannot read.', 'other')
    return {'user_code': str(data['user_code']), 'verification_url': data.get('verification_url') or 'https://simkl.com/pin',
            'expires_in': int(data.get('expires_in') or 900), 'interval': int(data.get('interval') or 5)}


def poll_pin(user_code, request=None):
    """-> ('waiting'|'signed_in'|'expired'|'error', access_token or ''). The token is only in the second item, never in a message."""
    cid = _need_id()
    url = '%s/oauth/pin/%s?client_id=%s' % (API, urllib.parse.quote(str(user_code), safe=''), urllib.parse.quote(cid))
    try:
        status, data = (request or default_request)('GET', url, {}, None)
    except Exception:
        return 'error', ''
    if status == 404:
        return 'expired', ''
    if status == 429 or status >= 500:
        return 'error', ''
    if status >= 400:
        return 'expired', ''
    if isinstance(data, dict) and data.get('access_token') and str(data.get('result', 'OK')).upper() != 'KO':
        return 'signed_in', str(data['access_token'])
    return 'waiting', ''


# ---- stored sign-in ------------------------------------------------------------------------------

def save_token(profile, token, account=''):
    return more_token.save(KEY, {'access': token, 'account': account}, profile)


def signed_in(profile):
    return more_token.has(KEY, profile)


def sign_out(profile):
    """Removes the Simkl sign-in only; other services' tokens stay."""
    return more_token.clear(KEY, profile)


def _headers(profile):
    cid = _need_id()
    token = more_token.get(KEY, profile)
    if not token:
        raise Problem('Sign in to Simkl first.', 'sign_in_again')
    return {'Authorization': 'Bearer ' + token, 'simkl-api-key': cid, 'Content-Type': 'application/json'}


def _call(profile, method, path, request=None, body=None):
    headers = _headers(profile)
    status, data = _send(request, method, API + path, headers, body)
    _check(status)
    return data


# ---- account -------------------------------------------------------------------------------------

def account(profile, request=None):
    """The signed-in person's Simkl name ('' when Simkl does not say)."""
    data = _call(profile, 'GET', '/users/settings', request)
    user = data.get('user') if isinstance(data, dict) else None
    return str((user or {}).get('name') or '')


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
        path = '/sync/all-items/%s/' % group
        if since:
            path += '?date_from=' + urllib.parse.quote(str(since), safe='')
        data = _call(profile, 'GET', path, request)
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

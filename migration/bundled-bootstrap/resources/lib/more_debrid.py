"""Real-Debrid and Premiumize sign-in (Version 1.1, docs/design/debrid-services-mockups.html, approved 2026-12-22): the device-code flow, the account's own details and
sign-out. Written like torbox_account.py: plain Python over an injectable `request(method, url, data, headers)` that returns the answer's bytes and raises urllib's errors;
every failure is one source_contract outcome. Streams through these two services are NOT here (Version 1.1 step 5b).

Real-Debrid (https://api.real-debrid.com, "Workflow for opensource apps", read 2026-12-22): GET /oauth/v2/device/code, then GET /oauth/v2/device/credentials until the
person has entered the code, then POST /oauth/v2/token (grant http://oauth.net/grant_type/device/1.0). The documented open-source client id is public.
Premiumize (https://www.premiumize.me/api, "Device Code", read 2026-12-22): POST /token response_type=device_code, then POST /token grant_type=device_code until the
person has approved. Premiumize needs a client id registered by the app's owner at premiumize.me/registerclient: none is set yet, so that sign-in says so plainly
(set PREMIUMIZE_CLIENT_ID below, or the environment variable of the same name, once registered).
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import more_token
import source_contract

USER_AGENT = 'KodiIOS/1.0'
POLL_EVERY = 5
MAX_WAIT = 600
RD_CLIENT_ID = 'X245A4XAIBGVM'
PREMIUMIZE_CLIENT_ID = ''
NOT_SET_UP = 'not-set-up'
APIKEY = 'apikey'


class Problem(Exception):
    """The service said no. `code` is its own word (or NOT_SET_UP)."""
    def __init__(self, message='', code=None):
        super().__init__(message)
        self.code = code


class Busy(RuntimeError):
    """Could not be reached or answered with something unreadable. `kind` is 'timeout', 'refused' (403/429/451 on a non-poll call) or 'offline'."""
    kind = 'offline'


def default_request(method, url, data=None, headers=None, timeout=30):
    head = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    head.update(headers or {})
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        head['Content-Type'] = 'application/x-www-form-urlencoded'
    req = urllib.request.Request(url, data=body, method=method, headers=head)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def _json(raw):
    try:
        data = json.loads((raw or b'').decode('utf-8', 'replace'))
    except ValueError:
        raise Busy('The service gave an answer this app cannot read.')
    if not isinstance(data, dict):
        raise Busy('The service gave an answer this app cannot read.')
    return data


def call(request, method, url, data=None, headers=None, pending=()):
    """-> the answer as a dict. An HTTP answer whose status is in `pending` returns {'pending': True} (a poll that is not ready). Other 4xx raise Problem, the rest Busy."""
    try:
        return _json(request(method, url, data, headers))
    except urllib.error.HTTPError as error:
        status = getattr(error, 'code', 0)
        try:
            body = json.loads(error.read().decode('utf-8', 'replace'))
        except Exception:
            body = {}
        word = str((body or {}).get('error') or '') if isinstance(body, dict) else ''
        if status in pending or word in ('authorization_pending', 'slow_down'):
            return {'pending': True, 'slow': word == 'slow_down' or status == 429}
        if status in (429, 403, 451):
            busy = Busy('The service asked to wait.')
            busy.kind = 'refused'
            raise busy
        if status >= 500:
            raise Busy('The service is down.')
        raise Problem(word or 'HTTP %d' % status, word or str(status))
    except (urllib.error.URLError, OSError) as error:
        busy = Busy('The service could not be reached.')
        reason = getattr(error, 'reason', error)
        busy.kind = 'timeout' if 'timed out' in str(reason).lower() else 'offline'
        raise busy


def outcome_for(error):
    if isinstance(error, Problem):
        return {'expired_token': source_contract.EXPIRED, 'invalid_grant': source_contract.EXPIRED, 'access_denied': source_contract.REFUSED,
                'bad_device_code': source_contract.EXPIRED}.get(error.code, source_contract.UNSUPPORTED)
    if isinstance(error, Busy):
        return {'timeout': source_contract.TIMEOUT, 'refused': source_contract.REFUSED}.get(getattr(error, 'kind', ''), source_contract.OFFLINE)
    return source_contract.classify(error)


def _expiry_text(seconds_or_stamp, is_stamp):
    """'14 Mar 2027' from a unix time (Premiumize) or seconds left (Real-Debrid); '' when there is none."""
    try:
        value = float(seconds_or_stamp)
    except (TypeError, ValueError):
        return ''
    if value <= 0:
        return ''
    when = time.localtime(value if is_stamp else time.time() + value)
    return '%d %s %d' % (when.tm_mday, ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')[when.tm_mon - 1], when.tm_year)


class RealDebrid(object):
    KEY = 'realdebrid'
    NAME = 'Real-Debrid'
    PAGE = 'real-debrid.com/device'
    TINT, GLYPH = 'FF5E5CE6', 'bolt.png'
    WINDOW = 'IOSSignInRealDebrid.xml'
    API = 'https://api.real-debrid.com'

    @classmethod
    def client_id(cls):
        return RD_CLIENT_ID

    @classmethod
    def device_start(cls, request):
        data = call(request, 'GET', cls.API + '/oauth/v2/device/code?' + urllib.parse.urlencode({'client_id': cls.client_id(), 'new_credentials': 'yes'}))
        if not data.get('device_code') or not data.get('user_code'):
            raise Busy('Real-Debrid gave an answer this app cannot read.')
        url = str(data.get('direct_verification_url') or data.get('verification_url') or 'https://real-debrid.com/device')
        return {'code': str(data['user_code']), 'device': str(data['device_code']), 'url': url, 'short': cls.PAGE,
                'expires': int(data.get('expires_in') or MAX_WAIT), 'interval': max(int(data.get('interval') or POLL_EVERY), 2)}

    @classmethod
    def device_check(cls, started, request):
        """The finished sign-in {access, refresh, client_id, client_secret, expires_at}, or {} while the person has not entered the code."""
        creds = call(request, 'GET', cls.API + '/oauth/v2/device/credentials?' + urllib.parse.urlencode({'client_id': cls.client_id(), 'code': started['device']}),
                     pending=(400, 401, 403, 404))
        if creds.get('pending') or not creds.get('client_id') or not creds.get('client_secret'):
            return {}
        token = call(request, 'POST', cls.API + '/oauth/v2/token', {'client_id': creds['client_id'], 'client_secret': creds['client_secret'], 'code': started['device'],
                                                                   'grant_type': 'http://oauth.net/grant_type/device/1.0'})
        if not token.get('access_token'):
            raise Problem('no token', 'invalid_grant')
        return {'access': token['access_token'], 'refresh': token.get('refresh_token', ''), 'client_id': creds['client_id'], 'client_secret': creds['client_secret'],
                'expires_at': int(time.time() + int(token.get('expires_in') or 0))}

    @classmethod
    def account(cls, access, request):
        """(account name, expiry text) from the account's own details."""
        data = call(request, 'GET', cls.API + '/rest/1.0/user', headers={'Authorization': 'Bearer ' + access})
        until = data.get('expiration') or ''
        text = ''
        if isinstance(until, str) and len(until) >= 10 and until[4:5] == '-':
            try:
                text = _expiry_text(time.mktime(time.strptime(until[:10], '%Y-%m-%d')), True)
            except (ValueError, OverflowError):
                text = ''
        if not text:
            text = _expiry_text(data.get('premium'), False)
        return str(data.get('username') or ''), text


class Premiumize(object):
    KEY = 'premiumize'
    NAME = 'Premiumize'
    PAGE = 'premiumize.me/device'
    TINT, GLYPH = 'FFFF375F', 'star.png'
    WINDOW = 'IOSSignInPremiumize.xml'
    API = 'https://www.premiumize.me'

    @classmethod
    def client_id(cls):
        return (os.environ.get('PREMIUMIZE_CLIENT_ID') or PREMIUMIZE_CLIENT_ID).strip()

    @classmethod
    def device_start(cls, request):
        if not cls.client_id():
            raise Problem('Premiumize sign-in is not set up in this build yet.', NOT_SET_UP)
        data = call(request, 'POST', cls.API + '/token', {'response_type': 'device_code', 'client_id': cls.client_id()})
        if not data.get('device_code') or not data.get('user_code'):
            raise Busy('Premiumize gave an answer this app cannot read.')
        url = str(data.get('verification_uri') or 'https://www.premiumize.me/device')
        return {'code': str(data['user_code']).upper(), 'device': str(data['device_code']), 'url': url, 'short': cls.PAGE,
                'expires': int(data.get('expires_in') or MAX_WAIT), 'interval': max(int(data.get('interval') or POLL_EVERY), 2)}

    @classmethod
    def device_check(cls, started, request):
        token = call(request, 'POST', cls.API + '/token', {'grant_type': 'device_code', 'code': started['device'], 'client_id': cls.client_id()})
        if token.get('pending') or not token.get('access_token'):
            return {}
        return {'access': token['access_token'], 'client_id': cls.client_id(), 'expires_at': int(time.time() + int(token.get('expires_in') or 0)) if token.get('expires_in') else ''}

    @classmethod
    def account(cls, access, request):
        data = call(request, 'GET', cls.API + '/api/account/info', headers={'Authorization': 'Bearer ' + access})
        if data.get('status') == 'error':
            raise Problem(str(data.get('message') or ''), str(data.get('code') or 'error'))
        return str(data.get('customer_id') or ''), _expiry_text(data.get('premium_until'), True)


SERVICES = {'realdebrid': RealDebrid, 'premiumize': Premiumize}


def sign_in(service, show, request=default_request, cancel=None, sleep=time.sleep, clock=time.monotonic, profile=None):
    """Whole flow. `show(code, short, url)` displays the code. Returns True once the sign-in is stored; raises source_contract.Outcome (canceled, expired, ...)."""
    try:
        started = service.device_start(request)
        show(started['code'], started['short'], started['url'])
        deadline = clock() + min(started['expires'], MAX_WAIT)
        wait = started['interval']
        while True:
            if cancel and cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            if clock() >= deadline:
                raise source_contract.Outcome(source_contract.EXPIRED)
            done = service.device_check(started, request)
            if done:
                try:
                    name, until = service.account(done['access'], request)
                except (Problem, Busy):
                    name, until = '', ''                    # the sign-in worked; the details can be asked again later
                done['account'], done['until'] = name, until
                if not more_token.save(service.KEY, done, profile):
                    raise source_contract.Outcome(source_contract.OFFLINE)
                return True
            sleep(wait)
    except (Problem, Busy) as error:
        if isinstance(error, Problem) and error.code == NOT_SET_UP:
            raise source_contract.Outcome(source_contract.UNSUPPORTED)
        raise source_contract.Outcome(outcome_for(error))


def sign_in_with_key(key, request=default_request, profile=None):
    """Premiumize with an API key (premiumize.me/account shows it): asked once with the key, saved only when Premiumize accepts it. Returns 'signed-in', 'empty', 'wrong-key', 'offline',
    'timeout' or 'refused'; the key is never in the answer, a log or an exception. The saved record says method=apikey so every later call sends it as Premiumize's apikey field."""
    key = (key or '').strip()
    if not key:
        return 'empty'
    try:
        data = call(request, 'GET', Premiumize.API + '/api/account/info?apikey=' + urllib.parse.quote(key, safe=''))
    except Problem:
        return 'wrong-key'
    except Busy as error:
        return {'timeout': 'timeout', 'refused': 'refused'}.get(getattr(error, 'kind', ''), 'offline')
    if data.get('status') != 'success':
        return 'wrong-key'      # Premiumize answers 200 with status=error for a key it does not know
    record = {'access': key, 'method': APIKEY, 'account': str(data.get('customer_id') or ''), 'until': _expiry_text(data.get('premium_until'), True)}
    return 'signed-in' if more_token.save('premiumize', record, profile) else 'offline'


def sign_out(key, profile=None):
    return more_token.clear(key, profile)


def details(key, profile=None):
    """(account, expiry text) saved at sign-in, for the menu's grey line."""
    record = more_token.read(key, profile)
    return record.get('account', ''), record.get('until', '')

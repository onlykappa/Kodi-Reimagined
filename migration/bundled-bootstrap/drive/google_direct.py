"""Direct Google OAuth: PKCE, a one-time loopback page and Google token refresh.

Build credentials are read from google_direct.json; token ownership fingerprints
are stored privately in google-direct.json. No credentials are committed to Git.
This module is also copied into clouddrive/common/remote at build time.
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def t(english, ctx=''):
    """The app's word in the chosen language. The build copies this file into another add-on, where the list is not on the path: it is looked for in the bootstrap add-on,
    and the English given is the answer when it cannot be had. Never an import error (the Drive service ended at start over one, 1.3 build 1302)."""
    try:
        try:
            import reimagined_words
        except ImportError:
            import xbmcaddon
            sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))
            import reimagined_words
        return reimagined_words.t(english, ctx)
    except Exception:
        return english

AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
SCOPE = 'https://www.googleapis.com/auth/drive.file'
LIFETIME = 300          # seconds a sign-in may take at Google (the page's timer is set to this)
CONFIG_NAME = 'google_direct.json'
STATE_NAME = 'google-direct.json'

SIGNIN_MARK = 'KodiIOS.GoogleSignIn'   # window property: the time a sign-in began; while it is fresh the app stays awake (Safari needs the one-time page on this phone)

SESSIONS = {}           # pin -> {'server', 'verifier', 'state', 'code', 'error', 'redirect', 'began'}
LOCK = threading.RLock()

DONE_PAGE = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
             '<title>Kodi</title><style>body{font:-apple-system-body;font-family:-apple-system,sans-serif;background:#000;color:#fff;text-align:center;padding:18vh 24px}'
             'h1{font-size:28px}p{color:#aeaeb2;font-size:19px;line-height:1.4}</style></head><body><h1>%s</h1><p>%s</p></body></html>')


def mark(window, now=time.time):
    window.setProperty(SIGNIN_MARK, '%.0f' % now())


def active(window, now=time.time):
    """True while a sign-in is open (the app must not be suspended while the person is at Google in Safari)."""
    try:
        return 0 <= now() - float(window.getProperty(SIGNIN_MARK) or 0) < LIFETIME
    except (TypeError, ValueError):
        return False


def log(message):
    try:
        import xbmc
        xbmc.log('Kodi iOS Google sign-in: ' + message, xbmc.LOGINFO)
    except Exception:
        pass


class ConfigError(RuntimeError):
    """A build without the direct OAuth client cannot sign in."""


class Stopped(RuntimeError):
    """The person, or Google's own page, ended the sign-in."""


class Refused(RuntimeError):
    """Google answered, but gave no tokens for the sign-in (build 1406: HTTP 401 invalid_client, and the person saw nothing)."""


def plain_words(error):
    """What the person reads when a sign-in ends with one of the two."""
    return t('Sign-in stopped') if isinstance(error, Stopped) else t('Google did not accept the sign-in. Try again. If it happens again, the app needs an update.')


# ---- settings ---------------------------------------------------------------------------------------------------------------------------------------------

def _here():
    return os.path.dirname(os.path.abspath(__file__))


def config(path=None):
    """(client id, client secret) from google_direct.json, or None when this build has none."""
    path = path or os.path.join(_here(), CONFIG_NAME)
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    client, secret = str(data.get('client_id') or '').strip(), str(data.get('client_secret') or '').strip()
    return (client, secret) if client and secret else None


def state_path():
    try:
        import xbmcvfs
        folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    except Exception:
        folder = os.path.join(_here(), 'profile')
    return os.path.join(folder, STATE_NAME)


def load_state(path=None):
    try:
        with open(path or state_path(), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(state, path=None):
    path = path or state_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(state, handle)
    except OSError:
        pass


def fingerprint(refresh_token):
    return hashlib.sha256(str(refresh_token).encode()).hexdigest()[:32]


def owns(refresh_token, path=None):
    """True for a refresh token issued through this direct client on this phone."""
    return fingerprint(refresh_token) in (load_state(path).get('tokens') or [])


def sign_in_kind(account, path=None):
    """'direct' for a sign-in made through this direct client (it can only see the files and folders Kodi created, drive.file), 'older' for any other saved sign-in (the ones made through the
    retired sign-in server, which had read access to the whole Drive), 'unknown' when the account holds no refresh token. Never returns or logs the token."""
    refresh = ((account or {}).get('access_tokens') or {}).get('refresh_token') if isinstance(account, dict) else None
    if not refresh:
        return 'unknown'
    return 'direct' if owns(refresh, path) else 'older'


# ---- the flow ---------------------------------------------------------------------------------------------------------------------------------------------

def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode()


def pkce():
    verifier = b64url(secrets.token_bytes(48))
    return verifier, b64url(hashlib.sha256(verifier.encode()).digest())


def auth_url(client, redirect, state, challenge, scope=SCOPE):
    return AUTH + '?' + urllib.parse.urlencode({
        'client_id': client, 'redirect_uri': redirect, 'response_type': 'code', 'scope': scope, 'state': state,
        'code_challenge': challenge, 'code_challenge_method': 'S256', 'access_type': 'offline', 'prompt': 'consent'})


def _handler(session):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, title, text):
            body = (DONE_PAGE % (title, text)).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parts = urllib.parse.urlsplit(self.path)
            if parts.path != '/':
                return self._send(404, t('Not here'), t('Go back to Kodi.'))
            query = urllib.parse.parse_qs(parts.query)
            if (query.get('state') or [''])[0] != session['state']:   # a stray visit, not the answer to this sign-in
                return self._send(400, t('Not this sign-in'), t('Go back to Kodi and open the link again.'))
            if query.get('error'):
                session['error'] = (query['error'][0] or 'denied')[:60]
                return self._send(200, t('Sign-in stopped'), t('Go back to Kodi. Nothing was changed.'))
            if not query.get('code'):
                return self._send(400, t('No code'), t('Go back to Kodi and open the link again.'))
            session['code'] = query['code'][0]
            self._send(200, t('You are signed in'), t('Go back to Kodi. It finishes by itself.'))
    return Handler


def create_pin(provider_name='googledrive', cfg=None, now=time.time, path=None):
    """The add-on's pin_info for this sign-in: {'pin', 'password', 'url' (Google's page), 'expires_in'}, Starts the one-time web server on this phone."""
    cfg = cfg or config()
    if cfg is None:
        raise ConfigError('Google Drive sign-in is not configured in this build.')
    verifier, challenge = pkce()
    session = {'verifier': verifier, 'state': b64url(secrets.token_bytes(18)), 'code': '', 'error': '', 'began': now()}
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), _handler(session))
    server.daemon_threads = True
    session['server'] = server
    session['redirect'] = 'http://127.0.0.1:%d' % server.server_address[1]
    threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True).start()
    pin = b64url(secrets.token_bytes(6))
    with LOCK:
        for old in [k for k, v in SESSIONS.items() if now() - v['began'] > LIFETIME]:
            _close(old)
        SESSIONS[pin] = session
    try:
        import xbmcgui
        mark(xbmcgui.Window(10000), now)
    except Exception:
        pass
    log('opened the one-time page on this phone (port %d)' % server.server_address[1])
    return {'pin': pin, 'password': b64url(secrets.token_bytes(8)), 'expires_in': LIFETIME, 'provider': provider_name,
            'url': auth_url(cfg[0], session['redirect'], session['state'], challenge)}


def _close(pin):
    with LOCK:
        session = SESSIONS.pop(pin, None)
    if session:
        try:
            session['server'].shutdown()
            session['server'].server_close()
        except Exception:
            pass


def _post(url, fields, context=None, timeout=20):
    """(status, parsed JSON) of a form POST; an HTTP error is an answer, not an exception."""
    # The app's own name, written out and not taken from web_name: the build copies this file alone into the Drive add-on, where web_name is not there.
    request = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(), headers={'User-Agent': 'KodiReimagined', 'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context or tls()) as reply:
            return reply.status, json.loads(reply.read().decode() or '{}')
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read().decode() or '{}')
        except ValueError:
            return error.code, {}


def tls():
    try:
        from clouddrive.common.remote.request import tls_context
        return tls_context()
    except Exception:
        import ssl
        return ssl.create_default_context()


def fetch(pin_info, cfg=None, post=None, now=time.time, path=None):
    """{} while the person has not finished; the tokens once Google's answer arrived and was traded. Raises when Google refused."""
    pin = pin_info.get('pin')
    with LOCK:
        session = SESSIONS.get(pin)
    if session is None:
        raise RuntimeError('This sign-in is not open any more')
    if session['error']:
        _close(pin)
        raise Stopped('Google sign-in stopped (%s)' % session['error'])
    if not session['code']:
        return {}
    cfg = cfg or config()
    status, answer = (post or _post)(TOKEN, {'grant_type': 'authorization_code', 'code': session['code'], 'client_id': cfg[0], 'client_secret': cfg[1],
                                             'redirect_uri': session['redirect'], 'code_verifier': session['verifier']})
    _close(pin)
    if status != 200 or not answer.get('access_token') or not answer.get('refresh_token'):
        raise Refused('Google did not give the sign-in tokens (HTTP %s %s)' % (status, str(answer.get('error') or '')[:40]))
    state = load_state(path)
    state['tokens'] = ([fingerprint(answer['refresh_token'])] + [t for t in state.get('tokens') or [] if t != fingerprint(answer['refresh_token'])])[:8]
    save_state(state, path)
    try:
        import xbmcgui
        xbmcgui.Window(10000).clearProperty(SIGNIN_MARK)
    except Exception:
        pass
    log('signed in')
    return {'access_token': answer['access_token'], 'refresh_token': answer['refresh_token'], 'expires_in': int(answer.get('expires_in') or 3600),
            'token_type': answer.get('token_type') or 'Bearer', 'scope': answer.get('scope') or ''}


def signin_status(status, refresh_token):
    """Keep the existing account-specific signed-out marker; never store a token."""
    try:
        import xbmcgui
        home = xbmcgui.Window(10000)
        if status == 200:
            home.clearProperty('KodiIOS.DriveSignedOut')
        elif status in (400, 401):
            mark = hashlib.sha1(str(refresh_token or '').encode('utf-8')).hexdigest()[:12] if refresh_token else '1'
            home.setProperty('KodiIOS.DriveSignedOut', mark)
    except ImportError:
        pass


def refresh(refresh_token, cfg=None, post=None, path=None):
    """Refresh only a locally owned token; reject unknown grants before any request."""
    if not owns(refresh_token, path):
        signin_status(401, refresh_token)
        raise urllib.error.HTTPError(TOKEN, 401, 'Sign in to Google Drive again', {}, None)
    cfg = cfg or config()
    if cfg is None:
        signin_status(401, refresh_token)
        raise urllib.error.HTTPError(TOKEN, 401, 'Sign in to Google Drive again', {}, None)
    status, answer = (post or _post)(TOKEN, {'grant_type': 'refresh_token', 'refresh_token': refresh_token, 'client_id': cfg[0], 'client_secret': cfg[1]})
    signin_status(status, refresh_token)
    if status != 200 or not answer.get('access_token'):
        raise urllib.error.HTTPError(TOKEN, status, str(answer.get('error') or 'refresh failed')[:60], {}, None)
    return {'access_token': answer['access_token'], 'expires_in': int(answer.get('expires_in') or 3600)}

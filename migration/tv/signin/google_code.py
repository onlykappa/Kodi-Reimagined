

# ---- added by the TV version (migration/tv/signin/google_code.py) -------------------------------------------------------------------------------------------
# On a PC or a phone Google opens in the browser of the same device and comes back to 127.0.0.1. A TV has no browser: Google's sign-in for TVs gives a code to
# type on any phone or computer (https://developers.google.com/identity/protocols/oauth2/limited-input-device). It needs a client of the kind "TVs and Limited Input devices".
DEVICE = 'https://oauth2.googleapis.com/device/code'
GRANT = 'urn:ietf:params:oauth:grant-type:device_code'


def create_pin(provider_name='googledrive', cfg=None, now=time.time, path=None, post=None):
    cfg = cfg or config()
    if cfg is None:
        raise ConfigError('Google Drive sign-in is not set up in this TV version yet.')
    status, answer = (post or _post)(DEVICE, {'client_id': cfg[0], 'scope': SCOPE})
    if status != 200 or not answer.get('user_code') or not answer.get('device_code'):
        raise RuntimeError('Google did not give a code (HTTP %s %s)' % (status, str(answer.get('error') or '')[:40]))
    pin = b64url(secrets.token_bytes(6))
    wait = max(5, int(answer.get('interval') or 5))
    SESSIONS[pin] = {'device': answer['device_code'], 'wait': wait, 'next': now() + wait, 'began': now()}
    return {'pin': pin, 'password': '', 'expires_in': min(int(answer.get('expires_in') or 1800), 1800), 'provider': provider_name, 'user_code': answer['user_code'],
            'url': answer.get('verification_url') or 'https://www.google.com/device'}


def fetch(pin_info, cfg=None, post=None, now=time.time, path=None):
    """{} while the person has not finished, else the tokens. Raises when Google refused or the code ran out."""
    session = SESSIONS.get(pin_info.get('pin'))
    if session is None:
        raise RuntimeError('This sign-in is not open any more')
    if now() < session['next']:
        return {}
    cfg = cfg or config()
    status, answer = (post or _post)(TOKEN, {'grant_type': GRANT, 'device_code': session['device'], 'client_id': cfg[0], 'client_secret': cfg[1]})
    error = str(answer.get('error') or '')
    if status != 200 and (error in ('authorization_pending', 'slow_down') or status >= 500):
        session['wait'] += 5 if error == 'slow_down' else 0
        session['next'] = now() + session['wait']
        return {}
    SESSIONS.pop(pin_info.get('pin'), None)
    if status != 200 or not answer.get('access_token') or not answer.get('refresh_token'):
        raise RuntimeError('Google sign-in stopped (%s)' % (error[:40] or status))
    state = load_state(path)
    mine = fingerprint(answer['refresh_token'])
    state['tokens'] = ([mine] + [t for t in state.get('tokens') or [] if t != mine])[:8]
    save_state(state, path)
    log('signed in')
    return {'access_token': answer['access_token'], 'refresh_token': answer['refresh_token'], 'expires_in': int(answer.get('expires_in') or 3600),
            'token_type': answer.get('token_type') or 'Bearer', 'scope': answer.get('scope') or ''}

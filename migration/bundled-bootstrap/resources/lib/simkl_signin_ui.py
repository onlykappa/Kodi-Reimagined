"""What the person sees when signing in to Simkl (Version 1.1, board docs/design/simkl-mockups.html, screen 2): the same code sheet Real-Debrid and Premiumize use
(signin_sheet.py, window IOSSignInSimkl.xml): "Sign in to Simkl", "Enter the code at simkl.com/pin on any device.", YOUR CODE, Open link (and Copy code on Windows) and Cancel.
The other states (signed in, code ran out, cannot reach Simkl, Simkl not set up yet) are the app's choice sheet, the same sheet the other sign-ins end on.

Simkl's OAuth2 device flow (start_device, then polling every `interval` seconds; 'slow_down' adds 5 seconds).
Plain Python: the sheet, the closer, the notices, the clock and the Simkl requests are injected, so every rule is tested without Kodi. The access token only ever travels from
simkl_api.poll_device to simkl_api.save_token: it is never put in a log, a notice, a sheet or a return value."""
import os
import threading
import time

import simkl_api
from reimagined_words import t

PAGE = 'simkl.com/pin'
URL = 'https://simkl.com/pin'
WINDOW = 'IOSSignInSimkl.xml'
MAX_ERRORS = 3          # polls in a row that could not reach Simkl before the sheet says so


def minutes_text(seconds):
    """'Works for 15 minutes' from the seconds the code lasts."""
    minutes = max(1, int(round(float(seconds or 0) / 60.0)))
    return t('Works for %d minute' if minutes == 1 else 'Works for %d minutes') % minutes


def pin_spec(code, expires_in=900, can_open=False):
    """The sheet for a pending sign-in (signin_sheet.choose draws the code sheet from its `signin` block; the rows are the plain choice sheet's fallback)."""
    where = t('your browser') if os.name == 'nt' else t('Safari')
    rows = [{'label': str(code) if '-' in str(code) else ' '.join(str(code)), 'detail': t('Enter it at %s on any device. %s.') % (PAGE, minutes_text(expires_in)), 'inert': True}]
    if can_open:
        rows.append({'label': t('Open link'), 'detail': t('Opens Simkl in %s. Come back to Kodi afterwards.') % where})
    return {'heading': t('Sign in to Simkl'), 'sub': t('Waiting for you to finish'), 'rows': rows, 'button': t('Cancel'),
            'signin': {'window': WINDOW, 'copy': os.name == 'nt', 'code': str(code), 'expires': minutes_text(expires_in), 'can_open': bool(can_open)}}


def done_spec(account=''):
    """Signed in: a hero line and Done (screen 2, B)."""
    return {'heading': t('Signed in to Simkl'), 'sub': ((account + '. ') if account else '') + t('What you watch in Kodi is now marked on Simkl. The first sync runs in the background.'),
            'rows': [], 'button': t('Done'), 'capsule': True, 'tile_tint': 'FFD1D1D6', 'tile_letter': 'S'}


def expired_spec():
    """The code ran out (screen 2, C): Get a new code, Cancel."""
    return {'heading': t('That code ran out'), 'sub': t('Get a new one to try again.'), 'rows': [{'label': t('Get a new code'), 'detail': '', 'primary': True}], 'button': t('Cancel'), 'capsule': True,
            'tile_tint': 'FFD1D1D6', 'tile_letter': 'S'}


def network_spec():
    return {'heading': t("Can't reach Simkl"), 'sub': t('Check your connection and try again.'), 'rows': [{'label': t('Try again'), 'detail': '', 'primary': True}], 'button': t('Cancel'), 'capsule': True,
            'tile_tint': 'FFD1D1D6', 'tile_letter': 'S'}


def not_set_up_spec():
    """No Simkl client id in this build (simkl_api.client_id() is empty): nothing is asked of Simkl and nothing changes."""
    return {'heading': t('Simkl is not set up yet'), 'sub': t('This version of the app has no Simkl key yet, so it cannot sign in. Nothing was changed. Trakt works as before.'),
            'rows': [], 'button': 'OK', 'capsule': True, 'tile_tint': 'FFD1D1D6', 'tile_letter': 'S'}


def _name(api, profile, request):
    """The Simkl account's name ('' when Simkl does not say or cannot be asked)."""
    try:
        return api.account(profile, request) or ''
    except Exception:
        return ''


def run(choose, close, notify, request=None, profile=None, sleep=None, clock=None, open_link=None, api=None):
    """Sign in to Simkl. Returns 'signed-in', 'canceled', 'not-set-up', 'expired' or 'network'.
    choose(spec) shows a sheet and returns the answer (1 = Open link on the code sheet, 0 = the first row of a choice sheet, -1 = Cancel); close() closes the code sheet
    from the polling thread; notify(kind, title, text) puts up a notice; `api` is the Simkl module (simkl_api; a fake in tests)."""
    api = api or simkl_api
    sleep = sleep or time.sleep
    clock = clock or time.time
    if not api.client_id():
        choose(not_set_up_spec())
        return 'not-set-up'
    while True:
        try:
            pin = api.start_device(request)
        except api.Problem as problem:
            if problem.kind == 'not_set_up':
                choose(not_set_up_spec())
                return 'not-set-up'
            if choose(network_spec()) == 0:
                continue
            return 'network'
        outcome = _wait(pin, choose, close, request, profile, sleep, clock, open_link, api)
        if outcome == 'signed-in':
            notify('info', t('Simkl is signed in'), t('What you watch is now marked on Simkl.'))
            choose(done_spec(_name(api, profile, request)))
            return 'signed-in'
        if outcome == 'canceled':
            return 'canceled'
        if outcome == 'not-set-up':      # Simkl does not know this app's client id (401 invalid_client): nothing more can be done from here
            choose(not_set_up_spec())
            return 'not-set-up'
        again = choose(expired_spec() if outcome == 'expired' else network_spec())
        if again != 0:
            return outcome


def _wait(pin, choose, close, request, profile, sleep, clock, open_link, api):
    """Shows the code sheet while a worker polls Simkl. -> 'signed-in', 'canceled', 'expired' or 'network'."""
    stop, result = threading.Event(), {}
    url = URL
    for field in ('verification_url_complete', 'verification_url'):
        if str(pin.get(field) or '').startswith('https://simkl.com/'):
            url = pin[field]
            break
    ends = clock() + int(pin.get('expires_in') or 900)
    wait = [max(2, int(pin.get('interval') or 5))]       # a list so the worker can add 5 s on slow_down

    def work():
        errors = 0
        try:
            while not stop.is_set():
                if clock() >= ends:
                    result['kind'] = 'expired'
                    return
                state, tokens = api.poll_device(pin['device_code'], request)
                if state == 'signed_in':
                    if api.save_token(profile, tokens['access'], '', tokens.get('refresh', ''), tokens.get('expires_at', 0)):
                        result['kind'] = 'signed-in'
                        name = _name(api, profile, request)   # kept for Accounts ("user_a . syncing"); not knowing it never undoes the sign-in
                        if name:
                            api.save_token(profile, tokens['access'], name, tokens.get('refresh', ''), tokens.get('expires_at', 0))
                    else:
                        result['kind'] = 'network'
                    return
                if state == 'expired':
                    result['kind'] = 'expired'
                    return
                if state == 'invalid_client':
                    result['kind'] = 'not-set-up'
                    return
                if state == 'slow_down':
                    wait[0] += 5
                errors = errors + 1 if state == 'error' else 0
                if errors >= MAX_ERRORS:
                    result['kind'] = 'network'
                    return
                for _ in range(wait[0]):
                    if stop.is_set():
                        return
                    sleep(1)
        finally:
            if not stop.is_set():
                close()      # the sign-in arrived or failed: the sheet goes away by itself

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    while True:
        picked = choose(pin_spec(pin['user_code'], pin.get('expires_in') or 900, can_open=open_link is not None))
        if picked == 1 and open_link is not None and worker.is_alive():
            open_link(url)
            continue
        break
    stop.set()
    worker.join(10)
    return result.get('kind') or 'canceled'

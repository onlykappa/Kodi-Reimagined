"""What the person sees when signing in to Real-Debrid or Premiumize (Version 1.1): the twin of torbox_signin_ui.py, one module for both. Plain Python: the sheet, the closer and the
notices are injected, so every rule is tested without Kodi. The code sheet is the same one AllDebrid and TorBox use (signin_sheet.py); wording follows the UI policy: plain, short, one
recovery step. Signing out is done from the Debrid services menu (debrid_services.py), not here."""
import os
import threading

import more_debrid
import source_contract
from reimagined_words import t


def outcome_text(service):
    n = service.NAME
    return {
        source_contract.EXPIRED: (t('The code expired'), t('Open Debrid services and get a new code.')),
        source_contract.OFFLINE: (t("Can't reach %s") % n, t('Check your connection and try again.')),
        source_contract.TIMEOUT: (t('%s did not answer') % n, t('Try again in a moment.')),
        source_contract.REFUSED: (t('%s asked to wait') % n, t('Try again in a minute.')),
        source_contract.UNSUPPORTED: (t('Sign-in did not finish'), t('Try again.')),
    }


def pin_spec(service, code, short='', can_open=False):
    """The sheet for a pending sign-in: the code is the first row, then (when this build can open a link) Open link; Cancel is the button."""
    where = t('your browser') if os.name == 'nt' else t('Safari')
    rows = [{'label': ' '.join(str(code)), 'detail': t('Enter it at %s on any device. It works for 10 minutes.') % (short or service.PAGE), 'inert': True}]
    if can_open:
        rows.append({'label': t('Open link'), 'detail': t('Opens %s in %s. Come back to Kodi afterwards.') % (service.NAME, where)})
    return {'heading': t('Sign in to %s') % service.NAME, 'sub': t('Waiting for you to enter the code'), 'rows': rows, 'button': t('Cancel'),
            'signin': {'window': service.WINDOW, 'copy': os.name == 'nt', 'code': str(code), 'expires': t('Works for 10 minutes'), 'can_open': bool(can_open)}}


KEY_PAGE = 'premiumize.me/account'
KEY_URL = 'https://www.premiumize.me/account'
KEY_PROBLEMS = {
    'wrong-key': ('That key was not accepted', 'Copy it again from %s.' % KEY_PAGE),
    'offline': ("Can't reach Premiumize", 'Check your connection and try again.'),
    'timeout': ('Premiumize did not answer', 'Try again in a moment.'),
    'refused': ('Premiumize asked to wait', 'Try again in a minute.'),
}


def method_spec(code_ready):
    """Premiumize asks how to sign in: an API key first (needs nothing from the app's owner), the code only when this build has a client id for it."""
    rows = [{'label': t('Use an API key'), 'detail': t('Copy it from %s and paste it here.') % KEY_PAGE}]
    if code_ready:
        rows.append({'label': t('Sign in with a code'), 'detail': t('Enter a code at %s.') % more_debrid.Premiumize.PAGE})
    return {'heading': t('Sign in to Premiumize'), 'sub': t('Choose how'), 'rows': rows, 'button': t('Cancel')}


def key_spec(can_open):
    """The sheet before the keyboard, like the code sheet and the Subtitles key page: where the key is, Open premiumize.me (when this build can open a link) and Enter key."""
    rows = []
    if can_open:
        rows.append({'label': t('Open premiumize.me'), 'detail': t('Opens %s in %s. Copy your API key there, then come back.') % (KEY_PAGE, t('your browser') if os.name == 'nt' else t('Safari'))})
    rows.append({'label': t('Enter key'), 'detail': t('Opens a box to paste the key into.')})
    return {'heading': t('Premiumize API key'), 'sub': t('Your key is shown at %s.') % KEY_PAGE, 'rows': rows, 'button': t('Cancel')}


def card_step(action, typed, request=more_debrid.default_request, profile=None):
    """One press on the Windows key card (IOSPremiumizeKey.xml, like the Subtitles key card): returns (state, note); state is 'ask' (stay), 'saved' or 'closing'. The key never appears in the note."""
    if action == 'later':
        return 'closing', ''
    if action == 'open':
        return 'ask', t('Copy your key on that page, then choose Paste key.')
    if action == 'paste':
        if not (typed or '').strip():
            return 'ask', t('No key entered.') if typed is not None else ''
        result = more_debrid.sign_in_with_key(typed, request, profile)
        if result == 'signed-in':
            return 'saved', t('Saved. Premiumize is signed in.')
        return 'ask', '%s. %s' % tuple(t(w) for w in KEY_PROBLEMS.get(result, KEY_PROBLEMS['offline']))
    return 'ask', ''


def run_key(ask, notify, request=more_debrid.default_request, profile=None, choose=None, open_link=None):
    """The API-key sign-in: `ask()` shows the keyboard (hidden input) and returns what was typed, '' when cancelled. Returns 'signed-in', 'canceled' or the failure word. The key is
    checked with Premiumize before it is saved, and is never put in a notice, a log or the return value."""
    if choose is not None:
        enter = 1 if open_link is not None else 0
        while True:
            picked = choose(key_spec(open_link is not None))
            if open_link is not None and picked == 0:
                open_link(KEY_URL)
                continue
            if picked != enter:
                return 'canceled'
            break
    typed = (ask() or '').strip()
    if not typed:
        return 'canceled'
    result = more_debrid.sign_in_with_key(typed, request, profile)
    if result == 'signed-in':
        notify('info', t('Premiumize is signed in'), t('Key saved on this device.'))
        return result
    title, text = (t(w) for w in KEY_PROBLEMS.get(result, KEY_PROBLEMS['offline']))
    notify('problem', title, text)
    return result


def run(service, choose, close, notify, request=more_debrid.default_request, profile=None, sleep=None, clock=None, open_link=None):
    """Sign in. Returns 'signed-in', 'canceled' or the outcome name of a failure."""
    stop, shown, result = threading.Event(), threading.Event(), {}
    spec, where = {}, {}

    def show(code, short, url):
        spec.update(pin_spec(service, code, short, can_open=open_link is not None))
        where['url'] = url if str(url or '').startswith('https://') else 'https://' + service.PAGE
        shown.set()

    def work():
        kwargs = {}
        if sleep:
            kwargs['sleep'] = sleep
        if clock:
            kwargs['clock'] = clock
        try:
            result['ok'] = more_debrid.sign_in(service, show, request, cancel=stop.is_set, profile=profile, **kwargs)
        except source_contract.Outcome as outcome:
            result['kind'] = outcome.kind
        finally:
            shown.set()
            if not stop.is_set():
                close()      # the sign-in arrived, or it failed: the sheet goes away by itself
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    shown.wait(30)
    while spec:
        picked = choose(spec)
        if picked == 1 and open_link is not None and worker.is_alive():
            open_link(where['url'])
            continue
        break
    stop.set()
    worker.join(10)
    if result.get('ok'):
        notify('info', t('%s is signed in') % service.NAME, t('Sign-in saved.'))
        return 'signed-in'
    kind = result.get('kind')
    if kind in (None, source_contract.CANCELED):
        return 'canceled'
    title, text = outcome_text(service).get(kind, outcome_text(service)[source_contract.UNSUPPORTED])
    notify('problem', title, text)
    return kind

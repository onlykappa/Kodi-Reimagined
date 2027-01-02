"""What the person sees when signing in to TorBox in the app: the twin of debrid_signin_ui.py. Plain Python: the choice sheet, the closer and the notices are
injected, so every rule is tested without Kodi. The sheet is the app's own choice sheet (no new layout); the prettier sheet for people who now have two debrid
services is a separate piece of work (mockup first, owner 2026-12-04). Wording follows the UI policy: plain, short, one recovery step.
"""
import threading

import device_words
import source_contract
import torbox
import torbox_account
import torbox_token
from reimagined_words import t

HEADING = 'Sign in to TorBox'
PAGE = 'tor.box/link'
UPGRADE = 'https://torbox.app/subscription'   # TorBox's own plans page; nothing about prices or trials is promised here
NO_SUBSCRIPTION = 'no-subscription'
OUTCOME_TEXT = {
    source_contract.EXPIRED: ('The code expired', 'Open Accounts and try again.'),
    source_contract.OFFLINE: ('TorBox could not be reached', 'Check your connection and try again.'),
    source_contract.TIMEOUT: ('TorBox did not answer', 'Try again in a moment.'),
    source_contract.REFUSED: ('TorBox asked to wait', 'Try again in a minute.'),
    source_contract.UNSUPPORTED: ('Sign-in did not finish', 'Try again.'),
}


def pin_spec(code, short='', can_open=False):
    """The sheet for a pending sign-in: the code is the first row, then (when this build can open a link) Open link; Cancel is the button."""
    rows = [{'label': ' '.join(str(code)), 'detail': t('Enter it at %s on any device. It works for 10 minutes.') % (short or PAGE), 'inert': True}]
    if can_open:
        rows.append({'label': t('Open link'), 'detail': t('Opens TorBox in Safari. Come back to Kodi afterwards.')})
    return {'heading': t(HEADING), 'sub': t('Waiting for you to enter the code'), 'rows': rows, 'button': t('Cancel'),
            'signin': {'window': 'IOSSignInTorBox.xml', 'code': str(code), 'expires': t('Works for 10 minutes'), 'can_open': can_open}}   # the sign-in sheet (signin_sheet.py); the rows stay for the plain choice sheet


def subscription_spec():
    """Signed in, but TorBox says the account is on the free plan."""
    return {'heading': t('Subscription needed'), 'sub': t('You’re signed in to TorBox, but the free plan can’t stream yet.'),
            'rows': [{'label': t('Open TorBox'), 'detail': t('Opens its plans page in Safari. Kodi checks again when you come back.')},
                     {'label': t('Use AllDebrid instead'), 'detail': t('Sign in to AllDebrid in Accounts.')}],
            'button': t('Not now')}


def subscription(choose, notify, open_link=None, recheck=None):
    """The sheet for a signed-in account on the free plan. Returns 'signed-in' once TorBox says it is paid (checked when the person is back), else 'no-subscription'."""
    opened = False
    while True:
        picked = choose(subscription_spec())
        if opened and recheck is not None and recheck():
            notify('info', t('TorBox is ready'), t('Streams can use it now.'))
            return 'signed-in'
        if picked == 0 and open_link is not None:
            open_link(UPGRADE)
            opened = True
            continue
        if picked == 1:
            notify('info', t('Use AllDebrid'), t('Open Accounts and sign in to AllDebrid.'))
        return NO_SUBSCRIPTION


def signed_in_spec():
    return {'heading': 'TorBox', 'chip': t('Signed in on ') + device_words.this_device('phone'), 'chip_kind': 'good', 'tile_tint': 'FF3FB950', 'tile_glyph': 'box.png',
            'rows': [{'label': t('Sign out'), 'detail': t('Removes the key from %s.') % device_words.this_device('phone'), 'danger': True, 'tint': 'FF4A2523', 'glyph': 'xmark.png'}],
            'button': t('Done')}


def run(choose, close, notify, request=torbox.default_request, manage=False, profile=None, health=None, sleep=None, clock=None, open_link=None, again=False,
        subscribe=False, recheck=None, share=None):
    """Sign in (or, when already signed in with `manage`, sign out). Returns 'signed-in', 'signed-out', 'canceled' or the outcome name of a failure."""
    if subscribe:
        return subscription(choose, notify, open_link, recheck)
    if (torbox_token.own(profile) and not again) or manage:
        if choose(signed_in_spec()) == 0:
            torbox_account.sign_out(profile)
            notify('info', t('TorBox signed out'), t('This phone no longer holds a key.'))
            return 'signed-out'
        return 'canceled'
    stop, shown, result = threading.Event(), threading.Event(), {}
    spec, where = {}, {}

    def show(code, short, url):
        spec.update(pin_spec(code, short, can_open=open_link is not None))
        where['url'] = url if str(url or '').startswith('https://') else 'https://torbox.app/oauth/device'
        shown.set()

    def work():
        kwargs = {}
        if sleep:
            kwargs['sleep'] = sleep
        if clock:
            kwargs['clock'] = clock
        try:
            result['ok'] = torbox_account.sign_in(show, request, cancel=stop.is_set, profile=profile, health=health, share=share, **kwargs)
        except source_contract.Outcome as outcome:
            result['kind'] = outcome.kind
        finally:
            shown.set()
            if not stop.is_set():close()   # the person already left the sheet: closing "all" again dropped Kodi out of Accounts (PC build 90)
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
    if result.get('ok') and health is not None and torbox_account.unpaid(health.data):
        return subscription(choose, notify, open_link, recheck)
    if result.get('ok'):
        notify('info', t('TorBox is signed in'), t('Streams can use it now.'))
        return 'signed-in'
    kind = result.get('kind')
    if kind in (None, source_contract.CANCELED):
        return 'canceled'
    title, text = (t(w) for w in OUTCOME_TEXT.get(kind, OUTCOME_TEXT[source_contract.UNSUPPORTED]))
    notify('problem', title, text)
    return kind

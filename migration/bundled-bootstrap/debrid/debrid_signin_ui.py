"""What the person sees when signing in to AllDebrid in the app (step 17 screens). Plain Python: the choice sheet, the closer and the notices are injected,
so every rule is tested without Kodi. The sheet is the app's own choice sheet (no new layout); wording follows the UI policy: plain, short, nothing cut off,
one recovery step.
"""
import os
import threading

import alldebrid
import debrid_account
import debrid_token
import source_contract
from reimagined_words import t

HEADING = 'Sign in to AllDebrid'
OUTCOME_TEXT = {
    source_contract.EXPIRED: ('The code expired', 'Open Accounts and try again.'),
    source_contract.OFFLINE: ('AllDebrid could not be reached', 'Check your connection and try again.'),
    source_contract.TIMEOUT: ('AllDebrid did not answer', 'Try again in a moment.'),
    source_contract.REFUSED: ('AllDebrid refused the sign-in', 'Open the e-mail AllDebrid sent you, then try again.'),
    source_contract.UNSUPPORTED: ('Sign-in did not finish', 'Please try again.'),
}


PAGE = 'https://alldebrid.com/pin/'
UPGRADE = 'https://alldebrid.com/offer/'   # AllDebrid's own subscription page; nothing about the trial is promised here
NO_SUBSCRIPTION = 'no-subscription'


def pin_spec(pin, url='', can_open=False):
    """The sheet for a pending sign-in: the code is the first row, then (when this build can open a link) Open link; Cancel is the button."""
    page = 'alldebrid.com/pin'
    rows = [{'label': ' '.join(str(pin)), 'detail': t('Enter it at %s on any device. It works for 10 minutes.') % page, 'inert': True}]
    if can_open:   # owner, 2026-11-29: a direct Open link instead of typing the address
        rows.append({'label': t('Open link'), 'detail': t('Opens AllDebrid in Safari. Come back to Kodi afterwards.')})
    return {'heading': t(HEADING), 'sub': t('Waiting for you to enter the code'), 'rows': rows, 'button': t('Cancel'),
            'signin': {'window': 'IOSSignInAllDebrid.xml', 'code': str(pin), 'expires': t('Works for 10 minutes'), 'can_open': can_open}}   # the sign-in sheet (signin_sheet.py); the rows stay for the plain choice sheet


def subscription_spec():
    """Owner-approved (set-up-kodi-subscription-mockups.html, screen 1): signed in, but AllDebrid says the account has no active subscription."""
    return {'heading': t('Subscription needed'), 'sub': t('You\u2019re signed in to AllDebrid, but this account can\u2019t stream yet.'),
            'rows': [{'label': t('Open AllDebrid'), 'detail': t('Opens its upgrade page in Safari. Kodi checks again when you come back.')},
                     {'label': t('Use a VPN instead'), 'detail': t('Kodi then finds torrent sources by itself.')}],
            'button': t('Not now')}


def subscription(choose, notify, open_link=None, recheck=None):
    """The sheet for a signed-in account without a subscription. Returns 'signed-in' once AllDebrid says it is paid (checked when the person is back), else 'no-subscription'."""
    opened = False
    while True:
        picked = choose(subscription_spec())
        if opened and recheck is not None and recheck():
            notify('info', t('AllDebrid is ready'), t('Streams can use it now.'))
            return 'signed-in'
        if picked == 0 and open_link is not None:
            open_link(UPGRADE)
            opened = True
            continue
        if picked == 1:
            notify('info', t('Use a P2P VPN'), t('Turn on a VPN that allows P2P. Kodi then finds torrent sources by itself.'))
        return NO_SUBSCRIPTION


def device():
    """'this PC' on Windows, 'this phone' everywhere else (the sign-out sheet and its notice name the device the key is on)."""
    return 'this PC' if os.name == 'nt' else 'this phone'


def signed_in_spec():
    return {'heading': 'AllDebrid', 'chip': t('Signed in on ') + device(), 'chip_kind': 'good', 'tile_tint': 'FFE8A317', 'tile_glyph': 'cloud-arrow-down.png',
            'rows': [{'label': t('Sign out'), 'detail': t('Removes the key from ') + device() + '.', 'danger': True, 'tint': 'FF4A2523', 'glyph': 'xmark.png'}],
            'button': t('Done')}


def run(choose, close, notify, request=alldebrid.default_request, manage=False, profile=None, health=None, sleep=None, clock=None, open_link=None, again=False, subscribe=False, recheck=None, share=None):
    """Sign in (or, when already signed in with `manage`, sign out). Returns 'signed-in', 'signed-out', 'canceled' or the outcome name of a failure."""
    if subscribe:                                      # the Set up row's "Subscribe ›": the same sheet again
        return subscription(choose, notify, open_link, recheck)
    if (debrid_token.own(profile) and not again) or manage:   # `again`: AllDebrid refused the saved key, so signing in again is the point (the setup card's yellow row)
        if choose(signed_in_spec()) == 0:
            debrid_account.sign_out(profile)
            notify('info', t('AllDebrid signed out'), t(device()[:1].upper() + device()[1:] + ' no longer holds a key.'))
            return 'signed-out'
        return 'canceled'
    stop, shown, result = threading.Event(), threading.Event(), {}
    spec, where = {}, {}

    def show(pin, url):
        spec.update(pin_spec(pin, url, can_open=open_link is not None))
        where['url'] = url if str(url or '').startswith('https://') else PAGE   # AllDebrid's own address for this code, else its pin page
        shown.set()

    def work():
        kwargs = {}
        if sleep:
            kwargs['sleep'] = sleep
        if clock:
            kwargs['clock'] = clock
        try:
            result['ok'] = debrid_account.sign_in(show, request, cancel=stop.is_set, profile=profile, health=health, share=share, **kwargs)
        except source_contract.Outcome as outcome:
            result['kind'] = outcome.kind
        finally:
            shown.set()
            if not stop.is_set():close()               # the key arrived, or it failed: the sheet goes away by itself
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    shown.wait(30)
    while spec:
        picked = choose(spec)                          # blocks until Cancel, a tap on Open link, or until the worker closes it
        if picked == 1 and open_link is not None and worker.is_alive():
            open_link(where['url'])                    # Safari; the sheet comes back when the person returns to Kodi
            continue
        break
    stop.set()
    worker.join(10)
    if result.get('ok') and health is not None and debrid_account.unpaid(health.data):
        return subscription(choose, notify, open_link, recheck)
    if result.get('ok'):
        notify('info', t('AllDebrid is signed in'), t('Downloads and streams can use it now.'))
        return 'signed-in'
    kind = result.get('kind')
    if kind in (None, source_contract.CANCELED):
        return 'canceled'
    title, text = (t(w) for w in OUTCOME_TEXT.get(kind, OUTCOME_TEXT[source_contract.UNSUPPORTED]))
    notify('problem', title, text)
    return kind

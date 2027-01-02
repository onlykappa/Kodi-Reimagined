"""The app's own TorBox account handling, the twin of debrid_account.py: device-code sign-in, typed errors, and a "TorBox is unavailable" circuit.

Sign-in uses TorBox's documented device-code flow (api.torbox.app/docs, read 2026-12-04): `GET /user/auth/device/start` returns a 6-digit code and a page to
open; `POST /user/auth/device/token` (polled) returns the api key once the person has entered the code on that page. The key goes only to the app's profile
(`torbox_token.save_own`), never to Git, the IPA or a log. Every TorBox error code maps to one source_contract outcome. Health is recorded under the name
`torbox`, next to AllDebrid's `debrid`, in the one source-health file. Plain Python over an injectable `request`; no Kodi imports.
"""
import time

import source_contract
import torbox
import torbox_token

SOURCE = 'torbox'
UNAVAILABLE_AFTER = 3          # consecutive offline/timeout/refused answers before TorBox counts as unavailable
POLL_EVERY = 5
MAX_WAIT = 600

CODES = {
    'NO_AUTH': source_contract.ACCOUNT_REQUIRED, 'BAD_TOKEN': source_contract.ACCOUNT_REQUIRED, 'PLAN_RESTRICTED_FEATURE': source_contract.ACCOUNT_REQUIRED,
    'MONTHLY_LIMIT': source_contract.ACCOUNT_REQUIRED,
    'AUTH_ERROR': source_contract.OFFLINE, 'AUTH_UNAVAILABLE': source_contract.OFFLINE, 'DATABASE_ERROR': source_contract.OFFLINE,
    'UNKNOWN_ERROR': source_contract.OFFLINE, 'DOWNLOAD_SERVER_ERROR': source_contract.OFFLINE,
    'COOLDOWN_LIMIT': source_contract.REFUSED, 'ACTIVE_LIMIT': source_contract.REFUSED, 'DAILY_BANDWIDTH_LIMIT_EXCEEDED': source_contract.REFUSED,
    'RATE_LIMIT_EXCEEDED': source_contract.REFUSED,
    'DEVICE_CODE_USED': source_contract.EXPIRED, 'ITEM_NOT_FOUND': source_contract.EXPIRED,
    'DOWNLOAD_NOT_CACHED': source_contract.EMPTY,
}
SERVICE_DOWN = (source_contract.OFFLINE, source_contract.TIMEOUT, source_contract.REFUSED)
PREMIUM_CODES = ('PLAN_RESTRICTED_FEATURE', 'MONTHLY_LIMIT')   # signed in, but the plan does not allow this (a free account)
AUTH_CODES = ('NO_AUTH', 'BAD_TOKEN')                          # the saved key itself was refused: the person is needed


def outcome_for(error):
    """One typed outcome for anything the TorBox client can raise. Reads codes and kinds, never the message."""
    if isinstance(error, torbox.Problem):
        return CODES.get(getattr(error, 'code', None), source_contract.UNSUPPORTED)
    if isinstance(error, torbox.Busy):
        return {'timeout': source_contract.TIMEOUT, 'refused': source_contract.REFUSED}.get(getattr(error, 'kind', ''), source_contract.OFFLINE)
    return source_contract.classify(error)


def record(health, error=None):
    """Feed one call's result into the shared source health under `torbox`. None = success; `empty` (not cached) costs nothing. A refused key is kept as `auth`
    and a signed-in account that TorBox says may not do this as `premium: False`; a success clears `auth`."""
    if health is None:
        return
    health.record(SOURCE, source_contract.OK if error is None else outcome_for(error))
    code = getattr(error, 'code', None) if isinstance(error, torbox.Problem) else None
    entry = health.data.setdefault(SOURCE, {})
    if error is None and entry.pop('auth', None) is not None:
        health._save()
    elif code in AUTH_CODES and entry.get('auth') != code:
        entry['auth'] = code
        health._save()
    if code in PREMIUM_CODES and entry.get('premium') is not False:
        entry['premium'] = False
        health._save()


def premium_of(data):
    """True / False from the account's own details, None when TorBox did not say. `plan` 0 is the free plan; a paid plan counts while `is_subscribed` is not false."""
    if not isinstance(data, dict) or 'plan' not in data:
        return None
    return int(data.get('plan') or 0) > 0 and data.get('is_subscribed') is not False


def verify(token, health, request=torbox.default_request):
    """One small call (the account's own details) so a key TorBox refuses shows up now, not at the next stream. Returns True when TorBox accepted the key."""
    try:
        data = torbox.TorBox(token, request=request, observe=lambda error: record(health, error)).user()
        verify.last = 'accepted'
        paid = premium_of(data)
        verify.account = 'paid' if paid else 'not paid' if paid is False else 'not stated'
        if paid is not None and health is not None:
            entry = health.data.setdefault(SOURCE, {})
            if entry.get('premium') != paid or (paid and not entry.get('paid_once')):
                entry['premium'] = paid
                if paid:
                    entry['paid_once'] = True
                health._save()
        return True
    except torbox.Problem as error:
        verify.last = 'refused: %s' % (getattr(error, 'code', '') or 'problem')
        return False
    except torbox.Busy as error:
        verify.last = 'not reached: %s' % (getattr(error, 'kind', '') or 'busy')
        return False


verify.account = ''
verify.last = ''


def unpaid(data):
    """True when a source-health file's data says the signed-in TorBox account is on the free plan."""
    return ((data or {}).get(SOURCE) or {}).get('premium') is False


def was_paid(data):
    return bool(((data or {}).get(SOURCE) or {}).get('paid_once'))


def auth_problem(data):
    """The code TorBox last refused the saved key with, from a source-health file's data, else ''."""
    entry = (data or {}).get(SOURCE) or {}
    return entry.get('auth') if entry.get('auth') in AUTH_CODES else ''


def unavailable(health, now=None):
    """True only after several consecutive service-level failures that are still cooling down: one bad answer never flips it, a success clears it."""
    entry = (health.data.get(SOURCE) or {}) if health is not None else {}
    return bool(entry and entry.get('fails', 0) >= UNAVAILABLE_AFTER and entry.get('kind') in SERVICE_DOWN and health.state(SOURCE, now) == 'cooldown')


def device_start(request=torbox.default_request):
    """-> {'code': '123456', 'device': secret, 'url': page to open, 'short': short address, 'expires': seconds, 'interval': seconds}. Nothing secret to show yet."""
    data = torbox.call(request, 'GET', '/user/auth/device/start', {'app': torbox.APP})
    if not isinstance(data, dict) or not data.get('device_code') or not data.get('code'):
        raise torbox.Busy('TorBox gave an answer this app cannot read.')
    return {'code': str(data['code']), 'device': str(data['device_code']),
            'url': str(data.get('verification_url_complete') or data.get('verification_url') or ''),
            'short': str(data.get('friendly_verification_url') or 'tor.box/link').replace('https://', '').replace('http://', ''),
            'expires': int(data.get('expires_in') or MAX_WAIT), 'interval': max(int(data.get('interval') or POLL_EVERY), 2)}


def device_check(started, request=torbox.default_request):
    """The api key once the person has entered the code, else '' (TorBox answers DEVICE_CODE_NOT_USED until then)."""
    try:
        data = torbox.call(request, 'POST', '/user/auth/device/token', post={'device_code': started['device']})
    except torbox.Problem as error:
        if error.code == 'DEVICE_CODE_NOT_USED':
            return ''
        raise
    return str((data or {}).get('access_token') or '') if isinstance(data, dict) else ''


def sign_in(show, request=torbox.default_request, cancel=None, sleep=time.sleep, clock=time.monotonic, profile=None, health=None, share=None):
    """Whole flow. `show(code, short, url)` displays the code. `share(key)` hands the new key to Umbrella (None: not now). Returns True once the key is stored;
    raises source_contract.Outcome (canceled, expired, ...)."""
    try:
        started = device_start(request)
        show(started['code'], started['short'], started['url'])
        deadline = clock() + min(started['expires'], MAX_WAIT)
        while True:
            if cancel and cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            if clock() >= deadline:
                raise source_contract.Outcome(source_contract.EXPIRED)
            key = device_check(started, request)
            if key:
                if not torbox_token.save_own(key, profile):
                    raise source_contract.Outcome(source_contract.OFFLINE)
                record(health)
                if share is not None:
                    share(key)
                verify(key, health, request)      # is the account paid? (the sign-in sheet says so when it is not)
                return True
            sleep(started['interval'])
    except (torbox.Problem, torbox.Busy) as error:
        record(health, error)
        raise source_contract.Outcome(outcome_for(error))


def sign_out(profile=None):
    """Forget the app's own key, and take it out of Umbrella when this app put it there."""
    key = torbox_token.get(profile, umbrella=lambda: '')
    cleared = torbox_token.clear(profile)
    if key:
        torbox_token.unshare_from_umbrella(key)
    return cleared


def shared_health():
    """The app's one source-health store, the same one AllDebrid feeds."""
    import debrid_account
    return debrid_account.shared_health()


def observer():
    """For torbox.TorBox(observe=...): records each call's outcome under `torbox`."""
    return lambda error: record(shared_health(), error)


def is_unavailable():
    return unavailable(shared_health())

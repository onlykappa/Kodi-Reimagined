"""The app's own AllDebrid account handling (roadmap step 17): PIN sign-in, typed errors, and a "debrid is unavailable" circuit.

Sign-in uses AllDebrid's documented PIN flow (docs.alldebrid.com, read 2026-11-26): `/v4.1/pin/get` returns a short code and a page for the
person to open; `/v4/pin/check` (POST pin + check) returns the api key once they submit it. The key goes only to the app's profile
(`debrid_token.save_own`), never to Git, the IPA or a log. Every AllDebrid error code maps to one source_contract outcome so callers can tell
"debrid is gone" (offline/refused across several calls) from "this title is not cached" (not an error: `ready` is false, outcome empty).
Plain Python over an injectable `request(method, url, data, headers)`; no Kodi imports.
"""
import json
import time
import urllib.parse

import alldebrid
import debrid_token
import source_contract

SOURCE = 'debrid'
UNAVAILABLE_AFTER = 3          # consecutive offline/timeout/refused answers before debrid counts as unavailable
POLL_EVERY = 5
MAX_WAIT = 600

# AllDebrid error code -> outcome. Account problems need the person; refused/blocked are not retried soon; expired means ask again.
CODES = {
    'AUTH_MISSING_APIKEY': source_contract.ACCOUNT_REQUIRED, 'AUTH_BAD_APIKEY': source_contract.ACCOUNT_REQUIRED,
    'MUST_BE_PREMIUM': source_contract.ACCOUNT_REQUIRED, 'MAGNET_MUST_BE_PREMIUM': source_contract.ACCOUNT_REQUIRED,
    'FREE_TRIAL_LIMIT_REACHED': source_contract.ACCOUNT_REQUIRED, 'ACCOUNT_INVALID': source_contract.ACCOUNT_REQUIRED,
    'AUTH_BLOCKED': source_contract.REFUSED, 'AUTH_USER_BANNED': source_contract.REFUSED, 'NO_SERVER': source_contract.REFUSED,
    'MAGNET_TOO_MANY_ACTIVE': source_contract.REFUSED, 'MAGNET_TOO_MANY': source_contract.REFUSED, 'LINK_TOO_MANY_DOWNLOADS': source_contract.REFUSED,
    'LINK_HOST_LIMIT_REACHED': source_contract.REFUSED,
    'MAINTENANCE': source_contract.OFFLINE, 'MAGNET_NO_SERVER': source_contract.OFFLINE, 'MAGNET_INTERNAL_ERROR': source_contract.OFFLINE,
    'LINK_HOST_UNAVAILABLE': source_contract.OFFLINE, 'LINK_HOST_FULL': source_contract.OFFLINE, 'LINK_TEMPORARY_UNAVAILABLE': source_contract.OFFLINE,
    'MAGNET_INVALID_ID': source_contract.EXPIRED, 'MAGNET_LINKS_REMOVED': source_contract.EXPIRED, 'PIN_EXPIRED': source_contract.EXPIRED,
    'LINK_DOWN': source_contract.EXPIRED, 'DELAYED_INVALID_ID': source_contract.EXPIRED,
    'MAGNET_INVALID_URI': source_contract.UNSUPPORTED, 'MAGNET_INVALID_FILE': source_contract.UNSUPPORTED, 'MAGNET_PROCESSING_FAILED': source_contract.UNSUPPORTED,
    'MAGNET_TOO_LARGE': source_contract.UNSUPPORTED, 'MAGNET_MAGNET_TOO_BIG': source_contract.UNSUPPORTED, 'MAGNET_TOOK_TOO_LONG': source_contract.UNSUPPORTED,
    'MAGNET_CANT_BOOTSTRAP': source_contract.EMPTY, 'LINK_HOST_NOT_SUPPORTED': source_contract.UNSUPPORTED, 'BAD_LINK': source_contract.UNSUPPORTED,
    'PIN_INVALID': source_contract.UNSUPPORTED,
}
# Failures that say "the service is not usable", as opposed to "this one request/title/account failed".
SERVICE_DOWN = (source_contract.OFFLINE, source_contract.TIMEOUT, source_contract.REFUSED)


def outcome_for(error):
    """One typed outcome for anything the AllDebrid client can raise. Reads codes and kinds, never the message."""
    if isinstance(error, alldebrid.Problem):
        return CODES.get(getattr(error, 'code', None), source_contract.UNSUPPORTED)
    if isinstance(error, alldebrid.Busy):
        return {'timeout': source_contract.TIMEOUT, 'refused': source_contract.REFUSED}.get(getattr(error, 'kind', ''), source_contract.OFFLINE)
    return source_contract.classify(error)


PREMIUM_CODES = ('MUST_BE_PREMIUM', 'MAGNET_MUST_BE_PREMIUM')   # AllDebrid says the account is signed in but has no active subscription (a free account, or a trial that ended)
AUTH_CODES = ('AUTH_BLOCKED', 'AUTH_BAD_APIKEY', 'AUTH_MISSING_APIKEY', 'AUTH_USER_BANNED', 'ACCOUNT_INVALID')   # the saved sign-in itself was refused: the person is needed (not a busy server, not a title that is not cached)


def record(health, error=None):
    """Feed one call's result into the shared source health under the name `debrid`. None = success. `empty` (not cached) costs nothing.
    When AllDebrid refuses the saved sign-in the code is kept as `auth` (the Settings setup card shows "sign in needed" from it); a success clears it."""
    if health is not None:
        health.record(SOURCE, source_contract.OK if error is None else outcome_for(error))
        code = getattr(error, 'code', None) if isinstance(error, alldebrid.Problem) else None
        entry = health.data.setdefault(SOURCE, {})
        if error is None and entry.pop('auth', None) is not None:
            health._save()
        elif code in AUTH_CODES and entry.get('auth') != code:
            entry['auth'] = code
            health._save()
        if code in PREMIUM_CODES and entry.get('premium') is not False:
            entry['premium'] = False
            health._save()


def verify(token, health, request=alldebrid.default_request):
    """One small call (the account's own details) so a key AllDebrid refuses shows up now, not at the next copy: feeds the same record as every other call. Returns True when AllDebrid accepted the key."""
    try:
        data = alldebrid.AllDebrid(token, request=request, observe=lambda error: record(health, error)).call('/v4/user')   # versioned like every other call: the bare /user path answers DISCONTINUED (build 841 log), which made a working key look refused
        verify.last = 'accepted'
        paid = premium_of(data)
        verify.account = 'paid' if paid else 'not paid' if paid is False else 'not stated'
        if paid is not None and health is not None:
            entry = health.data.setdefault(SOURCE, {})
            if entry.get('premium') != paid or (paid and not entry.get('paid_once')):
                entry['premium'] = paid
                if paid:
                    entry['paid_once'] = True     # so a later "unpaid" reads as an ended subscription, not a free account
                health._save()
        return True
    except alldebrid.Problem as error:
        verify.last = 'refused: %s' % (getattr(error, 'code', '') or 'problem')
        return False
    except alldebrid.Busy as error:
        verify.last = 'not reached: %s' % (getattr(error, 'kind', '') or 'busy')
        return False


def premium_of(data):
    """True / False from the account's own details (user.isPremium), None when AllDebrid did not say (then nothing is assumed)."""
    user = (data or {}).get('user')
    if isinstance(user, dict) and 'isPremium' in user:
        return bool(user['isPremium'])
    return None


def unpaid(data):
    """True when a source-health file's data says the signed-in account has no active AllDebrid subscription."""
    return ((data or {}).get(SOURCE) or {}).get('premium') is False


def was_paid(data):
    return bool(((data or {}).get(SOURCE) or {}).get('paid_once'))


verify.account = ''   # what the last verify() learned about the subscription, for the log: 'paid', 'not paid' or 'not stated' (the field was missing)
verify.last = ''   # what the last verify() said, for the log


def auth_problem(data):
    """The AUTH code AllDebrid last refused the saved sign-in with, from a source-health file's data, else ''."""
    entry = (data or {}).get(SOURCE) or {}
    return entry.get('auth') if entry.get('auth') in AUTH_CODES else ''


def unavailable(health, now=None):
    """True only after several consecutive service-level failures that are still cooling down: one bad answer never flips it, a success clears it."""
    entry = (health.data.get(SOURCE) or {}) if health is not None else {}
    return bool(entry and entry.get('fails', 0) >= UNAVAILABLE_AFTER and entry.get('kind') in SERVICE_DOWN and health.state(SOURCE, now) == 'cooldown')


def _json(raw):
    try:
        answer = json.loads(raw)
    except (TypeError, ValueError):
        raise alldebrid.Busy('AllDebrid gave an answer this app cannot read.')
    if not isinstance(answer, dict):
        raise alldebrid.Busy('AllDebrid gave an answer this app cannot read.')
    return answer


def _call(request, method, path, data=None):
    url = alldebrid.API + path + ('?' + urllib.parse.urlencode({'agent': alldebrid.AGENT}) if method == 'GET' else '')
    body = dict(data or {}, agent=alldebrid.AGENT) if method == 'POST' else None
    try:
        answer = _json(request(method, url, body, {}))
    except alldebrid.Busy:
        raise
    except Exception as error:
        busy = alldebrid.Busy('AllDebrid could not be reached (%s).' % type(error).__name__)
        busy.kind = 'timeout' if isinstance(error, TimeoutError) else ('refused' if getattr(error, 'code', None) in (403, 429, 451) else 'offline')
        raise busy
    if answer.get('status') != 'success':
        code = (answer.get('error') or {}).get('code')
        raise alldebrid.Problem('AllDebrid: %s' % ((answer.get('error') or {}).get('message') or 'problem'), code)
    return answer.get('data') or {}


def pin_start(request=alldebrid.default_request):
    """-> {'pin': 'ABCD', 'check': token, 'url': page to open, 'expires': seconds}. Nothing secret yet."""
    data = _call(request, 'GET', '/v4.1/pin/get')
    if not data.get('pin') or not data.get('check'):
        raise alldebrid.Busy('AllDebrid gave an answer this app cannot read.')
    return {'pin': str(data['pin']), 'check': str(data['check']), 'url': str(data.get('user_url') or ''), 'expires': int(data.get('expires_in') or MAX_WAIT)}


def pin_check(started, request=alldebrid.default_request):
    """The api key once the person has submitted the pin, else ''."""
    data = _call(request, 'POST', '/v4/pin/check', {'pin': started['pin'], 'check': started['check']})
    return str(data.get('apikey') or '') if data.get('activated') else ''


def sign_in(show, request=alldebrid.default_request, cancel=None, sleep=time.sleep, clock=time.monotonic, profile=None, health=None, share=None):
    """Whole flow. `show(pin, url)` displays the code. Returns True once the key is stored; raises source_contract.Outcome (canceled, expired, ...)."""
    try:
        started = pin_start(request)
        show(started['pin'], started['url'])
        deadline = clock() + min(started['expires'], MAX_WAIT)
        while True:
            if cancel and cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            if clock() >= deadline:
                raise source_contract.Outcome(source_contract.EXPIRED)
            key = pin_check(started, request)
            if key:
                if not debrid_token.save_own(key, profile):
                    raise source_contract.Outcome(source_contract.OFFLINE)
                record(health)
                if share is not None:
                    share(key)                  # Umbrella's source list asks AllDebrid with the same key
                verify(key, health, request)      # is the account paid? (the sign-in sheet says so when it is not)
                return True
            sleep(POLL_EVERY)
    except (alldebrid.Problem, alldebrid.Busy) as error:
        record(health, error)
        raise source_contract.Outcome(outcome_for(error))


def sign_out(profile=None):
    """Forget the app's own key and take it out of Umbrella when this app put it there; a key the owner typed into Umbrella stays and is used again."""
    key = debrid_token.get(profile, umbrella=lambda: '') if debrid_token.own(profile) else ''
    cleared = debrid_token.clear(profile)
    if key:
        debrid_token.unshare_from_umbrella(key)
    return cleared


_shared = []


def shared_health():
    """The app's one source-health store (created on first use), so every AllDebrid caller feeds the same record."""
    if not _shared:
        import source_health
        _shared.append(source_health.default())
    return _shared[0]


def observer():
    """For alldebrid.AllDebrid(observe=...): records each call's outcome under `debrid`."""
    return lambda error: record(shared_health(), error)


def is_unavailable():
    return unavailable(shared_health())

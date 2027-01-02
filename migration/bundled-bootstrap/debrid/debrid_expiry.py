"""The premium expiry of each debrid service, from the service itself (Version 1.1, Debrid services page).

The grey line of a signed-in row says when the subscription ends. That date is the account's own: AllDebrid `user.premiumUntil` (unix time), TorBox `premium_expires_at`
(ISO), Real-Debrid `expiration` (ISO) and Premiumize `premium_until` (unix time). It is never the sign-in token's lifetime (Real-Debrid's `expires_at` in the token
file is when the access token must be renewed, a day or so after sign-in, and was once shown as the account's expiry).

The answer is kept in `debrid_details.json` in the app's profile for a few hours so the page opens at once; `refresh` asks again when it is old. Plain Python:
the four lookups and the clock are injected, so host tests need no network.
"""
import json
import os
import time
from reimagined_words import t
from file_lock import replace as atomic_replace

NAME = 'debrid_details.json'
KEEP = 6 * 3600            # seconds an answer is kept before the page asks again
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
FREE = 'free account'
ENDED = 'subscription ended'


def day_text(stamp):
    """'14 Mar 2027' from a unix time, '' when it is not a time in the future or past."""
    try:
        value = float(stamp)
    except (TypeError, ValueError):
        return ''
    if value <= 0:
        return ''
    when = time.localtime(value)
    return '%d %s %d' % (when.tm_mday, t(MONTHS[when.tm_mon - 1], 'month'), when.tm_year)


def iso_stamp(text):
    """Unix time of an ISO date or date-time ('2027-01-06T19:40:39.000Z', '2027-01-06'), or 0. Only the day matters, so no time zone is applied."""
    if not isinstance(text, str) or len(text) < 10 or text[4:5] != '-':
        return 0
    try:
        return time.mktime(time.strptime(text[:10], '%Y-%m-%d')) + 12 * 3600
    except (ValueError, OverflowError):
        return 0


def line(paid, stamp, now=None):
    """The words after the account name: 'expires 6 Jan 2027', 'expired 3 Jan 2027', 'free account' or '' when nothing is known."""
    now = time.time() if now is None else now
    if stamp and stamp > 0:
        return (t('expires %s') if stamp >= now - 12 * 3600 else t('expired %s')) % day_text(stamp)
    if paid is False:
        return t(FREE)
    return ''


# --- the four lookups: each returns (account name, paid True/False/None, expiry unix time or 0) ---------------------------------------------------------------------

def alldebrid_user(profile=None, request=None):
    import alldebrid
    import debrid_token
    token = debrid_token.get(profile, umbrella=lambda: '') if debrid_token.own(profile) else ''
    client = alldebrid.AllDebrid(token, request=request or alldebrid.default_request)
    user = (client.call('/v4/user') or {}).get('user') or {}
    until = user.get('premiumUntil')
    return str(user.get('username') or ''), (bool(user['isPremium']) if 'isPremium' in user else None), float(until) if until else 0


def torbox_user(profile=None, request=None):
    import torbox
    import torbox_token
    token = torbox_token.get(profile, umbrella=lambda: '') if torbox_token.own(profile) else ''
    data = torbox.TorBox(token, request=request or torbox.default_request).user() or {}
    paid = (int(data.get('plan') or 0) > 0) if 'plan' in data else None
    return str(data.get('email') or ''), paid, iso_stamp(data.get('premium_expires_at'))


def realdebrid_user(profile=None, request=None):
    import more_stream
    data = more_stream.RealDebrid(profile, **({'request': request} if request else {})).user()
    stamp = iso_stamp(data.get('expiration'))
    if not stamp and data.get('premium'):
        try:
            stamp = time.time() + float(data['premium'])
        except (TypeError, ValueError):
            stamp = 0
    kind = str(data.get('type') or '')
    return str(data.get('username') or ''), (kind == 'premium') if kind else None, stamp


def premiumize_user(profile=None, request=None):
    import more_stream
    data = more_stream.Premiumize(profile, **({'request': request} if request else {})).user()
    until = data.get('premium_until')
    return str(data.get('customer_id') or ''), (bool(until and float(until) > 0) if 'premium_until' in data else None), float(until) if until else 0


LOOKUP = {'alldebrid': alldebrid_user, 'torbox': torbox_user, 'realdebrid': realdebrid_user, 'premiumize': premiumize_user}


# --- the kept answers -----------------------------------------------------------------------------------------------------------------------------------------

def _path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def read(profile=None):
    """{key: {'account', 'line', 'at'}} as last kept; {} when there is none."""
    where = _path(profile)
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data, profile=None):
    where = _path(profile)
    if not where:
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        tmp = where + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def forget(key, profile=None):
    data = read(profile)
    if data.pop(key, None) is not None:
        _write(data, profile)


def details(keys, profile=None):
    """{key: 'account · expires 6 Jan 2027'} from what was kept, for the keys given (nothing for a key that was never looked up)."""
    kept = read(profile)
    out = {}
    for key in keys:
        entry = kept.get(key) or {}
        when = line(entry['paid'], entry['stamp'], float(entry.get('at') or 0)) if 'stamp' in entry else entry.get('line', '')      # said now, in the language in use
        text = ' · '.join(x for x in (entry.get('account', ''), when) if x)
        if text:
            out[key] = text
    return out


def refresh(keys, profile=None, lookup=None, clock=time.time, force=False):
    """Ask the services for the keys whose kept answer is older than KEEP (or all, with force). A service that cannot be reached keeps its old answer. Returns True when
    something changed, so the page redraws."""
    lookup = lookup or LOOKUP
    kept = read(profile)
    now = clock()
    changed = False
    for key in keys:
        entry = kept.get(key) or {}
        if not force and entry and now - float(entry.get('at') or 0) < KEEP:
            continue
        try:
            account, paid, stamp = lookup[key](profile)
        except Exception:
            continue                      # offline, refused, an expired sign-in: the old line stays, nothing is made up
        new = {'account': account, 'line': line(paid, stamp, now), 'paid': bool(paid), 'stamp': stamp, 'at': now}
        if (entry.get('account'), entry.get('line')) != (new['account'], new['line']):
            changed = True
        kept[key] = new
    if kept != read(profile):
        _write(kept, profile)
    return changed

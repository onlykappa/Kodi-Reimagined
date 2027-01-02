"""What the Premiumize cloud row and page show about the account (Version 1.1): how much storage is used and when the subscription ends, from Premiumize's own account/info.

Premiumize says how many bytes are used (`space_used`), when premium ends (`premium_until`, unix time) and `limit_used`, the fair-use fraction (0 to 1) of the account's
download allowance. It does not say a total storage size, and `limit_used` is not storage (on the owner's account space_used was 0 while limit_used was 0.00007, so space_used / limit_used
would be 0), so the row shows "x GB used" and "y% of fair use", never a made-up total. The answer is kept in `premiumize-account.json` in the profile for ten minutes so the Accounts page, which redraws every two seconds, never asks the network; `refresh`
asks again when it is old. Plain Python: the lookup and the clock are injected."""
import json
import os
import tempfile
import time
from file_lock import replace as atomic_replace

from reimagined_words import t

NAME = 'premiumize-account.json'
KEEP = 600


def _path(profile):
    return os.path.join(str(profile), NAME) if profile else ''


def read(profile):
    """{'account', 'used', 'until', 'at'} as last kept, {} when there is none."""
    try:
        with open(_path(profile), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(profile, data):
    where = _path(profile)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.pmacct-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def old(profile, now=None, keep=KEEP):
    now = time.time() if now is None else now
    at = read(profile).get('at')
    return not isinstance(at, (int, float)) or now - at > keep


def refresh(profile, lookup=None, now=None, force=False):
    """Ask Premiumize again when the kept answer is old (or `force`). `lookup()` returns account/info's dict. True when something new was kept."""
    now = time.time() if now is None else now
    if not force and not old(profile, now):
        return False
    try:
        if lookup is None:
            import more_stream
            lookup = more_stream.Premiumize(profile).user
        data = lookup() or {}
    except Exception:
        return False
    try:
        used = int(float(data.get('space_used') or 0))
    except (TypeError, ValueError):
        used = 0
    try:
        until = float(data.get('premium_until') or 0)
    except (TypeError, ValueError):
        until = 0
    try:
        limit = max(0.0, float(data.get('limit_used') or 0))
    except (TypeError, ValueError):
        limit = 0.0
    return _write(profile, {'account': str(data.get('customer_id') or ''), 'used': used, 'limit': limit, 'until': until, 'at': now})


def forget(profile):
    try:
        os.unlink(_path(profile))
    except OSError:
        pass


def size_text(count):
    """'12.4 GB', '1.2 TB', '830 MB' (decimal units, as Premiumize shows them)."""
    try:
        value = float(count)
    except (TypeError, ValueError):
        return ''
    for unit, size in (('TB', 1e12), ('GB', 1e9), ('MB', 1e6)):
        if value >= size:
            number = value / size
            return ('%.1f %s' % (number, unit)) if number < 100 else ('%d %s' % (round(number), unit))
    return '%d MB' % round(value / 1e6) if value >= 5e5 else '0 MB'


def fair_use_text(fraction):
    """'<1% of fair use', '12% of fair use' (Premiumize's limit_used is a fraction from 0 to 1)."""
    percent = max(0.0, float(fraction)) * 100
    return t('<1% of fair use') if percent < 1 else t('%d%% of fair use') % round(percent)


def line(profile):
    """The green line under 'Premiumize cloud' in Accounts: 'Account 4821 · 12.4 GB used', 'Signed in' while nothing is kept yet."""
    info = read(profile)
    if not info or 'used' not in info:
        return t('Signed in')
    used = t('%s used') % size_text(info.get('used'))
    if isinstance(info.get('limit'), (int, float)):
        used += ' \u00b7 %s' % fair_use_text(info['limit'])
    return (t('Account %s \u00b7 %s') % (info['account'], used)) if info.get('account') else used


def until_text(profile):
    """'premium until 14 Mar 2027' / 'free account' / '' (nothing kept)."""
    import debrid_expiry
    info = read(profile)
    if not info or 'until' not in info:
        return ''
    stamp = info.get('until') or 0
    if stamp > 0:
        return (t('premium until %s') if stamp >= time.time() - 12 * 3600 else t('premium ended %s')) % debrid_expiry.day_text(stamp)
    return t(debrid_expiry.FREE)

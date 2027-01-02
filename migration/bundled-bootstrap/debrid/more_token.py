"""The Real-Debrid and Premiumize sign-ins, kept in the app's own profile like the AllDebrid and TorBox keys (debrid_token.py, torbox_token.py): one owner-only file
per service (`realdebrid.token`, `premiumize.token`) holding a small JSON record, and nothing anywhere else: never the repository, the IPA, a log or a diagnostic.
Plain Python; the profile folder is a parameter so host tests pass a temporary one. Version 1.1 (docs/design/debrid-services-mockups.html, approved 2026-12-22)."""
import json
import os

KEYS = ('realdebrid', 'premiumize', 'simkl')
FIELDS = ('access', 'refresh', 'client_id', 'client_secret', 'expires_at', 'account', 'until', 'method', 'again', 'sign', 'account_id')


def _folder(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return str(profile)


def path(key, profile=None):
    folder = _folder(profile)
    return os.path.join(folder, key + '.token') if folder and key in KEYS else ''


def save(key, record, profile=None):
    """Store one sign-in. `record` needs an `access` token; other FIELDS are kept when given. True when saved."""
    where = path(key, profile)
    clean = dict((name, record[name]) for name in FIELDS if record.get(name) not in (None, ''))
    if not where or not clean.get('access'):
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        from private_file import write
        return bool(write(where, json.dumps(clean)))
    except OSError:
        return False


def read(key, profile=None):
    """The stored record as a dict, or {} when there is none (or it cannot be read)."""
    where = path(key, profile)
    if not where:
        return {}
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get('access') else {}


def has(key, profile=None):
    return bool(read(key, profile))


def get(key, profile=None):
    return read(key, profile).get('access', '')


def clear(key, profile=None):
    where = path(key, profile)
    if not where:
        return False
    try:
        os.unlink(where)
    except FileNotFoundError:
        pass
    except OSError:
        return False
    return True

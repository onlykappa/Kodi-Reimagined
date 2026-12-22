"""How much room the downloads account has (owner, 2026-11-30, approved mockup docs/design/drive-storage-mockups.html: "185 MB of 15 GB").

Google's `about` answer holds storageQuota {limit, usage, ...} for the whole account (not only what Kodi made). It is asked in the background and kept in
drive-storage.json (with a fingerprint of the downloads account), so the Library page never waits for the network. No figure means the page keeps its old wording.
"""
from file_lock import replace as atomic_replace
import hashlib
import json
import os
import time

NAME = 'drive-storage.json'
TTL = 600
LOW = 2 * 1024 ** 3        # under 2 GB free: the free-space line turns orange
ABOUT = 'https://www.googleapis.com/drive/v3/about?fields=storageQuota'


def parse(body):
    """{'usage', 'limit'} in bytes from the about answer, or {} (limit 0 means the account has no fixed limit)."""
    try:
        quota = (json.loads(body) or {}).get('storageQuota') or {}
        return {'usage': int(quota.get('usage') or 0), 'limit': int(quota.get('limit') or 0)} if 'usage' in quota else {}
    except (ValueError, TypeError, AttributeError):
        return {}


def who(account_id):
    return hashlib.sha1(str(account_id).encode()).hexdigest()[:10]


def fetch(drive):
    status, _, body = drive.call('GET', ABOUT)
    return parse(body) if status == 200 else {}


def save(state_dir, account_id, quota, now=None, name=''):
    path = os.path.join(state_dir, NAME)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(dict(quota, who=who(account_id), name=name, time=time.time() if now is None else now), handle)
    atomic_replace(tmp, path)


def cached(state_dir, account_id):
    """The saved figures for this account ({'usage','limit','time'}), or {}: none yet, or they are another account's."""
    try:
        with open(os.path.join(state_dir, NAME), encoding='utf-8') as handle:
            data = json.load(handle) or {}
    except (OSError, ValueError):
        return {}
    return data if data.get('who') == who(account_id) and 'usage' in data else {}


def held(state_dir):
    """The saved figures whichever account made them (switching accounts forgets them, so they are the downloads account's), or {}."""
    try:
        with open(os.path.join(state_dir, NAME), encoding='utf-8') as handle:
            data = json.load(handle) or {}
    except (OSError, ValueError):
        return {}
    return data if 'usage' in data else {}


def forget(state_dir):
    try:
        os.remove(os.path.join(state_dir, NAME))
    except OSError:
        pass


def refresh(state_dir, drive, account_id, now=None, ttl=TTL, name=''):
    """Asks Google when the saved figures are older than ttl. Returns the figures now held ({} when Google gave none)."""
    now = time.time() if now is None else now
    have = cached(state_dir, account_id)
    if have and now - float(have.get('time') or 0) < ttl:
        return have
    try:
        quota = fetch(drive)
    except Exception:
        return have
    if quota:
        save(state_dir, account_id, quota, now, name)
        return dict(quota, time=now, name=name)
    return have

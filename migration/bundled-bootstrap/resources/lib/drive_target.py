"""Which Google Drive account new downloads go to (owner, 2026-11-30: "an option to change where downloads go if they have multiple accounts connected").

Until now every part of the app took the first account the Drive add-on had saved. This keeps one choice, on this phone only, and hands every user of the accounts the
same list with that account first, so uploads, the AllDebrid copies, the Library and the proxy all follow it without each learning about it:

    get_accounts = drive_target.ordered(store.get_accounts, path)   # {id: account}, the downloads account first

The choice is the account's id in drive-target.json. A missing, removed or unreadable choice means the first account, as before.
"""
from file_lock import replace as atomic_replace
import json
import os
from reimagined_words import t


def state_path():
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/drive-target.json')
    except Exception:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'profile', 'drive-target.json')


def saved(path=None):
    try:
        with open(path or state_path(), encoding='utf-8') as handle:
            return str((json.load(handle) or {}).get('account') or '')
    except (OSError, ValueError, AttributeError):
        return ''


def target_id(accounts, path=None):
    """The id of the downloads account among accounts ({id: account}): the saved choice while that account exists, else the first one, else ''."""
    wanted = saved(path)
    if wanted in accounts:
        return wanted
    return next(iter(accounts), '')


def set_target(account_id, path=None, was=None):
    """Saves the downloads account. was: the account that held the downloads until now. The first time the choice moves away from it, it is kept as `legacy`: the owner of every
    preparation record made before records were tagged with their account (prepare_downloads), so those records stay with it instead of being dropped by the other account's scan."""
    path = path or state_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, encoding='utf-8') as handle:
            before = json.load(handle) or {}
    except (OSError, ValueError):
        before = {}
    data = {'account': str(account_id)}
    legacy = before.get('legacy') or (str(was) if was and str(was) != str(account_id) else '')
    if legacy:
        data['legacy'] = legacy
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(data, handle)
    atomic_replace(tmp, path)


def legacy(path=None):
    """The account that owns untagged records ('' while the choice has never moved)."""
    try:
        with open(path or state_path(), encoding='utf-8') as handle:
            return str((json.load(handle) or {}).get('legacy') or '')
    except (OSError, ValueError, AttributeError):
        return ''


_told = [None]


def tell(found, first, log=None):
    """One log line whenever the downloads account changes (owner, 2026-11-30: the log could not show which account a copy went to). The account is named by its place
    in the Accounts list and a short fingerprint of its id, never its name or address."""
    if not first or first not in found:
        return
    import hashlib
    where = '%d of %d' % (list(found).index(first) + 1, len(found))   # the position in the store's own order, before the downloads account is moved first
    mark = (where, hashlib.sha1(first.encode()).hexdigest()[:6])
    if _told[0] == mark:
        return
    _told[0] = mark
    try:
        if log is None:
            import xbmc
            log = lambda text: xbmc.log('Kodi iOS ' + text, xbmc.LOGINFO)
        try:
            import google_direct
            kind = google_direct.sign_in_kind(found.get(first))
        except Exception:
            kind = 'unknown'
        log('Drive downloads account: %s in the list (%s), %s saved; sign-in: %s' % (where, mark[1], 'choice' if saved(path_for_tell[0]) == first else 'no choice, the first', kind))
    except Exception:
        pass


path_for_tell = [None]


def ordered(get_accounts, path=None):
    """get_accounts() with the downloads account moved to the front (everything that takes "the first account" then takes it)."""
    def accounts():
        found = get_accounts() or {}
        first = target_id(found, path)
        path_for_tell[0] = path
        tell(found, first)
        if not first or next(iter(found)) == first:
            return found
        out = {first: found[first]}
        out.update((key, value) for key, value in found.items() if key != first)
        return out
    return accounts


def name_of(account):
    """The person-facing name of a saved account (the add-on stores it as 'name')."""
    return str((account or {}).get('name') or '').strip() or t('Google account')


def initial(account):
    text = name_of(account)
    return text[:1].upper() if text else '?'


def after_removal(accounts, removed_id, path=None):
    """Called after an account was removed from the store (accounts: what is left). If it was the downloads account the next one takes over.
    Returns the name of the account downloads moved to, or '' when nothing moved."""
    if saved(path) != str(removed_id):
        return ''
    if not accounts:
        try:
            os.remove(path or state_path())
        except OSError:
            pass
        return ''
    new = next(iter(accounts))
    set_target(new, path)
    return name_of(accounts[new])


def switch(account_id, state_dir, path=None, was=None):
    """Makes account_id the downloads account. The saved Library lists belong to the old account, so they are dropped (they are rebuilt from Drive in the background)."""
    set_target(account_id, path, was)
    try:
        os.remove(os.path.join(state_dir, 'drive-library.json'))
    except OSError:
        pass
    try:
        import drive_storage
        drive_storage.forget(state_dir)   # the old account's room
    except Exception:
        pass
    rescan()


def rescan(profile=None):
    """The preparation scan's video list and the Library index (Library status, Library > TV Shows / Movies) were made from the old account: empty them at once and ask for a new scan
    (owner, 2026-11-30: after switching, Library status and TV Shows still showed the other account's videos)."""
    try:
        import xbmcvfs
        import library_index
        import prepare_downloads
        profile = profile or xbmcvfs.translatePath('special://profile/')
        prepare_downloads.request(profile, 'account_changed', '')
        prepare_downloads.request_check(profile)
        library_index.refresh(profile)
        import library_manager
        library_manager.mark_syncing(os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap'))
    except Exception:
        pass


TINTS = ('FF0A84FF', 'FFBF5AF2', 'FF30B0C7', 'FFFF9F0A', 'FFFF6AB0', 'FF30D158')   # an account's initial circle, by its place in the list
SLOTS = 6


def tint(index):
    return TINTS[index % len(TINTS)]


def list_properties(accounts, path=None):
    """Window properties of the account list page (IOSDriveAccounts.xml) for accounts ({id: account} in the store's order), and the ids in slot order."""
    ids = list(accounts)[:SLOTS]
    target = target_id(accounts, path)
    props = {'rows': str(len(ids) + 1), 'multi': '1' if len(accounts) >= 2 else '', 'dl.value': name_of(accounts.get(target)) if target else ''}
    for n in range(1, SLOTS + 1):
        account = accounts.get(ids[n - 1]) if n <= len(ids) else None
        here = n <= len(ids) and ids[n - 1] == target
        props.update({'acct.%d.name' % n: name_of(account) if account else '', 'acct.%d.initial' % n: initial(account) if account else '',
                      'acct.%d.tint' % n: tint(n - 1) if account else '',
                      'acct.%d.sub' % n: (t('Downloads go here') if here else t('Tap to manage')) if account else ''})
    return props, ids


def account_properties(accounts, account_id, path=None):
    """Window properties of one account's page (IOSDriveAccount.xml)."""
    ids = list(accounts)
    target = target_id(accounts, path)
    account = accounts.get(account_id) or {}
    others = [i for i in ids if i != account_id]
    return {'name': name_of(account), 'initial': initial(account), 'tint': tint(ids.index(account_id)) if account_id in ids else TINTS[0],
            'multi': '1' if len(ids) >= 2 else '', 'here': '1' if account_id == target else '',
            'other': name_of(accounts.get(target)) if target and target != account_id else (name_of(accounts.get(others[0])) if others else '')}


def drive_id(account):
    """The Drive id the add-on's pages take for an account (its first drive, else the account id)."""
    drives = (account or {}).get('drives') or []
    return (drives[0].get('id') if drives else None) or (account or {}).get('id') or ''

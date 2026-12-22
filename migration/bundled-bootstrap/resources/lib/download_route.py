"""Where a new download goes when both Google Drive and Premiumize are signed in (Version 1.1, board docs/design/download-routing-mockups.html, approved by the owner 2026-12-22):
one place at a time, picked on the Where downloads go sheet (Settings › Accounts › Where downloads go, and from the Premiumize cloud page) the way the downloads account is picked among several Google Drive accounts.
Signed in to only one of them, that one is where downloads go and nothing is asked. The saved choice is one word in `download_route.json` in the profile folder. Plain Python: whether
each is signed in is passed in (host tests), `drive_signed()` reads it on the device."""
import os
import tempfile

NAME = 'download_route.json'
DRIVE, PREMIUMIZE = 'drive', 'premiumize'
WORDS = (DRIVE, PREMIUMIZE)
LABEL = {DRIVE: 'Google Drive', PREMIUMIZE: 'Premiumize cloud'}


def _path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def read(profile=None):
    where = _path(profile)
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            text = handle.read().strip()
    except OSError:
        return ''
    return text if text in WORDS else ''


def write(word, profile=None):
    where = _path(profile)
    if not where or word not in WORDS:
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.route-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(word)
        os.replace(tmp, where)
        return True
    except OSError:
        return False


def drive_signed():
    """True when the Google Drive add-on holds an account (the same check the Accounts page makes)."""
    try:
        import xbmcaddon
        import xbmcvfs
        import pinned_addons
        pinned_addons.use_clouddrive(xbmcaddon, xbmcvfs)
        from clouddrive.common.account import AccountManager
        store = AccountManager(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.googledrive').getAddonInfo('profile')))
        return bool(store.get_accounts())
    except Exception:
        return False


def premiumize_signed(profile=None):
    try:
        import more_token
        return more_token.has('premiumize', profile)
    except Exception:
        return False


def places(drive, premiumize):
    return [w for w, on in ((DRIVE, drive), (PREMIUMIZE, premiumize)) if on]


def current(profile, drive, premiumize):
    """The place downloads go: the saved one while it is still signed in, else Google Drive (what V1 did), else Premiumize; '' when neither is signed in."""
    have = places(drive, premiumize)
    if not have:
        return ''
    saved = read(profile)
    return saved if saved in have else have[0]


def choosable(drive, premiumize):
    """The switch is offered only when both are signed in."""
    return bool(drive and premiumize)


def switch(word, on, profile, drive, premiumize):
    """The switch of `word` was flipped to `on`. One is always on: turning one on turns the other off; turning the one that is on off turns the other on. Returns the place now in use."""
    if not choosable(drive, premiumize) or word not in WORDS:
        return current(profile, drive, premiumize)
    other = PREMIUMIZE if word == DRIVE else DRIVE
    write(word if on else other, profile)
    return current(profile, drive, premiumize)


def route_spec(profile, drive, premiumize):
    """The Where downloads go sheet: both places, the one in use ticked, a place that is not signed in greyed out ("Not signed in", cannot be picked)."""
    now = current(profile, drive, premiumize)
    rows = [{'label': LABEL[w], 'detail': ('New downloads go here' if w == now else 'Signed in') if on else 'Not signed in', 'current': w == now, 'inert': not on}
            for w, on in ((DRIVE, drive), (PREMIUMIZE, premiumize))]
    sub = 'New downloads are sent to one place. Streams are not affected.' if (drive or premiumize) else 'Sign in to Google Drive or Premiumize cloud first. Downloads need one of them.'
    return {'heading': 'Where downloads go', 'sub': sub, 'check': True, 'rows': rows, 'button': 'Done'}


def pick(index, profile, drive, premiumize):
    """The row picked on the sheet: returns the place now in use, or None when nothing changed (a greyed row, Cancel, or the place already in use)."""
    if not isinstance(index, int) or not 0 <= index < len(WORDS):
        return None
    word = WORDS[index]
    if not (drive if word == DRIVE else premiumize) or word == current(profile, drive, premiumize):
        return None
    write(word, profile)
    return word

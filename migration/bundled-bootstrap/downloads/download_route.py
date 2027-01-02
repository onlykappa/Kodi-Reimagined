"""Where a new download goes when both Google Drive and Premiumize are signed in (Version 1.1, board docs/design/download-routing-mockups.html, approved by the owner 2026-12-22):
one place at a time, picked on the Where downloads go page (Settings › Accounts › Where downloads go, and from the Premiumize cloud page) the way the downloads account is picked among several Google Drive accounts.
Signed in to only one of them, that one is where downloads go and nothing is asked. The saved choice is one word in `download_route.json` in the profile folder. Plain Python: whether
each is signed in is passed in (host tests), `drive_signed()` reads it on the device."""
import json
import os
import tempfile
from reimagined_words import t
import device_words
from file_lock import replace as atomic_replace

NAME = 'download_route.json'
PC, DRIVE, PREMIUMIZE = 'pc', 'drive', 'premiumize'
WORDS = (DRIVE, PREMIUMIZE, PC)
LABEL = {PC: 'This PC', DRIVE: 'Google Drive', PREMIUMIZE: 'Premiumize cloud'}
KINDS = ('movie', 'episode')
KIND_NAME = {'movie': 'Films', 'episode': 'TV shows'}
FALLBACK = (DRIVE, PREMIUMIZE, PC)      # what is used when nothing (valid) is saved: Google Drive first, as V1 did


def _path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def _load(profile=None):
    """The saved choices: {'all': word, 'per_type': bool, 'movie': word, 'episode': word}. The first version saved just the one word; that still reads."""
    try:
        with open(_path(profile), 'r', encoding='utf-8-sig') as handle:      # Windows' own tools put a mark at the start
            text = handle.read().strip()
    except OSError:
        return {}
    if text in WORDS:
        return {'all': text}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _save(data, profile=None):
    where = _path(profile)
    if not where:
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.route-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def read(profile=None):
    word = _load(profile).get('all')
    return word if word in WORDS else ''


def write(word, profile=None):
    if word not in WORDS:
        return False
    data = _load(profile)
    data['all'] = word
    return _save(data, profile)


def pc_available():
    """The device itself is a place everywhere: This PC on Windows, This iPhone on the phone (the Kodi Downloads folder; 1.5, Sir 2026-12-28)."""
    return True


def label(word):
    """The place's English name on this device, for t()."""
    return device_words.here(LABEL[word]) if word in LABEL else ''


def saved_pc_folder(profile=None):
    """The folder the person chose with Change folder ('' = none chosen: Videos\\Kodi Downloads). The one place this is kept; pc_downloads.root() and the page both read it here."""
    folder = _load(profile).get('pc_folder')
    return folder if isinstance(folder, str) and folder.strip() else ''


def set_pc_folder(folder, profile=None):
    """Keep the folder downloads to This PC are saved in (a folder picker's answer). Returns False for an empty answer."""
    folder = str(folder or '').strip()
    if len(folder) > 3:
        folder = folder.rstrip('\\/')           # 'D:\\' keeps its slash, 'D:\\Films\\' loses it
    if not folder:
        return False
    data = _load(profile)
    data['pc_folder'] = folder
    return _save(data, profile)


def pc_folder(profile=None):
    """The folder a download to This PC goes to: the one chosen on the page, else Videos\\Kodi Downloads (pc_downloads.py)."""
    chosen = saved_pc_folder(profile)
    if chosen:
        return chosen
    try:
        import pc_downloads
        return pc_downloads.root_unchosen()
    except Exception:
        return ''


def short_path(path):
    """The last two folders of a path as 'Videos \u203a Kodi Downloads' (never the full user path); a drive root is just 'D:'."""
    parts = [x for x in str(path or '').replace('/', '\\').split('\\') if x]
    if not parts:
        return ''
    return ' \u203a '.join(parts[-2:]) if len(parts) > 1 else parts[0]


def disk_free(path, usage=None):
    """Free bytes on the disk holding `path` (the nearest folder that exists, as the folder may not be made yet), or None when it cannot be read."""
    try:
        if usage is None:
            import shutil
            usage = shutil.disk_usage
        here = str(path or '')
        for _ in range(32):
            if here and os.path.isdir(here):
                return int(usage(here).free)
            up = os.path.dirname(here.rstrip('\\/'))
            if not up or up == here:
                return None
            here = up
    except Exception:
        return None
    return None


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


def places(drive, premiumize, pc=False):
    """The places that can be picked, in the order the sheet lists them: This PC (needs no sign-in), Google Drive, Premiumize cloud."""
    return [w for w, on in ((PC, pc), (DRIVE, drive), (PREMIUMIZE, premiumize)) if on]


def rows_for(pc=False):
    """The places the sheet lists, signed in or not: This PC first (Windows only)."""
    return ((PC,) if pc else ()) + (DRIVE, PREMIUMIZE)


def current(profile, drive, premiumize, pc=False):
    """The place downloads go: the saved one while it is still available, else Google Drive (what V1 did), else Premiumize, else This PC; '' when none is available."""
    have = places(drive, premiumize, pc)
    if not have:
        return ''
    saved = read(profile)
    if saved in have:
        return saved
    return next(w for w in FALLBACK if w in have)


def per_type(profile=None):
    return bool(_load(profile).get('per_type'))


def for_kind(profile, kind, drive, premiumize, pc=False):
    """The place one download goes to: with Advanced: per type on, the place saved for its kind (movie | episode) while it is still available, else the single choice."""
    if per_type(profile):
        have = places(drive, premiumize, pc)
        saved = _load(profile).get(kind)
        if saved in have:
            return saved
    return current(profile, drive, premiumize, pc)


def set_per_type(on, profile, drive, premiumize, pc=False):
    """Advanced: per type on starts both kinds at the single choice; off goes back to one place, the film choice kept."""
    data = _load(profile)
    if on:
        here = current(profile, drive, premiumize, pc)
        data.update({'per_type': True, 'movie': here, 'episode': here})
    else:
        films = for_kind(profile, 'movie', drive, premiumize, pc)
        data['per_type'] = False
        if films:
            data['all'] = films
    return _save(data, profile)


def set_kind(kind, word, profile):
    if kind not in KINDS or word not in WORDS:
        return False
    data = _load(profile)
    data[kind] = word
    return _save(data, profile)


def choosable(drive, premiumize, pc=False):
    """There is something to choose between when two or more places can be picked."""
    return len(places(drive, premiumize, pc)) >= 2


def switch(word, on, profile, drive, premiumize, pc=False):
    """A place was turned on or off (the first version's switch). One is always on: turning one on makes it the place; turning the one in use off picks the next available. Returns the place now in use."""
    if not choosable(drive, premiumize, pc) or word not in WORDS:
        return current(profile, drive, premiumize, pc)
    have = places(drive, premiumize, pc)
    if on:
        write(word, profile)
    else:
        rest = [w for w in FALLBACK if w in have and w != word]
        write(rest[0], profile)
    return current(profile, drive, premiumize, pc)


def pick_place(word, profile, drive, premiumize, pc=False):
    """A place row was tapped: returns the place now in use, or None when nothing changed (a place that is not signed in, an unknown place, or the one already in use)."""
    if word not in rows_for(pc):
        return None
    signed = {PC: True, DRIVE: drive, PREMIUMIZE: premiumize}
    if not signed[word] or word == current(profile, drive, premiumize, pc):
        return None
    write(word, profile)
    return word


def kind_spec(kind, profile, drive, premiumize, pc=False):
    """The picker for one kind: only places that can be used (signed in, or This PC), the one in use ticked."""
    have = places(drive, premiumize, pc)
    now = for_kind(profile, kind, drive, premiumize, pc)
    rows = [{'label': t(label(w)), 'detail': (short_path(pc_folder(profile)) if os.name == 'nt' else t('In the Kodi Downloads folder')) if w == PC else '', 'current': w == now} for w in have]
    return {'heading': t('%s go to') % t(KIND_NAME[kind]), 'sub': t('Pick one. Places you are not signed in to are not listed.'), 'check': True, 'rows': rows, 'button': t('Done')}


def pick_kind(kind, index, profile, drive, premiumize, pc=False):
    have = places(drive, premiumize, pc)
    if not isinstance(index, int) or not 0 <= index < len(have):
        return None
    set_kind(kind, have[index], profile)
    return have[index]


def save_line(profile, kind, drive, premiumize, pc=False):
    """(place word, 'Saves to Premiumize cloud') for the Download sheet; word '' when no place can be used (then the sheet offers Sign in)."""
    word = for_kind(profile, kind, drive, premiumize, pc)
    return word, (t('Saves to %s') % t(label(word))) if word else ''

"""Where a new download goes when both Google Drive and Premiumize are signed in (Version 1.1, board docs/design/download-routing-mockups.html, approved by the owner 2026-12-22):
one place at a time, picked on the Where downloads go sheet (Settings › Accounts › Where downloads go, and from the Premiumize cloud page) the way the downloads account is picked among several Google Drive accounts.
Signed in to only one of them, that one is where downloads go and nothing is asked. The saved choice is one word in `download_route.json` in the profile folder. Plain Python: whether
each is signed in is passed in (host tests), `drive_signed()` reads it on the device."""
import json
import os
import tempfile

NAME = 'download_route.json'
PC, DRIVE, PREMIUMIZE = 'pc', 'drive', 'premiumize'
WORDS = (DRIVE, PREMIUMIZE, PC)
LABEL = {PC: 'This PC', DRIVE: 'Google Drive', PREMIUMIZE: 'Premiumize cloud'}
KINDS = ('movie', 'episode')
KIND_NAME = {'movie': 'Films', 'episode': 'Shows'}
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
        with open(_path(profile), 'r', encoding='utf-8') as handle:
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
        os.replace(tmp, where)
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
    """This PC is a place only on Windows (the folder Windows already saves to); the phone has no such row."""
    return os.name == 'nt'


def pc_folder():
    """The folder a download to This PC goes to: Videos\\Kodi Downloads (pc_downloads.py)."""
    try:
        import pc_downloads
        return pc_downloads.root()
    except Exception:
        return ''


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


def route_spec(profile, drive, premiumize, pc=False):
    """The Where downloads go sheet: every place (This PC with its folder on Windows), the one in use ticked, a place that is not signed in greyed ("Not signed in"), and the
    Advanced: per type row last. Row n is rows_for(pc)[n]; the row after the places is Advanced."""
    now = current(profile, drive, premiumize, pc)
    signed = {PC: True, DRIVE: drive, PREMIUMIZE: premiumize}
    rows = []
    for word in rows_for(pc):
        on = signed[word]
        detail = (pc_folder() if word == PC else 'Signed in') if on else 'Not signed in'
        if on and word != PC and word == now:
            detail = 'New downloads go here'
        rows.append({'label': LABEL[word], 'detail': detail, 'current': word == now and on, 'inert': not on})
    rows.append({'label': 'Advanced: per type', 'detail': 'Films and shows can go to different places \u00b7 %s' % ('On' if per_type(profile) else 'Off'), 'tint': 'FF636366', 'glyph': 'sliders.png'})
    sub = 'New downloads are sent to one place. Streams are not affected.' if places(drive, premiumize, pc) else 'Sign in to Google Drive or Premiumize cloud first. Downloads need one of them.'
    return {'heading': 'Where downloads go', 'sub': sub, 'check': True, 'rows': rows, 'button': 'Done'}


def pick(index, profile, drive, premiumize, pc=False):
    """A place row was picked: returns the place now in use, or None when nothing changed (a greyed row, Cancel, the Advanced row, or the place already in use)."""
    words = rows_for(pc)
    if not isinstance(index, int) or not 0 <= index < len(words):
        return None
    word = words[index]
    signed = {PC: True, DRIVE: drive, PREMIUMIZE: premiumize}
    if not signed[word] or word == current(profile, drive, premiumize, pc):
        return None
    write(word, profile)
    return word


def advanced_row(pc=False):
    """The index of the Advanced: per type row on the sheet."""
    return len(rows_for(pc))


def per_type_spec(profile, drive, premiumize, pc=False):
    """The Advanced: per type sheet: Films and Shows each with its place, and Turn off Advanced."""
    rows = [{'label': KIND_NAME[k], 'detail': 'Goes to %s' % LABEL.get(for_kind(profile, k, drive, premiumize, pc), 'nowhere yet')} for k in KINDS]
    rows.append({'label': 'Turn off Advanced', 'detail': 'Films and shows go to one place again. The film choice is kept.', 'tint': 'FF4A2523', 'glyph': 'xmark.png', 'danger': True})
    return {'heading': 'Advanced: per type', 'sub': 'Episodes of one show always go to the same place as the rest of that show.', 'rows': rows, 'button': 'Done'}


def kind_spec(kind, profile, drive, premiumize, pc=False):
    """The picker for one kind: only places that can be used (signed in, or This PC), the one in use ticked."""
    have = places(drive, premiumize, pc)
    now = for_kind(profile, kind, drive, premiumize, pc)
    rows = [{'label': LABEL[w], 'detail': pc_folder() if w == PC else '', 'current': w == now} for w in have]
    return {'heading': '%s go to' % KIND_NAME[kind], 'sub': 'Pick one. Places you are not signed in to are not listed.', 'check': True, 'rows': rows, 'button': 'Done'}


def pick_kind(kind, index, profile, drive, premiumize, pc=False):
    have = places(drive, premiumize, pc)
    if not isinstance(index, int) or not 0 <= index < len(have):
        return None
    set_kind(kind, have[index], profile)
    return have[index]


def save_line(profile, kind, drive, premiumize, pc=False):
    """(place word, 'Saves to Premiumize cloud') for the Download sheet; word '' when no place can be used (then the sheet offers Sign in)."""
    word = for_kind(profile, kind, drive, premiumize, pc)
    return word, ('Saves to %s' % LABEL[word]) if word else ''

"""The first-open sign-in flow's words and rules (Version 1.1, owner-approved board docs/design/first-run-signin-mockups.html, 2026-12-22).

Four screens: Welcome, Set up Kodi (one page grouped STREAMING / LIBRARY / WATCH HISTORY / MORE, with an "x of 4 done" bar), the Debrid picker and You're all set. The windows
are drawn by onboarding_page.py (phone) and migration/windows/ui/onboarding.py (PC) and driven by onboarding.py; this module holds what both share, as plain Python
(no Kodi): the rows, the progress count, the account name on a finished row, the picker's four services and the summary. Python 3.8 compatible.
"""
import debrid_services
import device_words
from reimagined_words import t     # what is said at run time is in the chosen language (PC); the tables below stay English for the page generators

TOTAL = 4                       # steps counted in "x of 4 done"
WELCOME, SETUP, PICK, ALLSET = 'IOSWelcome.xml', 'IOSOnboarding.xml', 'IOSDebridPick.xml', 'IOSAllSet.xml'
WATCH = 'IOSWatchHistory.xml'      # the PC's Watch history sheet (migration/windows/ui/onboarding.py), built like the debrid picker

# What each step is for. Keys are the saved-state keys (setup_items): 'trakt' is the Watch history step (Trakt or Simkl), 'alldebrid' is Debrid services.
# The phone lists four steps. The PC lists the same four plus Where downloads go, Home network and Subtitles; its four counted steps are Debrid services, Google Drive,
# Watch history and Home network (Notifications and Subtitles are optional there, Where downloads go always has a place picked for the person).
PHONE_GROUPS = (('STREAMING', ('alldebrid',)), ('LIBRARY', ('download',)), ('WATCH HISTORY', ('trakt',)), ('MORE', ('notify',)))
WINDOWS_GROUPS = (('STREAMING', ('alldebrid',)), ('LIBRARY & DOWNLOADS', ('drive', 'download')), ('WATCH HISTORY', ('trakt',)), ('MORE', ('home', 'subtitles', 'notify')))
COUNTED_PHONE = ('alldebrid', 'download', 'trakt', 'notify')      # 'download' always has a place (This iPhone), so it counts as done
COUNTED_WINDOWS = ('alldebrid', 'drive', 'trakt', 'home')

DEBRID_LINE = 'AllDebrid, TorBox, Real-Debrid, Premiumize'     # the PC's Debrid services line, whole (the phone's board says "Pick one of four")
# key: (name, phone line, PC line, phone action, PC action)
ROWS = {
    'alldebrid': ('Debrid services', 'Pick one of four', DEBRID_LINE, 'Choose \u203a', 'Choose \u203a'),
    'drive': ('Google Drive', 'Library and downloads', 'Your library and downloads', 'Sign in \u203a', 'Sign in \u203a'),
    'download': ('Where downloads go', '', 'Picked for you; change any time', 'Change \u203a', 'Choose \u203a'),
    'trakt': ('Trakt or Simkl', 'Marks what you watch', 'Marks what you watch, keeps your place', 'Choose \u203a', 'Choose \u203a'),
    'home': ('Home network', '', 'Lets the app confirm your VPN', '', 'Set up \u203a'),
    'subtitles': ('Subtitles', '', 'Work without a key', '', 'Optional \u203a'),
    'notify': ('Notifications', 'Episodes and games', 'Episodes, games and downloads', 'Allow \u203a', 'Try it \u203a'),
}
# The phone's own name for a row (the approved mobile sign-in board, screen 2).
PHONE_NAME = {'download': 'Where downloads are stored'}
# What a finished row says beside its green tick when the name is not known.
DONE_NAME = {'alldebrid': 'Signed in', 'drive': 'Your Drive', 'trakt': 'Signed in', 'notify': 'Allowed', 'home': 'Saved', 'subtitles': 'Key saved'}
PLACE_NAME = {'pc': 'This PC', 'drive': 'Google Drive', 'premiumize': 'Premiumize cloud'}

# The tile each step wears on the Set up Kodi page and in the summary: (tint, glyph in extras/icons). Google Drive uses its real logo (brand_drive.png); the others are plain glyph tiles.
# 'play' is the orange Debrid tile the first-run page has always had (a black play triangle, drawn as an image, so no icon file).
TILES = {'alldebrid': ('FFFF9F0A', 'play'), 'drive': ('FFFFFFFF', 'cloud.png'), 'download': ('FF8E8E93', 'download.png'), 'trakt': ('FFFF453A', 'circle-check.png'),
         'simkl': ('FFD1D1D6', 'tv.png'), 'home': ('FF0A84FF', 'house.png'), 'subtitles': ('FF5E5CE6', 'closed-captioning.png'), 'notify': ('FF30B0C7', 'bell.png')}
LOGO = {'drive': 'brand_drive.png'}

# The Debrid picker: key, name, PC line, phone line, action word. A tap signs in through the service's own existing page (debrid_choose_page.Ops.sign_in: debrid_signin_page,
# torbox_signin_page, more_signin_page); the first service signed in becomes the one in use (debrid_services.after_sign_in).
# Board screen 2b / 2c, "Where downloads are stored": (place, name, line when signed in or needing no sign-in)
STORE_ROWS = (('pc', 'This iPhone', 'In the Kodi Downloads folder'), ('drive', 'Google Drive', 'Signed in'), ('premiumize', 'Premiumize', 'Signed in'))
STORE_UNSIGNED = 'Sign in to use it'
PICK_SERVICES = (
    ('alldebrid', 'AllDebrid', 'Code sign-in', '', 'Sign in'),
    ('torbox', 'TorBox', 'Code sign-in', '', 'Sign in'),
    ('realdebrid', 'Real-Debrid', 'Code sign-in', '', 'Sign in'),
    ('premiumize', 'Premiumize', 'API key \u00b7 also adds your cloud', 'Also adds your cloud', 'Add key'),
)
RESTORE_ACTION = ''     # the Welcome page's "I already have a backup \u00b7 Restore" line; empty while the app has no restore-from-backup flow, so the line is not drawn
NO_SERVICE = 'No service \u00b7 use a P2P VPN'
# Real logo files for the four services. None of them is in the app (brand_icons.py draws only Google Drive and Trakt), so the picker shows a neutral tile with the service's
# glyph; set a name here (a file in extras/portrait) and every page uses it. Official logos are never invented or downloaded.
SERVICE_LOGO = {'alldebrid': 'brand_alldebrid.png', 'torbox': 'brand_torbox.png', 'realdebrid': 'brand_realdebrid.png', 'premiumize': 'brand_premiumize.png'}
SERVICE_GLYPH = dict((key, glyph) for key, (_tint, glyph) in debrid_services.LOOK.items())
NEUTRAL = 'FF3A3A3C'


def missing_logos():
    """The services that have no logo file, in picker order."""
    return [name for key, name, _a, _b, _c in PICK_SERVICES if not SERVICE_LOGO.get(key)]


def welcome_words():
    """The PC's Welcome page takes its words from these window properties, not from $ADDON: it is the first page of a first start, and t() answers in English
    if the language files are not loaded yet, where $ADDON would show nothing."""
    return {'welcome.title': t('Welcome to Kodi Reimagined'),
            'welcome.text': t('Films, shows and live sports in one place. Sign in to the services you use and you are ready in about two minutes.'),
            'welcome.start': t('Get started'),
            'welcome.restore': t('I already have a backup \u00b7 Restore')}


def groups(windows):
    return WINDOWS_GROUPS if windows else PHONE_GROUPS


def keys(windows):
    """The step keys in on-screen order; button 9100 + n is keys(windows)[n]."""
    return tuple(key for _title, group in groups(windows) for key in group)


def counted(windows):
    return COUNTED_WINDOWS if windows else COUNTED_PHONE


def row_text(key, windows):
    """(name, grey line, action word) of a step on this device."""
    name, phone_line, pc_line, phone_action, pc_action = ROWS[key]
    return (name, pc_line, pc_action) if windows else (PHONE_NAME.get(key, name), phone_line, phone_action)


def progress(states, windows):
    """(done, total) of the counted steps."""
    steps = counted(windows)
    return sum(1 for key in steps if states.get(key) == 'done'), len(steps)


def progress_line(states, windows):
    done, total = progress(states, windows)
    return t('%d of %d done') % (done, total)


def signed_up(states, windows):
    """How many counted steps the person did: the phone's download place is there from the start and does not count."""
    return sum(1 for key in counted(windows) if states.get(key) == 'done' and (windows or key != 'download')) + (1 if not windows and states.get('drive') == 'done' else 0)


def primary(states, windows):
    """The white button: Skip for now until something is set, then Continue."""
    done = signed_up(states, windows)
    return t('Continue') if done else t('Skip for now')


def later(states, windows):
    """The PC's small link under the white button: I'll do this later (nothing set) or Skip the rest (some set)."""
    done, _ = progress(states, windows)
    return t('Skip the rest') if done else t("I'll do this later")


def debrid_key(signed, saved):
    """The debrid service in use (its key), else the first signed in, else ''. `signed` is {key: bool}; `saved` is debrid_choice's saved word."""
    key = debrid_services.active(signed, saved)
    if key is None:
        key = next(iter(debrid_services.signed_keys(signed)), None)
    return key or ''


def debrid_name(signed, saved):
    """The same service by its real name ('Real-Debrid'), or ''."""
    key = debrid_key(signed, saved)
    return debrid_services.NAME[key] if key else ''


def watch_name(trakt, simkl):
    return t('Trakt and Simkl') if trakt and simkl else 'Trakt' if trakt else 'Simkl' if simkl else ''


def place_name(word):
    return t(device_words.here(PLACE_NAME[word])) if word in PLACE_NAME else ''


def names(states, windows, debrid='', watch=''):
    """{key: what a finished row says}: the account or service, else a short plain word."""
    out = {}
    for key in keys(windows):
        if states.get(key) == 'done':
            out[key] = (debrid if key == 'alldebrid' else watch if key == 'trakt' else '') or (t(DONE_NAME[key]) if key in DONE_NAME else t('Done', 'state'))
            if key == 'alldebrid' and debrid and not windows:
                out[key] = t('%s in use') % debrid      # the phone's grey line under Debrid services ("Real-Debrid in use"); the PC shows the bare name beside the tick
    return out


def summary_rows(states, windows, debrid_key='', debrid='', watch_key='', watch='', place=''):
    """The You're all set rows: what is set up, in step order, each as a dict (key = tile key, name, sub, status). Skipped steps are left out; they stay in
    Settings > Finish setting up. `debrid_key` is the service's own key (its tile), `watch_key` 'trakt' or 'simkl'."""
    rows = []
    if states.get('alldebrid') == 'done':
        rows.append({'key': debrid_key or 'alldebrid', 'name': debrid or t('Debrid service'), 'sub': t('Streams and downloads'), 'status': t('In use')})
    if states.get('drive') == 'done':
        rows.append({'key': 'drive', 'name': t('Google Drive'), 'sub': t('Downloads go here') if place == 'drive' else t('Library and downloads'), 'status': t('Signed in')})
    if windows_has(place, windows) and place != 'drive':
        rows.append({'key': 'download', 'name': t(PLACE_NAME[place]), 'sub': t('Downloads go here'), 'status': ''})
    elif not windows and place in PLACE_NAME and not (place == 'drive' and states.get('drive') == 'done'):
        rows.append({'key': 'download', 'name': t('Downloads'), 'sub': place_name(place), 'status': ''})
    if states.get('trakt') == 'done':
        rows.append({'key': watch_key or 'trakt', 'name': watch or t('Watch history'), 'sub': t('Watch history'), 'status': t('Signed in')})
    if states.get('home') == 'done':
        rows.append({'key': 'home', 'name': t('Home network'), 'sub': t('Lets the app confirm your VPN'), 'status': t('Saved')})
    if states.get('subtitles') == 'done':
        rows.append({'key': 'subtitles', 'name': t('Subtitles'), 'sub': t('Work without a key'), 'status': t('Key saved')})
    if states.get('notify') == 'done':
        rows.append({'key': 'notify', 'name': t('Notifications'), 'sub': t('Episodes and games'), 'status': t('Allowed')})
    return rows


def windows_has(place, windows):
    """The PC lists where downloads go when it is not Google Drive (a place picked for the person, not a sign-in)."""
    return bool(windows and place in PLACE_NAME)


SLOTS = 7     # the most rows the summary can list


def summary_properties(rows):
    """Window properties of the summary: sum.N.key / name / sub / status / tint / icon / logo for each row, '' for the empty slots, and `count`."""
    props = {'count': str(len(rows))}
    for n in range(1, SLOTS + 1):
        row = rows[n - 1] if n <= len(rows) else None
        tile_key = row['key'] if row else ''
        service = tile_key in SERVICE_GLYPH
        tint, glyph = (NEUTRAL, SERVICE_GLYPH[tile_key]) if service else TILES.get(tile_key, ('', ''))
        logo = (SERVICE_LOGO.get(tile_key) if service else LOGO.get(tile_key)) or ''
        if glyph == 'play':
            glyph = 'circle-play.png'
        props.update({'sum.%d.name' % n: row['name'] if row else '', 'sum.%d.sub' % n: row['sub'] if row else '',
                      'sum.%d.status' % n: row['status'] if row else '', 'sum.%d.tint' % n: tint, 'sum.%d.icon' % n: glyph, 'sum.%d.logo' % n: logo})
    return props


def picker_rows(signed, windows, saved=''):
    """The picker's four rows: dicts with key, name, sub, action (the word on the right) and done (True once signed in)."""
    now = debrid_services.active(signed, saved)
    rows = []
    for key, name, pc_line, phone_line, action in PICK_SERVICES:
        if signed.get(key):
            rows.append({'key': key, 'name': name, 'sub': pc_line if windows else phone_line, 'action': t('In use \u2713') if key == now else t('Signed in \u2713'), 'done': True})
        else:
            rows.append({'key': key, 'name': name, 'sub': pc_line if windows else phone_line, 'action': t(action), 'done': False})
    return rows


def store_props(now, drive, premiumize):
    """The properties of "Where downloads are stored": st.N.sub / tick / sign for STORE_ROWS in order; `now` is the place in use."""
    signed = {'pc': True, 'drive': drive, 'premiumize': premiumize}
    out = {}
    for n, (word, _name, line) in enumerate(STORE_ROWS, 1):
        out['st.%d.sub' % n] = t(line) if signed[word] else t(STORE_UNSIGNED)
        out['st.%d.tick' % n] = 'true' if word == now else ''
        out['st.%d.sign' % n] = '' if signed[word] else 'true'
    return out

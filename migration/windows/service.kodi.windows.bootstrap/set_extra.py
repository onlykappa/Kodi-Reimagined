"""Three sections of the Windows settings pages: Interface > Start-up and Interface > Lock (Version 1.2 board settings-06, screens 4 and 5) and the folder list of
Services > Network folders (board settings-04, screen 5). Rows of a kind that starts with 'sx_' come here from set_page.py: expand(row), state(row), press(row, state).

Start-up  The page the app opens on is the skin string Reimagined.OpenOn ('' is Home). Kodi's own start window setting has no say here: the skin has a Startup.xml, so Kodi always
          opens that, and it goes to Home. windows/ui/openon.py makes it read the choice: Movies and TV shows are tabs of Home and are set before Home is drawn; Live and Library
          are pages over Home, opened by open_first() below once nothing covers Home. Back therefore always ends on Home and its exit card.
Lock      Kodi's own master lock. Kodi gives an add-on no way to set, change or remove it (its setting is an action that only Kodi's settings window runs, and no builtin or JSON-RPC
          method does it), so the rows open Kodi's own page and Kodi's own number pad asks for the numbers. This file never sees, keeps, logs or passes on a PIN. The lock covers Kodi's
          windows, not a page drawn by an add-on, so allowed() asks Kodi to ask for the PIN before one of our settings pages opens.
Folders   Kodi's own file sources that are on the network, and the ones added here or in the File manager (its file, its format). An address on screen never shows a sign-in.
"""
import json
import os
import re

import file_manager
import set_controls as ui
from shared import t

OPEN_ON = 'Reimagined.OpenOn'
PAGES = (('', 'Home'), ('movies', 'Movies'), ('tv', 'TV shows'), ('live', 'Live'), ('library', 'Library'))
SWITCHED_OFF = 'Skin.HasSetting(Portrait.TabOff.%s)'
OVER_HOME = {'live': 'RunScript(service.kodi.ios.bootstrap,live)', 'library': 'ActivateWindow(1103)'}

START_LOCK = 'masterlock.startuplock'
LOCK_PAGE = 'ActivateWindow(interfacesettings,masterlock)'
LOCK_STEPS = {
    'set': ('Set a PIN', "Kodi's own lock page opens next; it looks different from ours. Choose Master lock code and settings, pick Numeric password, then type four numbers twice."),
    'change': ('Change PIN', "Kodi's own lock page opens next; it looks different from ours. Choose Master lock code and settings, pick Numeric password, then type the new four numbers twice."),
    'off': ('Turn the lock off', "Kodi's own lock page opens next; it looks different from ours. Choose Master lock code and settings, then pick Disabled."),
}
OFF_TIP = 'A four-number PIN that keeps others out of settings and profiles.'
ON_TIP = "Forgot it? You would have to reset the app's settings, so keep it somewhere safe."

NETWORK = ('smb', 'nfs', 'ftp', 'ftps', 'sftp', 'dav', 'davs', 'http', 'https', 'upnp')
NOT_FOLDERS = ('special://', 'plugin://', 'addons://')
START = 'smb://'


def _row(kind, label, help='', **more):
    return dict({'kind': kind, 'label': label, 'help': help, 'level': 'basic'}, **more)


# --- Start-up ---------------------------------------------------------------------------------------------------------------
def offered(kodi):
    """The pages that can be opened now: a tab switched off in Settings > Tabs, or Live with nothing to show, is left out. Home is always there."""
    out = []
    for key, name in PAGES:
        if key in ('movies', 'tv', 'live') and kodi.getCondVisibility(SWITCHED_OFF % key):
            continue
        if key == 'live' and not kodi.getCondVisibility('Skin.HasSetting(Portrait.HasLive)'):
            continue
        out.append((key, name))
    return out


def opens_on(kodi):
    """The chosen page; Home when none was chosen or the chosen one cannot be opened now."""
    key = kodi.getInfoLabel('Skin.String(%s)' % OPEN_ON) or ''
    return key if key in dict(offered(kodi)) else ''


def choose_page(kodi):
    pages = offered(kodi)
    keys = [key for key, _ in pages]
    now = opens_on(kodi)
    pick = ui.choose('Open on', [(name, '') for _, name in pages], keys.index(now))
    if pick < 0:
        return
    kodi.executebuiltin('Skin.SetString(%s,%s)' % (OPEN_ON, keys[pick]) if keys[pick] else 'Skin.Reset(%s)' % OPEN_ON)
    kodi.sleep(50)


def open_first(kodi=None, monitor=None, limit=240):
    """RunScript(service.kodi.windows.bootstrap,open_first), from Startup.xml when Live or Library is the chosen page. Kodi refuses a new page while a dialog is up (the Getting ready screen,
    a first-run sheet), so this waits until Home is on top with nothing over it, up to two minutes. It gives up as soon as the person has gone somewhere or plays something."""
    if kodi is None:
        import xbmc as kodi
    monitor = monitor or kodi.Monitor()
    command = OVER_HOME.get(opens_on(kodi))
    if not command:
        return False
    seen, away = False, 0
    see = kodi.getCondVisibility
    for _ in range(limit):
        if see('Player.HasMedia') or kodi.getInfoLabel('Window(Home).Property(Portrait.Tab)') in ('movies', 'tv'):
            return False
        if see('Window.IsActive(home)'):
            seen, away = True, 0
            if not see('System.HasModalDialog | Skin.HasSetting(Portrait.FirstCover)'):
                kodi.executebuiltin(command)
                return True
        elif seen and not see('System.HasModalDialog'):
            away += 1
            if away >= 6:           # three seconds: longer than Home is gone while the skin reloads
                return False
        if monitor.waitForAbort(0.5):
            return False
    return False


# --- Lock -----------------------------------------------------------------------------------------------------------------
def has_lock(kodi):
    return bool(kodi.getCondVisibility('System.HasLocks'))


def allowed(kodi=None):
    """True when the person may open or change a settings page: no lock, or the PIN was given since the app opened. Otherwise Kodi asks for it on its own pad and keeps the answer."""
    if kodi is None:
        import xbmc as kodi
    if not has_lock(kodi) or kodi.getCondVisibility('System.IsMaster'):
        return True             # never call Mastermode here: it is a toggle and would lock again
    kodi.executebuiltin('Mastermode', True)
    return bool(kodi.getCondVisibility('System.IsMaster'))


def start_lock(kodi):
    import set_page
    return bool((set_page.rpc(kodi, 'Settings.GetSettingValue', {'setting': START_LOCK}) or {}).get('value'))


def set_start_lock(kodi, on):
    import set_page
    set_page.rpc(kodi, 'Settings.SetSettingValue', {'setting': START_LOCK, 'value': bool(on)})


def lock_rows(on):
    if not on:
        return [_row('sx_pin', 'Set a PIN', step='set'), _row('tip', OFF_TIP)]
    return [_row('sx_pin', 'Change PIN', step='change'),
            _row('sx_ask', 'Ask for the PIN when the app opens', 'After too many wrong tries the app closes.'),
            _row('sx_pin', 'Turn the lock off', step='off'), _row('tip', ON_TIP)]


def open_lock_page(kodi, step):
    title, text = LOCK_STEPS[step]
    if ui.ask(title, text, 'Close', 'Open'):
        kodi.executebuiltin(LOCK_PAGE)


# --- Network folders -------------------------------------------------------------------------------------------------------------
def has_sign_in(path):
    """True when an address carries a user name or a password: before an @, or in Kodi's |options or a ?query."""
    rest = path.partition('://')[2]
    host = rest.partition('/')[0]
    port = host.rpartition(':')[2] if ':' in host and not host.startswith('[') else ''
    return '@' in host or bool(port and (not port.isdigit() or '@' in rest)) or '|' in rest or '?' in rest or '%40' in host.lower()


def safe_address(path):
    """An address fit for the screen: the kind, the computer and the folders. Everything that can carry a sign-in is left out; an address that cannot be read that way is not shown."""
    kind, _, rest = path.partition('://')
    kind = kind.lower()
    rest = re.split(r'[|?]', rest)[0]
    if kind not in NETWORK or '%40' in rest.lower() or '%3a' in rest.lower():
        return t('A shared folder')
    if has_sign_in(path):           # the last @, wherever it is: a password with a slash in it must not leave its second half behind
        if '@' not in rest:
            return t('A shared folder')
        rest = rest.rpartition('@')[2]
    return '%s://%s' % (kind, rest.rstrip('/'))


def folder_name(label, path):
    """The name of a folder's row: its own, unless that is part of an address with a sign-in in it."""
    if label and '://' not in label and not re.search('[@:|?=%]' if has_sign_in(path) else '@', label):
        return label
    return safe_address(path).rpartition('/')[2] or t('A shared folder')


def places_file():
    import xbmcvfs
    return os.path.join(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/'), file_manager.PLACES_FILE)


def read_places(path):
    """The File manager's own list of added folders: [[name, address]]. None when there is a file that cannot be read, so it is never written over."""
    try:
        with open(path, encoding='utf-8') as handle:
            return [list(entry) for entry in json.load(handle)]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, TypeError):
        return None


def write_places(path, entries):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.new', 'w', encoding='utf-8') as handle:
        json.dump(entries, handle)
    os.replace(path + '.new', path)


def folders(kodi):
    """[(name, address, added here)]: Kodi's network sources, then the ones in the File manager's list."""
    import set_page
    sources = (set_page.rpc(kodi, 'Files.GetSources', {'media': 'files'}) or {}).get('sources') or []
    out = [(folder_name(s.get('label', ''), s['file']), s['file'], False) for s in sources
           if '://' in s.get('file', '') and not s['file'].startswith(NOT_FOLDERS)]
    own = read_places(places_file()) or []
    return out + [(folder_name(e[0], e[1]), e[1], True) for e in own if len(e) == 2 and '://' in e[1]]


def kind_words(path):
    kind = path.partition('://')[0].lower()
    return {'smb': t('Windows share'), 'nfs': 'NFS'}.get(kind, t('Network'))


def folder_rows(kodi):
    rows = [_row('sx_folder', name, safe_address(path), path=path, mine=mine) for name, path, mine in folders(kodi)]
    return rows or [_row('info', 'No network folders yet', value='')]


def address_problem(typed, known):
    """Why a typed address cannot be saved, in the person's words; '' when it can."""
    if has_sign_in(typed):
        return ('Leave the user name and password out: they would be kept here as plain text. Open the folder once in Windows File Explorer '
                'and save the sign-in there.')
    if not re.match(r'(smb|nfs)://[^/\s]+/[^/]', typed, re.I):
        return 'Type the computer and the folder, for example smb://server/share.'
    if typed.rstrip('/').lower() in [path.rstrip('/').lower() for path in known]:
        return 'That folder is already in the list.'
    return ''


def add_folder(kodi):
    text = START
    while True:
        typed = ui.type_text('A network folder', text, 'The address of the shared folder.', hint='smb://server/share')
        typed = (typed or '').strip()
        if not typed or typed.lower() in ('smb://', 'nfs://'):
            return
        problem = address_problem(typed, [path for _, path, _ in folders(kodi)])
        if not problem:
            break
        if not ui.ask("That didn't work", problem, 'Close', 'Try again'):
            return
        text = START if has_sign_in(typed) else typed
    path = typed.rstrip('/') + '/'
    entries = read_places(places_file())
    if entries is None:
        ui.message("That didn't work", 'The list of folders could not be read, so nothing was changed.')
        return
    write_places(places_file(), entries + [[path.rstrip('/').rpartition('/')[2], path]])


def press_folder(kodi, row):
    address = safe_address(row['path'])
    if not row['mine']:
        ui.ask(row['label'], t("%s[CR]This one is in Kodi's own list of folders, so it is changed there.") % address, 'Close')
    elif ui.ask(row['label'], t('%s[CR]Removing it only takes it off this list. Nothing in the folder is deleted.') % address, 'Close', 'Remove', risky=True):
        entries = read_places(places_file())
        if entries is not None:
            write_places(places_file(), [e for e in entries if not (len(e) == 2 and e[1] == row['path'])])


# --- Hide controls after (the Skin page) ------------------------------------------------------------------------------------------
HIDE, HIDE_FRESH = 'OSD_Timeout', '3'                # player_osd.py: seconds; empty or 0 = never, 3 when the app is new
HIDE_CHOICES = ('3', '5', '10', '20', '30', '0')


def hide_words(value):
    return t('%s seconds') % value if value and value != '0' else t('Never')


def choose_hide(kodi):
    now = kodi.getInfoLabel('Skin.String(%s)' % HIDE) or '0'
    values = list(HIDE_CHOICES)
    if now not in values:
        values.insert(0, now)
    pick = ui.choose('Hide controls after', [(hide_words(v), '') for v in values], values.index(now), 'Choose one')
    if pick >= 0:
        kodi.executebuiltin('Skin.SetString(%s,%s)' % (HIDE, values[pick]))
        kodi.sleep(50)


# --- what set_page.py calls ----------------------------------------------------------------------------------------------------
def expand(row):
    import xbmc
    if row['kind'] == 'sx_lock':
        return lock_rows(has_lock(xbmc))
    if row['kind'] == 'sx_folders':
        return folder_rows(xbmc)
    return [row]


def state(row):
    """(kind for the page, on, grey value, dim), as set_page.row_state."""
    import xbmc
    kind = row['kind']
    if kind == 'sx_open':
        return 'value', False, dict(PAGES)[opens_on(xbmc)], False
    if kind == 'sx_hide':
        return 'value', False, hide_words(xbmc.getInfoLabel('Skin.String(%s)' % HIDE)), False
    if kind == 'sx_ask':
        return 'switch', start_lock(xbmc), '', False
    if kind == 'sx_folder':
        return 'value', False, kind_words(row['path']), False
    return 'value', False, 'Off' if row.get('step') == 'set' else '', False


def press(row, current):
    import xbmc
    kind = row['kind']
    if kind == 'sx_open':
        choose_page(xbmc)
    elif kind == 'sx_hide':
        choose_hide(xbmc)
    elif kind in ('sx_pin', 'sx_ask'):
        if not allowed(xbmc):
            return
        if kind == 'sx_pin':
            open_lock_page(xbmc, row['step'])
        elif has_lock(xbmc):
            set_start_lock(xbmc, not current[1])
    elif kind == 'sx_folder':
        press_folder(xbmc, row)
    elif kind == 'sx_addfolder':
        add_folder(xbmc)


def reset(body):
    """Reset to defaults on one of these sections: Open on goes back to Home; Ask for the PIN when the app opens goes off. The PIN and the folders stay."""
    import xbmc
    kinds = [row['kind'] for row in body]
    if 'sx_open' in kinds:
        xbmc.executebuiltin('Skin.Reset(%s)' % OPEN_ON)
        xbmc.sleep(50)
    if 'sx_hide' in kinds:
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (HIDE, HIDE_FRESH))
        xbmc.sleep(50)
    if 'sx_lock' in kinds and has_lock(xbmc) and allowed(xbmc):
        set_start_lock(xbmc, False)
        ui.message('The PIN is still on', 'Reset does not remove it. Use Turn the lock off for that.')

"""Reimagined settings (Version 1.1, owner-approved board docs/design/reimagined-settings-mockups.html, Option A and Screen 3, 2026-12-22): the app's own settings in one place.

Settings home keeps Accounts, Finish setting up and one Reimagined settings card (where Tools and help was); Kodi's own pages sit under "Kodi". The card opens a page with four groups:
Watching, Library & storage, App and Help. This module holds what both apps share: the rows and their order, where every old row went (MOVES), the live values on the right, the
card's grey line and the quick switch sheet of the Debrid service row. Plain Python: Kodi, the sheets and the lookups are injected, so every rule is tested without Kodi."""
import debrid_services as ds

TITLE = 'Reimagined settings'
GREEN_DOT = 'FF30D158'
BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'
VALUE = '$INFO[Window(Home).Property(KodiIOS.Rv.%s)]'

BLUE, GREEN, ORANGE, PURPLE, TEAL, SILVER, RED = 'FF0A84FF', 'FF30D158', 'FFFF9F0A', 'FFBF5AF2', 'FF30B0C7', 'FF48484A', 'FFFF453A'

# key: (label, grey line, glyph, tint, where it appears: 'both' | 'win' | 'phone', capability that must be supported on Windows)
ITEMS = {
    'debrid': ('Debrid service', 'Which service streams and downloads', 'bolt.png', ORANGE, 'both', ''),
    'streaming': ('Streaming', 'Quality, seasons, next episode', 'film.png', TEAL, 'both', ''),
    'providers': ('Providers', 'Where sources come from', 'tower-broadcast.png', TEAL, 'both', ''),
    'upscale': ('AI Upscale', 'Sharper new downloads', 'wand-magic-sparkles.png', PURPLE, 'both', 'preparation_conversion'),
    'library_status': ('Library status', 'What is ready, waiting or paused', 'file-waveform.png', PURPLE, 'both', ''),
    'where': ('Where downloads go', 'Google Drive or Premiumize cloud', 'download.png', BLUE, 'both', ''),
    'drive': ('Google Drive', 'Kodi Downloads folder', 'cloud.png', BLUE, 'both', ''),
    'premiumize': ('Premiumize cloud', 'My Files in Library', 'cloud.png', 'FFFF375F', 'both', ''),
    'library': ('Library', 'Movies, TV shows and transfers', 'folder.png', BLUE, 'phone', ''),
    'favourites': ('Favourites', 'Your lists and imports', 'star.png', ORANGE, 'both', ''),
    'notifications': ('Notifications', 'Episodes, games and downloads', 'bell.png', RED, 'both', 'notifications_when_closed'),
    'updates': ('Check for updates', 'Updates the app in place', 'cloud-arrow-down.png', GREEN, 'both', ''),
    'how': ('How it works', 'A short walk through the app', 'circle-info.png', SILVER, 'both', ''),
    'export': ('Export diagnostic log', 'A log to share, no accounts in it', 'list.png', BLUE, 'both', ''),
    'files': ('File manager', 'Folders and sources', 'folder.png', TEAL, 'both', ''),
    'events': ('Event log', 'What Kodi noted', 'list.png', SILVER, 'both', ''),
    'info': ('Information', 'Version, storage, hardware', 'circle-info.png', SILVER, 'both', ''),
    'recovery': ('iPhone navigation / recovery', 'If the app will not respond', 'life-ring.png', RED, 'phone', ''),
    'activity': ('Activity', 'Uploads and downloads in progress', 'bars-progress.png', BLUE, 'phone', ''),
}
GROUPS = (
    ('Watching', ('debrid', 'streaming', 'providers', 'upscale')),
    ('Library & storage', ('library_status', 'where', 'drive', 'premiumize', 'library')),
    ('App', ('favourites', 'notifications', 'updates', 'how')),
    ('Help', ('export', 'files', 'events', 'info', 'recovery', 'activity')),
)
# The live value on the right of a row (a window property of Home, set by values()); '' for a row with only a chevron.
VALUE_KEYS = ('debrid', 'where', 'drive', 'premiumize')
VALUE_LABEL = {key: VALUE % key for key in VALUE_KEYS}
VALUE_LABEL['upscale'] = '$INFO[Window(Home).Property(KodiIOS.UpscaleSummary)]'
VALUE_LABEL['notifications'] = '$INFO[Window(Home).Property(KodiIOS.NotifyStatus)]'

WINDOWS_ACTION = {
    'debrid': BOOT % 'debrid_quick_switch',
    'streaming': 'RunScript(service.kodi.windows.bootstrap,custom,streaming)',
    'providers': BOOT % 'providers_page',
    'upscale': BOOT % 'upscale_settings',
    'library_status': BOOT % 'library_status',
    'where': BOOT % 'download_route_page',
    'drive': BOOT % 'drive_accounts_page',
    'premiumize': BOOT % 'reimagined_values,premiumize',
    'favourites': BOOT % 'favourites_manager',
    'notifications': BOOT % 'notify_test',
    'updates': 'RunScript(service.kodi.windows.bootstrap,update)',
    'how': BOOT % 'how_it_works_page',
    'export': BOOT % 'export_logs',
    'files': 'ActivateWindow(filemanager)',
    'events': 'ActivateWindow(eventlog)',
    'info': 'ActivateWindow(systeminfo)',
}


def rows(platform='phone', supported=lambda cap: True):
    """[(group heading, [key, ...])] for 'win' or 'phone': a row for the other platform or whose capability is unsupported is left out; an empty group goes."""
    out = []
    for heading, keys in GROUPS:
        keep = [k for k in keys if ITEMS[k][4] in ('both', 'win' if platform == 'win' else 'phone') and (platform != 'win' or not ITEMS[k][5] or supported(ITEMS[k][5]))]
        if keep:
            out.append((heading, keep))
    return out


def label(key):
    return ITEMS[key][0]


# --- where every row went ----------------------------------------------------------------------------------------------------------------------------------
# (row, where it was, where it is now). 'home' is Settings home's Kodi list; 'reimagined' is a row of the Reimagined settings page.
MOVES = (
    ('Streaming', 'Settings home', 'reimagined'), ('Providers', 'Settings home', 'reimagined'), ('Library status', 'Settings home', 'reimagined'),
    ('AI Upscale', 'Settings home', 'reimagined'), ('Google Drive', 'Tools and help', 'reimagined'), ('Favourites', 'Tools and help', 'reimagined'),
    ('Notifications', 'Tools and help', 'reimagined'), ('Check for updates', 'Tools and help', 'reimagined'), ('How it works', 'Tools and help', 'reimagined'),
    ('Export diagnostic log', 'Tools and help', 'reimagined'), ('File manager', 'Tools and help', 'reimagined'), ('Event log', 'Tools and help', 'reimagined'),
    ('Information', 'Tools and help', 'reimagined'), ('Add-ons', 'Tools and help', 'home'),
    ('Profiles', 'Settings home', 'home'), ('Skin', 'Settings home', 'home'), ('Customisation', 'Settings home', 'home'), ('Interface', 'Settings home', 'home'),
    ('Player', 'Settings home', 'home'), ('Media', 'Settings home', 'home'), ('System', 'Settings home', 'home'), ('Services', 'Settings home', 'home'),
    ('AirPlay test', 'Tools and help', 'hidden'),
)
KODI_PAGES = ('Profiles', 'Skin', 'Customisation', 'Interface', 'Player', 'Media', 'System', 'Services', 'Add-ons')


# --- live values -----------------------------------------------------------------------------------------------------------------------------------------------

def debrid_value(signed, saved):
    """The green "● Real-Debrid in use" of the Debrid service row; grey words when none is in use or none is signed in."""
    now = ds.active(signed, saved)
    if now:
        return '[COLOR %s]\u25cf %s in use[/COLOR]' % (GREEN_DOT, ds.NAME[now])
    return 'None in use' if ds.signed_keys(signed) else 'Not signed in'


def card_line(signed, saved, short=False):
    """The grey line of the Reimagined settings card on Settings home. `short` (Windows, where the card is 560 units wide and the line would be cut) drops \"storage\"."""
    now = ds.active(signed, saved)
    more = 'streaming & more' if short else 'streaming, storage & more'
    return ('%s in use \u00b7 %s' % (ds.NAME[now], more)) if now else ('Streaming, library & more' if short else 'Streaming, library, storage & more')


def drive_value(count):
    return 'Not signed in' if not count else ('1 account' if count == 1 else '%d accounts' % count)


def premiumize_value(signed, used_text):
    return 'Not signed in' if not signed else ('%s used' % used_text if used_text else 'Signed in')


def values(signed, saved, where_text, drive_count, premiumize_signed, premiumize_used, short=False):
    """{property name: text} for Home: KodiIOS.Rv.debrid / where / drive / premiumize / card."""
    return {'KodiIOS.Rv.debrid': debrid_value(signed, saved), 'KodiIOS.Rv.where': where_text, 'KodiIOS.Rv.drive': drive_value(drive_count),
            'KodiIOS.Rv.premiumize': premiumize_value(premiumize_signed, premiumize_used), 'KodiIOS.Rv.card': card_line(signed, saved, short)}


# --- the quick switch ------------------------------------------------------------------------------------------------------------------------------------------

def order(signed):
    """Service keys as the sheet lists them: the signed-in ones first (menu order), then those not signed in."""
    return ds.signed_keys(signed) + [k for k in ds.ORDER if not signed.get(k)]


def switch_spec(signed, saved, details=None):
    """The small sheet of the Debrid service row. Each signed-in service shows its premium date and a tap makes it the one in use (the others turn off, DEC-103); a service not signed in
    says Sign in. 'Manage in Accounts' is the link, Done the button. Returns (spec, keys): keys[i] is the service of row i."""
    details = details or {}
    now = ds.active(signed, saved)
    keys = order(signed)
    out = []
    for key in keys:
        tint, glyph = ds.LOOK[key]
        row = {'label': ds.NAME[key], 'tint': tint, 'glyph': glyph}      # the tile is the service's own glyph, as on the Debrid services page
        if not signed.get(key):
            row.update({'detail': 'Not signed in', 'tag': 'Sign in'})
        else:
            text = details.get(key) or 'Signed in'
            row['detail'] = text[:1].upper() + text[1:]
            if key == now:
                row.update({'tag': 'In use', 'tag_kind': 'best', 'current': True})
            else:
                row['tag'] = 'Use this'
        out.append(row)
    return {'heading': 'Debrid service', 'sub': 'One service streams and downloads at a time.', 'rows': out, 'link': 'Manage in Accounts \u203a', 'button': 'Done'}, keys


def make_current(key, signed, saved, profile=None, notify=None):
    """One tap on a signed-in service: it becomes the one in use and the others turn off, with the toast "<service> is now in use". No confirm step. Returns True when the choice changed.
    The word saved is the Debrid services page's own (debrid_services.toggle): this reuses its rule instead of repeating it."""
    import debrid_choice as dc
    if not signed.get(key) or ds.active(signed, saved) == key:
        return False
    dc.write(ds.toggle(key, signed, saved), profile)
    if notify:
        notify('info', '%s is now in use' % ds.NAME[key], 'Streams and downloads use it now.')
    return True

"""Reimagined settings (Version 1.1, owner-approved board docs/design/reimagined-settings-mockups.html, Option A and Screen 3, 2026-12-22): the app's own settings in one place.

Settings home keeps Accounts, Finish setting up and one Reimagined settings card (where Tools and help was); Kodi's own pages sit under "Kodi". The card opens a page with four groups:
Watching, Library & storage, App and Help. This module holds what both apps share: the rows and their order, where every old row went (MOVES), the live values on the right, the
card's grey line ; the Debrid service row opens the full Debrid services page (debrid_choose_page). Plain Python: Kodi, the sheets and the lookups are injected, so every rule is tested without Kodi."""
import debrid_services as ds
from reimagined_words import t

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
    'p2p': ('P2P', 'Stream and download without a debrid service', 'arrow-up-arrow-down.png', TEAL, 'both', ''),
    'upscale': ('AI Upscale', 'Sharper new downloads', 'wand-magic-sparkles.png', PURPLE, 'phone', 'preparation_conversion'),   # Windows: gone (1.2 board 12), kept off by upscale_win.py
    'library_status': ('Library status', 'What is ready, waiting or paused', 'file-waveform.png', PURPLE, 'both', ''),
    'where': ('Where downloads go', 'Google Drive or Premiumize cloud', 'download.png', BLUE, 'both', ''),
    'drive': ('Google Drive', 'Kodi Downloads folder', 'cloud.png', BLUE, 'both', ''),
    'premiumize': ('Premiumize cloud', 'My Files in Library', 'cloud.png', 'FFFF375F', 'both', ''),
    'library': ('Library', 'Movies, TV shows and transfers', 'folder.png', BLUE, 'off', ''),
    'favourites': ('Favourites', 'Your lists and imports', 'star.png', ORANGE, 'win', ''),
    'notifications': ('Notifications', 'Episodes, games and downloads', 'bell.png', RED, 'both', 'notifications_when_closed'),
    'updates': ('Check for updates', 'Updates the app in place', 'cloud-arrow-down.png', GREEN, 'both', ''),
    'preintegrated': ('Pre-integrated add-ons', 'Come with the app and update with it', 'puzzle-piece.png', 'FF5E5CE6', 'both', ''),   # board addon-windows-06
    'how': ('How it works', 'A short walk through the app', 'circle-info.png', SILVER, 'both', ''),
    'report': ('Report a problem', 'One file about what went wrong, to send yourself', 'flag-regular.png', BLUE, 'both', ''),      # boards v1.5/mobile-13 and v1.2/settings-31
    'export': ('Export diagnostic log', 'A log to share, no accounts in it', 'list.png', BLUE, 'both', ''),
    'files': ('File manager', 'Folders and sources', 'folder.png', TEAL, 'both', ''),
    'events': ('Event log', 'What Kodi noted', 'list.png', SILVER, 'both', ''),
    'info': ('Information', 'Version, storage, hardware', 'circle-info.png', SILVER, 'both', ''),
    'recovery': ('iPhone navigation / recovery', 'If the app will not respond', 'life-ring.png', RED, 'phone', ''),
    'activity': ('Activity', 'Uploads and downloads in progress', 'bars-progress.png', BLUE, 'off', ''),
}
GROUPS = (
    ('Watching', ('debrid', 'streaming', 'providers', 'p2p', 'upscale')),
    ('Library & storage', ('library_status', 'where', 'drive', 'premiumize', 'library')),
    ('App', ('favourites', 'notifications', 'updates', 'preintegrated', 'how')),
    ('Help', ('report', 'export', 'files', 'events', 'info', 'recovery', 'activity')),
)
# The phone's grey line under a row where its board (v1.5/mobile-11) words it shorter or for a phone; the others are ITEMS' own.
PHONE_LINES = {'debrid': 'Streams and downloads', 'p2p': 'Without a debrid service', 'upscale': 'Sharper new downloads',
               'library_status': 'Ready, waiting or paused', 'where': 'Phone, Drive or Premiumize', 'updates': 'Get the newest version'}
# On a phone these are not in this app yet: the row says so and opens a page that says so (P2P: board mobile-11; AI Upscale: Sir, 2026-12-28).
PHONE_SOON = ('p2p', 'upscale')
# The live value on the right of a row (a window property of Home, set by values()); '' for a row with only a chevron.
VALUE_KEYS = ('debrid', 'where', 'drive', 'premiumize')
VALUE_LABEL = {key: VALUE % key for key in VALUE_KEYS}
VALUE_LABEL['p2p'] = VALUE % 'p2p'      # Windows only; set by reimagined_values.refresh
PHONE_VALUE_KEYS = ('streaming', 'library_status', 'updates')      # board v1.5/mobile-11; the PC's rows keep only their chevron
PHONE_VALUE_KEYS += ('preintegrated',) if ITEMS['preintegrated'][4] == 'both' else ()      # board v1.5/mobile-23: once phones have the row
VALUE_LABEL['upscale'] = '$INFO[Window(Home).Property(KodiIOS.UpscaleSummary)]'
VALUE_LABEL['notifications'] = '$INFO[Window(Home).Property(KodiIOS.NotifyStatus)]'

WINDOWS_ACTION = {
    'debrid': BOOT % 'debrid_choose_page',
    'streaming': 'RunScript(service.kodi.windows.bootstrap,custom,streaming)',
    'providers': BOOT % 'providers_page',
    'p2p': BOOT % 'p2p_page',
    'upscale': BOOT % 'upscale_settings',
    'library_status': BOOT % 'library_status',
    'where': BOOT % 'download_route_page',
    'drive': BOOT % 'drive_accounts_page',
    'premiumize': BOOT % 'reimagined_values,premiumize',
    'favourites': BOOT % 'favourites_manager',
    'notifications': BOOT % 'notifications',      # Version 1.2 board 12: the bell's page (the PC has no messages while Kodi is closed)
    'updates': 'RunScript(service.kodi.windows.bootstrap,update)',
    'preintegrated': 'RunScript(service.kodi.windows.bootstrap,preintegrated)',
    'how': BOOT % 'how_it_works_page',
    'report': 'RunScript(service.kodi.windows.bootstrap,report)',      # board settings-31, choice A: over Export diagnostic log, which stays
    'export': BOOT % 'export_logs',
    'files': 'RunScript(service.kodi.windows.bootstrap,files)',   # Version 1.2 Set 2 board 9
    'events': 'RunScript(service.kodi.windows.bootstrap,events_page)',   # Version 1.2 Set 2 board 10 screens 3-7
    'info': 'RunScript(service.kodi.windows.bootstrap,setpage,sysinfo)',   # Version 1.2 Set 2 board 10
}


def rows(platform='phone', supported=lambda cap: True):
    """[(group heading, [key, ...])] for 'win' or 'phone': a row for the other platform or whose capability is unsupported is left out; an empty group goes."""
    out = []
    for heading, keys in GROUPS:
        keep = [k for k in keys if ITEMS[k][4] in ('both', 'win' if platform == 'win' else 'phone') and (platform != 'win' or not ITEMS[k][5] or supported(ITEMS[k][5]) or k == 'notifications')]
        if keep:
            out.append((heading, keep))
    return out


# Windows names (Version 1.2 board 12, owner 2026-12-23): on the PC the Favourites row only imports a list into Kodi's favourites, so it says so. The search
# finds it by both names (FOUND_AS). The phone keeps ITEMS' names.
WINDOWS_LABEL = {'favourites': 'Import favourites list'}
FOUND_AS = {'favourites': ('Favourites',)}


def label(key, platform='phone'):
    if platform == 'win':
        return WINDOWS_LABEL.get(key, ITEMS[key][0])
    return ITEMS[key][0]


# --- where every row went ----------------------------------------------------------------------------------------------------------------------------------
# (row, where it was, where it is now). 'home' is Settings home's Kodi list; 'reimagined' is a row of the Reimagined settings page.
MOVES = (
    ('Streaming', 'Settings home', 'reimagined'), ('Providers', 'Settings home', 'reimagined'), ('Library status', 'Settings home', 'reimagined'),
    ('AI Upscale', 'Settings home', 'reimagined'), ('Google Drive', 'Tools and help', 'reimagined'), ('Favourites', 'Tools and help', 'reimagined'),      # Favourites: the PC's row; the phone's is under Library
    ('Notifications', 'Tools and help', 'reimagined'), ('Check for updates', 'Tools and help', 'reimagined'), ('How it works', 'Tools and help', 'reimagined'),
    ('Export diagnostic log', 'Tools and help', 'reimagined'), ('File manager', 'Tools and help', 'reimagined'), ('Event log', 'Tools and help', 'reimagined'),
    ('Information', 'Tools and help', 'reimagined'), ('Add-ons', 'Tools and help', 'home'),
    ('Profiles', 'Settings home', 'home'), ('Skin', 'Settings home', 'home'), ('Customisation', 'Settings home', 'home'), ('Interface', 'Settings home', 'home'),
    ('Player', 'Settings home', 'home'), ('Media', 'Settings home', 'home'), ('System', 'Settings home', 'home'), ('Services', 'Settings home', 'home'),
    ('AirPlay test', 'Tools and help', 'hidden'),
)
KODI_PAGES = ('Profiles', 'Skin', 'Customisation', 'Interface', 'Player', 'Media', 'System', 'Services', 'Add-ons')


# --- live values -----------------------------------------------------------------------------------------------------------------------------------------------

def debrid_value(signed, saved, phone=False):
    """The green "● Real-Debrid in use" of the Debrid service row, on a phone "● Real-Debrid" (board v1.5/mobile-11); grey words when none is in use or none is signed in."""
    now = ds.active(signed, saved)
    if now:
        return '[COLOR %s]\u25cf %s[/COLOR]' % (GREEN_DOT, ds.NAME[now] if phone else t('%s in use') % ds.NAME[now])
    return t('None in use') if ds.signed_keys(signed) else t('Not signed in')


def card_line(signed, saved, short=False):
    """The grey line of the Reimagined settings card on Settings home. `short` (Windows, where the card is 560 units wide and the line would be cut) drops \"storage\"."""
    now = ds.active(signed, saved)
    more = t('streaming & more') if short else t('streaming, storage & more')
    return (t('%s in use · %s') % (ds.NAME[now], more)) if now else (t('Streaming, library & more') if short else t('Streaming, library, storage & more'))


def p2p_value(state):
    """The P2P row (board settings-14 screen 8): p2p_switch.state()."""
    return {'on': t('On'), 'off': t('Off'), 'notneeded': t('Not needed')}.get(state, t('Off'))


def drive_value(count):
    return t('Not signed in') if not count else (t('1 account') if count == 1 else t('%d accounts') % count)


def premiumize_value(signed, used_text):
    return t('Not signed in') if not signed else ('%s used' % used_text if used_text else t('Signed in'))


def phone_values(auto_quality, ready, version, kept=''):
    """{property name: text} of the rows only the phone's boards give a value: Streaming, Library status, Check for updates and Pre-integrated add-ons (`kept`: how many; "5 add-ons" does not fit beside the row's line). An empty library shows none."""
    return {'KodiIOS.Rv.streaming': t('Best fit') if auto_quality else t('You choose'), 'KodiIOS.Rv.library_status': t('%d ready') % ready if ready else '',
            'KodiIOS.Rv.updates': version, **({'KodiIOS.Rv.preintegrated': kept} if 'preintegrated' in PHONE_VALUE_KEYS else {})}


def values(signed, saved, where_text, drive_count, premiumize_signed, premiumize_used, short=False):
    """{property name: text} for Home: KodiIOS.Rv.debrid / where / drive / premiumize / card."""
    return {'KodiIOS.Rv.debrid': debrid_value(signed, saved), 'KodiIOS.Rv.where': where_text, 'KodiIOS.Rv.drive': drive_value(drive_count),
            'KodiIOS.Rv.premiumize': premiumize_value(premiumize_signed, premiumize_used), 'KodiIOS.Rv.card': card_line(signed, saved, short)}

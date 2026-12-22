"""Windows-only desktop Settings home (1080i/Settings.xml, replacing the landscape skin's own window for this app).

Two columns (owner 2026-12-18, board settings-two-column.png; see xml()). The rows: KODI (skin, interface, player, media, providers, library status, system, services, profiles) and
ACCOUNTS AND TOOLS (Google Drive, favourites, updates, how it works, add-ons, file manager, event log, diagnostics, information).
It follows the platform capability table (capabilities.py, DEC-WIN-003): a row tied to a capability the Windows edition does not have
(AI upscale needs the converter, the iPhone's closed-app notifications, AirPlay, iPhone recovery) is left out, and the bottom line says so in
plain words, built from the same table, so a later change to the table changes this page. Rows open Kodi's own settings windows or the shared
pages (placed by column.py); the page draws, it never changes a setting itself.
"""
from pathlib import Path
import sys
import xml.sax.saxutils as sx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import portrait as p
import capabilities

W, H = 1920, 1080
M = 72
GAP = 24
ROW_W = W - 2 * M                      # 1776: margin to margin
ROW_H, ROW_GAP = 60, 10                # 60: with Customisation and Streaming the home has 13 rows and 68 ran past the bottom of the 1080 screen (1166)
LIST_Y = 124
TILE = 42
GROUP_GAP = 30
BACK = 9001
BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'
BLUE, GREEN, ORANGE, PURPLE, TEAL, SILVER, RED = 'FF0A84FF', 'FF30D158', 'FFFF9F0A', 'FFBF5AF2', 'FF30B0C7', 'FF48484A', 'FFFF453A'   # TEAL and SILVER darker: a white glyph on the light shades vanished (PC test, build 88)

# (label, one grey line, action, glyph, tint, capability that must be supported or limited)
KODI = [
    # First: the master profile and the others (owner: the master profile at the top so services and such can be adjusted). The page is the shared one, drawn wide by profilespage.py.
    ('Accounts', 'Sign in to AllDebrid, Trakt, Google Drive and providers', BOOT % 'accounts_page', 'circle-user.png', GREEN, ''),
    ('Profiles', 'Master profile, login screen and other profiles', BOOT % 'profiles_page', 'user.png', BLUE, ''),
    ('Skin', 'Menus, looks and details', 'ActivateWindow(skinsettings)', 'paintbrush.png', PURPLE, ''),
    ('Customisation', 'Tabs, controls, badges, views', 'RunScript(service.kodi.windows.bootstrap,custom,custom)', 'sliders.png', BLUE, ''),
    ('Streaming', 'Quality, seasons, downloads, next episode', 'RunScript(service.kodi.windows.bootstrap,custom,streaming)', 'film.png', TEAL, ''),
    ('Interface', 'Language, regional, screensaver', 'ActivateWindow(interfacesettings)', 'palette.png', BLUE, ''),
    ('Player', 'Playback, subtitles', 'ActivateWindow(playersettings)', 'circle-play.png', GREEN, ''),
    ('Media', 'Library and metadata', 'ActivateWindow(mediasettings)', 'film.png', ORANGE, ''),
    ('Providers', 'Where sources come from', BOOT % 'providers_page', 'tower-broadcast.png', TEAL, ''),
    ('Library status', 'What is ready, waiting or paused', BOOT % 'library_status', 'file-waveform.png', PURPLE, ''),
    ('AI Upscale', 'Sharper new downloads', BOOT % 'upscale_settings', 'wand-magic-sparkles.png', PURPLE, 'preparation_conversion'),
]
DEVICE = [
    ('System', 'Display, audio, internet', 'ActivateWindow(systemsettings)', 'gear.png', SILVER, ''),
    ('Services', 'Control, UPnP, weather', 'ActivateWindow(servicesettings)', 'sitemap.png', TEAL, ''),
]
TOOLS_WINDOW = 1130
TOOLS_FILE = 'Custom_1130_Tools.xml'
TOOLS_ROW = ('Tools and help', 'Updates, add-ons, logs, favourites', 'ActivateWindow(%d)' % TOOLS_WINDOW, 'wrench.png', SILVER, '')
TOOLS = [
    ('Google Drive', 'Accounts and the Kodi Downloads folder', BOOT % 'drive_accounts_page', 'cloud.png', BLUE, ''),
    ('Favourites', 'Your lists and imports', BOOT % 'favourites_manager', 'star.png', ORANGE, ''),
    ('Notifications', 'Sends a test notice while Kodi is open', BOOT % 'notify_test', 'bell.png', RED, 'notifications_when_closed'),
    ('Check for updates', 'Updates the app in place', 'RunScript(service.kodi.windows.bootstrap,update)', 'cloud-arrow-down.png', GREEN, ''),
    ('How it works', 'A short walk through the app', BOOT % 'how_it_works_page', 'circle-info.png', SILVER, ''),
    ('Add-ons', 'Installed and updates', 'ActivateWindow(addonbrowser)', 'puzzle-piece.png', ORANGE, ''),
    ('File manager', 'Folders and sources', 'ActivateWindow(filemanager)', 'folder.png', TEAL, ''),
    ('Event log', 'What Kodi noted', 'ActivateWindow(eventlog)', 'list.png', SILVER, ''),
    ('Export diagnostic log', 'A log to share, no accounts in it', BOOT % 'export_logs', 'list.png', BLUE, ''),
    ('AirPlay test', 'Send a test video to a TV (build test)', 'RunScript(service.kodi.windows.bootstrap,playontv)', 'tv.png', PURPLE, ''),
    ('Information', 'Version, storage, hardware', 'ActivateWindow(systeminfo)', 'circle-info.png', SILVER, ''),
]
# What the bottom line calls each capability that is switched off.
NAMES = {'preparation_conversion': 'AI upscale and the converter', 'airplay': 'AirPlay sending',
         'notifications_when_closed': 'notices while Kodi is closed'}
WINDOW_FILE = 'Settings.xml'
BACKUP = 'windows-original-Settings.xml'


def supported(rows, table=None):
    """The rows the Windows edition can offer: a row with a capability is kept unless the table says unsupported."""
    table = table or capabilities.table()
    return [r for r in rows if not r[5] or table.get(r[5], {}).get('status') != 'unsupported']


def left_out(table=None):
    table = table or capabilities.table()
    return [NAMES[k] for k in sorted(NAMES) if table.get(k, {}).get('status') == 'unsupported']


def note(table=None):
    gone = left_out(table)
    if not gone:
        return ''
    return 'Not on Windows: ' + ', '.join(gone[:-1]) + (' and ' if len(gone) > 1 else '') + gone[-1] + '.'


CARD_R = 26                            # the card and focus corner (round_s.png)


def row(ident, y, spec, first, up, down, sub=False):
    """One row of a card (approved mockup settings-accounts-proposed.html): a coloured tile with a white glyph, the name, the grey words at the right (or under the name for
    the Accounts row) and a chevron. The white rim on a focused row is two surfaces drawn under the text; the button itself is transparent. y is the row's top inside its card."""
    label, text, action, glyph, tint, _ = spec
    w = ROW_W
    out = ('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
           '<onup>%s</onup><ondown>%s</ondown><onclick>%s</onclick></control>' % (ident, y, w, ROW_H, up, down, sx.escape(action)))
    focus = '<visible>Control.HasFocus(%d)</visible>' % ident
    out += p.surface(0, y, w, ROW_H, 'round_s.png', 'FFFFFFFF', CARD_R, focus) + p.surface(3, y + 3, w - 6, ROW_H - 6, 'round_s.png', 'FF2C2C2E', CARD_R - 3, focus)
    if not first:
        out += p.image(96, y, w - 96 - 24, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % ident)
    out += p.surface(24, y + (ROW_H - TILE) // 2, TILE, TILE, 'tile84.png', tint, 21) + p.icon(24 + 5, y + (ROW_H - TILE) // 2 + 5, TILE - 10, glyph, p.WHITE)
    if sub:
        out += p.label(96, y + 4, w - 200, 32, '[B]%s[/B]' % label, 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
        out += p.label(96, y + 31, w - 200, 26, text, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    else:
        out += p.label(96, y, 700, ROW_H, '[B]%s[/B]' % label, 'wd_button', p.WHITE, 'left', '<aligny>center</aligny><scroll>false</scroll>')
        out += p.label(w - 700 - 64, y, 700, ROW_H, text, 'wd_caption', p.GREY, 'right', '<aligny>center</aligny><scroll>false</scroll>')
    out += p.icon(w - 52, y + (ROW_H - 22) // 2, 22, 'chevron-right.png', p.GREY)
    return out


def page(title, groups, first_id, back=BACK, window=''):
    """groups: [(heading or '', [spec, ...], accounts_style)]. Absolute layout, no scrolling: the pages fit on the 1080 canvas. Up from the first row is Back; Down on the last stays."""
    flat = [(first_id + n) for n in range(sum(len(g[1]) for g in groups))]
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    y, n = LIST_Y, 0
    for heading, rows, sub in groups:
        if heading:
            body += p.label(M + 24, y + 4, 800, 30, heading.upper(), 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
            y += 34
        h = ROW_H * len(rows)
        inner = p.surface(0, 0, ROW_W, h, 'round_s.png', p.SURFACE, CARD_R)
        for i, spec in enumerate(rows):
            ident = flat[n]
            up = flat[n - 1] if n else back
            down = flat[n + 1] if n + 1 < len(flat) else ident
            inner += row(ident, i * ROW_H, spec, i == 0, up, down, sub)
            n += 1
        body += '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (M, y, ROW_W, h, inner)
        y += h + GROUP_GAP
    body += p.nav_button(back, M - 10 + 18, 16, 'chevron-left.png', 'Action(Back)', '<ondown>%d</ondown>' % flat[0])
    body += p.label(M + 90, 32, 900, 76, title, 'wd_page', p.WHITE, 'left')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window%s><defaultcontrol always="true">%d</defaultcontrol><controls>' % (window, flat[0]) + body + '</controls></window>')


# Two columns (owner 2026-12-18, approved board 40 Design/windows-settings-board/settings-two-column.png): search, the master user and what is left to set up
# on the left; one card with Kodi's own pages on the right, Profiles first. Tools and help sits in its own card under the left column (approved 2026-12-20).
LEFT_X, LEFT_W = M, 560
RIGHT_X, RIGHT_W = 672, 1176
TOP = 124
PAGE_BOTTOM = 1040
RIGHT_ROW = 82                         # eleven rows with Profiles first: 124 + 902 = 1026, inside 1080
RIGHT_ORDER = ('Profiles', 'Skin', 'Interface', 'Customisation', 'Player', 'Streaming', 'Media', 'Providers', 'Library status', 'AI Upscale', 'System', 'Services')
RIGHT_ID = 9100
SEARCH_ID, MASTER_ID, TOOLS_ID = 9140, 9141, 9146
LEFT_LIST = 9139
SEARCH = BOOT % 'settings_search'      # the shared Settings search window (IOSSettingsSearch.xml, widened by fullwidth.py)
SEARCH_H, MASTER_H, LEFT_GAP = 68, 144, 22
# Owner-approved 2026-12-20 (40 Design/windows-settings-board/settings-finish-setup.png): every step of the Set up Kodi sheet (setup_items.WINDOWS_ROWS), then one card with
# Tools and help only; Profiles is the first row of the right list. Six rows end at 1032, inside PAGE_BOTTOM.
SETUP_HEAD, SETUP_ROW, SETUP_MAX = 64, 80, 6
SETUP_TILE = 48


def setup_geometry(v):
    """(head height, row height) of the card drawn for v rows to finish."""
    return SETUP_HEAD, SETUP_ROW
SMALL_ROW = 86
AVATAR = 'FF5E5CE6'
MASTER = ('Accounts', 'Debrid services & more', BOOT % 'accounts_page')      # owner 2026-12-22: the card is called Accounts, not the profile name
MORE = [TOOLS_ROW]
COUNT = 'Window(Home).Property(KodiIOS.SetupCount)'


def setup_id(v, k):
    """Row k of the card drawn for v rows to finish (only the card for the current count is shown, as on the phone)."""
    return 9150 + 10 * (v - 1) + k


def shown(v):
    return 'String.IsEqual(%s,%d)' % (COUNT, v)


def right_rows(table=None):
    rows = {r[0]: r for r in supported(KODI + DEVICE, table)}
    return [rows[name] for name in RIGHT_ORDER if name in rows]


def left_items(v):
    """(id, top, height) of each focusable item of the left column while the card for v rows is shown (0: no card)."""
    y = TOP
    out = [(SEARCH_ID, y, SEARCH_H)]
    y += SEARCH_H + LEFT_GAP
    out.append((MASTER_ID, y, MASTER_H))
    y += MASTER_H + LEFT_GAP
    if v:
        head, row = setup_geometry(v)
        out += [(setup_id(v, k), y + head + (k - 1) * row, row) for k in range(1, v + 1)]
        y += head + v * row + LEFT_GAP
    out += [(TOOLS_ID, y, SMALL_ROW)]
    return out


def nearest(items, centre):
    return min(items, key=lambda item: abs(item[1] + item[2] / 2 - centre))[0]


def by_count(tag, pick):
    """One navigation tag per setup-card count, the no-card case last (Kodi takes the first that holds)."""
    out = ''.join('<%s condition="%s">%d</%s>' % (tag, shown(v), pick(v), tag) for v in range(SETUP_MAX, 0, -1))
    return out + '<%s>%d</%s>' % (tag, pick(0), tag)


def rim(ident, x, y, w, h, radius):
    focus = '<visible>Control.HasFocus(%d)</visible>' % ident
    return p.surface(x, y, w, h, 'round_s.png', 'FFFFFFFF', radius, focus) + p.surface(x + 3, y + 3, w - 6, h - 6, 'round_s.png', 'FF2C2C2E', radius - 3, focus)


def button(ident, x, y, w, h, action, nav):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s<onclick>%s</onclick></control>' % (ident, x, y, w, h, nav, sx.escape(action)))


def card_row(ident, y, w, h, spec, first, nav, tile=56, x0=32):
    """A row: coloured tile with a white glyph, the name with one grey line under it, a chevron (the board's right card)."""
    label, text, action, glyph, tint, _ = spec
    out = button(ident, 0, y, w, h, action, nav) + rim(ident, 0, y, w, h, CARD_R)
    if not first:
        out += p.image(0, y, w, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % ident)
    ty = y + (h - tile) // 2
    tx = x0 + tile + 26
    g = tile * 5 // 8                                     # the glyph fills the tile as on the board
    out += p.surface(x0, ty, tile, tile, 'tile84.png', tint, 21) + p.icon(x0 + (tile - g) // 2, ty + (tile - g) // 2, g, glyph, p.WHITE)
    out += p.label(tx, y + 8, w - tx - 80, 42, label, 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(tx, y + 46, w - tx - 80, 32, text, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    out += p.icon(w - 48, y + (h - 22) // 2, 22, 'chevron-right.png', p.GREY)
    return out


def group(x, y, w, h, inner, visible=''):
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s</control>' % (
        x, y, w, h, '<visible>%s</visible>' % visible if visible else '', inner)


def right_card(rows):
    ids = [RIGHT_ID + n for n in range(len(rows))]
    h = RIGHT_ROW * len(rows)
    inner = p.surface(0, 0, RIGHT_W, h, 'round_s.png', p.SURFACE, CARD_R)
    for i, spec in enumerate(rows):
        centre = TOP + i * RIGHT_ROW + RIGHT_ROW / 2
        nav = '<onup>%d</onup><ondown>%d</ondown>' % (ids[i - 1] if i else BACK, ids[i + 1] if i + 1 < len(ids) else ids[i])
        nav += by_count('onleft', lambda v, c=centre: nearest(left_items(v), c))
        inner += card_row(ids[i], i * RIGHT_ROW, RIGHT_W, RIGHT_ROW, spec, i == 0, nav)
    return group(RIGHT_X, TOP, RIGHT_W, h, inner), ids


def right_of(centre, ids):
    return ids[max(0, min(len(ids) - 1, int((centre - TOP) // RIGHT_ROW)))]


def left_column(ids):
    """Search, the master user, the setup card for the current count and the Profiles / Tools card, stacked in a grouplist so a hidden card takes no room.
    The grouplist rewrites the Up / Down of its direct children (Kodi CGUIControlGroupList::AddControl); every button sits inside a group, so it keeps its own."""
    def nav(ident, up, down):
        right = by_count('onright', lambda v: right_of(next(t + h / 2 for i, t, h in left_items(v) if i == ident) if any(i == ident for i, _, _ in left_items(v))
                                                   else TOP, ids))
        return '%s%s%s' % (up, down, right)

    def last_setup(v):
        return setup_id(v, v) if v else MASTER_ID

    out = ''
    w = LEFT_W
    # Search: a pill that opens the Settings search window.
    inner = button(SEARCH_ID, 0, 0, w, SEARCH_H, SEARCH, nav(SEARCH_ID, '<onup>%d</onup>' % BACK, '<ondown>%d</ondown>' % MASTER_ID))
    inner += p.surface(0, 0, w, SEARCH_H, 'round_s.png', p.SURFACE, SEARCH_H // 2) + rim(SEARCH_ID, 0, 0, w, SEARCH_H, SEARCH_H // 2)
    inner += p.icon(26, (SEARCH_H - 30) // 2, 30, 'magnifying-glass.png', p.GREY)
    inner += p.label(70, 0, w - 100, SEARCH_H, 'Search', 'wd_body', p.GREY, 'left', '<aligny>center</aligny>')
    out += group(0, 0, w, SEARCH_H, inner)
    # The master user: the Accounts page (Trakt, Drive, Elementum and the rest).
    name, text, action = MASTER
    down = by_count('ondown', lambda v: setup_id(v, 1) if v else TOOLS_ID)
    inner = button(MASTER_ID, 0, 0, w, MASTER_H, action, nav(MASTER_ID, '<onup>%d</onup>' % SEARCH_ID, down))
    inner += p.surface(0, 0, w, MASTER_H, 'round_s.png', p.SURFACE, CARD_R) + rim(MASTER_ID, 0, 0, w, MASTER_H, CARD_R)
    inner += p.surface(28, 26, 92, 92, 'pill_96.png', AVATAR, 46) + p.icon(28 + 20, 26 + 18, 52, 'user.png', 'FF3A2A8C')   # a circle (a pill as wide as it is tall)
    inner += p.label(144, 32, w - 220, 46, '[B]%s[/B]' % name, 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>')
    inner += p.label(144, 80, w - 220, 32, text, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    inner += p.icon(w - 48, (MASTER_H - 22) // 2, 22, 'chevron-right.png', p.GREY)
    out += group(0, 0, w, MASTER_H, inner)
    # What is left to set up: setup_items.py fills KodiIOS.Setup.* (the phone's own source); one card per count, none at 0.
    P = lambda field, k=None: '$INFO[Window(Home).Property(KodiIOS.Setup%s)]' % ('.%d.%s' % (k, field) if k else field)
    for v in range(1, SETUP_MAX + 1):
        head, row = setup_geometry(v)
        h = head + v * row
        inner = p.surface(0, 0, w, h, 'round_s.png', p.SURFACE, CARD_R)
        inner += p.label(28, 0, w - 200, head, '[B]%s[/B]' % P('Head'), 'wd_body', p.WHITE, 'left', '<aligny>center</aligny>')
        inner += p.label(w - 228, 0, 200, head, P('Left'), 'wd_body', p.GREY, 'right', '<aligny>center</aligny>')
        for k in range(1, v + 1):
            ident, y = setup_id(v, k), head + (k - 1) * row
            up = '<onup>%d</onup>' % (setup_id(v, k - 1) if k > 1 else MASTER_ID)
            down = '<ondown>%d</ondown>' % (setup_id(v, k + 1) if k < v else TOOLS_ID)
            inner += button(ident, 0, y, w, row, 'RunScript(service.kodi.ios.bootstrap,setup_open,%d)' % k, nav(ident, up, down)) + rim(ident, 0, y, w, row, CARD_R)
            inner += p.image(0, y, w, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % ident)
            icon = P('icon', k)
            brand = 'String.StartsWith(Window(Home).Property(KodiIOS.Setup.%d.icon),brand_)' % k
            path = 'String.StartsWith(Window(Home).Property(KodiIOS.Setup.%d.icon),special://)' % k
            t = SETUP_TILE
            ty, g = y + (row - t) // 2, t * 34 // 56
            inner += p.image(28, ty, t, t, p.MEDIA + icon, 'FFFFFFFF', '<visible>%s</visible>' % brand)
            inner += p.surface(28, ty, t, t, 'tile84.png', P('tint', k), t * 21 // 56, '<visible>!%s</visible>' % brand)
            inner += p.image(28 + (t - g) // 2, ty + (t - g) // 2, g, g, icon, p.WHITE, '<visible>%s</visible>' % path, '>keep')
            inner += p.image(28 + (t - g) // 2, ty + (t - g) // 2, g, g, p.ICONS + icon, p.WHITE, '<visible>!%s + !%s</visible>' % (brand, path), '>keep')
            inner += p.label(100, y + 6, w - 170, 40, P("name", k), 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
            inner += p.label(100, y + 44, w - 170, 30, P("sub", k), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
            inner += p.icon(w - 48, y + (row - 22) // 2, 22, 'chevron-right.png', p.GREY)
        out += group(0, 0, w, h, inner, shown(v))
    # Tools and help only (Drive, favourites, updates, how it works, add-ons, file manager, event log, diagnostics, AirPlay test, information); Profiles is on the right.
    h = SMALL_ROW * len(MORE)
    inner = p.surface(0, 0, w, h, 'round_s.png', p.SURFACE, CARD_R)
    up = by_count('onup', last_setup)
    inner += card_row(TOOLS_ID, 0, w, SMALL_ROW, MORE[0], False, nav(TOOLS_ID, up, '<ondown>%d</ondown>' % TOOLS_ID), 52, 28)
    out += group(0, 0, w, h, inner)
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>' % (LEFT_LIST, LEFT_X, TOP, LEFT_W, PAGE_BOTTOM - TOP, LEFT_GAP, out))


def xml(table=None):
    """Settings home, two columns (approved board settings-two-column.png)."""
    card, ids = right_card(right_rows(table))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + left_column(ids) + card
    body += p.nav_button(BACK, M - 10 + 18, 16, 'chevron-left.png', 'Action(Back)', '<ondown>%d</ondown><onright>%d</onright>' % (SEARCH_ID, ids[0]))
    body += p.label(M + 90, 26, 900, 90, 'Settings', 'wd_s_title', p.WHITE, 'left')
    return '<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (ids[0], body)


SEARCH_FILE = 'IOSSettingsSearch.xml'
SEARCH_FIELD, SEARCH_LIST, SEARCH_CARD = 9161, 9160, 8   # the shared settings_search.py drives these ids and the 'rows' (1..8) and 'empty' properties


def search_xml():
    """Owner 2026-12-20 ("the search for settings ... shows up a diffrent page when u look for a setting instead of the box used"): on the PC the search keeps the Settings
    page: the same title and back arrow, the field where the Search pill sits, and the matches in the right card where the categories were. Same ids as the shared
    page (settings_page.search_window), so settings_search.py works unchanged."""
    rows_h = len(right_rows()) * RIGHT_ROW
    field = ('<control type="edit" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
             '<font>wd_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><hitcolor>%s</hitcolor><hinttext>Search</hinttext><label></label>'
             '<align>left</align><aligny>center</aligny><textoffsetx>70</textoffsetx>'
             '<texturefocus border="30" colordiffuse="FF3A3A3C">%sround_s.png</texturefocus><texturenofocus border="30" colordiffuse="%s">%sround_s.png</texturenofocus>'
             '<onup>%d</onup><ondown>%d</ondown><onright>%d</onright></control>'
             % (SEARCH_FIELD, LEFT_X, TOP, LEFT_W, SEARCH_H, p.WHITE, p.WHITE, p.GREY, p.MEDIA, p.SURFACE, p.MEDIA, BACK, SEARCH_LIST, SEARCH_LIST))
    ring = (p.surface(LEFT_X - 3, TOP - 3, LEFT_W + 6, SEARCH_H + 6, 'round_s.png', 'FFFFFFFF', SEARCH_H // 2 + 3, '<visible>Control.HasFocus(%d)</visible>' % SEARCH_FIELD))
    glass = p.icon(LEFT_X + 26, TOP + (SEARCH_H - 24) // 2, 24, 'magnifying-glass.png', p.GREY)
    hint = p.textbox(LEFT_X + 8, TOP + SEARCH_H + 24, LEFT_W - 16, 120, 'Type to find any setting. Down or Right goes to the results; Enter opens one.', 'wd_caption', p.GREY)
    cards = ''.join(group(RIGHT_X, TOP, RIGHT_W, k * RIGHT_ROW, p.surface(0, 0, RIGHT_W, k * RIGHT_ROW, 'round_s.png', p.SURFACE, CARD_R),
                          'String.IsEqual(Window().Property(rows),%d)' % k) for k in range(1, SEARCH_CARD))
    cards += group(RIGHT_X, TOP, RIGHT_W, rows_h, p.surface(0, 0, RIGHT_W, rows_h, 'round_s.png', p.SURFACE, CARD_R), 'String.IsEqual(Window().Property(rows),%d)' % SEARCH_CARD)

    def item(focus):
        tag = 'focusedlayout' if focus else 'itemlayout'
        out = '<%s width="%d" height="%d">' % (tag, RIGHT_W, RIGHT_ROW)
        if focus:
            out += (p.surface(0, 0, RIGHT_W, RIGHT_ROW, 'round_s.png', 'FFFFFFFF', CARD_R, '<visible>Control.HasFocus(%d)</visible>' % SEARCH_LIST) +
                    p.surface(3, 3, RIGHT_W - 6, RIGHT_ROW - 6, 'round_s.png', 'FF2C2C2E', CARD_R - 3, '<visible>Control.HasFocus(%d)</visible>' % SEARCH_LIST))
        out += p.image(32, 0, RIGHT_W - 32, 1, p.MEDIA + 'white.png', '24EBEBF5', '<visible>!String.IsEqual(ListItem.Property(first),1)</visible>')
        out += p.label(32, 8, RIGHT_W - 130, 42, '$INFO[ListItem.Label]', 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
        out += p.label(32, 46, RIGHT_W - 130, 32, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
        out += p.icon(RIGHT_W - 48, (RIGHT_ROW - 22) // 2, 22, 'chevron-right.png', p.GREY)
        return out + '</%s>' % tag
    results = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
               '<onup>%d</onup><onleft>%d</onleft><scrolltime tween="cubic" easing="out">160</scrolltime>%s%s</control>'
               % (SEARCH_LIST, RIGHT_X, TOP, RIGHT_W, rows_h, SEARCH_FIELD, SEARCH_FIELD, item(False), item(True)))
    empty = group(RIGHT_X, TOP, RIGHT_W, 300, p.surface(0, 0, RIGHT_W, 220, 'round_s.png', p.SURFACE, CARD_R) +
                  p.label(0, 50, RIGHT_W, 60, '[B]No settings match[/B]', 'wd_body', p.WHITE, 'center') +
                  p.label(0, 120, RIGHT_W, 40, 'Try a shorter word or check the spelling.', 'wd_caption', p.GREY, 'center'), '!String.IsEmpty(Window().Property(empty))')
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + cards + results + empty + ring + field + glass + hint
    body += p.nav_button(BACK, M - 10 + 18, 16, 'chevron-left.png', 'Action(Back)', '<ondown>%d</ondown><onright>%d</onright>' % (SEARCH_FIELD, SEARCH_LIST))
    body += p.label(M + 90, 26, 900, 90, 'Settings', 'wd_s_title', p.WHITE, 'left')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s</controls></window>' % (SEARCH_FIELD, body))


def tools_xml(table=None):
    """Tools and help: the rows that used to fill the second half of Settings."""
    return page('Tools and help', [('', supported(TOOLS, table), False)], 9200, window=' type="window" id="%d"' % TOOLS_WINDOW)


def install(skin):
    landscape = Path(skin) / '1080i'
    original = landscape / WINDOW_FILE
    backup = Path(skin) / BACKUP
    if original.exists() and not backup.exists():
        backup.write_bytes(original.read_bytes())
    original.write_text(xml(), encoding='utf-8')
    (landscape / TOOLS_FILE).write_text(tools_xml(), encoding='utf-8')
    (landscape / SEARCH_FILE).write_text(search_xml(), encoding='utf-8')
    return [WINDOW_FILE, TOOLS_FILE, SEARCH_FILE]

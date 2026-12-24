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
sys.path.insert(0, str(HERE))
import portrait as p
import capabilities
import reimagined_settings as rs
import setpage as sp
import addonparts as ap

W, H = 1920, 1080
M = 72
GAP = 24
ROW_W = W - 2 * M                      # 1776: margin to margin
ROW_H, ROW_GAP = 60, 10                # 60: with Customisation and Streaming the home had 13 rows and 68 ran past the bottom of the 1080 screen (1166)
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
    ('Profiles', 'Coming soon', 'RunScript(service.kodi.windows.bootstrap,setpage,profiles)', 'user.png', BLUE, ''),
    ('Skin', 'Menus, looks and details', 'RunScript(service.kodi.windows.bootstrap,setpage,skin)', 'paintbrush.png', PURPLE, ''),
    ('Customisation', 'Tabs, controls, badges, views', 'RunScript(service.kodi.windows.bootstrap,custom,custom)', 'sliders.png', BLUE, ''),
    ('Interface', 'Language, regional, screensaver', 'RunScript(service.kodi.windows.bootstrap,setpage,interface)', 'palette.png', BLUE, ''),
    ('Player', 'Playback, subtitles', 'RunScript(service.kodi.windows.bootstrap,setpage,player)', 'circle-play.png', GREEN, ''),
    ('Media', 'Library and metadata', 'RunScript(service.kodi.windows.bootstrap,setpage,media)', 'film.png', ORANGE, ''),
]
DEVICE = [
    ('System', 'Display, audio, internet', 'RunScript(service.kodi.windows.bootstrap,setpage,system)', 'gear.png', SILVER, ''),
    ('Services', 'Play on TV, sharing, remote control', 'RunScript(service.kodi.windows.bootstrap,setpage,services)', 'sitemap.png', TEAL, ''),
    ('Add-ons', 'Install, update, manage', 'RunScript(service.kodi.windows.bootstrap,addons)', 'puzzle-piece.png', ORANGE, ''),   # the Add-ons home (Version 1.2 board 1)
    ('Live TV', 'Channels, playlists, local', 'RunScript(service.kodi.windows.bootstrap,setpage,livetv)', 'tower-broadcast.png', BLUE, ''),   # Version 1.2 Set 2 board 3
    ('Games', 'Coming soon', 'RunScript(service.kodi.windows.bootstrap,setpage,games)', 'gamepad.png', PURPLE, ''),   # Version 1.2 Set 2 board 5
]
TOOLS_WINDOW = 1130                    # the Reimagined settings window (it was Tools and help; the id and file are kept so an update replaces it in place)
TOOLS_FILE = 'Custom_1130_Tools.xml'
REIMAGINED_ROW = (rs.TITLE, '$INFO[Window(Home).Property(KodiIOS.Rv.card)]', BOOT % 'reimagined_values,open', 'wand-magic-sparkles.png', PURPLE, '')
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


BADGE_TINT, BADGE_INK = '2B0A84FF', 'FF64B5FF'     # the NEW pill: #0A84FF at 20%, light-blue text (board)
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
LEFT_X, LEFT_W = M, 720                # 720: the Debrid services line (AllDebrid, TorBox, Real-Debrid, Premiumize) must fit whole (owner, 2026-12-22)
RIGHT_X, RIGHT_W = 832, 1016
TOP = 124
PAGE_BOTTOM = 1040
RIGHT_ROW = 80                         # eleven rows (1.2 adds Live TV and Games): 158 + 880 = 1038, inside PAGE_BOTTOM; the grey line ends at 78
RIGHT_ORDER = rs.KODI_PAGES + ('Live TV', 'Games')   # Version 1.2 Set 2 boards 3 and 5 (eleven rows of 80: 158 + 880 = 1038)
# Kodi's own pages only (board reimagined-settings-mockups, Option A); ours are on the Reimagined settings page
RIGHT_TOP = TOP + 34                   # under the KODI heading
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
MORE = [REIMAGINED_ROW]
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


LINE_IN = 28                           # the thin grey line stops short of the card's edge on both sides (owner, beta 2: they touched the edges)


def line(y, w, ident=0):
    """The hairline above a row, the settings pages' own (setpage.hairline); hidden while the row below it has the ring."""
    return p.image(LINE_IN, y, w - 2 * LINE_IN, sp.HAIR, p.MEDIA + 'white.png', sp.SEP_W, '<visible>!Control.HasFocus(%d)</visible>' % ident if ident else '')


def place(i, n):
    """A row's place in its card: which of its corners are the card's round ones (setpage.EDGE_PNG)."""
    return 'only' if n == 1 else 'first' if i == 0 else 'last' if i == n - 1 else 'mid'


def blue_ring(ident, y, w, h, pos):
    """The Version 1.2 focus ring (board 12 .item.focus): blue, inside the row, round only where the card is."""
    focus, png = '<visible>Control.HasFocus(%d)</visible>' % ident, sp.EDGE_PNG[pos]
    return (p.surface(0, y, w, h, 'sp_%s.png' % png, sp.BLUE, sp.CARD_R, focus) +
            p.surface(sp.RING, y + sp.RING, w - 2 * sp.RING, h - 2 * sp.RING, 'spi_%s.png' % png, sp.FOCUS_FILL, sp.CARD_R - sp.RING, focus))


def card_row(ident, y, w, h, spec, first, nav, tile=56, x0=32, badge=''):
    """A row: coloured tile with a white glyph, the name with one grey line under it, a chevron (the board's right card)."""
    label, text, action, glyph, tint, _ = spec
    out = button(ident, 0, y, w, h, action, nav) + rim(ident, 0, y, w, h, CARD_R)
    if not first:
        out += line(y, w, ident)
    ty = y + (h - tile) // 2
    tx = x0 + tile + 26
    g = tile * 5 // 8                                     # the glyph fills the tile as on the board
    out += p.surface(x0, ty, tile, tile, 'tile84.png', tint, 21) + p.icon(x0 + (tile - g) // 2, ty + (tile - g) // 2, g, glyph, p.WHITE)
    if badge:      # Version 1.1 board: the title, then a small tinted pill 12 units after it (the title is fixed text, so a fixed spot)
        bx = tx + 332
        out += (p.label(tx, y + 8, 332, 42, label, 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
                + p.surface(bx, y + 14, 66, 28, 'badge6.png', BADGE_TINT, 6)
                + p.label(bx, y + 14, 66, 28, '[B]%s[/B]' % badge, 'wd_caption', BADGE_INK, 'center', '<aligny>center</aligny><scroll>false</scroll>'))
    else:
        out += p.label(tx, y + 8, w - tx - 80, 42, label, 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(tx, y + 46, w - tx - 36, 32, text, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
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
        centre = RIGHT_TOP + i * RIGHT_ROW + RIGHT_ROW / 2
        nav = '<onup>%d</onup><ondown>%d</ondown>' % (ids[i - 1] if i else BACK, ids[i + 1] if i + 1 < len(ids) else ids[i])
        nav += by_count('onleft', lambda v, c=centre: nearest(left_items(v), c))
        inner += card_row(ids[i], i * RIGHT_ROW, RIGHT_W, RIGHT_ROW, spec, i == 0, nav)
    return group(RIGHT_X, RIGHT_TOP, RIGHT_W, h, inner), ids


def right_of(centre, ids):
    return ids[max(0, min(len(ids) - 1, int((centre - RIGHT_TOP) // RIGHT_ROW)))]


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
            inner += line(y, w, ident)
            icon = P('icon', k)
            brand = 'String.StartsWith(Window(Home).Property(KodiIOS.Setup.%d.icon),brand_)' % k
            path = 'String.StartsWith(Window(Home).Property(KodiIOS.Setup.%d.icon),special://)' % k
            t = SETUP_TILE
            ty, g = y + (row - t) // 2, t * 34 // 56
            inner += p.image(28, ty, t, t, p.MEDIA + icon, 'FFFFFFFF', '<visible>%s</visible>' % brand)
            inner += p.surface(28, ty, t, t, 'tile84.png', P('tint', k), t * 21 // 56, '<visible>!%s</visible>' % brand)
            inner += p.image(28 + (t - g) // 2, ty + (t - g) // 2, g, g, icon, p.WHITE, '<visible>%s</visible>' % path, '>keep')
            inner += p.image(28 + (t - g) // 2, ty + (t - g) // 2, g, g, p.ICONS + icon, p.WHITE, '<visible>!%s + !%s</visible>' % (brand, path), '>keep')
            inner += p.label(100, y + 6, w - 130, 40, P("name", k), 'wd_action', p.WHITE, 'left', '<scroll>false</scroll>')
            inner += p.label(100, y + 44, w - 120, 30, P("sub", k), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
            inner += p.icon(w - 48, y + (row - 22) // 2, 22, 'chevron-right.png', p.GREY)
        out += group(0, 0, w, h, inner, shown(v))
    # The Reimagined settings card only (it replaced Tools and help); Kodi's own pages are on the right.
    h = SMALL_ROW * len(MORE)
    inner = p.surface(0, 0, w, h, 'round_s.png', p.SURFACE, CARD_R)
    up = by_count('onup', last_setup)
    inner += card_row(TOOLS_ID, 0, w, SMALL_ROW, MORE[0], True, nav(TOOLS_ID, up, '<ondown>%d</ondown>' % TOOLS_ID), 52, 28, badge='NEW')
    out += group(0, 0, w, h, inner)
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<itemgap>%d</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>' % (LEFT_LIST, LEFT_X, TOP, LEFT_W, PAGE_BOTTOM - TOP, LEFT_GAP, out))


def xml(table=None):
    """Settings home, two columns (approved board settings-two-column.png)."""
    card, ids = right_card(right_rows(table))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + left_column(ids) + card
    body += p.nav_button(BACK, M - 10 + 18, 16, 'chevron-left.png', 'SetFocus(%d)' % ids[0], '<onclick>Action(Back)</onclick><ondown>%d</ondown><onright>%d</onright>' % (SEARCH_ID, ids[0]))
    body += p.label(M + 90, 26, 900, 90, 'Settings', 'wd_s_title', p.WHITE, 'left')
    body += p.label(RIGHT_X + 24, TOP + 2, 400, 30, 'KODI', 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
    return '<?xml version="1.0" encoding="UTF-8"?>\n<window><onload>RunScript(service.kodi.ios.bootstrap,reimagined_values)</onload><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (ids[0], body)      # false: Back from a page lands on the row it was opened from, not on the first (Sir's copy, 2026-12-23)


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
        out += p.image(LINE_IN, 0, RIGHT_W - 2 * LINE_IN, sp.HAIR, p.MEDIA + 'white.png', sp.SEP_W, '<visible>!String.IsEqual(ListItem.Property(first),1)</visible>')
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


REIMAGINED_FIRST = 9700
RROW = 90                              # board 12 draws 134; groups of five and four rows (App with Pre-integrated add-ons, Help) and their headings fit one 1080 page at 90
TAG = 'tag_new.png'
NEW = ('preintegrated',)               # the rows with a NEW tag
RTILE, RTEXT = 68, 120                 # the board's tile (34 px x 2) and where the words start
COL_W = (ROW_W - GAP) // 2
BOARD_TINT = {'debrid': BLUE, 'drive': GREEN}     # 1.2 board 12's tiles on the PC; the phone keeps rs.ITEMS' tints


def reimagined_rows(table=None):
    """[(heading, [(key, spec, value label)])] of the Reimagined settings page on Windows (capability table applied, AirPlay test never listed)."""
    table = table or capabilities.table()
    supported_cap = lambda cap: table.get(cap, {}).get('status') != 'unsupported'
    out = []
    for heading, keys in rs.rows('win', supported_cap):
        items = []
        for key in keys:
            label, text, glyph, tint, _, _ = rs.ITEMS[key]
            label = rs.label(key, 'win')          # 1.2 board 12: 'Import favourites list'
            if key == 'where':
                text = 'This PC, Google Drive or Premiumize'
            value = '%d add-ons' % len(ap.bootstrap('addons_data').INTEGRATED) if key == 'preintegrated' else rs.VALUE_LABEL.get(key, '')
            items.append((key, (label, text, rs.WINDOWS_ACTION[key], glyph, BOARD_TINT.get(key, tint), 'NEW' if key in NEW else ''), value))
        out.append((heading, items))
    return out


def value_row(ident, y, w, spec, value, pos, nav):
    """A row of the Reimagined page: tile, name with its grey line under it, the live value (when there is one) and a chevron."""
    label, text, action, glyph, tint, tag = spec
    tile, glyph_size = RTILE, 40
    out = button(ident, 0, y, w, RROW, action, nav)
    out += blue_ring(ident, y, w, RROW, pos)
    if pos in ('mid', 'last'):
        out += line(y, w, ident)
    out += (p.surface(28, y + (RROW - tile) // 2, tile, tile, 'tile84.png', tint, 21) +
            p.icon(28 + (tile - glyph_size) // 2, y + (RROW - glyph_size) // 2, glyph_size, glyph, p.WHITE))
    room = w - RTEXT - 64 - (262 if value else 0)
    if tag:                                  # the name as wide as its words, the tag right after it (board addon-windows-06 screen 1 .new)
        out += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>44</height><orientation>horizontal</orientation><itemgap>12</itemgap><usecontrolcoords>true</usecontrolcoords>'
                '<control type="label"><width max="%d">auto</width><height>44</height><font>wd_v12_row</font><textcolor>%s</textcolor><aligny>center</aligny><label>[B]%s[/B]</label></control>'
                '<control type="group"><top>6</top><width>64</width><height>32</height>%s%s</control></control>'
                % (RTEXT, y + 5, room, room - 80, p.WHITE, label, p.surface(0, 0, 64, 32, TAG, '330A84FF', 10),
                   p.label(0, 0, 64, 32, '[B]%s[/B]' % tag, 'wd_caption', 'FF64B5FF', 'center', '<aligny>center</aligny><scroll>false</scroll>')))
    else:
        out += p.label(RTEXT, y + 5, room, 44, '[B]%s[/B]' % label, 'wd_v12_row', p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(RTEXT, y + 48, room, 36, text, 'wd_v12_small', p.GREY, 'left', '<scroll>false</scroll>')
    if value:
        out += p.label(w - 64 - 252, y, 252, RROW, value, 'wd_v12_small', p.GREY, 'right', '<aligny>center</aligny><scroll>false</scroll>')
    return out + p.icon(w - 52, y + (RROW - 22) // 2, 22, 'chevron-right.png', p.GREY)


def reimagined_xml(table=None):
    """Reimagined settings (board reimagined-settings-mockups.html, Option A): Watching, Library & storage, App and Help. Four groups of four rows do not fit one 1080 column without
    scrolling, so the page has two: Watching and Library & storage on the left, App and Help on the right."""
    groups = reimagined_rows(table)
    halves = (groups[:2], groups[2:])
    ids = {}
    n = REIMAGINED_FIRST
    for half in halves:
        for _, items in half:
            for key, _, _ in items:
                ids[key] = n
                n += 1
    columns = [[ids[key] for _, items in half for key, _, _ in items] for half in halves]
    first = columns[0][0] if columns[0] else columns[1][0]
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    for c, half in enumerate(halves):
        x = M + c * (COL_W + GAP)
        y, index = LIST_Y, 0
        for heading, items in half:
            body += p.label(x + 8, y + 2, 600, 34, '[B]%s[/B]' % heading.upper(), 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
            y += 40
            inner = p.surface(0, 0, COL_W, RROW * len(items), 'sp_both.png', p.SURFACE, sp.CARD_R)
            for i, (key, spec, value) in enumerate(items):
                col = columns[c]
                up = col[index - 1] if index else BACK
                down = col[index + 1] if index + 1 < len(col) else col[index]
                side = columns[1 - c]
                sideways = side[min(index, len(side) - 1)] if side else col[index]
                nav = '<onup>%d</onup><ondown>%d</ondown><on%s>%d</on%s>' % (up, down, 'right' if c == 0 else 'left', sideways, 'right' if c == 0 else 'left')
                inner += value_row(ids[key], i * RROW, COL_W, spec, value, place(i, len(items)), nav)
                index += 1
            body += group(x, y, COL_W, RROW * len(items), inner)
            y += RROW * len(items) + GROUP_GAP
    body += sp.back_button(first, columns[1][0] if columns[1] else first, '<onclick>SetFocus(%d)</onclick><onclick>Action(Back)</onclick>' % first)
    body += p.label(sp.TITLE_X, 26, 1500, 81, '[B]%s[/B]' % rs.TITLE, 'wd_v12_head', p.WHITE, 'left', '<scroll>false</scroll>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window type="window" id="%d"><onload>RunScript(service.kodi.ios.bootstrap,reimagined_values)</onload>'
            '<defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>' % (TOOLS_WINDOW, first, body))


tools_xml = reimagined_xml                # the old name (the file is still Custom_1130_Tools.xml)


def install(skin):
    landscape = Path(skin) / '1080i'
    original = landscape / WINDOW_FILE
    backup = Path(skin) / BACKUP
    if original.exists() and not backup.exists():
        backup.write_bytes(original.read_bytes())
    original.write_text(xml(), encoding='utf-8')
    media = Path(skin) / 'extras/portrait'
    media.mkdir(parents=True, exist_ok=True)
    if not (media / TAG).is_file():
        (media / TAG).write_bytes(p.rounded(32, 32, 10))
    (landscape / TOOLS_FILE).write_text(reimagined_xml(), encoding='utf-8')
    (landscape / SEARCH_FILE).write_text(search_xml(), encoding='utf-8')
    return [WINDOW_FILE, TOOLS_FILE, SEARCH_FILE]

"""Windows-only first-open pages (Welcome, "Set up Kodi", the Debrid picker and "You're all set"), drawn to fit a 1080-high desktop window.

Owner-approved board docs/design/first-run-signin-mockups.html (2026-12-22). The phone's pages (onboarding_page.py) are a tall column on a 2090-high canvas; here "Set up Kodi" is
two panes across the whole window: the mark, title, "x of 4 done" bar and the white button on the left, the steps in grouped cards on the right (STREAMING, LIBRARY & DOWNLOADS,
WATCH HISTORY, MORE). Ids and window properties are the shared page's (firstrun.py): step n is button 9100 + n, the white button 9200, the small link 9201; done.N, sub.N, name.N,
act.N, primary, later, progress and count. The right card is 1110 wide so the Debrid services line ("AllDebrid, TorBox, Real-Debrid, Premiumize") fits whole.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import status_ui as u
import firstrun
import onboarding_page as shared
from reimagined_wordsui import X

NAME = firstrun.SETUP
FILES = (firstrun.SETUP, firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET, firstrun.WATCH)
KEYS = firstrun.keys(True)                     # alldebrid, drive, download, trakt, home, subtitles, notify
HOME = KEYS.index('home')
DOWNLOAD = KEYS.index('download')
MARGIN = 90
LEFT_W = 560                                   # the title, note, bar and buttons
CARD_L, CARD_W, ROW_H, TILE = 720, 1110, 92, 64
HEAD_H, GROUP_GAP, TOP = 36, 22, 60
BUTTON_H, LATER_H = 96, 64
SUB_W = 636                                    # the grey line of a step: 22-unit text, 42 letters of "AllDebrid, TorBox, Real-Debrid, Premiumize" fit with room to spare
ACTION_W = 300


def _ring(ident, x, y, w, h, radius=24, inner='FF1C1C1E', rim='FFFFFFFF'):
    """The d-pad focus of a row or link: a white outline with the card colour inside, drawn only while control `ident` has focus (it sits under the row's own words)."""
    focus = '<visible>Control.HasFocus(%d)</visible>' % ident
    return p.surface(x + 2, y + 2, w - 4, h - 4, 'round_s.png', rim, 26, focus) + p.surface(x + 5, y + 5, w - 10, h - 10, 'round_s.png', inner, 26, focus)


def _halo(ident, x, y, w, h):
    """The d-pad focus of a white pill button: a ring of blue behind it, a little larger than the pill."""
    return p.image(x - 8, y - 8, w + 16, h + 16, p.MEDIA + 'pill_96.png', 'FF0A84FF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=48)


def _tile(key, tx, ty):
    if key == 'home':   # blue house, a green tick once the home network is saved
        n = HOME
        wait, done = '!String.IsEqual(Window.Property(done.%d),true)' % n, 'String.IsEqual(Window.Property(done.%d),true)' % n
        return (p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF0A84FF', 20, '<visible>%s</visible>' % wait) + p.icon(tx + 16, ty + 16, 32, p.ICONS + 'house.png', p.WHITE, '<visible>%s</visible>' % wait)
                + p.surface(tx, ty, TILE, TILE, 'tile84.png', 'FF30D158', 20, '<visible>%s</visible>' % done) + p.icon(tx + 16, ty + 16, 32, p.ICONS + 'check.png', p.WHITE, '<visible>%s</visible>' % done))
    return shared.tile(p, key, tx, ty, TILE, 20)


def _pane(body, title, text):
    body += p.image(MARGIN, 150, 110, 109, p.MEDIA + 'kodi_k.png')
    body += p.label(MARGIN, 290, LEFT_W, 90, title, 'wd_title')
    body += p.textbox(MARGIN, 385, LEFT_W, 110, text, 'wd_body', p.GREY)
    return body


def page():
    back = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body = ''
    body = _pane(body, X('Set up Kodi'), X('Sign in to what you use. Everything here can be changed later in Settings \u203a Accounts.'))
    body += p.label(MARGIN, 510, LEFT_W, 40, '[B]$INFO[Window.Property(progress)][/B]', 'wd_body')
    body += shared.bar(p, MARGIN, 560, LEFT_W, len(firstrun.COUNTED_WINDOWS))
    body += _halo(9200, MARGIN, 620, LEFT_W, BUTTON_H)
    body += p.pill_button(9200, MARGIN, 620, LEFT_W, BUTTON_H, '$INFO[Window.Property(primary)]', [], 'primary')
    body += _ring(9201, MARGIN, 736, LEFT_W, LATER_H, 20, 'FF2C2C2E')
    body += p.label(MARGIN, 736, LEFT_W, LATER_H, '$INFO[Window.Property(later)]', 'wd_body', p.GREY, 'center')
    body += u.tap(p, 9201, MARGIN, 736, LEFT_W, LATER_H)
    body += p.textbox(MARGIN, 830, LEFT_W, 80, X('No debrid service? A P2P VPN works too; sources start a little slower. Windows may ask to let Kodi use the network. Choose Allow.'), 'wd_caption', p.GREY)
    y = TOP
    for title, group in firstrun.WINDOWS_GROUPS:
        body += p.label(CARD_L + 24, y, 700, HEAD_H, X(title), 'wd_caption', p.GREY, 'left', '<aligny>center</aligny>')
        y += HEAD_H + 4
        body += u.card(p, CARD_L, y, CARD_W, ROW_H * len(group))
        for i, key in enumerate(group):
            n = KEYS.index(key)
            name, sub, action = firstrun.row_text(key, True)
            top = y + i * ROW_H
            if i:
                body += p.image(CARD_L + 40, top, CARD_W - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
            body += _ring(9100 + n, CARD_L + 4, top + 2, CARD_W - 8, ROW_H - 4)
            tx, ty = CARD_L + 28, top + (ROW_H - TILE) // 2
            body += _tile(key, tx, ty)
            text_x, action_x = tx + TILE + 26, CARD_L + CARD_W - 40 - ACTION_W
            body += p.label(text_x, top + 10, 520, 40, '[B]' + X(name) + '[/B]', 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>')
            not_done = '!String.IsEqual(Window.Property(done.%d),true)' % n
            body += p.label(text_x, top + 52, SUB_W, 30, X(sub), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>!String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            if key == 'alldebrid':      # AllDebrid can be signed in with no subscription (setup_items.SUBSCRIBE)
                body += p.label(text_x, top + 52, SUB_W, 30, X('Signed in, but needs a subscription'), 'wd_caption', p.GREY, 'left',
                                '<scroll>false</scroll><visible>String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            if key == 'download':   # always a place picked for the person: the row says which, never a tick
                body += p.label(action_x, top + (ROW_H - 44) // 2, ACTION_W, 44, '[B]$INFO[Window.Property(act.%d)][/B]' % n, 'wd_button', p.ACCENT, 'right', '<scroll>false</scroll>')
            else:
                for kind, text, color, visible in (('action', '[B]%s[/B]' % X(action), p.ACCENT, '%s + !String.IsEqual(Window.Property(sub.%d),true)' % (not_done, n)),
                                                   ('subscribe', '[B]%s[/B]' % X('Subscribe \u203a'), p.ACCENT, 'String.IsEqual(Window.Property(sub.%d),true)' % n),
                                                   ('done', '[B]\u2713  $INFO[Window.Property(name.%d)][/B]' % n, p.GREEN, 'String.IsEqual(Window.Property(done.%d),true)' % n)):
                    if kind == 'subscribe' and key != 'alldebrid':continue
                    body += p.label(action_x, top + (ROW_H - 44) // 2, ACTION_W, 44, text, 'wd_button', color, 'right', '<scroll>false</scroll><visible>%s</visible>' % visible)
            body += u.tap(p, 9100 + n, CARD_L, top, CARD_W, ROW_H)
        y += ROW_H * len(group) + GROUP_GAP
    body = back + '<control type="group"><top>110</top>' + body + '</control>'      # centred in the window like the sheets (owner 2026-12-22)
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Set up Kodi, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9100</defaultcontrol><controls>' + body + '</controls></window>')


def welcome():
    dy = 127          # the block runs 230 to 756 of a 1080 canvas; the window is taller, so it sits centred on 620 like the sheets (owner 2026-12-22)
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body += p.image((1920 - 130) // 2, 230 + dy, 130, 129, p.MEDIA + 'kodi_k.png')
    body += p.label(360, 390 + dy, 1200, 90, '[B]$INFO[Window.Property(welcome.title)][/B]', 'wd_title', p.WHITE, 'center')
    body += p.label(510, 500 + dy, 900, 110, '$INFO[Window.Property(welcome.text)]', 'wd_body', p.GREY, 'center',
                    '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    body += _halo(9200, (1920 - 460) // 2, 660 + dy, 460, BUTTON_H)
    body += p.pill_button(9200, (1920 - 460) // 2, 660 + dy, 460, BUTTON_H, '$INFO[Window.Property(welcome.start)]', [], 'primary')
    if firstrun.RESTORE_ACTION:
        body += p.label(660, 780 + dy, 600, LATER_H, '$INFO[Window.Property(welcome.restore)]', 'wd_body', p.ACCENT, 'center') + u.tap(p, 9201, 660, 780 + dy, 600, LATER_H)
    # the one quiet language row at the foot (Version 1.3); its words ("Language: English") are set by onboarding.py
    body += _ring(LANGUAGE_ROW, (1920 - 480) // 2, 990, 480, LATER_H, 20, 'FF2C2C2E', 'FF0A84FF')
    body += p.label((1920 - 480) // 2, 990, 480, LATER_H, '$INFO[Window.Property(language)]', 'wd_body', p.GREY, 'center')
    body += u.tap(p, LANGUAGE_ROW, (1920 - 480) // 2, 990, 480, LATER_H)
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Welcome, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9200</defaultcontrol><controls>' + body + '</controls></window>')


SHEET_W, SHEET_PAD, PICK_ROW, PICK_TILE = 1080, 60, 102, 60           # board screen 3 (first-run-signin-mockups.html) is 640 wide, so every board pixel is 3 units here
SHEET_L = (1920 - SHEET_W) // 2
def _back(x, y, size=72):
    """A small Back button: a white chevron that turns blue, on a soft blue disc, while it has focus (d-pad or mouse)."""
    focus, rest = '<visible>Control.HasFocus(9001)</visible>', '<visible>!Control.HasFocus(9001)</visible>'
    return (p.surface(x, y, size, size, 'avatar_s.png', '330A84FF', 0, focus) + p.icon(x + (size - 40) // 2, y + (size - 40) // 2, 40, 'chevron-left.png', 'FF0A84FF', focus) +
            p.icon(x + (size - 40) // 2, y + (size - 40) // 2, 40, 'chevron-left.png', p.WHITE, rest) +
            '<control type="button" id="9001"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /></control>' % (x, y, size, size))


TITLE_H, SUB_H, CAP_H = 56, 40, 96
CENTRE = 620                      # the window is taller than the 1080 skin canvas, so the sheets sit centred on 620 (owner 2026-12-22: "a touch lower")
HEAD = SHEET_PAD - 12 + TITLE_H + SUB_H + 30
SHEET_H = HEAD + PICK_ROW * 4 + 36 + CAP_H + SHEET_PAD - 12
SHEET_T = CENTRE - SHEET_H // 2
CARD_T = SHEET_T + HEAD


def picker():
    """A centred sheet over the dimmed Set up Kodi page: the title and the grey line centred, the four services as rows with their real logos, a blue ring on the focused row,
    and No service as a grey capsule under the list (board screen 3, PICKER)."""
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '9E000000')              # the page behind steps back (the board's 62% black)
    body += p.surface(SHEET_L, SHEET_T, SHEET_W, SHEET_H, 'round_s.png', p.SURFACE, 48)
    inner_l, inner_w = SHEET_L + SHEET_PAD, SHEET_W - 2 * SHEET_PAD
    body += _back(SHEET_L + 20, SHEET_T + 20)           # a small Back button at the sheet's top left (owner 2026-12-22)
    body += p.label(inner_l, SHEET_T + SHEET_PAD - 12, inner_w, TITLE_H, '[B]%s[/B]' % X('Pick your debrid service'), 'wd_heading', p.WHITE, 'center', '<aligny>center</aligny>')
    body += p.label(inner_l, SHEET_T + SHEET_PAD - 12 + TITLE_H, inner_w, SUB_H, X('One streams and downloads at a time. You can add others later.'), 'wd_caption', p.GREY, 'center', '<aligny>center</aligny>')
    body += u.card(p, inner_l, CARD_T, inner_w, PICK_ROW * 4, p.SURFACE2)
    for n, (key, name, pc_line, _phone, _action) in enumerate(firstrun.PICK_SERVICES):
        y = CARD_T + n * PICK_ROW
        focus = '<visible>Control.HasFocus(%d)</visible>' % (shared.PICK_BASE + n)
        body += p.surface(inner_l + 3, y + 3, inner_w - 6, PICK_ROW - 6, 'round_s.png', 'FF0A84FF', 26, focus) + p.surface(inner_l + 6, y + 6, inner_w - 12, PICK_ROW - 12, 'round_s.png', 'FF3A3A3C', 26, focus)
        if n:
            body += p.image(inner_l + 28, y, inner_w - 56, 2, p.MEDIA + 'white.png', '1FEBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % (shared.PICK_BASE + n))
        body += shared.service_tile(p, key, inner_l + 24, y + (PICK_ROW - PICK_TILE) // 2, PICK_TILE, 16)
        text_x = inner_l + 24 + PICK_TILE + 24
        body += p.label(text_x, y + 14, 520, 40, '[B]%s[/B]' % name, 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
        body += p.label(text_x, y + 56, 520, 32, X(pc_line), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
        for color, visible in ((p.ACCENT, '!String.IsEqual(Window.Property(pick.%d.done),true)' % n), (p.GREEN, 'String.IsEqual(Window.Property(pick.%d.done),true)' % n)):
            body += p.label(inner_l + inner_w - 28 - 260, y + (PICK_ROW - 44) // 2, 260, 44, '[B]$INFO[Window.Property(pick.%d.action)][/B]' % n, 'wd_button', color, 'right',
                            '<scroll>false</scroll><visible>%s</visible>' % visible)
        body += u.tap(p, shared.PICK_BASE + n, inner_l, y, inner_w, PICK_ROW)
    cap_w, cap_h = 660, 96
    cap_x, cap_y = (1920 - cap_w) // 2, CARD_T + PICK_ROW * 4 + 36
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>wd_button</font><textcolor>FFFFFFFF</textcolor>'
             '<focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll>'
             '<texturefocus border="48" colordiffuse="FF0A84FF">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="FF3A3A3C">%spill_96.png</texturenofocus></control>'
             % (shared.PICK_NONE, cap_x, cap_y, cap_w, cap_h, X(firstrun.NO_SERVICE), p.MEDIA, p.MEDIA))
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run Debrid picker, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>' % shared.PICK_BASE + body + '</controls></window>')


LANGUAGE_ROW = 9202                           # the Welcome page's language row
WATCH_BASE, WATCH_DONE = 9741, 9749           # Watch history rows 9741 + n, Done


def watch_history():
    """The Watch history sheet, drawn like the debrid picker (centred sheet over the dimmed Set up Kodi page, a small Back button at its top left, a blue ring on the focused row, a grey capsule under the list).
    Properties: wh.n.sub (grey line), wh.n.action (Sign in / Open), wh.n.done ('true' when signed in)."""
    rows = (('Trakt', 'brand_trakt.png', None), ('Simkl', 'brand_simkl.png', None))
    head = SHEET_PAD - 12 + TITLE_H + 2 * SUB_H + 30
    sheet_h = head + PICK_ROW * 2 + 36 + CAP_H + SHEET_PAD - 12
    SHEET_T = CENTRE - sheet_h // 2
    card_t = SHEET_T + head
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '9E000000')
    body += p.surface(SHEET_L, SHEET_T, SHEET_W, sheet_h, 'round_s.png', p.SURFACE, 48)
    inner_l, inner_w = SHEET_L + SHEET_PAD, SHEET_W - 2 * SHEET_PAD
    body += _back(SHEET_L + 20, SHEET_T + 20)
    body += p.label(inner_l, SHEET_T + SHEET_PAD - 12, inner_w, TITLE_H, '[B]%s[/B]' % X('Watch history'), 'wd_heading', p.WHITE, 'center', '<aligny>center</aligny>')
    for i, line in enumerate(('Marks what you watch and keeps your place.', 'Pick one \u00b7 you can switch later.')):
        body += p.label(inner_l, SHEET_T + SHEET_PAD - 12 + TITLE_H + i * SUB_H, inner_w, SUB_H, X(line), 'wd_caption', p.GREY, 'center', '<aligny>center</aligny>')
    body += u.card(p, inner_l, card_t, inner_w, PICK_ROW * 2, p.SURFACE2)
    for n, (name, logo, glyph) in enumerate(rows):
        y = card_t + n * PICK_ROW
        focus = '<visible>Control.HasFocus(%d)</visible>' % (WATCH_BASE + n)
        body += p.surface(inner_l + 3, y + 3, inner_w - 6, PICK_ROW - 6, 'round_s.png', 'FF0A84FF', 26, focus) + p.surface(inner_l + 6, y + 6, inner_w - 12, PICK_ROW - 12, 'round_s.png', 'FF3A3A3C', 26, focus)
        if n:
            body += p.image(inner_l + 28, y, inner_w - 56, 2, p.MEDIA + 'white.png', '1FEBEBF5', '<visible>!Control.HasFocus(%d)</visible>' % (WATCH_BASE + n))
        tx, ty = inner_l + 24, y + (PICK_ROW - PICK_TILE) // 2
        if logo:
            body += p.image(tx, ty, PICK_TILE, PICK_TILE, p.MEDIA + logo)
        else:
            body += p.surface(tx, ty, PICK_TILE, PICK_TILE, 'tile84.png', glyph[0], 16) + p.icon(tx + 15, ty + 15, 30, p.ICONS + glyph[1], p.WHITE)
        text_x = tx + PICK_TILE + 24
        body += p.label(text_x, y + 14, 520, 40, '[B]%s[/B]' % name, 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
        body += p.label(text_x, y + 56, 560, 32, '$INFO[Window.Property(wh.%d.sub)]' % n, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
        for color, visible in ((p.ACCENT, '!String.IsEqual(Window.Property(wh.%d.done),true)' % n), (p.GREEN, 'String.IsEqual(Window.Property(wh.%d.done),true)' % n)):     # signed in: the word turns green, as on the picker
            body += p.label(inner_l + inner_w - 28 - 260, y + (PICK_ROW - 44) // 2, 260, 44, '[B]$INFO[Window.Property(wh.%d.action)] \u203a[/B]' % n, 'wd_button', color, 'right',
                            '<scroll>false</scroll><visible>%s</visible>' % visible)
        body += u.tap(p, WATCH_BASE + n, inner_l, y, inner_w, PICK_ROW)
    cap_w, cap_h = 660, 96
    cap_x, cap_y = (1920 - cap_w) // 2, card_t + PICK_ROW * 2 + 36
    body += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>wd_button</font><textcolor>FFFFFFFF</textcolor>'
             '<focusedcolor>FFFFFFFF</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll>'
             '<texturefocus border="48" colordiffuse="FF0A84FF">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="FF3A3A3C">%spill_96.png</texturenofocus></control>'
             % (WATCH_DONE, cap_x, cap_y, cap_w, cap_h, X('Done'), p.MEDIA, p.MEDIA))
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: Watch history sheet, desktop (drawn like the first-run debrid picker) -->'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>' % WATCH_BASE + body + '</controls></window>')


def allset():
    """A centred column: the tick, the title, the line under it, up to firstrun.SLOTS rows from sum.N.* and Go to Home at the foot."""
    back = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG)
    body = ''
    body += p.surface((1920 - 96) // 2, 40, 96, 96, 'tile100.png', p.GREEN, 48) + p.icon((1920 - 52) // 2, 62, 52, p.ICONS + 'check.png', p.WHITE)
    body += p.label(360, 150, 1200, 80, '[B]%s[/B]' % X('You\u2019re all set'), 'wd_title', p.WHITE, 'center')
    body += p.label(360, 232, 1200, 40, X('Add more any time in Settings \u203a Accounts'), 'wd_body', p.GREY, 'center')
    left, width, row_h, gap, tile_size, top = 410, 1100, 88, 8, 60, 296
    for n in range(1, firstrun.SLOTS + 1):
        y = top + (n - 1) * (row_h + gap)
        has = '!String.IsEmpty(Window.Property(sum.%d.name))' % n
        body += u.card(p, left, y, width, row_h, None, '<visible>%s</visible>' % has)
        tx = left + 28
        body += shared.summary_tile(p, n, tx, y + (row_h - tile_size) // 2, tile_size, 18)
        text_x = tx + tile_size + 26
        body += p.label(text_x, y + 8, 560, 40, '[B]$INFO[Window.Property(sum.%d.name)][/B]' % n, 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % has)
        body += p.label(text_x, y + 50, 560, 30, '$INFO[Window.Property(sum.%d.sub)]' % n, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % has)
        body += p.label(left + width - 40 - 260, y + (row_h - 44) // 2, 260, 44, '[B]$INFO[Window.Property(sum.%d.status)][/B]' % n, 'wd_button', p.GREEN, 'right', '<scroll>false</scroll><visible>%s</visible>' % has)
    body += _halo(9200, (1920 - 460) // 2, 984, 460, 72)
    body += p.pill_button(9200, (1920 - 460) // 2, 984, 460, 72, X('Go to Home'), [], 'primary')
    body = back + body      # from 40 to 1056: with the 80 it was moved down by, Go to Home stood below a 1080-high window (inview.py, 2026-12-31)
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run You\u2019re all set, desktop (first-run-signin board) -->'
            '<window type="dialog"><defaultcontrol always="true">9200</defaultcontrol><controls>' + body + '</controls></window>')


ORDER = tuple(9100 + n for n in range(len(KEYS))) + (9200, 9201)


def navigate(xml):
    """Up and Down walk the seven steps, and the main button and the small link; Left from a step goes to the main button, Right from either button to the first step."""
    import xml.etree.ElementTree as ET
    steps, buttons = ORDER[:len(KEYS)], ORDER[len(KEYS):]
    root = ET.fromstring(xml)
    for node in root.iter('control'):
        ident = node.get('id')
        if not (ident and ident.isdigit() and int(ident) in ORDER):
            continue
        ident = int(ident)
        group = steps if ident in steps else buttons
        at = group.index(ident)
        wanted = {'onup': group[at - 1] if at else None, 'ondown': group[at + 1] if at + 1 < len(group) else None,
                  'onleft': 9200 if ident in steps else None, 'onright': 9100 if ident in buttons else None}
        for tag, target in wanted.items():
            if target and node.find(tag) is None:
                ET.SubElement(node, tag).text = str(target)
    return ET.tostring(root, encoding='unicode')


def vertical(xml, ids):
    """Up and Down between a page's own controls (the picker's four rows then No service)."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    for node in root.iter('control'):
        ident = node.get('id')
        if not (ident and ident.isdigit() and int(ident) in ids):
            continue
        at = ids.index(int(ident))
        for tag, target in (('onup', ids[at - 1] if at else None), ('ondown', ids[at + 1] if at + 1 < len(ids) else None)):
            if target and node.find(tag) is None:
                ET.SubElement(node, tag).text = str(target)
    return ET.tostring(root, encoding='unicode')


def pages():
    """{window file: its XML}: the four first-open windows as the PC draws them."""
    return {firstrun.SETUP: navigate(page()), firstrun.WELCOME: vertical(welcome(), [9200] + ([9201] if firstrun.RESTORE_ACTION else []) + [LANGUAGE_ROW]),
            firstrun.PICK: vertical(picker(), [9001] + [shared.PICK_BASE + n for n in range(4)] + [shared.PICK_NONE]), firstrun.ALLSET: allset(),
            firstrun.WATCH: vertical(watch_history(), [9001, WATCH_BASE, WATCH_BASE + 1, WATCH_DONE])}


def install(skin):
    changed = []
    for name, text in pages().items():
        text = '<?xml version="1.0" encoding="UTF-8"?>\n' + text if not text.startswith('<?xml') else text
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        changed.append(name)
    return changed

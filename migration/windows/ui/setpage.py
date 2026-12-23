"""Windows-only settings page (IOSSetPage.xml), the one layout of Version 1.2 Set 2 boards 1-8 (40 Design/Boards/v1.2/settings-0*-mockups.html, approved by the
owner 2026-12-22): the approved add-on settings page (Set 1 board 4) joined with our own settings.

Back and the page's name on the top line; its sections down the left (list 9100, the open one lighter); Level (9150: Basic, Standard, Advanced, Expert, one press
each, no pop-up) and Reset to defaults (9160) under them; the open section's settings as rows on the right (list 9200), a grey help line under them for the
focused row. A section that has nothing yet (Music, boards 1 and 2) shows "Coming soon" in bold white, one grey line and a white Back pill (9170) that returns to the
sections, straight on the black page as the boards draw it. A page that is only "Coming soon" (Games, board 5; Profiles, board 8) has no sections, Level or Reset at
all: Back and the title at the top left, the words in the middle of the screen and a white Back pill (9180) that closes the page (sp.page = soon).
set_page.py (Windows bootstrap) fills everything. Window properties: sp.title, sp.level (empty: no Level button, as on Live TV), sp.soon, sp.soon.line; sp.levelname and sp.resetname rename the two
buttons (the file manager's Choose several and New folder).
Rows carry ListItem properties: kind (heading | switch | value | action | info), on (true), dim (true: waits for a switch, drawn faded), help.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import addonshome as home
import capsule
import addonsettings as layout
import filepicker as fp

NAME = 'IOSSetPage.xml'
W, H, M = home.W, home.H, layout.M
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
CAT_X, CAT_Y, CAT_W, CAT_H = layout.CAT_X, layout.CAT_Y, layout.CAT_W, layout.CAT_H
LIST_X, LIST_Y, LIST_W = layout.LIST_X, layout.LIST_Y, layout.LIST_W
ROW_H = layout.ROW_H
PAD = layout.PAD
LEVEL_Y, RESET_Y, LR_H = 892, 972, 80               # Level and Reset: two rows of one card under the sections (boards 1-8 .lvc)
HELP_H = 70
BACK, SECTIONS, LEVEL, RESET, SETTINGS, SOON_BACK, PAGE_BACK = 9001, 9100, 9150, 9160, 9200, 9170, 9180
PROP = lambda key: 'Window().Property(%s)' % key
HAS_LEVEL = '!String.IsEmpty(%s)' % PROP('sp.level')
SOON = '!String.IsEmpty(%s)' % PROP('sp.soon')
PAGE = '!String.IsEmpty(%s)' % PROP('sp.page')      # the whole page is Coming soon (Games, Profiles)
NOT_PAGE = 'String.IsEmpty(%s)' % PROP('sp.page')
NO_LEVEL = 'String.IsEmpty(%s)' % PROP('sp.level')
NO_RESET = '!String.IsEmpty(%s)' % PROP('sp.noreset')    # System information (board 10) has no Reset to defaults
HAS_RESET = 'String.IsEmpty(%s)' % PROP('sp.noreset')
NOT_SOON = 'String.IsEmpty(%s)' % PROP('sp.soon')   # written out: '!' + SOON gave Kodi a double "not"
PILL_H = capsule.BT_H                               # the white Back pill, board 5 .wbtn: 30 px (capsule.py keeps it a true capsule)
EDGES = ('first', 'mid', 'last', 'only')            # a row's place in its card (ListItem property pos): the card's rounded ends (boards 1-8 .cats, .lvc: 16 px corners)
EDGE_PNG = {'first': 'top', 'mid': 'mid', 'last': 'bottom', 'only': 'both'}
TEXTURES = {'sp_%s.png' % png: (lambda t=_t, b=_b: fp._corners(64, 64, CARD_R, t, b))
            for png, (_t, _b) in {'top': (True, False), 'bottom': (False, True), 'both': (True, True), 'mid': (False, False)}.items()}
POS = lambda edge: 'String.IsEqual(ListItem.Property(pos),%s)' % edge
KIND = lambda k: 'String.IsEqual(ListItem.Property(kind),%s)' % k
# 16:10 and 3:2 (beta 1): what sits at the foot of the page (Level and Reset, the help line) is drawn in a 1080 frame pinned to the canvas bottom, and the two lists
# end above it, so a taller screen shows more rows instead of an empty band. On 16:9 nothing moves.
FOOT = lambda inner: '<control type="group"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height>%s</control>' % (W, H, inner)
MIDDLE = lambda inner: '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (W, H, inner)


def card_edge(w, h, ink, extra=''):
    """A list row's background: its share of a rounded card, the ends rounded by the row's place (pos) and nothing else; `extra` is a Kodi condition kept on every piece."""
    return ''.join(p.surface(0, 0, w, h, 'sp_%s.png' % EDGE_PNG[edge], ink, CARD_R, '<visible>%s</visible>' % ' + '.join(c for c in (POS(edge), extra) if c))
                   for edge in EDGES)


def hairline(x, w, y=0, extra=''):
    """The thin grey line between two rows of one card: inset, and none above the card's first row (the row draws it only when it is not first or only)."""
    return p.image(x, y, w, 2, p.MEDIA + 'white.png', p.SEP, '<visible>[%s | %s]%s</visible>' % (POS('mid'), POS('last'), ' + ' + extra if extra else ''))


def _section(focused):
    selected = 'ListItem.IsSelected'
    # Sir (beta 1, System > Display): no blue bar on the current section. Its blue tint is gone, and the ring shows only while the sections have focus
    # (Kodi draws a list's focused layout on its current item even when the focus is in the rows). The current section keeps its blue words.
    out = card_edge(CAT_W, CAT_H, p.SURFACE)
    if focused:
        here = '<visible>Control.HasFocus(%d)</visible>' % SECTIONS
        out += (p.surface(0, 0, CAT_W, CAT_H, 'round_s.png', BLUE, CARD_R, here) +
                p.surface(RING, RING, CAT_W - 2 * RING, CAT_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, here))
    out += hairline(28, CAT_W - 56)
    return (out + p.label(28, 0, CAT_W - 56, CAT_H, '$INFO[ListItem.Label]', capsule.BODY_FONT, p.ACCENT, 'left', '<scroll>false</scroll><visible>%s</visible>' % selected) +
            p.label(28, 0, CAT_W - 56, CAT_H, '$INFO[ListItem.Label]', capsule.BODY_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>!%s</visible>' % selected))


def _row(focused):
    heading = KIND('heading')
    dim = '<animation effect="fade" start="100" end="40" time="0" condition="String.IsEqual(ListItem.Property(dim),true)">Conditional</animation>'
    out = ('<control type="group"><visible>%s</visible>' % heading +
           p.label(PAD, ROW_H - 52, LIST_W - 2 * PAD, 44, '$INFO[ListItem.Label]', 'wd_button', p.GREY, 'left', '<scroll>false</scroll>') + '</control>')
    body = ''
    # Kodi draws a list's focused layout on its current row even while the focus is in the sections: the ring shows only while this list has the focus
    # (beta 2: two blue rings at once, one on a section and one on the row).
    here = 'Control.HasFocus(%d)' % SETTINGS
    if focused:
        body += (p.surface(0, 0, LIST_W, ROW_H, 'round_s.png', BLUE, CARD_R, '<visible>%s</visible>' % here) +
                 p.surface(RING, RING, LIST_W - 2 * RING, ROW_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, '<visible>%s</visible>' % here) +
                 card_edge(LIST_W, ROW_H, p.SURFACE, '!' + here) + hairline(PAD, LIST_W - 2 * PAD, 0, '!' + here))
    else:
        body += card_edge(LIST_W, ROW_H, p.SURFACE) + hairline(PAD, LIST_W - 2 * PAD)
    switch = KIND('switch')
    on = 'String.IsEqual(ListItem.Property(on),true)'
    chevron = '[%s | %s]' % (KIND('value'), KIND('action'))
    wide = '%s + String.IsEmpty(ListItem.Label2)' % KIND('info')     # the remote's steps: one line across the row
    body += (p.label(PAD, 0, LIST_W - 2 * PAD - 520, ROW_H, '$INFO[ListItem.Label]', capsule.NAME_FONT, p.WHITE, 'left',
                     '<scroll>%s</scroll><visible>![%s]</visible>' % ('true' if focused else 'false', wide)) +   # bracketed: '!' + wide hid the label whenever a value showed (beta 1)
             p.label(PAD, 0, LIST_W - 2 * PAD, ROW_H, '$INFO[ListItem.Label]', capsule.BODY_FONT, p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % wide) +
             p.label(LIST_W - PAD - 30 - 20 - 500, 0, 500, ROW_H, '$INFO[ListItem.Label2]', capsule.BODY_FONT, p.GREY, 'right',
                     '<scroll>false</scroll><visible>!%s</visible>' % switch) +
             p.icon(LIST_W - PAD - 30, (ROW_H - 30) // 2, 30, 'chevron-right.png', p.GREY, '<visible>%s</visible>' % chevron) +
             p.image(LIST_W - PAD - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s + %s</visible>' % (switch, on)) +
             p.image(LIST_W - PAD - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>%s + !%s</visible>' % (switch, on)))
    return out + '<control type="group"><visible>!%s</visible>%s%s</control>' % (heading, dim, body)


def _pill(ident, y, inner, moves, visible='true'):
    """A row of the Level and Reset card (boards 1-8 .lvc .lr): no pill of its own; focused, the inset blue ring and the lighter fill, as the section rows."""
    v = '<visible>Control.HasFocus(%d)</visible>' % ident
    return ('<control type="group"><visible>%s</visible>' % visible +
            p.surface(CAT_X, y, CAT_W, LR_H, 'round_s.png', BLUE, CARD_R, v) +
            p.surface(CAT_X + RING, y + RING, CAT_W - 2 * RING, LR_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING, v) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, CAT_X, y, CAT_W, LR_H, moves) + inner + '</control>')


def _lr_card():
    """The card behind Level and Reset: both rows with a line between them, or Reset alone on a page without Level (Live TV, the file manager)."""
    both = p.surface(CAT_X, LEVEL_Y, CAT_W, RESET_Y + LR_H - LEVEL_Y, 'round_s.png', p.SURFACE, CARD_R) + p.image(CAT_X + 28, RESET_Y, CAT_W - 56, 2, p.MEDIA + 'white.png', p.SEP)
    return ('<control type="group"><visible>%s + %s</visible>%s</control>' % (HAS_LEVEL, NOT_PAGE, both) +
            '<control type="group"><visible>%s + %s + %s</visible>%s</control>' % (NO_LEVEL, NOT_PAGE, HAS_RESET, p.surface(CAT_X, RESET_Y, CAT_W, LR_H, 'round_s.png', p.SURFACE, CARD_R)))


def white_pill(ident, x, y, w, moves):
    """The boards' white button: white fill, black bold text; focused, a black gap then the blue ring (box-shadow 0 0 0 2px #000, 0 0 0 4px blue)."""
    return (capsule.button(ident, x, y, w, PILL_H, p.WHITE) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, x, y, w, PILL_H, moves) +
            capsule.words(x, y, w, PILL_H, 'Back', 'FF000000'))


def page():
    title = p.label(M + 78 + 24, 28, 1500, 81, '[B]$INFO[%s][/B]' % PROP('sp.title'), 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    back_down = '<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (PAGE, PAGE_BACK, SOON, SOON_BACK, SETTINGS)
    back = home.back(back_down, '<onright condition="%s">%d</onright><onright condition="%s">%d</onright><onright>%d</onright>' % (PAGE, PAGE_BACK, SOON, SOON_BACK, SETTINGS), '', M)
    right = '<onright condition="%s">%d</onright><onright>%d</onright>' % (SOON, SOON_BACK, SETTINGS)
    sections = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation>'
                '<onup>%d</onup><ondown condition="%s + %s">%d</ondown><ondown condition="%s">%d</ondown><ondown>%d</ondown><onleft>%d</onleft>%s<visible>%s</visible>'
                '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                % (SECTIONS, CAT_X, CAT_Y, CAT_W, H - (LEVEL_Y - 30), BACK, NO_RESET, NO_LEVEL, SECTIONS, HAS_LEVEL, LEVEL, RESET, SECTIONS, right, NOT_PAGE,
                   CAT_W, CAT_H, _section(False), CAT_W, CAT_H, _section(True)))
    level = _pill(LEVEL, LEVEL_Y,
                  p.label(CAT_X + 30, LEVEL_Y, 200, LR_H, '[B]Level[/B]', capsule.NAME_FONT, p.WHITE, 'left', '<visible>String.IsEmpty(%s)</visible>' % PROP('sp.levelname')) +
                  p.label(CAT_X + 30, LEVEL_Y, CAT_W - 60, LR_H, '[B]$INFO[%s][/B]' % PROP('sp.levelname'), capsule.NAME_FONT, p.WHITE, 'left') +
                  p.label(CAT_X + 200, LEVEL_Y, CAT_W - 230, LR_H, '$INFO[%s]' % PROP('sp.level'), capsule.BODY_FONT, p.GREY, 'right'),
                  '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (SECTIONS, RESET, LEVEL, right), '%s + %s' % (HAS_LEVEL, NOT_PAGE))
    reset = _pill(RESET, RESET_Y, p.label(CAT_X, RESET_Y, CAT_W, LR_H, '[B]Reset to defaults[/B]', 'wd_button', p.WHITE, 'center', '<visible>String.IsEmpty(%s)</visible>' % PROP('sp.resetname')) +
                  p.label(CAT_X, RESET_Y, CAT_W, LR_H, '[B]$INFO[%s][/B]' % PROP('sp.resetname'), 'wd_button', p.WHITE, 'center'),
                  '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft>%s' % (HAS_LEVEL, LEVEL, SECTIONS, RESET, RESET, right), '%s + %s' % (NOT_PAGE, HAS_RESET))
    settings = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation>'
                '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>%d</onup><onleft>%d</onleft><onright>%d</onright><visible>%s + %s</visible>'
                '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
                % (SETTINGS, LIST_X, LIST_Y, LIST_W, HELP_H + 30, BACK, SECTIONS, SETTINGS, NOT_SOON, NOT_PAGE, LIST_W, ROW_H, _row(False), LIST_W, ROW_H, _row(True)))
    help_line = p.label(LIST_X + PAD, H - HELP_H - 20, LIST_W - 2 * PAD, HELP_H, '$INFO[Container(%d).ListItem.Property(help)]' % SETTINGS, 'wd_caption', p.GREY, 'left',
                        '<visible>%s + %s + Control.HasFocus(%d)</visible>' % (NOT_SOON, NOT_PAGE, SETTINGS))
    # A section with nothing yet (boards 1 and 2, Music): the words straight on the black page in the right-hand pane, a white Back pill 540 wide (180 on the board).
    bx, by = LIST_X + (LIST_W - 540) // 2, 470
    soon = ('<control type="group"><visible>%s + %s</visible>' % (SOON, NOT_PAGE) +
            p.label(LIST_X, 300, LIST_W, 70, '[B]Coming soon[/B]', 'wd_s_title', p.WHITE, 'center') +
            p.label(LIST_X, 384, LIST_W, 50, '$INFO[%s]' % PROP('sp.soon.line'), capsule.BODY_FONT, p.GREY, 'center') +
            white_pill(SOON_BACK, bx, by, 540, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><onclick>SetFocus(%d)</onclick>'
                       % (BACK, SOON_BACK, SECTIONS, SOON_BACK, SECTIONS)) + '</control>')
    # A page that is only Coming soon (board 5 Games, board 8 Profiles): no sections, Level or Reset; the words in the middle of the screen, a white Back pill 600 wide
    # (200 on the board) that closes the page (set_page.py). Up reaches the Back at the top left.
    px, py = (W - 600) // 2, 524
    whole = ('<control type="group"><visible>%s</visible>' % PAGE + MIDDLE(
             p.label(0, 330, W, 80, '[B]Coming soon[/B]', 'wd_s_title', p.WHITE, 'center') +
             p.label(0, 418, W, 50, '$INFO[%s]' % PROP('sp.soon.line'), capsule.BODY_FONT, p.GREY, 'center') +
             white_pill(PAGE_BACK, px, py, 600, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % (BACK, PAGE_BACK, PAGE_BACK, PAGE_BACK))) +
             '</control>')
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + back + title + sections + FOOT(_lr_card() + level + reset + help_line) + settings + soon + whole)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: settings page, desktop (Version 1.2 Set 2) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (SETTINGS, body))


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    done = []
    for name, draw in TEXTURES.items():
        target = media / name
        if not target.is_file():
            media.mkdir(parents=True, exist_ok=True)
            target.write_bytes(draw())
            done.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]

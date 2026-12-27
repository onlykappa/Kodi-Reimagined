"""Windows-only desktop Sports home (1080i/IOSSports.xml) for the 1920x1080 canvas.

The shared page is one phone column. Here the same controls, ids and window properties are laid out for a wide screen: a title bar
(back arrow, title and sub line on one centre line, Edit at the right), the Live Now card across the whole width, Upcoming and
Leagues side by side, the Live channels row, then "Up next" as two columns of game cards. The game cards are the shared `game_row`
drawing at half width, each on its own rounded card (the phone's first/mid/last corner rule is for a stacked list, so it is dropped here).
Left / Right move between the two cards of a row and between the two tiles, Up / Down scroll the list. The page script (sports.py in
the bootstrap) fills it unchanged. Nothing in the shared sources is edited.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p
import status_ui as u
import sports_page as sp
import sports_upcoming_page as up
import sports_edit_button as edit_button

W, H = 1920, 1080


def edit_width():
    """The capsule's width: 360 for "League selection" once sports_edit_button.xml takes a width (the leagues branch), else the 250 of "Edit"."""
    import inspect
    return 360 if 'w' in inspect.signature(edit_button.xml).parameters else edit_button.W


def edit_xml(x, y):
    return edit_button.xml(p, x, y, w=edit_width()) if edit_width() != edit_button.W else edit_button.xml(p, x, y)
M = 72
S = p.SIDE                                    # the shared drawings start at x = 54
SHIFT = M - S                                 # so every shared drawing is placed this far right
FULL = W - 2 * M                              # 1776
GAP = 24
HALF = (FULL - GAP) // 2                      # 876
TOP = 168
TILE_H = 250                                  # board 3b: dark cards of equal height, Upcoming's inset row inside
LIVE_H = 200                                  # shorter than the phone's 269: the first row of games should show without scrolling
CHAN_H = 104
HEAD_H = 96
BODY_H = H - TOP
CARD_H = 140                                  # board 3b: three compact cards in one row
CARD_W = (FULL - 2 * GAP) // 3
SHOWN = 3
LOGO = 88
ROWS = 1
FORMS = list(up.FORMS)


def grp(height, inner, cond='true', left=SHIFT, width=W):
    return ('<control type="group"><left>%d</left><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (left, width, height, cond, inner))


def live_card():
    """Board 3b: ONE compact dark box. Live: red "LIVE NOW" label with a dot, the big "8 games on", "Tap to see them all". Nothing live: grey label, the line, when the next game starts."""
    is_live, idle = 'String.IsEqual(Window().Property(live.mode),live)', 'String.IsEqual(Window().Property(live.mode),idle)'
    out = p.image(S, 0, FULL, LIVE_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
    out += p.image(S + sp.PAD, 36, 20, 20, p.MEDIA + 'dot.png', 'FFFF453A', '<visible>%s</visible>' % is_live)
    out += u.text(p, S + sp.PAD + 32, 22, 500, 48, 'LIVE NOW', 'wd_caption', 'FFFF453A').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % is_live, 1)
    out += u.text(p, S + sp.PAD, 22, 500, 48, 'LIVE NOW', 'wd_caption', p.GREY).replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % idle, 1)
    out += u.text(p, S + sp.PAD, 66, FULL - 2 * sp.PAD - 100, 80, u.P('live.title'), 'wd_page')
    out += u.text(p, S + sp.PAD, 142, FULL - 2 * sp.PAD - 100, 44, u.P('live.detail'), 'wd_caption', p.GREY)
    out += p.icon(S + FULL - sp.PAD - 34, (LIVE_H - 34) // 2, 34, 'chevron-right.png', p.DIM)
    out = up.quiet('live', out).replace('<control type="group">', '<control type="group"><animation effect="fade" end="55" time="0" condition="!String.IsEmpty(Window().Property(dim))">Conditional</animation>', 1)
    out += ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus colordiffuse="30FFFFFF" border="43">%srow_only.png</texturefocus><texturenofocus /></control>' % (sp.LIVE, S, FULL, LIVE_H, p.MEDIA))
    return out


def tile_text(key):
    """Dark card text. Upcoming: title, "Next: A v B · 4:00 PM", then an inset row "Today / 14 games" with a grey pill "in 6 h 37 min". Leagues: title and one line."""
    if key == 'up':
        out = u.text(p, 40, 24, HALF - 140, 52, u.P('up.title'), 'wd_heading')
        out += u.text(p, 40, 76, HALF - 140, 36, u.P('up.d1'), 'wd_caption', p.GREY)
        inset = (p.image(24, 126, HALF - 48, 100, p.MEDIA + 'row_only.png', '14FFFFFF', border=43) +
                 u.text(p, 48, 134, 400, 44, u.P('up.day'), 'wd_action') + u.text(p, 48, 176, 400, 36, u.P('up.n'), 'wd_caption', p.GREY) +
                 p.image(HALF - 48 - 24 - 250, 150, 250, 52, p.MEDIA + 'pill_72.png', '26FFFFFF', border=26) +
                 u.text(p, HALF - 48 - 24 - 250, 150, 250, 52, u.P('up.until'), 'wd_caption', p.GREY, 'center'))
        out += '<control type="group"><visible>%s</visible>%s</control>' % (u.has('up.n'), inset)
    else:
        out = u.text(p, 40, 84, HALF - 140, 52, u.P(key + '.title'), 'wd_heading')
        out += u.text(p, 40, 138, HALF - 140, 36, u.P(key + '.d1'), 'wd_caption', p.GREY)
    out += p.icon(HALF - 40 - 26, 24, 26, 'chevron-right.png', p.DIM)
    return out


def tile(ident, key, x, texture):
    """A dark flat card (no gradient) at half width; the focus mask is nine-sliced so the corners stay round."""
    out = up.quiet('tiles', p.image(0, 0, HALF, TILE_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43) + tile_text(key))
    out += ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus colordiffuse="30FFFFFF" border="43">%srow_only.png</texturefocus><texturenofocus /></control>' % (ident, HALF, TILE_H, p.MEDIA))
    return '<control type="group"><left>%d</left><top>0</top><width>%d</width><height>%d</height>%s</control>' % (x, HALF, TILE_H, out)


def half_card(text, value, x, ident=None):
    """Bottom row (board 3b): a half-width dark card, the name at the left, the value and a chevron at the right. Only Live channels opens something."""
    out = p.image(x, 0, HALF, CHAN_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
    out += u.text(p, x + 40, 0, 400, CHAN_H, text, 'wd_action', p.WHITE)
    out += u.text(p, x + HALF - 40 - 50 - 330, 0, 330, CHAN_H, value, 'wd_caption', p.GREY, 'right')
    out += p.icon(x + HALF - 40 - 26, (CHAN_H - 26) // 2, 26, 'chevron-right.png', p.DIM)
    if ident:
        out += focus_ring_at(ident, x, HALF, CHAN_H) + u.tap(p, ident, x, 0, HALF, CHAN_H)
    return out


def focus_ring_at(ident, x, w, h):
    return p.image(x, 0, w, h, p.MEDIA + 'row_only.png', '33FFFFFF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=43)


def bottom_row():
    channels = '<control type="group"><visible>%s</visible>%s</control>' % (u.has('live.channels'), half_card('Live channels', u.P('live.channels'), S, sp.LIVE_CHANNELS))
    finished = '<control type="group"><visible>%s</visible>%s</control>' % (u.has('fin.count'), half_card('Finished today', u.P('fin.count'), S + HALF + GAP))
    return channels + finished


def focus_ring(ident, w, h):
    """The shared tap area is invisible; a keyboard or mouse hover needs something to see."""
    return p.image(S, 0, w, h, p.MEDIA + 'row_only.png', '33FFFFFF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=43)


def card(slot, col):
    """One Up next card (board 3b): a team's logo at the left and the other's at the right, the league small and the start time bold between them."""
    key = 'next.%d.' % slot
    out = ''
    x = col * (CARD_W + GAP)
    for form in FORMS:
        ident = sp.NEXT + 4 * slot + form - 1
        body = p.image(S, 0, CARD_W, CARD_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
        if form == 1:
            for side, lx in (('away', S + 28), ('home', S + CARD_W - 28 - LOGO)):
                k = key + side + '.'
                has, gone = u.has(k + 'logo'), u.neg(u.has(k + 'logo'))
                body += p.image(lx, (CARD_H - LOGO) // 2, LOGO, LOGO, u.P(k + 'logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % has)
                body += p.image(lx, (CARD_H - LOGO) // 2, LOGO, LOGO, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
                body += u.text(p, lx, (CARD_H - LOGO) // 2, LOGO, LOGO, u.P(k + 'code'), 'wd_caption', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
            body += u.text(p, S + 128, 24, CARD_W - 256, 36, u.P(key + 'tag'), 'wd_caption', p.GREY, 'center')
            body += u.text(p, S + 128, 58, CARD_W - 256, 56, u.P(key + 'clock'), 'wd_action', p.WHITE, 'center')
        else:   # an event (a race, a tournament): its league logo or badge at the left, then the title and the time
            lx = S + 28
            has, gone = u.has(key + 'event.logo'), u.neg(u.has(key + 'event.logo'))
            body += p.image(lx, (CARD_H - LOGO) // 2, LOGO, LOGO, u.P(key + 'event.logo'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % has)
            body += p.image(lx, (CARD_H - LOGO) // 2, LOGO, LOGO, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
            body += u.text(p, lx, (CARD_H - LOGO) // 2, LOGO, LOGO, u.P(key + 'event.code'), 'wd_caption', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
            body += u.text(p, S + 140, 24, CARD_W - 170, 44, u.P(key + 'title'), 'wd_action', p.WHITE)
            body += u.text(p, S + 140, 72, CARD_W - 170, 40, u.P(key + 'evline'), 'wd_caption', p.GREY)
        out += grp(CARD_H, body + focus_ring_at(ident, S, CARD_W, CARD_H) + u.tap(p, ident, S, 0, CARD_W, CARD_H), 'String.IsEqual(Window().Property(%slines),%d)' % (key, form), left=x, width=CARD_W + S)
    return out


def link_focus(ident, bar_x, bar_y, bar_w, arrow_x, h):
    """The focus look of a text link: a 4 px accent bar under its label and a small arrow at its right, drawn only while `ident` has focus."""
    vis = '<visible>Control.HasFocus(%d)</visible>' % ident
    return (p.image(bar_x, bar_y, bar_w, 4, p.MEDIA + 'white.png', 'FF4EA1FF', vis) +
            u.text(p, arrow_x - 6, 0, 30, h, '\u203a', 'wd_heading', 'FF4EA1FF', 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll>' + vis, 1))


def items():
    out = grp(LIVE_H + GAP, live_card())
    out += grp(TILE_H + GAP, tile(sp.UPCOMING, 'up', S, 'up') + tile(sp.LEAGUES, 'lg', S + HALF + GAP, 'lg'))
    # a text link: plain when idle; focused it gets a thin bar under it and a small arrow at its right, so it is clear Enter opens it (owner 2026-12-17)
    see_all = (u.text(p, S + FULL - 260, 0, 260 - 40, HEAD_H, 'See all', 'wd_caption', p.GREY, 'right') +
               u.text(p, S + FULL - 260, 0, 260 - 40, HEAD_H, 'See all', 'wd_caption', p.WHITE, 'right').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>Control.HasFocus(%d)</visible>' % sp.SEE_ALL, 1) +
               link_focus(sp.SEE_ALL, S + FULL - 40 - 100, HEAD_H // 2 + 22, 100, S + FULL - 34, HEAD_H) +
               '<control type="button" id="%d"><left>%d</left><top>0</top><width>260</width><height>%d</height><label></label>'
               '<texturefocus /><texturenofocus /></control>' % (sp.SEE_ALL, S + FULL - 260, HEAD_H))
    out += grp(HEAD_H, u.text(p, S + 10, 12, 600, 70, 'Up next', 'wd_heading') + see_all, u.has('next.0.lines') + ' | ' + u.has('next.empty'))
    out += grp(CARD_H + GAP, ''.join(card(n, n) for n in range(SHOWN)), u.has('next.0.lines'))
    empty = p.image(S, 0, FULL, 150, p.MEDIA + 'row_only.png', p.SURFACE, border=43) + u.text(p, S + sp.PAD, 0, FULL - 2 * sp.PAD, 150, u.P('next.empty'), 'wd_action', p.GREY, 'center')
    out += grp(150 + GAP, empty, u.has('next.empty'))
    out += grp(CHAN_H + GAP, bottom_row())
    spare = ''.join('<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /></control>'
                    % (sp.NEXT + 4 * n + f - 1) for n in range(SHOWN, sp.NEXT_ROWS) for f in FORMS)
    out += grp(0, spare, 'false')   # the phone's other Up next slots keep their ids (the page script and tests expect them); the desktop shows three
    return out   # no trailing space: the content is 886 px tall in a 912 px list, so the page can never scroll


def navigation(root):
    """Left / Right between the two tiles and the two cards of a row (a conditional target per form, only one is on screen)."""
    def add(ident, tag, target_slot=None, target=None):
        for node in root.iter('control'):
            if node.get('id') == str(ident):
                if target is not None:
                    ET.SubElement(node, tag).text = str(target)
                else:
                    for form in FORMS:
                        extra = ET.SubElement(node, tag)
                        extra.set('condition', 'String.IsEqual(Window().Property(next.%d.lines),%d)' % (target_slot, form))
                        extra.text = str(sp.NEXT + 4 * target_slot + form - 1)
    add(sp.BACK, 'ondown', target=sp.LIST)
    add(sp.BACK, 'onright', target=sp.REFRESH)
    add(sp.REFRESH, 'onleft', target=sp.BACK)
    add(sp.REFRESH, 'onright', target=edit_button.ID)
    add(sp.REFRESH, 'ondown', target=sp.LIST)
    add(edit_button.ID, 'ondown', target=sp.LIST)
    add(edit_button.ID, 'onleft', target=sp.REFRESH)
    add(sp.LIST, 'onup', target=sp.BACK)
    add(sp.UPCOMING, 'onright', target=sp.LEAGUES)
    add(sp.LEAGUES, 'onleft', target=sp.UPCOMING)
    for a in range(SHOWN - 1):
        for form in FORMS:
            add(sp.NEXT + 4 * a + form - 1, 'onright', target_slot=a + 1)
            add(sp.NEXT + 4 * (a + 1) + form - 1, 'onleft', target_slot=a)


def stops():
    """The page's focus stops, top to bottom: each row is a list of columns, each column the (control id, condition) of what can be there.
    Kodi does not move focus between the buttons inside a scrolling list by itself, so Up / Down are written out below."""
    lines = lambda n, f: 'String.IsEqual(Window().Property(next.%d.lines),%d)' % (n, f)
    rows = [[[(sp.LIVE, 'true')]],
            [[(sp.UPCOMING, 'true')], [(sp.LEAGUES, 'true')]],
            [[(sp.SEE_ALL, u.has('next.0.lines') + ' | ' + u.has('next.empty'))]],
            [[(sp.NEXT + 4 * n + f - 1, lines(n, f)) for f in FORMS] for n in range(SHOWN)],
            [[(sp.LIVE_CHANNELS, u.has('live.channels'))]]]
    return rows


def vertical(root):
    rows = stops()

    def options(j, col):
        cols = rows[j]
        first = cols[min(col, len(cols) - 1)]
        return first + (cols[0] if col > 0 and col < len(cols) else [])

    for i, cols in enumerate(rows):
        for col, entries in enumerate(cols):
            for ident, _ in entries:
                node = next((n for n in root.iter('control') if n.get('id') == str(ident)), None)
                if node is None:
                    continue
                for tag, order in (('ondown', range(i + 1, len(rows))), ('onup', range(i - 1, -1, -1))):
                    for j in order:
                        for target, cond in options(j, col):
                            extra = ET.SubElement(node, tag)
                            extra.set('condition', cond)
                            extra.text = str(target)
                if i == 0:
                    ET.SubElement(node, 'onup').text = str(sp.BACK)


def xml():
    ok, bad = 'String.IsEqual(Window().Property(state),ok)', 'String.IsEqual(Window().Property(state),error)'
    head = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    head += p.nav_button(sp.BACK, M - 10 + 18, 16, 'chevron-left.png', 'Close')
    head += edit_xml(W - M - edit_width(), 31)
    head += p.nav_button(sp.REFRESH, W - M - edit_width() - 150, 16, p.MEDIA + 'hdr_refresh.png', 'noop', glyph_size=52)   # the manual Refresh (board 3b), beside Edit
    head += u.text(p, M + 90, 32, 800, 76, 'Sports', 'wd_page') + u.text(p, M + 90, 100, 800, 40, u.P('sub'), 'wd_caption', p.GREY)
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible><scrolltime>0</scrolltime>%s</control>'
           % (sp.LIST, TOP, W, BODY_H, ok, items()))
    err = p.icon((W - 80) // 2, 380, 80, 'triangle-exclamation.png', 'FFFF9F0A')
    err += u.text(p, M, 480, FULL, 80, u.P('err.title'), 'wd_heading', p.WHITE, 'center')
    err += p.label(M + 200, 570, FULL - 400, 130, u.P('err.text'), 'wd_body', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    err += p.pill_button(sp.RETRY, (W - 340) // 2, 720, 340, 96, u.P('err.button'), [('', 'noop')], 'primary')
    err = '<control type="group"><visible>%s</visible>%s</control>' % (bad, err)
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>'
            % (sp.LIST, head + lst + err))
    root = ET.fromstring(text)
    navigation(root)
    vertical(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')


def install(skin):
    (Path(skin) / '1080i' / sp.WINDOW).write_text(xml(), encoding='utf-8')
    return [sp.WINDOW]

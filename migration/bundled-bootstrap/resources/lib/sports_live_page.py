"""Sports › Live Now (DEC-055, DEC-057; the owner's approved rows of 2026-11-21, ISSUE-437).

Draws IOSSportsLive.xml: back, the title with "4 games on now · updated just now", then every live game as a compact row, grouped by league under a
small header (the league's logo, its name and a chevron, "College Football" under NCAAF). Only live games: no upcoming. A row (89 pt, measured from the
owner's ESPN-app reference): each team's logo at its edge with its short name (or code, "UNC") under it, its score beside the logo in a condensed
bold (Barlow Condensed ExtraBold, p_score) and, in the middle, the white game clock, the football on the side that has the ball and the grey
down-and-distance line with the yard line (red inside the 20). A tap opens the game's page. Kodi skin XML, portrait units (2.687 per pt).

Properties (sports_live.py sets them; every one is read here):
  state ('ok' | 'none' | 'error'), sub, more (the "N more games" note)
  g.G.gn / .gs / .hp / .gl (the league header: name, subtitle, 'true' when there is no subtitle, logo file; set on the first game of each league only)
  g.G.clock, g.G.dn (down and distance), g.G.yd (yard line), g.G.rz ('true' inside the 20), g.G.ball ('a' | 'h')
  g.G.a|h.name (the row shows when set) / .short / .score / .crest
  none.title / none.text / none.button, err.title / err.text / err.button
"""
import status_ui as u
import sports_page as sp
import sports_upcoming_page as up
from reimagined_words import t

WINDOW = 'IOSSportsLive.xml'
BACK, REFRESH, RETRY, SEE_UPCOMING = sp.BACK, sp.REFRESH, sp.RETRY, 9106
SOON = 3                               # the "starting soon" rows on the nothing-live page
GAMES = 30                             # rows on a page; the rest is behind the note
CHIPS, CHIPS_PER_ROW = 15, 5
CHIP0, LIST = 9200, 9099
SEARCH0 = 9700
CARD0 = 9740                              # the tap area of each row: a tap opens that game's page (owner, 2026-11-20)
CHIP_IDS = 20                             # the ids one chip-row variant spans
TOP = 340
CHIP_W, CHIP_H, CHIP_GAP, CHIP_ROW = 160, 91, 21, 118
PAD = 43                               # 16 pt: the rows run a little wider than the page's 20 pt margin, as the reference does
GAP = 27


def _wrap(p, x, y, w, h, value, font, color, align='left'):
    """One or two lines, never cut off (DEC-050): a label that wraps and is centred in its box."""
    return p.label(x, y, w, h, value, font, color, align, '<wrapmultiline>true</wrapmultiline><scroll>false</scroll>')


# Geometry measured from the owner's ESPN-app crops (3 px per pt, row pitch 89 pt) and approved in the mockup of 2026-11-21 (ISSUE-437).
ROW_H = 239                               # 89 pt
LOGO, LOGO_Y = 97, 40                     # 36 pt
NAME_Y, NAME_W, NAME_H = 153, 204, 50     # the short name, centred under the logo
SCORE_W, SCORE_Y, SCORE_H = 150, 70, 97   # the score, 56 pt wide, centred in the row
COL = 339                                 # 126 pt: a team's side (logo, name and score); the middle is what is left
BALL = 51                                 # 19 pt
HEAD_H, HEAD_SUB_H = 88, 128              # a league header, without and with a subtitle
CARD_H = ROW_H
LINE = '24EBEBF5'


def _team(p, key, x, logo_x):
    """A team's logo (bare, as the reference draws it) at logo_x with its short name centred under it, x being the left of the name's box; an empty
    ring when the team has no logo (never letters)."""
    out = p.image(logo_x, LOGO_Y, LOGO, LOGO, u.P(key + 'crest'), p.WHITE, '<visible>%s</visible>' % u.has(key + 'crest'), '>keep')
    out += p.image(logo_x + 22, LOGO_Y + 22, LOGO - 44, LOGO - 44, p.MEDIA + 'ring_20.png', 'FF8E8E93', '<visible>%s</visible>' % u.neg(u.has(key + 'crest')))
    out += u.text(p, x, NAME_Y, NAME_W, NAME_H, u.P(key + 'short'), 'p_foot_b', p.GREY, 'center')
    return out


def _clock_row(p, key, top, cond):
    """The clock with the football on the side that has the ball: a centred row, the invisible ball takes no room."""
    ball = lambda side: p.image(0, (59 - BALL) // 2, BALL, BALL, p.MEDIA + 'football.png', p.WHITE,
                                '<visible>String.IsEqual(Window().Property(%sball),%s)</visible>' % (key, side), '>keep')
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>59</height><orientation>horizontal</orientation><align>center</align>'
            '<itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible>%s'
            '<control type="label"><width>auto</width><height>59</height><font>p_pill</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny>'
            '<scroll>false</scroll><label>%s</label></control>%s</control>') % (COL, top, p.WIDTH - 2 * PAD - 2 * COL, cond, ball('a'), u.P(key + 'clock'), ball('h'))


def _detail_row(p, key):
    """"2nd & 10 · WVU 45": grey, the yard line red inside the 20 (ESPN's red zone)."""
    grey = lambda cond, value, extra='': ('<control type="label"><width>auto</width><height>45</height><font>p_cap</font><textcolor>%s</textcolor><aligny>center</aligny>'
                                          '<scroll>false</scroll>%s<label>%s</label></control>') % (extra or p.GREY, cond, value)
    rz = 'String.IsEqual(Window().Property(%srz),true)' % key
    return ('<control type="grouplist"><left>%d</left><top>140</top><width>%d</width><height>45</height><orientation>horizontal</orientation><align>center</align>'
            '<itemgap>8</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible>%s%s%s%s</control>') % (
        COL, p.WIDTH - 2 * PAD - 2 * COL, u.has(key + 'dn'), grey('', u.P(key + 'dn')),
        grey('<visible>%s</visible>' % u.has(key + 'yd'), '·'),
        grey('<visible>%s</visible>' % u.neg(rz), u.P(key + 'yd')),
        grey('<visible>%s</visible>' % rz, u.P(key + 'yd'), 'FFFF453A'))


RED = 'FFFF453A'


def _live_tag(p, key, x, y, w, extra=''):
    """A red dot and "LIVE" centred in the box (the dot is a drawn circle: the font has no bullet), then `extra` in grey after it."""
    dot = p.image(0, 13, 14, 14, p.MEDIA + 'avatar_s.png', RED, '<aspectratio>stretch</aspectratio>')
    label = lambda value, color: ('<control type="label"><width>auto</width><height>40</height><font>p_cap</font><textcolor>%s</textcolor><aligny>center</aligny>'
                                  '<scroll>false</scroll><label>%s</label></control>') % (color, value)
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>40</height><orientation>horizontal</orientation><align>center</align>'
            '<itemgap>8</itemgap><usecontrolcoords>true</usecontrolcoords>%s%s%s</control>') % (x, y, w, dot, label('LIVE', RED), (label(extra, p.GREY) if extra else ''))


# Round-5 mockup of 2026-12-08 (docs/design/watch-and-live-now-redesign-mockups.html), px of its 340 px phone x 3.176 = skin units.
PAD2 = 44                                  # 14 px: the cards' side margin
MID_W = 292                                # 92 px: the score column
CREST, CREST_Y = 89, 29                    # 28 px
NAME_Y2, NAME_H2, REC_Y2, REC_H2 = 128, 42, 173, 36
LIVE_Y, SCORE_Y2, SCORE_H2, CLOCK_Y, BAR_Y, BAR_W, BAR_H = 22, 56, 80, 138, 188, 165, 10
PG0 = 9800                                 # the progress bars (setPercent from the page's script: Kodi's bar cannot read a property)
HEADER_H = 132


def row_back(p, key, w, h, x):
    """status_ui.row_back with the mockup's hairline: it starts 14 px in from each side of the card instead of running edge to edge."""
    out = ''.join(p.image(x, 0, w, h, p.MEDIA + tex, p.SURFACE, '<visible>String.IsEqual(Window().Property(%spos),%s)</visible>' % (key, pos), border=43 if pos != 'mid' else '')
                  for pos, tex in (('only', 'row_only.png'), ('first', 'row_first.png'), ('mid', 'white.png'), ('last', 'row_last.png')))
    return out + p.image(x + PAD2, 0, w - 2 * PAD2, 3, p.MEDIA + 'white.png', '29EBEBF5',
                         '<visible>String.IsEqual(Window().Property(%spos),mid) | String.IsEqual(Window().Property(%spos),last)</visible>' % (key, key))


def league_header(p, g):
    """The league's name and its game count above its card, drawn on the first game of each league."""
    key = 'g.%d.' % g
    body = u.text(p, PAD2 + 13, 52, 700, 60, u.P(key + 'gn'), 'p_state_title', p.WHITE, 'left')
    body += u.text(p, p.WIDTH - PAD2 - 13 - 400, 58, 400, 50, u.P(key + 'gc'), 'p_sub', p.GREY, 'right')
    return u.group(p, HEADER_H, body, u.has(key + 'gn'))


def head_row(p, g):
    """One live game (owner-approved mockup, 2026-12-08, round 5): each team's crest, one-line name and record, stacked and centred; in the middle a red LIVE tag, the
    score (one size down for three digits), the clock and a thin bar of how much of the game is played. A race or tournament is one centred stack (its logo, name
    and "LIVE · Qualifying"). The league's header sits above its first game."""
    P, key = u.P, 'g.%d.' % g
    width, h = p.WIDTH - 2 * PAD2, ROW_H
    colw = (width - MID_W) // 2
    mid = PAD2 + colw
    both = u.has(key + 'h.name')
    team = row_back(p, key, width, h, PAD2)
    for t, x in (('a', PAD2), ('h', mid + MID_W)):
        k = key + t + '.'
        lx = x + (colw - CREST) // 2
        team += p.image(lx, CREST_Y, CREST, CREST, P(k + 'crest'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(k + 'crest'))
        team += p.image(lx + 22, CREST_Y + 22, CREST - 44, CREST - 44, p.MEDIA + 'ring_20.png', 'FF8E8E93', '<visible>%s</visible>' % u.neg(u.has(k + 'crest')))
        team += u.text(p, x, NAME_Y2, colw, NAME_H2, P(k + 'short'), 'p_foot_b', p.WHITE, 'center')
        team += u.text(p, x, REC_Y2, colw, REC_H2, P(k + 'rec'), 'p_cap', p.GREY, 'center')
    half = 'String.IsEqual(Window().Property(%shalf),true)' % key
    team += '<control type="group"><visible>%s</visible>%s</control>' % (u.neg(half), _live_tag(p, key, mid, LIVE_Y, MID_W))
    team += u.text(p, mid, LIVE_Y, MID_W, 40, 'HALFTIME', 'p_cap', p.GREY, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % half, 1)
    wide = 'String.IsEqual(Window().Property(%swide),true)' % key
    cx, gap = mid + MID_W // 2, 28                      # the score is drawn as two numbers round a short bar: the condensed font has digits only (no dash)
    team += p.image(cx - 11, SCORE_Y2 + SCORE_H2 // 2 - 2, 22, 6, p.MEDIA + 'white.png', p.WHITE)
    for font, cond in (('p_score_m', u.neg(wide)), ('p_score_s', wide)):
        extra = '<scroll>false</scroll><visible>%s</visible>' % cond
        team += u.text(p, mid, SCORE_Y2, MID_W // 2 - gap, SCORE_H2, P(key + 'a.score'), font, p.WHITE, 'right').replace('<scroll>false</scroll>', extra, 1)
        team += u.text(p, cx + gap, SCORE_Y2, MID_W // 2 - gap, SCORE_H2, P(key + 'h.score'), font, p.WHITE, 'left').replace('<scroll>false</scroll>', extra, 1)
    team += u.text(p, mid, CLOCK_Y, MID_W, 40, P(key + 'clock'), 'p_cap', p.GREY, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % u.neg(half), 1)
    team += ('<control type="group"><visible>%s</visible>%s</control>' % (u.has(key + 'pg'), u.id_bar(p, PG0 + g, mid + (MID_W - BAR_W) // 2, BAR_Y, BAR_W, BAR_H, 'FF0A84FF', '33EBEBF5', 'white.png')))
    event = row_back(p, key, width, h, PAD2)
    lx = PAD2 + (width - CREST) // 2
    event += p.image(lx, CREST_Y, CREST, CREST, P(key + 'el'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'el'))
    event += p.image(lx + 22, CREST_Y + 22, CREST - 44, CREST - 44, p.MEDIA + 'ring_20.png', 'FF8E8E93', '<visible>%s</visible>' % u.neg(u.has(key + 'el')))
    event += u.text(p, PAD2 + 20, NAME_Y2, width - 40, NAME_H2, P(key + 'et'), 'p_foot_b', p.WHITE, 'center')
    event += _live_tag(p, key, PAD2, REC_Y2, width, '\u00b7 ' + '$INFO[Window().Property(%sclock)]' % key)
    body = u.group(p, h, team, both) + u.group(p, h, event, u.neg(both)) + u.tap(p, CARD0 + g - 1, PAD2, 0, width, h)
    return league_header(p, g) + u.group(p, h, body, u.has(key + 'a.name'))


def fill_bars(page, props):
    """Set each row's progress bar to the share of its game played (the window's script calls this after it sets the properties). Never raises."""
    for g in range(1, GAMES + 1):
        try:
            value = props.get('g.%d.pg' % g)
            page.getControl(PG0 + g).setPercent(float(value) if value else 0.0)
        except Exception:
            pass


def chip_id(rows, n):
    return CHIP0 + (rows - 1) * CHIP_IDS + n


def chips_block(p, rows):
    S = p.SIDE
    out = ''
    for n in range(CHIPS):
        r, c = divmod(n, CHIPS_PER_ROW)
        if r >= rows:
            break
        key = 'chip.%d' % n
        on = 'String.IsEqual(Window().Property(%s.on),true)' % key
        x, y = S + c * (CHIP_W + CHIP_GAP), r * CHIP_ROW + (CHIP_ROW - CHIP_H) // 2
        chip = (p.image(x, y, CHIP_W, CHIP_H, p.MEDIA + 'pill_96.png', p.WHITE, '<visible>%s</visible>' % on, border=45) +
                p.image(x, y, CHIP_W, CHIP_H, p.MEDIA + 'pill_96.png', p.SURFACE, '<visible>%s</visible>' % u.neg(on), border=45) +
                u.text(p, x, y, CHIP_W, CHIP_H, u.P(key), 'p_pill', 'FF000000', 'center').replace(
                    '<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % on, 1) +
                u.text(p, x, y, CHIP_W, CHIP_H, u.P(key), 'p_pill', p.WHITE, 'center').replace(
                    '<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % u.neg(on), 1) +
                '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus /><texturenofocus /></control>' % (chip_id(rows, n), x, r * CHIP_ROW, CHIP_W, CHIP_ROW))
        out += '<control type="group"><visible>%s</visible>%s</control>' % (u.has(key), chip)
    return out


def empty_state(p):
    """Nothing live (owner-approved mockup, 2026-12-08, third phone): a tile with the ball, what is empty and what happens next, then the next games under "STARTING SOON"."""
    S, W, P = p.SIDE, p.WIDTH, u.P
    w = W - 2 * S
    out = u.card(p, (W - 216) // 2, 432, 216, 216)
    out += p.icon((W - 100) // 2, 490, 100, 'basketball.png', p.GREY)
    out += u.text(p, S, 682, w, 90, P('none.title'), 'p_h2', p.WHITE, 'center')
    out += p.label(S + 60, 782, w - 120, 150, P('none.text'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    out += '<control type="group"><visible>%s</visible>%s</control>' % (u.has('u.1.title'), soon(p))
    return out


def soon(p):
    """"STARTING SOON" and a card of the next games: crest, "Lakers at Suns", the league, and the time at the right."""
    P, width = u.P, p.WIDTH - 2 * PAD2
    rows = u.text(p, PAD2 + 13, 1075, 600, 60, 'STARTING SOON', 'p_foot_b', p.GREY, 'left')
    for n in range(1, SOON + 1):
        key, top = 'u.%d.' % n, 1160 + (n - 1) * 203
        row = u.row_back(p, key, width, 203, PAD2).replace('<top>0</top>', '<top>%d</top>' % top)
        crest = p.image(PAD2 + 44, top + 50, 102, 102, P(key + 'crest'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(key + 'crest'))
        crest += p.image(PAD2 + 44 + 31, top + 81, 40, 40, p.MEDIA + 'ring_20.png', 'FF8E8E93', '<visible>%s</visible>' % u.neg(u.has(key + 'crest')))
        crest += u.text(p, PAD2 + 174, top + 34, width - 174 - 330, 78, P(key + 'title'), 'p_h3', p.WHITE, 'left')
        crest += u.text(p, PAD2 + 174, top + 112, width - 174 - 330, 50, P(key + 'sub'), 'p_foot', p.GREY, 'left')
        crest += u.text(p, p.WIDTH - PAD2 - 44 - 300, top, 300, 203, P(key + 'time'), 'p_sub', p.GREY, 'right')
        rows += '<control type="group"><visible>%s</visible>%s%s</control>' % (u.has(key + 'title'), row, crest)
    return rows


def page(p):
    S, W = p.SIDE, p.WIDTH
    w = W - 2 * S
    P = u.P
    ok, none, bad = ('String.IsEqual(Window().Property(state),%s)' % s for s in ('ok', 'none', 'error'))
    head = p.backdrop() + p.nav_button(BACK, S, 36, 'chevron-left.png', t('Close'))
    # No refresh button: ESPN's answer is kept fresh by the service (sports_data loop), so nothing needs refreshing by hand (owner, build 619)
    head += u.text(p, PAD2, 160, w, 110, t('Live Now'), 'p_large') + u.text(p, PAD2, 268, w, 56, P('sub'), 'p_sub', p.GREY)
    items = ''   # no league chips on Live Now (owner, 2026-11-20): the cards start under the subtitle
    for g in range(1, GAMES + 1):
        items += head_row(p, g)
    items += u.group(p, 150, u.text(p, S, 0, w, 150, P('more'), 'p_sub', p.GREY, 'center'), u.has('more'))
    items += u.group(p, 360, '', 'true')
    listing = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
               '<usecontrolcoords>true</usecontrolcoords><visible>%s</visible>%s</control>') % (LIST, TOP, W, ok, items)

    def message(cond, key, glyph, tint, bg, button_id, button_w=340):
        out = p.image((W - 161) // 2, 640, 161, 161, p.MEDIA + 'pill_150.png', bg)
        out += p.icon((W - 80) // 2, 680, 80, glyph, tint)
        out += u.text(p, S, 840, w, 80, P(key + '.title'), 'p_h3', p.WHITE, 'center')
        out += p.label(S + 60, 930, w - 120, 130, P(key + '.text'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
        out += p.pill_button(button_id, (W - button_w) // 2, 1090, button_w, 134, P(key + '.button'), [('', 'noop')], 'primary')
        return '<control type="group"><visible>%s</visible>%s</control>' % (cond, out)
    nothing = '<control type="group"><visible>%s</visible>%s</control>' % (none, empty_state(p))
    failed = message(bad, 'err', 'triangle-exclamation.png', 'FFFF9F0A', '2EFF9F0A', RETRY)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports Live Now: approved boards 6-9, option B (DEC-055) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (BACK, head + listing + nothing + failed))


def files(p):
    return {p.FOLDER + '/' + WINDOW: page(p).encode()}

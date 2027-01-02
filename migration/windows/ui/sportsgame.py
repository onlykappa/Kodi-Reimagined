"""Windows-only desktop Sports > game page (1080i/IOSSportsGame.xml) for the 1920x1080 canvas.

Approved board 2026-12-17 (windows-sports-game-page-round-3.html): two columns. Left: the score card (each team's logo centred over its name and record, the start time or the
score between them), the action (Play best source / Play anyway / finding), then the sources, best first ("Best" and "Also good"), or, with none, "No source for this game yet" with
Remind me and Look again, or, for a game that has not started, "This game has not started" with Remind me. Right: the game's own tabs (Stats, Play-By-Play, Standings) and rows,
the same shared controls as the phone page drawn at 80 % so they fit the pane, with a visible scroll bar. Round Refresh (9002) at the top. No pills, no phone-shaped sheet.

The page script (sports_game.py) and the shared properties and ids are untouched: BACK 9001, REFRESH 9002, RETRY 9003, SEARCH_RETRY 9004, AUTO 9005, REMIND 9006,
AUTO_SLOW 9007, REMIND_ON 9008, MORE 9012, LIST 9300, a source row 50000 + n (opens "what was checked"), its round play button 51000 + n, the tabs 9021-9023, the quarter chips
9031-9035. A missing logo is a round badge with the team's letters (avatar_s.png), never an empty box.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import status_ui as u
import sports_game_page as page
import sports_game_feed_page as feed_page

W, H = 1920, 1080
M = 72
LW = 880                          # the left column's content width (x 72 to 952)
RX = 1040                         # the right pane's left edge
RZ = 0.80                         # the shared feed controls (drawn for a 1080 column) are zoomed to this
TOP = 130
LIST, LEFT_BAR, RIGHT_LIST, RIGHT_BAR = page.LIST, 9398, 9301, 9399
PLAY_SOURCE = 51000               # sports_game.PLAY_SOURCE
ROW_H = 104
SOURCE_SLOTS = page.SLOTS
BLUE = 'FF0A84FF'
CARD_H = 300   # the whole left column (card, Play, three sources, Show all) must fit the 950 px under the header with no scrolling: Show all sat cut off at the bottom
SHOWN = 'String.IsEqual(Window().Property(%s),%s)'
STATE = lambda value: SHOWN % ('state', value)
LIVE = u.has('game.live')
NOT_LIVE = u.neg(LIVE)
EVENT = SHOWN % ('event', 'true')
TEAMS = u.neg(EVENT)


def grp(height, body, cond='true', width=None):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (width or (M + LW), height, cond, body)


def button(ident, x, y, w, h, label, primary=True, cond='', glyph='', extra=''):
    """A desktop capsule: white with black text (primary) or frosted with white text; a faint ring while focused. The label is centred; the glyph, if any, sits before it."""
    tex, tint, ink = ('pill_96.png', p.WHITE, 'FF000000') if primary else ('pill_96.png', '2EEBEBF5', p.WHITE)
    fit = min(48, h // 2)   # a border over half the height (pill_96 at 76 px) leaves a negative middle and draws a band through the label
    body = p.image(0, 0, w, h, p.MEDIA + tex, tint, border=fit)
    body += p.image(-3, -3, w + 6, h + 6, p.MEDIA + 'pill_96.png', '66FFFFFF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=min(48, (h + 6) // 2))
    body += u.text(p, 0, 0, w, h, label, 'wd_button', ink, 'center')
    if glyph:
        body += p.icon(w // 2 - 130, (h - 36) // 2, 36, glyph, ink)
    body += '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>' % (ident, w, h, extra)
    vis = '<visible>%s</visible>' % cond if cond else ''
    return '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s%s</control>' % (x, y, w, h, vis, body)


def crest(prefix, cx, y, size):
    """A team's logo centred on cx (its name and record sit centred on the same x below it). No logo: a round badge with the letters."""
    gone = u.neg(u.has(prefix + '.crest'))
    left = cx - size // 2
    out = p.image(left, y, size, size, u.P(prefix + '.crest'), p.WHITE, '<aspectratio>keep</aspectratio><visible>%s</visible>' % u.has(prefix + '.crest'))
    out += p.image(left, y, size, size, p.MEDIA + 'avatar_s.png', '33EBEBF5', '<aspectratio>stretch</aspectratio><visible>%s</visible>' % gone)
    out += u.text(p, left, y, size, size, u.P(prefix + '.code'), 'wd_heading', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % gone, 1)
    return out


def team(side, cx):
    out = crest(side, cx, 26, 128)
    out += u.text(p, cx - 150, 166, 300, 44, u.P(side + '.name'), 'wd_action', p.WHITE, 'center')
    out += u.text(p, cx - 150, 212, 300, 36, u.P(side + '.record'), 'wd_caption', p.GREY, 'center')
    return out


def score_card():
    """The score card: both logos centred over their name and record, the time (upcoming) or the score and clock (live) between them."""
    cx_away, cx_home, mid = M + LW // 5, M + LW - LW // 5, M + LW // 2
    body = u.card(p, M, 0, LW, CARD_H - 20)
    teams = team('away', cx_away) + team('home', cx_home)
    teams += u.text(p, mid - 190, 56, 380, 80, u.P('clock'), 'wd_s_title', p.WHITE, 'center')
    teams += u.text(p, mid - 190, 140, 380, 40, u.P('when'), 'wd_body', p.GREY, 'center')
    teams += u.text(p, mid - 190, 12, 380, 34, '[COLOR FFFF453A][B]● LIVE[/B][/COLOR]', 'wd_caption', p.WHITE, 'center').replace('</control>', '<visible>%s</visible></control>' % LIVE, 1)
    event = crest('away', M + LW // 2, 14, 140)
    event += u.text(p, M + 40, 158, LW - 80, 50, u.P('away.name'), 'wd_heading', p.WHITE, 'center')
    event += u.text(p, M + 40, 206, LW - 80, 36, u.P('event.sub'), 'wd_caption', p.GREY, 'center')
    event += u.text(p, M + 40, 240, LW - 80, 34, u.P('clock'), 'wd_body', p.GREY, 'center')
    body += '<control type="group"><visible>%s</visible>%s</control>' % (TEAMS, teams) + '<control type="group"><visible>%s</visible>%s</control>' % (EVENT, event)
    return grp(CARD_H, body)


def action_area():
    play = button(page.AUTO, M, 8, LW, 96, 'Play best source', True, glyph='play.png') if False else button(page.AUTO, M, 8, LW, 96, '▶  Play best source', True)
    slow = button(page.AUTO_SLOW, M, 8, LW, 96, '▶  Play anyway', True)
    finding = (p.image(M, 8, LW, 96, p.MEDIA + 'pill_96.png', '2EEBEBF5', border=48) + u.text(p, M, 8, LW, 96, u.P('action.text'), 'wd_button', p.WHITE, 'center') +
               p.image(M + 40, 8 + 26, 44, 44, p.MEDIA + 'ring.png', p.ACCENT, '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'))
    out = grp(104, play, SHOWN % ('action', 'play') + ' + ' + LIVE) + grp(104, slow, SHOWN % ('action', 'slow') + ' + ' + LIVE) + grp(104, finding, SHOWN % ('action', 'finding') + ' + ' + LIVE)   # a game that has not started never offers a source
    out += grp(56, u.text(p, M, 0, LW, 46, u.P('action.note'), 'wd_caption', p.GREY, 'center'), u.has('action.note'))
    return out


def chip(x, y, w, text, tint, ink, cond):
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>40</height><visible>%s</visible>' % (x, y, w, cond) +
            page.capsule(p, 0, 0, w, 40, tint) + u.text(p, 0, 0, w, 40, text, 'wd_caption', ink, 'center') + '</control>')


SHOW_ALL, CLOSE_ALL, ALL_LIST, ALL_BAR = 9013, 9014, 9410, 9411
SCROLL_PLAY = 51100              # sports_game.SCROLL_PLAY
ALL = 'allsources'


def source_row(n, row_id, play_id, cond='', x0=M, w=LW):
    """One source (owner-approved board windows-sports-sources-round-3b.html, 2026-12-17): its picture size with a green HD only when the stream really is 720p or more
    (source.N.hd), a small grey "N watching" under it when the count is known, the connection speed (signal bars and Mb/s, or "Measuring speed..." until it is measured),
    Best / Also good, a round play button. A row that did not start is dimmed."""
    key = 'source.%d.' % n
    is_ = lambda value: SHOWN % (key + 'pill', value)
    ready, checking, waiting, dead = is_('ready'), is_('checking'), is_('waiting'), is_('dead')
    best = SHOWN % (key + 'best', 'true')
    b = p.image(x0, 4, w, ROW_H - 8, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
    b += u.tap(p, row_id, x0, 0, w, ROW_H)
    title = ('<control type="grouplist"><left>%d</left><top>%d</top><width>322</width><height>44</height><orientation>horizontal</orientation><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible>'
             '<control type="label"><width max="260">auto</width><height>44</height><font>wd_action</font><textcolor>' + p.WHITE + '</textcolor><aligny>center</aligny><label>' + u.P(key + 'title') + '</label><scroll>false</scroll></control>'
             '<control type="label"><width>50</width><height>44</height><font>wd_button</font><textcolor>' + p.GREEN + '</textcolor><aligny>center</aligny><label>HD</label><scroll>false</scroll>'
             '<visible>' + u.has(key + 'hd') + '</visible></control></control>')
    # the picture size sits at the top with "N watching" under it, and is centred in the row when the count is not known (a lone title hung high)
    b += title % (x0 + 28, 12, u.has(key + 'watch')) + title % (x0 + 28, (ROW_H - 44) // 2, u.neg(u.has(key + 'watch')))
    b += u.text(p, x0 + 28, ROW_H - 44, 330, 34, u.P(key + 'watch'), 'wd_caption', p.GREY)   # room for "1,204 watching"; omitted when the count is not known
    sx = x0 + 350
    for level in (1, 2, 3):
        for i in range(3):
            lit = page.BAR_TONES[level] if i < level else '33EBEBF5'
            h = page.BAR_HEIGHTS[i] * 30 // 32
            b += page.upright(p, sx + i * 13, (ROW_H - 30) // 2 + 30 - h, 8, h, lit, '%s + String.IsEqual(Window().Property(%sbars),%d)' % (ready, key, level))
    b += u.text(p, sx + 52, 0, 200, ROW_H, u.P(key + 'speed'), 'wd_body', 'FFD1D1D6').replace('</control>', '<visible>%s</visible></control>' % ready, 1)
    b += u.text(p, sx, 0, 260, ROW_H, 'Measuring speed\u2026', 'wd_caption', p.GREY).replace('</control>', '<visible>[%s | %s]</visible></control>' % (checking, waiting), 1)
    b += u.text(p, sx, 0, 260, ROW_H, 'Did not start', 'wd_caption', p.GREY).replace('</control>', '<visible>%s</visible></control>' % dead, 1)
    right, disc = x0 + w - 24, 72
    cw = 140
    b += chip(right - disc - 16 - cw, (ROW_H - 38) // 2, cw, 'Best', 'FF16324F', p.ACCENT, '%s + %s' % (ready, best))
    b += chip(right - disc - 16 - cw, (ROW_H - 38) // 2, cw, 'Also good', 'FF3A3A3C', 'FFD1D1D6', '%s + !%s' % (ready, best))
    b += chip(right - disc - 16 - cw, (ROW_H - 38) // 2, cw, 'Checking\u2026', 'FF16324F', p.ACCENT, '[%s | %s]' % (checking, waiting))
    y = (ROW_H - disc) // 2
    b += p.image(right - disc, y, disc, disc, p.MEDIA + 'dot.png', '2EEBEBF5', '<visible>%s + !%s</visible>' % (ready, best))
    b += p.image(right - disc, y, disc, disc, p.MEDIA + 'dot.png', p.WHITE, '<visible>%s + %s</visible>' % (ready, best))
    b += p.image(right - disc + 26, y + 20, 26, 32, p.MEDIA + 'play.png', p.WHITE, '<visible>%s + !%s</visible>' % (ready, best), aspect='>keep')
    b += p.image(right - disc + 26, y + 20, 26, 32, p.MEDIA + 'play.png', 'FF000000', '<visible>%s + %s</visible>' % (ready, best), aspect='>keep')
    b += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus colordiffuse="4DFFFFFF">%sdot.png</texturefocus>'
          '<texturenofocus /><visible>%s</visible><onleft>%d</onleft></control>') % (play_id, right - disc, y, disc, disc, p.MEDIA, ready, row_id)
    b += '<animation effect="fade" start="100" end="55" time="0" condition="%s">Conditional</animation>' % dead
    node = ET.fromstring(grp(ROW_H, b, u.has(key + 'pill') + cond, width=x0 + w))
    row_btn = next(c for c in node.iter('control') if c.get('id') == str(row_id))
    ET.SubElement(row_btn, 'onright').text = str(play_id)
    return ET.tostring(node, encoding='unicode')


def sources_block():
    """Sources on the page: the three best, then "Show all N sources" (which opens the whole list over the page); the ones that did not start are noted under it."""
    head = u.text(p, M + 8, 14, 400, 50, 'Sources', 'wd_heading', p.WHITE) + u.text(p, M + 400, 18, LW - 400 - 8, 44, u.P('sources.head'), 'wd_body', 'FFAEAEB2', 'right')
    ready_live = STATE('ready') + ' + ' + LIVE
    out = grp(76, head, ready_live)
    track = p.image(M, 6, LW, 8, p.MEDIA + 'white.png', '33EBEBF5')
    fills = ''.join(p.image(M, 6, max(16, LW * n // 10), 8, p.MEDIA + 'white.png', p.ACCENT,
                            '<visible>%s + %s + !%s</visible>' % (STATE('ready'), SHOWN % ('sources.bar', n), SHOWN % ('sources.bar.done', 'true'))) for n in range(1, 11))
    out += grp(18, track + fills, ready_live + ' + ' + u.has('sources.bar'))
    out += ''.join(source_row(n, page.SOURCE + n, PLAY_SOURCE + n, ' + ' + LIVE) for n in range(3))
    show = button(SHOW_ALL, M, 4, LW, 76, u.P('sources.all'), False, extra='<onclick>SetProperty(%s,true)</onclick><onclick>SetFocus(%d)</onclick>' % (ALL, page.SCROLL_SOURCE))
    bar = p.image(M + LW // 2 - 150, 4 + 76 - 14, 300, 4, p.MEDIA + 'white.png', 'FF4EA1FF', '<visible>Control.HasFocus(%d)</visible>' % SHOW_ALL)
    arrow = u.text(p, M + LW - 90, 4, 60, 76, '\u203a', 'wd_heading', p.WHITE, 'center').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>Control.HasFocus(%d)</visible>' % SHOW_ALL, 1)
    out += grp(84, show + bar + arrow, u.has('sources.all') + ' + ' + LIVE)
    out += grp(50, u.text(p, M, 0, LW, 40, u.P('more.text'), 'wd_caption', p.GREY, 'center'), u.has('more.text') + ' + ' + u.has('sources.all') + ' + ' + LIVE)
    return out


def all_sources_overlay():
    """"Show all N sources": a centred pop-up over the dimmed game page (owner-approved board 2026-12-17, section 2b). The page behind never changes size. Title, "N found . N work .
    best first", Close at the top right, every source at full row size; its own visible scroll bar only when there are more than fit. Back or Close dismisses it."""
    cw, ch = 1200, 940
    cx, cy = (W - cw) // 2, (H - ch) // 2
    x0, w = cx + 40, cw - 80
    rows = ''.join(source_row(n, page.SCROLL_SOURCE + n, SCROLL_PLAY + n, '', x0, w) for n in range(SOURCE_SLOTS))
    rows += grp(80, u.link(p, page.MORE, x0, 0, w, 80, u.P('more.text'), 'center', 'wd_body'), u.has('more.text'), width=x0 + w)
    panel = u.card(p, cx, cy, cw, ch, p.SURFACE)
    panel += u.text(p, x0, cy + 28, 600, 56, 'All sources', 'wd_heading', p.WHITE)
    panel += u.text(p, x0, cy + 84, 800, 36, '%s \u00b7 best first' % u.P('sources.head'), 'wd_caption', p.GREY)
    panel += button(CLOSE_ALL, cx + cw - 40 - 150, cy + 28, 150, 64, 'Close', False, extra='<onclick>ClearProperty(%s)</onclick>' % ALL)
    list_top, list_h = cy + 140, ch - 160
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
           '<usecontrolcoords>true</usecontrolcoords><pagecontrol>%d</pagecontrol><scrolltime tween="cubic" easing="out">200</scrolltime>%s</control>') % (
               ALL_LIST, list_top, cx + cw - 20, list_h, ALL_BAR, rows)
    tex = lambda tag, colour: '<%s colordiffuse="%s">special://skin/extras/portrait/white.png</%s>' % (tag, colour, tag)
    bar_xml = ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>%s%s%s<textureslidernib /><textureslidernibfocus />'
               '<onup>%d</onup><onleft>%d</onleft><orientation>vertical</orientation><showonepage>false</showonepage></control>'
               % (ALL_BAR, cx + cw - 22, list_top, list_h, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'), ALL_LIST, ALL_LIST))
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', 'E6000000')
    return '<control type="group"><visible>%s</visible>%s%s%s%s</control>' % (u.has(ALL), dim, panel, lst, bar_xml)


def empty_block():
    """No source yet. A game that has not started: the plain words and Remind me (it moves to Live Now at its start). A live game: "No source for this game yet" and Look again."""
    soon = '[%s | %s | %s] + %s' % (STATE('empty'), STATE('ready'), STATE('searching'), NOT_LIVE)   # not started: the same plain page whatever the sources say
    live = STATE('empty') + ' + ' + LIVE
    out = grp(120, u.text(p, M, 36, LW, 56, 'This game has not started', 'wd_heading', p.WHITE, 'center'), soon)
    out += grp(110, u.text(p, M + 40, 0, LW - 80, 40, 'It moves to Live Now at the start time.', 'wd_body', p.GREY, 'center') +
               u.text(p, M + 40, 44, LW - 80, 40, 'Sources usually appear about an hour before the start.', 'wd_body', p.GREY, 'center'), soon)
    out += grp(120, button(page.REMIND, M + (LW - 420) // 2, 8, 420, 96, 'Remind me', True, u.neg(u.has('remind.on'))) +
               button(page.REMIND_ON, M + (LW - 420) // 2, 8, 420, 96, 'Reminder on', False, u.has('remind.on')), soon)
    out += grp(60, u.text(p, M + 40, 0, LW - 80, 46, u.P('remind.note'), 'wd_caption', p.GREY, 'center'), soon + ' + ' + u.has('remind.note'))
    out += grp(120, u.text(p, M, 36, LW, 56, 'No source for this game yet', 'wd_heading', p.WHITE, 'center'), live)
    out += grp(110, u.text(p, M + 40, 0, LW - 80, 40, 'They usually appear close to the start of the game.', 'wd_body', p.GREY, 'center') +
               u.text(p, M + 40, 44, LW - 80, 40, u.P('checked'), 'wd_caption', p.GREY, 'center'), live)
    out += grp(120, button(page.SEARCH_RETRY, M + (LW - 420) // 2, 8, 420, 96, 'Look again', True), live)
    searching = u.card(p, M, 0, LW, 150) + u.text(p, M, 28, LW, 50, 'Looking for sources', 'wd_heading', p.WHITE, 'center') + \
        u.text(p, M, 82, LW, 40, 'This usually takes a few seconds. They appear here as they are found.', 'wd_body', p.GREY, 'center')
    out += grp(170, searching, STATE('searching') + ' + ' + LIVE)
    err = u.text(p, M, 20, LW, 56, u.P('error.title'), 'wd_heading', p.WHITE, 'center') + button(page.RETRY, M + (LW - 420) // 2, 100, 420, 96, 'Try again', True)
    out += grp(240, err, u.has('error.title'))
    out += grp(90, u.text(p, M + 20, 10, LW - 40, 70, u.P('play.error'), 'wd_body', p.GREY, 'center'), u.has('play.error'))
    return out


def left_column():
    return score_card() + action_area() + sources_block() + empty_block()   # no end spacer: with 'N more did not start' under Show all it pushed the column 54 px past the window and it sat scrolled


def right_column(p_):
    """The shared feed controls (tabs, quarter chips, rows, the F1 map), exactly as the phone page draws them in a 1080 column, scaled to fit the pane."""
    content = feed_page.map_card(p) + u.group(p, 130, feed_page.tabs(p), 'true')
    content += u.group(p, feed_page.QTR_H, feed_page.quarters(p), u.has('qtr.on')) + feed_page.feed_slots(p)
    content += u.group(p, 220, '<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /></control>' % page.END_STOP)
    height = int((H - TOP - 10) / RZ)
    left = RX - int(feed_page.SIDE * RZ)
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>0</top><width>1080</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
           '<usecontrolcoords>true</usecontrolcoords><pagecontrol>%d</pagecontrol><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>') % (RIGHT_LIST, height, RIGHT_BAR, content)
    return ('<control type="group"><left>%d</left><top>%d</top><width>1080</width><height>%d</height>%s'
            '<animation effect="zoom" start="%d" end="%d" time="0" center="%d,%d" condition="true">Conditional</animation></control>') % (left, TOP, height, lst, RZ * 100, RZ * 100, left, TOP)


def bar(ident, x, list_id):
    tex = lambda tag, colour: '<%s colordiffuse="%s">special://skin/extras/portrait/white.png</%s>' % (tag, colour, tag)
    return ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>%s%s%s<textureslidernib /><textureslidernibfocus />'
            '<onup>%d</onup><onleft>%d</onleft><orientation>vertical</orientation><showonepage>false</showonepage></control>'
            % (ident, x, TOP, H - TOP - 20, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF'), list_id, list_id))


def header():
    title = ('<control type="label"><left>%d</left><top>20</top><width>%d</width><height>54</height><font>wd_action</font><textcolor>%s</textcolor><aligny>center</aligny>'
             '<label>[B]%s[/B]</label><scroll>false</scroll><visible>%s</visible></control>')
    out = p.nav_button(page.BACK, M - 10 + 18, 16, 'chevron-left.png', 'noop')
    out += title % (M + 100, 760, p.WHITE, '$INFO[Window().Property(away.name)] v $INFO[Window().Property(home.name)]', TEAMS + ' + ' + u.has('home.name'))
    out += title % (M + 100, 760, p.WHITE, '$INFO[Window().Property(away.name)]', EVENT)
    out += u.text(p, M + 100, 72, 760, 36, u.P('info.title'), 'wd_caption', p.GREY)
    out += p.nav_button(page.REFRESH, M + LW - 150 + 18, 16, p.MEDIA + 'hdr_refresh.png', 'noop', glyph_size=52)
    return out


def sheet():
    """What was checked for one source, over the page (opened from a row, closed with Close or Back): the four checks, the connection speed and, when known, how many are
    watching, then Play this source and Check again. A desktop-sized panel; the ids and sheet.* properties are the page script's."""
    pw, ph = 860, 900
    x0, y0 = (W - pw) // 2, 90
    body = ('<control type="button" id="%d"><width>%d</width><height>%d</height><texturefocus colordiffuse="B3000000">%swhite.png</texturefocus>'
            '<texturenofocus colordiffuse="B3000000">%swhite.png</texturenofocus></control>' % (page.SHEET_DIM, W, H, p.MEDIA, p.MEDIA))
    body += u.card(p, x0, y0, pw, ph, p.SURFACE)
    body += u.text(p, x0 + 40, y0 + 28, pw - 260, 56, u.P('sheet.title'), 'wd_heading', p.WHITE)
    body += u.text(p, x0 + 40, y0 + 86, pw - 80, 36, u.P('sheet.when'), 'wd_caption', p.GREY)
    body += button(page.SHEET_CLOSE, x0 + pw - 40 - 150, y0 + 28, 150, 64, 'Close', False)
    rowh = 74
    for n in range(4):
        k, y = 'sheet.%d.' % n, y0 + 150 + n * rowh
        body += p.image(x0 + 40, y, pw - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
        for tone, glyph, color in (('ok', 'circle-check.png', p.GREEN), ('warn', 'triangle-exclamation.png', 'FFFF9F0A'), ('bad', 'circle-xmark.png', 'FFFF453A'), ('none', 'circle-minus.png', p.GREY)):
            body += u.glyph(p, x0 + 48, y + 20, 34, p.ICONS + glyph, color, '<visible>String.IsEqual(Window().Property(%stone),%s)</visible>' % (k, tone))
        body += u.text(p, x0 + 100, y, 320, rowh, u.P(k + 'label'), 'wd_body', p.WHITE)
        body += u.text(p, x0 + 400, y, pw - 440, rowh, u.P(k + 'value'), 'wd_body', p.GREY, 'right')
    y = y0 + 150 + 4 * rowh
    body += p.image(x0 + 40, y, pw - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5')
    body += u.text(p, x0 + 100, y, 320, rowh, 'Connection speed', 'wd_body', p.WHITE) + u.text(p, x0 + 400, y, pw - 440, rowh, u.P('sheet.speed'), 'wd_body', p.GREY, 'right').replace('<label>', '<label>', 1)
    body += u.text(p, x0 + 400, y, pw - 440, rowh, '\u2013', 'wd_body', p.GREY, 'right').replace('</control>', '<visible>%s</visible></control>' % u.neg(u.has('sheet.speed')), 1)
    y += rowh
    body += p.image(x0 + 40, y, pw - 80, 2, p.MEDIA + 'white.png', '1FEBEBF5', '<visible>%s</visible>' % u.has('sheet.watch'))
    body += u.text(p, x0 + 100, y, 320, rowh, 'Watching now', 'wd_body', p.WHITE).replace('</control>', '<visible>%s</visible></control>' % u.has('sheet.watch'), 1)
    body += u.text(p, x0 + 400, y, pw - 440, rowh, u.P('sheet.watch'), 'wd_body', p.GREY, 'right').replace('</control>', '<visible>%s</visible></control>' % u.has('sheet.watch'), 1)
    y = y0 + 150 + 6 * rowh + 20
    body += u.text(p, x0 + 40, y, pw - 80, 70, u.P('sheet.note'), 'wd_caption', p.GREY, 'center')
    body += button(page.SHEET_PLAY, x0 + (pw - 460) // 2, y + 76, 460, 90, '\u25B6  Play this source', True,
                   extra='<onup>%d</onup><ondown>%d</ondown>' % (page.SHEET_CLOSE, page.SHEET_AGAIN))
    body += u.link(p, page.SHEET_AGAIN, x0 + (pw - 460) // 2, y + 176, 460, 70, 'Check again', 'center', 'wd_body')
    return '<control type="group"><visible>%s</visible>%s</control>' % (u.has('sheet.on'), body)


def navigation(root):
    ids = {c.get('id'): c for c in root.iter('control') if c.get('id')}

    def put(ident, tag, target, cond=None):
        node = ids.get(str(ident))
        if node is not None and str(target) in ids:
            extra = ET.SubElement(node, tag)
            if cond:
                extra.set('condition', cond)
            extra.text = str(target)
    put(page.BACK, 'onright', page.REFRESH)
    put(page.REFRESH, 'onleft', page.BACK)
    for rows, plays, count in ((page.SOURCE, PLAY_SOURCE, 3), (page.SCROLL_SOURCE, SCROLL_PLAY, SOURCE_SLOTS)):
        for n in range(count):   # a button inside a group of a grouplist does not find the next row by itself (PC #139): name Down and Up
            for m in range(n + 1, min(n + 4, count)):
                put(rows + n, 'ondown', rows + m, u.has('source.%d.pill' % m))
                put(plays + n, 'ondown', plays + m, u.has('source.%d.pill' % m))
            for m in range(n - 1, max(n - 4, -1), -1):
                put(rows + n, 'onup', rows + m, u.has('source.%d.pill' % m))
                put(plays + n, 'onup', plays + m, u.has('source.%d.pill' % m))
    for ident in (page.SOURCE + 2, PLAY_SOURCE + 2):
        put(ident, 'ondown', SHOW_ALL, u.has('sources.all'))
    put(SHOW_ALL, 'onup', page.SOURCE + 2)
    put(SHOW_ALL, 'onright', next(iter(feed_page.TAB_IDS.values())))
    put(CLOSE_ALL, 'ondown', page.SCROLL_SOURCE)
    for n in range(SOURCE_SLOTS):
        for ident in (page.SCROLL_SOURCE + n, SCROLL_PLAY + n):
            put(ident, 'ondown', ALL_BAR)
    put(page.SCROLL_SOURCE, 'onup', CLOSE_ALL)
    put(SCROLL_PLAY, 'onup', CLOSE_ALL)
    for n in range(SOURCE_SLOTS):
        for ident in (page.SCROLL_SOURCE + n, SCROLL_PLAY + n):
            put(ident, 'ondown', page.MORE, u.has('more.text') + ' + String.IsEmpty(Window().Property(source.%d.pill))' % (n + 1 if n + 1 < SOURCE_SLOTS else n))
    below = [page.AUTO, page.AUTO_SLOW, page.REMIND, page.REMIND_ON, page.SEARCH_RETRY, page.RETRY, page.SOURCE, SHOW_ALL]
    for top in (page.BACK, page.REFRESH):
        for target in below:
            put(top, 'ondown', target)
    for target in below[:6]:
        for first in (page.SOURCE,):
            put(target, 'ondown', first, u.has('source.0.pill'))
    put(page.SOURCE, 'onup', page.AUTO, SHOWN % ('action', 'play'))
    put(page.SOURCE, 'onup', page.AUTO_SLOW, SHOWN % ('action', 'slow'))
    put(page.SOURCE, 'onup', page.BACK)
    for ident in (page.AUTO, page.AUTO_SLOW, page.REMIND, page.REMIND_ON, page.SEARCH_RETRY, page.RETRY):
        put(ident, 'onup', page.BACK)
    for ident in (page.AUTO, page.AUTO_SLOW, page.REMIND, page.REMIND_ON, page.SEARCH_RETRY):
        put(ident, 'onright', next(iter(feed_page.TAB_IDS.values())))
    for n in range(3):
        put(PLAY_SOURCE + n, 'onright', next(iter(feed_page.TAB_IDS.values())))
    for tab in feed_page.TAB_IDS.values():
        put(tab, 'ondown', RIGHT_BAR)


def build():
    left = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords><pagecontrol>%d</pagecontrol><scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>') % (
                LIST, TOP, M + LW + 30, H - TOP, LEFT_BAR, left_column())
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + left + right_column(p) + header() + bar(LEFT_BAR, M + LW + 24, LIST) + bar(RIGHT_BAR, 1902, RIGHT_LIST) + all_sources_overlay() + sheet()
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Sports game page, Windows desktop (approved board 2026-12-17, round 3) -->\n'
            '<window><defaultcontrol always="false">%d</defaultcontrol><controls>%s</controls></window>') % (page.BACK, body)
    root = ET.fromstring(text)
    navigation(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')


def install(skin):
    (Path(skin) / '1080i' / page.WINDOW).write_text(build(), encoding='utf-8')
    return [page.WINDOW]

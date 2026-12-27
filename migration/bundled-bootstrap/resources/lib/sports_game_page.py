"""The game page (owner mockup page 6, 2026-11-19): the two teams on their colours, the time, Remind me / Play, Sources, Game info."""
import status_ui as u
import sports_hero as hero
import sports_game_feed_page as feed_page
from reimagined_words import t

WINDOW = 'IOSSportsGame.xml'
BACK, REFRESH, LIST, RETRY = 9001, 9002, 9300, 9003
SEARCH_RETRY = 9004
AUTO = 9005
REMIND, REMIND_ON = 9006, 9008      # Remind me / Reminder on (two buttons, one visible at a time) (board C of docs/design/sports-game-mockups.html)
INFO_OPEN = 9011                    # the "Game info" card (opens the game's Info / Standings page)
SHEET_DIM, SHEET_PLAY, SHEET_AGAIN, SHEET_CLOSE = 9070, 9071, 9072, 9073   # the tap-a-source sheet (docs/design/source-check-mockups.html board 4)
SOURCE, SLOTS = 50000, 24
SCROLL_LIST = 9400
SCROLL_SOURCE = 50100               # the same rows again inside the scrolling list (a long list: sources.scroll)
AUTO_SLOW = 9007                    # "Play anyway" (white) when nothing measured fast enough turned up
SCROLL_AFTER, SCROLL_ROWS = 4, 4    # more rows than this, shown all: the list scrolls inside a window of SCROLL_ROWS rows instead of filling the page
ROW_H = 140
MORE = 9012                         # "Show more sources" / "Show fewer" under the top three
# A stream row (approved streams mockup, docs/design/sports-streams-mockups.html, 2026-12-05): no grey boxes, hairlines between rows, the picture as the title (a small green HD
# from 720p), "214 watching" under it with speed bars before it (no Mb/s: sports_source_view), a slim round play button on the right. The filled one is the stream the big Play uses.
# Rows being checked are dim with a small spinner; rows not reached yet are soft placeholders. A value that is not known is not drawn.
BAR_W, BAR_GAP, BAR_HEIGHTS = 10, 5, (14, 23, 32)       # slim, fully rounded signal bars (owner, build 1046: the square green blocks looked cheap)
BAR_TONES = {3: 'FF30D158', 2: 'FFFF9F0A', 1: 'FFFF453A'}   # the policy's GREEN, ORANGE and RED (no extra yellow)
PLAY_D = 92                           # 34 pt
PILL_W = 640                    # the action capsule is centred and narrower than the cards (mockup page 6)
PILL_X = (1080 - PILL_W) // 2


def bar(p):
    """The source check's progress bar (docs/design/source-check-mockups.html): a pill, grey track filled in tenths, blue while checking and green when done.
    Round ends are circles (dot.png) with a flat piece between them, so the shape is the same at any length."""
    x0, w, h, y = p.SIDE + 4, 972 - 8, 8, 14   # a thin bar (3 pt), as the mockup draws it
    def pill(width, color, visible=''):
        extra = '<visible>%s</visible>' % visible if visible else ''
        return (p.image(x0, y, h, h, p.MEDIA + 'dot.png', color, extra) + p.image(x0 + h // 2, y, width - h, h, p.MEDIA + 'white.png', color, extra) +
                p.image(x0 + width - h, y, h, h, p.MEDIA + 'dot.png', color, extra))
    body = pill(w, 'FF3A3A3C')
    for n in range(1, 11):
        for done, color in ((False, p.ACCENT), (True, p.GREEN)):
            cond = 'String.IsEqual(Window().Property(sources.bar),%d) + %sString.IsEqual(Window().Property(sources.bar.done),true)' % (n, '' if done else '!')
            body += pill(max(h * 2, w * n // 10), color, cond)
    return body


def capsule(p, x, y, w, h, color, visible=''):
    """A flat rounded bar made of a dot at each end and a flat piece between them (the same shape at any length)."""
    extra = '<visible>%s</visible>' % visible if visible else ''
    return (p.image(x, y, h, h, p.MEDIA + 'dot.png', color, extra) + p.image(x + h // 2, y, w - h, h, p.MEDIA + 'white.png', color, extra) +
            p.image(x + w - h, y, h, h, p.MEDIA + 'dot.png', color, extra))


def upright(p, x, y, w, h, color, visible=''):
    """A rounded upright bar: a dot at the top and at the bottom with a flat piece between (the vertical twin of capsule)."""
    extra = '<visible>%s</visible>' % visible if visible else ''
    return (p.image(x, y, w, w, p.MEDIA + 'dot.png', color, extra) + p.image(x, y + w // 2, w, h - w, p.MEDIA + 'white.png', color, extra) +
            p.image(x, y + h - w, w, w, p.MEDIA + 'dot.png', color, extra))


def _row(p, n, ident, cond=''):
    """One stream row (slot n), tapped as control `ident`."""
    key = 'source.%d.' % n
    is_ = lambda value: 'String.IsEqual(Window().Property(%spill),%s)' % (key, value)
    ready, checking, waiting = is_('ready'), is_('checking'), is_('waiting')
    b = u.tap(p, ident, p.SIDE, 0, 972, ROW_H)
    b += p.image(p.SIDE, 0, 972, 3, p.MEDIA + 'white.png', '1FEBEBF5', '<visible>String.IsEqual(Window().Property(%spos),mid) | String.IsEqual(Window().Property(%spos),last)</visible>' % (key, key))
    # the title (the picture) with the small HD after it; dim while the stream is being checked
    for tint, when in ((p.WHITE, ready), (p.GREY, checking)):   # (not `cond`: that is this function's own argument, used for the row's visibility at the end)
        b += ('<control type="grouplist"><left>%d</left><top>20</top><width>620</width><height>66</height><orientation>horizontal</orientation><itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>'
              '<visible>%s</visible><control type="label"><width max="440">auto</width><height>66</height><font>p_h3</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label><scroll>false</scroll></control>'
              '<control type="label"><width>60</width><height>66</height><font>p_foot_b</font><textcolor>%s</textcolor><aligny>center</aligny><label>HD</label><scroll>false</scroll>'
              '<visible>!String.IsEmpty(Window().Property(%shd))</visible></control></control>') % (p.SIDE, when, tint, u.P(key + 'title'), p.GREEN, key)
    # under it: speed bars before the speed (only when a speed was measured), then "6.1 Mb/s · 214 watching"
    for level in (1, 2, 3):
        for i in range(3):
            lit = BAR_TONES[level] if i < level else '33EBEBF5'
            b += upright(p, p.SIDE + i * (BAR_W + BAR_GAP), 92 + 38 - BAR_HEIGHTS[i], BAR_W, BAR_HEIGHTS[i], lit,
                         '%s + String.IsEqual(Window().Property(%sbars),%d)' % (ready, key, level))
    no_bars = 'String.IsEqual(Window().Property(%sbars),0)' % key
    b += u.text(p, p.SIDE, 86, 700, 51, u.P(key + 'meta'), 'p_sub', p.GREY).replace('</control>', '<visible>%s + %s</visible></control>' % (ready, no_bars))
    b += u.text(p, p.SIDE + 3 * (BAR_W + BAR_GAP) + 14, 86, 640, 51, u.P(key + 'meta'), 'p_sub', p.GREY).replace('</control>', '<visible>%s + !%s</visible></control>' % (ready, no_bars))
    b += u.text(p, p.SIDE, 86, 700, 51, 'Checking\u2026', 'p_sub', p.GREY).replace('</control>', '<visible>%s</visible></control>' % checking)
    # not reached yet: soft placeholders where the title and the line will be
    b += capsule(p, p.SIDE, 40, 250, 28, '1FEBEBF5', waiting) + capsule(p, p.SIDE, 96, 420, 22, '1AEBEBF5', waiting)
    # the play slot: a soft filled disc (the best one solid white), a spinner while checking, a faint ring when not reached
    x, y = 1080 - p.SIDE - PLAY_D, (ROW_H - PLAY_D) // 2
    best = 'String.IsEqual(Window().Property(%sbest),true)' % key
    b += p.image(x, y, PLAY_D, PLAY_D, p.MEDIA + 'pill_96.png', '2EEBEBF5', '<visible>%s + !%s</visible>' % (ready, best), border=46)
    b += p.image(x + 31, y + 27, 32, 38, p.MEDIA + 'play.png', p.WHITE, '<visible>%s + !%s</visible>' % (ready, best), aspect='>keep')
    b += p.image(x, y, PLAY_D, PLAY_D, p.MEDIA + 'pill_96.png', p.WHITE, '<visible>%s + %s</visible>' % (ready, best), border=46)
    b += p.image(x + 31, y + 27, 32, 38, p.MEDIA + 'play.png', 'FF000000', '<visible>%s + %s</visible>' % (ready, best), aspect='>keep')
    b += p.image(x + 24, y + 24, 44, 44, p.MEDIA + 'ring.png', p.ACCENT, '<visible>%s</visible><animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>' % checking)
    b += p.image(x, y, PLAY_D, PLAY_D, p.MEDIA + 'hdr_ring.png', '2EEBEBF5', '<visible>%s</visible>' % waiting)
    return u.group(p, ROW_H, b, u.has(key + 'pill') + cond)


def _sources(p):
    """The stream rows: 24 slots in the page, or the same 24 inside a window of SCROLL_ROWS rows that scrolls (a long list that is shown all)."""
    plain = ''.join(_row(p, n, SOURCE + n, ' + String.IsEmpty(Window().Property(sources.scroll))') for n in range(SLOTS))   # direct children of the page's list: its rows add their own height
    scrolled = ''.join(_row(p, n, SCROLL_SOURCE + n) for n in range(SLOTS))
    box = ('<control type="grouplist" id="%d"><left>0</left><top>0</top><width>1080</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>'
           '<usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">200</scrolltime>%s</control>') % (SCROLL_LIST, SCROLL_ROWS * ROW_H, scrolled)
    return plain + u.group(p, SCROLL_ROWS * ROW_H, box, u.has('sources.scroll'))


def page(p):
    header = p.nav_button(BACK, 32, 5, 'chevron-left.png', 'noop')
    # No refresh button: ESPN's answer is kept fresh by the service (sports_data loop), so nothing needs refreshing by hand (owner, build 619)
    content = u.group(p, 134, header) + hero.hero(p)
    # The action under the teams (round-four mockup): a loading capsule while sources are found and checked one after another, and Play only once they are sorted.
    auto = p.pill_button(AUTO, p.SIDE, 27, 972, 128, t('Play'), [('', 'noop')], 'primary', 'play.png', inline=True)
    content += u.group(p, 182, auto, 'String.IsEqual(Window().Property(action),play)')
    slow = p.pill_button(AUTO_SLOW, p.SIDE, 27, 972, 128, t('Play anyway'), [('', 'noop')], 'primary', 'play.png', inline=True)   # nothing measured fast enough: white, with an orange "Slow" note under it
    content += u.group(p, 182, slow, 'String.IsEqual(Window().Property(action),slow)')
    loading = (p.image(p.SIDE, 27, 972, 128, p.MEDIA + 'glass_128.png', p.WHITE, border=64) + u.text(p, p.SIDE, 27, 972, 128, u.P('action.text'), 'p_btn', p.WHITE, 'center') +
               p.image(p.SIDE + 56, 27 + 42, 44, 44, p.MEDIA + 'ring.png', p.ACCENT, '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>'))
    content += u.group(p, 182, loading, 'String.IsEqual(Window().Property(action),finding)')
    content += u.group(p, 70, u.text(p, p.SIDE, 0, 972, 60, u.P('action.note'), 'p_sub', p.GREY, 'center'), u.has('action.note'))
    # No source yet and the game has not started: Remind me (white) or Reminder on (frosted); the line under says what happens next.
    no_source = 'String.IsEqual(Window().Property(state),empty) + String.IsEmpty(Window().Property(game.live))'
    remind = p.pill_button(REMIND, PILL_X, 27, PILL_W, 128, t('Remind me'), [('', 'noop')], 'primary', 'bell.png', inline=True)
    content += u.group(p, 182, remind, no_source + ' + String.IsEmpty(Window().Property(remind.on))')
    on = p.pill_button(REMIND_ON, PILL_X, 27, PILL_W, 128, t('Reminder on'), [('', 'noop')], 'glass', 'check.png', inline=True)
    content += u.group(p, 182, on, no_source + ' + !String.IsEmpty(Window().Property(remind.on))')
    content += u.group(p, 134, p.textbox(92, 0, 896, 120, u.P('remind.note'), 'p_sub', p.GREY).replace('<autoscroll>', '<align>center</align><autoscroll>'),
                       'String.IsEqual(Window().Property(state),empty) + !String.IsEmpty(Window().Property(remind.note))')
    heading = u.text(p, p.SIDE, 43, 700, 70, t('Sources'), 'p_h2') + u.text(p, p.SIDE + 520, 43, 452, 70, u.P('sources.head'), 'p_sub', p.GREY, 'right')   # "Checking..." / "Based on past plays"
    content += u.group(p, 134, heading, 'String.IsEqual(Window().Property(state),ready)')
    content += u.group(p, 36, bar(p), 'String.IsEqual(Window().Property(state),ready) + !String.IsEmpty(Window().Property(sources.bar))') + _sources(p)
    content += u.group(p, 118, u.link(p, MORE, 290, 0, 500, 118, u.P('more.text'), 'center'), u.has('more.text'))
    # No source yet: the note above says what Remind me does; "Check now" looks again (the big "None yet" card went with the redesign).
    # A live game with no stream: the plain words and one white button (approved streams mockup, frame 5).
    none_live = 'String.IsEqual(Window().Property(state),empty) + !String.IsEmpty(Window().Property(game.live))'
    content += u.group(p, 150, u.text(p, p.SIDE, 20, 972, 90, t('No streams yet'), 'p_h2', p.WHITE, 'center'), none_live)
    content += u.group(p, 150, p.textbox(92, 0, 896, 130, 'They usually appear close to the start of the game.\n' + u.P('checked'), 'p_sub', p.GREY).replace('<autoscroll>', '<align>center</align><autoscroll>'), none_live)
    content += u.group(p, 182, p.pill_button(SEARCH_RETRY, PILL_X, 27, PILL_W, 128, t('Check again'), [('', 'noop')], 'primary', inline=True), none_live)
    searching = u.card(p, p.SIDE, 0, 972, 180) + u.text(p, 97, 48, 886, 80, t('Searching for sources'), 'p_h3', align='center')
    content += u.group(p, 180, searching, 'String.IsEqual(Window().Property(state),searching)')
    error = p.textbox(108, 118, 864, 160, u.P('error.title'), 'p_h2').replace('<autoscroll>', '<align>center</align><autoscroll>')
    error += p.pill_button(RETRY, 270, 320, 540, 134, t('Try again'), [('', 'noop')], 'primary', extra='<visible>String.IsEqual(Window().Property(state),error)</visible>')
    content += u.group(p, 520, error, u.has('error.title'))
    content += u.group(p, 160, p.textbox(92, 21, 896, 120, u.P('play.error'), 'p_sub', p.GREY), u.has('play.error'))
    # ISSUE-510 (owner mockups 2026-11-28): the game's details are part of the page, under three plain text tabs (Stats, Play-By-Play, Standings), ending with its
    # information, the venue last: no "Game info" card, no second page.
    content += feed_page.map_card(p)
    content += u.group(p, 130, feed_page.tabs(p), 'true')
    content += u.group(p, feed_page.QTR_H, feed_page.quarters(p), u.has('qtr.on'))   # the Play-By-Play's quarter pills
    content += feed_page.feed_slots(p)
    # Kodi's group list scrolls to its very end when the LAST focusable control in it is focused (GUIControlGroupList.cpp: GUI_MSG_FOCUSED). The tabs were that control, so every tap
    # on Play-By-Play or Standings threw the page to the bottom (owner, 2026-11-29: "it sends me to the bottom"). A one-unit control at the foot of the page is the last one instead.
    content += u.group(p, 220, '<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /></control>' % END_STOP)
    body = p.backdrop()
    body += ('<control type="grouplist" id="%d"><top>0</top><width>1080</width><bottom>0</bottom>'
             '<orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'
             '<scrolltime tween="cubic" easing="out">220</scrolltime>%s</control>') % (LIST, content)
    body += p.tabbar('library')
    body += '<control type="group"><visible>%s</visible><top>0</top><left>0</left>%s</control>' % (u.has('sheet.on'), sheet(p))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="false">9001</defaultcontrol><controls>%s</controls></window>' % body


END_STOP = 9099   # the inert last control of the page (see page())


def sheet(p):
    """What was checked for one source, over the page: four checks, Play this source, Check again. Shown while the window property sheet.on is set."""
    W, S, M = p.WIDTH, p.SIDE, p.MEDIA
    w, H, top = W - 2 * S, 1230, p.HEIGHT - 1230
    on = u.has('sheet.on')
    body = ('<control type="button" id="%d"><width>%d</width><height>%d</height><texturefocus colordiffuse="99000000">%swhite.png</texturefocus>'
            '<texturenofocus colordiffuse="99000000">%swhite.png</texturenofocus></control>' % (SHEET_DIM, W, p.HEIGHT, M, M))
    body += p.image(0, top, W, H + 140, M + 'sheet_bg.png', p.SURFACE, border=102)
    body += p.image((W - 100) // 2, top + 22, 100, 14, M + 'dot.png', '4DFFFFFF', border=7)
    body += u.text(p, S, top + 60, w - 140, 80, u.P('sheet.title'), 'p_h2', p.WHITE, 'left')
    body += u.text(p, S, top + 142, w, 50, u.P('sheet.when'), 'p_sub', p.GREY, 'left')
    body += p.close_button(SHEET_CLOSE, W - S - 118, top + 40, navigation='<ondown>%d</ondown>' % SHEET_PLAY)
    body += p.image(S, top + 220, w, 4 * 116, M + 'round.png', p.SURFACE2, border=32)
    for n in range(4):
        k, y = 'sheet.%d.' % n, top + 220 + n * 116
        for tone, glyph, color in (('ok', 'circle-check.png', p.GREEN), ('warn', 'triangle-exclamation.png', 'FFFF9F0A'), ('bad', 'circle-xmark.png', 'FFFF453A'), ('none', 'circle-minus.png', p.GREY)):
            body += u.glyph(p, S + 32, y + 38, 40, p.ICONS + glyph, color, '<visible>String.IsEqual(Window().Property(%stone),%s)</visible>' % (k, tone))
        body += u.text(p, S + 100, y, 420, 116, u.P(k + 'label'), 'p_body', p.WHITE, 'left')
        body += u.text(p, S + 440, y, w - 440 - 32, 116, u.P(k + 'value'), 'p_sub', p.GREY, 'right')
    body += p.pill_button(SHEET_PLAY, PILL_X, top + 220 + 4 * 116 + 40, PILL_W, 128, t('Play this source'), [('', 'noop')], 'primary', 'play.png', inline=True,
                          extra='<onup>%d</onup><ondown>%d</ondown>' % (SHEET_CLOSE, SHEET_AGAIN))
    body += u.link(p, SHEET_AGAIN, PILL_X, top + 220 + 4 * 116 + 190, PILL_W, 118, t('Check again'), 'center', 'p_body')
    body += p.textbox(S + 20, top + 220 + 4 * 116 + 400, w - 40, 160, t('Working means the first seconds of video arrive at least as fast as they play.'), 'p_sub', p.GREY)
    body += p.textbox(S + 20, top + 220 + 4 * 116 + 316, w - 40, 100, u.P('sheet.note'), 'p_sub', p.GREY)
    return u.group(p, p.HEIGHT, '<control type="group"><top>0</top>%s</control>' % body, on)


def files(p):
    out = {p.FOLDER + '/' + WINDOW: page(p).encode()}
    out.update({'extras/portrait/' + name: data for name, data in hero.textures(p).items()})
    return out

"""The Live page, redesigned (owner-approved mockup docs/design/live-page-redesign-mockups.html, 2026-12-08; DEC-082 follow-up): IOSLive.xml.

Back, refresh and Edit, the title "Live" and "N of T channels · Updated …", then plain text tabs (For you · Local · Sports · News · More, a white line under the chosen one; no pills).
Kodi skin XML in portrait units, filled by live.py through window properties and list items.

Pages (property `tab`): foryou (Continue watching, Your channels, Local news, Sports on now, then a block per category), local (the area line and one list of news,
weather and community channels), cat (every channel of one category, two across; News and More).
Lists in a grouplist cannot change height, so a block is drawn in the few heights it can have (`n` = how many rows) and only the right one is visible.
Properties: state ('ok'|'empty'|'none'|'error'), title, sub, tab, sec.* (a block is drawn when its property is not empty), n.* (rows in a block), cat.K.title, local.*, err.*.
List items: label = channel, label2 = what is on (and the quality), art thumb = the channel's logo, art fanart = a picture of what is on (guide picture), properties
initials, bar (0-9 or ''), fav, times, next, kind ('header' | 'row') in the Local list.
A channel's picture: the guide's picture of what is on, else the logo centred on a neutral tile, else the initials on that tile. Never a flat coloured box.
"""
import status_ui as u

WINDOW = 'IOSLive.xml'
BACK, REFRESH, EDIT = 9001, 9002, 9003
RETRY, CHECK, ADD, CHOOSE, AREA, AREA2 = 9106, 9107, 9108, 9109, 9120, 9124
TABLIST = 9210                 # the tab row: one scrolling list (For you, Local, then every category that has channels)
TAB_W = 260
REFRESH_W, EDIT_W = 200, 240    # the longest words are the Italian Aggiorna (172) and the German Bearbeiten (205); Kodi draws a little wider still. Refresh ends 260 from the edge.
SEE_LOCAL, SEE_CAT0 = 9401, 9410      # See all links; SEE_CAT0 + k for the k-th category block
CONT, FAVS = 9501, 9502
LOC0 = 9503                    # 9503..9505: local rows, 1..3 rows
CAT0 = 9510                    # 9510..9516: one grid row of two per category block
LOCAL_ALL, CAT_ALL = 9530, 9531
CATS = ('news', 'movies', 'series', 'kids', 'docs', 'music', 'ent')   # the For you blocks after Local (live_view.SHOWN_CATS)
SIDE_W = 972                   # W - 2 * SIDE
TOP = 480                      # where the scrolling part starts (below the tab row)
CARD_W, GRID_W = 458, 486      # a grid card and the cell it sits in (two across 972)
ART_H = 258                    # 16:9
CARD_H = 520
ROW_H = 276
UP_H = 190
FAV_W, FAV = 243, 222
WIDE_H = 547


def prop(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def is_(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def _bar(p, w, y, x=0):
    """A track and ten widths of blue (the policy's progress bar): item property `bar` 0-9 picks one."""
    out = p.surface(x, y, w, 8, 'white.png', '33EBEBF5')
    for n in range(10):
        out += p.surface(x, y, int(w * (n + 1) / 10.0), 8, 'white.png', 'FF0A84FF', extra='<visible>String.IsEqual(ListItem.Property(bar),%d)</visible>' % n)
    return out


def art(p, x, y, w, h, initial_font='p_h2'):
    """A channel's picture on a neutral tile: the guide's picture of what is on when there is one, else the logo (centred, never stretched), else the initials."""
    has_frame, has_logo = '!String.IsEmpty(ListItem.Art(fanart))', '!String.IsEmpty(ListItem.Art(thumb))'
    pad = max(18, h // 7)
    out = p.surface(x, y, w, h, 'round_s.png', p.SURFACE2, 26)
    out += p.image(x + pad, y + pad, w - 2 * pad, h - 2 * pad, '$INFO[ListItem.Art(thumb)]', p.WHITE, '<visible>%s</visible>' % has_logo, '>keep')
    out += p.label(x, y, w, h, '$INFO[ListItem.Property(initials)]', initial_font, p.WHITE, 'center', '<scroll>false</scroll><visible>!%s</visible>' % has_logo)
    out += p.image(x, y, w, h, '$INFO[ListItem.Art(fanart)]', p.WHITE, '<visible>%s</visible>' % has_frame, '>scale', p.MEDIA + 'thumb_mask.png', background=True)
    return out


def live_badge(p, x, y):
    return (p.surface(x, y, 150, 56, 'pill_56.png', 'E6000000', 28) + p.surface(x + 20, y + 21, 14, 14, 'dot.png', 'FFFF453A') +
            p.label(x + 44, y, 100, 56, 'LIVE', 'p_cap', p.WHITE, 'left', '<scroll>false</scroll>'))


META = '$INFO[ListItem.Property(sub)]'      # the show (with its year), then when it is on and the picture size


def stack(p, x, y, w, name_prop, sub_prop, one_key, name_font='p_pill', sub_font='p_cap', dead=False, tile=0, sub_key=''):
    """A name (two lines at most, whole) and what is on under it. A grouplist cannot sit in a list item, so the second text sits at one of two heights: right under a
    one-line name (item property `one_key` set by live.py for names that surely fit one line) or under two lines. The progress bar is drawn under the picture, not here.
    `tile` (a row beside a picture that tall) centres the text on the picture: a name with nothing under it (no guide, no quality: `sub_key` empty) is centred whole, and a one-line name
    with its line under it moves down by half the room left (owner screenshots, build 1122: the names sat at the picture's top edge, so the rows looked off-centre)."""
    line, two = 52, 104
    shift = max(0, (tile - two) // 2) if tile and sub_key else 0
    bare = 'String.IsEmpty(ListItem.Property(%s))' % sub_key if tile and sub_key else ''
    fed = '!' + bare if bare else ''
    one = 'String.IsEqual(ListItem.Property(%s),true)' % one_key
    box = '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><label>%s</label><autoscroll>false</autoscroll>%s</control>'
    ok = '<visible>%s</visible>'
    def sub(top, vis, colour, label):
        return box % (x, top, w, 136, sub_font, colour, label, '<visible>%s</visible>' % vis)
    gone = 'String.IsEmpty(ListItem.Property(dead))'
    plain = 'String.IsEmpty(ListItem.Property(long))'
    if bare:
        centred = '<aligny>center</aligny><visible>%s + %s</visible>' % (plain, bare)
        out = box % (x, y, w, tile, name_font, p.WHITE, name_prop, centred)                                                                  # nothing under the name: centred on the picture
        out += box % (x, y + shift, w, two, name_font, p.WHITE, name_prop, '<visible>%s + %s + %s</visible>' % (plain, fed, one))             # one line and a line under it: both centred
        out += box % (x, y, w, two, name_font, p.WHITE, name_prop, '<visible>%s + %s + !%s</visible>' % (plain, fed, one))                    # two lines and a line under them: from the top
    else:
        out = box % (x, y, w, two, name_font, p.WHITE, name_prop, '<visible>%s</visible>' % plain)
    out += box % (x, y, w, 128, sub_font, p.WHITE, name_prop, '<visible>!String.IsEmpty(ListItem.Property(long))</visible>')       # a very long name: smaller type, three lines, whole
    for top, vis in ((y + shift + line + 2, one + ' + String.IsEmpty(ListItem.Property(long))'), (y + two + 2, '!' + one + ' + String.IsEmpty(ListItem.Property(long))'), (y + 132, '!String.IsEmpty(ListItem.Property(long))')):
        if dead:
            out += sub(top, '%s + %s' % (vis, gone), p.GREY, sub_prop)
            out += sub(top, '%s + !%s' % (vis, gone), 'FFFF9F0A', 'Not working · ' + sub_prop)
        else:
            out += sub(top, vis, p.GREY, sub_prop)
    return out


def grid_item(p):
    """A 16:9 card: picture with LIVE, the name (two lines at most, whole), what is on, the progress bar when the guide knows it."""
    body = art(p, 0, 0, CARD_W, ART_H, 'p_h2') + live_badge(p, 16, 16)
    body += p.image(CARD_W - 60, 14, 40, 40, p.ICONS + 'star.png', 'FFFFD60A', '<visible>!String.IsEmpty(ListItem.Property(fav))</visible>', '>keep')
    body += '<control type="group"><left>0</left><top>%d</top><visible>!String.IsEmpty(ListItem.Property(bar))</visible>%s</control>' % (ART_H + 14, _bar(p, CARD_W, 0))
    body += stack(p, 0, ART_H + 34, CARD_W, '$INFO[ListItem.Label]', META, 'one')
    return body


def mini_logo(p, x, y, size):
    """The channel's own logo, small, on a dark tile in a picture's corner: shown only when the picture is a guide still (a plain logo tile already is the logo)."""
    vis = '<visible>!String.IsEmpty(ListItem.Art(thumb)) + !String.IsEmpty(ListItem.Art(fanart))</visible>'
    pad = max(6, size // 9)
    return p.surface(x, y, size, size, 'round_s.png', 'FFF2F2F7', size // 4, vis) + p.image(x + pad, y + pad, size - 2 * pad, size - 2 * pad, '$INFO[ListItem.Art(thumb)]', p.WHITE, vis, '>keep')


def fav_item(p):
    mini = max(56, FAV // 3)
    return (art(p, 0, 0, FAV, FAV, 'p_h2') + mini_logo(p, 8, FAV - mini - 8, mini) +
            '<control type="textbox"><left>0</left><top>%d</top><width>%d</width><height>84</height><font>p_cap</font><textcolor>%s</textcolor><label>$INFO[ListItem.Label]</label><align>center</align><autoscroll>false</autoscroll></control>' % (FAV + 12, FAV, p.GREY))


def wide_item(p):
    over = p.image(0, WIDE_H - 230, SIDE_W, 230, p.MEDIA + 'fade_up.png', 'E6000000', diffuse=p.MEDIA + 'thumb_mask.png')
    body = art(p, 0, 0, SIDE_W, WIDE_H, 'p_title') + over
    body += p.label(36, WIDE_H - 170, SIDE_W - 72, 64, '$INFO[ListItem.Label]', 'p_h3', p.WHITE, 'left', '<scroll>false</scroll>')
    body += p.label(36, WIDE_H - 108, SIDE_W - 72, 46, '$INFO[ListItem.Label2,, · ]$INFO[ListItem.Property(meta2)]', 'p_cap', p.WHITE, 'left', '<scroll>false</scroll>')
    body += '<control type="group"><left>36</left><top>%d</top><visible>!String.IsEmpty(ListItem.Property(bar))</visible>%s</control>' % (WIDE_H - 40, _bar(p, SIDE_W - 72, 0))
    body += p.surface(SIDE_W - 226, 24, 190, 96, 'pill_96.png', p.WHITE, 48) + p.label(SIDE_W - 226, 24, 190, 96, 'Watch', 'p_pill', 'FF000000', 'center', '<scroll>false</scroll>')
    body += live_badge(p, 24, 24)
    return body


def row_item(p, w=SIDE_W):
    """A list row: 16:9 picture, the name (two lines at most), what is on (two lines at most), the bar."""
    aw, ah = 258, 145
    tx = aw + 30
    body = art(p, 0, (ROW_H - ah) // 2 - 8, aw, ah, 'p_h3')
    body += '<control type="group"><left>0</left><top>%d</top><visible>!String.IsEmpty(ListItem.Property(bar))</visible>%s</control>' % ((ROW_H - ah) // 2 - 8 + ah + 12, _bar(p, aw, 0))
    body += stack(p, tx, (ROW_H - ah) // 2 - 8, w - tx - 70, '$INFO[ListItem.Label]', META, 'rone', tile=ah, sub_key='sub')
    body += p.icon(w - 44, ROW_H // 2 - 22, 40, 'chevron-right.png', p.GREY)
    return body + p.surface(0, ROW_H - 2, w, 2, 'white.png', '1FEBEBF5')


def up_item(p):
    """Up next: the start time, the show, the channel."""
    return (p.label(0, 28, 190, 60, '$INFO[ListItem.Property(nextat)]', 'p_pill', p.ACCENT, 'left', '<scroll>false</scroll>') +
            stack(p, 200, 20, SIDE_W - 260, '$INFO[ListItem.Property(next)]', '$INFO[ListItem.Label]', 'one2') +
            p.icon(SIDE_W - 44, UP_H // 2 - 22, 40, 'chevron-right.png', p.GREY) + p.surface(0, UP_H - 2, SIDE_W, 2, 'white.png', '1FEBEBF5'))


def local_header(p):
    return p.label(0, 40, SIDE_W, 70, '$INFO[ListItem.Label]', 'p_h3', p.WHITE, 'left', '<scroll>false</scroll>')


def lst(ident, left, top, width, height, orient, lays, cond='', extra=''):
    """A list or panel. lays = [(item width, item height, xml, item condition)]: one layout per kind of item."""
    kind = 'panel' if orient == 'panel' else 'list'
    o = 'vertical' if orient == 'panel' else orient
    xml = ''
    for w, h, body, c in lays:
        a = ' condition="%s"' % c if c else ''
        xml += '<itemlayout width="%d" height="%d"%s>%s</itemlayout><focusedlayout width="%d" height="%d"%s>%s</focusedlayout>' % (w, h, a, body, w, h, a, body)
    return ('<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>%s</orientation><scrolltime>200</scrolltime>%s'
            '<usecontrolcoords>true</usecontrolcoords>%s%s<content/></control>') % (kind, ident, left, top, width, height, o, xml, '<visible>%s</visible>' % cond if cond else '', extra)


def block(p, height, cond, body):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (p.WIDTH, height, cond, body)


def head(p, title_key, see=0, sub_key=''):
    """A section header: the title (and a line under it), "See all" on the right."""
    S, W = p.SIDE, p.WIDTH
    out = u.text(p, S, 26, W - 2 * S - (300 if see else 0), 70, u.P(title_key), 'p_h3', p.WHITE)
    if sub_key:
        out += u.text(p, S, 92, W - 2 * S - 300, 44, u.P(sub_key), 'p_cap', p.GREY)
    if see:
        out += u.link(p, see, W - S - 300, 0, 300, 118, 'See all', 'right', 'p_sub', p.ACCENT)
    return out


def tabs_row(p):
    """Plain text tabs in one sideways list that scrolls, so every category shows (owner 2026-12-10: no "More"). A grey label; a white label and a white line on the chosen tab (item property `on`)."""
    S = p.SIDE
    on = 'String.IsEqual(ListItem.Property(on),1)'
    item = (p.label(0, 0, TAB_W, 118, '$INFO[ListItem.Label]', 'p_pill', 'FF99999F', 'center', '<scroll>false</scroll><visible>!%s</visible>' % on) +
            p.label(0, 0, TAB_W, 118, '$INFO[ListItem.Label]', 'p_pill', p.WHITE, 'center', '<scroll>false</scroll><visible>%s</visible>' % on) +
            p.surface(18, 108, TAB_W - 36, 8, 'white.png', p.WHITE, 0, '<visible>%s</visible>' % on))
    return p.surface(0, 466, p.WIDTH, 2, 'white.png', p.SEP) + lst(TABLIST, S, 350, SIDE_W, 118, 'horizontal', [(TAB_W, 118, item, '')])


def foryou(p):
    S, W = p.SIDE, p.WIDTH
    out = ''
    out += block(p, 118 + WIDE_H + 24, prop('sec.cont'), head(p, 'cont.title') + lst(CONT, S, 118, SIDE_W, WIDE_H, 'horizontal', [(SIDE_W, WIDE_H, wide_item(p), '')]))
    out += block(p, 118 + FAV + 130, prop('sec.favs'), head(p, 'favs.title') + lst(FAVS, S, 118, SIDE_W, FAV + 100, 'horizontal', [(FAV_W, FAV + 100, fav_item(p), '')]))
    # Local news: the three row counts, or a note when there is no area / nothing found
    out += block(p, 150, prop('sec.local'), head(p, 'local.title', SEE_LOCAL, 'local.sub'))
    for n in range(1, 4):
        out += block(p, n * ROW_H + 20, is_('sec.local', 'rows') + ' + ' + is_('n.local', n),
                     '<control type="group"><left>%d</left>%s</control>' % (S, lst(LOC0 + n - 1, 0, 0, SIDE_W, n * ROW_H, 'vertical', [(SIDE_W, ROW_H, row_item(p), '')])))
    note = (p.surface(S, 0, SIDE_W, 380, 'round_s.png', p.SURFACE, 43) + u.text(p, S + 40, 28, SIDE_W - 80, 70, u.P('local.note.title'), 'p_h3', p.WHITE) +
            p.label(S + 40, 100, SIDE_W - 80, 110, u.P('local.note.text'), 'p_sub', p.GREY, 'left', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>') +
            p.pill_button(AREA2, S + 40, 238, 440, 118, u.P('local.note.button'), [('', 'noop')], 'glass'))
    out += block(p, 410, is_('sec.local', 'note'), note)
    for k, key in enumerate(CATS):
        out += block(p, 118, prop('sec.cat.' + key), head(p, 'cat.%s.title' % key, SEE_CAT0 + k))
        out += block(p, CARD_H + 30, prop('sec.cat.' + key), lst(CAT0 + k, S, 0, SIDE_W, CARD_H, 'panel', [(GRID_W, CARD_H, grid_item(p), '')]))
    return out


def local_page(p):
    S, W = p.SIDE, p.WIDTH
    top = (u.text(p, S, TOP, SIDE_W - 320, 110, u.P('area.line'), 'p_h3', p.WHITE) +
           '<control type="button" id="%d"><left>%d</left><top>%d</top><width>300</width><height>110</height><label>$INFO[Window().Property(area.button)]</label><font>p_sub</font><textcolor>%s</textcolor>'
           '<focusedcolor>%s</focusedcolor><align>right</align><aligny>center</aligny><scroll>false</scroll><texturefocus /><texturenofocus /></control>' % (AREA, W - S - 300, TOP, p.ACCENT, p.ACCENT)).replace('<height>110</height>', '<height>118</height>')
    # One layout for both: this Kodi ignores `condition` on itemlayout, so each part carries its own visibility.
    both = '<control type="group"><visible>!String.IsEmpty(ListItem.Property(header))</visible>%s</control><control type="group"><visible>String.IsEmpty(ListItem.Property(header))</visible>%s</control>' % (
        p.label(0, ROW_H - 110, SIDE_W, 70, '$INFO[ListItem.Label]', 'p_h3', p.WHITE, 'left', '<scroll>false</scroll>'), row_item(p))
    header = [(SIDE_W, ROW_H, both, '')]
    # The list starts at the top of the page, under the area line: the first section title sits at the bottom of its first (row-high) item, so starting lower left a black gap above it.
    body = lst(LOCAL_ALL, S, TOP + 110, SIDE_W, 1480, 'vertical', header, prop('sec.localpage'))
    msg = ('<control type="group"><visible>%s</visible>%s%s%s</control>' % (
        is_('local.empty', 'true'), p.image((W - 161) // 2, TOP + 230, 161, 161, p.MEDIA + 'pill_150.png', '24EBEBF5') + p.icon((W - 80) // 2, TOP + 270, 80, 'tower-broadcast.png', p.GREY),
        u.text(p, S, TOP + 430, SIDE_W, 80, u.P('local.empty.title'), 'p_h3', p.WHITE, 'center'),
        p.label(S + 60, TOP + 520, SIDE_W - 120, 150, u.P('local.empty.text'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>') +
        p.pill_button(9125, (W - 440) // 2, TOP + 700, 440, 134, u.P('local.empty.button'), [('', 'noop')], 'primary')))
    return body + top + msg        # the area line is drawn last so the list never takes its taps


def page(p):
    S, W = p.SIDE, p.WIDTH
    w = W - 2 * S
    P = u.P
    state = lambda s: is_('state', s)
    tab = lambda t: is_('tab', t)
    head_xml = p.backdrop() + p.nav_button(BACK, S, 36, 'chevron-left.png', 'Close')
    head_xml += (u.link(p, REFRESH, W - S - 260 - REFRESH_W, 36, REFRESH_W, 118, 'Refresh', 'right', 'p_sub', p.ACCENT) +
                 u.link(p, EDIT, W - S - EDIT_W, 36, EDIT_W, 118, 'Edit', 'right', 'p_sub', p.ACCENT))
    head_xml += u.text(p, S, 160, w, 110, P('title'), 'p_large') + u.text(p, S, 268, w, 56, P('sub'), 'p_sub', p.GREY)
    ok = state('ok')
    chrome = '<control type="group"><visible>[%s | %s] + String.IsEmpty(Window().Property(solo))</visible>%s</control>' % (ok, state('empty'), tabs_row(p))
    chrome += '<control type="group"><visible>%s</visible>%s</control>' % (prop('solo'), u.text(p, S, 360, w, 80, P('solo.title'), 'p_h3', p.WHITE))
    foryou_list = ('<control type="grouplist" id="9300"><left>0</left><top>%d</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><usecontrolcoords>true</usecontrolcoords><visible>%s + %s</visible>%s%s</control>'
                   % (TOP, W, ok, tab('foryou'), foryou(p), u.group(p, 360, '', 'true')))
    local = '<control type="group"><visible>%s + %s</visible>%s</control>' % (ok, tab('local'), local_page(p))
    cat = '<control type="group"><visible>%s + %s</visible>%s</control>' % (ok, tab('cat'), lst(CAT_ALL, S, TOP + 10, SIDE_W, 1500, 'panel', [(GRID_W, CARD_H, grid_item(p), '')]))

    def message(cond, key, glyph, tint, bg, button_id, button, link=0):
        out = p.image((W - 161) // 2, 640, 161, 161, p.MEDIA + 'pill_150.png', bg)
        out += p.icon((W - 80) // 2, 680, 80, glyph, tint)
        out += u.text(p, S, 840, w, 80, P(key + '.title'), 'p_h3', p.WHITE, 'center')
        out += p.label(S + 60, 930, w - 120, 130, P(key + '.text'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
        out += p.pill_button(button_id, (W - 440) // 2, 1090, 440, 134, button, [('', 'noop')], 'primary')
        if link:
            out += u.link(p, link, S, 1240, w, 118, 'Check the playlist link', 'center', 'p_sub', 'FF4FA8FF')
        return '<control type="group"><visible>%s</visible>%s</control>' % (cond, out)
    failed = message(state('error'), 'err', 'triangle-exclamation.png', 'FFFF9F0A', '2EFF9F0A', RETRY, 'Try again', CHECK)
    nothing = message(state('none'), 'none', 'tower-broadcast.png', p.GREY, '24EBEBF5', ADD, 'Add a playlist')
    empty = message(state('empty'), 'empty', 'tower-broadcast.png', p.GREY, '24EBEBF5', CHOOSE, 'Choose channels')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Live: approved redesign mockup 2026-12-08 -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (BACK, head_xml + chrome + foryou_list + local + cat + failed + nothing + empty))


def files(p):
    return {p.FOLDER + '/' + WINDOW: page(p).encode()}

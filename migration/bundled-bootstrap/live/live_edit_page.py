"""The channel chooser (Live › Edit; owner-approved mockup docs/design/live-page-redesign-mockups.html, 2026-12-08): IOSLiveEdit.xml.

Back, Reset, the title "Channels" and "N of T shown on the Live page", a search box over every channel, text tabs (Quick picks · Categories · All channels), then
Quick picks (one switch per main-channel pack, ABC / CNN / Fox / Discovery and the rest, with "Choose individually"), Categories (a switch per playlist group and
"Hide channels that don't work") or the channel list (A–Z, search results, or one pack) with a tick on each channel.
Packs and categories are fixed rows of plain buttons (a switch and its text are two hit areas); the channel list is a real Kodi list that scrolls through thousands.
Properties (live_edit.py sets them): sub, etab (0 picks, 1 categories, 2 channels), search.text, search.has, sum.text, sum.button, pack.N.title / .sub / .meta / .on, cat.N.title / .sub / .on, dead.on.
List items: label = channel, label2 = category and picture size, art thumb = logo, properties initials, on ('true'|''), dead ('true'|'').
"""
import status_ui as u

WINDOW = 'IOSLiveEdit.xml'
BACK, RESET, SEARCH, CLEAR, SUMBTN, DEAD, FRAMES = 9001, 9002, 9010, 9011, 9012, 9013, 9014
TAB0 = 9200                    # 9200..9202
PACK0, PACKSW0 = 9310, 9320    # five packs: text 9310.., switch 9320..
CAT0, CATSW0 = 9330, 9340      # eight categories: text (unused), switch 9340..
CHANS = 9303
PACKS, CATS = 5, 8
SIDE_W = 972
TOP = 610
PACK_H, CAT_H, ROW_H = 250, 170, 170
TABS = ('Quick picks', 'Categories', 'All channels')


def is_(key, value):
    return 'String.IsEqual(Window().Property(%s),%s)' % (key, value)


def prop(key):
    return '!String.IsEmpty(Window().Property(%s))' % key


def switch(p, x, y, on_cond, part_cond=''):
    """An iOS switch (46 x 28 pt): grey track, green when on, a white knob on the right when on."""
    w, h = 124, 76
    out = p.surface(x, y, w, h, 'pill_96.png', 'FF39393D', 38)
    out += p.surface(x, y, w, h, 'pill_96.png', p.GREEN, 38, '<visible>%s</visible>' % on_cond)
    out += p.surface(x + 6, y + 6, 64, 64, 'dot.png', p.WHITE, 0, '<visible>!%s</visible>' % on_cond)
    out += p.surface(x + w - 70, y + 6, 64, 64, 'dot.png', p.WHITE, 0, '<visible>%s</visible>' % on_cond)
    return out


def hit(ident, x, y, w, h):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus colordiffuse="14FFFFFF" border="0">%s</texturefocus>'
            '<texturenofocus /></control>') % (ident, x, y, w, h, 'special://skin/extras/portrait/white.png')


def tick(p, x, y, cond):
    """A selection circle: an empty ring, or blue with a check."""
    out = p.surface(x, y, 64, 64, 'dot.png', 'FF636366', 0, '<visible>!%s</visible>' % cond) + p.surface(x + 6, y + 6, 52, 52, 'dot.png', 'FF000000', 0, '<visible>!%s</visible>' % cond)
    out += p.surface(x, y, 64, 64, 'dot.png', 'FF0A84FF', 0, '<visible>%s</visible>' % cond) + p.icon(x + 14, y + 14, 36, 'check.png', p.WHITE, '<visible>%s</visible>' % cond)
    return out


def channel_item(p):
    aw, ah = 192, 108
    tx = aw + 30
    tw = SIDE_W - tx - 100
    art = p.surface(0, (ROW_H - ah) // 2, aw, ah, 'round_s.png', p.SURFACE2, 20)
    art += p.image(18, (ROW_H - ah) // 2 + 14, aw - 36, ah - 28, '$INFO[ListItem.Art(thumb)]', p.WHITE, '<visible>!String.IsEmpty(ListItem.Art(thumb))</visible>', '>keep')
    art += p.label(0, (ROW_H - ah) // 2, aw, ah, '$INFO[ListItem.Property(initials)]', 'p_h3', p.WHITE, 'center', '<scroll>false</scroll><visible>String.IsEmpty(ListItem.Art(thumb))</visible>')
    import live_page
    text = live_page.stack(p, tx, 20, tw, '$INFO[ListItem.Label]', '$INFO[ListItem.Label2]', 'one', dead=True)
    return art + text + tick(p, SIDE_W - 64, (ROW_H - 64) // 2, '!String.IsEmpty(ListItem.Property(on))') + p.surface(tx, ROW_H - 2, SIDE_W - tx, 2, 'white.png', '1FEBEBF5')


def pack_rows(p):
    S = p.SIDE
    out = p.surface(S, 130, SIDE_W, PACKS * PACK_H, 'row_only.png', p.SURFACE, 43)
    for i in range(PACKS):
        y = 130 + i * PACK_H
        on = is_('pack.%d.on' % i, 'on')
        if i:
            out += p.surface(S + 40, y, SIDE_W - 40, 2, 'white.png', p.SEP)
        out += hit(PACK0 + i, S, y, SIDE_W - 190, PACK_H)
        out += u.text(p, S + 40, y + 20, SIDE_W - 250, 56, u.P('pack.%d.title' % i), 'p_pill', p.WHITE)
        out += p.label(S + 40, y + 76, SIDE_W - 250, 96, u.P('pack.%d.sub' % i), 'p_cap', p.GREY, 'left', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
        out += u.text(p, S + 40, y + 176, SIDE_W - 250, 50, u.P('pack.%d.meta' % i), 'p_cap', p.ACCENT)
        out += switch(p, S + SIDE_W - 160, y + (PACK_H - 76) // 2, on)
        out += hit(PACKSW0 + i, S + SIDE_W - 190, y, 190, PACK_H)
    note = p.label(S + 10, 10, SIDE_W - 20, 110, 'Add the main channels in one tap. Where your playlist has several versions of a channel, the best working one is used.', 'p_cap', p.GREY, 'left',
                   '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    return note + out


def cat_rows(p):
    S = p.SIDE
    out = p.label(S + 10, 10, SIDE_W - 20, 80, 'Switch whole groups from your playlist on or off.', 'p_cap', p.GREY, 'left', '<scroll>false</scroll>')
    out += p.surface(S, 90, SIDE_W, CATS * CAT_H, 'row_only.png', p.SURFACE, 43)
    for i in range(CATS):
        y = 90 + i * CAT_H
        if i:
            out += p.surface(S + 40, y, SIDE_W - 40, 2, 'white.png', p.SEP)
        out += u.text(p, S + 40, y + 24, SIDE_W - 250, 56, u.P('cat.%d.title' % i), 'p_pill', p.WHITE)
        out += u.text(p, S + 40, y + 86, SIDE_W - 250, 50, u.P('cat.%d.sub' % i), 'p_cap', p.GREY)
        out += switch(p, S + SIDE_W - 160, y + (CAT_H - 76) // 2, is_('cat.%d.on' % i, 'on'))
        out += hit(CATSW0 + i, S, y, SIDE_W, CAT_H)
    y = 90 + CATS * CAT_H + 40
    out += p.surface(S, y, SIDE_W, 300, 'row_only.png', p.SURFACE, 43)
    out += u.text(p, S + 40, y + 24, SIDE_W - 250, 56, 'Hide channels that don’t work', 'p_pill', p.WHITE)
    out += p.label(S + 40, y + 86, SIDE_W - 250, 190, 'Many channels in a free playlist are offline. They stay in the list and come back if they start working.', 'p_cap', p.GREY, 'left',
                   '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    out += switch(p, S + SIDE_W - 160, y + 112, is_('dead.on', 'on'))
    out += hit(DEAD, S, y, SIDE_W, 300)
    y += 340
    out += p.surface(S, y, SIDE_W, 300, 'row_only.png', p.SURFACE, 43)
    out += u.text(p, S + 40, y + 24, SIDE_W - 250, 56, 'Show what’s on', 'p_pill', p.WHITE)
    out += p.label(S + 40, y + 86, SIDE_W - 250, 190, 'Use a still from the stream as the picture. It downloads a little video for each channel you scroll past, so it uses data. Off, you see the logo.', 'p_cap', p.GREY, 'left',
                   '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    out += switch(p, S + SIDE_W - 160, y + 112, is_('frames.on', 'on'))
    out += hit(FRAMES, S, y, SIDE_W, 300)
    return out


def tabs_row(p):
    S, cell = p.SIDE, SIDE_W // 3
    out = p.surface(0, 596, p.WIDTH, 2, 'white.png', p.SEP)
    for n, name in enumerate(TABS):
        x, on = S + n * cell, is_('etab', n)
        out += ('<control type="button" id="%d"><left>%d</left><top>480</top><width>%d</width><height>118</height><label>%s</label><font>p_pill</font>'
                '<textcolor>FF99999F</textcolor><focusedcolor>FF99999F</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll><texturefocus /><texturenofocus /></control>'
                % (TAB0 + n, x, cell, p.e(name)))
        out += p.label(x, 480, cell, 118, name, 'p_pill', p.WHITE, 'center', '<scroll>false</scroll><visible>%s</visible>' % on)
        out += p.surface(x + 30, 588, cell - 60, 8, 'white.png', p.WHITE, 0, '<visible>%s</visible>' % on)
    return out


def page(p):
    S, W = p.SIDE, p.WIDTH
    w = W - 2 * S
    P = u.P
    search = (p.surface(S, 340, w, 118, 'row_only.png', p.SURFACE, 43) + p.icon(S + 30, 372, 54, 'magnifying-glass.png', p.GREY) +
              u.text(p, S + 110, 340, w - 220, 118, P('search.text'), 'p_body', p.WHITE) + hit(SEARCH, S, 340, w - 130, 118) +
              '<control type="group"><visible>%s</visible>%s%s</control>' % ('!String.IsEmpty(Window().Property(search.has))',
                                                                            p.icon(S + w - 100, 372, 54, 'xmark.png', p.GREY), hit(CLEAR, S + w - 130, 340, 130, 118)))
    head = p.backdrop() + p.nav_button(BACK, S, 36, 'chevron-left.png', 'Close') + u.link(p, RESET, W - S - 260, 36, 260, 118, 'Reset', 'right', 'p_sub', p.ACCENT)
    head += u.text(p, S, 160, w, 110, 'Channels', 'p_large') + u.text(p, S, 268, w, 56, P('sub'), 'p_sub', p.GREY)
    tabs = '<control type="group"><visible>%s</visible>%s</control>' % ('String.IsEmpty(Window().Property(search.has)) + String.IsEmpty(Window().Property(drill))', tabs_row(p))
    summary = ('<control type="group"><visible>%s | %s</visible>%s%s</control>' % (prop('search.has'), prop('drill'),
               u.text(p, S + 10, 480, w - 360, 100, P('sum.text'), 'p_sub', p.GREY), u.link(p, SUMBTN, W - S - 340, 480, 340, 100, '', 'right', 'p_sub', p.ACCENT).replace('<label></label>', '<label>$INFO[Window().Property(sum.button)]</label>')))
    both = 'String.IsEmpty(Window().Property(search.has)) + String.IsEmpty(Window().Property(drill))'
    fixed = ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><usecontrolcoords>true</usecontrolcoords>'
             '<visible>%s</visible><control type="group"><width>%d</width><height>%d</height>%s</control></control>')
    picks = fixed % (9304, TOP, W, p.HEIGHT - TOP, is_('etab', 0) + ' + ' + both, W, 130 + PACKS * PACK_H + 360, pack_rows(p))
    cats = fixed % (9305, TOP, W, p.HEIGHT - TOP, is_('etab', 1) + ' + ' + both, W, 90 + CATS * CAT_H + 40 + 300 + 340 + 300 + 360, cat_rows(p))
    chans_cond = '[%s | %s | %s]' % (is_('etab', 2), prop('search.has'), prop('drill'))
    top = 580 + 40
    chans = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime>200</scrolltime>'
             '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout><usecontrolcoords>true</usecontrolcoords><visible>%s</visible><content/></control>'
             % (CHANS, S, top, SIDE_W, p.HEIGHT - top, SIDE_W, ROW_H, channel_item(p), SIDE_W, ROW_H, channel_item(p), chans_cond))
    empty = ('<control type="group"><visible>%s</visible>%s%s</control>' % (prop('none.title'), u.text(p, S, 760, w, 80, P('none.title'), 'p_h3', p.WHITE, 'center'),
             p.label(S + 60, 850, w - 120, 130, P('none.text'), 'p_sub', p.GREY, 'center', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Live › Edit: approved redesign mockup 2026-12-08 -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (BACK, head + search + tabs + summary + picks + cats + chans + empty))


def files(p):
    return {p.FOLDER + '/' + WINDOW: page(p).encode()}

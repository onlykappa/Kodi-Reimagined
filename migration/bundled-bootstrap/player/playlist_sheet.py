"""The Add a playlist sheet (owner-approved mockup docs/design/streaming-sections-mockups.html, board 4): IOSPlaylistSheet.xml.

A bottom sheet: a grab bar, "Add a playlist", one grey line, three field boxes (NAME, PLAYLIST LINK (M3U), GUIDE LINK (OPTIONAL): a small grey caption over the value), a
footnote, a big white "Add playlist" button and Cancel. A tap on a field opens the iPhone keyboard (playlist_page.py). Properties: f1/f2/f3 (the values), ph1/ph2/ph3 (the grey
placeholder shown while a value is empty), foot (the footnote), err (shown red instead of the footnote), busy ('true' while the link is checked).
"""
WINDOW = 'IOSPlaylistSheet.xml'
DIM, CANCEL, ADD = 9099, 9311, 9310
FIELDS = (9301, 9302, 9303)
CAPTIONS = ('NAME', 'PLAYLIST LINK (M3U)', 'GUIDE LINK (OPTIONAL)')
SIDE = 32
CARD_H = 1180


def page(p):
    W = p.WIDTH - 2 * SIDE
    top = p.HEIGHT - CARD_H - 60
    card = 'FF1C1C1E'
    box = 'FF2C2C2E'
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(%s))' % k
    no = lambda k: 'String.IsEmpty(Window().Property(%s))' % k
    inner = p.surface(SIDE, top, W, CARD_H, 'group.png', card, 70)
    inner += p.image(p.WIDTH // 2 - 60, top + 28, 120, 8, p.MEDIA + 'white.png', 'FF5A5A5E')
    inner += p.label(SIDE + 48, top + 56, W - 96, 80, '[B]Add a playlist[/B]', 'p_h3', p.WHITE, 'center', '<scroll>false</scroll>')
    inner += p.label(SIDE + 56, top + 140, W - 112, 60, 'Live TV or channels from your own provider.', 'p_foot', p.GREY, 'center', '<scroll>false</scroll>')
    y = top + 236
    FH = 156                                   # one field of the grouped card (sheet v2: one card with hairlines, not three loose boxes)
    inner += p.image(SIDE + 48, y, W - 96, 3 * FH, p.MEDIA + 'tile100.png', box, '', border=40)
    for n, (cid, caption) in enumerate(zip(FIELDS, CAPTIONS), 1):
        up = FIELDS[n - 2] if n > 1 else CANCEL
        down = FIELDS[n] if n < 3 else ADD
        fy = y + (n - 1) * FH
        if n > 1:
            inner += p.image(SIDE + 48 + 36, fy, W - 96 - 36, 2, p.MEDIA + 'white.png', 'FF3F3F42')
        inner += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                  '<texturefocus border="40" colordiffuse="33FFFFFF">%stile100.png</texturefocus><texturenofocus />'
                  '<onup>%d</onup><ondown>%d</ondown></control>' % (cid, SIDE + 48, fy, W - 96, FH, p.MEDIA, up, down))
        inner += p.label(SIDE + 48 + 36, fy + 20, W - 168, 44, caption, 'p_cap', p.GREY, 'left', '<scroll>false</scroll>')
        inner += p.label(SIDE + 48 + 36, fy + 66, W - 168, 76, P('f%d' % n), 'p_body', p.WHITE, 'left', '<visible>%s</visible><scroll>false</scroll>' % has('f%d' % n))
        inner += p.label(SIDE + 48 + 36, fy + 66, W - 168, 76, P('ph%d' % n), 'p_body', 'FF636366', 'left', '<visible>%s</visible><scroll>false</scroll>' % no('f%d' % n))
    y += 3 * FH + 24
    inner += p.label(SIDE + 56, y + 4, W - 112, 130, P('foot'), 'p_cap', p.GREY, 'center',
                     '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % no('err'))
    inner += p.label(SIDE + 56, y + 4, W - 112, 130, P('err'), 'p_cap', 'FFFF453A', 'center',
                     '<aligny>top</aligny><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % has('err'))
    y += 150
    inner += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>128</height>'
              '<label>[B]$INFO[Window().Property(addlabel)][/B]</label><font>p_body</font><textcolor>FF000000</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
              '<texturefocus border="64" colordiffuse="FFE5E5EA">%spill_128.png</texturefocus><texturenofocus border="64" colordiffuse="FFFFFFFF">%spill_128.png</texturenofocus>'
              '<onup>%d</onup><ondown>%d</ondown></control>' % (ADD, SIDE + 48, y, W - 96, p.MEDIA, p.MEDIA, FIELDS[2], CANCEL))
    y += 140
    inner += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>110</height>'
              '<label>Cancel</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
              '<texturefocus /><texturenofocus /><onup>%d</onup><ondown>%d</ondown><onclick>Close</onclick></control>' % (CANCEL, SIDE + 48, y, W - 96, p.ACCENT, p.ACCENT, ADD, FIELDS[0]))
    body = ('<controls><control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom>'
            '<texturefocus colordiffuse="99000000">%swhite.png</texturefocus><texturenofocus colordiffuse="99000000">%swhite.png</texturenofocus>'
            '<onclick>Close</onclick></control>%s</controls>' % (DIM, p.WIDTH, p.MEDIA, p.MEDIA, p.bottom_anchored(inner)))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="slide" start="0,300" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="140">WindowClose</animation>%s</window>\n') % (p.MARKER, FIELDS[0], body)


def files(p):
    return {p.FOLDER + '/' + WINDOW: page(p).encode()}

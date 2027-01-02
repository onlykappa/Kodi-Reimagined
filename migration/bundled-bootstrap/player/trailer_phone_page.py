"""portrait/IOSTrailer.xml: the trailer screen on a phone (board v1.5/mobile-06, approved by Sir 2026-12-28): the Windows trailer window as a phone screen, the other trailers under
the picture. The control numbers and the window's properties (tr.*) are the Windows window's, so trailer_page.py (copied into the phone add-on when the app is built) runs both."""
from reimagined_words import t

WINDOW = 'IOSTrailer.xml'
BACK, PICTURE, PAUSE, SEEK, REPLAY, NEXT, AGAIN, CLOSE, MORE = 9001, 9300, 9301, 9302, 9311, 9312, 9321, 9322, 9400
TOP, PH = 300, 608                    # the picture: the screen's width, 16:9 (page() sets the height for a wider page)
ITEM, STEP = 207, 233                 # one other trailer and its place
BW, BH = 744, 112
BLUE, GREEN = 'FF0A84FF', 'FF30D158'


def _prop(key):
    return '$INFO[Window().Property(tr.%s)]' % key


def _state(name):
    return 'String.IsEqual(Window().Property(tr.state),%s)' % name


def _see(condition):
    return '<visible>%s</visible>' % condition


def opens(ident):
    """The click of the row of videos: the script reads the row (it is still on the screen) and plays the one that was chosen."""
    return ('<onclick>SetProperty(KodiIOS.Trailer.Row,%d,Home)</onclick><onclick>SetProperty(KodiIOS.Trailer.At,$INFO[Container(%d).CurrentItem],Home)</onclick>'
            '<onclick>RunScript(service.kodi.ios.bootstrap,trailer)</onclick>' % (ident, ident))


def _pill(p, ident, x, y, words, white, visible=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label><font>p_foot_b</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="48" colordiffuse="%s">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus>%s</control>'
            % (ident, x, y, BW, BH, words, *(('FF000000',) * 2 if white else ('FFFFFFFF',) * 2), p.WHITE if white else 'FF2C2C2E', p.MEDIA,
               p.WHITE if white else 'FF2C2C2E', p.MEDIA, _see(visible) if visible else ''))


def _button(ident, x, y, w, h, visible=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (ident, x, y, w, h, _see(visible) if visible else ''))


def _caption(p, words, state):
    return p.label(p.SIDE, TOP + PH + 16, p.WIDTH - 2 * p.SIDE, 60, words, 'p_cap', p.GREY, 'left', _see(_state(state)))


def _picture(p):
    w = p.WIDTH
    still = p.image(0, TOP, w, PH, _prop('still'), p.WHITE, _see('!%s | !Player.HasVideo' % _state('playing')), '>scale', background=True)
    film = '<control type="videowindow"><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (TOP, w, PH, _see(_state('playing')))
    y = TOP + PH - 120
    bar, room = 250, w - 250 - 190
    controls = ('<control type="group">%s' % _see(_state('playing')) + p.image(0, y, w, 120, p.MEDIA + 'white.png', 'A6000000') +
                p.icon(44, y + 42, 36, 'pause.png', p.WHITE, _see('!Player.Paused')) + p.icon(44, y + 42, 36, 'play.png', p.WHITE, _see('Player.Paused')) +
                _button(PAUSE, 12, y + 10, 100, 100) + p.label(112, y + 30, 130, 60, '$INFO[Player.Time]', 'p_cap', p.WHITE) +
                p.label(w - 170, y + 30, 130, 60, '$INFO[Player.Duration]', 'p_cap', p.WHITE, 'right') +
                p.image(bar, y + 55, room, 10, p.MEDIA + 'white.png', '4DFFFFFF') +
                '<control type="progress"><left>%d</left><top>%d</top><width>%d</width><height>10</height><info>Player.Progress</info><texturebg colordiffuse="00FFFFFF">%swhite.png</texturebg>'
                '<midtexture colordiffuse="%s">%swhite.png</midtexture></control>' % (bar, y + 55, room, p.MEDIA, BLUE, p.MEDIA) +
                '<control type="slider" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>80</height><action>seek</action><info>Player.Progress</info>'
                '<texturesliderbar colordiffuse="00FFFFFF">%swhite.png</texturesliderbar><textureslidernib colordiffuse="00FFFFFF">%swhite.png</textureslidernib>'
                '<textureslidernibfocus colordiffuse="00FFFFFF">%swhite.png</textureslidernibfocus></control></control>' % (SEEK, bar, y + 20, room, p.MEDIA, p.MEDIA, p.MEDIA))
    cover = _button(PICTURE, 0, TOP, w, PH - 120, _state('playing'))
    x = (w - BW) // 2
    ended = ('<control type="group">%s' % _see(_state('ended')) + p.image(0, TOP, w, PH, p.MEDIA + 'white.png', '8C000000') +
             _pill(p, REPLAY, x, TOP + 180, t('Replay'), True) +
             _pill(p, NEXT, x, TOP + 180 + BH + 26, _prop('next'), False, '!String.IsEmpty(Window().Property(tr.next))') + '</control>')
    loading = ('<control type="group">%s<control type="image"><left>%d</left><top>%d</top><width>132</width><height>132</height><texture>%sring_arc.png</texture>'
               '<animation effect="rotate" end="-360" center="auto" time="900" loop="true" condition="true">Conditional</animation></control></control>'
               % (_see(_state('loading')), w // 2 - 66, TOP + PH // 2 - 66, p.MEDIA))
    absent = '!String.IsEmpty(Window().Property(tr.absent))'
    present = 'String.IsEmpty(Window().Property(tr.absent))'
    failed = ('<control type="group">%s' % _see(_state('failed')) + p.image(0, TOP, w, PH, p.MEDIA + 'white.png', '9E000000') +
              p.image(x - 40, TOP + 40, BW + 80, PH - 80, p.MEDIA + 'card43.png', 'FF1C1C1E', border=43) +
              p.icon(w // 2 - 40, TOP + 80, 80, 'triangle-exclamation.png', 'FFFF9F0A') +
              p.label(x - 20, TOP + 180, BW + 40, 70, t('This trailer could not be played.'), 'p_foot_b', p.WHITE, 'center', _see(present)) +
              p.label(x - 20, TOP + 180, BW + 40, 70, t('Trailers are not in this app yet.'), 'p_foot_b', p.WHITE, 'center', _see(absent)) +
              _pill(p, AGAIN, x, TOP + 280, t('Try again'), True, present) + _pill(p, CLOSE, x, TOP + 280 + BH + 26, t('Close'), False) + '</control>')
    return still + film + cover + controls + ended + loading + failed


def _others(p):
    x, w = p.SIDE, p.WIDTH - 2 * p.SIDE
    top = TOP + PH + 170

    def item(focused):
        up = '!String.IsEmpty(ListItem.Property(next))'
        out = p.image(0, 22, w, ITEM, p.MEDIA + 'card43.png', GREEN, _see(up), border=43) + p.image(4, 26, w - 8, ITEM - 8, p.MEDIA + 'card43.png', 'FF1D3526', _see(up), border=43)
        out += p.image(0, 22, w, ITEM, p.MEDIA + 'card43.png', 'FF1C1C1E', _see('!' + up), border=43)
        out += p.image(28, 51, 264, 149, p.MEDIA + 'white.png', p.SURFACE, diffuse=p.MEDIA + 'thumb_mask.png')
        out += p.image(28, 51, 264, 149, '$INFO[ListItem.Art(thumb)]', p.WHITE, '', '>scale', p.MEDIA + 'thumb_mask.png', background=True)
        out += p.icon(28 + 110, 51 + 52, 44, 'play.png', 'E6FFFFFF')
        out += p.label(324, 62, w - 350, 58, '$INFO[ListItem.Label]', 'p_foot_b', p.WHITE)
        out += p.label(324, 130, w - 350, 50, '$INFO[ListItem.Label2]', 'p_cap', p.GREY)
        out += p.image(w - 190, 0, 170, 46, p.MEDIA + 'card23.png', GREEN, _see(up), border=23)
        return out + p.label(w - 190, 0, 170, 46, t('Up next'), 'p_cap', 'FF000000', 'center', _see(up))
    return (p.label(x, TOP + PH + 100, w, 60, '[UPPERCASE]%s[/UPPERCASE]' % t('More trailers for this title'), 'p_cap', p.GREY, 'left',
                    _see('Integer.IsGreater(Container(%d).NumItems,0)' % MORE)) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">220</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (MORE, x, top, w, p.SHORT - top - 40, w, STEP, item(False), w, STEP, item(True)))


def page(p):
    global PH
    PH = -(-p.WIDTH * 9 // 16)             # a phone: 608
    head = ('<control type="grouplist"><left>190</left><top>110</top><width>%d</width><height>108</height><orientation>horizontal</orientation><itemgap>24</itemgap>'
            '<control type="label"><width max="595">auto</width><height>108</height><font>p_h2</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><label>%s</label></control>'
            '<control type="label"><width>auto</width><height>114</height><font>p_cap</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label></control></control>'
            % (p.WIDTH - 220, _prop('name'), p.GREY, t('Trailer')))
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', p.BG)
    body += (head + _picture(p) + _caption(p, t("Loading the trailer. The title's own picture shows while it loads."), 'loading') +
             _caption(p, t('Tap the picture to pause.'), 'playing') + _caption(p, t('The trailer has finished.'), 'ended') + _others(p) +
             p.nav_button(BACK, 30, 110, 'chevron-left.png', []))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the trailer screen on a phone (board v1.5/mobile-06) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (BACK, body))

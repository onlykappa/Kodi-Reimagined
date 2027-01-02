"""Windows-only: the trailer window (IOSTrailer.xml), board addon-windows-09 (40 Design/Boards/v1.2/addon-windows-09-trailer-window-mockups.html, approved by the owner 2026-12-24).
trailer_page.py opens it over the title's page and says what is going on: tr.state is loading, playing, ended or failed.

A card with the picture (always the trailer's own still until the film runs, never black), our own controls on it, and the title's other trailers beside it. The board is drawn at
half size; every number here is the board's times two."""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import focusring
import home
from reimagined_wordsui import X

NAME = 'IOSTrailer.xml'
W, H = 1920, 1080
WW, WH, WR = 1800, 944, 52
PX, PY, PW, PH, PR = 32, 112, 1220, 686, 32
SX, SW = 1284, 484
BACK, PICTURE, PAUSE, SEEK, REPLAY, NEXT, AGAIN, CLOSE, MORE = 9001, 9300, 9301, 9302, 9311, 9312, 9321, 9322, 9400
BLUE, GREY, NOTE, GREEN = 'FF0A84FF', 'FF8E8E93', 'FFA1A1A6', 'FF30D158'
ITEM, STEP = 152, 170
BW, BH = 520, 88                      # the two buttons over the finished picture
EW, EH = 760, 470                     # the "could not be played" card
prop = lambda key: 'Window().Property(tr.%s)' % key
state = lambda name: 'String.IsEqual(%s,%s)' % (prop('state'), name)
seen = lambda condition: '<visible>%s</visible>' % condition
on = lambda ident: 'Control.HasFocus(%d)' % ident
pic = lambda name: p.MEDIA + 'trailer_%s.png' % name


def pictures():
    def inside(x, y, w, h, r):
        dx, dy = max(r - (x + .5), x + .5 - (w - r), 0), max(r - (y + .5), y + .5 - (h - r), 0)
        return max(0, min(1, r - (dx * dx + dy * dy) ** .5 + .5)) if dx or dy else 1
    white = lambda w, h, r: p.png(w, h, lambda x, y: (255, 255, 255, int(255 * inside(x, y, w, h, r))))

    def ring(r, wide=6):
        """A 6 px ring round something with corners of r - 6."""
        s = 2 * r + 8
        return p.png(s, s, lambda x, y: (255, 255, 255, int(255 * inside(x, y, s, s, r) * (1 - (inside(x - wide, y - wide, s - 2 * wide, s - 2 * wide, r - wide)
                                                                                                if wide <= x < s - wide and wide <= y < s - wide else 0)))))
    corner = p.png(2 * PR + 8, 2 * PR + 8, lambda x, y: (0x1C, 0x1C, 0x1E, int(255 * (1 - inside(x, y, 2 * PR + 8, 2 * PR + 8, PR)))))      # the film has square corners: these lie over them
    fade = p.png(8, 112, lambda x, y: (0, 0, 0, int(199 * (y + .5) / 112)))
    return {'trailer_win.png': white(2 * WR + 8, 2 * WR + 8, WR), 'trailer_corners.png': corner, 'trailer_fade.png': fade, 'trailer_card.png': white(72, 72, 32),
            'trailer_row.png': white(72, 72, 32), 'trailer_row_ring.png': ring(38), 'trailer_pic_ring.png': ring(PR + 6), 'trailer_btn.png': white(BH + 8, BH, BH // 2),
            'trailer_btn_ring.png': ring(BH // 2 + 6), 'trailer_thumb.png': white(192, 108, 20), 'trailer_tag.png': white(36, 36, 16)}


def surface(x, y, w, h, name, colour, border, extra=''):
    return p.image(x, y, w, h, pic(name), colour, extra, border=border)


def pill(ident, x, y, w, words, white, moves, visible=''):
    """The board's .b: white with black words, or grey; a blue ring while chosen."""
    shown = seen(visible) if visible else ''
    return ('<control type="group"><left>%d</left><top>%d</top>%s' % (x, y, shown) + surface(-6, -6, w + 12, BH + 12, 'btn_ring', BLUE, BH // 2 + 6, seen(on(ident))) +
            surface(0, 0, w, BH, 'btn', p.WHITE if white else 'FF2C2C2E', BH // 2) + p.label(34, 0, w - 68, BH, words, 'wd_button', 'FF000000' if white else p.WHITE, 'center') +
            '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control></control>'
            % (ident, w, BH, moves))


def go(up='', down='', left='', right=''):
    """Moves: a control's number, a Kodi command, or a list of (condition, number)."""
    out = ''
    for tag, to in (('onup', up), ('ondown', down), ('onleft', left), ('onright', right)):
        for condition, target in (to if isinstance(to, list) else [('', to)] if to else []):
            out += '<%s%s>%s</%s>' % (tag, ' condition="%s"' % condition if condition else '', target, tag)
    return out


OTHERS = 'Integer.IsGreater(Container(%d).NumItems,0)' % MORE


def picture():
    still = p.image(PX, PY, PW, PH, '$INFO[%s]' % prop('still'), p.WHITE, seen('!%s | !Player.HasVideo' % state('playing')), '>scale', background=True)
    film = '<control type="videowindow"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (PX, PY, PW, PH, seen(state('playing')))
    paused = 'Player.Paused'
    y = PY + PH - 112
    bar = PX + 32 + 190
    room = PW - 64 - 190 - 110
    words = lambda x, w, text, align='left': p.label(x, y + 30, w, 72, text, 'wd_button', p.WHITE, align)
    controls = ('<control type="group">%s' % seen(state('playing')) + p.image(PX, y, PW, 112, pic('fade'), p.WHITE) +
                p.image(PX + 26, y + 38, 56, 56, p.MEDIA + 'avatar_s.png', BLUE, seen(on(PAUSE))) +
                p.icon(PX + 40, y + 52, 28, 'pause.png', p.WHITE, seen('!' + paused)) + p.icon(PX + 40, y + 52, 28, 'play.png', p.WHITE, seen(paused)) +
                '<control type="button" id="%d"><left>%d</left><top>%d</top><width>72</width><height>72</height><label></label><texturefocus /><texturenofocus />%s</control>'
                % (PAUSE, PX + 18, y + 30, go(PICTURE, [(OTHERS, MORE)], PICTURE, SEEK)) +
                words(PX + 92, 120, '$INFO[Player.Time]') + words(PX + PW - 32 - 100, 100, '$INFO[Player.Duration]', 'right') +
                surface(bar - 8, y + 53, room + 16, 26, 'tag', BLUE, 13, seen(on(SEEK))) + surface(bar - 4, y + 57, room + 8, 18, 'tag', 'FF000000', 9, seen(on(SEEK))) +
                p.image(bar, y + 61, room, 10, p.MEDIA + 'white.png', '4DFFFFFF') +
                '<control type="progress"><left>%d</left><top>%d</top><width>%d</width><height>10</height><info>Player.Progress</info><texturebg colordiffuse="00FFFFFF">%swhite.png</texturebg>'
                '<midtexture colordiffuse="%s">%swhite.png</midtexture></control>' % (bar, y + 61, room, p.MEDIA, BLUE, p.MEDIA) +
                '<control type="slider" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>48</height><action>seek</action><info>Player.Progress</info>'
                '<texturesliderbar colordiffuse="00FFFFFF">%swhite.png</texturesliderbar><textureslidernib colordiffuse="00FFFFFF">%swhite.png</textureslidernib>'
                '<textureslidernibfocus colordiffuse="00FFFFFF">%swhite.png</textureslidernibfocus>%s</control></control>'
                % (SEEK, bar, y + 42, room, p.MEDIA, p.MEDIA, p.MEDIA, go(PICTURE, [(OTHERS, MORE)], 'Seek(-10)', 'Seek(10)')))
    cover = ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s%s</control>'
             % (PICTURE, PX, PY, PW, PH, go(BACK, PAUSE, 'Seek(-10)', 'Seek(10)'), seen(state('playing'))))
    middle = PX + (PW - BW) // 2
    top = PY + (PH - 2 * BH - 20) // 2
    has_next = '!String.IsEmpty(%s)' % prop('next')
    ended = ('<control type="group">%s' % seen(state('ended')) + p.image(PX, PY, PW, PH, p.MEDIA + 'white.png', '8C000000') +
             pill(REPLAY, middle, top, BW, X('Replay'), True, go(BACK, [(has_next, NEXT), (OTHERS, MORE)], '', [(OTHERS, MORE)])) +
             pill(NEXT, middle, top + BH + 20, BW, '$INFO[%s]' % prop('next'), False, go(REPLAY, [(OTHERS, MORE)], '', [(OTHERS, MORE)]), has_next) + '</control>')
    round_ = '<left>%d</left><top>%d</top><width>108</width><height>108</height>' % (PX + PW // 2 - 54, PY + PH // 2 - 54)
    loading = ('<control type="group">%s<control type="image">%s<texture colordiffuse="47FFFFFF">%sload_track.png</texture></control>'
               '<control type="image">%s<texture colordiffuse="FFFFFFFF">%sload_arc.png</texture>'
               '<animation effect="rotate" end="-360" center="auto" time="900" loop="true" condition="true">Conditional</animation></control></control>'
               % (seen(state('loading')), round_, p.MEDIA, round_, p.MEDIA))          # the white busy circle (DEC-037)
    corners = surface(PX, PY, PW, PH, 'corners', p.WHITE, PR) + surface(PX - 6, PY - 6, PW + 12, PH + 12, 'pic_ring', BLUE, PR + 6, seen(on(PICTURE)))
    return still + film + cover + controls + ended + loading + corners


def failed():
    x, y = 642 - EW // 2, 454 - EH // 2
    inner = EW - 80
    return ('<control type="group">%s' % seen(state('failed')) + p.image(PX, PY, PW, PH, p.MEDIA + 'white.png', '9E000000') +
            surface(PX, PY, PW, PH, 'corners', p.WHITE, PR) + '<control type="group"><left>%d</left><top>%d</top>' % (x, y) +
            surface(0, 0, EW, EH, 'card', p.SURFACE, 32) + surface(EW // 2 - 50, 36, 100, 100, 'card', 'FF4A3410', 32) + p.icon(EW // 2 - 25, 61, 50, 'triangle-exclamation.png', 'FFFF9F0A') +
            p.label(20, 152, EW - 40, 50, X('This trailer could not be played.'), 'wd_tab', p.WHITE, 'center') +
            pill(AGAIN, 40, 226, inner, X('Try again'), True, go('', CLOSE, '', [(OTHERS, MORE)])) +
            pill(CLOSE, 40, 226 + BH + 16, inner, X('Close'), False, go(AGAIN, [(OTHERS, MORE)], '', [(OTHERS, MORE)])) + '</control></control>')


def others():
    def item(focused):
        up = '!String.IsEmpty(ListItem.Property(next))'
        out = surface(6, 18, SW, ITEM, 'row', 'FF30D158', 32, seen(up)) + surface(12, 24, SW - 12, ITEM - 12, 'row', 'FF1D3526', 26, seen(up))
        out += surface(6, 18, SW, ITEM, 'row', 'FF2C2C2E', 32, seen('!' + up))
        if focused:
            out += surface(0, 12, SW + 12, ITEM + 12, 'row_ring', BLUE, 38, seen(on(MORE)))
        out += p.image(28, 40, 192, 108, pic('thumb'), p.SURFACE) + p.image(28, 40, 192, 108, '$INFO[ListItem.Art(thumb)]', p.WHITE, '', '>scale', pic('thumb'), background=True)
        out += p.icon(28 + 80, 40 + 38, 32, 'play.png', 'E6FFFFFF')
        length = '!String.IsEmpty(ListItem.Label2)'
        out += ('<control type="textbox"><left>240</left><top>44</top><width>236</width><height>68</height><font>wd_button</font><textcolor>FFFFFFFF</textcolor>'
                '<label>$INFO[ListItem.Label]</label></control>')
        out += p.label(240, 112, 236, 34, '$INFO[ListItem.Label2]', 'wd_v12_small', GREY, 'left', seen(length))
        return out + surface(SW - 20 - 120, 0, 120, 36, 'tag', GREEN, 16, seen(up)) + p.label(SW - 140, 0, 120, 36, X('Up next'), 'wd_s_chip', 'FF000000', 'center', seen(up))
    back_to = [(state('playing'), PICTURE), (state('ended'), REPLAY), (state('failed'), AGAIN), ('', BACK)]
    return (p.label(SX + 8, PY - 4, SW, 34, '[UPPERCASE]%s[/UPPERCASE]' % X('More trailers for this title'), 'wd_pe_more', GREY,
                    'left', seen(OTHERS)) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>%s'
            '<scrolltime tween="cubic" easing="out">220</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (MORE, SX - 6, PY + 34, SW + 12, 4 * STEP + 24, go([('!' + state('failed'), BACK), ('', CLOSE)], '', back_to), SW + 12, STEP, item(False), SW + 12, STEP, item(True)))


def page():
    head = ('<control type="group">%s' % seen('!' + state('failed')) +
            '<control type="button" id="%d"><left>16</left><top>16</top><width>84</width><height>84</height><label></label><texturefocus /><texturenofocus />%s</control>'
            % (BACK, go('', [(state('playing'), PICTURE), (state('ended'), REPLAY), (OTHERS, MORE)], '', [(OTHERS, MORE)])) +
            focusring.image(16, 16, 84, 84, 42, BACK, True) + p.icon(38, 38, 40, 'chevron-left.png', BLUE) + '</control>')
    title = ('<control type="grouplist"><left>108</left><top>24</top><width>1640</width><height>68</height><orientation>horizontal</orientation><itemgap>24</itemgap>'
             '<control type="label"><width max="1400">auto</width><height>68</height><font>wd_page</font><textcolor>FFFFFFFF</textcolor><aligny>center</aligny><label>$INFO[%s]</label></control>'
             '<control type="label"><width>auto</width><height>72</height><font>wd_s_label</font><textcolor>%s</textcolor><aligny>center</aligny><label>%s</label></control></control>'
             % (prop('name'), GREY, X('Trailer')))
    caption = lambda words, shown: p.label(PX, PY + PH + 14, PW, 40, words, 'wd_body', NOTE, 'left', seen(shown))
    captions = (caption(X("Loading the trailer. The title's own picture shows while it loads."), state('loading')) +
                caption(X('Press OK on the picture to pause. Left and Right skip 10 seconds.'), state('playing')) + caption(X('The trailer has finished.'), state('ended')))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', '9E000000')
    body += ('<control type="group"><left>%d</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % ((W - WW) // 2, WW, WH) +
             surface(0, 0, WW, WH, 'win', p.SURFACE, WR) + title + picture() + captions + others() + failed() + head + '</control>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: the trailer window (board addon-windows-09) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>\n' % (BACK, body))


def opens(ident):
    """The click of a row of videos: the script reads the row (it is still on the screen) and plays the one that was chosen."""
    return ('<onclick>SetProperty(KodiIOS.Trailer.Row,%d,Home)</onclick><onclick>SetProperty(KodiIOS.Trailer.At,$INFO[Container(%d).CurrentItem],Home)</onclick>'
            '<onclick>RunScript(service.kodi.windows.bootstrap,trailer)</onclick>' % (ident, ident))


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, data in pictures().items():
        (media / name).write_bytes(data)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

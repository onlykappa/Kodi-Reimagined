"""Windows-only desktop Library show page (1080i/IOSLibraryShow.xml) for the 1920x1080 canvas.

Owner-approved mockup of 2026-12-13 (docs/design/windows-library-transfers-mockups.html, Board D): a wide page. The show's art across the top with the round
back button and the Select / ••• capsule, its title, then three evenly spaced number cards (episodes, size on Drive, ready for TV) that never overlap, the
season chips, and one slim row per episode: its still with the number, the title, one state line with a coloured dot, a thin bar while it moves and the round
Repair on a missing episode. A show with nothing on Drive yet gets a real empty state. Same ids and properties as the phone page, so library_manager.py fills
it unchanged. Nothing in the shared sources is edited.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import status_ui as u
import library_show_page as sp
sys.path.insert(0, str(HERE))
import librarymanager
import onepage

W, H = 1920, 1080
M = 72
FULL = W - 2 * M
HERO_H = 400
CARD_W, CARD_H, CARD_GAP = 360, 128, 24
ROW_H, ROW_GAP = 130, 8
THUMB_W, THUMB_H = 160, 90
HEAD_H = 422           # the art and the title, the first part of the page: everything scrolls together under the round buttons (Sir, 2026-12-26: one smooth page)
BAR = 9398            # the scroll bar of the show page's rows (item C): the same slim bar as Home


def numbers():
    out = ''
    for i, key in enumerate(('n.episodes', 'n.size', 'n.ready')):
        x = M + i * (CARD_W + CARD_GAP)
        out += (u.card(p, x, 0, CARD_W, CARD_H) + u.text(p, x + 28, 16, CARD_W - 40, 60, u.P(key), 'wd_page', u.P(key + '.tint')) +
                u.text(p, x + 28, 80, CARD_W - 40, 36, u.P(key + '.label'), 'wd_caption', p.GREY))
    return out


def seasons():
    out = ('<control type="grouplist"><left>%d</left><top>0</top><width>%d</width><height>72</height><orientation>horizontal</orientation>'
           '<itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>%s' % (M, FULL, librarymanager.drawn_again(u.has('season.0'))))
    for n in range(sp.SEASONS):
        k = 'season.%d' % n
        out += ('<control type="button" id="%d"><width min="140" max="320">auto</width><height>64</height><label>%s</label><font>wd_button</font>'
                '<textcolor>$INFO[Window().Property(%s.text)]</textcolor><focusedcolor>$INFO[Window().Property(%s.text)]</focusedcolor>'
                '<textoffsetx>32</textoffsetx><aligny>center</aligny>'
                '<texturenofocus border="27" colordiffuse="$INFO[Window().Property(%s.tint)]">%sr27.png</texturenofocus>'
                '<texturefocus border="27" colordiffuse="$INFO[Window().Property(%s.tint)]">%sr27.png</texturefocus>'
                '<visible>!String.IsEmpty(Window().Property(%s))</visible></control>') % (sp.SEASON + n, u.P(k), k, k, k, p.MEDIA, k, p.MEDIA, k)
    return out + '</control>'


def state(k, x, y, w):
    out = ''
    for name, tint in sp.DOTS:
        out += p.image(x, y + 8, 16, 16, p.MEDIA + 'dot.png', tint, '<visible>String.IsEqual(Window().Property(%sstate),%s)</visible>' % (k, name))
    return out + u.text(p, x + 28, y, w - 28, 32, u.P(k + 'line'), 'wd_caption', p.GREY)


def rows():
    out = ''
    tx = M + 20 + THUMB_W + 28
    side_w = 120
    for n in range(sp.SLOTS):
        k = 'ep.%d.' % n
        side = u.has(k + 'repair') + ' | ' + u.has(k + 'searching')
        tw = FULL - (tx - M) - 40
        b = u.row_back(p, k, FULL, ROW_H, M) + u.tap(p, sp.EP + n, M, 0, FULL, ROW_H)
        ty = (ROW_H - THUMB_H) // 2
        b += p.image(M + 20, ty, THUMB_W, THUMB_H, p.MEDIA + 'thumb16.png', p.SURFACE2, border=21)
        b += p.image(M + 20, ty, THUMB_W, THUMB_H, u.P(k + 'thumb'), p.WHITE, '', '>scale', p.MEDIA + 'thumb16.png', background=True)
        b += u.text(p, M + 32, ty + THUMB_H - 34, 100, 30, u.P(k + 'num'), 'wd_s_cap', p.WHITE)
        for wide, cond in ((tw, u.neg(side)), (tw - side_w, side)):
            b += '<control type="group"><visible>%s</visible>%s%s</control>' % (cond, u.text(p, tx, 22, wide, 44, u.P(k + 'title'), 'wd_button'), state(k, tx, 70, wide))
        b += '<control type="group"><visible>%s</visible>%s</control>' % (
            u.has(k + 'bar'), u.id_bar(p, sp.BAR + n, tx, ROW_H - 20, FULL - (tx - M) - 40 - side_w, 8, u.BLUE, texture='pill16.png', border=4))
        cx = M + FULL - 40 - 72
        disc = (p.image(cx, (ROW_H - 72) // 2, 72, 72, p.MEDIA + 'pill_134.png', '8CFF453A') + p.image(cx + 4, (ROW_H - 72) // 2 + 4, 64, 64, p.MEDIA + 'pill_134.png', p.SURFACE2))
        b += '<control type="group"><visible>%s</visible>%s%s</control>' % (
            u.has(k + 'repair') + ' + ' + u.neg(u.has(k + 'searching')), disc, u.glyph(p, cx + 36 - 16, (ROW_H - 32) // 2, 32, 'arrow-rotate-right.png', p.WHITE))
        b += '<control type="group"><visible>%s</visible>%s%s</control>' % (
            u.has(k + 'searching'), disc.replace('8CFF453A', '990A84FF'), u.glyph(p, cx + 36 - 14, (ROW_H - 28) // 2, 28, 'xmark.png', p.ACCENT))
        b += '<control type="group"><visible>%s</visible>%s</control>' % (side, u.tap(p, sp.REPAIR + n, M + FULL - 140, 0, 140, ROW_H))
        out += '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, ROW_H + ROW_GAP, u.has(k + 'title'), b)
    return out


def choice():
    h = 140
    b = u.card(p, M, 0, FULL, h) + u.text(p, M + 32, 22, FULL - 400, 48, 'Waiting for your choice', 'wd_heading')
    b += u.text(p, M + 32, 78, FULL - 400, 36, u.P('choice.line'), 'wd_caption', p.GREY)
    b += p.image(M + FULL - 252, h // 2 - 36, 212, 72, p.MEDIA + 'r21.png', u.SURF2, border=21)
    b += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>212</width><height>100</height><label>Choose</label><font>wd_button</font>'
          '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll>'
          '<texturefocus colordiffuse="14FFFFFF">%swhite.png</texturefocus><texturenofocus /></control>') % (sp.CHOOSE, M + FULL - 252, h // 2 - 50, p.ACCENT, p.ACCENT, p.MEDIA)
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, h + 24, u.has('choice.line'), b)


def empty_state():
    b = u.card(p, M, 0, FULL, 260)
    b += u.text(p, M, 70, FULL, 60, 'Nothing from this show is on Google Drive yet', 'wd_heading', p.WHITE, 'center')
    b += u.text(p, M, 140, FULL, 40, 'Find an episode and it appears here as soon as it starts copying.', 'wd_body', p.GREY, 'center')
    return '<control type="group"><width>%d</width><height>284</height><visible>%s</visible>%s</control>' % (W, u.has('empty'), b)


def menu():
    """The ••• menu (phone: library_show_page._menu), placed at the right of the 1920 canvas."""
    x, y = W - M - sp.MENU_W, 150
    b = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
         '<texturefocus colordiffuse="59000000">%swhite.png</texturefocus><texturenofocus colordiffuse="59000000">%swhite.png</texturenofocus></control>'
         % (sp.MENU_DIM, W, H, p.MEDIA, p.MEDIA))
    rows_ = ''
    for n in range(sp.MENU_ITEMS):
        k = 'menu.%d.' % n
        red = 'String.IsEqual(Window().Property(%sred),true)' % k
        r = '<control type="group"><top>%d</top>' % (n * sp.MENU_ROW)
        r += u.row_back(p, k, sp.MENU_W, sp.MENU_ROW, x=x, color='FA2C2C2E')
        r += p.image(x + 40, sp.MENU_ROW - 3, sp.MENU_W - 40, 3, p.MEDIA + 'white.png', '29EBEBF5', '<visible>!String.IsEmpty(Window().Property(menu.%d.label))</visible>' % (n + 1))
        r += u.glyph(p, x + 60, (sp.MENU_ROW - 44) // 2, 44, u.P(k + 'icon'), p.WHITE, '<visible>!%s</visible>' % red)
        r += u.glyph(p, x + 60, (sp.MENU_ROW - 44) // 2, 44, u.P(k + 'icon'), 'FFFF453A', '<visible>%s</visible>' % red)
        r += '<control type="group"><visible>!String.IsEmpty(Window().Property(%ssub))</visible>%s%s</control>' % (
            k, u.text(p, x + 130, 24, sp.MENU_W - 160, 56, u.P(k + 'label'), 'p_body', u.P(k + 'tint')), u.text(p, x + 130, 80, sp.MENU_W - 160, 44, u.P(k + 'sub'), 'p_cap', p.GREY))
        r += '<control type="group"><visible>String.IsEmpty(Window().Property(%ssub))</visible>%s</control>' % (
            k, u.text(p, x + 130, 0, sp.MENU_W - 160, sp.MENU_ROW, u.P(k + 'label'), 'p_body', u.P(k + 'tint')))
        r += u.tap(p, sp.MENU + n, x, 0, sp.MENU_W, sp.MENU_ROW)
        rows_ += '<control type="group"><visible>!String.IsEmpty(Window().Property(%slabel))</visible>%s</control></control>' % (k, r)
    b += '<control type="group"><top>%d</top>%s</control>' % (y, rows_)
    return ('<control type="group"><visible>!String.IsEmpty(Window().Property(menu))</visible>'
            '<animation effect="fade" start="0" end="100" time="180" tween="cubic" easing="out">Visible</animation>'
            '<animation effect="fade" start="100" end="0" time="120">Hidden</animation>%s</control>' % b)


def xml():
    hero = p.image(0, 0, W, HERO_H, u.P('fanart'), 'FFFFFFFF', aspect='>scale') + p.image(0, 0, W, HERO_H, p.MEDIA + 'fade_up.png', 'FF000000')
    head = u.text(p, M, 170, FULL - 520, 80, u.P('title'), 'wd_title') + u.text(p, M, 256, FULL - 520, 40, u.P('sub'), 'wd_body', p.GREY)
    items = ('<control type="group"><width>%d</width><height>%d</height>%s%s</control>' % (W, HEAD_H, hero + head, onepage.STOP_XML % (onepage.STOP, sp.BACK, sp.BACK)) +
             '<control type="group"><width>%d</width><height>%d</height>%s</control>' % (W, CARD_H + 32, numbers()) +
             '<control type="group"><width>%d</width><height>100</height><visible>%s</visible>%s</control>' % (W, u.neg(u.has('empty')) + ' + ' + u.has('season.1'), seasons()) +
             choice() + rows() + empty_state() + '<control type="group"><width>%d</width><height>160</height></control>' % W)
    lst = ('<control type="grouplist" id="%d"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime><pagecontrol>%d</pagecontrol>%s</control>' % (sp.LIST, W, BAR, items))
    pair_w = 360
    px = W - M - pair_w
    pair = (p.image(px, 40, pair_w, 96, p.MEDIA + 'pill_96.png', 'E01C1C1E', border=48) + p.image(px + pair_w - 130, 56, 3, 64, p.MEDIA + 'white.png', '24FFFFFF') +
            u.link(p, sp.SELECT, px, 40, pair_w - 130, 96, 'Select', 'center', 'wd_button', p.WHITE) +
            u.glyph(p, px + pair_w - 65 - 20, 40 + 28, 40, 'ellipsis.png', p.WHITE) +
            '<control type="button" id="%d"><left>%d</left><top>40</top><width>130</width><height>96</height><label></label><texturefocus colordiffuse="22FFFFFF" border="48">%spill_96.png</texturefocus><texturenofocus /></control>' % (sp.MORE, px + pair_w - 130, p.MEDIA))
    back = sp._round(p, u, sp.BACK, M, 'chevron-left.png')
    tex = lambda tag, colour: '<%s colordiffuse="%s">%swhite.png</%s>' % (tag, colour, p.MEDIA, tag)
    bar = ('<control type="scrollbar" id="%d"><left>1902</left><top>130</top><width>10</width><bottom>10</bottom>%s%s%s<textureslidernib /><textureslidernibfocus />'
           '<orientation>vertical</orientation><showonepage>false</showonepage></control>' % (BAR, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF')))
    controls = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + lst + bar + back + pair + menu()
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Library show page, Windows desktop (mockup of 2026-12-13, Board D) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>%s</controls></window>' % (sp.EP, controls))
    root = ET.fromstring(text.split('?>', 1)[1])
    onepage.links(root, next(c for c in root.iter('control') if c.get('id') == str(sp.LIST)), onepage.STOP, str(sp.BACK))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Library show page, Windows desktop (mockup of 2026-12-13, Board D) -->\n' + ET.tostring(root, encoding='unicode')


def install(skin):
    (Path(skin) / '1080i' / sp.WINDOW).write_text(xml(), encoding='utf-8')
    return [sp.WINDOW]

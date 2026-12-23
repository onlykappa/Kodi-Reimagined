"""Windows-only add-on settings: Kodi's own settings dialog for every add-on (1080i/DialogAddonSettings.xml) drawn as Version 1.2 Set 1 board 4
(40 Design/Boards/v1.2/addons-04-settings-mockups.html, approved by the owner 2026-12-22, with the Close button on the list pop-up).

Opened by Configure on the add-on page (and anywhere Kodi opens an add-on's settings). One design for every add-on: Back, the add-on's own icon and
"<name> settings" on the top line; its sections down the left (Kodi's category grouplist 3), Done, Cancel and Reset to defaults under them (Kodi's 28, 29
and 30); its settings as rows on the right (Kodi's grouplist 5, built from the templates 7-15 Kodi copies for every setting: buttons with their value on
the right, switches, lists, text boxes, sliders, group headings). Kodi does all the saving: Done saves, Cancel and Back keep things as they were.
Rows that need a switch turned on are drawn dimmed (Kodi disables them).

Separate rounded cards from templates that cannot know their place (see CARD TEXTURES below). Checked in kodi.exe 21.3, CGUIDialogSettingsBase:
- CreateSettings: the first group has no separator (11); every later one is separator, then its heading (14) when it has one, then its rows. Only a group with
  <control type="title"> can put the separator under the heading or hide it (none of the 36 add-ons looked at does; there the card above keeps a square end).
- DoProcess: while the focus is elsewhere Kodi still gives the open section "focus" and, on a toggle button, "selected": it draws alttexturefocus. The blue ring
  was in there, so it stayed on the section (beta 2). The ring is only in texturefocus now, which Kodi draws when the section really has the focus.
- An add-on's settings never get Kodi's own extra "reset" row (AllowResettingSettings is false).

Arrows: Up from the first setting reaches Back; Left goes to the sections, Down from the sections to Done, Cancel and Reset to defaults; Right returns to the
settings. The list pop-up (screen 2) and the keyboard are Kodi's shared select and keyboard dialogs, drawn with Set 2.
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(HERE))
import portrait as p
import capsule
import addonshome as home

NAME = 'DialogAddonSettings.xml'
W, H = home.W, home.H
M = 66                                  # board 4: 26 at 1/2.54
BLUE, FOCUS_FILL, RING = home.BLUE, home.FOCUS_FILL, home.RING
CAT_X, CAT_Y, CAT_W, CAT_H = M, 147, 450, 69
BTN_W, BTN_H = CAT_W, 72                # board 4 .act2: 24 at 1/3, a capsule
DONE_Y, CANCEL_Y, RESET_Y = 810, 894, 978  # board 4 .acts: bottom 10, 24 high, 4 apart, x 3
LIST_X, LIST_Y = 559, 147
LIST_W = W - M - LIST_X                 # 1295
ROW_H = 94
PAD = 32
BACK = 9001
LIST_FRAME = 9005                       # holds Kodi's list 5 and the end of its last card
ID = '$INFO[Window.Property(Addon.ID)]'
TITLE_NAME = 'Window(Home).Property(kr.addonsettings.name)'     # addon_settings_title.py
TITLE_ICON = 'Window(Home).Property(kr.addonsettings.icon)'


# CARD TEXTURES. Every row control is ROW_H high plus R of room above and below, and the lists' itemgap (-2R) takes that room back, so rows still sit ROW_H apart and
# overlap by it. In a row's picture the card starts R down: its top corners are always rounded, its bottom is square, and in the room below it paints the next row's
# corners and, in white, the line between the two. Kodi draws the next row over it: its rounded corners let the paint below fill them, and a strip that is LINE_A
# opaque lets the white through as the board's hairline (3D3D40). The first row of a card has nothing below it, so its corners show the black page and its strip is
# 18181A on 1C1C1E, no visible line. The separator and the end piece (cap) close the card above: they blacken that room and cut its two bottom corners.
R = 33                                  # setpage.CARD_R: 11 px corners x 3
LEAD = 24                               # rows start this much left of the card, so a value ends LEAD further in and the chevron fits after it (Kodi indents both ends alike)
GAP = 24                                # board .hd: margin-top 8, height 18, x 3
HEAD_H = 54
HAIR = 3
LINE_A = 0.855
FIRST_Y = 156                           # board .pane: top 44 + .hd margin 8, x 3
FIELD_W, FIELD_H = 540, 63              # board .fld is 360 wide; wider here so a longer typed value stays inside it
CAT_LIST_END = 801                      # nine sections fit above Done
RGB_S, RGB_S2, RGB_FILL, RGB_BLUE, RGB_GREY = (0x1C, 0x1C, 0x1E), (0x2C, 0x2C, 0x2E), (0x24, 0x24, 0x26), (0x0A, 0x84, 0xFF), (0x98, 0x98, 0x9E)
EDGE_L, EDGE_R = 64, 64                 # the parts of a row's picture that are not stretched
BOX_R = 33 + FIELD_W + 24               # and the right part of a row with a text box


def _over(top, share, under):
    """Colour `top` at `share` over an (r, g, b, a 0-1) pixel."""
    r, g, b, a = under
    out = share + a * (1 - share)
    if out <= 0:
        return (0, 0, 0, 0)
    mix = lambda t, u: (t * share + u * a * (1 - share)) / out
    return (mix(top[0], r), mix(top[1], g), mix(top[2], b), out)


def _px(pixel):
    return tuple(int(round(v)) for v in pixel[:3]) + (int(round(255 * pixel[3])),)


def _chevron(x, y, right, middle):
    """How much of the pixel the board's chevron covers: 11 wide, 20 high, its point at `right`."""
    x, y = x + 0.5 - (right - 1.8), abs(y + 0.5 - middle)
    along = min(max((-x * 9 + y * 9) / 162.0, 0), 1)                  # nearest point of the line from the point (0, 0) to (-9, 9)
    return min(1, max(0, 1.8 + 0.5 - ((x + 9 * along) ** 2 + (y - 9 * along) ** 2) ** 0.5))


def row_png(high, focused, lead=0, inset=PAD, extra=''):
    """A row's picture, high + 2R tall; extra: 'open' (a chevron at the right) or 'field' (the box typed text sits in)."""
    right = BOX_R if extra == 'field' else EDGE_R
    width = EDGE_L + 4 + right
    inset = max(inset, R + 1)                                         # the white under the line stays clear of the rounded corners

    def pixel(x, y):
        y -= R
        out = (0, 0, 0, 0)
        if x < lead or y < 0:
            return out
        if y >= high:                                                   # room below: the next row's corners, and the line, white under its strip
            line = y < high + HAIR and lead + inset <= x < width - inset
            return (255, 255, 255, 255) if line else RGB_S + (255,)
        cx, cw = x - lead, width - lead
        card = p.coverage(cx, y, cw, high + 2 * R, R)                   # round top, square bottom
        strip = not focused and y < HAIR and inset <= cx < cw - inset
        out = _over(RGB_S, card * (LINE_A if strip else 1), out)
        if focused:
            outer, inner = p.coverage(cx, y, cw, high, R), p.coverage(cx, y, cw, high, R, RING)
            if y < high / 2.0:                                          # above, the paint of the row before shows round the ring
                out = (0, 0, 0, 0)
            out = _over(RGB_BLUE, outer, out)
            out = _over(RGB_FILL, inner, out)
        if extra == 'open':
            out = _over(RGB_GREY, _chevron(x, y, width - 33, high / 2.0), out)
        elif extra == 'field':
            out = _over(RGB_S2, p.coverage(x - (width - 33 - FIELD_W), y - (high - FIELD_H) // 2, FIELD_W, FIELD_H, 18)
                        if x >= width - 33 - FIELD_W and x < width - 33 and (high - FIELD_H) // 2 <= y < (high + FIELD_H) // 2 else 0, out)
        return _px(out)
    return p.png(width, high + 2 * R, pixel)


def cap_png(lead=0, gap=0):
    """The end of a card: R of black corner cuts over its last row, then black over the room below it (and the gap to the next card)."""
    width = EDGE_L + 4 + EDGE_R

    def pixel(x, y):
        if x < lead:
            return (0, 0, 0, 0)
        if y >= R:
            return (0, 0, 0, 255)
        return (0, 0, 0, int(round(255 * (1 - p.coverage(x - lead, y + R, width - lead, 2 * R, R)))))
    return p.png(width, 2 * R + gap, pixel)


TEXTURES = {
    'as_row.png': lambda: row_png(ROW_H, False, LEAD), 'as_row_f.png': lambda: row_png(ROW_H, True, LEAD),
    'as_open.png': lambda: row_png(ROW_H, False, LEAD, PAD, 'open'), 'as_open_f.png': lambda: row_png(ROW_H, True, LEAD, PAD, 'open'),
    'as_field.png': lambda: row_png(ROW_H, False, LEAD, PAD, 'field'), 'as_field_f.png': lambda: row_png(ROW_H, True, LEAD, PAD, 'field'),
    'as_cat.png': lambda: row_png(CAT_H, False, 0, 28), 'as_cat_f.png': lambda: row_png(CAT_H, True, 0, 28),
    'as_gap.png': lambda: cap_png(LEAD, GAP), 'as_cap.png': lambda: cap_png(LEAD), 'as_catcap.png': lambda: cap_png()}
EDGES = '%d,0,%d,0' % (EDGE_L, EDGE_R)


def _row_textures(name='row'):
    border = '%d,0,%d,0' % (EDGE_L, BOX_R) if name == 'field' else EDGES
    return ('<texturefocus border="%s">%sas_%s_f.png</texturefocus><texturenofocus border="%s">%sas_%s.png</texturenofocus>'
            % (border, p.MEDIA, name, border, p.MEDIA, name))


def _text():
    return ('<font>wd_v12_name</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><disabledcolor>%s</disabledcolor>'
            '<align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx>' % (p.WHITE, p.WHITE, p.DIM, LEAD + PAD))


def _hit(width, high):
    """The mouse gets the row as drawn, not the room above and below it (it overlaps the rows next to it)."""
    return '<hitrect x="0" y="%d" w="%d" h="%d" />' % (R, width, high)


def templates():
    """The controls Kodi copies for every setting and section (Kodi's ids 7-15 and 10)."""
    wide = LEAD + LIST_W
    base = '<width>%d</width><height>%d</height>%s' % (wide, ROW_H + 2 * R, _hit(wide, ROW_H))
    M_ = p.MEDIA
    chev = (p.ICONS + 'chevron-left.png', p.ICONS + 'chevron-right.png')
    value = '<label2></label2>'
    # The open section keeps its blue words (Kodi gives it "focus" all the time, see above); only the moving ring is blue besides them.
    section = ('<control type="togglebutton" id="10"><width>%d</width><height>%d</height>%s<label></label><font>wd_v12_name</font><textcolor>%s</textcolor>'
               '<focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx>%s'
               '<alttexturefocus border="%s">%sas_cat.png</alttexturefocus><alttexturenofocus border="%s">%sas_cat.png</alttexturenofocus><altlabel></altlabel></control>'
               % (CAT_W, CAT_H + 2 * R, _hit(CAT_W, CAT_H), p.WHITE, p.ACCENT, 28, _row_textures('cat'), EDGES, M_, EDGES, M_))
    return (section +
            '<control type="button" id="7">%s%s%s%s</control>' % (base, _row_textures('open'), _text(), value) +
            ('<control type="radiobutton" id="8">%s%s%s<textwidth>%d</textwidth><radiowidth>128</radiowidth><radioheight>58</radioheight><radioposx>%d</radioposx>'
             '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
             '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
             '<textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled><textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>'
             '</control>') % (base, _row_textures(), _text(), LIST_W - 2 * PAD - 128 - 24, wide - PAD - 128, M_, M_, M_, M_, M_, M_) +
            ('<control type="spincontrolex" id="9">%s%s%s<spinwidth>30</spinwidth><spinheight>30</spinheight><spinposx>%d</spinposx>'
             '<textureup colordiffuse="%s">%s</textureup><textureupfocus colordiffuse="%s">%s</textureupfocus>'
             '<texturedown colordiffuse="%s">%s</texturedown><texturedownfocus colordiffuse="%s">%s</texturedownfocus>'
             '<textureupdisabled colordiffuse="%s">%s</textureupdisabled><texturedowndisabled colordiffuse="%s">%s</texturedowndisabled></control>')
            % (base, _row_textures(), _text(), PAD, p.GREY, chev[1], p.WHITE, chev[1], p.GREY, chev[0], p.WHITE, chev[0], p.SEP, chev[1], p.SEP, chev[0]) +
            '<control type="edit" id="12">%s%s%s<hinttext>Not set</hinttext></control>' % (base, _row_textures('field'), _text()) +
            ('<control type="sliderex" id="13">%s%s%s<sliderwidth>300</sliderwidth><sliderheight>14</sliderheight><textwidth>%d</textwidth>'
             '<texturesliderbar border="7" colordiffuse="FF48484A">%sdot.png</texturesliderbar>'
             '<textureslidernib colordiffuse="%s">%sknob.png</textureslidernib><textureslidernibfocus colordiffuse="%s">%sknob.png</textureslidernibfocus></control>')
            % (base, _row_textures(), _text(), LIST_W - PAD - 300 - 300, M_, p.WHITE, M_, BLUE, M_) +
            ('<control type="label" id="14"><width>%d</width><height>%d</height><font>wd_button</font><textcolor>%s</textcolor>'
             '<align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx></control>') % (wide, HEAD_H + 2 * R, p.GREY, LEAD + PAD) +
            ('<control type="colorbutton" id="15">%s%s%s<colorwidth>56</colorwidth><colorheight>56</colorheight><colorposx>%d</colorposx>'
             '<texturecolormask>%sdot.png</texturecolormask><texturecolordisabledmask>%sdot.png</texturecolordisabledmask></control>')
            % (base, _row_textures(), _text(), wide - PAD - 56, M_, M_) +
            '<control type="image" id="11"><width>%d</width><height>%d</height><texture border="%s">%sas_gap.png</texture></control>' % (wide, GAP + 2 * R, EDGES, M_))


def _pill(ident, y, text, fill, ink, moves):
    """Done (white), Cancel and Reset to defaults (grey) under the sections: Kodi's own 28, 29 and 30, their labels drawn here."""
    return (capsule.button(ident, CAT_X, y, BTN_W, BTN_H, fill) +        # board 4 .act2.f: a black gap, then the blue ring
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><textcolor>00FFFFFF</textcolor>'
            '<focusedcolor>00FFFFFF</focusedcolor><disabledcolor>00FFFFFF</disabledcolor><texturefocus /><texturenofocus />%s</control>' % (ident, CAT_X, y, BTN_W, BTN_H, moves) +
            capsule.words(CAT_X, y, BTN_W, BTN_H, text, ink))


def _section_ends():
    """The rounded end of the sections' card. Its place follows from how many there are; when they scroll, it sits at the list's foot once the last one shows."""
    image = '<control type="image"><left>%d</left>%s<width>%d</width><height>%d</height><texture border="%s">%sas_catcap.png</texture><visible>%s</visible></control>'
    fits = '!Container(3).HasNext + !Container(3).HasPrevious'
    out = ''.join(image % (CAT_X, '<top>%d</top>' % (CAT_Y + n * CAT_H - R), CAT_W, 2 * R, EDGES, p.MEDIA, '%s + Integer.IsEqual(Container(3).NumItems,%d)' % (fits, n))
                  for n in range(1, 13))                               # 12: a 3:2 screen's list
    return out + image % (CAT_X, '<bottom>%d</bottom>' % (H - CAT_LIST_END), CAT_W, 2 * R, EDGES, p.MEDIA, 'Container(3).HasPrevious + !Container(3).HasNext')


def page():
    hidden = ''.join('<control type="button" id="%d"><width>1</width><height>1</height><visible>false</visible><texturefocus /><texturenofocus /></control>' % i for i in (20,))
    heading = ('<control type="label" id="2"><left>0</left><top>0</top><width>1</width><height>1</height><textcolor>00FFFFFF</textcolor><font>wd_caption</font></control>'
               '<control type="label" id="6"><left>0</left><top>0</top><width>1</width><height>1</height><textcolor>00FFFFFF</textcolor><font>wd_caption</font></control>')
    # board 4: "<add-on> settings" and its icon, set by addon_settings_title.py when the page opens (beta 1: a bare "settings"); until then Kodi's own heading
    named = '!String.IsEmpty(%s)' % TITLE_NAME
    import setpage as sp                                                # here, not above: setpage.py takes this page's measures
    tx = sp.TITLE_X + 84 + 27                                           # board .sh: a 28 px icon, 9 px, the name
    title = (p.image(sp.TITLE_X, 27, 84, 84, '$INFO[%s]' % TITLE_ICON, p.WHITE, '<visible>!String.IsEmpty(%s)</visible>' % TITLE_ICON, '>keep',
                     diffuse=p.MEDIA + 'tile_mask.png') +
             p.label(tx, 28, 1500, 81, '[B]$INFO[%s] settings[/B]' % TITLE_NAME, 'wd_v12_head', p.WHITE, 'left',
                     '<scroll>false</scroll><visible>%s</visible>' % named) +
             p.label(tx, 28, 1500, 81, '[B]$INFO[Control.GetLabel(2)][/B]', 'wd_v12_head', p.WHITE, 'left',
                     '<scroll>false</scroll><visible>String.IsEmpty(%s)</visible>' % TITLE_NAME))
    # Back is Cancel: nothing changes (board 4). 6 lower than on our settings pages: the board centres it on the icon.
    back = ('<control type="group"><left>0</left><top>6</top><width>%d</width><height>130</height>%s</control>'
            % (W, sp.back_button(5, 5, '<onclick>SendClick(29)</onclick>') + title))
    cats = ('<control type="grouplist" id="3"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation><itemgap>%d</itemgap>'
            '<onright>5</onright><onup>%d</onup><ondown>28</ondown><onleft>3</onleft></control>' % (CAT_X, CAT_Y - R, CAT_W, H - CAT_LIST_END, -2 * R, BACK) +
            _section_ends())
    # List 5 is as tall as its settings, up to the page's foot, and the last card's rounded end follows it (an outer list places the two one after the other).
    # min on the outer list: an empty group list tells its children it is 0 high, and 5's 100% is worked out before Kodi adds the settings.
    settings = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><bottom>0</bottom>'
                '<control type="grouplist" id="%d"><left>0</left><top>0</top><width>%d</width><height min="100%%" max="100%%">auto</height><orientation>vertical</orientation>'
                '<itemgap>%d</itemgap><onup>%d</onup><onleft>3</onleft><onright>5</onright>'
                '<control type="grouplist" id="5"><left>0</left><top>0</top><width>%d</width><height min="1" max="100%%">auto</height><orientation>vertical</orientation>'
                '<itemgap>%d</itemgap><usecontrolcoords>false</usecontrolcoords><onup>%d</onup><onleft>3</onleft><onright>5</onright>'
                '<scrolltime tween="cubic" easing="out">250</scrolltime></control>'
                '<control type="image"><width>%d</width><height>%d</height><texture border="%s">%sas_cap.png</texture>'
                '<visible>!Container(5).HasNext</visible></control></control></control>'
                % (LIST_X - LEAD, FIRST_Y - R, LEAD + LIST_W, LIST_FRAME, LEAD + LIST_W, -2 * R, BACK, LEAD + LIST_W, -2 * R, BACK, LEAD + LIST_W, 2 * R, EDGES, p.MEDIA))
    buttons = (_pill(28, DONE_Y, 'Done', p.WHITE, 'FF000000', '<onup>3</onup><ondown>29</ondown><onright>5</onright><onleft>28</onleft>') +
               _pill(29, CANCEL_Y, 'Cancel', 'FF2C2C2E', p.WHITE, '<onup>28</onup><ondown>30</ondown><onright>5</onright><onleft>29</onleft>') +
               _pill(30, RESET_Y, 'Reset to defaults', 'FF2C2C2E', p.WHITE, '<onup>29</onup><ondown>30</ondown><onright>5</onright><onleft>30</onleft>'))
    # 16:10 and 3:2 (beta 1): Done, Cancel and Reset sit in a 1080 frame pinned to the canvas bottom, and the sections end above them
    foot = '<control type="group"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height>%s</control>' % (W, H, buttons)
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + heading + hidden + templates() + back + cats + settings + foot)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: add-on settings, desktop (Version 1.2 board 4) -->\n'
            '<window><defaultcontrol always="true">5</defaultcontrol><onload>RunScript(service.kodi.windows.bootstrap,addon_settings_title)</onload>'
            '<onunload>ClearProperty(kr.addonsettings.name,home)</onunload><onunload>ClearProperty(kr.addonsettings.icon,home)</onunload>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % body)


def install(skin):
    done = []
    media = Path(skin) / 'extras' / 'portrait'
    if media.is_dir():
        for name, draw in TEXTURES.items():
            data = draw()
            if not (media / name).is_file() or (media / name).read_bytes() != data:
                (media / name).write_bytes(data)
                done.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if not (target.is_file() and target.read_text(encoding='utf-8') == text):
        target.write_text(text, encoding='utf-8')
        done.append(NAME)
    return done

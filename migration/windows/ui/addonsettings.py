"""Windows-only add-on settings: Kodi's own settings dialog for every add-on (1080i/DialogAddonSettings.xml) drawn as Version 1.2 Set 1 board 4
(40 Design/Boards/v1.2/addons-04-settings-mockups.html, approved by the owner 2026-12-22, with the Close button on the list pop-up).

Opened by Configure on the add-on page (and anywhere Kodi opens an add-on's settings). One design for every add-on: Back, the add-on's own icon and
"<name> settings" on the top line; its sections down the left (Kodi's category grouplist 3), Done, Cancel and Reset to defaults under them (Kodi's 28, 29
and 30); its settings as rows on the right (Kodi's grouplist 5, built from the templates 7-15 Kodi copies for every setting: buttons with their value on
the right, switches, lists, text boxes, sliders, group headings). Kodi does all the saving: Done saves, Cancel and Back keep things as they were.
Rows that need a switch turned on are drawn dimmed (Kodi disables them). Focus: the board's blue outline around the focused row (focus_row.png, made here).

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
FOCUS_TEXTURE = 'focus_row.png'
W, H = home.W, home.H
M = 66                                  # board 4: 26 at 1/2.54
BLUE, FOCUS_FILL, RING = home.BLUE, home.FOCUS_FILL, home.RING
CAT_X, CAT_Y, CAT_W, CAT_H = M, 147, 450, 69
BTN_W, BTN_H = CAT_W, 72                # board 4 .act2: 24 at 1/3, a capsule
DONE_Y, CANCEL_Y, RESET_Y = 808, 892, 975
LIST_X, LIST_Y = 559, 147
LIST_W = W - M - LIST_X                 # 1295
ROW_H = 94
PAD = 32
BACK = 9001
ID = '$INFO[Window.Property(Addon.ID)]'
TITLE_NAME = 'Window(Home).Property(kr.addonsettings.name)'     # addon_settings_title.py
TITLE_ICON = 'Window(Home).Property(kr.addonsettings.icon)'


def focus_png():
    """A rounded row with the board's focus: the lighter fill inside a blue outline RING wide. 64 x 64, corner 26, drawn 9-sliced (border 26)."""
    blue, fill = (0x0A, 0x84, 0xFF), (0x24, 0x24, 0x26)

    def pixel(x, y):
        outer = p.coverage(x, y, 64, 64, 26)
        inner = p.coverage(x, y, 64, 64, 26, RING)
        if outer <= 0:
            return (0, 0, 0, 0)
        share = inner / outer
        return tuple(int(round(f * share + b * (1 - share))) for f, b in zip(fill, blue)) + (int(255 * outer),)
    return p.png(64, 64, pixel)


def _row_textures():
    return ('<texturefocus border="26">%s%s</texturefocus><texturenofocus border="26" colordiffuse="%s">%sround_s.png</texturenofocus>'
            % (p.MEDIA, FOCUS_TEXTURE, p.SURFACE, p.MEDIA))


def _text():
    return ('<font>wd_v12_name</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><disabledcolor>%s</disabledcolor>'
            '<align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx>' % (p.WHITE, p.WHITE, p.DIM, PAD))


def templates():
    """The controls Kodi copies for every setting and section (Kodi's ids 7-15 and 10)."""
    base = '<width>%d</width><height>%d</height>' % (LIST_W, ROW_H)
    M_ = p.MEDIA
    chev = (p.ICONS + 'chevron-left.png', p.ICONS + 'chevron-right.png')
    value = '<label2></label2>'
    section = ('<control type="togglebutton" id="10"><width>%d</width><height>%d</height><label></label><font>wd_v12_body</font><textcolor>%s</textcolor>'
               '<focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx>'
               '<texturefocus border="26">%s%s</texturefocus><texturenofocus colordiffuse="%s">%swhite.png</texturenofocus>'
               '<alttexturefocus border="26">%s%s</alttexturefocus><alttexturenofocus colordiffuse="%s">%swhite.png</alttexturenofocus><altlabel></altlabel></control>'
               % (CAT_W, CAT_H, p.WHITE, p.WHITE, 28, M_, FOCUS_TEXTURE, p.SURFACE, M_, M_, FOCUS_TEXTURE, p.SURFACE, M_))   # Sir (beta 1): no blue bar on the current section; only the moving ring
    return (section +
            '<control type="button" id="7">%s%s%s%s</control>' % (base, _row_textures(), _text(), value) +
            ('<control type="radiobutton" id="8">%s%s%s<textwidth>%d</textwidth><radiowidth>128</radiowidth><radioheight>58</radioheight><radioposx>%d</radioposx>'
             '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
             '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
             '<textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled><textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>'
             '</control>') % (base, _row_textures(), _text(), LIST_W - 2 * PAD - 128 - 24, LIST_W - PAD - 128, M_, M_, M_, M_, M_, M_) +
            ('<control type="spincontrolex" id="9">%s%s%s<spinwidth>30</spinwidth><spinheight>30</spinheight><spinposx>%d</spinposx>'
             '<textureup colordiffuse="%s">%s</textureup><textureupfocus colordiffuse="%s">%s</textureupfocus>'
             '<texturedown colordiffuse="%s">%s</texturedown><texturedownfocus colordiffuse="%s">%s</texturedownfocus>'
             '<textureupdisabled colordiffuse="%s">%s</textureupdisabled><texturedowndisabled colordiffuse="%s">%s</texturedowndisabled></control>')
            % (base, _row_textures(), _text(), PAD, p.DIM, chev[1], p.WHITE, chev[1], p.DIM, chev[0], p.WHITE, chev[0], p.SEP, chev[1], p.SEP, chev[0]) +
            '<control type="edit" id="12">%s%s%s<hinttext>Not set</hinttext></control>' % (base, _row_textures(), _text()) +
            ('<control type="sliderex" id="13">%s%s%s<sliderwidth>300</sliderwidth><sliderheight>14</sliderheight><textwidth>%d</textwidth>'
             '<texturesliderbar border="7" colordiffuse="FF48484A">%sdot.png</texturesliderbar>'
             '<textureslidernib colordiffuse="%s">%sknob.png</textureslidernib><textureslidernibfocus colordiffuse="%s">%sknob.png</textureslidernibfocus></control>')
            % (base, _row_textures(), _text(), LIST_W - PAD - 300 - 300, M_, p.WHITE, M_, BLUE, M_) +
            ('<control type="label" id="14"><width>%d</width><height>62</height><font>wd_caption</font><textcolor>%s</textcolor>'
             '<align>left</align><aligny>bottom</aligny><textoffsetx>%d</textoffsetx></control>') % (LIST_W, p.GREY, PAD) +
            ('<control type="colorbutton" id="15">%s%s%s<colorwidth>56</colorwidth><colorheight>56</colorheight><colorposx>%d</colorposx>'
             '<texturecolormask>%sdot.png</texturecolormask><texturecolordisabledmask>%sdot.png</texturecolordisabledmask></control>')
            % (base, _row_textures(), _text(), LIST_W - PAD - 56, M_, M_) +
            '<control type="image" id="11"><width>%d</width><height>16</height><texture /></control>' % LIST_W)


def _pill(ident, y, text, fill, ink, moves):
    """Done (white), Cancel and Reset to defaults (grey) under the sections: Kodi's own 28, 29 and 30, their labels drawn here."""
    return (capsule.button(ident, CAT_X, y, BTN_W, BTN_H, fill) +        # board 4 .act2.f: a black gap, then the blue ring
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><textcolor>00FFFFFF</textcolor>'
            '<focusedcolor>00FFFFFF</focusedcolor><disabledcolor>00FFFFFF</disabledcolor><texturefocus /><texturenofocus />%s</control>' % (ident, CAT_X, y, BTN_W, BTN_H, moves) +
            capsule.words(CAT_X, y, BTN_W, BTN_H, text, ink))


def page():
    hidden = ''.join('<control type="button" id="%d"><width>1</width><height>1</height><visible>false</visible><texturefocus /><texturenofocus /></control>' % i for i in (20,))
    heading = ('<control type="label" id="2"><left>0</left><top>0</top><width>1</width><height>1</height><textcolor>00FFFFFF</textcolor><font>wd_caption</font></control>'
               '<control type="label" id="6"><left>0</left><top>0</top><width>1</width><height>1</height><textcolor>00FFFFFF</textcolor><font>wd_caption</font></control>')
    # board 4: "<add-on> settings" and its icon, set by addon_settings_title.py when the page opens (beta 1: a bare "settings"); until then Kodi's own heading
    named = '!String.IsEmpty(%s)' % TITLE_NAME
    title = (p.image(M + 78 + 24, 28, 81, 81, '$INFO[%s]' % TITLE_ICON, p.WHITE, '<visible>!String.IsEmpty(%s)</visible>' % TITLE_ICON, '>keep',
                     diffuse=p.MEDIA + 'tile_mask.png') +
             p.label(M + 78 + 24 + 81 + 30, 28, 1300, 81, '[B]$INFO[%s] settings[/B]' % TITLE_NAME, 'wd_page', p.WHITE, 'left',
                     '<scroll>false</scroll><visible>%s</visible>' % named) +
             p.label(M + 78 + 24 + 81 + 30, 28, 1300, 81, '[B]$INFO[Control.GetLabel(2)][/B]', 'wd_page', p.WHITE, 'left',
                     '<scroll>false</scroll><visible>String.IsEmpty(%s)</visible>' % TITLE_NAME))
    back = home.back(5, 5, '<onclick>SendClick(29)</onclick>', M)       # Back is Cancel: nothing changes (board 4)
    cats = (p.surface(CAT_X, CAT_Y, CAT_W, CAT_H * 9, 'round_s.png', p.SURFACE, home.CARD_R, '<visible>Integer.IsGreater(Container(3).NumItems,0)</visible>') +
            '<control type="grouplist" id="3"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
            '<onright>5</onright><onup>%d</onup><ondown>28</ondown><onleft>3</onleft></control>' % (CAT_X, CAT_Y, CAT_W, H - (DONE_Y - 30), BACK))
    settings = ('<control type="grouplist" id="5"><left>%d</left><top>%d</top><width>%d</width><bottom>30</bottom><orientation>vertical</orientation>'
                '<itemgap>2</itemgap><usecontrolcoords>false</usecontrolcoords><onup>%d</onup><onleft>3</onleft><onright>5</onright>'
                '<scrolltime tween="cubic" easing="out">250</scrolltime></control>' % (LIST_X, LIST_Y, LIST_W, BACK))
    buttons = (_pill(28, DONE_Y, 'Done', p.WHITE, 'FF000000', '<onup>3</onup><ondown>29</ondown><onright>5</onright><onleft>28</onleft>') +
               _pill(29, CANCEL_Y, 'Cancel', 'FF2C2C2E', p.WHITE, '<onup>28</onup><ondown>30</ondown><onright>5</onright><onleft>29</onleft>') +
               _pill(30, RESET_Y, 'Reset to defaults', 'FF2C2C2E', p.WHITE, '<onup>29</onup><ondown>30</ondown><onright>5</onright><onleft>30</onleft>'))
    # 16:10 and 3:2 (beta 1): Done, Cancel and Reset sit in a 1080 frame pinned to the canvas bottom, and the sections end above them
    foot = '<control type="group"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height>%s</control>' % (W, H, buttons)
    body = (p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + heading + hidden + templates() + back + title + cats + settings + foot)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: add-on settings, desktop (Version 1.2 board 4) -->\n'
            '<window><defaultcontrol always="true">5</defaultcontrol><onload>RunScript(service.kodi.windows.bootstrap,addon_settings_title)</onload>'
            '<onunload>ClearProperty(kr.addonsettings.name,home)</onunload><onunload>ClearProperty(kr.addonsettings.icon,home)</onunload>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % body)


def install(skin):
    done = []
    media = Path(skin) / 'extras' / 'portrait' / FOCUS_TEXTURE
    data = focus_png()
    if media.parent.is_dir() and (not media.is_file() or media.read_bytes() != data):
        media.write_bytes(data)
        done.append(FOCUS_TEXTURE)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if not (target.is_file() and target.read_text(encoding='utf-8') == text):
        target.write_text(text, encoding='utf-8')
        done.append(NAME)
    return done

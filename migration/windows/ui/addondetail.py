"""Windows-only add-on page: Kodi's own add-on dialog (1080i/DialogAddonInfo.xml) redrawn as Version 1.2 Set 1 board 3
(40 Design/Boards/v1.2/addons-03-detail-mockups.html, approved by the owner 2026-12-22).

Kodi opens this dialog for an add-on pressed in any of its add-on lists, and does every action itself through fixed control ids. As on the phone
(bundled-bootstrap resources/lib/addon_info_page.py), each id stays as a 1x1 button drawn as nothing and the drawn controls press it with SendClick:
6 Install / Uninstall, 7 Enable / Disable, 8 Update, 9 Settings, 10 Dependencies, 12 Open / Run / Use, 14 Versions. 13 (Auto-update) is Kodi's own
radio button, drawn as the board's switch. So nothing here changes an add-on itself; Kodi asks before it uninstalls.

Screen 1: the add-on's own art across the top fading to black, its own icon, name, "author · kind · Version x" and a chip on the right (Update ready, or
Off). Actions on the left: Open (Turn on when the add-on is off: Kodi cannot open a disabled add-on), Configure, Update (only when Kodi has one); under them
Enabled and Auto-update switches and a red Uninstall. Facts on the right: the description, then Dependencies, Changelog (What changed) and Versions
(x installed). Screen 2: Kodi disables Enabled and Uninstall for add-ons the app cannot work without, and those rows are not drawn. Screen 3: Changelog
opens a card over the page (Done or Back closes it). Focus starts on the first action; Up from it reaches Back.
"""
from itertools import combinations
from pathlib import Path
import re
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import capsule
import addonshome as home
import addonparts as ap

NAME = 'DialogAddonInfo.xml'
MARKER = '<!-- Kodi Reimagined: add-on page, desktop (Version 1.2 board 3) -->'
W, H = home.W, home.H
M = 66                                  # board 3: 26 at 1/2.54
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
GREEN, RED = 'FF30D158', 'FFFF453A'
HERO_H = 380
ICON = 172
LEFT_W = 816
RIGHT_X = 920
RIGHT_W = W - M - RIGHT_X               # 934
# board 3 .btns: .bt 30 px tall (90), three across the 272 px left column with 8 px gaps (256 each). Each sits in a slot with EDGE all round, so the
# ring (12 outside the pill) is inside the grouplist, which clips what lies outside it (beta 1: the ring was cut off at the top and bottom)
BTN_Y, BTN_H = 368, capsule.BT_H
EDGE = 2 * capsule.GAP
BTN_W = (LEFT_W - 2 * capsule.STACK) // 3
BTN_GAP = capsule.STACK
ROW_H = 97
CARD_Y = BTN_Y + BTN_H + 30             # 488: .btns margin-bottom 10
DESC_Y, DESC_H = BTN_Y, 196
LINE = 3408 / 2816 * 33                             # Kodi's line of the body font (Inter 33: (2728 + 680) / 2816 x 33); the description box is whole lines high
DESC_LINES = 4
DESC_TEXT = 9465                         # the description textbox; Container(9465).HasNext: Kodi cut it at DESC_LINES
MORE_W = 64                              # Advisor (e): a cut description ends in "…", on a card-coloured end of the last line
LIFT = 100                              # taller screens (16:10, 3:2): the page is centred, and the art reaches up this far above it to the top edge
FACTS_Y = DESC_Y + DESC_H + 32          # 596
BACK = 9001
OPEN, CONFIGURE, UPDATE, TURN_ON_ID, INSTALL = 9451, 9452, 9453, 9454, 9455
ENABLED, AUTO, UNINSTALL = 9461, 13, 9463   # 13 is Kodi's own Auto-update radio button
REMIND = 9466                                # VPN reminder (board addon-windows-08 screen 4)
ALSO = 9464                                  # not installed (board 5 screen 4): Also installs, Kodi's dependencies list
DEPS, LOG, VERSIONS = 9471, 9472, 9473
BUTTONS, LEFT, FACTS = 9450, 9460, 9470
NO_BUTTON = 9459                             # no_button()
DONE, LOG_BAR, SHIELD = 9502, 9504, 9505
DONE_W = 330
CARRIERS = (6, 7, 8, 9, 10, 12, 14)
# The add-ons that come with the app (board addon-windows-06 screen 3): Open, Configure and words. Their installed version starts with "1:" (scripts/windows_kept.py);
# a repository's own row of one has another version, but the same id.
KEPT = '[%s]' % ' | '.join(['String.StartsWith(ListItem.AddonVersion,1:)'] + ['String.IsEqual(ListItem.Property(Addon.ID),%s)' % i for i in ap.kept_ids()])
YOURS = '!' + KEPT
KEPT_IDS = 400                          # Open and Configure on that page: their ids + 400
# Kodi's own state, read from its buttons
INSTALLED = 'String.IsEqual(Control.GetLabel(6),$LOCALIZE[24037])'        # 6 reads "Uninstall" while installed
IS_ON = 'String.IsEqual(Control.GetLabel(7),$LOCALIZE[24021])'            # 7 reads "Disable" while the add-on is on
HAS_UPDATE = 'Control.IsVisible(8)'     # Kodi hides 8 when there is nothing newer; it never disables it (Sir's copy, 2026-12-23: every add-on read Update ready)
CAN_OPEN = 'Control.IsEnabled(12)'
CAN_TOGGLE = '%s + Control.IsEnabled(7)' % YOURS
TURN_ON = '%s + %s + ![%s]' % (INSTALLED, CAN_TOGGLE, IS_ON)
CAN_INSTALL = '%s + ![%s] + Control.IsEnabled(6)' % (YOURS, INSTALLED)                 # board 5 screen 4: not installed yet, 6 reads Install
NOT_INSTALLED = '![%s]' % INSTALLED
SHOW_UPDATE = '%s + %s + %s' % (YOURS, INSTALLED, HAS_UPDATE)                        # beta 1: Kodi enables 8 for an add-on that is not installed too
HAS_ORIGIN = '!String.IsEmpty(ListItem.AddonOrigin)'
NO_ORIGIN = 'String.IsEmpty(ListItem.AddonOrigin)'
FIRST_SHOWN = '[%s] | [%s] | [%s]' % (CAN_OPEN, TURN_ON, CAN_INSTALL)
CAN_AUTO = '%s + %s + Control.IsEnabled(13)' % (YOURS, INSTALLED)
CAN_REMOVE = '%s + %s + Control.IsEnabled(6)' % (YOURS, INSTALLED)
VPN_ON = 'String.IsEqual(Window(Home).Property(kr.vr.on),yes)'
CAN_REMIND = '%s + %s + !String.IsEmpty(Window(Home).Property(kr.vr.on))' % (YOURS, INSTALLED)      # the page's script sets it for video add-ons only
ROW_BUTTONS = (('install', CAN_INSTALL), ('open', '%s + %s' % (YOURS, CAN_OPEN)), ('turn_on', TURN_ON), ('configure', '%s + %s + Control.IsEnabled(9)' % (YOURS, INSTALLED)),
               ('update', SHOW_UPDATE))
PAIR = 300                                                                  # the half-wide copy when two buttons share the row: its id + PAIR
LONE = 200                                                                  # the wide copy of a button alone in the row: its id + LONE
ANY_BUTTON = '[%s] | [%s + Control.IsEnabled(9)] | [%s]' % (FIRST_SHOWN, INSTALLED, SHOW_UPDATE)
SHEET = 'Window().Property(ad.sheet)'
NO_SHEET = 'String.IsEmpty(%s)' % SHEET
LOG_SHEET = 'String.IsEqual(%s,log)' % SHEET
CLOSE_SHEET = 'ClearProperty(ad.sheet)'
# Enabled, Auto-update, Uninstall and Also installs (the left rows). Beta 2 (tester): Down then Select always opened Configure, so the rows could not be
# reached by keys. Each now names where Up and Down go, in order, by which rows Kodi shows, instead of relying on the list they sit in.
ROW_SHOWN = (('enabled', CAN_TOGGLE), ('auto', CAN_AUTO), ('remind', CAN_REMIND), ('uninstall', CAN_REMOVE), ('also', NOT_INSTALLED))
ROW_IDS = {'enabled': ENABLED, 'auto': AUTO, 'remind': REMIND, 'uninstall': UNINSTALL, 'also': ALSO}
CARD_ROWS = (CAN_TOGGLE, CAN_AUTO, CAN_REMIND, CAN_REMOVE)     # the rows of the card of an installed add-on


def at_least(count):
    """True when Kodi shows `count` or more of the card's rows."""
    return ' | '.join('[%s]' % ' + '.join('[%s]' % c for c in some) for some in combinations(CARD_ROWS, count))


def row_moves(name, up_to_buttons):
    """onup / ondown / onleft / onright of one left row: Up to the row above that is shown (else the actions or Back), Down to the next shown one (else stay)."""
    order = [n for n, _ in ROW_SHOWN]
    at = order.index(name)
    shown = dict(ROW_SHOWN)
    up = ''.join('<onup condition="%s">%d</onup>' % (shown[n], ROW_IDS[n]) for n in reversed(order[:at]))
    down = ''.join('<ondown condition="%s">%d</ondown>' % (shown[n], ROW_IDS[n]) for n in order[at + 1:])
    return up + up_to_buttons + down + '<ondown>%d</ondown><onright>%d</onright><onleft>%d</onleft>' % (ROW_IDS[name], FACTS, ROW_IDS[name])


def first_row():
    """Down from the actions: the first left row Kodi shows (else the list itself)."""
    return ''.join('<ondown condition="%s">%d</ondown>' % (cond, ROW_IDS[n]) for n, cond in ROW_SHOWN)


def _ring(x, y, w, h, ident, texture='round_s.png', border=CARD_R):
    v = '<visible>Control.HasFocus(%d)</visible>' % ident
    return (p.surface(x, y, w, h, texture, BLUE, border, v) + p.surface(x + RING, y + RING, w - 2 * RING, h - 2 * RING, texture, FOCUS_FILL, max(border - RING, 1), v))


def carrier(ident):
    """The real control Kodi writes its label and state into: 1x1, drawn as nothing."""
    return ('<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label>'
            '<texturefocus /><texturenofocus /></control>' % ident)


def _press(ident, w, h, click, extra='', x=0, y=0):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<enable>%s</enable>%s%s</control>' % (ident, x, y, w, h, NO_SHEET, ''.join('<onclick>%s</onclick>' % c for c in click), extra))


def _button(ident, text, fill, ink, visible, clicks, alone='', two=''):
    """A pill in the actions row (a horizontal grouplist, so a hidden one closes the gap). Focused: the blue ring around it.
    Board addons-03: a button alone in the row spans the left column (the cards' width); two share it in halves (screen 2), three are BTN_W. The wide ones are their own controls
    (ident + LONE, ident + PAIR), shown when `alone` or `two` holds, since a Kodi control cannot change its width."""
    def pill(ident, w, shown):
        return ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>' % (w + BTN_GAP, BTN_H + 2 * EDGE, shown) +
                _press(ident, w, BTN_H, clicks, x=EDGE, y=EDGE) +
                capsule.button(ident, EDGE, EDGE, w, BTN_H, fill) +      # board 3 .bt.f: a black gap, then the blue ring
                capsule.words(EDGE, EDGE, w, BTN_H, text, ink) + '</control>')
    if not alone:
        return pill(ident, BTN_W, visible)
    if not two:
        return pill(ident, BTN_W, '[%s] + ![%s]' % (visible, alone)) + pill(ident + LONE, LEFT_W, alone)
    return (pill(ident, BTN_W, '[%s] + ![%s] + ![%s]' % (visible, alone, two)) + pill(ident + LONE, LEFT_W, alone) + pill(ident + PAIR, (LEFT_W - BTN_GAP) // 2, two))


def may_update():
    """Built in and not changed by us: every add-on we changed is installed as "1:" (scripts/windows_kept.py), so an unaltered one reads without it."""
    data = ap.bootstrap('addons_data')
    ids = ' | '.join('String.IsEqual(ListItem.Property(Addon.ID),%s)' % i for i in data.INTEGRATED)
    return '[%s] + !String.StartsWith(ListItem.AddonVersion,1:) + %s + %s' % (ids, INSTALLED, HAS_UPDATE)


def _kept_buttons():
    """Board addon-windows-06 screen 3: Open and Configure (.8 and 1 of the row's 3.3 parts), then words where Update would be."""
    out = ''
    for ident, text, fill, ink, w, cond, press in ((OPEN, '$INFO[Control.GetLabel(12)]', p.WHITE, 'FF000000', 186, CAN_OPEN, 12),
                                                   (CONFIGURE, 'Configure', 'FF2C2C2E', p.WHITE, 233, '%s + Control.IsEnabled(9)' % INSTALLED, 9)):
        ident += KEPT_IDS
        out += ('<control type="group"><width>%d</width><height>%d</height><visible>%s + %s</visible>' % (w + BTN_GAP, BTN_H + 2 * EDGE, KEPT, cond) +
                _press(ident, w, BTN_H, ['SendClick(%d)' % press], x=EDGE, y=EDGE) + capsule.button(ident, EDGE, EDGE, w, BTN_H, fill) +
                capsule.words(EDGE, EDGE, w, BTN_H, text, ink) + '</control>')
    update = may_update()
    ident = UPDATE + KEPT_IDS
    out += ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>' % (233 + BTN_GAP, BTN_H + 2 * EDGE, update) +
            _press(ident, 233, BTN_H, ['SendClick(8)'], x=EDGE, y=EDGE) + capsule.button(ident, EDGE, EDGE, 233, BTN_H, 'FF2C2C2E') +
            capsule.words(EDGE, EDGE, 233, BTN_H, 'Update', p.WHITE) + '</control>')
    itself = 'String.StartsWith(ListItem.AddonVersion,1:)'
    lines = ''
    for shown, words in ((itself, ('Updates with', 'Kodi Reimagined')), ('!' + itself, ('Updates', 'separately'))):
        lines += ''.join(p.label(EDGE + 62, EDGE + 7 + n * 38, 290, 38, '[B]%s[/B]' % text, ap.SUB_FONT, 'FFD1D1D6', 'left',
                                 '<scroll>false</scroll><visible>%s</visible>' % shown) for n, text in enumerate(words))
    return (out + '<control type="group"><width>372</width><height>%d</height><visible>%s + ![%s]</visible>' % (BTN_H + 2 * EDGE, KEPT, update) +
            p.icon(EDGE - 14, EDGE + (BTN_H - 80) // 2, 80, 'arrows-rotate.png', GREEN) + lines + '</control>')


def lone(name):
    """The condition that the actions row shows this button and no other."""
    shown = dict(ROW_BUTTONS)
    return '[%s] + ![%s]' % (shown[name], ' | '.join('[%s]' % v for k, v in ROW_BUTTONS if k != name))


def pair(name):
    """The condition that the actions row shows this button and exactly one other."""
    shown = dict(ROW_BUTTONS)
    others = [k for k, _ in ROW_BUTTONS if k != name]
    one = ' | '.join('[%s + ![%s]]' % ('[%s]' % shown[k], ' | '.join('[%s]' % shown[o] for o in others if o != k)) for k in others)
    return '[%s] + [%s]' % (shown[name], one)


def _left_rows(up_to_buttons=''):
    row = lambda visible, inner: '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (LEFT_W, ROW_H, visible, inner)
    sep = ap.line(32, 0, LEFT_W - 64)
    name = lambda text, colour=p.WHITE: p.label(32, 0, LEFT_W - 260, ROW_H, '[B]%s[/B]' % text, capsule.NAME_FONT, colour, 'left', '<scroll>false</scroll>')
    switch = lambda on: (p.image(LEFT_W - 32 - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_on.png', p.WHITE, '<visible>%s</visible>' % on) +
                         p.image(LEFT_W - 32 - 128, (ROW_H - 58) // 2, 128, 58, p.MEDIA + 'toggle_off.png', p.WHITE, '<visible>![%s]</visible>' % on))
    enabled = row(CAN_TOGGLE, _press(ENABLED, LEFT_W, ROW_H, ['SendClick(7)'], row_moves('enabled', up_to_buttons)) + _ring(0, 0, LEFT_W, ROW_H, ENABLED) + name('Enabled') + switch(IS_ON))
    # Auto-update is Kodi's own radio button (Kodi sets and reads its state); its own textures are the board's switch
    auto = row(CAN_AUTO, _ring(0, 0, LEFT_W, ROW_H, AUTO) + '<control type="group"><visible>%s</visible>%s</control>' % (CAN_TOGGLE, sep) +
               '<control type="radiobutton" id="13"><left>0</left><top>0</top><width>%d</width><height>%d</height><label>[B]Auto-update[/B]</label><font>wd_v12_name</font>'
               '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>32</textoffsetx>'
               '<radioposx>%d</radioposx><radioposy>%d</radioposy><radiowidth>128</radiowidth><radioheight>58</radioheight><texturefocus /><texturenofocus />'
               '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
               '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
               '%s</control>' % (LEFT_W, ROW_H, p.WHITE, p.WHITE, LEFT_W - 32 - 128, (ROW_H - 58) // 2, p.MEDIA, p.MEDIA, p.MEDIA, p.MEDIA, row_moves('auto', up_to_buttons)))     # no <enable>: it would overrule Kodi's own, which says whether this row is there
    above = lambda conditions: '<control type="group"><visible>%s</visible>%s</control>' % (' | '.join('[%s]' % c for c in conditions), sep)
    two_lines = (p.label(32, 10, LEFT_W - 260, 44, '[B]VPN reminder[/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
                 p.label(32, 54, LEFT_W - 192, 34, '$INFO[Window(Home).Property(kr.vr.sub)]', 'wd_v12_small', p.GREY, 'left', '<scroll>false</scroll>'))
    remind = row(CAN_REMIND, _press(REMIND, LEFT_W, ROW_H, ['RunScript(service.kodi.windows.bootstrap,vpn_flip,$INFO[ListItem.Property(Addon.ID)])'], row_moves('remind', up_to_buttons)) +
                 _ring(0, 0, LEFT_W, ROW_H, REMIND) + above((CAN_TOGGLE, CAN_AUTO)) + two_lines + switch(VPN_ON))
    uninstall = row(CAN_REMOVE, _press(UNINSTALL, LEFT_W, ROW_H, ['SendClick(6)'], row_moves('uninstall', up_to_buttons)) + _ring(0, 0, LEFT_W, ROW_H, UNINSTALL) + above((CAN_TOGGLE, CAN_AUTO, CAN_REMIND)) + name('Uninstall', RED))
    # board 5 screen 4, not installed: what else comes with it (Kodi's dependencies list) and where it comes from (words only, not a button)
    also = row(NOT_INSTALLED, _press(ALSO, LEFT_W, ROW_H, ['SendClick(10)'], row_moves('also', up_to_buttons)) + _ring(0, 0, LEFT_W, ROW_H, ALSO) + name('Also installs') +
               ap.chevron(LEFT_W, ROW_H))
    origin = row('%s + %s' % (NOT_INSTALLED, HAS_ORIGIN), sep + name('From') +
                 p.label(LEFT_W - 32 - 520, 0, 520, ROW_H, '$INFO[ListItem.AddonOrigin]', capsule.BODY_FONT, p.GREY, 'right', '<scroll>false</scroll>'))
    return enabled + auto + remind + uninstall + also + origin


def _fact_row(ident, text, value, visible, clicks, first, first_when=''):
    out = ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>' % (RIGHT_W, ROW_H, visible) +
           _press(ident, RIGHT_W, ROW_H, clicks) + _ring(0, 0, RIGHT_W, ROW_H, ident))
    if not first:
        line = '!Control.HasFocus(%d)' % ident + (' + ![%s]' % first_when if first_when else '')
        out += ap.line(32, 0, RIGHT_W - 64, line)
    return (out + p.label(32, 0, 400, ROW_H, '[B]%s[/B]' % text, capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(RIGHT_W - ap.STATE_RIGHT + 8 - 440, 0, 440, ROW_H, value, capsule.BODY_FONT, p.GREY, 'right', '<scroll>false</scroll>') +
            ap.chevron(RIGHT_W, ROW_H) + '</control>')


def desc_text_h():
    return -int(-DESC_LINES * LINE // 1)          # rounded up: Kodi fits floor(height / line) lines, so DESC_LINES whole ones


def desc_top():
    return DESC_Y + (DESC_H - desc_text_h()) // 2


def more():
    """When Kodi cut the description (its textbox has a next page), the end of its last line is covered by the card's colour and "…"."""
    shown = '<visible>Container(%d).HasNext</visible>' % DESC_TEXT
    right = RIGHT_X + RIGHT_W - 32
    top = int(desc_top() + (DESC_LINES - 1) * LINE)
    return (p.image(right - MORE_W, top, MORE_W + 16, int(LINE) + 12, p.MEDIA + 'white.png', p.SURFACE, shown) +     # + the descenders under the line
            p.label(right - MORE_W + 8, top, MORE_W - 8, int(LINE), '\u2026', capsule.BODY_FONT, 'E6EBEBF5', 'left', shown))


def _grouplist(ident, x, y, w, h, orientation, body, extra=''):
    return ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>%s</orientation><itemgap>0</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s%s</control>' % (ident, x, y, w, h, orientation, extra, body))


def _hero():
    chip = lambda w, fill, text, ink, cond: (capsule.pill(W - M - w, 205, w, 66, fill, '<visible>%s</visible>' % cond) +
                                            p.label(W - M - w, 205, w, 66, '[B]%s[/B]' % text, ap.STATE_FONT, ink, 'center', '<visible>%s</visible>' % cond))
    return (p.image(0, -LIFT, W, HERO_H + LIFT, '$INFO[ListItem.Art(fanart)]', '80FFFFFF', '', '>scale') +
            p.image(0, -LIFT, W, HERO_H + LIFT, p.MEDIA + 'fade_up.png', 'FF000000') +      # twice: many add-on banners carry their own words, behind the name
            p.image(0, -LIFT, W, HERO_H + LIFT, p.MEDIA + 'fade_up.png', 'FF000000') +
            ap.picture(M, 147, ICON, '$VAR[Windows_Addon_Picture]') +
            p.label(M + ICON + 36, 160, 1200, 84, '[B]$INFO[ListItem.Label][/B]', 'wd_v12_head', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(M + ICON + 36, 248, 1200, 50, '$INFO[ListItem.AddonCreator]$INFO[ListItem.AddonType, · ,]$VAR[Windows_Addon_Version, · Version ,]', capsule.BODY_FONT, p.GREY,
                    'left', '<scroll>false</scroll>') +
            chip(330, 'FF1C1C1E', 'Comes with the app', p.GREY, KEPT) +
            chip(240, 'FF2C2C2E', 'Not installed', p.GREY, '%s + ![%s]' % (YOURS, INSTALLED)) +
            chip(260, '330A84FF', 'Update ready',      # board .chip: #0A84FF at 20 %
                  p.ACCENT, SHOW_UPDATE) +
            chip(110, 'FF2C2C2E', 'Off', p.GREY, '%s + ![%s]' % (TURN_ON, HAS_UPDATE)))


def _log_sheet():
    """Screen 3, Changelog: Kodi's "what's new" text on a card over the dimmed page; Up and Down scroll it, Done or Back closes it."""
    cw, cx, cy = 1140, (W - 1140) // 2, 130
    box_y, box_h = cy + 160, 560
    back = '<onback>%s</onback><onback>SetFocus(%d)</onback>' % (CLOSE_SHEET, LOG)
    done_y = box_y + box_h + 30
    return ('<control type="group"><visible>%s</visible>' % LOG_SHEET +
            p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000') +
            _press(SHIELD, W, H, ['noop'], '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % ((DONE,) * 4) + back).replace(NO_SHEET, LOG_SHEET) +      # the mouse cannot press the page under the card
            '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (W, H) +     # the card stays centred on a taller screen
            p.surface(cx, cy, cw, done_y + capsule.BT_H + 42 - cy, 'round_s.png', 'FF1C1C1E', CARD_R) +
            p.label(cx, cy + 34, cw, 60, '[B]What changed[/B]', ap.EMPTY_FONT, p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(cx, cy + 92, cw, 44, '$INFO[ListItem.Label]', capsule.BODY_FONT, p.GREY, 'center', '<scroll>false</scroll>') +
            p.surface(cx + 48, box_y, cw - 96, box_h, 'round_s.png', 'FF2C2C2E', CARD_R) +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_body</font><textcolor>%s</textcolor>'
            '<pagecontrol>%d</pagecontrol><autoscroll>false</autoscroll><label fallback="19055">$INFO[ListItem.AddonNews]</label></control>'
            % (cx + 84, box_y + 28, cw - 96 - 72 - 30, box_h - 56, p.WHITE, LOG_BAR) +
            '<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>12</width><height>%d</height><orientation>vertical</orientation><showonepage>false</showonepage>'
            '<texturesliderbackground colordiffuse="33EBEBF5">%swhite.png</texturesliderbackground><texturesliderbar colordiffuse="99EBEBF5">%swhite.png</texturesliderbar>'
            '<texturesliderbarfocus colordiffuse="%s">%swhite.png</texturesliderbarfocus><ondown>%d</ondown><onup>%d</onup><onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (LOG_BAR, cx + cw - 48 - 30, box_y + 28, box_h - 56, p.MEDIA, p.MEDIA, BLUE, p.MEDIA, DONE, LOG_BAR, DONE, DONE, back) +
            capsule.button(DONE, (W - DONE_W) // 2, done_y, DONE_W, capsule.BT_H, p.WHITE) +      # board 3 .done: 110 x 30 px
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '<onclick>%s</onclick><onclick>SetFocus(%d)</onclick><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (DONE, (W - DONE_W) // 2, done_y, DONE_W, capsule.BT_H, CLOSE_SHEET, LOG, LOG_BAR, DONE, DONE, DONE, back) +
            capsule.words((W - DONE_W) // 2, done_y, DONE_W, capsule.BT_H, 'Done', 'FF000000') + '</control></control>')


def _variants(name):
    """(id, condition) of the three copies of one button in the actions row, as _button makes them."""
    ident = {'install': INSTALL, 'open': OPEN, 'turn_on': TURN_ON_ID, 'configure': CONFIGURE, 'update': UPDATE}[name]
    shown = dict(ROW_BUTTONS)[name]
    alone, two = lone(name), pair(name)
    return [(ident, '[%s] + ![%s] + ![%s]' % (shown, alone, two)), (ident + LONE, alone), (ident + PAIR, two)]


def action_moves(buttons, down):
    """The keys on the actions row (2026-12-23: on every add-on page Left, Right and Down did nothing from these buttons, only the mouse moved there). Kodi does
    not pass them on to the row from a button inside a group, so each button says itself where they go: the shown button to its side, else the row facts."""
    names = [n for n, _ in ROW_BUTTONS]
    normal = [_variants(n) for n in names]
    kept = [[(OPEN + KEPT_IDS, '%s + %s' % (KEPT, CAN_OPEN))], [(CONFIGURE + KEPT_IDS, '%s + %s + Control.IsEnabled(9)' % (KEPT, INSTALLED))],
            [(UPDATE + KEPT_IDS, may_update())]]
    out = {}
    for row in (normal, kept):
        for at, button in enumerate(row):
            move = lambda tag, targets: ''.join('<%s condition="%s">%d</%s>' % (tag, p.e(c), i, tag) for t in targets for i, c in t)
            for ident, _ in button:
                out[ident] = ('<onup>%d</onup>' % BACK + down + move('onleft', row[:at][::-1]) + '<onleft>%d</onleft>' % ident +
                              move('onright', row[at + 1:]) + '<onright>%d</onright>' % FACTS)
    # Install presses Kodi's button 6, which reads Uninstall once the add-on is in. A page opened just after an install can leave the focus on the hidden Install
    # while Open looks chosen: Select then asked to uninstall (clean copy, 2026-12-24, Twitch). So it installs only what is not installed, else goes to Open.
    # The same the other way round: a remembered Open on a page that shows Install did nothing. Select then does what the shown button says.
    press = '<onclick>SendClick(6)</onclick>'
    opens = _variants('open') + [(OPEN + KEPT_IDS, '%s + %s' % (KEPT, CAN_OPEN))]
    buttons = buttons.replace(press, '<onclick condition="%s">SendClick(6)</onclick>' % p.e(NOT_INSTALLED) +
                              ''.join('<onclick condition="%s">SetFocus(%d)</onclick>' % (p.e('%s + %s' % (INSTALLED, shown)), ident) for ident, shown in opens))
    # Kodi says nothing to Python when its install or update fails: the watcher (install_watch.py) starts with the press, ahead of Kodi's button
    watch = lambda what: 'RunScript(service.kodi.windows.bootstrap,watch_%s,$INFO[ListItem.Property(Addon.ID)])' % what
    install_press = '<onclick condition="%s">SendClick(6)</onclick>' % p.e(NOT_INSTALLED)
    buttons = buttons.replace(install_press, '<onclick condition="%s">%s</onclick>' % (p.e(NOT_INSTALLED), watch('install')) + install_press)
    buttons = buttons.replace('<onclick>SendClick(8)</onclick>', '<onclick>%s</onclick><onclick>SendClick(8)</onclick>' % watch('update'))
    for ident, _ in _variants('open'):
        start = buttons.index('<control type="button" id="%d">' % ident)
        end = buttons.index('</control>', start)
        buttons = buttons[:start] + buttons[start:end].replace('<onclick>SendClick(12)</onclick>', '<onclick condition="%s">SendClick(12)</onclick><onclick condition="%s">SendClick(6)</onclick>'
                                                             % (p.e(INSTALLED), p.e(CAN_INSTALL))) + buttons[end:]
    for ident, moves in out.items():
        opening = '<control type="button" id="%d">' % ident
        buttons = buttons.replace(opening, opening + moves)
    return buttons


def fact_moves(facts, up_to_buttons):
    """The same for the rows on the right: without their own directions the keys stayed on them."""
    rows = ((DEPS, INSTALLED), (LOG, 'true'), (VERSIONS, '%s + %s' % (YOURS, INSTALLED)), (VERSIONS + 10, '%s + %s' % (YOURS, NOT_INSTALLED)))
    for at, (ident, _) in enumerate(rows):
        move = lambda tag, targets: ''.join('<%s condition="%s">%d</%s>' % (tag, p.e(c), i, tag) for i, c in targets)
        opening = '<control type="button" id="%d">' % ident
        facts = facts.replace(opening, opening + move('onup', rows[:at][::-1]) + up_to_buttons + move('ondown', rows[at + 1:]) + '<ondown>%d</ondown>' % ident +
                              '<onleft condition="%s">%d</onleft><onleft>%d</onleft><onright>%d</onright>' % (p.e(KEPT), BUTTONS, LEFT, ident))
    return facts


def first_focus():
    """Kodi remembers the row's focused button even when it is hidden on the next add-on: nothing looked chosen and the first Select only moved to Open. So the page
    chooses the shown Turn on / Open / Install again as it loads. The built-in add-ons' page is left as it is."""
    shown = [(i, c) for name in ('turn_on', 'open', 'install') for i, c in _variants(name)]
    return ''.join('<onload condition="%s">AlarmClock(ad.z%d,SetFocus(%d),00:00,silent)</onload>' % (p.e('%s + ![%s]' % (c, KEPT)), i, i) for i, c in shown)


def no_button():
    """A repository's page shows no Turn on / Open / Install, so nothing was chosen. The actions row then holds only this unseen stop, which hands the keys on to the
    card's first row. No timer of its own: nothing can fire on the next page or take the keys back from someone who has moved."""
    return ('<control type="button" id="%d"><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus />'
            '<onfocus>SetFocus(%d)</onfocus><visible>![%s] + ![%s]</visible></control>' % (NO_BUTTON, LEFT, p.e(ANY_BUTTON), p.e(KEPT)))


def page():
    up_to_buttons = '<onup condition="%s">%d</onup><onup condition="![%s]">%d</onup>' % (ANY_BUTTON, BUTTONS, ANY_BUTTON, BACK)
    shown = dict(ROW_BUTTONS)
    buttons = _grouplist(BUTTONS, M - EDGE, BTN_Y - EDGE, LEFT_W + BTN_GAP + EDGE, BTN_H + 2 * EDGE, 'horizontal',
                         _button(INSTALL, 'Install', p.WHITE, 'FF000000', shown['install'], ['SendClick(6)'], lone('install'), pair('install')) +
                         _button(OPEN, '$INFO[Control.GetLabel(12)]', p.WHITE, 'FF000000', shown['open'], ['SendClick(12)'], lone('open'), pair('open')) +
                         _button(TURN_ON_ID, 'Turn on', p.WHITE, 'FF000000', shown['turn_on'], ['SendClick(7)'], lone('turn_on'), pair('turn_on')) +
                         _button(CONFIGURE, 'Configure', 'FF2C2C2E', p.WHITE, shown['configure'], ['SendClick(9)'], lone('configure'), pair('configure')) +
                         _button(UPDATE, 'Update', 'FF0A84FF', p.WHITE, shown['update'], ['SendClick(8)'], lone('update'), pair('update')) + _kept_buttons() + no_button(),
                         '<onup>%d</onup>%s<ondown condition="%s">%d</ondown><ondown>%d</ondown><onright>%d</onright><onleft>%d</onleft>' % (BACK, first_row(), KEPT, FACTS, LEFT, FACTS, BUTTONS))
    buttons = action_moves(buttons, first_row() + '<ondown condition="%s">%d</ondown><ondown>%d</ondown>' % (p.e(KEPT), FACTS, LEFT))
    rows_shown = '%s + %s + ' % (YOURS, INSTALLED)
    cards = ''.join(p.surface(M, CARD_Y, LEFT_W, ROW_H * count, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s[%s]%s</visible>'      # as high as the rows Kodi shows
                              % (rows_shown, at_least(count), ' + ![%s]' % at_least(count + 1) if count < len(CARD_ROWS) else '')) for count in range(len(CARD_ROWS), 0, -1))
    left = (cards +
            p.surface(M, CARD_Y, LEFT_W, ROW_H * 2, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s + %s</visible>' % (NOT_INSTALLED, HAS_ORIGIN)) +
            p.surface(M, CARD_Y, LEFT_W, ROW_H, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s + %s</visible>' % (NOT_INSTALLED, NO_ORIGIN)) +
            _grouplist(LEFT, M, CARD_Y, LEFT_W, ROW_H * 4, 'vertical', _left_rows(up_to_buttons), up_to_buttons + '<onright>%d</onright><onleft>%d</onleft>' % (FACTS, LEFT)))
    desc = (p.surface(RIGHT_X, DESC_Y, RIGHT_W, DESC_H, 'round_s.png', p.SURFACE, CARD_R) +
            '<control type="textbox" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_body</font><textcolor>%s</textcolor>'
            '<autoscroll>false</autoscroll><label>$INFO[ListItem.AddonDescription]</label></control>'   # whole lines: never half a line at the foot (beta 1)
            % (DESC_TEXT, RIGHT_X + 32, desc_top(), RIGHT_W - 64, desc_text_h(), 'E6EBEBF5') + more())
    facts = (p.surface(RIGHT_X, FACTS_Y, RIGHT_W, ROW_H * 3, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s + %s</visible>' % (YOURS, INSTALLED)) +
             p.surface(RIGHT_X, FACTS_Y, RIGHT_W, ROW_H * 2, 'round_s.png', p.SURFACE, CARD_R, '<visible>%s | %s</visible>' % (KEPT, NOT_INSTALLED)) +
             _grouplist(FACTS, RIGHT_X, FACTS_Y, RIGHT_W, ROW_H * 3, 'vertical',
                        _fact_row(DEPS, 'Dependencies', '$VAR[Windows_Addon_Needs]', INSTALLED, ['SendClick(10)'], True) +      # Kodi gives no count: the chevron alone (beta 1: "Needs" and nothing)
                        _fact_row(LOG, 'Changelog', 'What changed', 'true', ['SetProperty(ad.sheet,log)', 'SetFocus(%d)' % DONE], False, first_when=NOT_INSTALLED) +
                        _fact_row(VERSIONS, 'Versions', '$INFO[ListItem.AddonVersion,, installed]', '%s + %s' % (YOURS, INSTALLED), ['SendClick(14)'], False) +
                        _fact_row(VERSIONS + 10, 'Versions', '$INFO[ListItem.AddonVersion]', '%s + %s' % (YOURS, NOT_INSTALLED), ['SendClick(14)'], False),
                        up_to_buttons + '<onleft condition="%s">%d</onleft><onleft>%d</onleft><onright>%d</onright>' % (KEPT, BUTTONS, LEFT, FACTS)))
    facts = fact_moves(facts, up_to_buttons)
    back_down = '<ondown condition="%s">%d</ondown><ondown condition="![%s]">%d</ondown>' % (ANY_BUTTON, BUTTONS, ANY_BUTTON, LEFT)
    back = ap.back(back_down, BACK, '<enable>%s</enable><onclick>Action(Back)</onclick>' % NO_SHEET, M - 21)
    page_ = _hero() + buttons + left + desc + facts      # Back stands at the top of the screen, where every other page has it (3:2: it sat 100 lower)
    # 16:10 and 3:2 (screenshape.py): the page is centred on the taller canvas and the art runs up to the top edge (beta 1: everything sat in the top part)
    # Update all presses Update here, unseen (windows_updates.py). Never <visible> on the window itself: Kodi opens and closes a dialog by that.
    body = (''.join(carrier(i) for i in CARRIERS) + '<control type="group"><visible>!String.IsEqual(Window(Home).Property(kw.up.press),quiet)</visible>' + p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) +
            '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (W, H, page_) + back + _log_sheet() + '</control>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n%s\n' % MARKER +
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><onload>%s</onload><onload>AlarmClock(ad.first,SetFocus(%d),00:00,silent)</onload>%s'
            # The first page after a start: Kodi has not set the buttons yet at either moment above, and the focus stayed on the hidden Install. A second later the
            # row is asked again: it keeps a shown button that has the focus and passes a hidden one on (seen 2026-12-24).
            '<onload>AlarmClock(ad.late,SetFocus(%d),00:01,silent)</onload><onload>ClearProperty(kr.vr.on,home)</onload><onload>RunScript(service.kodi.windows.bootstrap,same_addon,$INFO[ListItem.Property(Addon.ID)])</onload><onunload>ClearProperty(kr.vr.on,home)</onunload><onunload>CancelAlarm(ad.late,true)</onunload><onunload>ClearProperty(kr.restart.page,home)</onunload>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><controls>%s</controls></window>\n' % (BUTTONS, CLOSE_SHEET, BUTTONS, first_focus(), BUTTONS, body))      # Kodi sets the buttons' states after its first focus: the first shown one gets it a moment later


def restart_first(xml):
    """Open / Run of an add-on whose words Kodi has not read yet (kr.restart.page, set by the page's own script) shows the restart card instead."""
    wait = 'String.IsEmpty(Window(Home).Property(kr.restart.page))'

    def press(found):
        was = found.group(1)
        both = '%s + %s' % (was, wait) if was else wait
        instead = '%s + !%s' % (was, wait) if was else '!' + wait
        return ('<onclick condition="%s">RunScript(service.kodi.windows.bootstrap,restart_card,$INFO[ListItem.Property(Addon.ID)])</onclick>'
                '<onclick condition="%s">SendClick(12)</onclick>') % (instead, both)
    return re.sub(r'<onclick(?: condition="([^"]*)")?>SendClick\(12\)</onclick>', press, xml)


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = restart_first(page())
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

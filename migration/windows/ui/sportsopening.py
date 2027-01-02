"""Windows-only sports opening card (1080i/IOSSportsOpening.xml), approved docs/design/windows-sports-opening-mockups.html (boards A to D, owner 2026-12-14).

The phone's card (sports_opening_page.py) is a portrait page: on the 1920 x 1080 window its crests sat outside the card, the team glow bled behind it, LIVE and its
dot were apart and the card was cut at the bottom (PC #139). This draws the same card for the window: one centred card 1040 wide, everything inside it, the game page
dimmed behind. Team logos only, never a circle or a box round them; a missing logo shows the team's short code as plain text. The card reads the properties
sports_opening.py sets for the phone card (live, tag, away.* / home.* name, code, logo, stage, sub, step, failed) plus `tried` (how many sources were tried);
Cancel (9001) and Back to the game (9003) keep the phone ids, Look again is 9004. The phone file is not touched.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import sports_opening_page as phone

WINDOW = phone.WINDOW
CANCEL, BACK, LOOK = phone.CANCEL, phone.BACK, 9004
W, H = 1920, 1080
CARD_W = 1040
PAD_X = 60
INNER = CARD_W - 2 * PAD_X
AT_W = 96
COLUMN = (INNER - AT_W) // 2                       # each team's column
LOGO = 168
RING = 88
MARK_W, MARK_H, MARK_GAP = 84, 8, 18
BUTTON_H = 88
SHADE = '9E000000'                                 # the game page behind, black at 62 %
LIVE_RED = 'FFFF453A'
BLUE = 'FF0A84FF'
TRACK = '33FFFFFF'
ROWS = (('top', 52), ('live', 40), ('tag', 36), ('gap1', 36), ('logos', LOGO), ('gap2', 20), ('names', 88), ('gap3', 44), ('ring', RING), ('gap4', 24),
        ('stage', 48), ('sub', 40), ('gap5', 24), ('marks', MARK_H), ('gap6', 40), ('buttons', BUTTON_H), ('bottom', 44))
FAILED = 'String.IsEqual(Window.Property(failed),1)'
OK = '!' + FAILED


def has(key):
    return '!String.IsEmpty(Window.Property(%s))' % key


def prop(key):
    return '$INFO[Window.Property(%s)]' % key


def label(x, y, w, h, text, font, color, align='center', extra=''):
    return p.label(x, y, w, h, text, font, color, align, '<aligny>center</aligny>' + extra)


def capsule_button(ident, x, y, w, text, primary, nav):
    """A capsule button (mockup .b): white with black text for the main action, SURFACE2 otherwise; a soft ring while focused."""
    fill, ink = (p.WHITE, 'FF000000') if primary else ('FF2C2C2E', p.WHITE)
    ring = p.image(x - 8, y - 8, w + 16, BUTTON_H + 16, p.MEDIA + 'pill_96.png', '80FFFFFF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=48)
    face = p.image(x - 3, y - 3, w + 6, BUTTON_H + 6, p.MEDIA + 'pill_96.png', 'FF1C1C1E', '<visible>Control.HasFocus(%d)</visible>' % ident, border=48)
    return ring + face + ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_action</font>'
                          '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
                          '<texturefocus border="44" colordiffuse="%s">%spill_96.png</texturefocus><texturenofocus border="44" colordiffuse="%s">%spill_96.png</texturenofocus>%s</control>'
                          % (ident, x, y, w, BUTTON_H, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, nav))


def card():
    at, y = {}, 0
    for name, h in ROWS:
        at[name] = y
        y += h
    card_h = y
    left, top = (W - CARD_W) // 2, (H - card_h) // 2
    x, cx = PAD_X, CARD_W // 2
    body = p.surface(0, 0, CARD_W, card_h, 'round_s.png', p.SURFACE, 26)
    # LIVE and its dot together, centred (board A)
    body += ('<control type="group"><visible>%s</visible>%s%s</control>'
             % (has('live'), p.image(cx - 52, at['live'] + 11, 18, 18, p.MEDIA + 'dot.png', LIVE_RED),
                label(cx - 24, at['live'], 120, 40, '[B]LIVE[/B]', 'wd_s_label', LIVE_RED, 'left')))
    body += label(x, at['tag'], INNER, 36, prop('tag'), 'wd_caption', p.GREY)
    for side, colx in (('away', x), ('home', x + COLUMN + AT_W)):
        key = side + '.'
        # the team's own logo on the card, no frame; the short code as plain text while there is none (owner: never circles or boxes)
        body += p.image(colx + (COLUMN - LOGO) // 2, at['logos'], LOGO, LOGO, prop(key + 'logo'), p.WHITE,
                        '<aspectratio>keep</aspectratio><visible>%s</visible>' % has(key + 'logo'))
        body += label(colx, at['logos'], COLUMN, LOGO, '[B]%s[/B]' % prop(key + 'code'), 'wd_s_title', p.GREY, 'center',
                      '<visible>!%s</visible>' % has(key + 'logo'))
        body += p.label(colx, at['names'], COLUMN, 88, '[B]%s[/B]' % prop(key + 'name'), 'wd_action', p.WHITE, 'center',
                        '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')    # a long name wraps onto two lines (board D)
    body += label(x + COLUMN, at['logos'], AT_W, LOGO, 'at', 'wd_body', p.GREY)
    # working: one turning ring, the stage, the line under it, three marks (found, connecting, starting)
    ring = p.image(cx - RING // 2, at['ring'], RING, RING, p.MEDIA + 'ring.png', BLUE,
                   '<animation effect="rotate" end="-360" center="auto" time="1000" loop="true" reversible="false" condition="true">Conditional</animation>')
    marks = ''
    m0 = cx - (3 * MARK_W + 2 * MARK_GAP) // 2
    for n in range(3):
        mx = m0 + n * (MARK_W + MARK_GAP)
        marks += p.image(mx, at['marks'], MARK_W, MARK_H, p.MEDIA + 'dot.png', TRACK, border='4')
        marks += p.image(mx, at['marks'], MARK_W, MARK_H, p.MEDIA + 'dot.png', BLUE, '<visible>Integer.IsGreater(Window.Property(step),%d)</visible>' % (n + 1), border='4')
        marks += p.image(mx, at['marks'], MARK_W // 2, MARK_H, p.MEDIA + 'dot.png', BLUE, '<visible>String.IsEqual(Window.Property(step),%d)</visible>' % (n + 1), border='4')
    working = ring + label(x, at['stage'], INNER, 48, '[B]%s[/B]' % prop('stage'), 'wd_action', p.WHITE) + label(x, at['sub'], INNER, 40, prop('sub'), 'wd_body', p.GREY) + marks
    working += capsule_button(CANCEL, cx - 120, at['buttons'], 240, 'Cancel', False, '<onleft>%d</onleft><onright>%d</onright>' % (CANCEL, CANCEL))
    body += '<control type="group"><visible>%s</visible>%s</control>' % (OK, working)
    # every source failed (board C): one message and two buttons, Back returns to the game page
    icon = p.image(cx - 64, at['ring'] - 20, 128, 128, p.MEDIA + 'dot.png', '29FF453A') + p.icon(cx - 30, at['ring'] + 14, 60, 'triangle-exclamation.png', LIVE_RED)
    several = 'Integer.IsGreater(Window.Property(tried),1)'
    failed = icon
    failed += label(x, at['stage'] + 12, INNER, 48, '[B]None of the %s sources started[/B]' % prop('tried'), 'wd_action', p.WHITE, 'center', '<visible>%s</visible>' % several)
    failed += label(x, at['stage'] + 12, INNER, 48, '[B]The source did not start[/B]', 'wd_action', p.WHITE, 'center', '<visible>!%s</visible>' % several)
    failed += label(x, at['sub'] + 12, INNER, 40, 'Games often get new sources in a few minutes.', 'wd_body', p.GREY)
    look_w, back_w, gap = 260, 460, 24   # 'Back to the game' in the bold 32 point font needs about 380 plus the capsule's padding (the advisor's rig cut it off at 340)
    bx = cx - (look_w + gap + back_w) // 2
    failed += capsule_button(LOOK, bx, at['buttons'], look_w, 'Look again', True, '<onright>%d</onright><onleft>%d</onleft>' % (BACK, LOOK))
    failed += capsule_button(BACK, bx + look_w + gap, at['buttons'], back_w, 'Back to the game', False, '<onleft>%d</onleft><onright>%d</onright>' % (LOOK, BACK))
    body += '<control type="group"><visible>%s</visible>%s</control>' % (FAILED, failed)
    return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (left, top, CARD_W, card_h, body)), card_h


def xml():
    shade = p.image(0, 0, W, H, p.MEDIA + 'white.png', SHADE)
    body, _ = card()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: full width. Windows sports opening card (docs/design/windows-sports-opening-mockups.html) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation><animation effect="fade" start="100" end="0" time="140">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (CANCEL, shade, body)


def install(skin):
    target = Path(skin) / '1080i' / WINDOW
    text = xml()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [WINDOW]

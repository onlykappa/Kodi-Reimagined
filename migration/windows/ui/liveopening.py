"""Windows-only live channel opening card (1080i/IOSWinLiveOpening.xml), the approved docs/design/windows-live-opening-mockups.html, with the owner's round 2 (2026-12-15): a plain black page,
the channel's own logo with no box behind it, the channel name and the programme on now, one turning ring, a stage line, three marks (found, connecting, starting) and Cancel.

It appears at once when a channel is pressed (live_opening_ring.show, before any lookup) and closes by itself at the first picture (live.watch). Cancel, Back or Esc stops and returns to the
channel list, never to Library. When another stream is tried the stage line says so ("Stream 2 of 3"); when nothing starts the ring gives way to one message and two buttons, Try again and Back.
Properties (set by live_opening_ring): lo.logo (a file), lo.initials, lo.name, lo.now, lo.stage, lo.sub, lo.step (1-3), lo.failed ("1" when nothing started).
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

WINDOW = 'IOSWinLiveOpening.xml'
CANCEL, RETRY, BACK = 9001, 9011, 9012
RED = 'FFFF453A'
BLACK = 'FF000000'
GREY = 'FFA1A1A6'
FAILED = 'String.IsEqual(Window.Property(lo.failed),1)'
CX = 960
LOGO = 200


def prop(name):
    return '$INFO[Window.Property(%s)]' % name


def _pill(ident, x, y, w, text, fill, ink, onleft, onright, visible):
    """A button as on the approved board and on the sports card: its own colours always, with a soft ring while it has the focus."""
    focus = '<visible>Control.HasFocus(%d) + %s</visible>' % (ident, visible)
    ring = p.image(x - 8, y - 8, w + 16, 96, p.MEDIA + 'pill_96.png', '80FFFFFF', focus, border=48) + p.image(x - 3, y - 3, w + 6, 86, p.MEDIA + 'pill_96.png', BLACK, focus, border=43)
    return ring + ('<control type="button" id="%d"><visible>%s</visible><left>%d</left><top>%d</top><width>%d</width><height>80</height><label>[B]%s[/B]</label><font>wd_action</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="40" colordiffuse="%s">%spill_96.png</texturefocus><texturenofocus border="40" colordiffuse="%s">%spill_96.png</texturenofocus>'
            '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown></control>'
            % (ident, visible, x, y, w, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, onleft, onright, ident, ident))


def xml():
    ok = '!' + FAILED
    # Owner 2026-12-15: a channel opens in about 3 s, so the opening page is gone: only a turning ring over whatever is behind (the Live page) while it opens. The black page with the
    # channel's logo and name comes back only when nothing started (Try again / Back).
    body = ('<control type="group"><visible>%s</visible>' % FAILED) + p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', BLACK)
    # LIVE with its red dot
    body += p.image(CX - 44, 232, 16, 16, p.MEDIA + 'dot.png', RED, '', '', '', '8')
    body += p.label(CX - 20, 220, 200, 40, '[B]LIVE[/B]', 'wd_body', RED, 'left', '<aligny>center</aligny>')
    # the channel's own logo, no box behind it (its initials in a quiet round when the channel has no logo file)
    have = '!String.IsEmpty(Window.Property(lo.logo))'
    body += p.image(CX - LOGO // 2, 290, LOGO, LOGO, prop('lo.logo'), p.WHITE, '<visible>%s</visible>' % have, '>keep')
    body += p.surface(CX - LOGO // 2, 290, LOGO, LOGO, 'pill_150.png', '1FFFFFFF', 0, '<visible>String.IsEmpty(Window.Property(lo.logo))</visible>')
    body += p.label(CX - LOGO // 2, 290, LOGO, LOGO, '[B]%s[/B]' % prop('lo.initials'), 'wd_title', p.WHITE, 'center', '<aligny>center</aligny><visible>String.IsEmpty(Window.Property(lo.logo))</visible>')
    body += p.label(460, 516, 1000, 64, '[B]%s[/B]' % prop('lo.name'), 'wd_page', p.WHITE, 'center', '<aligny>center</aligny>')
    body += p.label(460, 584, 1000, 40, prop('lo.now'), 'wd_body', GREY, 'center', '<aligny>center</aligny>')
    body += '</control>'
    # opening: only the turning ring, in a dark round so it shows over any page; Back or Esc still cancels (a button with no picture holds the focus)
    size = 72
    body += p.surface(CX - 70, 540 - 70, 140, 140, 'pill_150.png', 'CC000000', 70, '<visible>%s</visible>' % ok)
    body += ('<control type="button" id="%d"><visible>%s</visible><left>0</left><top>0</top><width>1</width><height>1</height><onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown></control>'
             % (CANCEL, ok, CANCEL, CANCEL, CANCEL, CANCEL))
    body += ('<control type="group"><visible>%s</visible>%s%s</control>'
             % (ok, p.image(CX - size // 2, 504, size, size, p.MEDIA + 'qc_track.png', '33FFFFFF'),
                '<control type="group"><left>%d</left><top>504</top><width>%d</width><height>%d</height>'
                '<animation effect="rotate" start="0" end="-360" center="auto" time="1000" loop="true" condition="true">Conditional</animation>%s</control>'
                % (CX - size // 2, size, size, p.image(0, 0, size, size, p.MEDIA + 'qc_arc.png', p.WHITE))))
    # nothing started: one message and two buttons
    body += p.label(460, 740, 1000, 52, '[B]%s[/B]' % prop('lo.stage'), 'wd_heading', p.WHITE, 'center', '<aligny>center</aligny><visible>%s</visible>' % FAILED)
    body += p.label(460, 794, 1000, 40, prop('lo.sub'), 'wd_body', GREY, 'center', '<aligny>center</aligny><visible>%s</visible>' % FAILED)
    body += p.surface(CX - 36, 650, 72, 72, 'pill_72.png', '29FF453A', 36, '<visible>%s</visible>' % FAILED)
    body += p.label(CX - 36, 650, 72, 72, '[B]![/B]', 'wd_page', RED, 'center', '<aligny>center</aligny><visible>%s</visible>' % FAILED)
    body += _pill(RETRY, CX - 290, 920, 270, 'Try again', p.WHITE, BLACK, RETRY, BACK, FAILED)
    body += _pill(BACK, CX + 20, 920, 270, 'Back', 'FF2C2C2E', p.WHITE, RETRY, BACK, FAILED)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: Windows live channel opening card (black) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n') % (CANCEL, body)


def install(skin):
    target = Path(skin) / '1080i' / WINDOW
    text = xml()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [WINDOW]

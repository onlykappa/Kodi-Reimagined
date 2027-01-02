"""Windows-only page of the add-ons that come with the app (IOSAddonsKept.xml), 40 Design/Boards/v1.2/addon-windows-06-pre-integrated-mockups.html screen 2, approved by the
owner 2026-12-23. Board numbers times three.

preintegrated.py (Windows bootstrap) fills lists 9200 and 9250, six add-ons in the first and the rest in the second: label = name, property line = "Version x", art icon. The board drew the first five in one column;
Sir added POV, Prism and Otaku the same day (and Jacktook and Magneto, taken out in 1.4) (real add-ons only, nothing else on this page), and YouTube for the trailers.
"""
from pathlib import Path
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

NAME = 'IOSAddonsKept.xml'
W, H, M = home.W, home.H, home.M
BACK, LIST, MORE = 9001, 9200, 9250
ROW_H, ROWS, COL_W = 126, 6, home.COL_W
WHY_Y, LIST_Y = 138, 216                          # .why 46, .pl 72; the cards are as wide as on the Add-ons page
NOTE_Y = LIST_Y + ROWS * ROW_H + 24               # .pnote


def _row(focused, ident):
    words = COL_W - ap.TEXT_X - 90
    out = ap.row(COL_W, ROW_H, focused, ident)
    out += ap.picture(ap.PAD, (ROW_H - ap.TILE) // 2, ap.TILE, '$INFO[ListItem.Art(icon)]')
    out += p.label(ap.TEXT_X, 20, words, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(ap.TEXT_X, 68, words, 42, '$INFO[ListItem.Property(line)]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    return ap.place(out + ap.chevron(COL_W, ROW_H), ident)


def _column(ident, x, left, right):
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime tween="cubic" easing="out">200</scrolltime>'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (ident, x, LIST_Y, COL_W, ROWS * ROW_H, BACK, ident, left, right, COL_W, ROW_H, _row(False, ident), COL_W, ROW_H, _row(True, ident)))


def page():
    why = (capsule.pill(108, WHY_Y, 42, 42, '400A84FF') + p.label(108, WHY_Y, 42, 42, '[B]i[/B]', 'wd_caption', p.ACCENT, 'center', '<aligny>center</aligny>') +
           p.label(171, WHY_Y - 3, 1500, 48, '[B]These come with Kodi Reimagined. Only YouTube has updates of its own.[/B]', capsule.NAME_FONT, 'FFE5E5EA', 'left', '<scroll>false</scroll>'))
    rows = _column(LIST, M, LIST, MORE) + _column(MORE, M + COL_W + home.COL_GAP, LIST, MORE)
    note = p.label(108, NOTE_Y, W - 2 * M - 30, 44, 'The skin and a few helper parts are kept the same way. You never need to open them.', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + rows + why + note + ap.back(LIST, BACK) + ap.title('Pre-integrated add-ons')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: Pre-integrated add-ons, desktop (Version 1.2 board addon-windows-06 screen 2) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation><controls>%s</controls></window>\n' % (LIST, body))


def install(skin):
    capsule.install(skin)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

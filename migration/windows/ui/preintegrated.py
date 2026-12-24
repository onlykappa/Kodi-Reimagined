"""Windows-only page of the add-ons that come with the app (IOSAddonsKept.xml), 40 Design/Boards/v1.2/addon-windows-06-pre-integrated-mockups.html screen 2, approved by the
owner 2026-12-23. Board numbers times three.

preintegrated.py (Windows bootstrap) fills list 9200: label = name, property line = "Version x", art icon. Up from the first row reaches Back; the two lines are words only.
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
import addonparts as ap

NAME = 'IOSAddonsKept.xml'
W, H, M = home.W, home.H, home.M
BACK, LIST = 9001, 9200
ROW_H, LIST_W = 126, W - 2 * M
WHY_Y, LIST_Y, NOTE_Y = 138, 216, 900              # .why 46, .pl 72, .pnote 300


def _row(focused):
    out = ap.row(LIST_W, ROW_H, focused, LIST)
    out += ap.picture(ap.PAD, (ROW_H - ap.TILE) // 2, ap.TILE, '$INFO[ListItem.Art(icon)]')
    out += p.label(ap.TEXT_X, 20, LIST_W - ap.TEXT_X - 120, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', '<scroll>false</scroll>')
    out += p.label(ap.TEXT_X, 68, LIST_W - ap.TEXT_X - 120, 42, '$INFO[ListItem.Property(line)]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
    return ap.place(out + ap.chevron(LIST_W, ROW_H), LIST)


def page():
    why = (capsule.pill(108, WHY_Y, 42, 42, '400A84FF') + p.label(108, WHY_Y, 42, 42, '[B]i[/B]', 'wd_caption', p.ACCENT, 'center', '<aligny>center</aligny>') +
           p.label(171, WHY_Y - 3, 1500, 48, '[B]These come with Kodi Reimagined and update with it.[/B]', capsule.NAME_FONT, 'FFE5E5EA', 'left', '<scroll>false</scroll>'))
    rows = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime tween="cubic" easing="out">200</scrolltime>'
            '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (LIST, M, LIST_Y, LIST_W, 5 * ROW_H, BACK, LIST, LIST, LIST, LIST_W, ROW_H, _row(False), LIST_W, ROW_H, _row(True)))
    note = p.label(108, NOTE_Y, LIST_W - 30, 44, 'The skin and a few helper parts are kept the same way. You never need to open them.', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>')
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

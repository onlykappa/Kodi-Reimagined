"""Windows-only Install from zip file (IOSAddonsZip.xml), Version 1.2 Set 1 board 6 (40 Design/Boards/v1.2/addons-06-install-zip-mockups.html, approved by the owner
2026-12-22). addons_zip.py (Windows bootstrap) opens it and fills it.

Two ways the page looks (Window property az.mode):
  places  FOLDERS (Downloads, Desktop, Documents; list 9110) and DRIVES (the PC's drives and Network location; list 9120), each a card with a grey heading.
  files   one folder: the small "This PC > Downloads" line, its folders and zip files only (list 9100). A file being installed shows a thin bar and
          "Installing"; the property az.pct (0-100, by tens) moves the bar.
The warning (property az.warn, screen 1) is one box over the page while installing from a file is off: Cancel (9201, focused) and Turn on (9202).

Rows carry ListItem properties: line (the grey line), glyph and tint (the coloured tile), installing (true on the row being installed).
Arrows: Up from the first row reaches Back; in places Down from the last folder goes to the drives and Up from the first drive back to the folders. Back goes up
one folder, from a place's top back to the places, and from the places it closes. Inside the warning, Left and Right move between its two buttons.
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

NAME = 'IOSAddonsZip.xml'
W, H, M = home.W, home.H, home.M
BLUE, FOCUS_FILL, RING, CARD_R = home.BLUE, home.FOCUS_FILL, home.RING, home.CARD_R
LIST_W = W - 2 * M
ROW_H = 126
TILE = 84
PAD = 30
TEXT_X = PAD + TILE + PAD
BACK = 9001
FILES, FOLDERS, DRIVES = 9100, 9110, 9120
CANCEL, TURN_ON = 9201, 9202
PROP = lambda key: 'Window().Property(az.%s)' % key
PLACES = 'String.IsEqual(%s,places)' % PROP('mode')
IN_FOLDER = 'String.IsEqual(%s,files)' % PROP('mode')
WARN = '!String.IsEmpty(%s)' % PROP('warn')
CALM = 'String.IsEmpty(%s)' % PROP('warn')      # written out: '!' + WARN gave Kodi a double "not"
FOLDERS_SHOWN = 4
DRIVES_SHOWN = 4


def _row(w, focused):
    ty = (ROW_H - TILE) // 2
    installing = 'String.IsEqual(ListItem.Property(installing),true)'
    out = ''
    if focused:
        out += (p.surface(0, 0, w, ROW_H, 'round_s.png', BLUE, CARD_R) +
                p.surface(RING, RING, w - 2 * RING, ROW_H - 2 * RING, 'round_s.png', FOCUS_FILL, CARD_R - RING))
    else:
        out += p.image(0, 0, w, ROW_H, p.MEDIA + 'white.png', p.SURFACE) + p.image(TEXT_X, 0, w - TEXT_X - 28, 2, p.MEDIA + 'white.png', p.SEP)
    out += (p.surface(PAD, ty, TILE, TILE, 'tile84.png', '$INFO[ListItem.Property(tint)]', 21) +
            p.icon(PAD + 18, ty + 18, TILE - 36, p.ICONS + '$INFO[ListItem.Property(glyph)]', p.WHITE) +
            p.label(TEXT_X, 0, w - TEXT_X - 300, ROW_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                    '<scroll>%s</scroll><visible>String.IsEmpty(ListItem.Property(line))</visible>' % ('true' if focused else 'false')) +
            p.label(TEXT_X, 22, w - TEXT_X - 300, 48, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left',
                    '<scroll>%s</scroll><visible>!String.IsEmpty(ListItem.Property(line))</visible>' % ('true' if focused else 'false')) +
            p.label(TEXT_X, 72, w - TEXT_X - 300, 40, '$INFO[ListItem.Property(line)]', capsule.BODY_FONT, p.GREY, 'left', '<scroll>false</scroll>') +
            p.icon(w - PAD - 30, (ROW_H - 30) // 2, 30, 'chevron-right.png', p.GREY, '<visible>String.IsEqual(ListItem.Property(kind),folder)</visible>'))
    # board 6 screen 4: a thin bar on the file while it installs
    bar_w = 360
    bx = w - PAD - bar_w
    out += ('<control type="group"><visible>%s</visible>' % installing +
            p.label(bx, 18, bar_w, 44, '[B]Installing[/B]', 'wd_button', p.ACCENT, 'right') +
            capsule.pill(bx, 78, bar_w, 12, 'FF3A3A3C') +
            ''.join(capsule.pill(bx, 78, bar_w * k // 10, 12, BLUE,
                              '<visible>String.IsEqual(%s,%d)</visible>' % (PROP('pct'), k * 10)) for k in range(1, 11)) + '</control>')
    return out


def _list(ident, x, y, w, rows, moves, to_foot=False):
    """to_foot: the list's foot is pinned to the canvas bottom (the same rows on 16:9, more on 16:10 and 3:2; beta 1)."""
    size = ('<bottom>%d</bottom>' % (H - y - rows * ROW_H)) if to_foot else ('<height>%d</height>' % (rows * ROW_H))
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s<orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s<enable>%s</enable>'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (ident, x, y, w, size, moves, CALM, w, ROW_H, _row(w, False), w, ROW_H, _row(w, True)))


def _button(ident, x, y, w, text, fill, ink, moves):
    h = capsule.BT_H
    return (capsule.button(ident, x, y, w, h, fill) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s</control>' % (ident, x, y, w, h, moves) + capsule.words(x, y, w, h, text, ink))


def _warning():
    """Screen 1: one calm box instead of Kodi's two pop-ups and a trip to settings. Cancel has the focus; addons_zip.py handles the presses."""
    bw, bh = 1020, 560                                  # board 6 .pop: 340 px wide, 16 px sides; the two .bt share the row 8 px apart
    bx, by = (W - bw) // 2, (H - bh) // 2
    (left, right), bwid = capsule.split(bw - 2 * capsule.PAD, 2)
    first = bx + capsule.PAD + left
    gap = right - left - bwid
    # board 6: Cancel is the white one, with the focus; Turn on is grey
    return ('<control type="group"><visible>%s</visible>' % WARN +
            p.image(0, 0, W, H, p.MEDIA + 'white.png', 'B3000000') + p.surface(bx, by, bw, bh, 'round_s.png', 'FF1C1C1E', CARD_R) +
            capsule.pill((W - 96) // 2, by + 44, 96, 96, 'FFE08A00') + p.icon((W - 52) // 2, by + 66, 52, 'file-zipper.png', p.WHITE) +
            p.label(bx, by + 160, bw, 60, '[B]Installing from a file is off[/B]', 'wd_action', p.WHITE, 'center') +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>120</height><font>wd_v12_body</font><textcolor>%s</textcolor><align>center</align>'
            '<label>Add-ons from a file have not been checked by Kodi. They can use your files and saved sign-ins. Only install ones from people you trust.</label></control>'
            % (bx + 60, by + 230, bw - 120, p.GREY) +
            _button(CANCEL, first, by + 370, bwid, 'Cancel', p.WHITE, 'FF000000', '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>' % (CANCEL, TURN_ON, CANCEL, CANCEL)) +
            _button(TURN_ON, first + bwid + gap, by + 370, bwid, 'Turn on', capsule.GREY, p.WHITE, '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>' % (CANCEL, TURN_ON, TURN_ON, TURN_ON)) +
            p.label(bx, by + 480, bw, 44, 'You can turn it off again in System settings, under Add-ons.', 'wd_caption', p.GREY, 'center') + '</control>')


def page():
    top = 220
    back_down = ('<ondown condition="%s">%d</ondown><ondown condition="%s">%d</ondown>' % (PLACES, FOLDERS, IN_FOLDER, FILES))
    back = home.back(back_down, BACK, '<enable>%s</enable>' % CALM, M)
    title = p.label(M + 78 + 30, 36, 1500, 78, '[B]$INFO[%s][/B]' % PROP('title'), 'wd_s_title', p.WHITE, 'left', '<aligny>center</aligny>')
    crumb = p.label(M + PAD, 128, LIST_W, 44, '$INFO[%s]' % PROP('crumb'), capsule.BODY_FONT, p.GREY, 'left', '<visible>%s</visible>' % IN_FOLDER)
    folders_y = top
    drives_y = top + FOLDERS_SHOWN * ROW_H + 100
    places = ('<control type="group"><visible>%s</visible>' % PLACES +
              p.label(M + PAD, folders_y - 50, LIST_W, 44, 'FOLDERS', 'wd_button', p.GREY, 'left') +
              p.label(M + PAD, drives_y - 50, LIST_W, 44, 'DRIVES', 'wd_button', p.GREY, 'left') + '</control>' +
              _list(FOLDERS, M, folders_y, LIST_W, FOLDERS_SHOWN, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    % (BACK, DRIVES, FOLDERS, FOLDERS, PLACES)) +
              _list(DRIVES, M, drives_y, LIST_W, DRIVES_SHOWN, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    % (FOLDERS, DRIVES, DRIVES, DRIVES, PLACES)))
    files = _list(FILES, M, top - 20, LIST_W, (H - top) // ROW_H, '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                  % (BACK, FILES, FILES, IN_FOLDER), to_foot=True)
    empty = p.label(M, 420, LIST_W, 60, '[B]No folders or zip files here[/B]', 'wd_action', p.GREY, 'center',
                    '<visible>%s + Integer.IsEqual(Container(%d).NumItems,0)</visible>' % (IN_FOLDER, FILES))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + back + title + crumb + places + files + empty + _warning()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: install from zip file, desktop (Version 1.2 board 6) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (FOLDERS, body))


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

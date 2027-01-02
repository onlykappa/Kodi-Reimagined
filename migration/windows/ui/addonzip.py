"""Windows-only Install from zip file (IOSAddonsZip.xml), Version 1.2 Set 1 board 6 (40 Design/Boards/v1.2/addons-06-install-zip-mockups.html, approved by the owner
2026-12-22). addons_zip.py (Windows bootstrap) opens it and fills it.

Two ways the page looks (Window property az.mode):
  places  FOLDERS (Downloads, Desktop, Documents; list 9110) and DRIVES (the PC's drives and Network location; list 9120), each a card with a grey heading.
  files   one folder: the small "This PC > Downloads" line, its folders and zip files only (list 9100). A file being installed shows a thin bar and
          "Installing"; the property az.pct (0-100, by tens) moves the bar.
The warning (property az.warn, screen 1) is one box over the page while installing from a file is off: Cancel (9201, focused) and Turn on (9202).

Rows carry ListItem properties: line (the grey line), glyph and tint (the coloured tile), installing (true on the row being installed),
pos (its place in its card). The property az.folders is how many of the three folders this PC has.
Arrows: Up from the first row reaches Back; in places Down from the last folder goes to the drives and Up from the first drive back to the folders. Back goes up
one folder, from a place's top back to the places, and from the places it closes. Inside the warning, Left and Right move between its two buttons.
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

NAME = 'IOSAddonsZip.xml'
W, H, M = home.W, home.H, home.M
BLUE = home.BLUE
LIST_W = W - 2 * M
ROW_H = 108                             # .fr 36
TILE, PAD, TEXT_X = ap.TILE, ap.PAD, ap.TEXT_X
BACK = 9001
FILES, FOLDERS, DRIVES = 9100, 9110, 9120
CANCEL, TURN_ON = 9201, 9202
PROP = lambda key: 'Window().Property(az.%s)' % key
PLACES = 'String.IsEqual(%s,places)' % PROP('mode')
IN_FOLDER = 'String.IsEqual(%s,files)' % PROP('mode')
WARN = '!String.IsEmpty(%s)' % PROP('warn')
CALM = 'String.IsEmpty(%s)' % PROP('warn')      # written out: '!' + WARN gave Kodi a double "not"
FOLDERS_SHOWN = 3                       # Downloads, Desktop, Documents; a PC without one of them moves the drives up (az.folders)
TOP = 198                               # the first card: .wl top 48 and the heading's 18


def _row(w, focused, ident):
    installing = 'String.IsEqual(ListItem.Property(installing),true)'
    scroll = '<scroll>%s</scroll>' % ('true' if focused else 'false')
    named, lined = 'String.IsEmpty(ListItem.Property(line))', '!String.IsEmpty(ListItem.Property(line))'
    text_w = w - TEXT_X - 620                               # clear of the bar and Installing on the right
    out = (ap.row(w, ROW_H, focused, ident) + ap.tile(PAD, (ROW_H - TILE) // 2, p.ICONS + '$INFO[ListItem.Property(glyph)]', '$INFO[ListItem.Property(tint)]') +
           p.label(TEXT_X, 0, text_w, ROW_H, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', scroll + '<visible>%s</visible>' % named) +
           p.label(TEXT_X, 13, text_w, 46, '[B]$INFO[ListItem.Label][/B]', capsule.NAME_FONT, p.WHITE, 'left', scroll + '<visible>%s</visible>' % lined) +
           p.label(TEXT_X, 59, text_w, 42, '$INFO[ListItem.Property(line)]', ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll>') +
           ap.chevron(w, ROW_H, 'String.IsEqual(ListItem.Property(kind),folder)'))
    # board 6 screen 4: a thin bar (.mini 130 x 4) and the grey word after it on the file while it installs
    bar_w, bar_h, word_w = 390, 12, 160
    bx, by = w - PAD - word_w - PAD - bar_w, (ROW_H - 12) // 2
    out += ('<control type="group"><visible>%s</visible>' % installing +
            p.label(w - PAD - word_w, 0, word_w, ROW_H, 'Installing', ap.SUB_FONT, p.GREY, 'right') + capsule.pill(bx, by, bar_w, bar_h, 'FF3A3A3C') +
            ''.join(capsule.pill(bx, by, bar_w * k // 10, bar_h, BLUE, '<visible>String.IsEqual(%s,%d)</visible>' % (PROP('pct'), k * 10)) for k in range(1, 11)) + '</control>')
    return out


def _list(ident, x, y, w, rows, moves, to_foot=False):
    """to_foot: the list runs to the foot of the screen, whatever its shape (more rows on 16:10 and 3:2; beta 1)."""
    size = '<bottom>0</bottom>' if to_foot else ('<height>%d</height>' % (rows * ROW_H))
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width>%s<orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime>%s<enable>%s</enable>'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
            % (ident, x, y, w, size, moves, CALM, w, ROW_H, _row(w, False, ident), w, ROW_H, _row(w, True, ident)))


def _button(ident, x, y, w, text, fill, ink, moves):
    h = capsule.BT_H
    return (capsule.button(ident, x, y, w, h, fill) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s</control>' % (ident, x, y, w, h, moves) + capsule.words(x, y, w, h, text, ink))


def _warning():
    """Screen 1: one calm box instead of Kodi's two pop-ups and a trip to settings. Cancel has the focus; addons_zip.py handles the presses."""
    bw, bh = 1020, 480                                  # board 6 .pop: 340 px wide, 16 px sides; the two .bt share the row 8 px apart
    bx, by = (W - bw) // 2, (H - bh) // 2
    (left, right), bwid = capsule.split(bw - 2 * capsule.PAD, 2)
    first = bx + capsule.PAD + left
    gap = right - left - bwid
    # board 6: Cancel is the white one, with the focus; Turn on is grey
    return ('<control type="group"><visible>%s</visible>' % WARN +
            p.image(0, 0, W, H, p.MEDIA + 'white.png', '9E000000') +                                    # .wdim: 62 %
            '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>' % (W, H) +     # the box stays centred on a taller screen
            p.surface(bx, by, bw, bh, 'round_l48.png', p.SURFACE, 48) +
            p.label(bx, by + 42, bw, 57, '[B]Installing from a file is off[/B]', 'wd_v12_title', p.WHITE, 'center') +
            '<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>140</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
            '<label>Add-ons from a file have not been checked by Kodi. They can use your files and saved sign-ins. Only install ones from people you trust.</label></control>'
            % (bx + capsule.PAD, by + 110, bw - 2 * capsule.PAD, ap.SUB_FONT, p.GREY) +
            _button(CANCEL, first, by + 275, bwid, 'Cancel', p.WHITE, 'FF000000', '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>' % (CANCEL, TURN_ON, CANCEL, CANCEL)) +
            _button(TURN_ON, first + bwid + gap, by + 275, bwid, 'Turn on', capsule.GREY, p.WHITE, '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>' % (CANCEL, TURN_ON, TURN_ON, TURN_ON)) +
            p.label(bx + 20, by + 392, bw - 40, 46, 'You can turn it off again in System settings, under Add-ons.', ap.SUB_FONT, p.GREY, 'center') + '</control></control>')


def page():
    back_down = ''.join('<ondown condition="%s + Integer.IsGreater(Container(%d).NumItems,0)">%d</ondown>' % (cond, i, i)
                        for cond, i in ((PLACES, FOLDERS), (PLACES, DRIVES), (IN_FOLDER, FILES)))      # an empty folder has nothing to go down to
    back = ap.back(back_down, BACK, '<enable>%s</enable>' % CALM)
    title = ap.title('$INFO[%s]' % PROP('title'))
    crumb = p.label(M + PAD, 144, LIST_W - 2 * PAD, 42, '$INFO[%s]' % PROP('crumb'), ap.SUB_FONT, p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % IN_FOLDER)
    drives_y = TOP + FOLDERS_SHOWN * ROW_H + 72             # .hd margin 6 and its 18
    count = lambda n: 'String.IsEqual(%s,%d)' % (PROP('folders'), n)
    # Kodi's lists cannot move, so a PC without one of the three folders slides the drives up under the last one
    rise = ''.join('<animation effect="slide" start="0,0" end="0,-%d" time="0" condition="%s">Conditional</animation>' % (drives_y - TOP if n == 0 else (FOLDERS_SHOWN - n) * ROW_H, count(n))
                   for n in range(FOLDERS_SHOWN))
    places = (ap.heading(M, TOP - 54, LIST_W, 'FOLDERS', '%s + !%s' % (PLACES, count(0))) +
              _list(FOLDERS, M, TOP, LIST_W, FOLDERS_SHOWN, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    % (BACK, DRIVES, FOLDERS, FOLDERS, PLACES)) +
              '<control type="group">%s' % rise + ap.heading(M, drives_y - 54, LIST_W, 'DRIVES', PLACES) +
              _list(DRIVES, M, drives_y, LIST_W, 0, '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                    % (count(0), BACK, FOLDERS, DRIVES, DRIVES, DRIVES, PLACES), to_foot=True) + '</control>')
    files = _list(FILES, M, 204, LIST_W, 0, '<onup>%d</onup><onleft>%d</onleft><onright>%d</onright><visible>%s</visible>'
                  % (BACK, FILES, FILES, IN_FOLDER), to_foot=True)
    empty = p.label(M, 336, LIST_W, 62, '[B]No folders or zip files here[/B]', ap.EMPTY_FONT, p.WHITE, 'center',
                    '<visible>%s + Integer.IsEqual(Container(%d).NumItems,0)</visible>' % (IN_FOLDER, FILES))
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG) + back + title + crumb + places + files + empty + _warning()
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi Reimagined: install from zip file, desktop (Version 1.2 board 6) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<controls>%s</controls></window>\n' % (FOLDERS, body))


TEXTURES = {'round_l48.png': lambda: p.rounded(100, 100, 48)}      # .pop: 16 px corners


def install(skin):
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

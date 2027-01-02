"""Windows-only: the text reader, one card for anything you only need to read (Version 1.2 board 40 Design/Boards/v1.2/popups-04-text-reader-mockups.html,
approved by the owner 2026-12-23). It replaces Kodi's plain text viewer on the Windows paths.

IOSTextReader.xml, opened by text_reader.show (shared bootstrap lib):
  tr.title          the heading
  tr.text           the text (Kodi markup: [B] for the bold parts)
  tr.lines          how many lines the card shows (1-12); with more the text scrolls with a bar on the right (tr.long = 1)
Close is 9790 + lines (one per card height, so it sits under the text); it has the focus and Back does the same. Up from Close goes into the bar
when the text scrolls (Up and Down scroll it, Down comes back).
Sizes are the board's CSS x 2: the card 640 wide (corner 22, 24 / 28 in), the title 19 px, the text 14 px at 1.55 lines in #c7c7cc, at most 270 px tall,
the bar 5 px, Close blue with the white ring, 16 px under the text.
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
import holdmenu as hm

NAME = 'IOSTextReader.xml'
W, H = hm.W, hm.H
TEXT, BAR, CLOSE0 = 9781, 9782, 9790
MAX_LINES, LINE = 12, 43
CW, PAD_X, PAD_Y = 1396, 58, 50     # 28 and 24 px in, and the 1 px edge
CX, RW = (W - CW) // 2, CW - 2 * PAD_X
TEXT_Y = PAD_Y + hm.TITLE_H + 24
INK = 'FFC7C7CC'
LINES = 'Window().Property(tr.lines)'
IS_LINES = lambda n: 'String.IsEqual(%s,%d)' % (LINES, n)
LONG = 'String.IsEqual(Window().Property(tr.long),1)'
V = hm.V


def card_h(n):
    return TEXT_Y + n * LINE + 32 + hm.CLOSE_H + PAD_Y


TALLEST = card_h(MAX_LINES)
TOP = (H - TALLEST) // 2


def slide(n):
    return (TALLEST - card_h(n)) // 2


def close_id(n):
    return CLOSE0 + n


def _close(n):
    ident, y = close_id(n), TOP + TEXT_Y + n * LINE + 32
    x = CX + PAD_X
    up = '<onup condition="%s">%d</onup>' % (LONG, BAR)
    return (hm.row_fill(x, y, RW, hm.CLOSE_H, True, V(IS_LINES(n) + ' + Control.HasFocus(%d)' % ident)) +
            hm.row_fill(x, y, RW, hm.CLOSE_H, False, V(IS_LINES(n) + ' + !Control.HasFocus(%d)' % ident)) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
            '%s%s</control>' % (ident, x, y, RW, hm.CLOSE_H, up, V(IS_LINES(n))) +
            p.label(x, y, RW, hm.CLOSE_H, '[B]Close[/B]', hm.ROW_FONT, p.WHITE, 'center', '<aligny>center</aligny><scroll>false</scroll>' + V(IS_LINES(n))))


def page():
    shapes = range(1, MAX_LINES + 1)
    cards = ''.join(hm.card(CX, TOP, CW, card_h(n), V(IS_LINES(n))) for n in shapes)
    title = p.label(CX + PAD_X, TOP + PAD_Y, RW, hm.TITLE_H, '[B]$INFO[Window().Property(tr.title)][/B]', hm.TITLE_FONT, p.WHITE, 'center',
                    '<aligny>center</aligny><scroll>false</scroll>')
    box_h = MAX_LINES * LINE
    text = ('<control type="textbox" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_text</font><textcolor>%s</textcolor>'
            '<align>left</align><pagecontrol>%d</pagecontrol><label>$INFO[Window().Property(tr.text)]</label></control>'
            % (TEXT, CX + PAD_X, TOP + TEXT_Y, RW - 44, box_h, INK, BAR))
    bar = ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
           '<texturesliderbackground border="5" colordiffuse="%s">%spop_bar.png</texturesliderbackground>'
           '<texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar><texturesliderbarfocus border="5" colordiffuse="%s">%spop_bar.png</texturesliderbarfocus>'
           '<orientation>vertical</orientation><showonepage>false</showonepage>%s%s</control>'
           % (BAR, CX + CW - PAD_X - 10, TOP + TEXT_Y, box_h, hm.GREY, p.MEDIA, p.MEDIA, hm.BLUE, p.MEDIA,
              ''.join('<ondown condition="%s">%d</ondown>' % (IS_LINES(n), close_id(n)) for n in shapes), V(LONG)))
    body = cards + title + text + bar + ''.join(_close(n) for n in shapes)
    moves = ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (slide(n), IS_LINES(n))
                    for n in shapes if slide(n))
    dim = p.image(0, 0, W, H, p.MEDIA + 'white.png', hm.DIM)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows text reader (Version 1.2 board popups-04) -->\n'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation><controls>%s<control type="group">%s%s</control></controls></window>\n'
            % (close_id(MAX_LINES), dim, moves, body))


def install(skin):
    done = hm.install_textures(skin)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]

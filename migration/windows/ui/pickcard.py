"""Windows-only pick card for the download path (boards download-1 season picker, download-3 select episodes, download-5 season versions; approved 2026-12-22).

One wide card over the dimmed page: the title's poster at the left; at the right the title, a line under it, an optional note, an optional header pill (Select all), a scrolling
list (Kodi list control, rows set from Python), and the buttons (a primary one, which stays dim until it has something to do, and Close). IOSWinPick.xml reads window properties:
Pick.poster, Pick.title, Pick.sub, Pick.note, Pick.header (the header pill's text, empty for none), Pick.primary (the primary pill's text, empty for none), Pick.count ('0' dims the
primary pill), Pick.message (the loading / failed words in the list's place; empty once rows are there). Each row: label, label2 (the right-hand words), Property(lead) the small left tag, Property(kind) = ok | warn | done | dim (colour of the tag and right words),
Property(tick) = '1' | '0' (shown only when Property(ticks) = '1'). Ids: 9801 header pill, 9802 primary, 9803 Close beside the primary, 9804 Close alone, 9810 the list (with a header
pill above it), 9811 the list (without). The Python side is resources/lib/win_pick.py.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'IOSWinPick.xml'
CARD_W, CARD_H = 1380, 840
RX, RW = 404, 920                     # the right-hand column
ROW_H = 56                            # nine season rows (board download-1) or seven episode rows (board 3) fit
HEADER, PRIMARY, CLOSE_BESIDE, CLOSE_ALONE, LIST_WITH, LIST_WITHOUT = 9801, 9802, 9803, 9804, 9810, 9811
BUTTON_Y, BUTTON_H = 724, 76
DONE_W = 210                          # "Downloaded" in its longest language, with the space beside it
AMBER, GREEN = 'FFFF9F0A', 'FF30D158'
HAS_HEADER = '!String.IsEmpty(Window.Property(Pick.header))'
HAS_PRIMARY = '!String.IsEmpty(Window.Property(Pick.primary))'
PRIMARY_READY = '!String.IsEqual(Window.Property(Pick.count),0)'


def _pill(ident, x, y, w, text, fill, ink, extra='', focus='FFFFFFFF', focus_ink='FF000000'):
    high, round_ = (BUTTON_H, 72) if ident != HEADER else (64, 64)
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><disabledcolor>66FFFFFF</disabledcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="%d" colordiffuse="%s">%spill_%d.png</texturefocus><texturenofocus border="%d" colordiffuse="%s">%spill_%d.png</texturenofocus>%s</control>'
            % (ident, x, y, w, high, text, ink, focus_ink, round_ // 2, focus, p.MEDIA, round_, round_ // 2, fill, p.MEDIA, round_, extra))


def _row_layouts(width):
    """itemlayout and focusedlayout: tick circle, tag, label, right-hand words."""
    def one(focused):
        body = ''
        if focused:
            body += p.surface(0, 4, width, ROW_H - 8, 'pill_%d.png' % (ROW_H - 8), 'FF3A3A3C', (ROW_H - 8) // 2)      # as tall as the row (capsule.py draws it): taller ends lay over each other as a line
        body += ('<control type="image"><left>22</left><top>%d</top><width>28</width><height>28</height><texture colordiffuse="FF636366">%spill_72.png</texture>'
                 '<visible>String.IsEqual(ListItem.Property(ticks),1)</visible></control>' % ((ROW_H - 28) // 2, p.MEDIA))
        body += ('<control type="image"><left>22</left><top>%d</top><width>28</width><height>28</height><texture colordiffuse="FF0A84FF">%spill_72.png</texture>'
                 '<visible>String.IsEqual(ListItem.Property(tick),1)</visible></control>' % ((ROW_H - 28) // 2, p.MEDIA))
        body += ('<control type="image"><left>30</left><top>%d</top><width>12</width><height>12</height><texture colordiffuse="FFFFFFFF">%spill_72.png</texture>'
                 '<visible>String.IsEqual(ListItem.Property(tick),1)</visible></control>' % ((ROW_H - 12) // 2, p.MEDIA))
        for kind, color in (('ok', GREEN), ('warn', AMBER), ('done', p.GREY), ('dim', p.DIM), ('', p.GREY)):
            cond = ('String.IsEqual(ListItem.Property(kind),%s)' % kind) if kind else 'String.IsEmpty(ListItem.Property(kind))'
            body += ('<control type="label"><left>%d</left><top>0</top><width>150</width><height>%d</height><font>wd_caption</font><textcolor>%s</textcolor><align>left</align>'
                     '<aligny>center</aligny><label>[B]$INFO[ListItem.Property(lead)][/B]</label><visible>%s</visible></control>' % (70, ROW_H, color, cond))
            body += ('<control type="label"><left>%d</left><top>0</top><width>%d</width><height>%d</height><font>wd_body</font><textcolor>%s</textcolor><align>right</align>'
                     '<aligny>center</aligny><label>$INFO[ListItem.Label2]</label><visible>%s</visible></control>' % (width - 420 - 24, 420, ROW_H, color, cond))
        for dim in (False, True):
            for lead in (False, True):
                left = 232 if lead else 70
                cond = '%sString.IsEqual(ListItem.Property(kind),dim) + %sString.IsEmpty(ListItem.Property(lead))' % ('' if dim else '!', '!' if lead else '')
                # the name has all the room the words at the right leave: none stand there, "Downloaded" (an episode), or a season's longer line
                for room, when in ((24, 'String.IsEmpty(ListItem.Label2)'), (DONE_W, '!String.IsEmpty(ListItem.Label2) + String.IsEqual(ListItem.Property(ticks),1)'),
                                   (440, '!String.IsEmpty(ListItem.Label2) + !String.IsEqual(ListItem.Property(ticks),1)')):
                    body += ('<control type="label"><left>%d</left><top>0</top><width>%d</width><height>%d</height><font>wd_body</font><textcolor>%s</textcolor><align>left</align>'
                             '<aligny>center</aligny><label>$INFO[ListItem.Label]</label><visible>%s</visible></control>' % (
                                 left, width - left - room, ROW_H, p.DIM if dim else 'FFFFFFFF', cond + ' + ' + when))
        return body
    return '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>' % (width, ROW_H, one(False), width, ROW_H, one(True))


def _list(ident, top, rows, header):
    up = '<onup condition="%s">%d</onup>' % (HAS_HEADER, HEADER) if header else ''
    down = ('<ondown condition="%s + %s">%d</ondown><ondown condition="%s">%d</ondown><ondown>%d</ondown>'
            % (HAS_PRIMARY, PRIMARY_READY, PRIMARY, HAS_PRIMARY, CLOSE_BESIDE, CLOSE_ALONE))
    # Right jumps straight to the buttons, so a long list (a 21-episode season) never needs 20 Down presses to reach Download
    right = ('<onright condition="%s + %s">%d</onright><onright condition="%s">%d</onright><onright>%d</onright>'
             % (HAS_PRIMARY, PRIMARY_READY, PRIMARY, HAS_PRIMARY, CLOSE_BESIDE, CLOSE_ALONE))
    return ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><scrolltime>150</scrolltime><orientation>vertical</orientation>%s%s%s%s</control>'
            % (ident, RX, top, RW, rows * ROW_H, up, down, right, _row_layouts(RW)))


def window():
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    body = p.surface(0, 0, CARD_W, CARD_H, 'group.png', p.SURFACE, 72)
    body += ('<control type="image"><left>56</left><top>56</top><width>300</width><height>450</height><aspectratio>scale</aspectratio>'
             '<texture>$INFO[Window.Property(Pick.poster)]</texture></control>')
    body += p.label(RX, 44, RW, 56, '[B]$INFO[Window.Property(Pick.title)][/B]', 'wd_page', p.WHITE, 'left')
    body += p.label(RX, 100, RW, 36, '$INFO[Window.Property(Pick.sub)]', 'wd_body', p.GREY, 'left')
    body += p.label(RX, 140, RW, 56, '$INFO[Window.Property(Pick.note)]', 'wd_caption', p.GREY, 'left', '<wrapmultiline>true</wrapmultiline><aligny>top</aligny>')
    # the list sits lower when there is a header pill (Select all), and shorter
    body += ('<control type="group"><visible>%s</visible>%s%s</control>' % (HAS_HEADER, _pill(HEADER, RX, 204, RW, '$INFO[Window.Property(Pick.header)]', 'FF2C2C2E', p.WHITE,
             '<onup>%d</onup><ondown>%d</ondown>' % (HEADER, LIST_WITH)), _list(LIST_WITH, 284, 7, True)))
    body += '<control type="group"><visible>!%s</visible>%s</control>' % (HAS_HEADER, _list(LIST_WITHOUT, 204, 9, False))
    # loading and failed screens (boards download-1 and 3): one message where the list sits
    body += p.label(RX, 300, RW, 160, '$INFO[Window.Property(Pick.message)]', 'wd_body', p.GREY, 'center',
                    '<wrapmultiline>true</wrapmultiline><visible>!String.IsEmpty(Window.Property(Pick.message))</visible>')
    # buttons: a primary (dim until it has something to do) beside Close, or Close alone
    body += ('<control type="group"><visible>%s</visible>%s%s</control>' % (HAS_PRIMARY,
             _pill(PRIMARY, RX, BUTTON_Y, 540, '$INFO[Window.Property(Pick.primary)]', 'FF2C2C2E', p.WHITE,
                   '<enable>%s</enable><onleft>%d</onleft><onright>%d</onright><onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown>' % (
                       PRIMARY_READY, PRIMARY, CLOSE_BESIDE, HAS_HEADER, LIST_WITH, LIST_WITHOUT, CLOSE_BESIDE)),
             _pill(CLOSE_BESIDE, RX + 540 + 24, BUTTON_Y, RW - 540 - 24, 'Close', 'FF2C2C2E', p.WHITE,
                   '<onleft condition="%s">%d</onleft><onleft>%d</onleft><onright>%d</onright><onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown>' % (
                       PRIMARY_READY, PRIMARY, CLOSE_BESIDE, CLOSE_BESIDE, HAS_HEADER, LIST_WITH, LIST_WITHOUT, CLOSE_BESIDE))))
    body += ('<control type="group"><visible>!%s</visible>%s</control>' % (HAS_PRIMARY,
             _pill(CLOSE_ALONE, RX, BUTTON_Y, RW, 'Close', 'FF2C2C2E', p.WHITE,
                   '<onup condition="%s">%d</onup><onup>%d</onup><ondown>%d</ondown>' % (HAS_HEADER, LIST_WITH, LIST_WITHOUT, CLOSE_ALONE))))
    card = '<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (CARD_W, CARD_H, body)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, pick card (download path) -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n') % (p.MARKER, CLOSE_ALONE, dim, card)


def install(skin):
    target = Path(skin) / '1080i' / FILE
    text = window()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [FILE]

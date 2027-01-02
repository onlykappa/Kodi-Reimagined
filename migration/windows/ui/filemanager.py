"""Windows-only File manager (FileManager.xml), drawn for a wide window: the approved mockup, board 8 of migration/windows/mockups/status-pages-proposed.html.

Two panes side by side, each a heading, the folder it shows and its item count over a list of rows. Kodi's file manager copies and moves between its two lists, so both stay
with Kodi's own ids: 20 (left) and 21 (right) the lists, 101 / 102 the folder labels, 12 / 13 the counts, 9001 back. PC build 95: the interim phone page stacked the lists for a
2090-high screen, so on the 1080-high window they had no height and the page showed "2 Objects" with no rows.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

NAME = 'FileManager.xml'
MARGIN = 90
GAP = 40
PANE = (1920 - 2 * MARGIN - GAP) // 2
ROW = 96
TOP = 330


def _layout(focused, ident):
    x = 24 + 64 + 22
    return (p.image(0, 0, PANE, ROW, p.MEDIA + 'white.png', p.SURFACE) +
            (p.image(0, 0, PANE, ROW, p.MEDIA + 'white.png', p.SURFACE2, '<visible>Control.HasFocus(%d)</visible>' % ident) if focused else '') +
            p.image(x, ROW - 2, PANE - x - 28, 2, p.MEDIA + 'white.png', p.SEP) +
            p.surface(24, (ROW - 64) // 2, 64, 64, 'tile100.png', 'FF0F0F10', 22) +
            p.image(24 + 6, (ROW - 64) // 2 + 6, 52, 52, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep') +
            p.label(x, 8, PANE - x - 150, 46, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll><visible>!String.IsEmpty(ListItem.Label2)</visible>') +
            p.label(x, 50, PANE - x - 40, 36, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            p.label(x, 0, PANE - x - 150, ROW, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll><visible>String.IsEmpty(ListItem.Label2)</visible>') +
            p.icon(PANE - 74, (ROW - 36) // 2, 36, 'check.png', p.ACCENT, '<visible>ListItem.IsSelected</visible>'))


def _pane(ident, label_id, count_id, left, title, nav):
    return (p.label(left + 24, 150, PANE - 300, 56, '[B]%s[/B]' % title, 'wd_heading', p.WHITE, 'left', '<scroll>false</scroll>') +
            '<control type="label" id="%d"><left>%d</left><top>212</top><width>%d</width><height>40</height><font>wd_caption</font><textcolor>%s</textcolor><scroll>true</scroll></control>' % (
                label_id, left + 24, PANE - 48, p.DIM) +
            '<control type="label" id="%d"><left>%d</left><top>150</top><width>240</width><height>56</height><font>wd_caption</font><textcolor>%s</textcolor><align>right</align><aligny>center</aligny></control>' % (
                count_id, left + PANE - 264, p.GREY) +
            '<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><bottom>40</bottom><orientation>vertical</orientation>'
            '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>9001</onup>%s'
            '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>' % (
                ident, left, TOP - 40, PANE, nav, PANE, ROW, _layout(False, ident), PANE, ROW, _layout(True, ident)))


def page():
    body = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) +
            _pane(20, 101, 12, MARGIN, 'Files', '<onright>21</onright>') +
            _pane(21, 102, 13, MARGIN + PANE + GAP, 'Copy and move to', '<onleft>20</onleft>') +
            p.image(0, 0, 1920, 130, p.MEDIA + 'white.png', p.BG) +
            p.label(MARGIN + 100, 24, 1200, 100, '[B]File Manager[/B]', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.nav_button(9001, MARGIN - 18, 24, 'chevron-left.png', 'Action(Back)', '<ondown>20</ondown>'))
    root = ET.fromstring('<window><defaultcontrol always="true">20</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: File manager, board 8 -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

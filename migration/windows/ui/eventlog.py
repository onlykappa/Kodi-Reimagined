"""Windows-only Event log (EventLog.xml), drawn for a wide window (PC build 96: the stretched phone page had half-width rows).

Back arrow, title and Clear on one line; a card of the three options (Kodi's buttons 21, 22 and the toggle 4); then one wide list 50 of events, each with its title and its
time or description. Kodi's own ids are kept: 50 the list, 21 / 22 / 4 the options, 20 Clear, 9001 back; the labels are Kodi's own strings ($LOCALIZE).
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

NAME = 'EventLog.xml'
MARGIN = 90
W = 1740
OPT = 88
ROW = 112


def _layout(focused):
    return (p.image(0, 0, W, ROW, p.MEDIA + 'white.png', p.SURFACE2 if focused else p.SURFACE) +
            p.image(28, ROW - 2, W - 28 - 28, 2, p.MEDIA + 'white.png', p.SEP) +
            p.label(28, 10, W - 360, 50, '$INFO[ListItem.Label]', 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(28, 58, W - 360, 40, '$INFO[ListItem.Label2]', 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))


def _option(kind, ident, y, label, alt, up, down):
    extra = ('<altlabel>%s</altlabel>' % alt) if kind == 'togglebutton' else ''
    tail = '<alttexturefocus border="43" colordiffuse="1FFFFFFF">%shl.png</alttexturefocus><alttexturenofocus />' % p.MEDIA if kind == 'togglebutton' else ''
    return ('<control type="%s" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label>%s</label>%s<font>wd_button</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>32</textoffsetx>'
            '<texturefocus border="43" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus />%s<onup>%d</onup><ondown>%d</ondown></control>' % (
                kind, ident, y, W, OPT, label, extra, p.WHITE, p.WHITE, p.MEDIA, tail, up, down))


def page():
    options = ('<control type="group"><left>%d</left><top>150</top><width>%d</width><height>%d</height>' % (MARGIN, W, 3 * OPT) +
               p.surface(0, 0, W, 3 * OPT, 'group.png', p.SURFACE, 72) +
               '<control type="group" id="9010">' +
               _option('button', 21, 0, '$LOCALIZE[14119]', '', 9001, 22) +
               _option('togglebutton', 22, OPT, '$LOCALIZE[14121]', '$LOCALIZE[14121]', 21, 4) +
               _option('togglebutton', 4, 2 * OPT, '$LOCALIZE[584]', '$LOCALIZE[585]', 22, 50) +
               '</control></control>')
    lst = ('<control type="list" id="50"><left>%d</left><top>%d</top><width>%d</width><bottom>40</bottom><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>4</onup><itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout></control>' % (
               MARGIN, 150 + 3 * OPT + 36, W, W, ROW, _layout(False), W, ROW, _layout(True)))
    none = p.label(MARGIN, 640, W, 60, 'No events', 'wd_heading', p.GREY, 'center', '<visible>Integer.IsEqual(Container(50).NumItems,0)</visible>')
    clear = ('<control type="button" id="20"><left>%d</left><top>40</top><width>240</width><height>72</height><label>$LOCALIZE[192]</label><font>wd_button</font>'
             '<textcolor>FFFF453A</textcolor><focusedcolor>66FF453A</focusedcolor><align>right</align><aligny>center</aligny><texturefocus /><texturenofocus />'
             '<onleft>9001</onleft><ondown>21</ondown></control>' % (1920 - MARGIN - 240))
    body = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + lst + none + p.image(0, 0, 1920, 142, p.MEDIA + 'white.png', p.BG) + options +
            p.label(MARGIN + 100, 24, 1200, 100, '[B]Event log[/B]', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>') + clear +
            p.nav_button(9001, MARGIN - 18, 24, 'chevron-left.png', 'Action(Back)', '<ondown>21</ondown>'))
    root = ET.fromstring('<window><defaultcontrol always="true">50</defaultcontrol><views>50</views><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: Event log -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

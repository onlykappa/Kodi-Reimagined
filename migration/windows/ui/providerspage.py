"""Windows-only Providers page (IOSProviders.xml), drawn for a wide window: the approved mockup, board 1 of migration/windows/mockups/status-pages-proposed.html.

The shared page is the phone's 972-wide column with 170-high rows. Here: the back arrow, the title and Check all on one line, the two tabs as chips, the four counts as tiles
across the page, and the providers as grouped rows 96 high. Same ids (9001 back, 9101/9102 tabs, 9611+ a provider, 9690 Check all, 9691 Stop checking), same window
properties as the shared page (providers_page.py fills them): tab, lead, n.total / n.working / n.attention / n.unchecked, foot, running, run.title / run.note / run.bar,
list.title, count, and for slot N prov.N.head / name / sub / initial / tint / status / tone / pos.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p
import settings_page as sp

NAME = 'IOSProviders.xml'
MARGIN = 90
W = 1740
ROW = 96
TILE = 60
PAD = 28


def _P(key):
    return '$INFO[Window().Property(%s)]' % key


def _shape(pos_key, h=ROW):
    out = ''
    for pos, tex in (('only', 'row_only.png'), ('first', 'row_first.png'), ('last', 'row_last.png')):
        out += p.image(0, 0, W, h, p.MEDIA + tex, p.SURFACE, '<visible>String.IsEqual(Window().Property(%s),%s)</visible>' % (pos_key, pos), border=43)
    return out + p.image(0, 0, W, h, p.MEDIA + 'white.png', p.SURFACE, '<visible>String.IsEqual(Window().Property(%s),mid)</visible>' % pos_key)


def _tones(key, x, y, w):
    out = ''
    for tone, colour in sp.TONES:
        out += p.label(x, y, w, ROW, _P(key + '.status'), 'wd_caption', colour, 'right',
                       '<visible>String.IsEqual(Window().Property(%s.tone),%s)</visible><scroll>false</scroll>' % (key, tone))
    return out


def _row(n):
    key = 'prov.%d' % n
    x = PAD + TILE + 28
    xml = ('<control type="group"><visible>!String.IsEmpty(Window().Property(%s.name))</visible><width>%d</width><height>%d</height>' % (key, W, ROW) + _shape(key + '.pos') +
           p.image(x, 0, W - x - 28, 2, p.MEDIA + 'white.png', p.SEP, '<visible>String.IsEqual(Window().Property(%s.pos),mid) | String.IsEqual(Window().Property(%s.pos),last)</visible>' % (key, key)) +
           '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>' % (9610 + n, W, ROW, sp.highlight(p, W, ROW)))
    xml += (p.surface(PAD, (ROW - TILE) // 2, TILE, TILE, 'tile100.png', _P(key + '.tint'), 28) +
            p.label(PAD, (ROW - TILE) // 2, TILE, TILE, _P(key + '.initial'), 'wd_button', p.WHITE, 'center', '<shadowcolor>FF000000</shadowcolor><visible>![String.IsEqual(Window().Property(%s.tint),FFFFFFFF)]</visible>' % key) +
            p.label(PAD, (ROW - TILE) // 2, TILE, TILE, _P(key + '.initial'), 'wd_button', 'FF000000', 'center', '<visible>String.IsEqual(Window().Property(%s.tint),FFFFFFFF)</visible>' % key) +   # PC build 90: white initials on a white tile
            p.label(x, 10, W - x - 420, 46, _P(key + '.name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.label(x, 52, W - x - 420, 36, _P(key + '.sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') +
            _tones(key, W - PAD - 36 - 360, 0, 340) + p.icon(W - PAD - 30, (ROW - 30) // 2, 30, 'chevron-right.png', p.DIM) + '</control>')
    return xml


def _stat(i, key, colour, caption):
    cw = (W - 2 * PAD - 3 * 16) // 4
    x = PAD + i * (cw + 16)
    return (p.surface(x, 20, cw, 110, 'round_s.png', p.SURFACE2, 26) + p.label(x + 24, 20, cw - 48, 70, _P(key), 'wd_page', colour, 'left', '<aligny>center</aligny>') +
            p.label(x + 24, 82, cw - 48, 40, caption, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))


def page():
    idle = 'String.IsEmpty(Window().Property(running))'
    running = '!String.IsEmpty(Window().Property(running))'
    tabs = ''
    for i, (key, title, x) in enumerate((('streaming', 'Streaming & downloads', 0), ('sports', 'Sports', 330))):
        on = 'String.IsEqual(Window().Property(tab),%s)' % key
        tabs += (p.image(x, 0, 310 if i == 0 else 160, 64, p.MEDIA + 'round_s.png', 'FFFFFFFF', '<visible>%s</visible>' % on, border=26) +
                 p.image(x, 0, 310 if i == 0 else 160, 64, p.MEDIA + 'round_s.png', p.SURFACE2, '<visible>!%s</visible>' % on, border=26) +
                 '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>64</height><label></label><texturefocus border="26" colordiffuse="33FFFFFF">%sround_s.png</texturefocus><texturenofocus /></control>' % (9101 + i, x, 310 if i == 0 else 160, p.MEDIA) +
                 p.label(x, 0, 310 if i == 0 else 160, 64, title, 'wd_button', 'FF000000', 'center', '<visible>%s</visible><scroll>false</scroll>' % on) +
                 p.label(x, 0, 310 if i == 0 else 160, 64, title, 'wd_button', p.WHITE, 'center', '<visible>!%s</visible><scroll>false</scroll>' % on))
    counts = ('<control type="group"><visible>%s</visible><width>%d</width><height>160</height>' % (idle, W) + p.surface(0, 0, W, 150, 'group.png', p.SURFACE, 72) +
              _stat(0, 'n.total', p.WHITE, 'providers') + _stat(1, 'n.working', 'FF30D158', 'working') + _stat(2, 'n.attention', 'FFFF9F0A', 'need a look') +
              _stat(3, 'n.unchecked', p.GREY, 'not checked') + '</control>')
    foot = ('<control type="group"><visible>%s</visible><width>%d</width><height>80</height>' % (idle, W) + p.label(PAD, 6, W - 2 * PAD, 70, _P('foot'), 'wd_caption', p.GREY, 'left',
            '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>') + '</control>')
    progress = ('<control type="group"><visible>%s</visible><width>%d</width><height>180</height>' % (running, W) + p.surface(0, 0, W, 160, 'group.png', p.SURFACE, 72) +
                p.label(PAD, 16, W - 2 * PAD, 50, _P('run.title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
                p.image(PAD, 78, W - 2 * PAD, 8, p.MEDIA + 'white.png', 'FF3A3A3C') +
                ''.join(p.image(PAD, 78, max(16, (W - 2 * PAD) * k // 10), 8, p.MEDIA + 'white.png', p.ACCENT, '<visible>String.IsEqual(Window().Property(run.bar),%d)</visible>' % k) for k in range(1, 11)) +
                p.label(PAD, 98, W - 2 * PAD, 50, _P('run.note'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>') + '</control>')
    built = ('<control type="group"><width>%d</width><height>60</height>' % W + p.label(PAD, 0, W, 56, _P('list.title'), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>') +
             p.label(PAD, 0, W - 2 * PAD, 56, _P('count'), 'wd_caption', p.GREY, 'right', '<aligny>bottom</aligny>') + '</control>')

    def heading(n):
        return ('<control type="group"><visible>!String.IsEmpty(Window().Property(prov.%d.head))</visible><width>%d</width><height>64</height>' % (n, W) +
                p.label(PAD, 0, W, 56, _P('prov.%d.head' % n), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>') + '</control>')
    body = ('<control type="group"><width>%d</width><height>84</height>%s</control>' % (W, tabs) + '<control type="group"><width>%d</width><height>20</height></control>' % W +
            counts + progress + foot + built + ''.join(heading(n) + _row(n) for n in range(1, sp.PROV_SLOTS + 1)) + '<control type="group"><width>%d</width><height>120</height></control>' % W)
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>230</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords>%s</control>' % (MARGIN, W, body))
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], '<ondown>9101</ondown>')
    title = p.label(MARGIN + 100, 40, 800, 108, 'Providers', 'wd_page', p.WHITE, 'left')
    lead = p.label(MARGIN + 100, 128, 1000, 50, _P('lead'), 'wd_body', p.GREY, 'left', '<scroll>false</scroll>')
    check = (p.pill_button(9690, 1920 - MARGIN - 320, 44, 320, 72, 'Check all', [('', 'noop')], 'primary', extra='<visible>%s</visible>' % idle).replace('p_btn', 'wd_button') +
             p.pill_button(9691, 1920 - MARGIN - 320, 44, 320, 72, 'Stop checking', [('', 'noop')], 'glass', extra='<visible>%s</visible>' % running).replace('p_btn', 'wd_button'))
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + lead + check + arrow
    root = ET.fromstring('<window><defaultcontrol always="true">9611</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body_xml)
    navigate(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Providers page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def _named(n):
    return '!String.IsEmpty(Window().Property(prov.%d.name))' % n


def _empty(n):
    return 'String.IsEmpty(Window().Property(prov.%d.name))' % n


def navigate(root, slots=None, reach=3):
    """PC #119 T129 (tester, measured): Up, Down and the wheel (mapped to them) never moved between the rows: each row is a button in its own child group of a vertical grouplist, and Kodi's
    automatic navigation does not step between them. Each row now says where Up and Down go: the nearest row with a name within `reach` slots (a Sports heading takes a slot but is no row),
    Up from the first row goes to the tab buttons, the tabs go Down to the first row."""
    slots = slots or sp.PROV_SLOTS

    def add(button, element, text, condition=''):
        node = ET.SubElement(button, element)
        node.text = text
        if condition:
            node.set('condition', condition)

    def chain(button, element, candidates, fallback=None):
        """candidates: slot numbers in order of preference; the first with a name wins."""
        earlier = []
        for n in candidates:
            add(button, element, 'SetFocus(%d)' % (9610 + n), ' + '.join(earlier + [_named(n)]))
            earlier.append(_empty(n))
        if fallback:
            add(button, element, 'SetFocus(%d)' % fallback, ' + '.join(earlier) if earlier else '')

    for button in root.iter('control'):
        ident = int(button.get('id') or 0)
        if button.get('type') != 'button':
            continue
        if 9611 <= ident <= 9610 + slots:
            n = ident - 9610
            chain(button, 'onup', [m for m in range(n - 1, max(0, n - reach - 1), -1)], 9101)
            down = [m for m in range(n + 1, min(slots, n + reach) + 1)]
            if down:
                chain(button, 'ondown', down, ident)
            else:
                add(button, 'ondown', 'SetFocus(%d)' % ident)
        elif ident in (9101, 9102):
            chain(button, 'ondown', list(range(1, min(slots, reach + 1) + 1)))
    return root


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

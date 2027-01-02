"""Windows-only Providers page (IOSProviders.xml), drawn for a wide window. The film and TV tab is the approved board settings-22 (Sir, 2026-12-27): the numbers, who needs a
look (each name opens that provider), then the providers in three groups, the ones with trouble first. The Sports tab keeps the earlier look (board 1 of
migration/windows/mockups/status-pages-proposed.html).

The shared page is the phone's 972-wide column with 170-high rows. Here: the back arrow, the title and Check all on one line, the two tabs as chips, the four counts as tiles
across the page, and the providers as grouped rows 96 high. Same ids (9001 back, 9101/9102 tabs, 9611+ a provider, 9690 Check all, 9691 Stop checking), same window
properties as the shared page (providers_page.py fills them): tab, lead, n.total / n.working / n.attention / n.unchecked, foot, running, run.title / run.note / run.bar,
list.title, count, and for slot N prov.N.head / name / sub / initial / tint / status / tone / pos. The film and TV tab also: n.sources, n.off, sum.note, banner / banner.tone,
attn.lead / attn.1-5 / attn.more, offline, and for slot N prov.N.hint / dot / busy / src. Ids 9701-9705 are the names on the attention bar (9309 holds them).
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
import settings_page as sp

sys.path.insert(0, str(HERE))
import focusring

NAME = 'IOSProviders.xml'
MARGIN = 90
W = 1740
ROW = 96
TILE = 60
PAD = 28
CHIPS = 4
AMBER, AMBER_PLATE, AMBER_CHIP = 'FFFFCC66', 'FF2A1F0C', 'FF3A2A0E'
RUNNING = '!String.IsEmpty(Window().Property(running))'
IDLE = 'String.IsEmpty(Window().Property(running))'
ONLINE = 'String.IsEmpty(Window().Property(offline))'
OFFLINE = '!String.IsEmpty(Window().Property(offline))'
ATTN = '!String.IsEmpty(Window().Property(attn.lead))'
NO_ATTN = 'String.IsEmpty(Window().Property(attn.lead))'
KIND = lambda name: 'String.IsEqual(Window().Property(kind),%s)' % name
NUMBERED = '![%s | %s]' % (KIND('live'), KIND('attention'))      # these two pages have no numbers
CHECKS = NUMBERED                                               # and nothing to check
NO_CHECKS = '[%s | %s]' % (KIND('live'), KIND('attention'))


SLOTS = sp.PROV_SLOTS + 16     # providers_board.SLOTS: the Debrid / P2P section also lists the backup add-ons and their sites

def _P(key):
    return '$INFO[Window().Property(%s)]' % key


def _shape(pos_key, h=ROW):
    out = ''
    for pos, tex in (('only', 'row_only.png'), ('first', 'row_first.png'), ('last', 'row_last.png')):
        out += p.image(0, 0, W, h, p.MEDIA + tex, p.SURFACE, '<visible>String.IsEqual(Window().Property(%s),%s)</visible>' % (pos_key, pos), border=43)
    return out + p.image(0, 0, W, h, p.MEDIA + 'white.png', p.SURFACE, '<visible>String.IsEqual(Window().Property(%s),mid)</visible>' % pos_key)


def _group(height, inner, cond=''):
    return '<control type="group">%s<width>%d</width><height>%d</height>%s</control>' % ('<visible>%s</visible>' % cond if cond else '', W, height, inner)


def _tones(key, x, y, w):
    out = ''
    for tone, colour in sp.TONES:
        out += p.label(x, y, w, ROW, _P(key + '.status'), 'wd_caption', colour, 'right',
                       '<visible>String.IsEqual(Window().Property(%s.tone),%s) + String.IsEmpty(Window().Property(%s.busy))</visible><scroll>false</scroll>' % (key, tone, key))
    return out + p.label(x, y, w, ROW, _P(key + '.status'), 'wd_caption', p.ACCENT, 'right', '<visible>!String.IsEmpty(Window().Property(%s.busy))</visible><scroll>false</scroll>' % key)


def _row(n):
    key = 'prov.%d' % n
    tiled = 'String.IsEmpty(Window().Property(%s.dot))' % key        # the Sports tab draws the lettered tile, the film and TV tab the state's dot
    dotted = '!String.IsEmpty(Window().Property(%s.dot))' % key
    x, dx = PAD + TILE + 28, PAD + 18 + 26
    state_x = W - PAD - 36 - 330
    source_x = state_x - 220
    xml = ('<control type="group"><visible>!String.IsEmpty(Window().Property(%s.name))</visible><width>%d</width><height>%d</height>' % (key, W, ROW) + _shape(key + '.pos') +
           p.image(dx, 0, W - dx - 28, 2, p.MEDIA + 'white.png', p.SEP, '<visible>String.IsEqual(Window().Property(%s.pos),mid) | String.IsEqual(Window().Property(%s.pos),last)</visible>' % (key, key)) +
           '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>' % (9610 + n, W, ROW, sp.highlight(p, W, ROW)))
    xml += (p.surface(PAD, (ROW - TILE) // 2, TILE, TILE, 'tile100.png', _P(key + '.tint'), 28, '<visible>%s</visible>' % tiled) +
            p.label(PAD, (ROW - TILE) // 2, TILE, TILE, _P(key + '.initial'), 'wd_button', p.WHITE, 'center', '<shadowcolor>FF000000</shadowcolor><visible>%s + ![String.IsEqual(Window().Property(%s.tint),FFFFFFFF)]</visible>' % (tiled, key)) +
            p.label(PAD, (ROW - TILE) // 2, TILE, TILE, _P(key + '.initial'), 'wd_button', 'FF000000', 'center', '<visible>%s + String.IsEqual(Window().Property(%s.tint),FFFFFFFF)</visible>' % (tiled, key)) +   # PC build 90: white initials on a white tile
            p.surface(PAD, (ROW - 18) // 2, 18, 18, 'avatar.png', _P(key + '.dot'), 0, '<visible>%s</visible>' % dotted))
    for left, width, shown in ((x, W - x - 420, tiled), (dx, source_x - dx - 20, dotted)):      # a long name is cut at the end of its own space, never the words on the right
        xml += (p.label(left, 10, width, 46, _P(key + '.name'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll><visible>%s</visible>' % shown) +
                p.label(left, 52, width, 36, _P(key + '.sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll><visible>%s</visible>' % shown))
    xml += (p.label(source_x, 0, 200, ROW, _P(key + '.src'), 'wd_caption', p.GREY, 'right', '<scroll>false</scroll>') +
            _tones(key, state_x, 0, 330) +
            p.icon(W - PAD - 30, (ROW - 30) // 2, 30, 'chevron-right.png', p.DIM, '<visible>String.IsEmpty(Window().Property(%s.switch))</visible>' % key) +
            ''.join(p.image(W - PAD - 100, (ROW - 45) // 2, 100, 45, p.MEDIA + 'toggle_%s.png' % on, p.WHITE, '<visible>String.IsEqual(Window().Property(%s.switch),%s)</visible>' % (key, on))
                    for on in ('on', 'off')) +
            focusring.image(0, 0, W, ROW, 24, 9610 + n) + '</control>')
    return xml


def _stat(i, key, colour, caption):
    cw = (W - 2 * PAD - 3 * 16) // 4
    x = PAD + i * (cw + 16)
    return (p.surface(x, 20, cw, 110, 'round_s.png', p.SURFACE2, 26) + p.label(x + 24, 20, cw - 48, 70, _P(key), 'wd_page', colour, 'left', '<aligny>center</aligny>') +
            p.label(x + 24, 82, cw - 48, 40, caption, 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))


def _summary():
    """52 providers, sources known | working, need a look, not checked, off. Each number is centred over its own words (the dot included)."""
    out = p.surface(0, 0, W, 160, 'group.png', p.SURFACE, 72)
    for x, width, key, caption in ((40, 220, 'n.total', 'providers'), (300, 300, 'n.sources', 'sources known')):
        out += (p.label(x, 18, width, 76, _P(key), 'wd_page', p.WHITE, 'center', '<scroll>false</scroll>') +
                p.label(x, 96, width, 40, caption, 'wd_caption', p.GREY, 'center', '<scroll>false</scroll>'))
    out += p.image(630, 28, 2, 104, p.MEDIA + 'white.png', p.SEP)
    for i, (key, colour, caption) in enumerate((('n.working', 'FF30D158', 'Working'), ('n.attention', 'FFFF9F0A', 'Need a look'),
                                               ('n.unchecked', 'FF8E8E93', 'Not checked'), ('n.off', 'FF8E8E93', 'Off'))):
        x = W - 24 - 4 * 260 + i * 260
        # a grouplist centres the dot and the word together, however long the word is in the language in use
        out += (p.label(x, 18, 260, 76, _P(key), 'wd_page', p.WHITE, 'center', '<scroll>false</scroll>') +
                '<control type="grouplist"><left>%d</left><top>96</top><width>260</width><height>40</height><orientation>horizontal</orientation><align>center</align>'
                '<itemgap>8</itemgap><usecontrolcoords>true</usecontrolcoords>%s<control type="label"><width max="236">auto</width><height>40</height><font>wd_caption</font>'
                '<textcolor>%s</textcolor><aligny>center</aligny><scroll>false</scroll><label>%s</label></control></control>'
                % (x, p.image(0, 12, 16, 16, p.MEDIA + 'avatar.png', colour), p.GREY, caption))
    return out


def _attention():
    """The amber bar: one button for each provider that needs a look. The bar's own Up and Down are the buttons' (a horizontal list gives its children these)."""
    def words(key):
        return ('<control type="label"><width>auto</width><height>64</height><font>wd_caption</font><textcolor>%s</textcolor><aligny>center</aligny>'
                '<label>%s</label><visible>!String.IsEmpty(Window().Property(%s))</visible></control>' % (AMBER, _P(key), key))
    chips = ''.join(
        '<control type="button" id="%d"><width min="120" max="330">auto</width><height>64</height><font>wd_caption</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
        '<align>center</align><aligny>center</aligny><textoffsetx>24</textoffsetx><label>%s</label><scroll>false</scroll>'
        '<texturefocus border="32">%sfocus_32.png</texturefocus><texturenofocus border="26" colordiffuse="%s">%sround_s.png</texturenofocus>'
        '<visible>!String.IsEmpty(Window().Property(attn.%d))</visible></control>' % (9700 + n, AMBER, AMBER, _P('attn.%d' % n), p.MEDIA, AMBER_CHIP, p.MEDIA, n)
        for n in range(1, CHIPS + 1))
    more = ('<control type="button" id="9705"><width min="120" max="260">auto</width><height>64</height><font>wd_caption</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
            '<align>center</align><aligny>center</aligny><textoffsetx>24</textoffsetx><label>%s</label><scroll>false</scroll>'
            '<texturefocus border="32">%sfocus_32.png</texturefocus><texturenofocus />'
            '<visible>!String.IsEmpty(Window().Property(attn.more))</visible></control>' % (AMBER, AMBER, _P('attn.more'), p.MEDIA))
    return (p.image(0, 0, W, 88, p.MEDIA + 'round_s.png', AMBER_PLATE, border=26) +
            '<control type="grouplist" id="9309"><left>%d</left><top>12</top><width>%d</width><height>64</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
            '<usecontrolcoords>true</usecontrolcoords>%s%s%s</control>' % (PAD, W - 2 * PAD, words('attn.lead'), chips, more))


def top_bar(title_key, extra=''):
    """The back arrow, the title and Check all / Stop checking on one line: the overview and the section pages share it."""
    arrow = p.nav_button(9001, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], extra)
    title = p.label(MARGIN + 100, 40, 1000, 108, _P(title_key), 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>')
    cx, cy = 1920 - MARGIN - 320, 44
    check = (p.pill_button(9690, cx, cy, 320, 72, 'Check all', [('', 'noop')], 'primary', extra='<visible>%s + %s + %s</visible>' % (IDLE, ONLINE, CHECKS)).replace('p_btn', 'wd_button') +
             p.image(cx, cy, 320, 72, p.MEDIA + 'round_s.png', 'FF3A3A3C', '<visible>%s + %s + %s</visible>' % (IDLE, OFFLINE, CHECKS), border=26) +      # no internet: greyed, no ring
             p.label(cx, cy, 320, 72, 'Check all', 'wd_button', 'FF8E8E93', 'center', '<visible>%s + %s + %s</visible>' % (IDLE, OFFLINE, CHECKS)) +
             p.pill_button(9691, cx, cy, 320, 72, 'Stop checking', [('', 'noop')], 'glass', extra='<visible>%s</visible>' % RUNNING).replace('p_btn', 'wd_button') +
             focusring.image(cx, cy, 320, 72, 36, 9690, True) + focusring.image(cx, cy, 320, 72, 36, 9691, True))
    return title + check + arrow


def wrapped(x, width, height, text, colour, extra=''):
    return p.label(x, 6, width, height, text, 'wd_caption', colour, 'left', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def progress_card():
    return (p.surface(0, 0, W, 160, 'group.png', p.SURFACE, 72) +
            p.label(PAD, 16, W - 2 * PAD, 50, _P('run.title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>') +
            p.image(PAD, 78, W - 2 * PAD, 8, p.MEDIA + 'white.png', 'FF3A3A3C') +
            ''.join(p.image(PAD, 78, max(16, (W - 2 * PAD) * k // 10), 8, p.MEDIA + 'white.png', p.ACCENT, '<visible>String.IsEqual(Window().Property(run.bar),%d)</visible>' % k) for k in range(1, 11)) +
            p.label(PAD, 98, W - 2 * PAD, 50, _P('run.note'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))


def page():
    """One section's providers (or everything that needs a look): board settings-23, screen 2."""
    totals = (_group(170, _summary(), NUMBERED) + _group(56, wrapped(PAD, W - 2 * PAD, 50, _P('sum.note'), p.GREY), NUMBERED))
    lead = _group(60, wrapped(PAD, W - 2 * PAD, 50, _P('lead'), p.GREY), '!String.IsEmpty(Window().Property(lead))')
    banner = _group(64, wrapped(PAD, W - 2 * PAD, 56, _P('banner'), p.GREY), '!String.IsEmpty(Window().Property(banner))')

    def heading(n):
        return _group(64, p.label(PAD, 0, W // 2, 56, _P('prov.%d.head' % n), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>') +
                      p.label(W // 2, 0, W // 2 - PAD, 56, _P('prov.%d.hint' % n), 'wd_caption', p.DIM, 'right', '<aligny>bottom</aligny>'),
                      '!String.IsEmpty(Window().Property(prov.%d.head))' % n)
    body = (lead + totals + _group(180, progress_card(), RUNNING) + banner + ''.join(heading(n) + _row(n) for n in range(1, SLOTS + 1)) + _group(120, ''))
    shell = ('<control type="grouplist" id="9300"><left>%d</left><top>160</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords>%s</control>' % (MARGIN, W, body))
    body_xml = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + top_bar('title')
    root = ET.fromstring('<window><defaultcontrol always="true">9611</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % body_xml)
    navigate(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Providers page, desktop -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def _named(n):
    return '!String.IsEmpty(Window().Property(prov.%d.name))' % n


def _empty(n):
    return 'String.IsEmpty(Window().Property(prov.%d.name))' % n


def navigate(root, slots=None, reach=3):
    """Every row says where Up and Down go (Kodi does not step between buttons in their own groups): the nearest row with a name within `reach` slots (a heading takes a
    slot but is no row). Up from the first row goes to Check all, or to Back on a page with no check; Back goes Down to Check all or the first row."""
    slots = slots or SLOTS

    def add(button, element, text, condition=''):
        node = ET.SubElement(button, element)
        node.text = text
        if condition:
            node.set('condition', condition)

    def both(*conditions):
        return ' + '.join(c for c in conditions if c)

    def places(button, element, choices):
        """choices: (id, condition) where no two conditions are true at once, so exactly one move is made."""
        for ident, condition in choices:
            add(button, element, str(ident), condition)      # a bare id: the keyboard check reads only these

    def chain(candidates, guard=()):
        """The rows that may be next, in order of preference: the first with a name wins."""
        out, earlier = [], list(guard)
        for n in candidates:
            out.append((9610 + n, both(*(earlier + [_named(n)]))))
            earlier.append(_empty(n))
        return out, earlier

    first = list(range(1, min(slots, reach + 1) + 1))
    check = [(9691, RUNNING), (9690, both(IDLE, ONLINE, CHECKS))]        # the button at the top right, whichever it is now
    for button in root.iter('control'):
        ident = int(button.get('id') or 0)
        if button.get('type') != 'button':
            continue
        if 9611 <= ident <= 9610 + slots:
            n = ident - 9610
            ups, earlier = chain([m for m in range(n - 1, max(0, n - reach - 1), -1)])
            places(button, 'onup', ups + [(9691, both(*(earlier + [RUNNING]))), (9690, both(*(earlier + [IDLE, ONLINE, CHECKS]))),
                                          (9001, both(*(earlier + [IDLE, OFFLINE, CHECKS]))), (9001, both(*(earlier + [IDLE, NO_CHECKS])))])
            down = [m for m in range(n + 1, min(slots, n + reach) + 1)]
            if down:
                downs, earlier = chain(down)
                places(button, 'ondown', downs + [(ident, both(*earlier))])
            else:
                add(button, 'ondown', str(ident))
        elif ident in (9690, 9691):
            add(button, 'onup', '9001')
            add(button, 'onleft', '9001')
            places(button, 'ondown', chain(first)[0])
        elif ident == 9001:
            places(button, 'ondown', check + chain(first, (IDLE, OFFLINE, CHECKS))[0] + chain(first, (IDLE, NO_CHECKS))[0])
            places(button, 'onright', check)
    return root


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

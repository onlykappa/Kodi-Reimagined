"""Windows-only desktop transfer / movie sheet (1080i/IOSLibraryItem.xml) for the 1920x1080 canvas.

Owner-approved mockup of 2026-12-13 (docs/design/windows-library-transfers-mockups.html, Boards B and E): a centred panel over the dimmed page. The poster and the
WHOLE title (two lines, never "…"), the quality line, the three-step line (bars and words), then what is happening: four plain tiles (Right now, Average, Done,
Started) while it works, or the file's facts when it is ready, a hint line when there is no speed yet, the needs-you card on a problem, and the actions in one row
at the bottom (white main action, dark ones beside it). The page script (library_status.py) fills it unchanged: same ids and properties. The speed graph is not
drawn (the mockup has none); its "peak" label is kept off screen because the script moves it. Nothing in the shared sources is edited.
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
import status_ui as u
import library_page as lp
sys.path.insert(0, str(HERE))
import onepage
import scrollbars

W, H = 1920, 1080
PX, PW = 410, 1100                 # the panel
PY, PH = 40, 1000
PAD = 40
INNER = PW - 2 * PAD               # 1020
X0 = PX + PAD
FACT_H = 72
LIST, BAR = 9320, 9321             # the sheet's column and its drag bar


def tile(x, w, label, value):
    return (p.image(x, 0, w, 120, p.MEDIA + 'row_only.png', u.SURF2, border=43) + u.text(p, x + 20, 12, w - 40, 34, label, 'wd_caption', p.GREY) +
            u.text(p, x + 20, 52, w - 40, 56, value, 'wd_heading', p.WHITE))


def column():
    P = u.P
    out = ''
    gap = 14
    tw = (INNER - 3 * gap) // 4
    tiles = ''
    num = '$INFO[Window().Property(card.num)] $INFO[Window().Property(card.unit)]'
    for i, (label, value) in enumerate((('Right now', num), ('Average', P('card.avg')), ('Done', P('card.done')), ('Started', P('card.started')))):
        tiles += tile(X0 + i * (tw + gap), tw, label, value)
    tiles += u.text(p, X0, 130, INNER, 36, P('card.left'), 'wd_body', p.GREY, 'right')
    hint = u.text(p, X0, 130, INNER - 400, 36, P('card.wait'), 'wd_body', 'FF4FA8FF').replace('<scroll>false</scroll>', '<scroll>false</scroll><visible>%s</visible>' % u.neg(u.has('card.graph')), 1)
    item = lambda h, inner, cond: '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, h, cond, inner)
    out += item(190, tiles + hint, u.has('card') + ' + ' + u.neg(u.has('peer')))
    # Owner approved 2026-12-19 (40 Design/windows-p2p-board/p2p-downloads.png, the sheet): a download from peers has eight tiles in two rows and the VPN hint
    peer = ''
    for n in range(8):
        peer += tile(X0 + (n % 4) * (tw + gap), tw, P('peer%d.label' % n), P('peer%d.value' % n)).replace('<top>0</top>', '<top>%d</top>' % (n // 4 * (120 + gap)), 1).replace(
            '<top>12</top>', '<top>%d</top>' % (12 + n // 4 * (120 + gap)), 1).replace('<top>52</top>', '<top>%d</top>' % (52 + n // 4 * (120 + gap)), 1)
    hy = 2 * 120 + gap + 16
    # a dark amber card with light amber words, drawn only while the download is not running well (peer_view.hint_for)
    hint = p.image(X0, 0, INNER, 64, p.MEDIA + 'row_only.png', 'FF3A2A0A', border=43) + u.text(p, X0 + 24, 0, INNER - 48, 64, P('peer.hint'), 'wd_caption', 'FFFFD28A')
    peer += '<control type="group"><top>%d</top><width>%d</width><height>64</height><visible>%s</visible>%s</control>' % (hy, W, u.has('peer.hint'), hint)
    out += item(hy + 64 + 24, peer, u.has('peer'))
    for rows in (4, 5):
        facts = p.image(X0, 0, INNER, rows * FACT_H, p.MEDIA + 'row_only.png', u.SURF2, border=43)
        for n in range(rows):
            key, y = 'fact%d.' % n, n * FACT_H
            if n:
                facts += p.image(X0 + 28, y, INNER - 56, 2, p.MEDIA + 'white.png', '1FEBEBF5', '<visible>%s</visible>' % u.has(key + 'label'))
            facts += u.text(p, X0 + 28, y, 380, FACT_H, P(key + 'label'), 'wd_body', p.GREY) + u.text(p, X0 + 440, y, INNER - 468, FACT_H, P(key + 'value'), 'wd_body', P(key + 'tint'), 'right')
        cond = u.neg(u.has('card')) + ' + ' + (u.has('fact4.label') if rows == 5 else u.neg(u.has('fact4.label')))
        out += item(rows * FACT_H + 24, facts, cond)
    out += item(110, p.textbox(X0, 0, INNER, 100, P('sentence'), 'wd_body', p.GREY), u.has('sentence'))
    need = p.image(X0, 0, INNER, 200, p.MEDIA + 'row_only.png', u.SURF2, border=43) + u.glyph(p, X0 + 28, 30, 44, 'triangle-exclamation.png', 'FFFF9F0A')
    need += u.text(p, X0 + 100, 22, INNER - 460, 44, P('need.title'), 'wd_button', p.WHITE)
    need += p.textbox(X0 + 100, 70, INNER - 460, 110, P('need.text'), 'wd_caption', p.GREY)
    need += p.pill_button(9004, X0 + INNER - 330, 52, 300, 96, P('need.button'), [('', 'noop')], 'primary', extra=u.NOS + '<ondown>9201</ondown>')
    out += item(224, need, u.has('need.title'))
    return out


def button(ident, label, fill, text, focus):
    return ('<control type="button" id="%d"><width min="220" max="420">auto</width><height>96</height><label>%s</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><textoffsetx>44</textoffsetx><aligny>center</aligny><scroll>false</scroll>'
            '<texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus><texturefocus border="48" colordiffuse="%s">%spill_96.png</texturefocus>'
            '<visible>%s</visible></control>') % (ident, label, text, text, fill, p.MEDIA, focus, p.MEDIA, u.has('action%d.label' % (ident - 9200)))


def xml():
    P = u.P
    top = PY
    body = u.tap(p, 9099, 0, 0, W, H).replace('<texturefocus colordiffuse="14FFFFFF">', '<texturefocus colordiffuse="00FFFFFF">', 1)
    body += p.image(0, 0, W, H, p.MEDIA + 'white.png', 'F20B0B0C')
    body += p.image(PX, PY, PW, PH, p.MEDIA + 'r27.png', p.SURFACE, border=27)
    head = p.image(X0, top + PAD, 150, 225, p.MEDIA + 'white.png', u.SURF2, diffuse=p.MEDIA + 'poster27.png')
    head += u.glyph(p, X0 + 75, top + PAD + 112, 56, 'film.png', p.GREY, '<visible>%s</visible>' % u.neg(u.has('poster')))   # no poster found: a film glyph on the dark card, not a blank one
    head += p.image(X0, top + PAD, 150, 225, P('poster'), p.WHITE, '', '>scale', p.MEDIA + 'poster27.png', background=True)
    tx = X0 + 150 + 30
    head += p.textbox(tx, top + PAD, PX + PW - PAD - 130 - tx, 120, P('title'), 'wd_page', p.WHITE)
    head += u.text(p, tx, top + PAD + 130, PX + PW - PAD - tx, 44, P('quality'), 'wd_body', p.GREY)
    cw = (INNER - 2 * 20) // 3
    sy = top + PAD + 255
    for i in range(3):
        key = 'step%d.' % i
        x = X0 + i * (cw + 20)
        head += u.id_bar(p, lp.STEP_BARS + i, x, sy, cw, 8, P(key + 'tint'), texture='pill11.png', border=4)
        head += p.label(x, sy + 16, cw, 70, P(key + 'label'), 'wd_caption', p.GREY, 'left',
                        '<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')
    cy = sy + 110
    by = top + PH - PAD - 96
    # One page inside the sheet (Sir, 2026-12-26): the poster, the title and the steps move with the rest; the close button and the actions stay.
    # The unseen stop (onepage) comes first, so the needs-you button is the last one that takes focus and Kodi scrolls to the end for it, not to the top.
    lt = top + 20
    head = ('<control type="group"><width>%d</width><height>%d</height><control type="group"><top>%d</top>%s</control>%s</control>') % (
        W, cy - lt, -lt, head, onepage.STOP_XML % (onepage.STOP, 9200, 9200))
    body += ('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
             '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><scrolltime tween="cubic" easing="out">220</scrolltime><pagecontrol>%d</pagecontrol>%s</control>') % (
        LIST, lt, W, by - lt - 20, BAR, head + column())
    body += scrollbars.bar(BAR, PX + PW - 30, lt + 130, '<height>%d</height>' % (by - lt - 150), [], 9200)
    body += p.close_button(9200, PX + PW - PAD - 100, top + PAD - 6)
    body += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>96</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords>%s%s%s</control>') % (
        X0, by, INNER,
        button(9201, P('action1.label'), 'FFFFFFFF', 'FF000000', 'FFD1D1D6'),
        button(9202, '[COLOR %s]%s[/COLOR]' % (P('action2.colour'), P('action2.label')), 'FF3A3A3C', p.WHITE, 'FF48484A'),
        button(9203, '[COLOR %s]%s[/COLOR]' % (P('action3.colour'), P('action3.label')), 'FF3A3A3C', p.WHITE, 'FF48484A'))
    body += ('<control type="label" id="%d"><left>-400</left><top>-100</top><width>300</width><height>40</height><font>wd_caption</font><textcolor>00FFFFFF</textcolor>'
             '<label></label></control>') % lp.PEAK
    text = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Library transfer / movie sheet, Windows desktop (mockup of 2026-12-13, Boards B and E) -->\n'
            '<window><defaultcontrol always="true">9200</defaultcontrol><controls>%s</controls></window>' % body)
    root = ET.fromstring(text.split('?>', 1)[1])
    onepage.links(root, next(c for c in root.iter('control') if c.get('id') == str(LIST)), onepage.STOP, '9200')
    close = next(c for c in root.iter('control') if c.get('id') == '9200')
    close.find('ondown').set('condition', u.has('need.title'))       # the needs-you button when there is one, else the actions
    ET.SubElement(close, 'ondown').text = '9201'
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Library transfer / movie sheet, Windows desktop (mockup of 2026-12-13, Boards B and E) -->\n' + ET.tostring(root, encoding='unicode')


def install(skin):
    (Path(skin) / '1080i' / lp.ITEM).write_text(xml(), encoding='utf-8')
    return [lp.ITEM]

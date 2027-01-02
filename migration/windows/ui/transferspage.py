"""Windows-only Transfers page (IOSTransfers.xml), the approved board docs/design/transfers-page-mockups.html (screen 1 and 2, Windows), at desktop size.

Same ids (transfers_page.py: 9001 back, 9003 / 9004 the Running / History tabs, 9711 the top card's bar, 9712 Pause, 9713 Cancel, 9721-9726 a running row, 9731-9736 its bar, 9741-9745 Start now,
9751-9758 a History row's Play / Retry) and window properties as the phone page, so transfers.py fills both. A row's words and colours are the same for every destination (This PC grey,
Google Drive green, Premiumize cloud pink, conversions purple); Pause shows only for a job that can really pause.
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
import transfers_page as tp

NAME = 'IOSTransfers.xml'
MARGIN = 90
W = 1740
CARD_H = 380
ROW = 100
HEAD = 64
PAD = 28
RED = 'FFFF6961'
P = u.P


def _focus():
    return '<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus />' % p.MEDIA


def _stops():
    """Everything below the tabs that can be pressed, from top to bottom: (id, when it is there)."""
    job = tp._all(tp.RUN, u.has('title'))
    out = [(tp.PAUSE, tp._all(job, u.has('can.pause'))), (tp.CANCEL, tp._all(job, u.has('can.cancel')))]
    out += [(tp.OTHER + n, tp._all(tp.RUN, u.has('other.%d.title' % n))) for n in range(1, tp.OTHERS + 1)]
    out += [(tp.START + n, tp._all(tp.RUN, u.has('next.%d.title' % n), u.has('next.%d.start' % n))) for n in range(1, tp.NEXT + 1)]
    return out + [(tp.HACT + n, tp._all(tp.HIST, u.has('hist.%d.title' % n), u.has('hist.%d.act' % n))) for n in range(1, tp.HISTS + 1)]


def _arrow(way, steps, last):
    """One arrow key: the first step that is on the page now, else last. The list links none of its buttons by itself (they lie in groups), and Kodi gives a hidden one no focus."""
    return ''.join('<on%s condition="%s">%d</on%s>' % (way, shown, ident, way) for ident, shown in steps) + '<on%s>%d</on%s>' % (way, last, way)


def _arrows(ident):
    """The four arrows of a button below the tabs: Pause and Cancel stand beside each other, all the others under each other."""
    stops = _stops()
    at = [i for i, _ in stops].index(ident)
    before, after = stops[:at], stops[at + 1:]
    pause, cancel = stops[:2]
    left, right = [], []
    if ident == tp.PAUSE:
        after, right = after[1:], [cancel]
    elif ident == tp.CANCEL:
        before, left = [], [pause]
    up = before[2:][::-1] + before[:2]      # the nearest above; from the first row Pause before Cancel
    return (_arrow('up', up, tp.TAB_HIST if ident > tp.HACT else tp.TAB_RUN) + _arrow('down', after, ident) + _arrow('left', left, tp.BACK) + _arrow('right', right, ident))


def _button(ident, x, y, w, h, extra='', focus=True):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
            % (ident, x, y, w, h, _focus() if focus else '<texturefocus /><texturenofocus />', extra + _arrows(ident)))


def _word_button(ident, x, y, w, h):
    """A button that is only a word. Its marker is a pill of its own height: the rows' picture has edges of 44, Kodi draws it 88 tall at least, so on 72 it stuck out below the word."""
    return p.image(x + 10, y, w - 20, h, p.MEDIA + 'pill_72.png', '1FFFFFFF', '<visible>Control.HasFocus(%d)</visible>' % ident, border=h // 2) + _button(ident, x, y, w, h, focus=False)


def _group(height, body, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (W, height, cond, body)


def _header(title, cond):
    return _group(HEAD, p.label(PAD, 0, W - 2 * PAD, HEAD, title, 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>'), cond)


def _capsule(ident, x, y, w, h, label, colour, cond, slide=0, slide_cond=''):
    move = ('<animation type="conditional" condition="%s" effect="slide" start="0,0" end="-%d,0" time="0">Conditional</animation>' % (slide_cond, slide)) if slide else ''
    body = (p.image(x, y, w, h, p.MEDIA + 'pill_%d.png' % h, u.SURF2, '', border=h // 2) + p.label(x, y, w, h, label, 'wd_caption', colour, 'center', '<scroll>false</scroll>') +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
            '<texturefocus border="%d" colordiffuse="33FFFFFF">%spill_%d.png</texturefocus><texturenofocus />%s</control>' % (ident, x, y, w, h, h // 2, p.MEDIA, h, _arrows(ident)))
    return '<control type="group"><visible>%s</visible>%s%s</control>' % (cond, move, body)


def top_card():
    c = p.image(0, 0, W, CARD_H, p.MEDIA + 'row_only.png', p.SURFACE, border=43)
    c += (p.surface(PAD, PAD, 112, 112, 'r27.png', 'FF2C2C2E', 27, '<visible>%s</visible>' % u.neg(u.has('poster'))) +
          p.icon(PAD + 26, PAD + 26, 60, p.ICONS + 'film.png', p.GREY, '<visible>%s</visible>' % u.neg(u.has('poster'))) +
          p.image(PAD + 19, PAD, 75, 112, P('poster'), p.WHITE, '<visible>%s</visible>' % u.has('poster'), '>keep'))
    c += p.label(172, 20, 700, 52, P('title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    c += p.label(880, 20, 220, 52, P('size.chip'), 'wd_caption', p.ACCENT, 'right', '<scroll>false</scroll>')
    c += p.label(172, 72, 930, 40, P('dest.line'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    c += p.label(172, 106, 930, 36, P('step'), 'wd_caption', p.DIM, 'left', '<scroll>false</scroll>')
    c += ('<control type="grouplist"><left>%d</left><top>150</top><width>1070</width><height>96</height><orientation>horizontal</orientation><itemgap>16</itemgap>'
          '<usecontrolcoords>true</usecontrolcoords>' % PAD +
          '<control type="label"><width>auto</width><scroll>false</scroll><height>96</height><font>wd_page</font><textcolor>%s</textcolor><label>%s</label></control>' % (p.WHITE, P('number')) +
          '<control type="label"><width>auto</width><scroll>false</scroll><height>76</height><top>34</top><font>wd_button</font><textcolor>%s</textcolor><aligny>bottom</aligny><label>%s</label></control>' % (p.GREY, P('units')) +
          '</control>')
    x = PAD
    for value, title, cw in (('pct.text', 'done', 170), ('done.text', 'downloaded', 420), ('left.text', 'left', 240), ('peak', 'peak', 240)):
        c += p.label(x, 252, cw, 40, '[B]%s[/B]' % P(value), 'wd_caption', p.WHITE, 'left', '<scroll>false</scroll>')
        c += p.label(x, 290, cw, 32, title.upper(), 'wd_caption', p.DIM, 'left', '<scroll>false</scroll>')
        x += cw
    c += u.id_bar(p, tp.BAR, PAD, 338, 1070, 12, P('tint'), texture='pill11.png', border=6)
    gx, gy, gw, gh = 1150, 26, 480, 210
    has_graph = u.has('graph')
    c += p.image(gx, gy, gw, gh, P('graph'), p.WHITE, '<visible>%s</visible>' % has_graph, '>stretch')
    axis = ''.join(p.label(gx + gw + 26, gy + round(gh * g) - 18, 80, 36, P('axis%d' % i), 'wd_caption', p.DIM, 'left', '<scroll>false</scroll>') for i, g in enumerate((.25, .5, .75)))
    axis += p.label(gx, gy + gh + 4, 260, 32, P('from'), 'wd_caption', p.DIM, 'left', '<scroll>false</scroll>') + p.label(gx + gw - 200, gy + gh + 4, 200, 32, 'now', 'wd_caption', p.DIM, 'right', '<scroll>false</scroll>')
    c += '<control type="group"><visible>%s</visible>%s</control>' % (has_graph, axis)
    c += p.label(gx, gy, gw, gh, P('wait'), 'wd_caption', p.GREY, 'center', '<scroll>false</scroll><wrapmultiline>true</wrapmultiline><visible>%s</visible>' % u.neg(has_graph))
    pause_on, cancel_on = u.has('can.pause'), u.has('can.cancel')
    bw = 250
    c += _capsule(tp.PAUSE, gx, 290, bw, 56, P('pause.label'), p.WHITE, pause_on)
    c += _capsule(tp.CANCEL, gx + bw + 30, 290, bw, 56, 'Cancel', RED, cancel_on, bw + 30, u.neg(pause_on))
    return _group(CARD_H, c, tp._all(tp.RUN, u.has('title')))


def empty_card():
    body = (p.image(0, 0, W, 240, p.MEDIA + 'row_only.png', p.SURFACE, border=43) +
            p.label(PAD, 50, W - 2 * PAD, 60, P('empty.title'), 'wd_button', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(PAD, 118, W - 2 * PAD, 80, P('empty.text'), 'wd_caption', p.GREY, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>'))
    return _group(260, body, tp._all(tp.RUN, u.neg(u.has('title'))))


def running_row(n):
    k = 'other.%d.' % n
    b = u.row_back(p, k, W, ROW, x=0) + p.surface(PAD, 22, 56, 56, 'r21.png', P(k + 'tint'), 21)
    b += p.label(108, 8, 800, 46, P(k + 'title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    b += p.label(108, 54, 800, 36, P(k + 'sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    b += u.id_bar(p, tp.OTHER_BAR + n, 940, 44, 520, 12, P(k + 'tint'), texture='pill11.png', border=6)
    b += p.label(1480, 0, 110, ROW, '[B]%s[/B]' % P(k + 'pct'), 'wd_caption', p.WHITE, 'right', '<scroll>false</scroll>')
    b += p.label(1596, 0, 120, ROW, P(k + 'rate'), 'wd_caption', p.GREY, 'right', '<scroll>false</scroll>')
    b += _button(tp.OTHER + n, 0, 0, W, ROW)
    return _group(ROW, b, tp._all(tp.RUN, u.has(k + 'title')))


def queued_row(n):
    k = 'next.%d.' % n
    b = u.row_back(p, k, W, 90, x=0)
    b += p.label(PAD, 6, 1100, 44, P(k + 'title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    b += p.label(PAD, 48, 1100, 36, P(k + 'line'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    b += '<control type="group"><visible>%s</visible>%s</control>' % (u.has(k + 'start'), _word_button(tp.START + n, W - PAD - 220, 10, 220, 70) +
                                                                  p.label(W - PAD - 220, 10, 220, 70, 'Start now', 'wd_caption', p.ACCENT, 'center', '<scroll>false</scroll>'))
    return _group(90, b, tp._all(tp.RUN, u.has(k + 'title')))


def history_row(n):
    k = 'hist.%d.' % n
    head = _group(HEAD, p.label(PAD, 0, 800, HEAD, P(k + 'head'), 'wd_caption', p.GREY, 'left', '<aligny>bottom</aligny>'), tp._all(tp.HIST, u.has(k + 'head')))
    b = u.row_back(p, k, W, ROW, x=0) + p.surface(PAD, 22, 56, 56, 'r21.png', P(k + 'tint'), 21)
    b += p.label(108, 8, 1000, 46, P(k + 'title'), 'wd_button', p.WHITE, 'left', '<scroll>false</scroll>')
    b += p.label(108, 54, 1000, 36, P(k + 'sub'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    ok = 'String.IsEqual(Window().Property(%stone),ok)' % k
    for cond, colour in ((ok, p.GREEN), ('!' + ok, RED)):
        b += '<control type="group"><visible>%s</visible>%s</control>' % (cond, p.label(1120, 0, 330, ROW, '[B]%s[/B]' % P(k + 'status'), 'wd_caption', colour, 'right', '<scroll>false</scroll>'))
    b += '<control type="group"><visible>%s</visible>%s</control>' % (u.has(k + 'act'), _word_button(tp.HACT + n, W - PAD - 220, 14, 220, 72) +
                                                                  p.label(W - PAD - 220, 14, 220, 72, P(k + 'act'), 'wd_caption', p.ACCENT, 'center', '<scroll>false</scroll>'))
    return head + _group(ROW, b, tp._all(tp.HIST, u.has(k + 'title')))


def tabs():
    x0, y, tw, th = 1920 - MARGIN - 2 * 210 - 12, 44, 210, 56
    out = ''
    for i, (name, on) in enumerate((('Running', tp.RUN), ('History', tp.HIST))):
        x = x0 + i * (tw + 12)
        out += p.image(x, y, tw, th, p.MEDIA + 'pill_56.png', p.WHITE, '<visible>%s</visible>' % on, border=28)
        out += p.image(x, y, tw, th, p.MEDIA + 'pill_56.png', u.SURF2, '<visible>%s</visible>' % u.neg(on), border=28)
        out += p.label(x, y, tw, th, name, 'wd_caption', 'FF000000', 'center', '<scroll>false</scroll><visible>%s</visible>' % on)
        out += p.label(x, y, tw, th, name, 'wd_caption', p.WHITE, 'center', '<scroll>false</scroll><visible>%s</visible>' % u.neg(on))
    nav = {tp.TAB_RUN: _arrow('left', [], tp.BACK) + _arrow('right', [], tp.TAB_HIST) + _arrow('down', _stops(), tp.TAB_RUN),
           tp.TAB_HIST: _arrow('left', [], tp.TAB_RUN) + _arrow('down', _stops(), tp.TAB_HIST)}
    for i, ident in enumerate((tp.TAB_RUN, tp.TAB_HIST)):
        out += ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label>'
                '<texturefocus border="28" colordiffuse="33FFFFFF">%spill_56.png</texturefocus><texturenofocus />%s</control>' % (ident, x0 + i * (tw + 12), y, tw, th, p.MEDIA, nav[ident]))
    return out


def page():
    rows = top_card() + empty_card()
    rows += _header('ALSO RUNNING', tp._all(tp.RUN, u.has('other.1.title'))) + ''.join(running_row(n) for n in range(1, tp.OTHERS + 1))
    rows += _header('QUEUED', tp._all(tp.RUN, u.has('next.1.title'))) + ''.join(queued_row(n) for n in range(1, tp.NEXT + 1))
    rows += ''.join(history_row(n) for n in range(1, tp.HISTS + 1))
    rows += _group(260, p.image(0, 0, W, 200, p.MEDIA + 'row_only.png', p.SURFACE, border=43) +
                   p.label(PAD, 0, W - 2 * PAD, 200, P('hist.empty'), 'wd_button', p.GREY, 'center', '<scroll>false</scroll>'), tp._all(tp.HIST, u.has('hist.empty')))
    shell = ('<control type="grouplist" id="%d"><left>%d</left><top>190</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation><itemgap>0</itemgap>'
             '<usecontrolcoords>true</usecontrolcoords><onup>%d</onup>%s</control>' % (tp.LIST, MARGIN, W, tp.TAB_RUN, rows))
    arrow = p.nav_button(tp.BACK, MARGIN - 18, 40, 'chevron-left.png', [('', 'Close')], _arrow('right', [], tp.TAB_RUN) + _arrow('down', _stops(), tp.TAB_RUN))
    title = (p.label(MARGIN + 100, 36, 900, 80, 'Transfers', 'wd_page', p.WHITE, 'left', '<scroll>false</scroll>') +
             p.label(MARGIN + 100, 112, 1000, 44, P('headline'), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>'))
    body = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', p.BG) + shell + title + arrow + tabs()
    root = ET.fromstring('<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
                         '<controls>%s</controls></window>' % (tp.TAB_RUN, body))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS player controls: Transfers page, desktop (approved board docs/design/transfers-page-mockups.html) -->\n' + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return [NAME]

"""Windows-only desktop Library status (IOSLibraryStatus.xml) for the 1920x1080 canvas.

A desktop page, not the phone's cards at a larger size: a title bar with a "Check now" button, one full-width summary strip
(headline, the coloured bar, four count tiles), then ONE list of compact rows in the desktop fonts: WORKING NOW (and the
needs-you / live-check cards), then UP NEXT and KEPT AS IT IS. Control ids and window properties are the shared page's, so the
shared page script (library_status.py) fills it unchanged. It sizes the summary bar's coloured segments and counts text lines
from library_page constants (BAR_*, SLIM_TEXT_W); `patch_constants` rewrites those in the installed copy of library_page.py for
this wider bar and row (Windows copy only: the phone's source is never edited).
"""
from pathlib import Path
import re
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import library_page as lp
import focusring
import status_ui as u
from reimagined_wordsui import X

W, H = 1920, 1080
M = 72                                   # page margin
CARD_W = W - 2 * M                       # 1776
S0 = 54                                  # the page script places the bar at p_side (54) + BAR_X inside the summary group
BAR_X, BAR_Y, BAR_H, BAR_GAP = 40, 100, 16, 8
BAR_W = CARD_W - 2 * BAR_X
LEFT_X, LEFT_W = M, CARD_W                # one list, margin to margin (owner 2026-12-10: no side-by-side pages)
RIGHT_X, RIGHT_W = M, CARD_W
RIGHT_LIST = 9299                          # no longer a control; kept so older tests and notes still name it
LIST_TOP = 360
RING, SLIM_PAD, TITLE_LINE, STATUS_LINE = 60, 14, 36, 30
TEXT_X = 92
TEXT_W = LEFT_W - TEXT_X - 170           # beside the ring and the speed graph
TILE_Y, TILE_H = 134, 64


def patch_constants(lib_dir):
    """Rewrite the two layout constants the page script reads, in the installed Windows copy of library_page.py. Idempotent."""
    path = Path(lib_dir) / 'library_page.py'
    text = path.read_text(encoding='utf-8')
    text = re.sub(r'^BAR_X, BAR_W, BAR_Y, BAR_H, BAR_GAP = .*$', 'BAR_X, BAR_W, BAR_Y, BAR_H, BAR_GAP = %d, %d, %d, %d, %d     # Windows desktop (ui/status.py)'
                  % (BAR_X, BAR_W, BAR_Y, BAR_H, BAR_GAP), text, count=1, flags=re.M)
    text = re.sub(r'^SLIM_TEXT_W = .*$', 'SLIM_TEXT_W = %d             # Windows desktop (ui/status.py)' % TEXT_W, text, count=1, flags=re.M)
    path.write_text(text, encoding='utf-8')
    return path


P, has, neg = u.P, u.has, u.neg


def grp(width, height, inner, cond='true'):
    return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (width, height, cond, inner)


def tap(ident, x, y, w, h):
    return u.tap(p, ident, x, y, w, h)


def txt(x, y, w, h, value, font='wd_caption', color=None, align='left'):
    return p.label(x, y, w, h, value, font, color or p.WHITE, align, '<scroll>false</scroll>')


def section(title, cond, width, action=''):
    return grp(width, 70, txt(8, 14, width - 320, 44, title, 'wd_caption', p.GREY) + action, cond)


def link(ident, x, w, label):
    return u.link(p, ident, x, 8, w, 56, label, font='wd_caption')


def slim(k, ident, width):
    out = ''
    for tl in (1, 2):
        for sl in (1, 2):
            h = max(88, 2 * SLIM_PAD + tl * TITLE_LINE + sl * STATUS_LINE)
            if k == 'work.':       # a still conversion opens its own sheet (WORK + 100), as on the phone
                taps = ('<control type="group"><visible>String.IsEqual(Window().Property(work.state),running)</visible>%s</control>'
                        '<control type="group"><visible>!String.IsEqual(Window().Property(work.state),running)</visible>%s</control>') % (
                            tap(lp.WORK, 0, 0, width, h), tap(lp.WORK + 100, 0, 0, width, h))
            else:
                taps = tap(ident, 0, 0, width, h)
            ry = (h - RING) // 2
            b = u.row_back(p, k, width, h, 0) + taps
            b += p.image(20, ry, RING, RING, p.MEDIA + 'ring_20.png', u.TRACK) + p.image(20, ry, RING, RING, p.MEDIA + P(k + 'ring'), P(k + 'tint'))
            b += txt(20, ry, RING, RING, P(k + 'num'), 'wd_caption', p.WHITE, 'center')
            b += p.textbox(TEXT_X, SLIM_PAD, TEXT_W, tl * TITLE_LINE, P(k + 'title'), 'wd_button', p.WHITE)
            y = SLIM_PAD + tl * TITLE_LINE
            for colour, cond in ((p.GREY, neg(has(k + 'warn'))), (u.ORANGE, has(k + 'warn'))):
                b += ('<control type="group"><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (
                    y, TEXT_W + TEXT_X, sl * STATUS_LINE, cond, p.textbox(TEXT_X, 0, TEXT_W, sl * STATUS_LINE, P(k + 'status'), 'wd_caption', colour)))
            b += p.image(width - 20 - 130, (h - 44) // 2, 130, 44, P(k + 'graph'), p.WHITE, '<visible>%s</visible>' % has(k + 'graph'), '>stretch')
            cond = '%s + String.IsEqual(Window().Property(%stl),%d) + String.IsEqual(Window().Property(%ssl),%d)' % (has(k + 'title'), k, tl, k, sl)
            out += grp(width, h, b, cond)
    return out


def working():
    out = section(P('run.heading'), has('run.heading'), LEFT_W,
                  '<control type="group"><visible>%s + !Player.HasVideo</visible>%s</control>' % (has('run.resume'), link(lp.RESUME, LEFT_W - 250, 240, 'Resume now')))
    for k, ident in lp.RUN_SLOTS:
        out += slim(k, ident, LEFT_W)
    hidden = ''.join(u.id_bar(p, i, 0, 0, 10, 4, u.BLUE) for i in
                     [lp.WORK_BAR, lp.WORK_BAR + 1] + [lp.LANE_BARS + n for n in range(lp.LANES)] + [lp.DOWN_BARS + n for n in range(6)])
    return out + '<control type="group"><height>0</height><visible>false</visible>%s</control>' % hidden + grp(LEFT_W, 24, '', has('run.heading'))


def needs():
    b = u.card(p, 0, 0, LEFT_W, 200)
    b += p.image(24, 24, 64, 64, p.MEDIA + 'r27.png', '2EFF9F0A', border=20) + p.icon(24, 24, 64, 'triangle-exclamation.png', u.ORANGE)
    b += txt(108, 22, LEFT_W - 140, 44, P('need.title'), 'wd_button') + p.textbox(108, 68, LEFT_W - 140, 60, P('need.text'), 'wd_caption', p.GREY)
    b += p.pill_button(lp.NEED, 24, 130, LEFT_W - 48, 56, P('need.button'), [('', 'noop')], 'primary', extra=u.NOS)
    return grp(LEFT_W, 224, b, has('need.title'))


def check():
    b = u.card(p, 0, 0, LEFT_W, 120) + txt(24, 12, LEFT_W - 300, 44, P('check.title'), 'wd_button') + txt(LEFT_W - 276, 12, 252, 44, P('check.count'), 'wd_caption', p.GREY, 'right')
    b += u.id_bar(p, lp.CHECK_BAR, 24, 64, LEFT_W - 48, 10, u.BLUE, texture='pill16.png', border=5)
    b += grp(LEFT_W, 40, txt(24, 80, LEFT_W - 300, 32, P('check.line'), 'wd_caption', p.GREY), neg(has('check.wait')))
    b += grp(LEFT_W, 40, txt(24, 80, LEFT_W - 300, 32, P('check.wait'), 'wd_caption', 'FFFF9F0A'), has('check.wait'))
    b += txt(LEFT_W - 276, 80, 252, 32, P('check.left'), 'wd_caption', p.GREY, 'right')
    return grp(LEFT_W, 144, b, has('check.title'))


def pool(key, base, slots, width):
    out = ''
    for n in range(slots):
        k = '%s.%d.' % (key, n)
        h = 92 if key == 'next' else 80
        b = u.row_back(p, k, width, h, 0) + tap(base + n, 0, 0, width, h)
        if key == 'next':
            b += p.image(18, 13, 44, 66, p.MEDIA + 'white.png', u.SURF2, diffuse=p.MEDIA + 'poster21.png')
            b += p.image(18, 13, 44, 66, P(k + 'poster'), p.WHITE, '', '>scale', p.MEDIA + 'poster21.png', background=True)
            b += txt(80, 10, width - 80 - 110, 40, P(k + 'title'), 'wd_button') + txt(80, 50, width - 80 - 110, 32, P(k + 'sub'), 'wd_caption', p.GREY)
            b += txt(width - 110, 0, 90, h, P(k + 'number'), 'wd_caption', p.GREY, 'right')
        else:
            b += txt(24, 8, width - 48, 38, P(k + 'title'), 'wd_button') + txt(24, 44, width - 48, 30, P(k + 'sub'), 'wd_caption', p.GREY)
        fade = '<animation effect="fade" start="100" end="45" time="0" condition="%s">Conditional</animation>' % has(k + 'off')
        out += grp(width, h, '<control type="group">%s%s</control>' % (fade, b), has(k + 'title'))
    return out


def summary():
    """Inside a group at x = M - S0 so the page script's bar position (S0 + BAR_X) lands on the card's inner edge."""
    b = u.card(p, S0, 0, CARD_W, 220)
    b += txt(S0 + 40, 24, 760, 56, P('headline'), 'wd_heading') + txt(S0 + CARD_W - 840, 26, 800, 52, P('remaining'), 'wd_body', p.GREY, 'right')
    b += p.image(S0 + BAR_X, BAR_Y, BAR_W, BAR_H, p.MEDIA + 'pill21.png', u.TRACK, border=8)
    for i, tint in enumerate((p.GREEN, u.PURPLE, u.BLUE, u.SEG_GREY)):
        b += ('<control type="image" id="%d"><left>%d</left><top>%d</top><width>0</width><height>%d</height>'
              '<texture border="8" colordiffuse="%s">%spill21.png</texture></control>') % (lp.SEGMENTS + i, S0 + BAR_X, BAR_Y, BAR_H, tint, p.MEDIA)
    cw = (BAR_W - 3 * 16) // 4
    for i, (key, title, tint) in enumerate((('ready', 'Ready', p.GREEN), ('working', X('Working', 'busy'), u.PURPLE), ('next', 'Up next', p.ACCENT), ('kept', 'Kept', p.GREY))):
        x = S0 + BAR_X + i * (cw + 16)
        b += p.image(x, TILE_Y, cw, TILE_H, p.MEDIA + 'r27.png', u.SURF2, border=20)
        if key != 'ready':     # DEC-047: the ready count is a number only
            b += tap(9101 + i, x, TILE_Y, cw, TILE_H)
        b += ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>horizontal</orientation>'
              '<itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>'
              '<control type="label"><width>auto</width><height>%d</height><aligny>center</aligny><scroll>false</scroll><font>wd_heading</font><textcolor>%s</textcolor><label>%s</label></control>'
              '<control type="label"><width>auto</width><height>%d</height><aligny>center</aligny><scroll>false</scroll><font>wd_body</font><textcolor>%s</textcolor><label>%s</label></control>'
              '</control>') % (x + 28, TILE_Y, cw - 40, TILE_H, TILE_H, tint, P('count.' + key), TILE_H, p.GREY, title)
    return '<control type="group"><left>%d</left><top>130</top><width>%d</width><height>220</height><visible>%s</visible>%s</control>' % (M - S0, W, has('headline'), b)


def xml():
    queue = (section('UP NEXT', has('next.0.title'), RIGHT_W, link(lp.EDIT, RIGHT_W - 250, 240, P('queue.label'))) +
             pool('next', 9400, 40, RIGHT_W) + grp(RIGHT_W, 24, '', has('next.0.title')) +
             section('KEPT AS IT IS', has('kept.0.title'), RIGHT_W) + pool('kept', 9450, 15, RIGHT_W) + grp(RIGHT_W, 24, '', has('kept.0.title')) +
             grp(RIGHT_W, 100, txt(8, 20, RIGHT_W - 16, 60, P('empty'), 'wd_body', p.GREY), has('empty')))
    left = ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
            '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>' % (lp.LIST, LEFT_X, LIST_TOP, LEFT_W, H - LIST_TOP) +
            needs() + check() + working() + queue + grp(LEFT_W, 120, '') + '</control>')
    right = ''
    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    body += p.nav_button(lp.BACK, M - 10 + 18, 16, 'chevron-left.png', [('String.IsEqual(Window().Property(filter),all)', 'Close')])
    body += txt(M + 90, 12, 900, 76, P('title'), 'wd_page') + txt(M + 90, 84, 1100, 40, P('sub'), 'wd_caption', p.GREY)     # board 2: the line sits under the title
    body += ('<control type="button" id="%d"><left>%d</left><top>34</top><width>240</width><height>72</height><label>Check now</label><font>wd_button</font>'
             '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll>'
             '<texturefocus border="36" colordiffuse="FF636366">%sglass_72.png</texturefocus><texturenofocus border="36" colordiffuse="FF3A3A3C">%sglass_72.png</texturenofocus>'
             '<onclick>noop</onclick></control>' % (lp.CHECK, W - M - 240, p.ACCENT, p.ACCENT, p.MEDIA, p.MEDIA))
    body += focusring.image(W - M - 240, 34, 240, 72, 36, lp.CHECK, True)      # its two greys look the same (HOME PC, 2026-12-31)
    body += summary() + left + right
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<window><defaultcontrol always="true">9001</defaultcontrol><controls>' + body + '</controls></window>')


def install(skin):
    (Path(skin) / '1080i' / lp.WINDOW).write_text(xml(), encoding='utf-8')
    lib = Path(skin).parent / 'service.kodi.ios.bootstrap/resources/lib'
    if (lib / 'library_page.py').is_file():
        patch_constants(lib)
    return [lp.WINDOW]

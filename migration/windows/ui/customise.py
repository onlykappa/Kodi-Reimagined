"""Windows-only Customisation and Streaming pages (the phone's Settings > Customisation, drawn as the Audio settings sheet is; owner 2026-12-13: Customisation like the iPhone's, Streaming its own row).

One window per page (see switch_pages.PAGES): a title with the X, then each group as a small-caps caption over a rounded group of 60 tall rows (the row a person focuses turns white). A row is a
switch (on/off on the right), a tick (one of several), a value with a chevron (a setting or a script) or a plain chevron (opens another page). Rows and their order come from the phone's own
lists (switch_pages.groups); service.kodi.windows.bootstrap/switch_pages.py opens the window and runs a click.
"""
from pathlib import Path
import importlib.util
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(HERE))
import portrait as p
import videosettings as vs
import tracksheets as ts

_spec = importlib.util.spec_from_file_location('windows_switch_pages', ROOT / 'migration/windows/service.kodi.windows.bootstrap/switch_pages.py')
sp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sp)

PAD, INNER, ROW, CLOSE = vs.PAD, vs.INNER, vs.ROW, sp.CLOSE
FIRST = sp.FIRST_ROW


def _row(row, ident, y, prop, above, below, first):
    kind = row['kind']
    if kind == 'switch':
        return ts._switch_row(ident, y, row['text'], prop, above, below, first)
    if kind == 'open':
        return ts._action_row(ident, y, row['text'], above, below, first)
    hot, cold = vs._focus(ident), '!Control.HasFocus(%d)' % ident
    x, w = PAD, INNER
    body = p.surface(x, y, w, ROW, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    if not first:
        body += vs._line(y)
    body += vs._label(x + 28, w - 220, y, ROW, '[B]%s[/B]' % row['text'], 'wd_body', ts.INK, 'left', hot)
    body += vs._label(x + 28, w - 220, y, ROW, '[B]%s[/B]' % row['text'], 'wd_body', p.WHITE, 'left', cold)
    if kind == 'fixed':                       # 'Always on': nothing to press
        body = vs._label(x + 28, w - 220, y, ROW, '[B]%s[/B]' % row['text'], 'wd_body', p.WHITE, 'left')
        body += vs._label(x + w - 28 - 300, 300, y, ROW, row['value'], 'wd_body', p.GREY, 'right')
        return (vs._line(y) if not first else '') + body
    if kind == 'radio':
        tick = 'String.IsEqual(Window.Property(%s),1)' % prop
        body += p.icon(x + w - 28 - 30, y + (ROW - 30) // 2, 30, 'check.png', ts.INK, '<visible>%s + %s</visible>' % (tick, hot))
        body += p.icon(x + w - 28 - 30, y + (ROW - 30) // 2, 30, 'check.png', p.ACCENT, '<visible>%s + %s</visible>' % (tick, cold))
    else:
        value = '$INFO[Window.Property(%s)]' % prop
        body += vs._label(x + w - 70 - 180, 180, y, ROW, value, 'wd_body', ts.INK, 'right', hot)
        body += vs._label(x + w - 70 - 180, 180, y, ROW, value, 'wd_body', p.GREY, 'right', cold)
        body += p.icon(x + w - 28 - 22, y + (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY)
    return body + vs._button(ident, x, y, w, ROW, vs._nav(above, below))


# Two-column pages (Customisation, Streaming; owner 2026-12-18, the README's Customise board): a full page, title and back at the top, the groups as rounded
# cards in two columns margin to margin, switches on the right. Rows and order are the phone's (switch_pages.groups); Up / Down inside a column, Left / Right across.
W, H, M, COL_GAP = 1920, 1080, 72, 48
COL_W = (W - 2 * M - COL_GAP) // 2          # 864
PAGE_ROW, CAP_H, NOTE_H, GROUP_GAP, TOP = 72, 44, 78, 20, 124      # NOTE_H: 10 of air and two whole lines of wd_caption (22 high, Inter needs 27 to 30 a line; at 64 the second was cut)
RADIUS = 26


def _page_row(row, ident, x, y, w, prop, nav, first):
    kind = row['kind']
    hot, cold = 'Control.HasFocus(%d)' % ident, '!Control.HasFocus(%d)' % ident
    lab = lambda text, lx, lw, color, align, vis: vs._label(lx, lw, y, PAGE_ROW, text, 'wd_body', color, align, vis)
    body = '' if first else p.image(x + 28, y, w - 56, 2, p.MEDIA + 'white.png', p.SEP)
    if kind == 'fixed':
        return body + lab('[B]%s[/B]' % row['text'], x + 28, w - 360, p.WHITE, 'left', '') + lab(row['value'], x + w - 28 - 300, 300, p.GREY, 'right', '')
    body += p.surface(x, y, w, PAGE_ROW, 'round_s.png', p.WHITE, RADIUS, '<visible>%s</visible>' % hot)
    body += lab('[B]%s[/B]' % row['text'], x + 28, w - 300, ts.INK, 'left', hot) + lab('[B]%s[/B]' % row['text'], x + 28, w - 300, p.WHITE, 'left', cold)
    if kind == 'switch':
        on, off = 'String.IsEqual(Window.Property(%s),1)' % prop, '!String.IsEqual(Window.Property(%s),1)' % prop
        for state, name in ((on, 'toggle_on.png'), (off, 'toggle_off.png')):
            body += p.image(x + w - 28 - 70, y + (PAGE_ROW - 32) // 2, 70, 32, p.MEDIA + name, p.WHITE, '<visible>%s</visible>' % state)
    elif kind == 'radio':
        tick = 'String.IsEqual(Window.Property(%s),1)' % prop
        body += p.icon(x + w - 28 - 30, y + (PAGE_ROW - 30) // 2, 30, 'check.png', ts.INK, '<visible>%s + %s</visible>' % (tick, hot))
        body += p.icon(x + w - 28 - 30, y + (PAGE_ROW - 30) // 2, 30, 'check.png', p.ACCENT, '<visible>%s + %s</visible>' % (tick, cold))
    else:
        if kind == 'action':
            value = '$INFO[Window.Property(%s)]' % prop
            body += lab(value, x + w - 70 - 220, 220, ts.INK, 'right', hot) + lab(value, x + w - 70 - 220, 220, p.GREY, 'right', cold)
        body += p.icon(x + w - 28 - 22, y + (PAGE_ROW - 22) // 2, 22, 'chevron-right.png', p.GREY)
    return body + vs._button(ident, x, y, w, PAGE_ROW, nav)


def columns(kind):
    """[(column x, [(caption, [(index, row), ...]), ...]), ...]: the first TWO[kind] groups on the left, the rest on the right; index is the row's place in flat()."""
    parts, n, out = sp.groups(kind), 0, []
    split = sp.TWO[kind]
    for x, chosen in ((M, parts[:split]), (M + COL_W + COL_GAP, parts[split:])):
        col = []
        for caption, rows in chosen:
            col.append((caption, [(n + k, r) for k, r in enumerate(rows)]))
            n += len(rows)
        out.append((x, col))
    return out


def layout(kind):
    """{index: (x, y)} of every row, and the bottom of the page (the notes included)."""
    notes, at, bottom = sp.notes(kind), {}, 0
    for x, col in columns(kind):
        y = TOP
        for caption, rows in col:
            y += CAP_H
            for k, (index, _) in enumerate(rows):
                at[index] = (x, y + k * PAGE_ROW)
            y += len(rows) * PAGE_ROW + (NOTE_H if caption in notes else 0) + GROUP_GAP
        bottom = max(bottom, y - GROUP_GAP)
    return at, bottom


def page(kind):
    title = sp.PAGES[kind][0]
    rows = sp.flat(kind)
    notes = sp.notes(kind)
    at, _ = layout(kind)
    live = [n for n, r in enumerate(rows) if r['kind'] != 'fixed']
    cols = [[n for n in live if at[n][0] == x] for x, _ in columns(kind)]

    def nav(n):
        mine = next(c for c in cols if n in c)
        other = [c for c in cols if c is not mine][0]
        i = mine.index(n)
        out = '<onup>%d</onup><ondown>%d</ondown>' % (FIRST + mine[i - 1] if i else CLOSE, FIRST + (mine[i + 1] if i + 1 < len(mine) else n))
        if other:
            across = FIRST + min(other, key=lambda m: abs(at[m][1] - at[n][1]))
            out += '<on%s>%d</on%s>' % ('right' if mine is cols[0] else 'left', across, 'right' if mine is cols[0] else 'left')
        return out

    body = p.image(0, 0, W, H, p.MEDIA + 'white.png', p.BG)
    for x, col in columns(kind):
        y = TOP
        for caption, group_rows in col:
            body += vs._label(x + 12, COL_W - 24, y, CAP_H, caption.upper(), 'wd_caption', p.GREY, 'left', '')
            y += CAP_H
            body += p.surface(x, y, COL_W, len(group_rows) * PAGE_ROW, 'round_s.png', p.SURFACE, RADIUS)
            for k, (n, row) in enumerate(group_rows):
                body += _page_row(row, FIRST + n, x, y + k * PAGE_ROW, COL_W, 'cu.%d' % n, nav(n) if n in live else '', k == 0)
            y += len(group_rows) * PAGE_ROW
            if caption in notes:
                body += ('<control type="textbox"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_caption</font><textcolor>%s</textcolor>'
                         '<label>%s</label><autoscroll>false</autoscroll></control>' % (x + 12, y + 10, COL_W - 24, NOTE_H - 10, p.GREY, p.e(notes[caption])))
                y += NOTE_H
            y += GROUP_GAP
    first = FIRST + (cols[0] or cols[1])[0]
    right = '<onright>%d</onright>' % (FIRST + cols[1][0]) if cols[1] else ''
    body += p.nav_button(CLOSE, M - 10 + 18, 16, 'chevron-left.png', [], '<ondown>%d</ondown>%s' % (first, right))
    body += p.label(M + 90, 26, 1200, 90, title, 'wd_s_title', p.WHITE, 'left')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop two-column page -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s</controls></window>\n') % (p.MARKER, first, body)


def window(kind):
    if kind in sp.TWO:
        return page(kind)
    title = sp.PAGES[kind][0]
    parts = sp.groups(kind)
    live = [n for n, r in enumerate(sp.flat(kind)) if r['kind'] != 'fixed']   # 'Always on' rows have no button: Up / Down step over them
    y = 118
    body = ''
    index = 0
    for caption, rows in parts:
        card = y + 34
        body += vs._caption(y, caption.upper()) + p.surface(PAD, card, INNER, len(rows) * ROW, 'round_s.png', p.SURFACE2, 26)
        for k, row in enumerate(rows):
            ident = FIRST + index
            before = [n for n in live if n < index]
            after = [n for n in live if n > index]
            above = FIRST + before[-1] if before else CLOSE
            below = FIRST + after[0] if after else CLOSE
            body += _row(row, ident, card + k * ROW, 'cu.%d' % index, above, below, k == 0)
            index += 1
        y = card + len(rows) * ROW + 24
    close = vs._button(CLOSE, vs.CARD_W - PAD - 56, 38, 56, 56, vs._nav(FIRST + live[-1], FIRST + live[0]))
    return ts._sheet(title, FIRST + live[0], {'close': close, 'body': body}, y + 16)


def install(skin):
    done = []
    for kind, (_, name) in sp.PAGES.items():
        text = window(kind)
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        done.append(name)
    return done

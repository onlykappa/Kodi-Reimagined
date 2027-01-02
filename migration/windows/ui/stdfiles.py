"""Windows-only: Kodi's own file browser (FileBrowser.xml) in the approved picker's look (Version 1.2 board 40 Design/Boards/v1.2/popups-05-picker-mockups.html,
approved by the owner 2026-12-23). Our own pages open filepicker.py's window; this is the one outside add-ons and Kodi itself open (Dialog().browse, a picture for a
profile, a folder for a source). Kodi fills and runs it, so its ids and behaviour are kept:
  411 the heading, 412 where you are, 450 the list, 451 the list Kodi switches to for a folder of pictures (the same rows with the picture in front),
  413 OK, 414 Cancel, 415 New folder (hidden buttons; ours press them with SendClick), 416 Mirror image (a switch, only when Kodi offers it).
Back (9001, and the remote's Back) goes up a folder and closes on the first screen: Kodi's own Back. The network rows ("Add network location...") are Kodi's.
The buttons at the foot follow Kodi: "Use this folder" when folders are chosen, "Use ticked files" on a ticked file (several files: Space ticks), New folder when Kodi
allows it, "Go back a folder" when there is nothing here, and Close.
Sizes are filepicker.py's (the board x 2). The thin line between rows is setpage.py's (the owner's wish for every list).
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
import filepicker as fp

NAME = 'FileBrowser.xml'
W, H, LW, ROW, MAX_ROWS, PAD, V = fp.W, fp.H, fp.LW, fp.ROW, fp.MAX_ROWS, fp.PAD, fp.V
BACK, LIST, THUMBS, HEADING, PATH, OK, CANCEL, NEW, FLIP = 9001, 450, 451, 411, 412, 413, 414, 415, 416
HAIR, HAIR_INK = 3, 'FF3D3D40'          # setpage.HAIR and SEP_W
THUMB = 106                             # the picture in front of a row
TICK = 88                               # the tick's icon box, ~36 px of it drawn (the board's 18)
HERE_IS = lambda ident: 'Control.IsVisible(%d)' % ident
ALLOWED = lambda ident: 'Control.IsEnabled(%d) + Control.IsVisible(%d)' % (ident, ident)
COUNT = lambda ident: 'Container(%d).NumAllItems' % ident


def either(cond):
    """cond(id) of the list Kodi shows: 450, or 451 for pictures."""
    return '[[%s + %s] | [%s + %s]]' % (HERE_IS(LIST), cond(LIST), HERE_IS(THUMBS), cond(THUMBS))


NOTHING = either(lambda i: 'Integer.IsEqual(%s,0)' % COUNT(i))
# Kodi switches OK (413) off while the cursor is on a folder, unless a folder is what is being chosen. On a file OK is always on, and pressing the file does the same.
USE = '[%s + %s]' % (ALLOWED(OK), either(lambda i: '[Container(%d).ListItem.IsFolder | Integer.IsEqual(%s,0)]' % (i, COUNT(i))))
TICKED = '[%s + %s]' % (ALLOWED(OK), either(lambda i: 'Container(%d).ListItem.IsSelected + !Container(%d).ListItem.IsFolder' % (i, i)))
FIRST = {'use': USE, 'ticked': '!%s + %s' % (USE, TICKED), 'back': '!%s + !%s + %s' % (USE, TICKED, NOTHING), 'none': '!%s + !%s + !%s' % (USE, TICKED, NOTHING)}
TO_LIST = lambda tag, act='%d': '<%s condition="%s">%s</%s><%s>%s</%s>' % (tag, HERE_IS(THUMBS), act % THUMBS, tag, tag, act % LIST, tag)      # whichever list Kodi shows
ONTO_LIST = ''.join('<onclick condition="%s">SetFocus(%d)</onclick>' % (HERE_IS(i), i) for i in (LIST, THUMBS))
BUTTONS = {'use': ('Use this folder', 'SendClick(%d)' % OK), 'ticked': ('Use ticked files', 'SendClick(%d)' % OK), 'back': ('Go back a folder', 'Action(Back)'),
           'new': ('New folder', 'SendClick(%d)' % NEW), 'close': ('Close', 'SendClick(%d)' % CANCEL)}


def feet():
    """[(when it shows, [(id, button key)])]: one row of equal buttons for every mix Kodi can offer."""
    out = []
    for f, first in enumerate(('use', 'ticked', 'back', 'none')):
        for n, new in enumerate((ALLOWED(NEW), '![%s]' % ALLOWED(NEW))):
            keys = ([first] if first != 'none' else []) + (['new'] if n == 0 else []) + ['close']
            out.append(('%s + %s' % (FIRST[first], new), [(9800 + 10 * (2 * f + n) + k, key) for k, key in enumerate(keys)]))
    return out


def _layout(ident, focused):
    """One row. A list draws its focused layout even while a button has the focus, so the blue shows only while the list has it."""
    out, x = '', PAD
    here = 'Control.HasFocus(%d)' % ident
    line = p.image(PAD, 0, LW - 2 * PAD, HAIR, p.MEDIA + 'white.png', HAIR_INK, V(('!%s + ' % here if focused else '') + '!String.IsEqual(ListItem.CurrentItem,1)'))
    if focused:
        spot = 'Container(%d).Position' % ident
        top = 'Integer.IsEqual(%s,0)' % spot
        last = '[%s]' % ' | '.join(['Integer.IsEqual(%s,%d) + Integer.IsEqual(%s,%d)' % (COUNT(ident), n, spot, n - 1) for n in range(1, MAX_ROWS)] +
                                   ['Integer.IsGreater(%s,%d) + Integer.IsEqual(%s,%d)' % (COUNT(ident), MAX_ROWS - 1, spot, MAX_ROWS - 1)])
        for edge, cond in (('top', '%s + !%s' % (top, last)), ('bottom', '!%s + %s' % (top, last)), ('both', '%s + %s' % (top, last)), ('mid', '!%s + !%s' % (top, last))):
            out += (hm.tex('pk_%s.png' % edge, 0, 0, LW, ROW, hm.BLUE, fp.CARD_R, V(here + ' + ' + cond)) +
                    hm.tex('pk_%s_ring.png' % edge, 0, 0, LW, ROW, 'FFFFFFFF', fp.CARD_R, V(here + ' + ' + cond)))
    out += line
    if ident == THUMBS:
        out += p.image(PAD, (ROW - THUMB) // 2, THUMB, THUMB, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep', background=True)
        x += THUMB + 28
    w = LW - PAD - x - 130
    parent = 'String.IsEqual(ListItem.Label,..)'
    sized = '!ListItem.IsFolder + !String.IsEmpty(ListItem.Size)'
    move = '<scroll>%s</scroll>' % ('true' if focused else 'false')
    name = '$INFO[ListItem.Label]'
    out += (p.label(x, 28, w, 40, name, hm.ROW_FONT, p.WHITE, 'left', move + V(sized)) +
            p.label(x, 0, w, ROW, name, hm.ROW_FONT, p.WHITE, 'left', move + V('![%s] + !%s' % (sized, parent))) +
            p.label(x, 0, w, ROW, 'Go back a folder', hm.ROW_FONT, p.WHITE, 'left', V(parent)))
    inks = ((p.WHITE, here), (hm.SUB, '!' + here)) if focused else ((hm.SUB, ''),)
    for ink, when in inks:
        out += p.label(x, 70, w, 32, '$INFO[ListItem.Size]', hm.SMALL_FONT, ink, 'left', V(sized + (' + ' + when if when else '')))
    for ink, blue, when in ((p.WHITE, p.WHITE, here), (fp.CHEVRON, hm.BLUE, '!' + here)) if focused else ((fp.CHEVRON, hm.BLUE, ''),):
        extra = ' + ' + when if when else ''
        out += (p.label(LW - PAD - 60, 0, 60, ROW, '[B]\u203a[/B]', hm.ROW_FONT, ink, 'right', '<scroll>false</scroll>' + V('ListItem.IsFolder + !ListItem.IsSelected + !%s%s' % (parent, extra))) +
                p.icon(LW - PAD - 66, (ROW - TICK) // 2, TICK, 'check.png', blue, V('ListItem.IsSelected' + extra)))
    return out


def _list(ident, kind):
    downs = ''.join('<ondown condition="%s">%d</ondown>' % (cond, buttons[0][0]) for cond, buttons in feet())
    return ('<control type="%s" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><scrolltime>120</scrolltime>'
            '<onup>%d</onup>%s<onleft>%d</onleft><onright>%d</onright>'
            '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>'
            % (kind, ident, fp.SIDE, fp.LIST_Y, LW, MAX_ROWS * ROW, BACK, downs, ident, ident, ROW, LW, _layout(ident, False), ROW, LW, _layout(ident, True)))


def _foot():
    """The buttons, on a 1080 frame pinned to the canvas bottom (a 16:10 screen is taller)."""
    out = ''
    for cond, buttons in feet():
        n = len(buttons)
        bw = (LW - (n - 1) * fp.FOOT_GAP) // n
        row = ''
        for k, (ident, key) in enumerate(buttons):
            word, click = BUTTONS[key]
            x = fp.SIDE + k * (bw + fp.FOOT_GAP)
            row += (hm.row_fill(x, fp.FOOT_Y, bw, fp.FOOT_H, True, V('Control.HasFocus(%d)' % ident)) + hm.row_fill(x, fp.FOOT_Y, bw, fp.FOOT_H, False, V('!Control.HasFocus(%d)' % ident)) +
                    '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                    '<onclick>%s</onclick>%s%s<ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>%s</control>'
                    % (ident, x, fp.FOOT_Y, bw, fp.FOOT_H, click, ONTO_LIST if key == 'back' else '', TO_LIST('onup'), ident,
                       buttons[max(k - 1, 0)][0], buttons[min(k + 1, n - 1)][0], V(cond)) +
                    p.label(x, fp.FOOT_Y, bw, fp.FOOT_H, word, hm.ROW_FONT, p.WHITE, 'center', '<scroll>false</scroll>'))
        out += '<control type="group">%s%s</control>' % (V(cond), row)
    return '<control type="group"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height>%s</control>' % (W, H, out)


def _head():
    lit, dull = 'Control.HasFocus(%d)' % BACK, '!Control.HasFocus(%d)' % BACK
    r = hm.RING
    bx, by = fp.BACK_X, fp.BACK_Y
    arrow = lambda ink, cond: p.label(bx, fp.TITLE_Y - 6, 56, fp.TITLE_H + 12, '[B]\u2039[/B]', fp.TITLE_FONT, ink, 'center', '<scroll>false</scroll>' + V(cond))
    back = (hm.tex('pop_ring.png', bx - r, by - r, 56 + 2 * r, 56 + 2 * r, p.WHITE, hm.ROW_R + r, V(lit)) + hm.tex('pop_row.png', bx, by, 56, 56, hm.BLUE, hm.ROW_R, V(lit)) +
            arrow(hm.BLUE, dull) + arrow(p.WHITE, lit) +
            '<control type="button" id="%d"><left>%d</left><top>%d</top><width>56</width><height>56</height><label></label><texturefocus /><texturenofocus />'
            '<onclick>Action(Back)</onclick><onup>%d</onup>%s<onleft>%d</onleft><onright condition="Control.IsEnabled(%d)">%d</onright>%s</control>'
            % (BACK, bx, by, BACK, TO_LIST('ondown'), BACK, FLIP, FLIP, TO_LIST('onright')))
    title = lambda attr, text, extra: ('<control type="label"%s><left>%d</left><top>%d</top><width>1290</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
                                       '<align>left</align><aligny>center</aligny><label>%s</label><scroll>true</scroll>%s</control>'
                                       % (attr, fp.TITLE_X, fp.TITLE_Y - 6, fp.TITLE_H + 12, fp.TITLE_FONT, p.WHITE, text, extra))
    path = ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_body</font><textcolor>%s</textcolor><align>left</align>'
            '<aligny>center</aligny><haspath>true</haspath><label></label><scroll>false</scroll></control>' % (PATH, fp.SIDE, fp.PATH_Y, LW, fp.PATH_H, hm.SUB))
    x, y, w, h = W - fp.SIDE - 400, 50, 400, 78
    shown = 'Control.IsEnabled(%d)' % FLIP
    toggle = ''.join('<textureradio%s>%stoggle_%s.png</textureradio%s>' % (tag, p.MEDIA, tag[:2] if tag.startswith('on') else 'off', tag)
                     for tag in ('onfocus', 'onnofocus', 'offfocus', 'offnofocus', 'ondisabled', 'offdisabled'))
    flip = (hm.row_fill(x, y, w, h, True, V('%s + Control.HasFocus(%d)' % (shown, FLIP))) + hm.row_fill(x, y, w, h, False, V('%s + !Control.HasFocus(%d)' % (shown, FLIP))) +
            '<control type="radiobutton" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label>$LOCALIZE[749]</label><font>%s</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny><textoffsetx>28</textoffsetx><texturefocus /><texturenofocus />'
            '<radioposx>%d</radioposx><radioposy>%d</radioposy><radiowidth>112</radiowidth><radioheight>50</radioheight>%s'
            '<onup>%d</onup>%s<onleft>%d</onleft><onright>%d</onright>%s</control>'
            % (FLIP, x, y, w, h, hm.ROW_FONT, p.WHITE, p.WHITE, w - 112 - 24, (h - 50) // 2, toggle, FLIP, TO_LIST('ondown'), BACK, FLIP, V(shown)))
    return (back + title(' id="%d"' % HEADING, '', '') + title('', '$LOCALIZE[424]', V('String.IsEmpty(Control.GetLabel(%d))' % HEADING)) + path + flip)


def page():
    relays = ''.join('<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label><texturefocus /><texturenofocus /></control>' % i
                     for i in (OK, CANCEL, NEW))
    cards = ''.join(hm.tex('pk_card.png', fp.SIDE, fp.LIST_Y, LW, n * ROW, fp.CARD, fp.CARD_R,
                           V(either(lambda i: ('Integer.IsEqual(%s,%d)' if n < MAX_ROWS else 'Integer.IsGreater(%s,%d)') % (COUNT(i), n if n < MAX_ROWS else n - 1))))
                    for n in range(1, MAX_ROWS + 1))
    empty = ''.join(p.label(fp.SIDE, fp.LIST_Y + 134, LW, 48, text, 'wd_v12_text', hm.SUB, 'center', V(NOTHING + ' + ' + cond))
                    for text, cond in (('No folders here.', USE), ('No files here.', '!' + USE)))
    back = '<control type="image"><left>-1000</left><top>-1000</top><width>4000</width><height>4000</height><texture colordiffuse="FF000000">%swhite.png</texture></control>' % p.MEDIA
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows: Kodi\'s own file browser as the approved picker (Version 1.2 board popups-05) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>'
            '<controls>%s%s%s%s%s%s%s%s</controls></window>\n'
            % (LIST, back, relays, _head(), cards, empty, _list(LIST, 'list'), _list(THUMBS, 'panel'), _foot()))


def install(skin):
    done = hm.install_textures(skin)
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in fp.TEXTURES.items():
        target = media / name
        if not target.is_file():
            media.mkdir(parents=True, exist_ok=True)
            target.write_bytes(draw())
            done.append(name)
    target = Path(skin) / '1080i' / NAME
    text = page()
    if target.is_file() and target.read_text(encoding='utf-8') == text:
        return done
    target.write_text(text, encoding='utf-8')
    return done + [NAME]

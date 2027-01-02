"""Windows-only: Kodi's own select box and text viewer in the approved look, so any add-on that opens them gets our card (Version 1.2 boards
popups-02-pick-list, addon-windows-02-lists screens 3 and 4, popups-04-text-reader; approved by the owner 2026-12-23).

DialogSelect.xml. Kodi keeps its control ids and does all the work: 1 heading, 2 count, 3 plain list, 6 details list, 5 and 8 the extra buttons, 7 Cancel
(there is no code of ours behind this window). Four cards, told apart by what Kodi shows:
  A  one of a plain list      popups-02: 964 wide, rows 88, up to 6, a blue tick on the row in use, Close
  B  several of a plain list  addon-windows-02 screens 3 and 4: 1204 wide, a tick box on each row, up to 5, Done and Cancel
  C  one of a details list    the same 1204 card, rows 122 with the icon and the grey line, up to 5, a tick, Close
  D  several of a details list   C with the tick boxes of B
Kodi does not tell a skin that several may be picked, but only then does it put "OK" on button 5 (the one other box with that OK, the add-ons that an install
also needs, has its own heading: ONE_WITH_OK). An add-on's or Kodi's own extra button (Get more...) stands to the left of Close.
Select, the arrows and Back are Kodi's. The base skin draws its other uses of this file (picture and view previews, saved games, video versions) as before.

DialogTextViewer.xml. 1 heading, 5 the text; 61 the bar. The card is as tall as its text up to 12 lines; Close keeps the focus and Up and Down turn the pages.

Two things keep one control good for every card: the lists are as wide as the wide card and draw card A's narrower rows inside themselves, and the buttons
(5, 7, 8, no picture of their own) are moved and narrowed onto the drawn ones by a zoom to a rectangle, so the mouse hits what is drawn.
Sizes are the boards' CSS x 2 (their frame is 960 px for 1920), the parts are holdmenu's.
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
import picklist as pick
import textreader as tr

SELECT, VIEWER = 'DialogSelect.xml', 'DialogTextViewer.xml'
W, H, V = hm.W, hm.H, hm.V
HEADING, COUNT, PLAIN, EXTRA, DETAILS, CANCEL, EXTRA2 = 1, 2, 3, 5, 6, 7, 8
BAR = {PLAIN: 61, DETAILS: 62}
PAD, GAP = hm.PAD, hm.GAP
CLEAR = '00FFFFFF'                      # a button's own words, set by Kodi: never seen, ours are drawn over it
INSET = 8                               # a Kodi list cuts what it draws at its own edge: 8 px of room for the white ring
R0 = 300                                # where the rows start before a card is moved to the middle
BOX, BOX_R, ICON, ICON_R = 52, 14, 76, 20
TICK_IN_BOX = 60                        # the icon pack's tick is about 40 % of its picture
TICK = 88                               # the tick on the right of a row, about 36 px as drawn

HAS = lambda ident: 'Control.IsVisible(%d)' % ident
FOCUS = lambda ident: 'Control.HasFocus(%d)' % ident
ONE_WITH_OK = (39020, 39024)            # "The following additional add-ons will be installed", "Dependencies": pick nothing, press OK
SEVERAL = ' + '.join([HAS(EXTRA), 'String.IsEqual(Control.GetLabel(%d),$LOCALIZE[186])' % EXTRA] +
                     ['!String.IsEqual(Control.GetLabel(%d),$LOCALIZE[%d])' % (HEADING, n) for n in ONE_WITH_OK])
ONE = '![%s]' % SEVERAL


class Card:
    """One of the four cards: its list, whether several may be picked, its width, row height and most rows."""

    def __init__(self, ident, several, width, row_h, most):
        self.ident, self.several, self.width, self.row_h, self.most = ident, several, width, row_h, most
        self.x = (W - width) // 2
        self.rx, self.rw = self.x + PAD, width - 2 * PAD
        self.pitch = row_h + GAP
        self.head = hm.ROWS_Y if several else pick.ROWS_Y            # with the grey count line under the heading, or without
        self.btn_h = hm.ROW_H if several else hm.CLOSE_H     # Done and Cancel are rows; Close is a row with an edge around it
        self.on = '%s + %s' % (HAS(ident), SEVERAL if several else ONE)
        self.count = 'Container(%d).NumItems' % ident

    def shown(self, n):
        """The Kodi condition for this card with n rows (n = most: that many or more, the list scrolls; n = 1: one or none)."""
        test = ('Integer.IsLess(%s,2)' % self.count if n == 1 else 'Integer.IsGreater(%s,%d)' % (self.count, n - 1) if n == self.most
                else 'Integer.IsEqual(%s,%d)' % (self.count, n))
        return '%s + %s' % (self.on, test)

    def foot(self, n):
        return n * self.pitch + hm.CLOSE_GAP

    def height(self, n):
        return self.head + self.foot(n) + self.btn_h + PAD

    def slide(self, n):
        return (H - self.height(n)) // 2 + self.head - R0


A, B = Card(PLAIN, False, hm.CW, 88, 6), Card(PLAIN, True, 1204, 96, 5)
C, D = Card(DETAILS, False, 1204, 122, 5), Card(DETAILS, True, 1204, 122, 5)
CARDS = (A, B, C, D)
WIDE = B
LIST_H = {PLAIN: A.most * A.pitch, DETAILS: C.most * C.pitch}
TEXTURES = {'std_box.png': lambda: p.rounded(BOX, BOX, BOX_R), 'std_box_line.png': lambda: p.outline(BOX, BOX, BOX_R, 4),
            'std_icon.png': lambda: p.rounded(ICON, ICON, ICON_R)}
WORDS = '<aligny>center</aligny><scroll>%s</scroll>'
TICKED = 'ListItem.IsSelected'
HAS_ICON = '!String.IsEmpty(ListItem.Icon) + !String.StartsWith(ListItem.Icon,Default)'
NO_ICON = '![%s]' % HAS_ICON
LINE2, NO_LINE2 = '!String.IsEmpty(ListItem.Label2)', 'String.IsEmpty(ListItem.Label2)'


def _slides(steps):
    return ''.join('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>' % (dy, cond) for dy, cond in steps if dy)


# ---- a row ----------------------------------------------------------------------------------------------------------------------------------------------

def _tick_box(x, h, focused, here, away):
    """The board's .box: empty with a grey line, blue with a white tick when picked; on the blue row the line is white, and picked is white with a blue tick."""
    y, t = (h - BOX) // 2, (BOX - TICK_IN_BOX) // 2
    def draw(line, fill, tick, gate):
        picked, empty = V(TICKED + gate), V('!' + TICKED + gate)
        return (hm.tex('std_box_line.png', x, y, BOX, BOX, line, BOX_R, empty) + hm.tex('std_box.png', x, y, BOX, BOX, fill, BOX_R, picked) +
                p.icon(x + t, y + t, TICK_IN_BOX, 'check.png', tick, picked))
    if not focused:
        return draw('FF636366', hm.BLUE, p.WHITE, '')
    return draw(p.WHITE, p.WHITE, hm.BLUE, ' + ' + here) + draw('FF636366', hm.BLUE, p.WHITE, ' + ' + away)


def _words(x, w, h, focused, here, away, cond=''):
    """The row's name, and under it the grey line when it has one. Words too long for the row run past while it has the focus."""
    run = WORDS % ('true' if focused else 'false')
    also = (lambda c: V(' + '.join(x for x in (cond, c) if x)))
    name = '[B]$INFO[ListItem.Label][/B]'
    if h < 100:
        return p.label(x, 0, w, h, name, hm.ROW_FONT, p.WHITE, 'left', run + (V(cond) if cond else ''))
    out = p.label(x, 0, w, h, name, hm.ROW_FONT, p.WHITE, 'left', run + also(NO_LINE2)) + p.label(x, 21, w, 46, name, hm.ROW_FONT, p.WHITE, 'left', run + also(LINE2))
    inks = ((p.WHITE, here), (hm.SUB, away)) if focused else ((hm.SUB, ''),)
    for ink, gate in inks:
        out += p.label(x, 65, w, 36, '$INFO[ListItem.Label2]', hm.SMALL_FONT, ink, 'left', run + (also(gate) if gate or cond else ''))
    return out


def _layout(card, focused):
    """Kodi draws the focused layout on the current row even while a button has the focus, so the blue, the ring and the white words are gated on the list."""
    w, h = card.rw, card.row_h
    here, away = FOCUS(card.ident), '!' + FOCUS(card.ident)
    out = hm.row_fill(0, 0, w, h, False, V(away) if focused else '') + (hm.row_fill(0, 0, w, h, True, V(here)) if focused else '')
    x, right = 32, w - 32
    if card.several:
        out += _tick_box(x, h, focused, here, away)
        x += BOX + 26
    else:
        tick = lambda ink, gate: p.icon(w - 50 - TICK // 2, (h - TICK) // 2, TICK, 'check.png', ink, V(TICKED + gate))
        out += tick(p.WHITE, ' + ' + here) + tick(hm.BLUE, ' + ' + away) if focused else tick(hm.BLUE, '')
        right = w - 88
    if card.ident == DETAILS:
        y = (h - ICON) // 2
        out += (hm.tex('std_icon.png', x, y, ICON, ICON, hm.CARD, ICON_R, V(HAS_ICON)) +
                p.image(x, y, ICON, ICON, '$INFO[ListItem.Icon]', p.WHITE, V(HAS_ICON), '>keep', p.MEDIA + 'std_icon.png', background=True))
        x2 = x + ICON + 26
        out += _words(x2, right - x2, h, focused, here, away, HAS_ICON) + _words(x, right - x, h, focused, here, away, NO_ICON)
    else:
        out += _words(x, right - x, h, focused, here, away)
    tag = 'focusedlayout' if focused else 'itemlayout'
    return ('<%s width="%d" height="%d" condition="%s"><control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control></%s>'
            % (tag, WIDE.rw + 2 * INSET, card.pitch, SEVERAL if card.several else ONE, card.rx - WIDE.rx + INSET, INSET, w, h, out, tag))


# ---- the lists, their bars and the buttons ------------------------------------------------------------------------------------------------------------------

def _to_buttons(direction):
    return ''.join('<%s condition="%s">%d</%s>' % (direction, HAS(i), i, direction) for i in (EXTRA, EXTRA2)) + '<%s>%d</%s>' % (direction, CANCEL, direction)


def _list(ident):
    cards = [c for c in CARDS if c.ident == ident]
    bar = BAR[ident]
    more = ' | '.join('[%s + Integer.IsGreater(%s,%d)]' % (c.on, c.count, c.most) for c in cards)
    layouts = ''.join(_layout(c, f) for f in (False, True) for c in cards)
    out = ('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
           '<scrolltime tween="cubic" easing="out">160</scrolltime><pagecontrol>%d</pagecontrol>%s%s<onright condition="%s">%d</onright>%s</control>'
           % (ident, WIDE.rx - INSET, R0 - INSET, WIDE.rw + 2 * INSET, LIST_H[ident], bar, _to_buttons('onup'), _to_buttons('ondown'), more, bar, layouts))
    x, h = WIDE.rx + WIDE.rw + 14, LIST_H[ident] - GAP
    moves = ''
    if ident == PLAIN:
        # Card A's bar stands beside its narrower rows; card B shows five rows where the list has room for a sixth, so its bar is shorter and the rest is covered.
        dx = A.rx + A.rw - WIDE.rx - WIDE.rw
        moves = '<animation effect="slide" start="0,0" end="%d,0" time="0" condition="%s">Conditional</animation>' % (dx, A.on)
        moves += ('<animation effect="zoom" start="%d,%d,10,%d" end="%d,%d,10,%d" time="0" condition="%s">Conditional</animation>'
                  % (x, R0, h, x, R0, B.most * B.pitch - GAP, B.on))
        top = R0 + B.most * B.pitch - INSET
        out += p.image(WIDE.rx - INSET, top, WIDE.rw + 2 * INSET, R0 - INSET + LIST_H[PLAIN] - top, p.MEDIA + 'white.png', hm.CARD, V(B.shown(B.most)))
        # Beside card A the list is wider than the card: these two swallow the mouse there (no id, so no key lands on them).
        for left, right in ((WIDE.rx - INSET, A.x), (A.x + A.width, WIDE.rx + WIDE.rw + INSET)):
            out += ('<control type="button"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />%s</control>'
                    % (left, R0 - INSET, right - left, LIST_H[PLAIN], V(A.on)))
    out += ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
            '<texturesliderbackground border="5" colordiffuse="%s">%spop_bar.png</texturesliderbackground>'
            '<texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar>'
            '<texturesliderbarfocus border="5" colordiffuse="%s">%spop_bar.png</texturesliderbarfocus>'
            '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><onright>%d</onright>%s%s</control>'
            % (bar, x, R0, h, hm.GREY, p.MEDIA, p.MEDIA, hm.BLUE, p.MEDIA, ident, ident, V(more), moves))
    return out


# Who stands where under the rows: the condition, then the buttons from left to right.
ROWS_OF_BUTTONS = (('!%s + !%s' % (HAS(EXTRA), HAS(EXTRA2)), (CANCEL,)), ('%s + !%s' % (HAS(EXTRA), HAS(EXTRA2)), (EXTRA, CANCEL)),
                   ('!%s + %s' % (HAS(EXTRA), HAS(EXTRA2)), (EXTRA2, CANCEL)), ('%s + %s' % (HAS(EXTRA), HAS(EXTRA2)), (EXTRA, EXTRA2, CANCEL)))
# The three rows of buttons (the two cards for several share one): a card with their place and height, and when it is on
FEET = ((A, A.on), (C, C.on), (B, SEVERAL))


def _slots(card, count):
    w = (card.rw - GAP * (count - 1)) // count
    return [(card.rx + i * (w + GAP), w) for i in range(count)]


def _button(ident):
    """The button itself: Kodi's id, no picture, clear words. Its rectangle follows the drawn one."""
    moves = ''
    for card, on in FEET:
        for cond, order in ROWS_OF_BUTTONS:
            if ident not in order:
                continue
            x, w = _slots(card, len(order))[order.index(ident)]
            if (x, w, card.btn_h) != (WIDE.rx, WIDE.rw, hm.CLOSE_H):
                moves += ('<animation effect="zoom" start="%d,%d,%d,%d" end="%d,%d,%d,%d" time="0" condition="%s">Conditional</animation>'
                          % (WIDE.rx, R0, WIDE.rw, hm.CLOSE_H, x, R0, w, card.btn_h, '%s + %s' % (on, cond)))
    rows = ''.join('<%s condition="%s">%d</%s><%s>%d</%s>' % (d, HAS(DETAILS), DETAILS, d, d, PLAIN, d) for d in ('onup', 'ondown'))
    left = {EXTRA: (), EXTRA2: (EXTRA,), CANCEL: (EXTRA2, EXTRA)}[ident]
    right = {EXTRA: (EXTRA2, CANCEL), EXTRA2: (CANCEL,), CANCEL: ()}[ident]
    sides = ''.join('<%s condition="%s">%d</%s>' % (d, HAS(i), i, d) for d, targets in (('onleft', left), ('onright', right)) for i in targets)
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><font>%s</font><textcolor>%s</textcolor>'
            '<focusedcolor>%s</focusedcolor><texturefocus /><texturenofocus />%s%s%s</control>'
            % (ident, WIDE.rx, R0, WIDE.rw, hm.CLOSE_H, hm.ROW_FONT, CLEAR, CLEAR, rows, sides, moves))


def _button_art():
    out = ''
    for card, on in FEET:
        h = card.btn_h
        for cond, order in ROWS_OF_BUTTONS:
            art = ''
            for ident, (x, w) in zip(order, _slots(card, len(order))):
                here, away = V(FOCUS(ident)), V('!' + FOCUS(ident))
                art += hm.row_fill(x, R0, w, h, True, here)
                art += hm.tex('pop_close.png', x, R0, w, h, hm.LINE, hm.ROW_R, away) if len(order) == 1 else hm.row_fill(x, R0, w, h, False, away)
                own = '$INFO[Control.GetLabel(%d)]' % ident
                for text, gate in ({EXTRA: (('Done', SEVERAL), (own, ONE)), EXTRA2: ((own, ''),), CANCEL: (('Cancel', SEVERAL), ('Close', ONE))}[ident]):
                    art += p.label(x + 16, R0, w - 32, h, '[B]%s[/B]' % text, hm.ROW_FONT, p.WHITE, 'center', WORDS % 'true' + (V(gate) if gate else ''))
            out += '<control type="group">%s%s</control>' % (V('%s + %s' % (on, cond)), art)
    return out


def _frame(inner):
    """1080 tall in the middle of the screen, whatever the screen's shape."""
    return '<control type="group"><left>0</left><centertop>50%%</centertop><width>%d</width><height>%d</height>%s</control>' % (W, H, inner)


def _dim():
    return '<control type="image"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom><texture colordiffuse="%s">%swhite.png</texture></control>' % (W, hm.DIM, p.MEDIA)


def select_card():
    shapes = [(c, n) for c in CARDS for n in range(1, c.most + 1)]
    body = ''.join(hm.card(c.x, R0 - c.head, c.width, c.height(n), V(c.shown(n))) for c, n in shapes)
    # Kodi writes the heading and the count into 1 and 2; they are read from there and drawn where each card has them.
    body += ''.join('<control type="label" id="%d"><width>1</width><height>1</height><label></label><visible>false</visible></control>' % i for i in (HEADING, COUNT))
    for c in CARDS:
        top = R0 - c.head
        body += p.label(c.rx, top + hm.TITLE_Y, c.rw, hm.TITLE_H, '[B]$INFO[Control.GetLabel(%d)][/B]' % HEADING, hm.TITLE_FONT, p.WHITE, 'center', WORDS % 'true' + V(c.on))
        if c.several:
            one = 'Integer.IsEqual(%s,1)' % c.count
            for text, gate in (('$INFO[%s] choice' % c.count, one), ('$INFO[%s] choices' % c.count, '!' + one)):
                body += p.label(c.rx, top + hm.SUB_Y, c.rw, hm.SUB_H, text, hm.SUB_FONT, hm.SUB, 'center', WORDS % 'false' + V('%s + %s' % (c.on, gate)))
        body += p.label(c.rx, R0, c.rw, c.row_h, 'Nothing to choose from', hm.SUB_FONT, hm.SUB, 'center', WORDS % 'false' + V('%s + Integer.IsEqual(%s,0)' % (c.on, c.count)))
    body += _list(PLAIN) + _list(DETAILS)
    body += ('<control type="group">%s%s</control>'
             % (_slides((c.foot(n), c.shown(n)) for c, n in shapes), _button(CANCEL) + _button(EXTRA) + _button(EXTRA2) + _button_art()))
    return _dim() + _frame('<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s%s</control>'
                           % (W, H, _slides((c.slide(n), c.shown(n)) for c, n in shapes), body))


GAMES = '[Window.IsDialogTopMost(gamevideofilter) | Window.IsDialogTopMost(gamestretchmode) | Window.IsDialogTopMost(gamesaves) | Window.IsDialogTopMost(gamevideorotation) | Window.IsDialogTopMost(ingamesaves)]'
VIEWS = 'String.IsEmpty(Window(Home).Property(SkinViewtypes.DialogIsActive))'
OURS = '!Window.IsActive(selectvideoversion) + %s + !%s' % (VIEWS, GAMES)       # the base skin's own condition for its standard card


def select_window():
    """The base skin's DialogSelect.xml with its standard card replaced; Object_Control is the base skin's wrapper that lets an include condition hold controls."""
    base = ''.join('<include condition="%s">%s</include>' % pair for pair in (
        ('!Window.IsDialogTopMost(selectvideoversion) + !%s + !%s' % (VIEWS, GAMES), 'DialogSelect_Viewtype'),
        ('Window.IsActive(selectvideoversion)', 'DialogSelect_Versions'),
        ('[Window.IsDialogTopMost(gamevideofilter) | Window.IsDialogTopMost(gamestretchmode) | Window.IsDialogTopMost(gamevideorotation)]', 'DialogSelect_GamePreview'),
        ('Window.IsDialogTopMost(gamesaves)', 'DialogSelect_GameSaves'), ('Window.IsDialogTopMost(ingamesaves)', 'DialogSelect_InGameSaves')))
    base += ''.join('<include content="Object_Hidden_Button" condition="![%s]"><param name="id">%d</param><onfocus>SetFocus(%d)</onfocus></include>' % (OURS, i, to)
                    for i, to in ((EXTRA, 9001), (CANCEL, 9002), (EXTRA2, 9003)))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows: Kodi\'s select box (Version 1.2 boards popups-02 and addon-windows-02) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder><controls>%s'
            '<include content="Object_Control" condition="%s"><param name="control">group</param>'
            '<animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>%s</include></controls></window>\n' % (PLAIN, base, OURS, select_card()))


# ---- the text viewer ------------------------------------------------------------------------------------------------------------------------------------------

TEXT, TEXT_BAR, LINES, CLOSE = 5, 61, 9790, 9791
TEXT_W = tr.RW - 44
PAGES = 'Container(%d).NumPages'
LONG = 'Integer.IsGreater(%s,1)' % (PAGES % TEXT)


def text_shown(n):
    """The card with n lines. LINES is a clear copy of the text one line tall, so its pages are the text's lines; unknown or long: the tallest card."""
    lines = PAGES % LINES
    if n == tr.MAX_LINES:
        return '[%s | Integer.IsGreater(%s,%d) | Integer.IsLess(%s,1)]' % (LONG, lines, n - 1, lines)
    return '!%s + Integer.IsEqual(%s,%d)' % (LONG, lines, n)


def _textbox(ident, h, ink, extra):
    return ('<control type="textbox" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_text</font><textcolor>%s</textcolor>'
            '<align>left</align><autoscroll>false</autoscroll>%s</control>' % (ident, tr.CX + tr.PAD_X, tr.TOP + tr.TEXT_Y, TEXT_W, h, ink, extra))


def viewer_window():
    x, foot = tr.CX + tr.PAD_X, tr.TOP + tr.TEXT_Y + 32
    shapes = range(1, tr.MAX_LINES + 1)
    body = ''.join(hm.card(tr.CX, tr.TOP, tr.CW, tr.card_h(n), V(text_shown(n))) for n in shapes)
    body += ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>center</align>'
             '<aligny>center</aligny><scroll>true</scroll><label></label></control>' % (HEADING, x, tr.TOP + tr.PAD_Y, tr.RW, hm.TITLE_H, hm.TITLE_FONT, p.WHITE))
    # 4 px over the lines: Kodi counts whole lines only, and one line is a hair over LINE.
    body += _textbox(TEXT, tr.MAX_LINES * tr.LINE + 4, tr.INK, '<monofont>wd_v12_mono</monofont><pagecontrol>%d</pagecontrol><label></label>' % TEXT_BAR)
    body += _textbox(LINES, 60, CLEAR, '<label>$INFO[Control.GetLabel(%d)]</label>' % TEXT)
    body += ('<control type="scrollbar" id="%d"><left>%d</left><top>%d</top><width>10</width><height>%d</height>'
             '<texturesliderbackground border="5" colordiffuse="%s">%spop_bar.png</texturesliderbackground>'
             '<texturesliderbar border="5" colordiffuse="FF8E8E93">%spop_bar.png</texturesliderbar>'
             '<texturesliderbarfocus border="5" colordiffuse="%s">%spop_bar.png</texturesliderbarfocus>'
             '<orientation>vertical</orientation><showonepage>false</showonepage><onleft>%d</onleft><onright>%d</onright>%s</control>'
             % (TEXT_BAR, tr.CX + tr.CW - tr.PAD_X - 10, tr.TOP + tr.TEXT_Y, tr.MAX_LINES * tr.LINE, hm.GREY, p.MEDIA, p.MEDIA, hm.BLUE, p.MEDIA, CLOSE, CLOSE, V(LONG)))
    here, away = V(FOCUS(CLOSE)), V('!' + FOCUS(CLOSE))
    body += ('<control type="group">%s%s%s'
             '<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
             '<onclick>Action(Close)</onclick><onup>PageUp(%d)</onup><ondown>PageDown(%d)</ondown><onleft condition="%s">%d</onleft><onright condition="%s">%d</onright></control>%s</control>'
             % (_slides((n * tr.LINE, text_shown(n)) for n in shapes), hm.row_fill(x, foot, tr.RW, hm.CLOSE_H, True, here), hm.row_fill(x, foot, tr.RW, hm.CLOSE_H, False, away),
                CLOSE, x, foot, tr.RW, hm.CLOSE_H, TEXT_BAR, TEXT_BAR, LONG, TEXT_BAR, LONG, TEXT_BAR,
                p.label(x, foot, tr.RW, hm.CLOSE_H, '[B]Close[/B]', hm.ROW_FONT, p.WHITE, 'center', WORDS % 'false')))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows: Kodi\'s text viewer (Version 1.2 board popups-04) -->\n'
            '<window><defaultcontrol always="true">%d</defaultcontrol><zorder>3</zorder><animation effect="fade" start="0" end="100" time="120">WindowOpen</animation>'
            '<controls>%s%s</controls></window>\n'
            % (CLOSE, _dim(), _frame('<control type="group"><left>0</left><top>0</top><width>%d</width><height>%d</height>%s%s</control>'
                                     % (W, H, _slides((tr.slide(n), text_shown(n)) for n in shapes), body))))


def install(skin):
    done = hm.install_textures(skin)
    media = Path(skin) / 'extras' / 'portrait'
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            (media / name).write_bytes(draw())
            done.append(name)
    for name, text in ((SELECT, select_window()), (VIEWER, viewer_window())):
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8', newline='')
        done.append(name)
    return done

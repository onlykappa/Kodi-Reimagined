"""Windows-only: every plain question, message and progress box of Kodi (1080i/Dialog_DialogConfirm.xml) as the app's one card: OK, Yes / No, three answers, and progress
with its Cancel. The card is Version 1.2 board addon-windows-03-questions (approved 2026-12-23); the owner asked for it on the other boxes too the same day ("this is poor").
Kodi fills and runs the window, so its controls stay: 1 the title, 9 the words, 10 11 12 its buttons, 20 the bar. 10-12 are hidden buttons that hand the focus to ours.

The card grows with the words (six lines, then they scroll), the number of buttons Kodi shows and the bar. Buttons stand under each other, white with a blue ring on the one in
focus. A question with three answers also gets Close: Action(Back), the press a remote's Back sends, so Kodi records "no answer".
Not possible here: the board's countdown line. Kodi closes a timed question by itself but tells a skin neither the time left nor that there is a timer.

While the app's peer card is up (KodiIOS.PeerCardUp, peer_window.Progress) Elementum's own progress box, this same window, is not drawn; the peer card's Stop goes through 9990.
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'Dialog_DialogConfirm.xml'
START, END = '    <include name="DialogConfirm">', '    <!-- Items -->'
PEER = 'Window(home).Property(KodiIOS.PeerCardUp)'
W, PAD, LINE, LINES = 996, 48, 44, 6            # the board x 2: 450 wide inside its 24 px edge; its words run 14 px, 20 px a line
IN = W - 2 * PAD
TEXT, BTN, GAP, SPACE, RING = 122, 100, 20, 36, 6   # the words' top (24 + 29 + 8), a button, the gap between two, the gap above the first, the blue ring
BAR_H, BAR_ROOM = 10, 46                        # the bar and the room it takes above the buttons
TITLE_ID, WORDS_ID, BAR, LIST, PROBE = 1, 9, 20, 9000, 9130
YES, NO, CUSTOM, CLOSE = 9121, 9120, 9122, 9123
OURS = ((YES, 11), (NO, 10), (CUSTOM, 12))      # top to bottom, with Kodi's own button behind each
BLUE, GREY, CARD, INK = 'FF0A84FF', 'FF2C2C2E', 'FF1C1C1E', 'FFA1A1A6'

ON = lambda kodi: '[Control.IsVisible(%d) + Control.IsEnabled(%d)]' % (kodi, kodi)
PROGRESS = 'Control.IsVisible(%d)' % BAR
THREE = 'Control.IsVisible(12) + !' + PROGRESS


def exactly(count, idents):
    """Kodi shows exactly this many of these buttons."""
    from itertools import combinations
    ways = [' + '.join(('' if i in on else '!') + ON(i) for i in idents) for on in combinations(idents, count)]
    return ways[0] if len(ways) == 1 else '[%s]' % ' | '.join('[%s]' % way for way in ways)


# (when, how many buttons stand in the card, with the bar); one of them is true at any time
SHAPES = ([(THREE, 4, False)] + [('![%s] + !%s + %s' % (THREE, PROGRESS, exactly(n, (10, 11))), n, False) for n in range(3)] +
          [('%s + %s' % (PROGRESS, exactly(n, (10, 11, 12))), n, True) for n in range(4)])


def foot(buttons, bar):
    return (BAR_ROOM if bar else 0) + (buttons * BTN + (buttons - 1) * GAP if buttons else 0) + PAD


def height(lines, buttons, bar=False):
    return TEXT + lines * LINE + SPACE + foot(buttons, bar)


TALLEST = max(foot(b, bar) for _, b, bar in SHAPES)
FULL = TEXT + LINES * LINE + SPACE + TALLEST


def fits(n):
    """The words take n lines. A see-through copy of them, k lines tall, drives the page bar PROBE + k, and Kodi hides a page bar that has one page (showonepage false):
    the bar is visible only when the words need more than k lines."""
    more, less = 'Control.IsVisible(%d)' % (PROBE + n - 1), '!Control.IsVisible(%d)' % (PROBE + n)
    return less if n == 1 else more if n == LINES else more + ' + ' + less


def _on():
    """The focused pill: white inside a blue ring, one picture, so the ring always goes with the focus."""
    size, blue = BTN + 2 * RING, (0x0A, 0x84, 0xFF)

    def pixel(x, y):
        white = p.coverage(x, y, size, size, size / 2, RING)
        return tuple(int(255 * white + c * (1 - white)) for c in blue) + (int(255 * p.coverage(x, y, size, size, size / 2)),)
    return p.png(size, size, pixel)


def _off():
    size = BTN + 2 * RING
    return p.png(size, size, lambda x, y: (255, 255, 255, int(255 * p.coverage(x, y, size, size, size / 2, RING))))


TEXTURES = {'cf_card.png': lambda: p.rounded(112, 112, 48), 'cf_on.png': _on, 'cf_off.png': _off, 'cf_bar.png': lambda: p.rounded(16, BAR_H, BAR_H / 2)}


def _visible(cond, extra=''):
    return '<visible%s>%s</visible>' % (extra, cond)


def _button(ident, label, click, cond):
    """A press goes to Kodi's own button. allowhiddenfocus: Kodi hands over the focus before it has worked out what is visible."""
    size, edge = BTN + 2 * RING, (BTN + 2 * RING) // 2
    return ('<control type="button" id="%d"><width>%d</width><height>%d</height><label>[B]%s[/B]</label><font>wd_v12_row</font><align>center</align><aligny>center</aligny>'
            '<textoffsetx>40</textoffsetx><textcolor>FFFFFFFF</textcolor><focusedcolor>FF000000</focusedcolor><texturefocus border="%d">%scf_on.png</texturefocus>'
            '<texturenofocus border="%d" colordiffuse="%s">%scf_off.png</texturenofocus><onclick>%s</onclick>%s</control>\n'
            % (ident, IN + 2 * RING, size, label, edge, p.MEDIA, edge, GREY, p.MEDIA, click, _visible(cond, ' allowhiddenfocus="true"')))


def _slide(dy, cond):
    return '<animation effect="slide" start="0,0" end="0,%d" time="0" condition="%s">Conditional</animation>\n' % (dy, cond) if dy else ''


def _words(tall, ident='', colour=INK, label='$INFO[Control.GetLabel(%d)]' % WORDS_ID, extra=''):
    return ('<control type="textbox"%s><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>wd_v12_text</font><textcolor>%s</textcolor><align>center</align>'
            '<label>%s</label>%s</control>\n' % (' id="%d"' % ident if ident else '', PAD, TEXT, IN, tall, colour, label, extra))


def card():
    sizes = range(1, LINES + 1)
    still = '<autoscroll>false</autoscroll>'
    out = ''.join('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="48" colordiffuse="%s">%scf_card.png</texture>%s</control>\n'
                  % (W, height(n, b, bar), CARD, p.MEDIA, _visible(fits(n)) + _visible(cond)) for n in sizes for cond, b, bar in SHAPES)
    out += ('<control type="label" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>58</height><font>wd_v12_title</font><textcolor>FFFFFFFF</textcolor>'
            '<align>center</align><aligny>center</aligny><label></label><scroll>true</scroll></control>\n' % (TITLE_ID, PAD, PAD, IN))
    out += _words(LINE, WORDS_ID, '00000000', '', still)        # Kodi's own text box: read by the ones below, and Kodi reads its words only while it is on screen
    for k in range(1, LINES):
        out += _words(k * LINE + 16, PROBE + 10 + k, '00000000', extra='<pagecontrol>%d</pagecontrol>' % (PROBE + k) + still)
        out += ('<control type="scrollbar" id="%d"><left>0</left><top>0</top><width>1</width><height>%d</height><texturesliderbackground /><texturesliderbar />'
                '<texturesliderbarfocus /><orientation>vertical</orientation><showonepage>false</showonepage></control>\n' % (PROBE + k, LINE))
    for n in sizes:
        roll = '<autoscroll delay="4000" time="2000" repeat="6000">true</autoscroll>' if n == LINES else still
        out += _words(n * LINE + (16 if n < LINES else 0), extra=roll + _visible(fits(n)))
    bar = ('<control type="progress" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><info>System.Progressbar</info>'
           '<texturebg colordiffuse="FF3A3A3C" border="5">%scf_bar.png</texturebg><midtexture colordiffuse="%s" border="5">%scf_bar.png</midtexture></control>\n'
           % (BAR, PAD + 60, 4, IN - 120, BAR_H, p.MEDIA, BLUE, p.MEDIA))
    buttons = ''.join(_button(ours, '$INFO[Control.GetLabel(%d)]' % kodi, 'SendClick(%d)' % kodi, ON(kodi)) for ours, kodi in OURS) + _button(CLOSE, 'Close', 'Action(Back)', THREE)
    buttons = ('<control type="grouplist" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>%d</itemgap>'
               '<onup>%d</onup><ondown>%d</ondown>%s%s</control>\n' % (LIST, PAD - RING, -RING, IN + 2 * RING, 4 * BTN + 3 * GAP + 2 * RING, GAP - 2 * RING, LIST, LIST,
                                                                    _slide(BAR_ROOM, PROGRESS), buttons))
    out += ('<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>\n%s%s%s</control>\n'
            % (TEXT + LINES * LINE + SPACE, W, TALLEST, ''.join(_slide((n - LINES) * LINE, fits(n)) for n in sizes), bar, buttons))
    middle = ''.join(_slide((LINES - n) * LINE // 2, fits(n)) for n in sizes) + ''.join(_slide((TALLEST - foot(b, bar)) // 2, cond) for cond, b, bar in SHAPES)
    return ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>\n<include>Animation_BounceIn_Dialog</include>\n'
            '<control type="group">\n%s%s</control>\n</control>\n' % (W, FULL, middle, out))


def include():
    hidden = ''.join('<include content="Object_Hidden_Button"><param name="id">%d</param><onfocus>SetFocus(%d)</onfocus></include>\n' % (kodi, ours) for ours, kodi in OURS)
    small = '!String.IsEmpty(Window(home).Property(KodiIOS.PeerSmall))'
    def under(ident, top, width, height, prop, condition, says):
        return ('<control type="button" id="%d"><description>%s</description><visible>!String.IsEmpty(%s) + %s</visible>'
                '<centerleft>50%%</centerleft><top>%d</top><width>%d</width><height>%d</height><texturefocus /><texturenofocus /><onclick>SetProperty(%s,1,home)</onclick>'
                '<onup>9988</onup><ondown>9990</ondown></control>\n' % (ident, says, PEER, condition, top, width, height, prop))
    link = '!String.IsEmpty(Window(home).Property(IOSTorrent.Link))'      # the places are peercard.py's: the card is 738 high round the middle (540), in a small window 1.5 times as large
    stop = (under(9990, 787, 240, 72, 'KodiIOS.PeerStop', '![%s]' % small, 'The peer card\'s Stop pill sits under this box: its click goes through here') +
            under(9989, 822, 360, 108, 'KodiIOS.PeerStop', small, 'The same in a small window') +
            under(9988, 725, 708, 48, 'KodiIOS.PeerAnother', '![%s] + %s' % (small, link), 'And its Try another stream') +
            under(9987, 729, 1062, 72, 'KodiIOS.PeerAnother', '%s + %s' % (small, link), 'The same in a small window'))
    dim = ('<control type="image"><left>-1000</left><top>-1000</top><width>4000</width><height>4000</height><texture colordiffuse="C7000000">%swhite.png</texture></control>\n' % p.MEDIA)
    return ('%s\n%s%s<control type="group">\n<visible>String.IsEmpty(%s)</visible>\n%s%s</control>\n    </include>\n\n' % (START, hidden, stop, PEER, dim, card()))


def place(text):
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError(FILE + ': the skin\'s own question box was not found')
    return text[:text.index(START)] + include() + text[text.index(END):]


def install(skin):
    media, target, done = Path(skin) / 'extras' / 'portrait', Path(skin) / '1080i' / FILE, []
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in TEXTURES.items():
        data = draw()
        if not (media / name).is_file() or (media / name).read_bytes() != data:
            (media / name).write_bytes(data)
            done.append(name)
    old = target.read_text(encoding='utf-8')
    new = place(old)
    if new != old:
        target.write_text(new, encoding='utf-8', newline='')
        done.append(FILE)
    return done

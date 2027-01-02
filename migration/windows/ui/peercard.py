"""Windows-only cards for streaming from peers (board 40 Design/windows-p2p-board/p2p-dialogs.png; owner said yes 2026-12-19).

One dialog, IOSWinPeers.xml, opened by peer_window.py (shared lib, used only on Windows) in three modes (Window.Property(pe.mode)):
  ask     "Stream this torrent directly?": the words, the VPN line (wording unchanged until the owner settles the VPN check), Cancel (the default) and Stream.
  wait    while a stream starts (board v1.2/p2p-loader-02 choice A, approved 2026-12-26): one card from start to picture, every part in its place: the title, the steps VPN, Finding
          peers, Loading, the bar, the boxes Peers, Speed and Loaded, one sentence, Try another stream (grey until offered) and Stop.
  failed  the same card when nothing started: one sentence, Try another stream lit and Close where Stop was.
  skip    a smaller card on the open film while a skip waits (board p2p-loader-01 screen 5): Back to 12:05 and Stop.
The wait and failed cards read Window(home) IOSTorrent.* (p2p_start.view writes them); a box without a measured number shows a grey dash. In a small window (KodiIOS.PeerSmall) the
card is drawn 1.5 times as large, without the ring. Same look as Play on TV (centred dark card, pills).
"""
from pathlib import Path
import sys
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(shared_files.LIB))
import portrait as p

FILE = 'IOSWinPeers.xml'
CARD_W, PAD = 820, 56
INNER = CARD_W - 2 * PAD
INK = 'FF000000'
AMBER, RED, BLUE = 'FFFF9F0A', 'FFFF453A', 'FF0A84FF'
STOP, ANOTHER, CLOSE, CANCEL, YES = 9951, 9952, 9953, 9961, 9962
OTHER, BACK_TO, SKIP_STOP = 9954, 9955, 9956
CARD_H, SMALL_H, SKIP_H = 780, 668, 510
BAR_STEPS = 50
SMALL = '!String.IsEmpty(Window(home).Property(KodiIOS.PeerSmall))'
BUTTONS = (9971, 9972, 9973)       # the generic cards (info / addr): up to three pills, the first is the default
CHOICE, ROWS = (9981, 9982, 9983, 9984), (9985, 9986, 9987, 9988)      # stacked pills (P2P boards v1.2/settings-14 and 15)
TONES = (('green', '3330D158', 'FF30D158', '2630D158'), ('amber', '33FF9F0A', 'FFFF9F0A', '26FF9F0A'), ('red', '33FF453A', 'FFFF453A', '26FF453A'), ('blue', '330A84FF', 'FF0A84FF', '260A84FF'))
STOP_PROPERTY = 'KodiIOS.PeerStop'
OTHER_PROPERTY = 'KodiIOS.PeerAnother'
SKIP_PROPERTY = 'KodiIOS.PeerSkip'


def mode(*names):
    return ' | '.join('String.IsEqual(Window.Property(pe.mode),%s)' % n for n in names)


def home(key):
    return '$INFO[Window(home).Property(IOSTorrent.%s)]' % key


def own(key):
    return '$INFO[Window.Property(%s)]' % key


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _heading(y):
    """One line. Words too long for the page size (peer_window marks them pe.small) stand one size down: "P2P must be turned on to download" lost its last word (PC, 2026-12-31)."""
    words = '[B]%s[/B]' % own('pe.heading')
    return (_text(y, 56, words, 'wd_page', p.WHITE, '<visible>String.IsEmpty(Window.Property(pe.small))</visible>') +
            _text(y + 8, 48, words, 'wd_heading', p.WHITE, '<visible>!String.IsEmpty(Window.Property(pe.small))</visible>'))


def _card(height, condition, body):
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (condition, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def _pill(ident, x, y, w, fill, text, ink, nav, extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>%s%s</control>'
            % (ident, x, y, w, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, nav, extra))


AGAIN_W = 560      # "Try another stream" in the longest language fits a button this wide


def _selectable(ident, y, w, text, nav):
    """The app's pill, centred, white while it is the selected one and grey while it is not."""
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="FF3A3A3C">%spill_72.png</texturenofocus>%s</control>'
            % (ident, (CARD_W - w) // 2, y, w, text, p.WHITE, INK, p.WHITE, p.MEDIA, p.MEDIA, nav))


def _pair(y, left, right):
    """Two pills side by side, centred: (id, text, fill, ink) each; focus moves between them."""
    gap, w = 20, (INNER - 20) // 2
    (a, ta, fa, ia), (b, tb, fb, ib) = left, right
    return (_pill(a, PAD, y, w, fa, ta, ia, '<onright>%d</onright><onleft>%d</onleft><onup>%d</onup><ondown>%d</ondown>' % (b, a, a, a)) +
            _pill(b, PAD + w + gap, y, w, fb, tb, ib, '<onleft>%d</onleft><onright>%d</onright><onup>%d</onup><ondown>%d</ondown>' % (a, b, b, b)))


def _round(y, size=96, color=BLUE, glyph='film.png', ring=''):
    x = (CARD_W - size) // 2
    out = p.image(x, y, size, size, p.MEDIA + 'qc_track.png', '33FFFFFF' if not ring else ring)
    out += p.icon(x + size // 4, y + size // 4, size // 2, glyph, p.WHITE)
    return out


def _ask():
    body = p.surface((CARD_W - 84) // 2, 48, 84, 84, 'pill_72.png', '33FF9F0A', 30) + p.icon((CARD_W - 84) // 2 + 21, 48 + 21, 42, 'triangle-exclamation.png', AMBER)
    body += _heading(160)
    body += _text(230, 100, own('pe.body'), 'wd_body', p.GREY, '<height>100</height>')
    body += p.surface(PAD, 350, INNER, 60, 'pill_56.png', '26FF9F0A', 28)
    body += p.label(PAD, 350, INNER, 60, own('pe.status'), 'wd_caption', AMBER, 'center', '<aligny>center</aligny><scroll>false</scroll>')
    body += _pair(450, (CANCEL, 'Cancel', p.WHITE, INK), (YES, own('pe.yes'), 'FF3A3A3C', p.WHITE))
    return _card(570, mode('ask'), body)


def has(key):
    return '!String.IsEmpty(Window(home).Property(IOSTorrent.%s))' % key


def _larger():
    return '<animation effect="zoom" start="100" end="150" center="auto" time="0" condition="%s">Conditional</animation>' % SMALL


def _start_card(condition, ring, body):
    """The 820 x 780 card. In a small window: without its ring, so 112 shorter, and everything 1.5 times as large."""
    cut = (CARD_H - SMALL_H) // 2
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s'
            '<control type="group"><visible>![%s]</visible>%s</control><control type="group"><animation effect="slide" end="0,-%d" time="0" condition="%s">Conditional</animation>%s</control></control>'
            % (condition, CARD_W, CARD_H, _larger(), p.surface(0, 0, CARD_W, CARD_H, 'group.png', p.SURFACE, 72, '<visible>![%s]</visible>' % SMALL),
               p.surface(0, cut, CARD_W, SMALL_H, 'group.png', p.SURFACE, 72, '<visible>%s</visible>' % SMALL), SMALL, ring, cut, SMALL, body))


def _spin(x, y):
    return ('<control type="group"><left>%d</left><top>%d</top><width>96</width><height>96</height>'
            '<animation effect="rotate" start="0" end="-360" center="auto" time="1200" loop="true" condition="true">Conditional</animation>%s</control>'
            % (x, y, p.image(0, 0, 96, 96, p.MEDIA + 'qc_arc.png', BLUE)))


def _heads(head, sub, y=154):
    return (p.label(20, y, CARD_W - 40, 60, '[B]%s[/B]' % head, 'wd_page', p.WHITE, 'center', '<scroll>false</scroll>') +
            p.label(20, y + 68, CARD_W - 40, 40, sub, 'wd_v12_text', p.GREY, 'center', '<scroll>false</scroll>'))


def _steps(y):
    out = ''
    cw = (INNER - 2 * 16) // 3
    for k, label in enumerate(('VPN', 'Finding peers', 'Loading'), 1):
        x = PAD + (k - 1) * (cw + 16)
        here = 'String.IsEqual(Window(home).Property(IOSTorrent.Step),%d)' % k
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', 'FF48484A', border='3')
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', 'FF30D158', '<visible>Integer.IsGreater(Window(home).Property(IOSTorrent.Step),%d)</visible>' % k, border='3')
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', BLUE, '<visible>%s</visible>' % here, border='3')
        out += p.label(x, y + 15, cw, 34, label, 'wd_caption', p.WHITE, 'center', '<visible>%s</visible><scroll>false</scroll>' % here)
        out += p.label(x, y + 15, cw, 34, label, 'wd_caption', p.GREY, 'center', '<visible>!%s</visible><scroll>false</scroll>' % here)
    return out


def _tiles(y):
    """The three boxes, always there: a grey dash where nothing is measured."""
    out, cw = '', (INNER - 2 * 16) // 3
    for n in (1, 2, 3):
        x, empty = PAD + (n - 1) * (cw + 16), 'String.IsEmpty(Window(home).Property(IOSTorrent.Tile.%d.Value))' % n
        out += p.surface(x, y, cw, 104, 'round_s.png', p.SURFACE2, 26)
        out += p.label(x + 8, y + 12, cw - 16, 32, home('Tile.%d.Label' % n), 'wd_caption', p.GREY, 'center', '<scroll>false</scroll>')
        out += p.label(x + 8, y + 44, cw - 16, 46, home('Tile.%d.Value' % n), 'wd_action', p.WHITE, 'center', '<scroll>false</scroll>')
        out += p.label(x + 8, y + 44, cw - 16, 46, '\u2014', 'wd_action', 'FF5A5A5F', 'center', '<visible>%s</visible><scroll>false</scroll>' % empty)
    return out


def _bar(y):
    """The bar's place is always there: empty until there is a real percent."""
    pct = 'Window(home).Property(IOSTorrent.Start.Pct)'
    out = p.image(PAD, y, INNER, 12, p.MEDIA + 'pill_6.png', 'FF48484A', border='3')
    fill = ''
    for k in range(1, BAR_STEPS + 1):      # a progress control reads no property: one picture per step, the longest one that is reached covers the rest
        fill += p.image(PAD, y, max(12, INNER * k // BAR_STEPS), 12, p.MEDIA + 'pill_6.png', BLUE, '<visible>Integer.IsGreaterOrEqual(%s,%d)</visible>' % (pct, k * 100 // BAR_STEPS), border='3')
    fill += p.label(PAD, y + 18, INNER // 2, 36, home('Bar.Left'), 'wd_v12_small', p.WHITE, 'left', '<scroll>false</scroll>')
    fill += p.label(PAD + INNER // 2, y + 18, INNER // 2, 36, home('Bar.Right'), 'wd_v12_small', 'FFC7C7CC', 'right', '<scroll>false</scroll>')
    return out + '<control type="group"><visible>%s</visible>%s</control>' % (has('Start.Bar'), fill)


def _press(name, value='1'):
    return '<onclick>SetProperty(%s,%s,home)</onclick>' % (name, value)     # no script callback needed: the loop reads this property


def _face(failed):
    """The one card: waiting (mode wait), or nothing started (mode failed). Every part is in the same place on both."""
    if failed:
        ring = _round(32, ring='FF48484A')
    else:
        ring = _round(32) + _spin((CARD_W - 96) // 2, 32)
    body = _heads(home('Head'), home('Sub'), 142)
    body += _steps(262)
    body += _bar(336)
    body += _tiles(406)
    body += p.label(PAD, 524, INNER, 72, home('Msg'), 'wd_body', 'FFC7C7CC', 'center', '<aligny>center</aligny><wrapmultiline>true</wrapmultiline>')
    button = CLOSE if failed else STOP
    nav = '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>'
    if failed:
        # Sir 2026-12-26: as a line of text it read as "it didn't offer to try again". Two buttons, the selected one white.
        body += _selectable(ANOTHER, 596, AGAIN_W, 'Try another stream', '<ondown>%d</ondown><onup>%d</onup>' % (CLOSE, CLOSE))
        body += _selectable(CLOSE, 680, 240, 'Close', nav % (ANOTHER, ANOTHER, CLOSE, CLOSE))
    else:
        body += p.label(PAD, 596, INNER, 72, 'Try another stream', 'wd_v12_small', 'FF4A4A4F', 'center', '<aligny>center</aligny><visible>!%s</visible><scroll>false</scroll>' % has('Link'))
        body += _selectable(OTHER, 596, AGAIN_W, 'Try another stream', '<ondown>%d</ondown><onup>%d</onup>' % (STOP, STOP) + _press(OTHER_PROPERTY) + '<visible>%s</visible>' % has('Link'))
        body += _pill(STOP, (CARD_W - 240) // 2, 680, 240, 'FF3A3A3C', 'Stop', p.WHITE, nav % (OTHER, button, button, button) + _press(STOP_PROPERTY))
    return _start_card(mode('failed' if failed else 'wait'), ring, body)


def _skip():
    """Words and the ring only: how much of that part is there is not known (p2p_skip.py), so there is no bar and no number. Without a known place to go back to only Stop is there."""
    back = '!String.IsEmpty(Window.Property(pe.back))'
    body = _heads('Loading this part', own('pe.sub'), 44)
    body += _round(210) + _spin((CARD_W - 96) // 2, 210)
    w = (INNER - 20) // 2
    body += _pill(BACK_TO, PAD, 390, w, p.WHITE, own('pe.back'), INK, '<onright>%d</onright><onleft>%d</onleft>' % (SKIP_STOP, BACK_TO), _press(SKIP_PROPERTY, 'back') + '<visible>%s</visible>' % back)
    body += _pill(SKIP_STOP, PAD + w + 20, 390, w, 'FF3A3A3C', 'Stop', p.WHITE, '<onleft>%d</onleft><onright>%d</onright>' % (BACK_TO, SKIP_STOP), _press(SKIP_PROPERTY, 'stop'))
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s%s</control>'
            % (mode('skip'), CARD_W, SKIP_H, _larger(), p.surface(0, 0, CARD_W, SKIP_H, 'group.png', p.SURFACE, 72), body))


def _stack(ids, y):
    """Up to four pills under each other, only those with words; the first is white and the default."""
    out = ''
    for n, ident in enumerate(ids, 1):
        first = n == 1
        fill, ink = (p.WHITE, INK) if first else ('FF3A3A3C', p.WHITE)
        out += ('<control type="button" id="%d"><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font><textcolor>%s</textcolor>'
                '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny><scroll>false</scroll>'
                '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
                '<visible>!String.IsEmpty(Window.Property(pe.b%d))</visible></control>' % (ident, INNER, own('pe.b%d' % n), ink, ink, fill, p.MEDIA, fill, p.MEDIA, n))
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>12</itemgap>'
            '<usecontrolcoords>false</usecontrolcoords>%s</control>' % (PAD, y, INNER, 4 * 72 + 3 * 12, out))


def _rows(y):
    """Up to three lines that explain: a bold name (pe.rN) with a grey sentence under it (pe.rN.sub)."""
    out = ''
    for n in (1, 2, 3):
        here = '<visible>!String.IsEmpty(Window.Property(pe.r%d))</visible>' % n
        top = y + (n - 1) * 92
        out += p.surface(PAD, top, INNER, 84, 'round_s.png', p.SURFACE2, 26, here)
        out += p.label(PAD + 24, top + 8, INNER - 48, 36, '[B]%s[/B]' % own('pe.r%d' % n), 'wd_caption', p.WHITE, 'left', here + '<scroll>false</scroll>')
        out += p.label(PAD + 24, top + 44, INNER - 48, 32, own('pe.r%d.sub' % n), 'wd_caption', p.GREY, 'left', here + '<scroll>true</scroll>')
    return out


def _choice():
    body = _icon_block(40)
    body += _heading(146)
    body += _text(212, 100, own('pe.body'), 'wd_body', p.GREY, '<height>100</height>')
    body += _checks(320)
    body += _stack(CHOICE, 440)
    return _card(800, mode('choice'), body)


def _explain():
    body = _icon_block(32)
    body += _heading(130)
    body += _text(192, 84, own('pe.body'), 'wd_body', p.GREY, '<height>84</height>')
    body += _rows(286)
    body += _stack(ROWS, 574)
    return _card(940, mode('rows'), body)


FOCUS = ''.join('<onload condition="String.IsEqual(Window.Property(pe.mode),%s)">SetFocus(%d)</onload>' % (m, i) for m, i in (('wait', STOP), ('skip', BACK_TO), ('failed', ANOTHER), ('ask', CANCEL), ('info', BUTTONS[0]), ('addr', BUTTONS[0]), ('choice', CHOICE[0]), ('rows', ROWS[0])))


def _generic_buttons(y):
    """Up to three pills in a row, each as wide as its words (a fixed width cut "My VPN is off" and "Forget home network"); the first is white and the default."""
    out = ''
    for n, ident in enumerate(BUTTONS, 1):
        first = n == 1
        fill, ink = (p.WHITE, INK) if first else ('FF3A3A3C', p.WHITE)
        out += ('<control type="button" id="%d"><width min="140" max="420">auto</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
                '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><textoffsetx>22</textoffsetx><align>center</align><aligny>center</aligny><scroll>false</scroll>'
                '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>'
                '<visible>!String.IsEmpty(Window.Property(pe.b%d))</visible></control>' % (ident, own('pe.b%d' % n), ink, ink, fill, p.MEDIA, fill, p.MEDIA, n))
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>72</height><orientation>horizontal</orientation><itemgap>12</itemgap>'
            '<align>center</align><usecontrolcoords>false</usecontrolcoords><onup>%d</onup><ondown>%d</ondown>%s</control>' % (24, y, CARD_W - 48, BUTTONS[0], BUTTONS[0], out))


def _icon_block(y):
    x = (CARD_W - 84) // 2
    out = ''
    for name, soft, hard, _ in TONES:
        out += p.surface(x, y, 84, 84, 'pill_72.png', soft, 30, '<visible>String.IsEqual(Window.Property(pe.tone),%s)</visible>' % name)
        out += p.icon(x + 21, y + 21, 42, own_icon(), hard, '<visible>String.IsEqual(Window.Property(pe.tone),%s)</visible>' % name)
    return out


def own_icon():
    return '$INFO[Window.Property(pe.icon)]'


def _checks(y):
    out = ''
    for n in (1, 2, 3):
        here = '!String.IsEmpty(Window.Property(pe.c%d))' % n
        for kind, mark, color in (('ok', '\u2713', 'FF30D158'), ('bad', '\u2715', 'FFFF453A'), ('unk', '?', AMBER)):
            vis = '<visible>%s + String.IsEqual(Window.Property(pe.c%d.k),%s)</visible>' % (here, n, kind)
            out += p.label(PAD + 8, y + (n - 1) * 36, 40, 34, '[B]%s[/B]' % mark, 'wd_caption', color, 'left', vis)
        out += p.label(PAD + 48, y + (n - 1) * 36, INNER - 48, 34, own('pe.c%d' % n), 'wd_caption', p.GREY, 'left', '<visible>%s</visible><scroll>false</scroll>' % here)
    return out


def _note(y, h=84):
    out = ''
    for name, soft, hard, fill in TONES:
        out += p.surface(PAD, y, INNER, h, 'round_s.png', fill, 26, '<visible>String.IsEqual(Window.Property(pe.note.tone),%s)</visible>' % name)
        out += p.label(PAD + 24, y, INNER - 48, h, own('pe.note'), 'wd_caption', hard, 'center',
                       '<aligny>center</aligny><wrapmultiline>true</wrapmultiline><visible>String.IsEqual(Window.Property(pe.note.tone),%s)</visible>' % name)
    return out


def _info():
    body = _icon_block(48)
    body += _heading(160)
    body += _text(228, 100, own('pe.body'), 'wd_body', p.GREY, '<height>100</height>')
    body += '<control type="group"><visible>!String.IsEmpty(Window.Property(pe.note))</visible>%s</control>' % _note(340)
    body += _checks(448)
    body += ('<control type="button" id="9974"><left>%d</left><top>568</top><width>%d</width><height>48</height><label>%s</label><font>wd_caption</font><textcolor>FF4FA8FF</textcolor><focusedcolor>FFFFFFFF</focusedcolor>'
             '<align>center</align><aligny>center</aligny><texturefocus /><texturenofocus /><onright>9971</onright><ondown>9971</ondown><onup>9971</onup>'
             '<visible>!String.IsEmpty(Window.Property(pe.link))</visible></control>') % (PAD, INNER, own('pe.link'))
    body += _generic_buttons(632)
    return _card(752, mode('info'), body)


def _addr():
    body = _icon_block(48)
    body += _text(160, 56, '[B]Your addresses[/B]', 'wd_page', p.WHITE)
    body += _text(224, 40, own('pe.body'), 'wd_body', p.GREY)
    cw = (INNER - 16) // 2
    for n in (1, 2):
        x = PAD + (n - 1) * (cw + 16)
        body += p.surface(x, 290, cw, 128, 'round_s.png', p.SURFACE2, 26)
        body += p.label(x + 20, 298, cw - 40, 30, own('pe.a%d.label' % n), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
        body += p.label(x + 20, 330, cw - 40, 44, '[B]%s[/B]' % own('pe.a%d.value' % n), 'wd_body', p.WHITE, 'left', '<scroll>false</scroll>')
        body += p.label(x + 20, 376, cw - 40, 34, own('pe.a%d.sub' % n), 'wd_caption', p.GREY, 'left', '<scroll>false</scroll>')
    body += _note(436)
    body += _checks(540)
    body += _generic_buttons(600)
    return _card(720, mode('addr'), body)


def xml():
    dim = (p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000', '<visible>![%s]</visible>' % mode('skip')) +
           p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '59000000', '<visible>%s</visible>' % mode('skip')))      # the film stays to be seen
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop cards for streaming from peers -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>%s'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s%s%s%s%s%s%s%s</controls></window>\n') % (p.MARKER, CANCEL, FOCUS, dim, _ask(), _face(False), _face(True), _skip(), _info(), _addr(), _choice(), _explain())


def install(skin):
    target = Path(skin) / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    (target / FILE).write_text(xml(), encoding='utf-8', newline='\n')
    return [FILE]

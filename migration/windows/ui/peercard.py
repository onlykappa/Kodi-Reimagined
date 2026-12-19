"""Windows-only cards for streaming from peers (board 40 Design/windows-p2p-board/p2p-dialogs.png; owner said yes 2026-12-19).

One dialog, IOSWinPeers.xml, opened by peer_window.py (shared lib, used only on Windows) in three modes (Window.Property(pe.mode)):
  ask     "Stream this torrent directly?": the words, the VPN line (wording unchanged until the owner settles the VPN check), Cancel (the default) and Stream.
  wait    "Streaming from peers" / "Starting the picture": a ring, the three steps (Finding peers, Connecting, Buffering), three tiles, the line about the version just dropped, Stop.
  failed  "No version started": why each version ended, the hint, Try another stream and Close.
The wait and failed cards read Window(home) IOSTorrent.* (peer_card.compose writes them, the same numbers the iPhone card uses). Same look as Play on TV (centred dark card, pills).
"""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait as p

FILE = 'IOSWinPeers.xml'
CARD_W, PAD = 820, 56
INNER = CARD_W - 2 * PAD
INK = 'FF000000'
AMBER, RED, BLUE = 'FFFF9F0A', 'FFFF453A', 'FF0A84FF'
STOP, ANOTHER, CLOSE, CANCEL, YES = 9951, 9952, 9953, 9961, 9962
BUTTONS = (9971, 9972, 9973)       # the generic cards (info / addr): up to three pills, the first is the default
TONES = (('green', '3330D158', 'FF30D158', '2630D158'), ('amber', '33FF9F0A', 'FFFF9F0A', '26FF9F0A'), ('red', '33FF453A', 'FFFF453A', '26FF453A'), ('blue', '330A84FF', 'FF0A84FF', '260A84FF'))
STOP_PROPERTY = 'KodiIOS.PeerStop'


def mode(*names):
    return ' | '.join('String.IsEqual(Window.Property(pe.mode),%s)' % n for n in names)


def home(key):
    return '$INFO[Window(home).Property(IOSTorrent.%s)]' % key


def own(key):
    return '$INFO[Window.Property(%s)]' % key


def _text(y, h, text, font, color, extra=''):
    return p.label(PAD, y, INNER, h, text, font, color, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>' + extra)


def _card(height, condition, body):
    return ('<control type="group"><visible>%s</visible><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (condition, CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), body))


def _pill(ident, x, y, w, fill, text, ink, nav, extra=''):
    return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>72</height><label>[B]%s[/B]</label><font>wd_button</font>'
            '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
            '<texturefocus border="36" colordiffuse="%s">%spill_72.png</texturefocus><texturenofocus border="36" colordiffuse="%s">%spill_72.png</texturenofocus>%s%s</control>'
            % (ident, x, y, w, text, ink, ink, fill, p.MEDIA, fill, p.MEDIA, nav, extra))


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
    body += _text(160, 56, '[B]%s[/B]' % own('pe.heading'), 'wd_page', p.WHITE)
    body += _text(230, 100, own('pe.body'), 'wd_body', p.GREY, '<height>100</height>')
    body += p.surface(PAD, 350, INNER, 60, 'pill_56.png', '26FF9F0A', 28)
    body += p.label(PAD, 350, INNER, 60, own('pe.status'), 'wd_caption', AMBER, 'center', '<aligny>center</aligny><scroll>false</scroll>')
    body += _pair(450, (CANCEL, 'Cancel', p.WHITE, INK), (YES, own('pe.yes'), 'FF3A3A3C', p.WHITE))
    return _card(570, mode('ask'), body)


def _steps(y):
    out = ''
    cw = (INNER - 2 * 16) // 3
    for k, label in enumerate(('Finding peers', 'Connecting', 'Buffering'), 1):
        x = PAD + (k - 1) * (cw + 16)
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', '33FFFFFF', border='3')
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', 'FF30D158', '<visible>Integer.IsGreater(Window(home).Property(IOSTorrent.Step),%d)</visible>' % k, border='3')
        out += p.image(x, y, cw, 6, p.MEDIA + 'pill_6.png', BLUE, '<visible>String.IsEqual(Window(home).Property(IOSTorrent.Step),%d)</visible>' % k, border='3')
        here = 'String.IsEqual(Window(home).Property(IOSTorrent.Step),%d)' % k
        out += p.label(x, y + 14, cw, 36, label, 'wd_caption', p.WHITE, 'center', '<visible>%s</visible><scroll>false</scroll>' % here)
        out += p.label(x, y + 14, cw, 36, label, 'wd_caption', p.GREY, 'center', '<visible>!%s</visible><scroll>false</scroll>' % here)
    return out


def _tiles(y):
    out = ''
    cw = (INNER - 2 * 16) // 3
    for n in (1, 2, 3):
        x = PAD + (n - 1) * (cw + 16)
        out += p.surface(x, y, cw, 104, 'round_s.png', p.SURFACE2, 26)
        out += p.label(x, y + 10, cw, 34, home('Tile.%d.Label' % n), 'wd_caption', p.GREY, 'center', '<scroll>false</scroll>')
        out += p.label(x, y + 46, cw, 50, '[B]%s[/B]' % home('Tile.%d.Value' % n), 'wd_heading', p.WHITE, 'center', '<scroll>false</scroll>')
    return out


def _wait():
    body = _round(40)
    body += ('<control type="group"><left>%d</left><top>40</top><width>96</width><height>96</height>'
             '<animation effect="rotate" start="0" end="-360" center="auto" time="1200" loop="true" condition="true">Conditional</animation>%s</control>'
             % ((CARD_W - 96) // 2, p.image(0, 0, 96, 96, p.MEDIA + 'qc_arc.png', BLUE)))
    body += _text(158, 56, '[B]%s[/B]' % home('Head'), 'wd_page', p.WHITE)
    body += p.label(20, 222, CARD_W - 40, 44, home('Sub'), 'wd_body', p.GREY, 'center', '<aligny>top</aligny><scroll>false</scroll>')
    body += _steps(296)
    body += _tiles(372)
    body += _text(492, 40, home('Drop'), 'wd_caption', p.GREY, '<visible>!String.IsEmpty(Window(home).Property(IOSTorrent.Drop))</visible>')
    body += _pill(STOP, (CARD_W - 240) // 2, 548, 240, 'FF3A3A3C', 'Stop', p.WHITE, '<onup>%d</onup><ondown>%d</ondown><onleft>%d</onleft><onright>%d</onright>' % ((STOP,) * 4)
                 + '<onclick>SetProperty(%s,1,home)</onclick>' % STOP_PROPERTY)     # no script callback needed: the loop reads this property
    return _card(660, mode('wait'), body)


def _failed():
    body = _round(40, ring='33FF453A', glyph='triangle-exclamation.png')
    body += _text(158, 56, '[B]%s[/B]' % home('Head'), 'wd_page', p.WHITE)
    body += p.label(20, 222, CARD_W - 40, 44, home('Sub'), 'wd_body', p.GREY, 'center', '<aligny>top</aligny><scroll>false</scroll>')
    y = 290
    for n in range(1, 4):
        here = '!String.IsEmpty(Window(home).Property(IOSTorrent.Line.%d.Text))' % n
        body += p.label(PAD, y, 40, 38, '[B]%d[/B]' % n, 'wd_caption', p.WHITE, 'left', '<visible>%s</visible>' % here)
        body += p.label(PAD + 40, y, INNER - 40, 38, home('Line.%d.Sub' % n), 'wd_caption', p.GREY, 'left', '<visible>%s</visible><scroll>false</scroll>' % here)
        y += 40
    body += p.surface(PAD, 416, INNER, 84, 'round_s.png', p.SURFACE2, 26)
    body += p.label(PAD + 24, 416, INNER - 48, 84, home('Hint'), 'wd_caption', p.GREY, 'center', '<aligny>center</aligny><wrapmultiline>true</wrapmultiline>')
    body += _pair(540, (ANOTHER, 'Try another stream', p.WHITE, INK), (CLOSE, 'Close', 'FF3A3A3C', p.WHITE))
    return _card(660, mode('failed'), body)


FOCUS = ''.join('<onload condition="String.IsEqual(Window.Property(pe.mode),%s)">SetFocus(%d)</onload>' % (m, i) for m, i in (('wait', STOP), ('failed', ANOTHER), ('ask', CANCEL), ('info', BUTTONS[0]), ('addr', BUTTONS[0])))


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
    body += _text(160, 56, '[B]%s[/B]' % own('pe.heading'), 'wd_page', p.WHITE)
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
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '99000000')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop cards for streaming from peers -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>%s'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s%s%s%s%s</controls></window>\n') % (p.MARKER, CANCEL, FOCUS, dim, _ask(), _wait(), _failed(), _info(), _addr())


def install(skin):
    target = Path(skin) / '1080i'
    if not target.is_dir():
        raise ValueError('Stage the generated application skin first')
    (target / FILE).write_text(xml(), encoding='utf-8', newline='\n')
    return [FILE]

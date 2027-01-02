"""Windows-only Subtitle settings and Audio settings sheets (approved board 9 of migration/windows/mockups/kodi-settings-windows-proposed.html).

Same card as the Video settings sheet (videosettings.py): a title with the X, small-caps captions over rounded groups of 60 tall rows, the white pill on whatever has focus. Kodi's own
Subtitle and Audio windows give a script one flat list with no captions, so these are our own windows (IOSSubtitleSettings.xml, IOSAudioSettings.xml), opened and filled by track_pages.py
in the Windows bootstrap add-on (Window properties ts.* and au.*). What Kodi's JSON-RPC and builtins let a script do is all that is here: the volume, the audio and subtitle streams, both
delays, subtitles on or off, and the subtitle download page. Not here, because a script cannot change them: volume amplification, the output device, the subtitle position, "browse for a
file" and "set as default for all media" (they stay in Kodi's own windows).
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
import player
import videosettings as vs

CARD_W, PAD, INNER, ROW, CLOSE = vs.CARD_W, vs.PAD, vs.INNER, vs.ROW, vs.CLOSE
INK = vs.INK
SUBTITLE_FILE, AUDIO_FILE = 'IOSSubtitleSettings.xml', 'IOSAudioSettings.xml'
VOLUME = 9910
SWITCH, STREAM, DELAY, DOWNLOAD = 9920, 9930, 9940, 9950      # the rows of the Subtitle sheet; the Audio sheet uses STREAM and DELAY too
BACK, STREAMS = 9901, 9970            # the sub-page of the stream row: its Back, and the list of streams
STREAM_ROWS = 5                       # that fit the card; more of them scroll
MAIN, SUB = 'String.IsEmpty(Window.Property(page))', '!String.IsEmpty(Window.Property(page))'


def _stay(ident):
    """Left and Right keep the ring on a row. Without this the reach pass points them at the delay row's - and +, and Right on the Subtitles switch changed the delay. A plain
    link to itself is not enough: that pass takes those out as traps."""
    return '<onleft>SetFocus(%d)</onleft><onright>SetFocus(%d)</onright>' % (ident, ident)


def _switch_row(ident, y, label, prop, above, below, first, stay=False):
    """A row with an on/off switch on the right (the property is '1' when on)."""
    hot = vs._focus(ident)
    cold = '!Control.HasFocus(%d)' % ident
    x, w = PAD, INNER
    body = p.surface(x, y, w, ROW, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    if not first:
        body += vs._line(y)
    body += vs._label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', INK, 'left', hot)
    body += vs._label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', p.WHITE, 'left', cold)
    on = 'String.IsEqual(Window.Property(%s),1)' % prop
    off = '!String.IsEqual(Window.Property(%s),1)' % prop
    for state, name in ((on, 'toggle_on.png'), (off, 'toggle_off.png')):
        body += p.image(x + w - 28 - 70, y + (ROW - 32) // 2, 70, 32, p.MEDIA + name, p.WHITE, '<visible>%s</visible>' % state)
    body += vs._button(ident, x, y, w, ROW, vs._nav(above, below) + (_stay(ident) if stay else ''))
    return body


def _action_row(ident, y, label, above, below, first, stay=False):
    hot = vs._focus(ident)
    cold = '!Control.HasFocus(%d)' % ident
    x, w = PAD, INNER
    body = p.surface(x, y, w, ROW, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    if not first:
        body += vs._line(y)
    body += vs._label(x + 28, w - 90, y, ROW, '[B]%s[/B]' % label, 'wd_body', INK, 'left', hot)
    body += vs._label(x + 28, w - 90, y, ROW, '[B]%s[/B]' % label, 'wd_body', p.WHITE, 'left', cold)
    body += p.icon(x + w - 28 - 22, y + (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY)
    body += vs._button(ident, x, y, w, ROW, vs._nav(above, below) + (_stay(ident) if stay else ''))
    return body


def _stream_row(ident, y, label, above, below, prop, first):
    """The stream in use, with the sign that the row opens the list of streams (board player-01, screen 4a)."""
    hot = vs._focus(ident)
    cold = '!Control.HasFocus(%d)' % ident
    x, w = PAD, INNER
    body = p.surface(x, y, w, ROW, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    if not first:
        body += vs._line(y)
    body += vs._label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', INK, 'left', hot)
    body += vs._label(x + 28, 400, y, ROW, '[B]%s[/B]' % label, 'wd_body', p.WHITE, 'left', cold)
    body += vs._label(x + w - 68 - 380, 380, y, ROW, vs._prop(prop), 'wd_body', INK, 'right', hot)
    body += vs._label(x + w - 68 - 380, 380, y, ROW, vs._prop(prop), 'wd_body', p.GREY, 'right', cold)
    body += p.icon(x + w - 28 - 22, y + (ROW - 22) // 2, 22, 'chevron-right.png', p.GREY)
    body += vs._button(ident, x, y, w, ROW, vs._nav(above, below) + _stay(ident))
    return body


def _streams(title):
    """The sub-page: a Back where the X was, the streams with a tick on the one in use. Up from the first row and Down from the last reach Back."""
    body = p.surface(PAD, 38, 56, 56, 'pill_56.png', '2EFFFFFF', 28)
    body += p.surface(PAD, 38, 56, 56, 'pill_56.png', p.WHITE, 28, '<visible>Control.HasFocus(%d)</visible>' % BACK)
    body += p.icon(PAD + 17, 55, 22, 'chevron-left.png', p.WHITE, '<visible>!Control.HasFocus(%d)</visible>' % BACK)
    body += p.icon(PAD + 17, 55, 22, 'chevron-left.png', INK, '<visible>Control.HasFocus(%d)</visible>' % BACK)
    body += vs._button(BACK, PAD, 38, 56, 56, vs._nav(STREAMS, STREAMS))
    body += p.label(PAD + 72, 34, 560, 60, '[B]%s[/B]' % title, 'wd_page', p.WHITE, 'left', '<aligny>center</aligny>')
    for count in range(1, STREAM_ROWS + 1):
        many = 'String.IsEqual(Window.Property(rows),%d)' % count
        body += p.surface(PAD, 118, INNER, count * ROW, 'round_s.png', p.SURFACE2, 26, '<visible>%s</visible>' % many)

    def item(focused):
        row = p.surface(0, 0, INNER, ROW, 'pill_72.png', p.WHITE, 30) if focused else ''
        row += vs._label(28, INNER - 120, 0, ROW, '$INFO[ListItem.Label]', 'wd_body', INK if focused else p.WHITE, 'left')
        return row + p.icon(INNER - 28 - 24, (ROW - 24) // 2, 24, 'check.png', 'FF0A84FF', '<visible>!String.IsEmpty(ListItem.Property(on))</visible>')
    body += ('<control type="list" id="%d"><left>%d</left><top>118</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
             '<onup>%d</onup><ondown>%d</ondown><scrolltime>150</scrolltime><itemlayout width="%d" height="%d">%s</itemlayout>'
             '<focusedlayout width="%d" height="%d">%s</focusedlayout></control>'
             % (STREAMS, PAD, INNER, STREAM_ROWS * ROW, BACK, BACK, INNER, ROW, item(False), INNER, ROW, item(True)))
    return body


def _volume(y, above, below):
    """The slider card: the name and the value on one line, the bar under it, as the Saturation card of the Video sheet. au.step is 0..20 (every 5 percent)."""
    hot, cold = vs._focus(VOLUME), '!Control.HasFocus(%d)' % VOLUME
    body = p.surface(PAD, y, INNER, vs.SAT_H, 'pill_72.png', p.WHITE, 30, '<visible>%s</visible>' % hot)
    body += vs._label(PAD + 28, 400, y + 8, 52, '[B]Volume[/B]', 'wd_body', INK, 'left', hot)
    body += vs._label(PAD + 28, 400, y + 8, 52, '[B]Volume[/B]', 'wd_body', p.WHITE, 'left', cold)
    body += vs._label(PAD + INNER - 28 - 200, 200, y + 8, 52, vs._prop('au.volume'), 'wd_body', INK, 'right', hot)
    body += vs._label(PAD + INNER - 28 - 200, 200, y + 8, 52, vs._prop('au.volume'), 'wd_body', p.GREY, 'right', cold)
    bx, bw, by = PAD + 28, INNER - 56, y + 66
    body += p.image(bx, by, bw, 8, p.MEDIA + 'white.png', '33FFFFFF', '<visible>%s</visible>' % cold)
    body += p.image(bx, by, bw, 8, p.MEDIA + 'white.png', '33000000', '<visible>%s</visible>' % hot)
    for k in range(21):
        at = 'String.IsEqual(Window.Property(au.step),%d)' % k
        x = bx + bw * k // 20
        if k:
            body += p.image(bx, by, x - bx, 8, p.MEDIA + 'white.png', 'FFFFFFFF', '<visible>%s + %s</visible>' % (at, cold))
            body += p.image(bx, by, x - bx, 8, p.MEDIA + 'white.png', 'FF000000', '<visible>%s + %s</visible>' % (at, hot))
        body += p.image(x - 14, by - 10, 28, 28, p.MEDIA + 'dot.png', 'FFFFFFFF', '<visible>%s + %s</visible>' % (at, cold), border=14)
        body += p.image(x - 14, by - 10, 28, 28, p.MEDIA + 'dot.png', 'FF000000', '<visible>%s + %s</visible>' % (at, hot), border=14)
    body += ('<control type="slider" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>40</height><orientation>horizontal</orientation>'
             '<texturesliderbar /><textureslidernib /><textureslidernibfocus /><onup>%d</onup><ondown>%d</ondown></control>' % (VOLUME, bx, by - 16, bw, above, below))
    return body


def _sheet(title, default, parts, height, streams=''):
    body = p.label(PAD + 12, 34, 500, 60, '[B]%s[/B]' % title, 'wd_page', p.WHITE, 'left', '<aligny>center</aligny>')
    cx = CARD_W - PAD - 56
    body += p.surface(cx, 38, 56, 56, 'pill_56.png', '2EFFFFFF', 28)
    body += p.surface(cx, 38, 56, 56, 'pill_56.png', p.WHITE, 28, '<visible>Control.HasFocus(%d)</visible>' % CLOSE)
    body += p.label(cx, 38, 56, 56, '×', 'wd_body', p.WHITE, 'center', '<aligny>center</aligny><visible>!Control.HasFocus(%d)</visible>' % CLOSE)
    body += p.label(cx, 38, 56, 56, '×', 'wd_body', INK, 'center', '<aligny>center</aligny><visible>Control.HasFocus(%d)</visible>' % CLOSE)
    body += parts['close'] + parts['body']
    pages = body
    if streams:        # a sheet with a sub-page (the Customisation pages use this card without one)
        pages = ''.join('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>' % (CARD_W, height, when, what)
                        for when, what in ((MAIN, body), (SUB, _streams(streams))))
    card = ('<control type="group"><centerleft>50%%</centerleft><centertop>50%%</centertop><width>%d</width><height>%d</height>%s%s</control>'
            % (CARD_W, height, p.surface(0, 0, CARD_W, height, 'group.png', p.SURFACE, 72), pages))
    dim = p.image(0, 0, 1920, 1080, p.MEDIA + 'white.png', '73000000')
    page = ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s, desktop track sheet -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation><animation effect="fade" start="100" end="0" time="120">WindowClose</animation>'
            '<controls>%s%s</controls></window>\n' % (p.MARKER, default, dim, card))
    return player.holds(page) if streams else page             # only the sheets over a video stop the controls' hide time


def subtitle_window():
    cap1, card1 = 118, 150
    cap2 = card1 + 3 * ROW + 24
    card2 = cap2 + 34
    height = card2 + ROW + 40
    body = vs._caption(cap1, 'SUBTITLES') + p.surface(PAD, card1, INNER, 3 * ROW, 'round_s.png', p.SURFACE2, 26)
    body += _switch_row(SWITCH, card1, 'Subtitles', 'ts.on', CLOSE, STREAM, True, stay=True)
    body += _stream_row(STREAM, card1 + ROW, 'Subtitle stream', SWITCH, DELAY, 'ts.stream', False)
    body += vs._row(DELAY, card1 + 2 * ROW, 'Subtitle delay', STREAM, DOWNLOAD, 'ts.delay', True, False)
    body += vs._caption(cap2, 'FIND') + p.surface(PAD, card2, INNER, ROW, 'round_s.png', p.SURFACE2, 26)
    body += _action_row(DOWNLOAD, card2, 'Download and apply', DELAY, CLOSE, True, stay=True)
    close = vs._button(CLOSE, CARD_W - PAD - 56, 38, 56, 56, vs._nav(DOWNLOAD, SWITCH))
    return _sheet('Subtitle settings', SWITCH, {'close': close, 'body': body}, height, 'Subtitle stream')


def audio_window():
    cap1, card1 = 118, 150
    cap2 = card1 + vs.SAT_H + 24
    card2 = cap2 + 34
    height = card2 + 2 * ROW + 40
    body = vs._caption(cap1, 'VOLUME') + p.surface(PAD, card1, INNER, vs.SAT_H, 'round_s.png', p.SURFACE2, 26)
    body += _volume(card1, CLOSE, STREAM)
    body += vs._caption(cap2, 'TRACK') + p.surface(PAD, card2, INNER, 2 * ROW, 'round_s.png', p.SURFACE2, 26)
    body += _stream_row(STREAM, card2, 'Audio stream', VOLUME, DELAY, 'au.stream', True)
    body += vs._row(DELAY, card2 + ROW, 'Audio delay', STREAM, CLOSE, 'au.delay', True, False)
    close = vs._button(CLOSE, CARD_W - PAD - 56, 38, 56, 56, vs._nav(DELAY, VOLUME))
    return _sheet('Audio settings', VOLUME, {'close': close, 'body': body}, height, 'Audio stream')


def install(skin):
    done = []
    for name, text in ((SUBTITLE_FILE, subtitle_window()), (AUDIO_FILE, audio_window())):
        target = Path(skin) / '1080i' / name
        if target.is_file() and target.read_text(encoding='utf-8') == text:
            continue
        target.write_text(text, encoding='utf-8')
        done.append(name)
    return done

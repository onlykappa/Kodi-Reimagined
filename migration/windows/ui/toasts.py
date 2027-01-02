"""Windows-only: Kodi's notification window (DialogNotification.xml) drawn as the app's own notification card, for add-ons' messages and ours alike.

Approved boards: 40 Design/windows-notifications-board/toasts.png (2026-12-19) and Boards/v1.2/addon-windows-04-notifications (2026-12-23), whose numbers are used here (a
1920 x 1080 board, so its CSS pixels are the skin's). One card, top right under the header's round buttons; while the player's controls are up it sits under theirs. The kind
comes from the icon Kodi is given: a picture is the add-on's (ADD-ON), Kodi's warning and error icons are the red NEEDS YOU card, none is the bell. Long words wrap and the card
grows. There is no button in it, so it cannot take the focus.

Kodi keeps one notification window and changes its words when the next message comes (each stays at least a second), so a new message takes the old one's place here
by itself: nothing stacks. What the skin cannot do is in toast_watch.py (Windows bootstrap), which reads the hidden text boxes at the foot of this window (TAP_*): it keeps every
message on the Notifications page, finds the add-on's logo, and shows a long message again that had to wait for the player's controls.

Not drawn at all: housekeeping that only gets in the way (PC tester, package #85, a first launch): Magneto's settings clean-up, Elementum's own notes (its problems are drawn)
and Kodi's "Add-on updates available" (the app has its own update check, updater.py).
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.append(str(Path(__file__).resolve().parents[3] / 'scripts'))
import shared_files

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(shared_files.LIB))
import portrait as p
import reimagined_words as words
LANGUAGES = HERE.parent / 'service.kodi.windows.bootstrap/resources/language'      # Windows' own page, wherever it is made

ICON, HEAD, TEXT = ('Control.GetLabel(%d)' % n for n in (400, 401, 402))     # what Kodi fills in
HAS = lambda info, word: 'String.Contains(%s,%s)' % (info, word)
PROBLEM = ' | '.join(HAS(ICON, word) for word in ('triangle-exclamation', 'DefaultIconError', 'DefaultIconWarning'))
# A game alert (sports_reminders.py) comes with no icon: its words say it. "Season" is an episode's alert, whose show may well have Game in its name.
GAME = '%s | %s | %s | [%s + !%s]' % (HAS(ICON, 'icons/flag.png'), HAS(TEXT, 'source is ready'), '[String.StartsWith(%s,Starts in) + %s]' % (TEXT, HAS(TEXT, 'minute')),
                                      HAS(HEAD, 'Game'), HAS(TEXT, 'Season'))


def _game_words():
    """The same reminder lines (sports_reminders.py) in the other languages, so the alert is still known by its words."""
    out = []
    for code in ('es_es', 'fr_fr', 'de_de', 'it_it', 'pt_pt'):
        table = {english: local for _, _, english, local in words.entries(LANGUAGES / ('resource.language.%s/strings.po' % code))}
        out.append(HAS(TEXT, table.get('A source is ready. Tap to play.') or 'source is ready'))
        starts = table.get('Starts in %d minutes.') or ''
        if '%d' in starts:
            out.append('String.StartsWith(%s,%s)' % (TEXT, starts.split('%d')[0].strip()))
    return out


GAME = ' | '.join([GAME] + _game_words())
QUIET = (
    HAS(HEAD, 'Magneto'),
    '[%s + ![%s]]' % (HAS(HEAD, 'Elementum'), PROBLEM),
    HAS(TEXT, 'Elementum daemon'),
    HAS(TEXT, 'updates available'),
    'String.IsEqual(%s,$LOCALIZE[24061])' % TEXT,           # Kodi's own, about our parts too; windows_updates.py tells about the person's add-ons
    'String.IsEqual(%s,$LOCALIZE[24068])' % TEXT,
)
CONDITION = '![%s]' % ' | '.join(QUIET)

CARD_W, CARD_H = 560, 156
CARD_X, CARD_Y = 1920 - 48 - CARD_W, 128     # under the header's round buttons (PC 2026-12-19: at 48 it covered the bell and power)
OSD_X, OSD_Y = 1920 - 90 - CARD_W, 268       # under the player's round buttons, level with their right edge
CONTROLS = 'Window.IsVisible(videoosd)'
MIDDLE = 464                                 # the top of forward 10 on a 16:9 screen (player_osd: centre 520, 112 high); it is lower on a taller one
WATCHING = 'Window.IsActive(fullscreenvideo) + Player.HasVideo'
LOUD = '%s | %s' % (PROBLEM, GAME)           # still shown over a full-screen video
KINDS = (   # (test on the message, eyebrow, tile tint, glyph)
    (PROBLEM, 'NEEDS YOU', 'FF453A', 'triangle-exclamation.png'),
    (HAS(ICON, 'icons/circle-down.png'), 'DOWNLOAD', 'FF9F0A', 'circle-down.png'),
    (HAS(ICON, 'icons/cloud-arrow-up.png'), 'DRIVE', '30D158', 'cloud-arrow-up.png'),
    (GAME, 'KODI REIMAGINED', 'FF9F0A', 'flag.png'),
)
MEDIA, ICONS = 'special://skin/extras/portrait/', 'special://skin/extras/icons/'
SLIDE = 1920 - (CARD_X + CARD_W)             # 1.2 beta 1: no frame of the slide in is past the screen's edge
SURFACE, EDGE = 'FF1C1C1E', 'FF2C2C2E'

# The board's box: 22 all round, the words from 100; eyebrow 26, name 38 a line, 3, words 33 a line
PAD, WORDS_X, HEAD_Y, GAP = 22, 100, 50, 3
WORDS_W = CARD_W - WORDS_X - PAD
HEAD_MIN, TEXT_MIN = 38, CARD_H - HEAD_Y - 38 - GAP - PAD       # one line of each fills the board's 156
HEAD_MAX, TEXT_MAX = 150, 470                                    # four and sixteen lines: far past what a message says, still on the screen
HEAD_FONT, TEXT_FONT, SMALL_FONT = 'wd_v12_row', 'wd_v12_small', 'wd_s_chip'
CAP = 22                                                         # the strip under the words
TALL = 900                                                       # the growing background, drawn up from the card's foot and cut at CUT
CUT = 27                                                         # where the round top ends

TEXTURES = {'toast_tile.png': lambda: p.rounded(60, 60, 16), 'toast_shadow.png': lambda: _shadow()}
SHADOW = 60                                                      # board: box-shadow 0 20px 60px #0009

# What toast_watch.py reads: Kodi gives a script no other way to a message's words
TAP_ICON, TAP_HEAD, TAP_TEXT, HELD, DRAWN = 410, 411, 412, 430, 431
PROBE_HEAD, PROBE_HEAD_2, PROBE_TEXT, PROBE_TEXT_2 = 420, 421, 422, 423
LOGO_FOR, LOGO = 'Window(Home).Property(KodiWindows.ToastFor)', 'Window(Home).Property(KodiWindows.ToastLogo)'


def _shadow():
    def pixel(x, y):
        dx, dy = max(120 - x, x - 120, 0), max(120 - y, y - 120, 0)
        out = max(0.0, 1 - (dx * dx + dy * dy) ** .5 / 120)
        return (255, 255, 255, int(255 * out * out * (3 - 2 * out)))
    return p.png(241, 241, pixel)


def _image(x, y, w, h, texture, colour, extra='', border='', attrs=''):
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s%s colordiffuse="%s">%s</texture>%s</control>'
            % (x, y, w, h, ' border="%s"' % border if border else '', attrs, colour, texture, extra))


def _label(x, y, w, h, text, font, colour, extra=''):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
            '<aligny>center</aligny><label>%s</label>%s</control>' % (x, y, w, h, font, colour, text, extra))


def _words(info, font, colour, low, high):
    """A text box as tall as its words."""
    return ('<control type="textbox"><left>0</left><width>%d</width><height min="%d" max="%d">auto</height><font>%s</font><textcolor>%s</textcolor>'
            '<label>$INFO[%s]</label></control>' % (WORDS_W, low, high, font, colour, info))


def _space(h):
    return '<control type="group"><width>10</width><height>%d</height></control>' % h


def _column(x, y, w, h, body):
    return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap>%s</control>'
            % (x, y, w, h, body))


def _both(head_ink, text_ink):
    return _words(HEAD, HEAD_FONT, head_ink, HEAD_MIN, HEAD_MAX) + _space(GAP) + _words(TEXT, TEXT_FONT, text_ink, TEXT_MIN, TEXT_MAX)


def surface():
    """The rounded card. A skin cannot size a picture by a text, so the part that grows is a column of the same words drawn clear, with the card's foot under them: a tall rounded
    card reaching up from there, cut by the column's top edge under the round top."""
    foot = ('<control type="group"><width>%d</width><height>%d</height>%s%s</control>'
            % (CARD_W, CAP, _image(0, CAP - TALL, CARD_W, TALL, MEDIA + 'r27.png', EDGE, border='27'),
               _image(1, CAP - TALL, CARD_W - 2, TALL - 1, MEDIA + 'r27.png', SURFACE, border='27')))
    return (_image(-SHADOW, 20 - SHADOW, CARD_W + 2 * SHADOW, CARD_H + 2 * SHADOW, MEDIA + 'toast_shadow.png', '99000000', border='120') +
            _image(0, 0, CARD_W, CARD_H, MEDIA + 'r27.png', EDGE, border='27') +
            _image(1, 1, CARD_W - 2, CARD_H - 2, MEDIA + 'r27.png', SURFACE, border='27') +
            _column(0, CUT, CARD_W, TALL - CUT, _space(HEAD_Y - CUT) + _both('00FFFFFF', '00FFFFFF') + foot))


def card():
    """The toast card's controls (inside its group)."""
    seen = lambda cond: '<visible>%s</visible>' % cond
    keep = '<aspectratio>keep</aspectratio>'
    out = surface()
    other = '![%s]' % ' | '.join('[%s]' % k[0] for k in KINDS)
    for test, eyebrow, tint, glyph in KINDS:
        # one message, one kind: a problem is never also a game
        cond = seen(test if test == PROBLEM else '[%s] + ![%s]' % (test, PROBLEM))
        out += _image(PAD, PAD, 60, 60, MEDIA + 'toast_tile.png', '33' + tint, cond) + _image(24, 24, 56, 56, ICONS + glyph, 'FF' + tint, cond + keep)
        out += _label(WORDS_X, PAD, 300, 26, eyebrow, SMALL_FONT, '99EBEBF5', cond)
    none = '[String.StartsWith(%s,Default) | String.IsEmpty(%s)]' % (ICON, ICON)
    found = '[String.IsEqual(%s,%s) + !String.IsEmpty(%s)]' % (HEAD, LOGO_FOR, LOGO)
    picture = lambda info, cond: _image(PAD, PAD, 60, 60, '$INFO[%s]' % info, 'FFFFFFFF', seen(cond) + '<aspectratio>scale</aspectratio>',
                                        attrs=' diffuse="%stoast_tile.png" fallback="%sbell.png"' % (MEDIA, ICONS))
    sent, logo, bell = ('%s + %s' % (other, c) for c in ('!' + none, '%s + %s' % (none, found), '%s + !%s' % (none, found)))
    out += _image(PAD, PAD, 60, 60, MEDIA + 'toast_tile.png', 'FF2C2C2E', seen(other))
    out += picture(ICON, sent) + picture(LOGO, logo) + _image(24, 24, 56, 56, ICONS + 'bell.png', 'FFFFFFFF', seen(bell) + keep)
    # a picture of the app's own (a glyph of the skin) is not an add-on's
    ours = '[%s | %s]' % (HAS(ICON, 'special://skin/'), HAS(ICON, 'service.kodi.'))
    out += _label(WORDS_X, PAD, 300, 26, 'ADD-ON', SMALL_FONT, '99EBEBF5', seen('[%s + !%s] | [%s]' % (sent, ours, logo)))
    out += _label(WORDS_X, PAD, 300, 26, 'KODI REIMAGINED', SMALL_FONT, '99EBEBF5', seen('[%s + %s] | [%s]' % (sent, ours, bell)))
    out += _label(CARD_W - PAD - 100, PAD, 100, 26, 'now', SMALL_FONT, '99EBEBF5', '<align>right</align>')
    return out + _column(WORDS_X, HEAD_Y, WORDS_W, TALL, _both('FFFFFFFF', 'FFAEAEB2'))


def _more(ident):
    return 'Container(%d).HasNext' % ident


# Under the player's round buttons there is room for one line of a name and two of words, or two and one; more would reach forward 10, so it waits for the controls to go
LONG = '[%s | %s | [%s + %s]]' % (_more(PROBE_TEXT_2), _more(PROBE_HEAD_2), _more(PROBE_HEAD), _more(PROBE_TEXT))
ALLOWED = '%s + [![%s] | %s]' % (CONDITION, WATCHING, LOUD)
WAITING = '%s + %s + %s' % (WATCHING, CONTROLS, LONG)


def behind():
    """Clear text boxes, always there while the window is: the words for toast_watch.py, and the four that tell how many lines they take."""
    def box(ident, info, w, h, font):
        return ('<control type="textbox" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><font>%s</font><textcolor>00FFFFFF</textcolor>'
                '<label>$INFO[%s]</label></control>' % (ident, w, h, font, info))

    def mark(ident, cond):
        return ('<control type="image" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><texture colordiffuse="00FFFFFF">%swhite.png</texture>'
                '<visible>%s</visible></control>' % (ident, MEDIA, cond))
    return (box(TAP_ICON, ICON, 1800, 40, TEXT_FONT) + box(TAP_HEAD, HEAD, 1800, 40, TEXT_FONT) + box(TAP_TEXT, TEXT, 1800, 40, TEXT_FONT) +
            box(PROBE_HEAD, HEAD, WORDS_W, 40, HEAD_FONT) + box(PROBE_HEAD_2, HEAD, WORDS_W, 78, HEAD_FONT) +
            box(PROBE_TEXT, TEXT, WORDS_W, 34, TEXT_FONT) + box(PROBE_TEXT_2, TEXT, WORDS_W, 66, TEXT_FONT) +
            mark(HELD, '%s + [%s] + %s' % (CONDITION, LOUD, WAITING)) + mark(DRAWN, '%s + ![%s]' % (ALLOWED, WAITING)))


def window():
    """The whole Windows DialogNotification.xml: the card, hidden for the quiet messages and, over a full-screen video, for all but problems and games."""
    group = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
             '<animation effect="slide" start="%d,0" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
             '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'
             '<animation effect="slide" start="0,0" end="%d,0" time="220" tween="cubic" easing="in">WindowClose</animation>'
             '<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>'
             '<animation effect="slide" start="0,0" end="%d,%d" time="220" tween="cubic" easing="inout" condition="%s">Conditional</animation>'
             '%s<visible>%s + ![%s]</visible></control>'
             % (CARD_X, CARD_Y, CARD_W, CARD_H, SLIDE, SLIDE, OSD_X - CARD_X, OSD_Y - CARD_Y, '%s + %s' % (WATCHING, CONTROLS), card(), ALLOWED, WAITING))
    hidden = ''.join('<control type="%s" id="%d"><width>1</width><height>1</height><visible>false</visible></control>' % (t, i) for t, i in (('image', 400), ('label', 401), ('label', 402)))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows notification card (approved boards, 2026-12-19 and 2026-12-23) -->\n<window type="dialog"><zorder>1000</zorder><controls>%s%s%s</controls></window>\n' % (group, behind(), hidden)


def place(page_xml):
    root = ET.fromstring(page_xml)
    controls = root.find('controls')
    group = next((c for c in controls.findall('control') if c.get('type') == 'group'), None)
    if group is None:
        raise ValueError('The notification dialog has no banner group')
    if group.find('visible') is None:
        ET.SubElement(group, 'visible').text = CONDITION
    return ET.tostring(root, encoding='unicode')


def install(skin):
    target = Path(skin) / '1080i' / 'DialogNotification.xml'
    if not target.is_file():
        return []
    media = Path(skin) / 'extras/portrait'
    for name, draw in TEXTURES.items():
        if not (media / name).is_file():
            media.mkdir(parents=True, exist_ok=True)
            (media / name).write_bytes(draw())
    text = window()
    if target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return ['DialogNotification.xml']

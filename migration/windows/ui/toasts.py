"""Windows-only: the toast card (approved board 2026-12-19, see window()), and toasts that only get in the way are not drawn.

PC tester, package #85, a first launch: "Magneto Module: Error cleaning Settings.xml. Old settings.xml files restored", "Elementum daemon has started" and
"Add-on updates available" popped up over the header tabs. The first two are Elementum's own housekeeping and the third is Kodi's: the app has its own update check
(updater.py). The toast window is the shared banner (heading in control 401, text in 402); here its drawn group is hidden for exactly these messages. Every other toast,
including errors and the app's own, is drawn as before.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

QUIET = (
    'String.Contains(Control.GetLabel(401),Magneto)',
    'String.Contains(Control.GetLabel(401),Elementum)',
    'String.Contains(Control.GetLabel(402),Elementum daemon)',
    'String.Contains(Control.GetLabel(402),updates available)',
)
CONDITION = '![%s]' % ' | '.join(QUIET)


# Owner approved 2026-12-19 (40 Design/windows-notifications-board/toasts.png): the toast is a card at the top right, not a banner across the top. A coloured tile
# with the kind's glyph, an eyebrow naming the kind (KODI REIMAGINED, DOWNLOAD, DRIVE, NEEDS YOU), the heading, the text and "now". Kodi shows one at a time and
# queues the rest. While a video plays full screen only problems and game alerts show (the rest are kept on the Notifications page). The kind travels in the icon
# Kodi is given (notices.toast picks it); Kodi's own warning and error icons are problems.
CARD_X, CARD_Y, CARD_W, CARD_H = 1920 - 48 - 560, 128, 560, 156     # under the header's round buttons (PC 2026-12-19: at 48 it covered the bell and power)
KINDS = (   # (test on the icon, eyebrow, tile tint, glyph)
    ('String.Contains(Control.GetLabel(400),triangle-exclamation) | String.Contains(Control.GetLabel(400),Error) | String.Contains(Control.GetLabel(400),Warning)',
     'NEEDS YOU', 'FF453A', 'triangle-exclamation.png'),
    ('String.Contains(Control.GetLabel(400),circle-down)', 'DOWNLOAD', 'FF9F0A', 'circle-down.png'),
    ('String.Contains(Control.GetLabel(400),cloud-arrow-up)', 'DRIVE', '30D158', 'cloud-arrow-up.png'),
    ('String.Contains(Control.GetLabel(400),flag)', 'KODI REIMAGINED', 'FF9F0A', 'flag.png'),
)
LOUD = '%s | %s | String.Contains(Control.GetLabel(401),Game)' % (KINDS[0][0], KINDS[3][0])     # still shown over a full-screen video
WATCHING = 'Window.IsActive(fullscreenvideo) + Player.HasVideo'
MEDIA, ICONS = 'special://skin/extras/portrait/', 'special://skin/extras/icons/'
# 1.2 beta 1: "Add-on installed" was seen cut off at the right edge. The card slid in from 620 off the screen, so any moment of its slide showed it cut;
# it now comes in from its own right margin with the fade, and no frame of it is past the edge
SLIDE = 1920 - (CARD_X + CARD_W)


def card():
    """The toast card's controls (inside its group)."""
    def image(x, y, w, h, texture, colour, extra='', border=''):
        return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s</texture>%s</control>'
                % (x, y, w, h, ' border="%s"' % border if border else '', colour, texture, extra))

    def label(x, y, w, h, text, font, colour, extra=''):
        return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor>'
                '<aligny>center</aligny><label>%s</label>%s</control>' % (x, y, w, h, font, colour, text, extra))
    out = image(0, 0, CARD_W, CARD_H, MEDIA + 'r27.png', 'F21C1C1E', border='27')      # the board's rounded card (group.png drew a pill at this height)
    other = '![%s]' % ' | '.join('[%s]' % k[0] for k in KINDS)
    for test, eyebrow, tint, glyph in KINDS:
        cond = '<visible>%s</visible>' % test
        out += image(22, 22, 60, 60, MEDIA + 'r21.png', '33' + tint, cond, '16') + image(24, 24, 56, 56, ICONS + glyph, 'FF' + tint, cond + '<aspectratio>keep</aspectratio>')
        out += label(100, 20, 300, 26, eyebrow, 'wd_s_sub', '99EBEBF5', cond)
    cond = '<visible>%s</visible>' % other
    out += image(22, 22, 60, 60, MEDIA + 'r21.png', 'FF2C2C2E', cond, '16') + image(22, 22, 60, 60, '$INFO[Control.GetLabel(400)]', 'FFFFFFFF',
                                                                                   '<visible>%s + !String.StartsWith(Control.GetLabel(400),Default) + !String.IsEmpty(Control.GetLabel(400))</visible><aspectratio>keep</aspectratio>' % other)
    out += image(24, 24, 56, 56, ICONS + 'bell.png', 'FFFFFFFF', '<visible>%s + [String.StartsWith(Control.GetLabel(400),Default) | String.IsEmpty(Control.GetLabel(400))]</visible><aspectratio>keep</aspectratio>' % other)
    out += label(100, 20, 300, 26, 'KODI REIMAGINED', 'wd_s_sub', '99EBEBF5', cond)
    out += label(CARD_W - 22 - 100, 20, 100, 26, 'now', 'wd_s_sub', '99EBEBF5', '<align>right</align>')
    out += label(100, 48, CARD_W - 122, 40, '$INFO[Control.GetLabel(401)]', 'wd_s_label', 'FFFFFFFF', '<scroll>false</scroll>')
    out += ('<control type="textbox"><left>100</left><top>92</top><width>%d</width><height>52</height><font>wd_caption</font><textcolor>FFAEAEB2</textcolor>'
            '<label>$INFO[Control.GetLabel(402)]</label></control>' % (CARD_W - 122))
    return out


def window():
    """The whole Windows DialogNotification.xml: the card, hidden for the quiet messages and, over a full-screen video, for all but problems and games."""
    shown = '%s + [!%s | %s]' % (CONDITION, WATCHING.join(('[', ']')), LOUD.join(('[', ']')))
    group = ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
             '<animation effect="slide" start="%d,0" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
             '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>'
             '<animation effect="slide" start="0,0" end="%d,0" time="220" tween="cubic" easing="in">WindowClose</animation>'
             '<animation effect="fade" start="100" end="0" time="200">WindowClose</animation>%s<visible>%s</visible></control>'
             % (CARD_X, CARD_Y, CARD_W, CARD_H, SLIDE, SLIDE, card(), shown))
    hidden = ''.join('<control type="%s" id="%d"><width>1</width><height>1</height><visible>false</visible></control>' % (t, i) for t, i in (('image', 400), ('label', 401), ('label', 402)))
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Windows toast card (approved board, 2026-12-19) -->\n<window type="dialog"><zorder>1000</zorder><controls>%s%s</controls></window>\n' % (group, hidden)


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
    text = window()
    if target.read_text(encoding='utf-8') == text:
        return []
    target.write_text(text, encoding='utf-8')
    return ['DialogNotification.xml']

"""Windows-only placement of the phone's long-press menu (approved board 07, docs/design/fuse-windows-mockups.html).

The phone draws the menu on a 1080 x 2090 screen: the page dims, the pressed item is lifted as a card and a rounded menu
(name on the left, glyph on the right, hairlines, destructive rows in red) opens under it. On the PC the same window was
Fuse's stock 17-item box, which is not the approved design. The phone's window is placed, unchanged, as one centred
column scaled to the screen height; the dim and a click outside the menu cover the whole screen. Control ids, variables,
actions and the rows Kodi fills (list 996, button 1000) stay the shared window's, so nothing that opens or reads it changes.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reimagined_wordsui import X
import portrait as p

CANVAS = (1920, 1080)
PORTRAIT = (1080, 2090)
PAGE = 'DialogContextMenu.xml'
MEDIA = 'special://skin/extras/portrait/'
BACKDROP = '9099'


# The menu opens to the right of the pressed item, to its left when there is no room on the right (rows of posters are 257 apart from x = 72, cards 360 apart).
# The page cannot be asked from this dialog, so the row (Portrait.MenuRow / MenuWide) and the service (Portrait.MenuSlot, the item's place across the row) leave it in Home properties.
MENU_LEFT = (CANVAS[0] - PORTRAIT[0]) // 2 + 0       # placeholder, the real left is the column group's own (centred) left
MENU_W = 472 + 24                                     # the scaled menu's width plus a gap
PITCH = {0: (257, 234), 1: (360, 336)}               # home.LOOK: item pitch and drawn width for posters (0) and cards (1)


def beside_the_item():
    """One conditional slide per (row kind, slot): the centred menu moves so its left edge is the item's right edge + 24, or so its right edge is the item's left edge - 24."""
    out = []
    centred_left = 724                                # where the scaled menu sits with no slide (rig, 1920 x 1080)
    for wide, (pitch, width) in PITCH.items():
        for slot in range(0, 7):
            left = 72 + pitch * slot
            target = left + width + 24
            if target + 472 > CANVAS[0] - 24:
                target = left - 24 - 472
            dx = round((target - centred_left) / (CANVAS[1] / float(PORTRAIT[1])))     # the slide runs inside the column's zoom, so it is in the phone page's units
            out.append(ET.fromstring('<animation effect="slide" end="%d,0" time="0" condition="String.IsEqual(Window(Home).Property(Portrait.MenuWide),%d) + String.IsEqual(Window(Home).Property(Portrait.MenuSlot),%d)">Conditional</animation>' % (dx, wide, slot)))
    # An episode row (Windows show page): the menu opens in the right half beside the row, whatever the row.
    target = 1180
    dx = round((target - centred_left) / (CANVAS[1] / float(PORTRAIT[1])))
    out.append(ET.fromstring('<animation effect="slide" end="%d,0" time="0" condition="String.IsEqual(Window(Home).Property(Portrait.MenuWide),2)">Conditional</animation>' % dx))
    return out


SHOW = 'String.IsEqual(Window(Home).Property(Portrait.MenuShow),1)'
ROWS = 15


# The phone picks a row's glyph and its red by English words in the row ("Remove", "Mark as watched"). In another language those words are not there, so on the PC each row
# is also compared with the text it has now: Kodi's own rows by their Kodi string number (21.3), the app's rows by our word list. Those texts sit in labels off the screen
# (known_labels), because a text put straight into a condition breaks it when it holds a bracket, a plus or a comma. What a known row gets follows from its English text by
# the phone's own rule, so English is as it was; a row that is not known (another add-on's own text) keeps the general glyph.
KODI_ROWS = {5: 'Settings', 117: 'Delete', 118: 'Rename', 208: 'Play', 646: 'Remove from library', 827: 'Delete reminder', 10004: 'Settings', 10008: 'Play next',
             12021: 'Play from beginning', 13332: 'Move up', 13333: 'Move down', 13347: 'Queue item', 13349: 'Scan for new content', 13362: 'Continue watching',
             13412: 'Play from here', 13434: 'Play only this', 13511: 'Choose art', 14076: 'Add to favourites', 14077: 'Remove from favourites', 15015: 'Remove',
             15213: 'Play using...', 15216: 'Play in party mode', 16103: 'Mark as watched', 16104: 'Mark as unwatched', 16106: 'Manage...', 19033: 'Information',
             19047: 'Programme information', 19053: 'Recording information', 19060: 'Delete timer', 19061: 'Add timer', 19190: 'Play programme', 19291: 'Delete permanently',
             19295: 'Delete timer rule', 19327: 'Delete watched', 19353: 'Play programmes from here', 19354: 'Play only this programme', 19687: 'Play recording',
             20019: 'Choose thumbnail', 20324: 'Play part...', 20333: 'Set content', 20398: 'Play song', 20442: 'Change content', 20444: 'Add to library', 21845: 'Scan to library',
             22082: 'More...', 24021: 'Disable', 24022: 'Enable', 24034: 'Check for updates', 37015: 'Browse into', 38209: 'Reset resume position',
             40209: 'Play version using...', 40221: 'Choose version'}
OUR_ROWS = ('Remove', 'Remove from Continue Watching', 'Refresh Library', 'Choose source')        # the watch add-on's rows, already in the chosen language
# The app's rows that Kodi reads from an add-on's description, where they are only in English: (how it is compared, what the row is or begins with, the word shown).
ENGLISH_ROWS = (('IsEqual', 'Download', 'Download'), ('IsEqual', 'Choose source', 'Choose source'), ('StartsWith', 'Play in Japanese', 'Play in Japanese (English subtitles)'))
KNOWN = [('$LOCALIZE[%d]' % number, english) for number, english in KODI_ROWS.items()] + [(X(word), word) for word in OUR_ROWS]
KNOWN_LABEL = 9850                                    # the first of their labels; one after another in the order of KNOWN
FROM_BEGINNING = KNOWN_LABEL + list(KODI_ROWS).index(12021)


def glyph(english):
    """The phone's rule (portrait.CTX_ICONS): the first word the row contains, whatever its capitals."""
    return next((name for word, name in p.CTX_ICONS if word.lower() in english.lower()), 'ellipsis.png')


def destructive(english):
    return any(word.lower() in english.lower() for word in p.CTX_RED)


def same(row, number):
    return 'String.IsEqual(Control.GetLabel(%d),Control.GetLabel(%d))' % (row, number)


def known_labels():
    """The texts the rows are compared with, off the screen: nothing of them is ever seen."""
    return ET.fromstring('<control type="group"><left>-3000</left><top>0</top><width>10</width><height>10</height>%s</control>' % ''.join(
        '<control type="label" id="%d"><width>10</width><height>10</height><font>p_body</font><textcolor>00FFFFFF</textcolor><scroll>false</scroll><label>%s</label></control>'
        % (KNOWN_LABEL + n, text) for n, (text, _english) in enumerate(KNOWN)))


def red(row, old):
    """The phone's "is this row destructive" with the known ones added, still one bracket."""
    return old[:-1] + ''.join(' | ' + same(row, KNOWN_LABEL + n) for n, (_text, english) in enumerate(KNOWN) if destructive(english)) + ']'


def phone_red(row):
    return '[%s]' % ' | '.join('String.Contains(Control.GetLabel(%d),%s)' % (row, word) for word in p.CTX_RED)


def in_every_language(xml):
    """The placed menu with the texts to compare with, and its red rows red whatever the language."""
    for row in range(1001, 1001 + ROWS):
        if phone_red(row) not in xml:
            raise ValueError('The menu no longer asks for Remove and Delete the way portrait.context_menu did')
        xml = xml.replace(phone_red(row), red(row, phone_red(row)))
    root = ET.fromstring(xml)
    root.find('controls').insert(0, known_labels())
    return ET.tostring(root, encoding='unicode')


def variables():
    """Kodi lists "Details" (its Information row) for a show too, and no skin setting removes a row Kodi lists. For a show the row reads Episodes with the TV glyph instead
    (it opens the show page, as a click does), so a show has no "Details" in its menu; every other row is the phone's own (`Portrait_Ctx_Label_n` / `_Icon_n`)."""
    groups = {}
    for n, (_text, english) in enumerate(KNOWN):
        groups.setdefault((not destructive(english), glyph(english)), []).append(KNOWN_LABEL + n)       # a text two rows share counts as the destructive one
    out = ''
    for i in range(ROWS):
        row = 1001 + i
        details = 'String.IsEqual(Control.GetLabel(%d),$LOCALIZE[19033])' % row
        out += ('<variable name="Windows_Ctx_Label_%d"><value condition="%s + %s">%s</value><value condition="%s">%s</value>' % (i, details, SHOW, 'Episodes', details, 'Details') +            # both are put into the chosen language with the whole page (translate_page)
                ''.join('<value condition="String.%s(Control.GetLabel(%d),%s)">%s</value>' % (how, row, text, X(word)) for how, text, word in ENGLISH_ROWS) +
                '<value>$VAR[Portrait_Ctx_Label_%d]</value></variable>' % i +
                '<variable name="Windows_Ctx_Icon_%d"><value condition="%s + %s">special://skin/extras/icons/tv.png</value>' % (i, details, SHOW) +
                ''.join('<value condition="%s">%s%s</value>' % (' | '.join(same(row, number) for number in numbers), p.ICONS, name)
                        for (_harmless, name), numbers in sorted(groups.items(), key=lambda g: g[0][0])) +
                # "Resume from 12:34" has a time in it. Kodi puts it right above "Play from beginning", and only there.
                '<value condition="%s">%s%s</value>' % (same(row + 1, FROM_BEGINNING), p.ICONS, glyph('Resume from')) +
                '<value>$VAR[Portrait_Ctx_Icon_%d]</value></variable>' % i)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<includes>%s</includes>\n' % out


def ours():
    """On an add-on that comes with the app Kodi's menu offers little but Disable, and it is always on (Sir, 2026-12-23): no menu opens there. Its page has Open and Configure."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('windows_menu_addons', Path(__file__).resolve().parents[1] / 'service.kodi.windows.bootstrap/addons_data.py')
    data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(data)
    return 'Window.IsActive(addonbrowser) + [%s]' % ' | '.join('String.IsEqual(Container.ListItem.Property(Addon.ID),%s)' % i for i in data.BUILT_IN)


def wrap(xml):
    xml = xml.replace('colordiffuse="F52C2C2E"', 'colordiffuse="FF2C2C2E"')   # PC build 88: the episode text showed through the menu
    xml = xml.replace('$VAR[Portrait_Ctx_Label_', '$VAR[Windows_Ctx_Label_').replace('$VAR[Portrait_Ctx_Icon_', '$VAR[Windows_Ctx_Icon_')
    root = ET.fromstring(xml)
    controls = root.find('controls')
    if controls is None:
        raise ValueError('Window has no controls')
    kids = list(controls)
    backdrop = next((c for c in kids if c.get('id') == BACKDROP), None)
    if backdrop is None:
        raise ValueError('The phone menu has no backdrop button')
    scale = CANVAS[1] / float(PORTRAIT[1])
    column = ET.Element('control', {'type': 'group'})
    for tag, value in (('left', (CANVAS[0] - PORTRAIT[0]) // 2), ('top', 0), ('width', PORTRAIT[0]), ('height', PORTRAIT[1])):
        ET.SubElement(column, tag).text = str(value)
    ET.SubElement(column, 'animation', {'effect': 'zoom', 'start': '%.2f' % (scale * 100), 'end': '%.2f' % (scale * 100),
                                        'time': '0', 'center': '%d,0' % (CANVAS[0] // 2), 'condition': 'true'}).text = 'Conditional'
    for node in kids:
        if node.get('id') == BACKDROP or (node.get('type') == 'image' and node.findtext('width') == str(PORTRAIT[0])
                                          and node.findtext('height') == str(PORTRAIT[1])):
            continue                                              # the phone-sized dim and backdrop are redrawn at screen size
        controls.remove(node)
        column.append(node)
    for node in kids:
        if node in list(controls):
            controls.remove(node)
    # No dim over the page: the pressed poster keeps its colours and its white rim (PC test: "the poster shouldn't be dimmed"). The menu is its own dark card.
    for animation in beside_the_item():
        column.append(animation)
    scrim = ET.fromstring('<control type="button" id="%s"><left>0</left><top>0</top><width>%d</width><height>%d</height>'
                          '<texturefocus /><texturenofocus /><onclick>Dialog.Close(contextmenu)</onclick>'
                          '<onfocus>SetFocus(996)</onfocus></control>' % (BACKDROP, CANVAS[0], CANVAS[1]))
    controls.extend([scrim, column])
    kept = ours()
    close = ET.Element('onload', {'condition': kept})
    close.text = 'Dialog.Close(contextmenu,true)'
    root.insert(0, close)
    for control in (scrim, column):
        ET.SubElement(control, 'visible').text = '![%s]' % kept
    return ET.tostring(root, encoding='unicode')


def install(skin):
    skin = Path(skin)
    source, landscape = skin / 'portrait' / PAGE, skin / '1080i'
    if not source.is_file() or not landscape.is_dir():
        raise ValueError('Stage the generated application skin first')
    (landscape / PAGE).write_text(in_every_language(wrap(source.read_text(encoding='utf-8'))), encoding='utf-8')
    (landscape / 'Includes_WindowsMenu.xml').write_text(variables(), encoding='utf-8')
    includes = ET.parse(landscape / 'Includes.xml')
    root = includes.getroot()
    if not any(n.tag == 'include' and n.get('file') == 'Includes_WindowsMenu.xml' for n in root):
        root.insert(0, ET.Element('include', {'file': 'Includes_WindowsMenu.xml'}))
        includes.write(landscape / 'Includes.xml', encoding='utf-8', xml_declaration=True)
    return [PAGE]

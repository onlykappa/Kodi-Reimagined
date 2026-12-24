"""Windows-only landscape placement for existing portrait pages (interim, not a desktop redesign).

Portrait custom windows live only in the skin's `portrait` resolution folder, so Kodi in landscape says
"XML File for Window is missing". This copies a page into the landscape `1080i` folder inside one group,
centred on the 1920x1080 canvas at the page's own width (1080 units). Control IDs, window properties,
fonts and geometry stay exactly the shared page's, so the shared script that fills it (which moves and
sizes controls by absolute number, relative to their group) keeps working unchanged. Nothing is scaled.

What it is not: a two-column desktop layout. Pages that need one get their own generator later.
Compatible with the shared generators; never edits them or the portrait folder.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

CANVAS = (1920, 1080)
COLUMN = 1080
LEFT = (CANVAS[0] - COLUMN) // 2
BLACK = 'special://skin/extras/portrait/white.png'


PORTRAIT_HEIGHT = 2090


def wrap(xml, fit=False, heights=None, top=None):
    """The portrait window XML placed in a centred column over a full-canvas black backdrop.

    fit: draw the whole 1080x2090 page scaled to the canvas height (a dialog that is one picture, such as the
    Stream / Download page); its outside-tap button 9812 is stretched to cover the whole screen.
    heights: {control id: height} for scrolling containers that must not be taller than the screen.
    top: the control (Play) that takes focus a second after the page opens, so the page starts at its top."""
    root = ET.fromstring(xml)
    controls = root.find('controls')
    if controls is None:
        raise ValueError('Window has no controls')
    if top:
        # Kodi puts first focus on the episode list, which scrolls the header out of sight. A second after the page
        # opens (asked sooner, the move raced the page's own first focus) Play takes the focus. On a page where that
        # control is hidden (a grid, a plain list) the move does nothing.
        root.insert(0, ET.fromstring('<onload>AlarmClock(KodiWindowsTop,RunScript(service.kodi.windows.bootstrap,showfocus,%d),00:01,silent)</onload>' % top))
    for ident, height in (heights or {}).items():
        for node in root.iter('control'):
            if node.get('id') == str(ident):
                if node.find('height') is None:      # a grouplist sized by `bottom`: give it a height instead
                    bottom = node.find('bottom')
                    if bottom is not None:
                        node.remove(bottom)
                    ET.SubElement(node, 'height')
                node.find('height').text = str(height)
    children = list(controls)
    for child in children:
        controls.remove(child)
    backdrop = ET.fromstring('<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height>'
                             '<texture colordiffuse="FF000000">%s</texture></control>' % (CANVAS[0], CANVAS[1], BLACK))
    column = ET.fromstring('<control type="group"><left>%d</left><top>0</top><width>%d</width><height>%d</height></control>'
                           % (LEFT, COLUMN, CANVAS[1]))
    column.extend(children)
    if fit:
        scale = CANVAS[1] * 100.0 / PORTRAIT_HEIGHT
        column.append(ET.fromstring('<animation effect="zoom" start="%.2f" end="%.2f" time="0" center="%d,0" condition="true">Conditional</animation>'
                                    % (scale, scale, CANVAS[0] // 2)))
        factor = PORTRAIT_HEIGHT / float(CANVAS[1])
        for node in column.iter('control'):
            if node.get('id') == '9812':       # the shared page's "outside the card" button
                for tag, value in (('left', -(CANVAS[0] // 2) * factor - LEFT + CANVAS[0] // 2), ('top', 0),
                                   ('width', CANVAS[0] * factor), ('height', PORTRAIT_HEIGHT)):
                    node.find(tag).text = str(int(value))
    controls.extend([backdrop, column])
    return ET.tostring(root, encoding='unicode')


def control_ids(xml):
    return [int(c.get('id')) for c in ET.fromstring(xml).iter('control') if c.get('id')]


def portrait_fonts(font_xml):
    """The portrait fontset's p_* fonts (name, filename, size) from the skin's portrait Font.xml text."""
    out = []
    for font in ET.fromstring(font_xml).iter('font'):
        name = font.findtext('name') or ''
        if name.startswith('p_'):
            out.append((name, font.findtext('filename'), font.findtext('size')))
    return out


def add_fonts(target, fonts):
    """Append missing p_* fonts to every fontset of the landscape Font.xml; idempotent."""
    tree = ET.parse(target)
    for fontset in tree.getroot().findall('fontset'):
        have = {(f.findtext('name') or '') for f in fontset.findall('font')}
        for name, filename, size in fonts:
            if name in have:
                continue
            font = ET.SubElement(fontset, 'font')
            for key, value in (('name', name), ('filename', filename), ('size', size)):
                ET.SubElement(font, key).text = value
    tree.write(target, encoding='utf-8', xml_declaration=True)


# Page -> placement options. Grows page by page, each with a rig render.
# Account and settings pages the Settings home opens (interim centred column, same ids and scripts as the shared pages).
ACCOUNT_PAGES = ('IOSDriveAccounts.xml', 'IOSDriveAccount.xml', 'IOSProviders.xml', 'IOSProvider.xml', 'IOSHowSteps.xml',
                 'IOSFavourites.xml', 'IOSFavManage.xml', 'IOSFavPick.xml')
# Kodi's own windows the app redraws (Add-ons, Event log, System information, File manager): Windows kept Fuse's stock ones, whose side menu is drawn over the phone page's list
# (PC build 90: two lists on top of each other). They take the same interim column and then the full-width pass; the approved desktop designs replace them later.
KODI_WINDOWS = ('SettingsSystemInfo.xml',)
# IOSLibraryItem (PC #119 T103-T108): the download sheet's Pause / Cancel capsules sit at the bottom of the 2090-high phone sheet, off a 1080 screen, so it is drawn whole at 52 %.
PAGES = {**{name: {} for name in ACCOUNT_PAGES}, **{name: {} for name in KODI_WINDOWS},
         'IOSLibraryItem.xml': {'fit': True},
         # Library manager (PC #122: only the top of the first row showed at the screen's bottom edge, no key or pointer reached a row): the whole 2090 page at 52 %, its list 450 to the page end.
         'IOSLibraryFiles.xml': {'fit': True, 'heights': {9300: PORTRAIT_HEIGHT - 450}},
         'MyVideoNav.xml': {'heights': {9900: CANVAS[1], 60: CANVAS[1], 52: CANVAS[1]}, 'top': 9002}}   # show tap: seasons and episodes


def install(skin, pages=PAGES):
    """Place the generated portrait pages beside the landscape ones. The portrait folder is read only."""
    skin = Path(skin)
    portrait, landscape = skin / 'portrait', skin / '1080i'
    if not portrait.is_dir() or not landscape.is_dir():
        raise ValueError('Stage the generated application skin first')
    add_fonts(landscape / 'Font.xml', portrait_fonts((portrait / 'Font.xml').read_text(encoding='utf-8')))
    done = []
    pages = pages if isinstance(pages, dict) else {name: {} for name in pages}
    if pages is PAGES:
        # Every other generated app page (Live, Sports, sign-in, notices, queue ...) gets the interim centred column too, so none
        # says "XML File for Window is missing" in landscape. Desktop redraws replace these one by one (they run after this).
        pages = {**{path.name: {} for path in sorted(portrait.glob('IOS*.xml'))}, **pages}
    for name in pages:
        source = portrait / name
        if not source.is_file():
            raise ValueError('Generated page is missing: ' + name)
        (landscape / name).write_text(wrap(source.read_text(encoding='utf-8'), **dict(pages[name])), encoding='utf-8')
        done.append(name)
    return done

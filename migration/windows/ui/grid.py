"""Windows-only desktop poster grid for the shared MyVideoNav page (Movies, TV, Library, search results).

The shared page draws its movie / TV grid (panel 53) three posters wide for a phone. On the desktop canvas it is a seven-wide grid of
the same poster items (every shared indicator, label and visible condition kept, sizes scaled to 3/4) with the title under each
poster in the desktop font (a whole title on up to three lines, never "..."), the heading in the desktop title font at the left edge,
and the refresh and bell buttons at the right edge. Runs after show.place on the column-placed page; ids and actions are untouched.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import focusring
COLUMN = 420            # column.py's left edge of the centred page group
SCALE = 0.75
SIDE = 72
CANVAS = 1920
POSTER = (231, 346)
ITEM = (253, 440)
CORNER = 20             # poster_mask.png's corner at this size
TOP = 190
BAR_CENTRE = 70         # the back arrow and the heading share this line on every desktop page


def scaled(node):
    for tag in ('left', 'top', 'width', 'height'):
        for child in node.iter(tag):
            if child.text and child.text.lstrip('-').isdigit():
                child.text = str(int(round(int(child.text) * SCALE)))


def restyle_layout(layout, title):
    for control in layout.findall('control'):
        scaled(control)
    for font in layout.iter('font'):
        if font.text == 'p_foot_b':
            font.text = 'wd_caption'
    layout.set('width', str(ITEM[0]))
    layout.set('height', str(ITEM[1]))
    # A title with no poster (many search results have none) shows its name on the card instead of a blank (#122).
    layout.append(ET.fromstring(
        '<control type="textbox"><left>16</left><top>0</top><width>%d</width><height>%d</height><font>wd_caption</font><textcolor>99EBEBF5</textcolor>'
        '<align>center</align><aligny>center</aligny><label>%s</label><autoscroll>false</autoscroll>'
        '<visible>String.IsEmpty(ListItem.Art(poster)) + String.IsEmpty(ListItem.Art(thumb)) + !String.IsEmpty(ListItem.Label)</visible></control>' % (POSTER[0] - 32, POSTER[1], title)))
    layout.append(ET.fromstring(
        '<control type="textbox"><left>0</left><top>%d</top><width>%d</width><height>84</height><font>wd_caption</font>'
        '<textcolor>FFFFFFFF</textcolor><label>%s</label><autoscroll>false</autoscroll></control>' % (POSTER[1] + 8, POSTER[0], title)))


PARENT = '!String.IsEqual(ListItem.Label,..)'


def hide_parent_row(layout):
    """A ".." row is a way back, never a poster: its drawing is hidden (Kodi shows it alone in an empty folder whatever the setting says)."""
    wrapper = ET.fromstring('<control type="group"><visible>%s</visible></control>' % PARENT)
    for control in layout.findall('control'):
        layout.remove(control)
        wrapper.append(control)
    layout.append(wrapper)


EMPTY = 'Control.IsVisible(53) + Integer.IsEqual(Container(53).NumItems,0)'


def empty_state(root, panel):
    """What an empty list says, so a blank page is never mistaken for a broken one."""
    parent = next(q for q in root.iter() if panel in list(q))
    for again in [g for g in parent.findall('control') if (g.findtext('visible') or '').startswith(EMPTY)]:      # a page placed a second time (load_test_copy.py)
        parent.remove(again)
    parent.append(ET.fromstring(
        '<control type="group"><visible>' + EMPTY + ' + !Container(53).IsUpdating + !Window.IsVisible(busydialog)</visible>'      # a refresh: the circle would lie on the words
        '<control type="label"><left>%d</left><top>380</top><width>%d</width><height>70</height><font>wd_heading</font><textcolor>FFFFFFFF</textcolor>'
        '<align>center</align><aligny>center</aligny><label>Nothing here yet</label></control>'
        '<control type="label"><left>%d</left><top>450</top><width>%d</width><height>50</height><font>wd_body</font><textcolor>99EBEBF5</textcolor>'
        '<align>center</align><aligny>center</aligny><label>Titles you download or add to your library appear here.</label></control></control>'
        % (SIDE - COLUMN, CANVAS - 2 * SIDE, SIDE - COLUMN, CANVAS - 2 * SIDE)))


TITLED = '[!String.IsEqual(Container.FolderName,TMDb Helper) | !String.IsEmpty(Container.PluginCategory) | !String.IsEmpty(Window(Home).Property(Portrait.Title))]'


def from_the_start(root, shared):
    """A page that has its grid already gets the shared page's own posters back before they are placed again: every further run made them 3/4 as big and wrote one more title under
    each (a test copy brought up to date three times, 2026-12-31: tiny posters, every title four times). `shared`: the shared page's text, asked for only then."""
    panel = next((c for c in root.iter('control') if c.get('type') == 'panel' and c.get('id') == '53'), None)
    if panel is None or not any((c.findtext('visible') or '') == PARENT for c in panel.findall('itemlayout/control')):
        return
    own = next(c for c in ET.fromstring(shared()).iter('control') if c.get('type') == 'panel' and c.get('id') == '53')
    for name in ('itemlayout', 'focusedlayout'):
        held = panel.find(name)
        at = list(panel).index(held)
        panel.remove(held)
        panel.insert(at, own.find(name))


def place(page_xml, shared=None):
    root = ET.fromstring(page_xml)
    if shared:
        from_the_start(root, shared)
    for node in root.iter('control'):
        kind, ident = node.get('type'), node.get('id')
        if kind == 'panel' and ident == '53':
            node.find('left').text = str(SIDE - COLUMN)
            node.find('top').text = str(TOP)
            node.find('width').text = str(CANVAS - 2 * SIDE)
            for name in ('itemlayout', 'focusedlayout'):
                restyle_layout(node.find(name), '$INFO[ListItem.Label]')
                if name == 'focusedlayout':      # only 4 % larger, the chosen film was not to be told from its neighbours (HOME PC, 2026-12-31); in the group that grows
                    next((c for c in node.find(name).iter('control') if c.find("animation[@effect='zoom']") is not None), node.find(name)).append(ET.fromstring(focusring.image(0, 0, POSTER[0], POSTER[1], CORNER, 53)))
                hide_parent_row(node.find(name))
            empty_state(root, node)
        elif kind == 'label' and (node.findtext('label') or '').startswith('$VAR[Portrait_Page_Title]') and 'movies' in (node.findtext('visible') or ''):
            # While the plugin has not answered, Kodi's heading is the add-on's name ("TMDb Helper") over a spinner: show no heading until the list has its own title (#122).
            shown = node.findtext('visible')
            while shown.startswith('[') and shown.endswith('] + ' + TITLED):      # a page placed a second time (load_test_copy.py)
                shown = shown[1:-len('] + ' + TITLED)]
            node.find('visible').text = '[%s] + %s' % (shown, TITLED)
            node.find('left').text = str(SIDE + 90 - COLUMN)
            node.find('height').text = '80'
            node.find('top').text = str(BAR_CENTRE - 40)
            node.find('width').text = '1200'
            node.find('font').text = 'wd_page'
        elif kind == 'group' and any(c.get('id') == '9001' for c in node.findall('control')):
            node.find('top').text = str(BAR_CENTRE - 54)       # the 108-high back group is centred on the same line as the heading
        elif kind == 'group' and any(c.get('id') in ('9010', '9004') for c in node.findall('control')):
            node.find('top').text = str(BAR_CENTRE - 54)
            node.find('left').text = str(CANVAS - SIDE - 108 - COLUMN)
    return ET.tostring(root, encoding='unicode')


def install(skin):
    target = Path(skin) / '1080i' / 'MyVideoNav.xml'
    if not target.is_file():
        raise ValueError('Place the shared MyVideoNav page first (column.install)')
    shared = Path(skin) / 'portrait' / 'MyVideoNav.xml'
    target.write_text(place(target.read_text(encoding='utf-8'), lambda: shared.read_text(encoding='utf-8')), encoding='utf-8')
    return ['MyVideoNav.xml']

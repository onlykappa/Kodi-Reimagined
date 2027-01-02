"""Windows-only: the System information window's tab chips (grouplist 9003) get the window's width.

PC build 96: after the full-width pass the last chip ("Privacy policy") was clipped, because the chip row kept the phone's 972 width. The row is widened to the page's content width
(1740, from the 90 margin) and its window position is left as the generated page has it. Ids, labels and actions are not touched.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

NAME = 'SettingsSystemInfo.xml'
WIDTH = 1740
FACTS, TOP, ROW, FOOT = tuple(str(n) for n in range(2, 12)), 766, 50, 1034      # Kodi's ten lines of facts; where their card starts under the four tiles, a line's height, the version line


def fits(root):
    """The ten lines stood under each other from 810 to 1850, seven of them below the window, and nothing scrolls them (inview.py, 2026-12-31). Here they stand in two columns of five; the
    version line comes under them and the long text (privacy) ends with the window."""
    lines = {n.get('id'): n for n in root.iter('control') if n.get('type') == 'label' and n.get('id') in FACTS}
    if set(lines) != set(FACTS) or int(lines['11'].findtext('top')) < 1080:
        return False
    box = next(g for g in root.iter('control') if lines['2'] in list(g))

    def put(node, **numbers):
        for tag, value in numbers.items():
            if node.find(tag) is None:
                ET.SubElement(node, tag)
            node.find(tag).text = str(value)
    for node in list(box):
        if node.get('type') == 'image' and node.findtext('height') == '2':
            box.remove(node)      # the lines between ten rows; in two columns the rows are close enough to read across
        elif node.get('type') == 'image':
            put(node, top=TOP, height=5 * ROW + 12)
    for n, ident in enumerate(FACTS):
        put(lines[ident], left=(98, 1180)[n // 5], top=TOP + 6 + ROW * (n % 5), width=(1040, 570)[n // 5], height=ROW, scroll='true')      # the first five are the long ones (screen, system)
    for node in root.iter('control'):
        if node.get('type') == 'textbox' and node.get('id') == '30':
            put(node, height=700)
        elif node.get('type') == 'label' and '$INFO[System.BuildVersionShort]' in (node.findtext('label') or ''):
            put(node, top=FOOT, height=40)
    return True


def widen(xml):
    head, body = xml.split('?>', 1) if xml.lstrip().startswith('<?xml') else ('', xml)
    root = ET.fromstring(body)
    changed = fits(root)
    for node in root.iter('control'):
        if node.get('id') == '9003' and node.get('type') == 'grouplist':
            width = node.find('width')
            if width is not None and int(float(width.text)) < WIDTH:
                width.text = str(WIDTH)
                changed = True
    if not changed:
        return xml
    return (head + '?>\n' if head else '') + ET.tostring(root, encoding='unicode') + '\n'


def install(skin):
    target = Path(skin) / '1080i' / NAME
    if not target.is_file():
        return []
    text = target.read_text(encoding='utf-8')
    new = widen(text)
    if new == text:
        return []
    target.write_text(new, encoding='utf-8')
    return [NAME]

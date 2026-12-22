"""Windows-only: the System information window's tab chips (grouplist 9003) get the window's width.

PC build 96: after the full-width pass the last chip ("Privacy policy") was clipped, because the chip row kept the phone's 972 width. The row is widened to the page's content width
(1740, from the 90 margin) and its window position is left as the generated page has it. Ids, labels and actions are not touched.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

NAME = 'SettingsSystemInfo.xml'
WIDTH = 1740


def widen(xml):
    head, body = xml.split('?>', 1) if xml.lstrip().startswith('<?xml') else ('', xml)
    root = ET.fromstring(body)
    changed = False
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

"""Windows-only: the shared pages' bottom tab bar is never drawn on the PC (owner 2026-12-20, Library page: "remove this pill at the bottom of the library page
and anywhere else, we dont ever need this"). The pill of tabs across the top (header.py, hubs.py) does the same job.

Until then (owner 2026-12-10) the capsule (control group 9200, "tab bar") and its fade slid up when the mouse reached the bottom strip (id 9899). Now both
are hidden for good and there is no strip; a hidden control takes no focus, so the shared pages' `<ondown>9200</ondown>` simply does nothing.
Ids and the portrait folder are not edited.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

HIDDEN = 'false'


def _bar_groups(root):
    for node in root.iter('control'):
        if node.get('type') == 'group' and node.get('id') == '9200' and 'tab bar' in (node.findtext('description') or ''):
            yield node


def _hide(node):
    for old in node.findall('visible'):
        node.remove(old)
    for old in node.findall('animation'):
        node.remove(old)
    ET.SubElement(node, 'visible').text = HIDDEN


def place(page_xml):
    root = ET.fromstring(page_xml)
    parents = {child: parent for parent in root.iter() for child in parent}
    done = False
    for bar in list(_bar_groups(root)):
        if [v.text for v in bar.findall('visible')] == [HIDDEN]:
            continue
        _hide(bar)
        siblings = list(parents[bar])
        index = siblings.index(bar)
        fade = siblings[index - 1] if index else None
        if fade is not None and fade.tag == 'control' and fade.get('type') == 'image' and 'fade_up' in (fade.findtext('texture') or ''):
            _hide(fade)
        done = True
    if not done:
        return page_xml
    return ET.tostring(root, encoding='unicode')


def install(skin):
    done = []
    for path in sorted((Path(skin) / '1080i').glob('*.xml')):
        text = path.read_text(encoding='utf-8')
        if 'tab bar' not in text or 'id="9200"' not in text:
            continue
        try:
            new = place(text)
        except ET.ParseError:
            continue
        if new != text:
            path.write_text(new, encoding='utf-8')
            done.append(path.name)
    return done

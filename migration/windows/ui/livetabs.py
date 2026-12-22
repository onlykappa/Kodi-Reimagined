"""Windows-only Live page header: a pill Edit, no Refresh, a full-width rule and the Local empty state in the middle.

The tab row is the shared page's own (live_page.py, IOSLive.xml): one scrolling list, id 9210 (TABLIST), For you, Local, News and then every category
that has channels, with short words (Docs, Shows). It needs no Windows copy; widen.py stretches it to the window like every other control. Windows
used to draw a button per category (ids 9211 to 9216); that row is gone because it collided with this list and let long words run into each other
(owner review, 2026-12-10: "Documentary" touched "Entertainment").
"""
from pathlib import Path
import xml.etree.ElementTree as ET

W, M = 1920, 72
EDIT_W, EDIT_H = 250, 78
ACCENT = 'FF4FA8FF'


def edit_pill(x, y):
    """The Edit capsule the Sports pages use (a blue-tinted pill, "Edit" in blue), around the page's own button 9003."""
    return ET.fromstring(
        '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
        '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="39" colordiffuse="2A0A84FF">'
        'special://skin/extras/portrait/pill_72.png</texture></control>'
        '<control type="label"><left>0</left><top>0</top><width>%d</width><height>%d</height><label>Edit</label><font>wd_button</font><textcolor>%s</textcolor>'
        '<align>center</align><aligny>center</aligny><scroll>false</scroll></control>'
        '<control type="button" id="9003"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
        '<animation effect="fade" start="100" end="65" time="0" condition="Control.HasFocus(9003)">Conditional</animation>'
        '<onleft>9001</onleft><ondown>9210</ondown></control></control>'
        % (x, y, EDIT_W, EDIT_H, EDIT_W, EDIT_H, EDIT_W, EDIT_H, ACCENT, EDIT_W, EDIT_H))


def place(page_xml):
    root = ET.fromstring(page_xml)
    for rule in root.iter('control'):                    # the rule under the tabs spans the window
        if rule.get('type') == 'image' and rule.findtext('top') == '466' and rule.findtext('width') == '1080':
            rule.find('width').text = str(W)
    for node in list(root.iter('control')):
        if node.get('id') == '9002':                      # Refresh: the page already refreshes itself
            for holder in root.iter():
                if node in list(holder):
                    holder.remove(node)
    edit = next(c for c in root.iter('control') if c.get('id') == '9003')
    holder = next(h for h in root.iter() if edit in list(h))
    at = list(holder).index(edit)
    holder.remove(edit)
    holder.insert(at, edit_pill(W - M - EDIT_W, 31))
    for button in root.iter('control'):
        if button.get('id') == '9001':
            nodes = button.findall('onright') or [ET.SubElement(button, 'onright')]
            for n in nodes:
                n.text = '9003'
            down = button.findall('ondown') or [ET.SubElement(button, 'ondown')]   # PC #133: Down and the wheel (mapped to Down) from Back went nowhere, so the cards of For you could not be reached
            for n in down:
                n.text = '9210'
    _centre_local_empty(root)
    return ET.tostring(root, encoding='unicode')


def _centre_local_empty(root):
    """Local with no area chosen: the antenna, the words and the button sit in the middle of the screen and fully on it (the phone's column
    put them a third of the way across and the button below the foot of the window)."""
    group = next((g for g in root.iter('control') if g.get('type') == 'group' and 'local.empty' in (g.findtext('visible') or '')), None)
    if group is None:
        return
    for node in group.iter('control'):
        top, left, width = (node.findtext(k) for k in ('top', 'left', 'width'))
        if top is None or left is None:
            continue
        node.find('top').text = str(int(top) - 230)
        if node.get('type') == 'image':
            node.find('left').text = str(960 - int(width) // 2)
        elif node.get('type') == 'label' and int(width) < 1000:
            node.find('left').text = str(960 - int(width) // 2)
        elif node.get('type') == 'group':
            node.find('left').text = str(960 - int(width) // 2)


def install(skin):
    target = Path(skin) / '1080i' / 'IOSLive.xml'
    if not target.is_file():
        raise ValueError('Place the shared page first (column.install): IOSLive.xml')
    text = target.read_text(encoding='utf-8')
    if 'id="9003"' in text and 'special://skin/extras/portrait/pill_72.png' in text.split('id="9003"')[0][-900:]:
        return []
    target.write_text(place(text), encoding='utf-8')
    return ['IOSLive.xml']

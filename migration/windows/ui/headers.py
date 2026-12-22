"""Windows-only page heading for the app pages still in the interim centred column (Live, Sports and their sub pages).

The shared pages put a 110-high title at y=160 under the back arrow and start the content at y=370, which wastes a third of a 1080-high
screen. Here the title sits beside the back arrow on one line (the desktop rule: heading and arrow share a centre line), the grey line
under it, the action buttons keep their place at the right, and everything below moves up by the same amount. Control ids, properties,
actions and focus order are untouched: the body is wrapped in a group, which only offsets it. Runs on the column-placed page in 1080i.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

LIFT = 150           # how far the body moves up
CENTRE = 90          # the back arrow's centre line inside the column (36 + 54)
TITLE_X = 144
PAGES = ('IOSLive.xml',)


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _is_title(node):
    return node.get('type') == 'label' and node.findtext('font') == 'p_large' and _num(node, 'top') == 160


def place(page_xml, lift=LIFT):
    root = ET.fromstring(page_xml)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    kids = list(column)
    title = next((k for k in kids if _is_title(k)), None)
    if title is None:
        return page_xml                       # not a heading page: nothing to do
    sub = kids[kids.index(title) + 1] if kids.index(title) + 1 < len(kids) and kids[kids.index(title) + 1].findtext('font') == 'p_sub' else None
    body = []
    for kid in kids:
        top = _num(kid, 'top')
        header = (kid is title or kid is sub or kid.tag != 'control' or kid.get('type') == 'image' and top == 0
                  or (kid.get('type') != 'image' and top is not None and top < 160)
                  or any(c.get('id') == '9001' for c in kid.iter('control')))
        if not header:
            body.append(kid)
    for kid in body:
        column.remove(kid)
    wrapper = ET.fromstring('<control type="group"><left>0</left><top>%d</top></control>' % -lift)
    wrapper.extend(body)
    column.append(wrapper)
    title.find('left').text = str(TITLE_X)
    title.find('top').text = str(CENTRE - 54)
    title.find('width').text = '800'
    title.find('height').text = '108'
    title.find('font').text = 'wd_page'
    if sub is not None:
        sub.find('left').text = str(TITLE_X)
        sub.find('top').text = str(CENTRE + 38)
        sub.find('width').text = '800'
        sub.find('height').text = '44'
        sub.find('font').text = 'wd_caption'
    return ET.tostring(root, encoding='unicode')


def install(skin, pages=PAGES):
    done = []
    for name in pages:
        target = Path(skin) / '1080i' / name
        if not target.is_file():
            raise ValueError('Place the shared page first (column.install): ' + name)
        text = target.read_text(encoding='utf-8')
        new = place(text)
        if new != text:
            target.write_text(new, encoding='utf-8')
            done.append(name)
    return done

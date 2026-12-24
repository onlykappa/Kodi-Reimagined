"""TV-08: the menu at the left (owner's choice C, DEC-TV-004). It replaces the row at the top on Home (with Movies and TV), Live, Library and Search.

Closed it is a strip of icons. Left at the start of a row opens it: the names appear and the page moves over, so nothing is covered. On Home the page moves
exactly so far that six whole posters stay on the screen and the seventh has left it (owner, 2026-12-24); the other pages are drawn a little smaller instead.
The buttons keep the ids they had in the row, because the pages and the scripts know them."""
import xml.etree.ElementTree as ET

STRIP, WIDE = 112, 400                  # the menu, closed and open
OLD_LEFT, LEFT, RIGHT = 72, 160, 1848   # where a page began, where it begins now, where it ends
SHIFT = LEFT - OLD_LEFT
AWAY = 296                              # how far the page moves: 160 + 7 posters of 244 + 296 is just outside the screen
SQUEEZE = (RIGHT - LEFT) / (RIGHT - OLD_LEFT)
SMALLER = 85                            # percent: Live, Library and Search while the menu is open
MENU, LIST, PAGE = '9290', '9291', '9280'
OPEN = 'ControlGroup(%s).HasFocus' % MENU
MOVE = ' time="220" tween="cubic" easing="out" condition="%s">Conditional</animation>' % OPEN
MEDIA, ICONS = 'special://skin/extras/portrait/', 'special://skin/extras/icons/'
WHITE, BLACK, BLUE, GREY = 'FFFFFFFF', 'FF000000', 'FF4FA8FF', 'B3EBEBF5'
NAMES = (('Search', 5, 'magnifying-glass'), ('Home', 0, 'house'), ('Movies', 1, 'film'), ('TV', 3, 'tv'), ('Live', 2, 'tower-broadcast'), ('Library', 4, 'layer-group'))
CORNER = ('9206', '9207', '9208', '9209')
PAGES = {'Home.xml': 101, 'IOSLive.xml': 9301, 'Custom_1103_Hub.xml': 9301, 'Custom_1105_Search.xml': 9301}      # the first tab's id
HERE = {'IOSLive.xml': 2, 'Custom_1103_Hub.xml': 4, 'Custom_1105_Search.xml': 5}
TAB = 'String.IsEqual(Window(Home).Property(Portrait.Tab),%s)'
HOME_TABS = {'9000': (0, '![%s | %s]' % (TAB % 'movies', TAB % 'tv')), '9010': (1, TAB % 'movies'), '9020': (3, TAB % 'tv')}
STOPS = {'button', 'togglebutton', 'radiobutton', 'list', 'panel', 'fixedlist', 'wraplist', 'edit'}
POSTER = (256, 244, 232, 220, 348, 330)     # step, width and height of a poster on Home: before and now


def number(node, tag, default=0.0):
    try:
        return float(node.findtext(tag) or default)
    except ValueError:
        return default


def put(node, tag, value):
    found = node.find(tag)
    if found is None:
        found = ET.SubElement(node, tag)
    found.text = '%d' % round(value)


# ---- the menu itself

def _image(left, top, width, height, texture, colour, shown='', border=''):
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><aspectratio>%s</aspectratio><texture%s colordiffuse="%s">%s</texture>%s</control>'
            % (left, top, width, height, 'stretch' if border else 'keep', ' border="%s"' % border if border else '', colour, texture, '<visible>%s</visible>' % shown if shown else ''))


def _item(ident, name, icon, top, height, size, font, now, does, shown='', colour=WHITE, more=''):
    """One line of the menu: an icon, its name while the menu is open, and a white plate when it is selected. The page that is shown is blue."""
    used = 'Control.HasFocus(%s)' % ident
    looks = [(BLACK, used), (colour, '![%s]' % used + (' + ![%s]' % now if now else ''))] + ([(BLUE, '![%s] + [%s]' % (used, now))] if now else [])
    icons = ''.join(_image((STRIP - size) // 2, (height - size) // 2, size, size, ICONS + icon + '.png', tint, when) for tint, when in looks)
    names = ''.join('<control type="label"><left>122</left><top>0</top><width>240</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><aligny>center</aligny>'
                    '<label>%s</label><visible>[%s] + %s</visible></control>' % (height, font, tint, name, when, OPEN) for tint, when in looks)
    return ('<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s%s<control type="group"><animation effect="slide" end="18,0"%s%s%s</control>%s'
            '<control type="button" id="%s"><left>0</left><top>0</top><width>%d</width><height>%d</height><label /><texturefocus /><texturenofocus />%s</control></control>'
            % (top, WIDE, height, shown, _image(28, 0, 344, height, MEDIA + 'round_s.png', WHITE, used, '20'), MOVE, icons, more, names, ident, WIDE, height, does))


def _badge(look, colour, count):
    return ('<control type="group"><left>60</left><top>6</top><visible>%s</visible>%s<control type="label"><left>0</left><top>0</top><width>30</width><height>30</height><font>wd_s_name</font>'
            '<textcolor>FFFFFFFF</textcolor><align>center</align><aligny>center</aligny><label>$INFO[Window(Home).Property(%s)]</label></control></control>'
            % (look, _image(0, 0, 30, 30, MEDIA + 'dot.png', colour), count))


def build(page, tabs):
    """The menu for one page; tabs: what the row at the top knew about each tab, by its place there: (what OK does, when it is there)."""
    first, home = PAGES[page], page == 'Home.xml'
    when = {place: shown for place, shown in HOME_TABS.values()} if home else {HERE[page]: 'true'}
    right = ''.join('<onright condition="%s">%s</onright>' % (shown, ident) for ident, (_, shown) in HOME_TABS.items()) if home else '<onright>%s</onright>' % PAGE
    lines, order = '', [place for _, place, _ in NAMES]

    def step(way, places, last):
        """The next tab that is there: a tab can be switched off in the settings. Kodi does not work this out for groups in a list."""
        text = ''
        for place in places:
            condition = ' + '.join('[%s]' % v.text for v in ET.fromstring('<c>%s</c>' % tabs[place][1]))
            text += '<%s%s>%s</%s>' % (way, ' condition="%s"' % condition if condition else '', first + place, way)
            if not condition:
                return text
        return text + '<%s>%s</%s>' % (way, last, way)
    for name, place, icon in NAMES:
        does, shown = tabs[place]
        does = ''.join(ET.tostring(n, encoding='unicode') for n in does) if place not in when or home else '<onclick>SetFocus(%s)</onclick>' % PAGE
        lines += _item(first + place, name, icon, 0, 84, 62, 'wd_action', when.get(place, ''),
                       does + right + step('onup', order[:order.index(place)][::-1], '9206') + step('ondown', order[order.index(place) + 1:], '9207'), shown)
    active, count, needs = ('String.IsEmpty(Window(Home).Property(Notices.%s))' % n for n in ('Active', 'Count', 'Needs'))
    badges = _badge('!%s + !%s + %s' % (active, count, needs), 'FF0A84FF', 'Notices.Count') + _badge('!' + needs, 'FFFF453A', 'Notices.Needs')
    low = (_item('9207', 'Notifications', 'bell', 860, 76, 56, 'wd_s_label', '', '<onclick>RunScript(service.kodi.ios.bootstrap,notifications)</onclick>%s<ondown>9206</ondown>%s'
                 % (step('onup', order[::-1], '9206'), right), '', GREY, badges)
           + _item('9206', 'Settings', 'gear', 944, 76, 56, 'wd_s_label', '', '<onclick>ActivateWindow(settings)</onclick><onup>9207</onup>%s%s' % (step('ondown', order, '9207'), right), '', GREY))
    return ET.fromstring('<control type="group" id="%s"><left>0</left><top>0</top><width>%d</width><height>1080</height>'
                         '<control type="image"><left>%d</left><top>0</top><width>%d</width><height>1080</height><texture colordiffuse="FF121214">%swhite.png</texture>'
                         '<animation effect="slide" end="%d,0"%s</control>'
                         '<control type="grouplist" id="%s"><left>0</left><top>170</top><width>%d</width><height>600</height><orientation>vertical</orientation><itemgap>14</itemgap>'
                         '<usecontrolcoords>false</usecontrolcoords><scrolltime>0</scrolltime>%s</control>%s</control>'
                         % (MENU, WIDE, STRIP - WIDE, WIDE, MEDIA, WIDE - STRIP, MOVE, LIST, WIDE, lines, low))


# ---- the page beside it

def _along(x):
    return OLD_LEFT + (x - OLD_LEFT) * SQUEEZE


def _scale_layout(layout, by):
    for node in layout.iter('control'):
        if node.find('left') is not None:
            put(node, 'left', number(node, 'left') * by)
        if number(node, 'width') >= 120:
            put(node, 'width', number(node, 'width') * by)


def narrow(node, x=0.0, now=0.0):
    """Everything between the old margins (1776 wide) goes between the new ones (1688): places move together, wide things get narrower, small things keep
    their size. x and now: where the group around this control begins, before and after."""
    left, width = x + number(node, 'left'), number(node, 'width')
    if left <= 0 and width >= 1900:         # a background or a group as wide as the screen
        fresh = left
    elif width >= 300:
        fresh, end = _along(left), _along(left + width)
        put(node, 'width', end - fresh)
    elif node.get('type') == 'scrollbar' and left > 1880:
        fresh = left - SHIFT                # stays at the edge of the screen
    else:
        fresh = _along(left + width) - width if left + width > 1500 else _along(left)
    if node.find('left') is not None or fresh != now:
        put(node, 'left', fresh - now)
    layouts = node.findall('itemlayout') + node.findall('focusedlayout')
    for layout in layouts:
        if float(layout.get('width') or 0) >= 120:
            layout.set('width', '%d' % (float(layout.get('width')) * number(node, 'width') / width if width else 1))
        _scale_layout(layout, number(node, 'width') / width if width else 1)
    across = node.get('type') == 'grouplist' and node.findtext('orientation') == 'horizontal'
    if node.get('type') in ('group', 'grouplist') and not across:
        for child in node.findall('control'):
            narrow(child, left, fresh)


def _poster(node):
    """A poster row on Home: seven posters of 220 x 330 instead of 232 x 348."""
    step, fresh, wide, slim, tall, low = POSTER
    for part in [node] + list(node.iter('control')):
        if part.get('type') == 'list' and part.find('itemlayout') is not None and float(part.find('itemlayout').get('width')) == step:
            put(part, 'width', 7 * fresh)
            for layout in part.findall('itemlayout') + part.findall('focusedlayout'):
                layout.set('width', str(fresh))
    for part in node.iter('control'):
        if part.get('type') == 'list':
            continue
        width, height = number(part, 'width'), number(part, 'height')
        if width in (wide, wide - 16):
            put(part, 'width', width - wide + slim)
        if height in (tall, tall - 16) and width in (wide, wide - 16):
            put(part, 'height', height - tall + low)
        if part.find('top') is not None and number(part, 'top') >= tall:
            put(part, 'top', number(part, 'top') - tall + low - 5)


def home(tab):
    """Home, Movies or TV: the picture reaches the top of the screen, the rows move up under it and hold seven posters."""
    put(tab, 'top', 0)
    groups = tab.findall('control')
    hero = [g for g in groups if number(g, 'height') == 440]
    if len(hero) != 1:
        raise ValueError('Home changed: check the big picture beside the menu')
    put(hero[0], 'height', 500)
    for node in hero[0].findall('control'):
        top, height, kind = number(node, 'top'), number(node, 'height'), node.get('type')
        if kind == 'image':
            put(node, *(('height', 560) if height == 440 else ('top', top + 120)))
        elif top == 325:                    # Play and Info
            put(node, 'top', 390)
        elif kind in ('label', 'group') and top >= 0:
            put(node, 'top', top + 24)
    for row in groups:
        lists = [n for n in row.findall('control') if n.get('type') == 'list' and n.find('itemlayout') is not None]
        if row is hero[0] or not lists:
            continue
        if float(lists[0].find('itemlayout').get('width')) == POSTER[0]:
            for node in row.findall('control'):          # the pictures shown until the row has come in
                if number(node, 'width') == POSTER[2]:
                    put(node, 'left', OLD_LEFT + (number(node, 'left') - OLD_LEFT) / POSTER[0] * POSTER[1])
            _poster(row)
            for node in row.findall('control'):          # room for a title of three lines above the next heading
                if number(node, 'top') >= 74:
                    put(node, 'top', number(node, 'top') - 8)
            put(row, 'height', number(row, 'height') + 16)
        else:                               # wide pictures: a fifth one would be cut while the menu is open
            step = float(lists[0].find('itemlayout').get('width'))
            whole = int((1920 - LEFT - AWAY + 24) // step)
            ET.SubElement(row, 'control', type='image').extend(ET.fromstring(
                '<c><left>%d</left><top>%d</top><width>700</width><height>%d</height><texture colordiffuse="FF000000">%swhite.png</texture><visible>%s</visible></c>'
                % (OLD_LEFT + whole * step - 12, number(lists[0], 'top') - 4, number(lists[0], 'height') + 8, MEDIA, OPEN)))


def _drop(root, gone):
    parents = {child: parent for parent in root.iter() for child in parent}
    for node in gone:
        parents[node].remove(node)


def page(name, text):
    root = ET.fromstring(text)
    controls, first = root.find('controls'), PAGES[name]
    ids = [str(first + n) for n in range(6)]
    row = [n for n in root.iter('control') if n.get('type') == 'grouplist' and [b.get('id') for b in n.iter('control') if b.get('type') == 'button'] == ids]
    if len(row) != 1:
        raise ValueError(name + ' changed: check its row at the top')
    tabs = {}
    for place, item in enumerate(row[0].findall('control')):
        button = [b for b in item.iter('control') if b.get('type') == 'button'][0]
        tabs[place] = button.findall('onclick'), ''.join(ET.tostring(v, encoding='unicode') for v in item.findall('visible'))
    parents = {child: parent for parent in root.iter() for child in parent}
    around = parents[row[0]]
    gone = [row[0]] + [n for n in around.findall('control') if n.get('type') == 'image' and (n.findtext('texture') or '').endswith('glass_96.png') and number(n, 'top') == 18]
    for node in root.iter('control'):
        if node.get('id') in CORNER:
            top = node
            while number(top, 'top') != 20 or top.get('type') != 'group':
                top = parents[top]
            gone.append(top)
    if name == 'Home.xml':
        gone += [n for n in around.findall('control') if number(n, 'top') == 25 and n.get('type') == 'label' or n.get('type') == 'image' and number(n, 'height') == 120 and number(n, 'top') == 0]
    _drop(root, gone)
    # what is left moves right
    keep = [n for n in controls.findall('control') if n.get('id') == '9097' or n.get('type') == 'image' and number(n, 'width') == 1920 and n is controls.findall('control')[0]]
    move = '<animation effect="slide" end="%d,0"%s' % (AWAY if name == 'Home.xml' else round((WIDE + 48 - LEFT) * 100 / SMALLER), MOVE)
    if name != 'Home.xml':                  # Kodi moves first and makes smaller after that
        move = '<animation effect="zoom" start="100" end="%d" center="%d,300"%s%s' % (SMALLER, LEFT, MOVE, move)
    body = ET.fromstring('<control type="group" id="%s"><left>%d</left><top>0</top><width>1920</width><height>1080</height>%s</control>' % (PAGE, SHIFT, move))
    for node in controls.findall('control'):
        if node not in keep:
            controls.remove(node)
            body.append(node)
    if name == 'Home.xml':
        for ident in HOME_TABS:
            home([n for n in body.findall('control') if n.get('id') == ident][0])
        for node in body.findall('control'):
            if node.get('type') == 'scrollbar':
                put(node, 'top', 24)
                put(node, 'left', number(node, 'left') - SHIFT)
    else:
        for node in body.findall('control'):
            narrow(node)
    controls.append(body)
    if name != 'Home.xml':                  # the smaller page ends above the bottom of the screen: it fades out there
        controls.append(ET.fromstring('<control type="image"><left>%d</left><top>763</top><width>1520</width><height>200</height><texture>%sfade_up.png</texture><visible>%s</visible>'
                                      '<animation effect="fade" start="0" end="100" time="220">Visible</animation></control>' % (WIDE, MEDIA, OPEN)))
    controls.append(build(name, tabs))
    ways(name, root, body, ids)
    return ET.tostring(root, encoding='unicode')


def ways(name, root, body, ids):
    """Up no longer leads to the row that was there; Left goes to the menu from everything that has nothing to its left."""
    old = set(ids) | set(CORNER)
    first = PAGES[name]
    sections = [(tab, first + HOME_TABS[tab.get('id')][0]) for tab in body.findall('control') if tab.get('id') in HOME_TABS] if name == 'Home.xml' else [(body, first + HERE[name])]
    import arrows
    boxes = {n: b for n, b in arrows.layout(root).items() if b[4] is not None}
    for section, entry in sections:
        inside = [n for n in section.iter('control') if n.get('type') in STOPS and (n.get('id') or '').isdigit()]
        for node in inside:
            for way in ('onup', 'ondown', 'onleft', 'onright'):
                for step in [s for s in node.findall(way) if (s.text or '').strip() in old]:
                    node.remove(step)
        for node in inside:
            if node not in boxes:
                continue
            box = node.get('id') in ('5101', '5102') and name == 'Custom_1105_Search.xml'        # the search box: its Left led to the buttons under it
            told = [s.text.strip() for s in node.findall('onleft') if (s.text or '').strip()]
            if not box and any(t != node.get('id') and t != '9001' for t in told):
                continue
            if name != 'Home.xml' and not box and any(other is not node and other in boxes and arrows.distance('onleft', boxes[node], boxes[other]) is not None for other in inside):
                continue
            for step in node.findall('onleft'):
                node.remove(step)
            ET.SubElement(node, 'onleft').text = str(entry)
            if box:                         # Left moves through what was typed first, so Up opens the menu too
                ET.SubElement(node, 'onup').text = str(entry)
    for node in root.iter('control'):       # the unseen first stop: any key opens the menu until the page has come in
        if node.get('id') == '9097' and name == 'Home.xml':
            for step in node.findall('onfocus'):
                if step.text == 'SetFocus(101)':
                    node.remove(step)


def pages(addons):
    for name in PAGES:
        path = addons / 'skin.arctic.fuse.3/1080i' / name
        path.write_text(page(name, path.read_text(encoding='utf-8')), encoding='utf-8', newline='')

"""Windows-only: stretch a column-placed app page (the phone's 1080-wide page) across the 1920x1080 canvas.

For pages whose body is rails and grids (Live): the page's own geometry is kept, only the horizontal frame changes. A control that is
972 wide (the content width between 54 margins) becomes 1776 wide (72 margins); a control that ends at the right margin moves with it;
a header action (Refresh, Edit) moves to the right edge; a full-width rule (1080) becomes 1920. Horizontal lists and vertical panels then
show more cards because their item layouts keep their own size. Item layouts are never touched, and ids, properties, actions and focus
order are not changed. Runs after headers.place on the page column.place wrote into 1080i.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

OLD_W, NEW_W = 972, 1776
SHIFT = 18                  # 54 -> 72 margin
RIGHT = 804                 # the right margin moves 804 (1776 - 972)
FRAME_H = 1080
FRAME_W = 1920              # the frame the page is placed in (a page drawn smaller and zoomed up uses a wider virtual one: compact())
PAGES = ('IOSLive.xml',)


def _num(node, tag):
    try:
        return float(node.findtext(tag))
    except (TypeError, ValueError):
        return None


def _set(node, tag, value):
    child = node.find(tag)
    if child is not None:
        child.text = str(int(value))


def _spread(node, left, width):
    """Row contents on a wide card: centred things (team blocks, the time) keep their proportional centre, right-anchored things (a chevron, a count)
    keep to the right margin, left-anchored things (a logo, a name) stay at the left margin. Returns False when the rule for plain controls applies."""
    kind = node.get('type')
    align = node.findtext('align') or ''
    text = kind in ('label', 'textbox')
    if text:
        mode = 'centre' if align == 'center' else 'right' if align == 'right' else 'left'
    else:
        rel = (left + width / 2.0 - 54) / OLD_W
        mode = 'centre' if width >= 500 else 'left' if rel < 0.15 else 'right' if rel > 0.85 else 'centre'
    if mode == 'left':
        return False
    if mode == 'right':
        _set(node, 'left', left + RIGHT + SHIFT)
        return True
    centre = 54 + SHIFT + (left + width / 2.0 - 54) * NEW_W / OLD_W
    new_width = width * NEW_W / OLD_W if text else width
    _set(node, 'width', new_width)
    _set(node, 'left', centre - new_width / 2.0)
    return True


def _header(column):
    """The Sports sub pages carry their back arrow, Edit, title and sub line in the first group of the scrolling list: put the title beside the arrow."""
    lst = next((c for c in column.findall('control') if c.get('id') == '9300'), None)
    first = next(iter(lst.findall('control')), None) if lst is not None else None
    if first is None:
        return
    for node in first.findall('control'):
        if node.get('type') == 'label' and node.findtext('font') == 'p_large':
            _set(node, 'left', 144)
            _set(node, 'top', 5)
            _set(node, 'height', 108)
            node.find('font').text = 'wd_page'
        elif node.get('type') == 'label' and node.findtext('font') == 'p_sub':
            _set(node, 'left', 144)
            _set(node, 'top', 98)
            _set(node, 'height', 44)
            node.find('font').text = 'wd_caption'
    _set(first, 'height', 160)


def _walk(node):
    """Yield the controls of the page frame: plain controls and the frame groups (those that span the page), never the insides of
    a small group (their coordinates are relative to it), a list or a panel."""
    for child in node.findall('control'):
        if child.get('id') == '9200' and _num(child, 'height') == 150:
            _set(child, 'left', 420)                          # the skin's own tab bar stays a centred 1080 column
            continue
        yield child
        if child.get('type') == 'group' and _num(child, 'width') in (None, 1080, 1920, FRAME_W):
            yield from _walk(child)
        elif child.get('type') == 'grouplist':
            yield from _walk(child)


def place(page_xml, stretch=False, header=False):
    root = ET.fromstring(page_xml)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    _set(column, 'left', 0)
    _set(column, 'width', FRAME_W)
    if header:
        _header(column)
        list_navigation(root)
    for node in _walk(column):
        left, width, top = _num(node, 'left'), _num(node, 'width'), _num(node, 'top')
        frame = node.get('type') in ('group', 'grouplist') and width in (None, 1080, 1920, FRAME_W)
        if width == 1080:
            _set(node, 'width', FRAME_W)
        elif frame or (left is None and width is None):
            continue                                           # a frame group only holds controls placed relative to it
        elif width == OLD_W:                                   # the content width: wider, same margin shifted
            _set(node, 'width', NEW_W)
            if left is not None:
                _set(node, 'left', left + SHIFT)
        elif stretch and left is not None and width is not None and node.get('type') in ('label', 'textbox', 'image', 'button', 'progress', 'group') and _spread(node, left, width):
            continue
        elif left is not None and width is not None and width >= 300 and left + width == 54 + OLD_W:
            _set(node, 'left', left + RIGHT + SHIFT)           # a button that ends at the right margin keeps to it
        elif left is not None:
            if top is not None and top < 160 and left >= 500 and node.get('type') != 'image':
                _set(node, 'left', left + RIGHT + SHIFT)       # header actions keep to the right edge
            else:
                _set(node, 'left', left + SHIFT)
    navigation(root)
    return ET.tostring(root, encoding='unicode')


HEADER = (9001, 9002, 9003)
TABS = (9200, 9201, 9202, 9203)
SKIP = (9106, 9107, 9108, 9109)          # the error / empty state buttons sit alone in the centre
REACH = 8                                # how many stops away Up / Down look for the next one that is on screen


def _stops(root):
    """The body's focus stops in page order with the condition under which each is on screen (its own and its groups' visible rules)."""
    out = []

    def walk(node, conds):
        for child in node.findall('control'):
            visible = child.findtext('visible')
            here = conds + (['[%s]' % visible] if visible else [])
            ident = child.get('id')
            if ident and child.get('type') in ('button', 'list', 'panel', 'fixedlist', 'wraplist') and int(ident) not in HEADER + TABS + SKIP:
                out.append((int(ident), ' + '.join(here) or 'true'))
            if child.get('type') in ('group', 'grouplist'):
                walk(child, here)

    walk(root.find('controls'), [])
    return out


def navigation(root):
    """Kodi does not move focus between the lists, panels and buttons of a scrolling page by itself: write Up / Down (and the header and tab rows'
    Left / Right) out. A target is tried in page order and the first one that is on screen wins (conditions), so hidden sections are skipped."""
    nodes = {int(c.get('id')): c for c in root.iter('control') if c.get('id')}

    def put(ident, tag, target, cond=None):
        node = nodes.get(ident)
        if node is not None and target in nodes:
            extra = ET.SubElement(node, tag)
            if cond and cond != 'true':
                extra.set('condition', cond)
            extra.text = str(target)

    for row in (HEADER, TABS):
        for a, b in zip(row, row[1:]):
            put(a, 'onright', b)
            put(b, 'onleft', a)
    for n, ident in enumerate(HEADER):
        put(ident, 'ondown', TABS[min(n * 2, len(TABS) - 1)])
    for n, ident in enumerate(TABS):
        put(ident, 'onup', HEADER[min(n // 2, len(HEADER) - 1)])
    stops = _stops(root)
    for i, (ident, _) in enumerate(stops):
        for target, cond in stops[i + 1:i + 1 + REACH]:
            put(ident, 'ondown', target, cond)
        for target, cond in reversed(stops[max(0, i - REACH):i]):
            put(ident, 'onup', target, cond)
        if i < REACH:
            for tab in TABS[:1]:
                put(ident, 'onup', tab)
    for ident in TABS:
        for target, cond in stops[:REACH]:
            put(ident, 'ondown', target, cond)


LISTS = ('IOSSportsUpcoming.xml', 'IOSSportsUpcomingLong.xml', 'IOSSportsLeagues.xml', 'IOSSportsGame.xml', 'IOSSportsGameFacts.xml', 'IOSSportsLive.xml')


CHIPS = range(40000, 41000)              # the Upcoming filter chips: one horizontal row whose variants share a slot


def list_navigation(root):
    """The same written-out Up / Down for the sub pages whose header sits in the scrolling list: back (9001) and Edit (9007), the filter chips
    when the page has them, then every tap area in page order (a target is tried in order, the first on screen wins)."""
    nodes = {int(c.get('id')): c for c in root.iter('control') if c.get('id')}

    def put(ident, tag, target, cond=None):
        node = nodes.get(ident)
        if node is not None and target in nodes:
            extra = ET.SubElement(node, tag)
            if cond and cond != 'true':
                extra.set('condition', cond)
            extra.text = str(target)

    stops = [(i, c) for i, c in _stops(root) if i not in CHIPS and i != 9007]
    chips = [(i, c) for i, c in _stops(root) if i in CHIPS]
    first_chip = [(i, c) for i, c in chips if i - CHIPS.start < 7]        # chip 0's size variants (ids CHIP + n * 7 + size - 2)
    below = first_chip + stops[:REACH]
    for top in (9001, 9007):
        for target, cond in below:
            put(top, 'ondown', target, cond)
    put(9001, 'onright', 9007)
    put(9007, 'onleft', 9001)
    for ident, _ in chips:
        put(ident, 'onup', 9001)
        for target, cond in stops[:REACH]:
            put(ident, 'ondown', target, cond)
    for i, (ident, _) in enumerate(stops):
        for target, cond in stops[i + 1:i + 1 + REACH]:
            put(ident, 'ondown', target, cond)
        for target, cond in reversed(stops[max(0, i - REACH):i]):
            put(ident, 'onup', target, cond)
        if i < REACH:
            for target, cond in first_chip:
                put(ident, 'onup', target, cond)
            put(ident, 'onup', 9001)


def live_now(page_xml):
    """Live Now (IOSSportsLive): the game cards keep their inner layout, which place() already spread over the page; the card pictures, their divider lines,
    the tap area and the event line were left at the old 992 / 904 width, so a card sat in the middle with its text hanging off it. The title goes beside
    the arrow like the other Sports pages."""
    root = ET.fromstring(page_xml)
    for node in root.iter('control'):
        left, width = _num(node, 'left'), _num(node, 'width')
        if left == 464 and width == 992:
            _set(node, 'left', 72)
            _set(node, 'width', FRAME_W - 144)
        elif left == 508 and width == 904:
            _set(node, 'left', 116)
            _set(node, 'width', FRAME_W - 232)
        elif left == 62 and width == 992 and node.get('type') == 'grouplist':
            _set(node, 'left', 72)
            _set(node, 'width', FRAME_W - 144)
    for node in root.iter('control'):                                    # the "LIVE" tag was left where the phone's middle is
        if node.get('type') == 'grouplist' and _num(node, 'left') == 412 and _num(node, 'width') == 292 and _num(node, 'height') == 40:
            _set(node, 'left', FRAME_W // 2 - 146)
    for node in root.iter('control'):                                    # the two scores flank the dash in the middle of the card (they were pushed to the right edge with the home team)
        text = node.findtext('label') or ''
        if node.get('type') == 'label' and text.endswith('.a.score)]'):
            _set(node, 'left', FRAME_W // 2 - 28 - 118)
        elif node.get('type') == 'label' and text.endswith('.h.score)]'):
            _set(node, 'left', FRAME_W // 2 + 28)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    for node in column.findall('control'):
        if node.get('type') == 'label' and node.findtext('label') == 'Live Now':
            _set(node, 'left', 172)
            _set(node, 'top', 6)
            _set(node, 'width', 1200)
            _set(node, 'height', 108)
            node.find('font').text = 'wd_page'
        elif node.get('type') == 'label' and (node.findtext('label') or '').endswith('Property(sub)]'):
            _set(node, 'left', 172)
            _set(node, 'top', 98)
            _set(node, 'width', 1200)
            _set(node, 'height', 44)
            node.find('font').text = 'wd_caption'
        elif node.get('id') == '9099':
            _set(node, 'top', 170)
            _set(node, 'height', FRAME_H - 170)
    # PC #119 T129 (the Providers rows) and #133 (these rows: Down and Up stayed on the first card): a row that is a button inside its own child group of a vertical grouplist does not take a
    # plain control id as the place Up / Down go; SetFocus(id) in the same tag does (providerspage.navigate). The conditions already written stay.
    for node in root.iter('control'):
        if node.get('type') == 'button' and node.get('id') and (9740 <= int(node.get('id')) <= 9769 or node.get('id') == '9001'):
            for tag in ('onup', 'ondown'):
                for target in node.findall(tag):
                    if (target.text or '').isdigit():
                        target.text = 'SetFocus(%s)' % target.text
    return ET.tostring(root, encoding='unicode')


PLAY_IDS = ('9005', '9006', '9007', '9008')           # the game page's Play and Play anyway capsules (sports_game_page.AUTO, AUTO_SLOW)


def center_play(page_xml):
    """The Sports game pages' Play / Remind me capsules sat at the phone's left margin on the wide canvas (owner photos 2026-12-13: "the play button aint center").
    place() stretches their group over the whole canvas (a real build showed the group at 72 and 2953 wide, the 972-wide button at its left edge), so moving the group does nothing:
    the capsule's own parts (the button, the icon and label list) are shifted so the button is centred in the group. Runs inside compact(), so the group is as wide as the virtual canvas."""
    root = ET.fromstring(page_xml)
    for node in root.iter('control'):
        if node.get('type') != 'group':
            continue
        buttons = [c for c in node.findall('control') if c.get('id') in PLAY_IDS]
        if not buttons:
            continue
        group_w, button_w = _num(node, 'width'), _num(buttons[0], 'width')
        if not group_w or not button_w:
            continue
        shift = (group_w - button_w) // 2 - (_num(buttons[0], 'left') or 0)
        for c in node.findall('control'):
            if c.find('left') is None:
                ET.SubElement(c, 'left').text = '0'
            _set(c, 'left', (_num(c, 'left') or 0) + shift)
        for label in node.iter('label'):    # approved sources mockup (2026-12-13): the capsule says "Play best source"
            if (label.text or '') == 'Play' and any(c.get('id') == '9005' for c in buttons):
                label.text = 'Play best source'
    # The checking bar under "Sources" came out broken on the wide page (pieces drawn apart: owner photo 2026-12-13) and the approved sources mockup has none: "N ready, M checking" says it.
    for parent in root.iter('control'):
        for child in list(parent.findall('control')):
            if child.get('type') == 'group' and 'sources.bar' in (child.findtext('visible') or ''):
                parent.remove(child)
    return ET.tostring(root, encoding='unicode')


CARD_PAD = 30               # the text and the play disc sit this far inside each source card
PLAY_SOURCE, SCROLL_PLAY = 51000, 51100   # the round play button of source row n (sports_game.py PLAY_SOURCE / SCROLL_PLAY)
MEDIA, SURFACE, WHITE, GREY, ACCENT = 'special://skin/extras/portrait/', 'FF1C1C1E', 'FFFFFFFF', '99EBEBF5', 'FF4FA8FF'   # portrait.py tokens


def source_cards(page_xml):
    """The game page's source rows as the approved Windows sources mockup draws them (docs/design/windows-sports-sources-mockups.html, 2026-12-13): each row on its own rounded
    SURFACE card (no hairlines), titled by its picture size; a row still being checked shows its size, "Measuring speed…" and a blue "Checking…" chip (no grey placeholder bars, no
    spinner); a row that did not start (pill 'dead', listed after "Show it") is dimmed and says so. The "1 more did not start. Show it" link spans the column so it is never cut
    off, and "Team v Team" with the league sits beside the back arrow. Runs after compact()'s place(), on the row's own phone coordinates (54 to 1026, ROW_H high)."""
    root = ET.fromstring(page_xml)
    lst = next(c for c in root.iter('control') if c.get('id') == '9300')
    for row in list(lst.iter('control')):
        visible = row.findtext('visible') or ''
        if row.get('type') != 'group' or not visible.startswith('!String.IsEmpty(Window().Property(source.') or not visible.split('source.')[1].split('.')[1].startswith('pill)'):
            continue
        key = 'source.%s.' % visible.split('source.')[1].split('.')[0]
        pill = lambda value: 'String.IsEqual(Window().Property(%spill),%s)' % (key, value)
        busy = '[%s | %s]' % (pill('checking'), pill('waiting'))
        height = _num(row, 'height') or 140
        kept = []
        for c in row.findall('control'):
            v = c.findtext('visible') or ''
            tex = c.findtext('texture') or ''
            if (key + 'pos)') in v or v == pill('waiting') or 'ring.png' in tex:
                row.remove(c)                                   # hairlines, grey placeholders, the spinner and the faint ring
                continue
            if c.get('type') == 'grouplist' and v == pill('checking'):
                row.remove(c)                                   # the dimmed title: the white one shows for every row now
                continue
            if c.get('type') == 'grouplist' and v == pill('ready'):
                c.find('visible').text = '!String.IsEmpty(Window().Property(%spill))' % key
            if c.get('type') == 'label' and (c.findtext('label') or '') == 'Checking\u2026':
                c.find('label').text = 'Measuring speed\u2026'
                c.find('visible').text = busy
            if 'pill_96.png' in tex and '!String.IsEqual' in v or ('play.png' in tex and '!String.IsEqual' in v):
                c.find('visible').text = '[%s | %s] + !String.IsEqual(Window().Property(%sbest),true)' % (pill('ready'), busy, key)   # the go button on every live row
            kept.append(c)
        disc_left = None
        for c in row.findall('control'):
            if c.get('type') == 'button':
                continue
            left = _num(c, 'left')
            if left is None:
                continue
            if 'pill_96.png' in (c.findtext('texture') or '') or 'play.png' in (c.findtext('texture') or ''):
                _set(c, 'left', left - CARD_PAD)
                if 'pill_96.png' in (c.findtext('texture') or ''):
                    disc_left = left - CARD_PAD
            else:
                _set(c, 'left', left + CARD_PAD)
        dead = pill('dead')
        for c in row.findall('control'):   # a row that did not start: its title and "Did not start", dimmed
            if c.get('type') == 'label' and 'meta)' in (c.findtext('label') or '') and c.findtext('visible', '').startswith(pill('ready') + ' + String.IsEqual'):
                c.find('visible').text = '[%s | %s] + String.IsEqual(Window().Property(%sbars),0)' % (pill('ready'), dead, key)
        tap = next((c for c in row.findall('control') if c.get('type') == 'button'), None)
        card_left, card_w = (_num(tap, 'left'), _num(tap, 'width')) if tap is not None else (54, 972)   # the row as placed: stretched over the page (PC #139: the card stayed 972 at the left)
        for c in row.findall('control'):   # the line under the size sat on the card's bottom edge (PC #139): it and the speed bars move up
            top = _num(c, 'top')
            if c.get('type') != 'button' and top is not None and top >= 80 and 'pill_96.png' not in (c.findtext('texture') or '') and 'play.png' not in (c.findtext('texture') or ''):
                _set(c, 'top', top - 10)
        card = ET.fromstring('<control type="image"><left>%d</left><top>4</top><width>%d</width><height>%d</height>'
                             '<texture border="43" colordiffuse="%s">%srow_only.png</texture></control>' % (card_left or 54, card_w or 972, height - 8, SURFACE, MEDIA))
        row.insert(0, card)
        if disc_left is not None:
            chip_w, chip_h = 220, 56
            chip = ET.fromstring('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>'
                                 '<control type="image"><left>0</left><top>0</top><width>%d</width><height>%d</height><texture border="28" colordiffuse="330A84FF">%spill_56.png</texture></control>'
                                 '<control type="label"><left>0</left><top>0</top><width>%d</width><height>%d</height><font>p_foot_b</font><textcolor>%s</textcolor><align>center</align>'
                                 '<aligny>center</aligny><label>Checking\u2026</label></control></control>'
                                 % (disc_left - 24 - chip_w, (height - chip_h) // 2, chip_w, chip_h, busy, chip_w, chip_h, MEDIA, chip_w, chip_h, ACCENT))
            row.append(chip)
        if disc_left is not None and tap is not None and (tap.get('id') or '').isdigit():
            # The round play button is a focus target of its own (advisor, #139 item 9): the row opens "what was checked", this plays. Right from the row reaches it.
            ident = int(tap.get('id'))
            n = ident - 50000 if ident < 50100 else ident - 50100
            play_id = (PLAY_SOURCE if ident < 50100 else SCROLL_PLAY) + n
            button = ET.fromstring('<control type="button" id="%d"><left>%d</left><top>%d</top><width>92</width><height>92</height><label></label>'
                                   '<texturefocus border="46" colordiffuse="4DFFFFFF">%spill_96.png</texturefocus><texturenofocus />'
                                   '<visible>![%s | %s]</visible><onleft>%d</onleft></control>'
                                   % (play_id, disc_left, (height - 92) // 2, MEDIA, pill('dead'), 'String.IsEmpty(Window().Property(%spill))' % key, ident))
            for tag in ('onup', 'ondown'):
                for d in tap.findall(tag):
                    button.append(ET.fromstring(ET.tostring(d, encoding='unicode')))
            for d in tap.findall('onright'):
                tap.remove(d)
            ET.SubElement(tap, 'onright').text = str(play_id)
            row.append(button)
        row.append(ET.fromstring('<animation effect="fade" start="100" end="55" time="0" condition="%s">Conditional</animation>' % dead))
    for c in lst.iter('control'):           # "1 more did not start. Show it" / "Hide the ones that did not start": the whole column wide
        if c.get('id') == '9012':
            _set(c, 'left', 54)
            _set(c, 'width', 972)
    for parent in lst.iter('control'):   # the Windows mockup's loading card: "Looking for sources" and what happens next (frame 1)
        for c in list(parent.findall('control')):
            if c.get('type') == 'label' and (c.findtext('label') or '') == 'Searching for sources':
                c.find('label').text = 'Looking for sources'
                _set(c, 'top', 22)
                _set(c, 'height', 70)
                sub = ET.fromstring(ET.tostring(c, encoding='unicode'))
                sub.find('label').text = 'This usually takes a few seconds. They appear here as they are found.'
                sub.find('font').text = 'p_sub'
                sub.find('textcolor').text = GREY
                _set(sub, 'top', 96)
                _set(sub, 'height', 60)
                parent.insert(list(parent).index(c) + 1, sub)
    header = lst.findall('control')[0]
    title = ('<control type="label"><left>150</left><top>12</top><width>900</width><height>60</height><font>p_h3</font><textcolor>%s</textcolor><aligny>center</aligny>'
             '<label>[B]%s[/B]</label><visible>%s</visible></control>')
    header.append(ET.fromstring(title % (WHITE, '$INFO[Window().Property(away.name)] v $INFO[Window().Property(home.name)]',
                                         '!String.IsEqual(Window().Property(event),true) + !String.IsEmpty(Window().Property(home.name))')))
    header.append(ET.fromstring(title % (WHITE, '$INFO[Window().Property(away.name)]', 'String.IsEqual(Window().Property(event),true)')))
    header.append(ET.fromstring('<control type="label"><left>150</left><top>72</top><width>900</width><height>46</height><font>p_sub</font><textcolor>%s</textcolor><aligny>center</aligny>'
                                '<label>$INFO[Window().Property(info.title)]</label></control>' % GREY))
    return ET.tostring(root, encoding='unicode')


def game_page(page_xml):
    """The game page's own finish: the centred Play, then the source cards and the title row."""
    return source_cards(center_play(page_xml))


HERO_SCALE = 0.78
COMPACT = 0.62              # the game page is laid out on a canvas 1 / 0.75 larger and drawn at 75 %: the phone's type and buttons are too big for a desktop window


def compact(page_xml, zoom=COMPACT, finish=None):
    """The Sports game page, drawn smaller so more of it fits (owner, 2026-12-10: "really zoomed in ... could be remade so more can fit"). The page is placed on a
    virtual canvas 1 / zoom times the window (place() with a wider frame, so the cards, rules and the two teams still span margin to margin) and the whole column
    is zoomed down about the top left corner. Kodi maps the mouse through the zoom. Ids, properties, actions and focus order are untouched."""
    global FRAME_W, FRAME_H, NEW_W, RIGHT
    width, height = int(round(1920 / zoom)), int(round(1080 / zoom))
    saved = (FRAME_W, FRAME_H, NEW_W, RIGHT)
    FRAME_W, FRAME_H, NEW_W = width, height, width - 2 * (54 + SHIFT)
    RIGHT = NEW_W - OLD_W
    try:
        placed = place(page_xml, stretch=True, header=True)
        if finish:
            placed = finish(placed)
    finally:
        FRAME_W, FRAME_H, NEW_W, RIGHT = saved
    root = ET.fromstring(placed)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    _set(column, 'width', width)
    _set(column, 'height', height)
    for node in column.findall('control'):
        if node.get('type') == 'image' and _num(node, 'width') == 1920:
            _set(node, 'width', width)                                   # the page's own backdrop
        elif node.get('type') == 'group' and node.get('id') == '9200':
            _set(node, 'left', (width - 1080) // 2)                      # the skin's tab bar stays a centred 1080 column
    column.append(ET.fromstring('<animation effect="zoom" start="%d" end="%d" time="0" center="0,0" condition="true">Conditional</animation>'
                                % (zoom * 100, zoom * 100)))
    return ET.tostring(root, encoding='unicode')




def game_hero(page_xml):
    """The game page's hero (the two crests, the time, the names) is drawn for a phone screen and fills a whole desktop window. It is scaled down about
    its own centre and slid back up to its top edge; the group's height shrinks with it so everything below moves up. Kodi zooms about the centre of the group's already shrunk box, hence the lift. The scale is a drawing effect only:
    Kodi maps the mouse through it, and the hero holds no controls."""
    root = ET.fromstring(page_xml)
    lst = next(c for c in root.iter('control') if c.get('id') == '9300')
    for node in lst.findall('control'):
        visible = node.findtext('visible') or ''
        height = _num(node, 'height')
        if node.get('type') == 'group' and 'hero.lines' in visible and height:
            _set(node, 'height', height * HERO_SCALE)
            lift = height * HERO_SCALE * (1 - HERO_SCALE) / 2
            node.append(ET.fromstring('<animation effect="zoom" start="%d" end="%d" time="0" center="auto" condition="true">Conditional</animation>'
                                      % (HERO_SCALE * 100, HERO_SCALE * 100)))
            node.append(ET.fromstring('<animation effect="slide" start="0,0" end="0,%d" time="0" condition="true">Conditional</animation>' % -lift))
    return ET.tostring(root, encoding='unicode')


def _slot_control(node, kind_row):
    """One control of a Favourites manager row (drawn for a 54..1026 card) moved onto the wide card 72..1848: the card, its tap area and its rules span
    it; the icon, the words and the thumbnail keep the left edge (the words get the extra room); the chevron, the count pill and a right-aligned
    count keep the right edge."""
    left, width, top, height = _num(node, 'left'), _num(node, 'width'), _num(node, 'top'), _num(node, 'height')
    if left is None or width is None:
        return
    kind = node.get('type')
    align = node.findtext('align') or ''
    if height == 128 and left == 54 and width == 972 and kind in ('image', 'label'):      # the one big pill ("Answer One by One")
        _set(node, 'left', 660)
        _set(node, 'width', 600)
    elif left == 54 and width == 972:
        _set(node, 'left', 72)
        _set(node, 'width', 1776)
    elif left == 84 and width == 942 and height == 3:                                      # the rule between rows
        _set(node, 'left', 102)
        _set(node, 'width', 1746)
    elif left >= 776 or (align == 'right' and left + width >= 900):
        _set(node, 'left', left + RIGHT + SHIFT)
    elif kind == 'textbox' and left == 74 and width == 932:                               # a note under a list
        _set(node, 'left', 92)
        _set(node, 'width', 1600)
    elif left == 84 and width == 912:                                                      # a section caption
        _set(node, 'left', 102)
        _set(node, 'width', 1716)
    else:
        _set(node, 'left', left + SHIFT)
        if kind in ('label', 'textbox') and align not in ('center', 'right'):
            _set(node, 'width', width + RIGHT)


def _stats(group, count):
    """The Favourites landing's counts: tiles spread evenly over the wide card."""
    gap, inner, first = 20, 1736, 92
    tile = (inner - gap * (count - 1)) / count
    kids = [c for c in group.findall('control') if c.get('type') in ('image', 'label', 'textbox')]
    for n in range(count):
        image, label, caption = kids[n * 3:n * 3 + 3]
        x = first + n * (tile + gap)
        _set(image, 'left', x)
        _set(image, 'width', tile)
        for text in (label, caption):
            _set(text, 'left', x + 24)
            _set(text, 'width', tile - 40)


def fav_manage(page_xml):
    """IOSFavManage across the screen (landing, needs your answer, not found, duplicates): compact header, every row drawn on the wide card."""
    root = ET.fromstring(page_xml)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    _set(column, 'left', 0)
    _set(column, 'width', 1920)
    _fav_header(column)
    for node in column.findall('control'):
        if node.get('type') == 'image' and _num(node, 'width') == 1080:
            _set(node, 'width', 1920)
        elif node.get('type') == 'group' and _num(node, 'left') == 54 and _num(node, 'width') == 108:
            _set(node, 'left', 72)                                    # the back arrow
        elif node.get('type') == 'grouplist':
            _set(node, 'width', 1920)
            _set(node, 'top', _num(node, 'top') - FAV_LIFT)
            for slot in node.findall('control'):
                if slot.get('type') != 'group':
                    continue
                visible = slot.findtext('visible') or ''
                if _num(slot, 'width') == 1080:
                    _set(slot, 'width', 1920)
                if 'Property(seg.count)' in visible and 'seg.count),' not in visible:
                    for inner in slot.iter('control'):                                      # the segmented control keeps its width, centred
                        if inner is not slot and _num(inner, 'left') is not None:
                            _set(inner, 'left', _num(inner, 'left') + 420)
                    continue
                for inner in slot.iter('control'):
                    if inner is not slot:
                        _slot_control(inner, visible)
                if '.kind),stats)' in visible:
                    for group in slot.findall('control'):
                        if group.get('type') == 'group':
                            tiles = sum(1 for c in group.findall('control') if c.get('type') == 'image')
                            if tiles in (3, 4):
                                _stats(group, tiles)
    for font in root.iter('font'):                              # board 3: the desktop sizes (the phone's p_* fonts are 30-92 and made the rows huge)
        font.text = FAV_FONTS.get(font.text, font.text)
    back = next((c for c in root.iter('control') if c.get('id') == '9001'), None)
    lst = next((c for c in root.iter('control') if c.get('id') == '9500'), None)
    if back is not None and lst is not None:                    # keyboard: Down from the arrow reaches the first thing on screen, Up from the list comes back
        tappable = ('row', 'row2', 'poster', 'stats', 'button', 'link')            # favourites_manager_page.TAPPABLE
        stops = [(9021, '!String.IsEmpty(Window().Property(seg.count))')]
        for n in range(12):
            stops.append((9700 + n, ' | '.join('String.IsEqual(Window().Property(r.%d.kind),%s)' % (n, k) for k in tappable)))
        for target, condition in stops:
            down = ET.SubElement(back, 'ondown')
            down.text = str(target)
            down.set('condition', condition)
        nodes = {}
        for c in root.iter('control'):                      # one tap button per drawing kind shares a slot's id
            if c.get('id') and c.get('id').isdigit():
                nodes.setdefault(int(c.get('id')), []).append(c)
        kind = lambda m: ' | '.join('String.IsEqual(Window().Property(r.%d.kind),%s)' % (m, k) for k in tappable)
        reach = 4
        for n in range(70):
            for node in nodes.get(9700 + n, []):
                for m in range(n + 1, min(70, n + 1 + reach)):
                    ET.SubElement(node, 'ondown', condition=kind(m)).text = str(9700 + m)
                for m in range(n - 1, max(-1, n - 1 - reach), -1):
                    ET.SubElement(node, 'onup', condition=kind(m)).text = str(9700 + m)
                ET.SubElement(node, 'onup').text = '9001'
        for seg in (9021, 9022, 9023):
            for node in nodes.get(seg, []):
                for old in node.findall('ondown'):
                    node.remove(old)
                for m in range(12):
                    ET.SubElement(node, 'ondown', condition=kind(m)).text = str(9700 + m)
        if lst.find('onup') is None:
            ET.SubElement(lst, 'onup').text = '9001'
    return ET.tostring(root, encoding='unicode')


FAV_FONTS = {'p_pill': 'wd_button', 'p_foot': 'wd_caption', 'p_foot_b': 'wd_body', 'p_cap': 'wd_caption', 'p_sub': 'wd_body', 'p_h3': 'wd_heading', 'p_body': 'wd_body', 'p_btn': 'wd_button', 'p_tab': 'wd_caption'}
FAV_PAGES = ('IOSFavManage.xml', 'IOSFavPick.xml')
FAV_LIFT = 100              # the title sits beside the arrow, so everything under the header moves up this much


def _fav_header(column):
    """The Favourites manager pages: the title beside the arrow (wd_page), the blue "where back goes" line under it, the grey line under that."""
    for node in column.findall('control'):
        label = node.findtext('label') or ''
        if node.get('type') not in ('label', 'textbox'):
            continue
        if 'Property(back)' in label:
            for tag, value in (('left', 172), ('top', 92), ('width', 1200), ('height', 44)):
                _set(node, tag, value)
            node.find('font').text = 'wd_caption'
        elif 'Property(title)' in label:
            for tag, value in (('left', 172), ('top', 18 if node.get('type') == 'label' else 30), ('width', 1500), ('height', 80)):
                _set(node, tag, value)
            node.find('font').text = 'wd_page'
        elif 'Property(sub)' in label:
            for tag, value in (('left', 82), ('top', 150), ('width', 1756), ('height', 46)):
                _set(node, tag, value)
            node.find('font').text = 'wd_body'


def fav_pages(page_xml, pick=False):
    """The Favourites manager (IOSFavManage: landing, needs your answer, not found, duplicates) and the poster picker (IOSFavPick), across the screen.
    place(stretch=True) has widened the rows; this makes the header compact and, on the picker, fits one row of posters and the two choices on a 1080 screen:
    Skip This One sits at the right of the title and Search Another Name is a pill at the foot."""
    root = ET.fromstring(page_xml)
    column = [c for c in root.find('controls').findall('control') if c.get('type') == 'group'][-1]
    _fav_header(column)
    for node in column.findall('control'):
        if node.get('id') == '9500' or node.get('id') == '9501':
            _set(node, 'top', _num(node, 'top') - FAV_LIFT)
    if pick:
        for node in column.findall('control'):
            ident = node.get('id')
            if ident in ('9600', '9601'):
                top = 250 if ident == '9600' else 390
                _set(node, 'top', top)
                _set(node, 'height', 940 - top if ident == '9600' else 1080 - top)
            elif node.get('type') == 'group' and 'Property(search)' in (node.findtext('visible') or '') and node.findtext('top') == '392':
                _set(node, 'top', 250)
            elif ident == '9032':
                for tag, value in (('left', 1428), ('top', 18), ('width', 420), ('height', 80)):
                    _set(node, tag, value)
                node.find('align').text = 'right'
            elif node.get('type') == 'group' and 'Property(other)' in (node.findtext('visible') or ''):
                pill = [c for c in node.findall('control') if c.get('type') == 'group' and _num(c, 'top') == 1770][0]
                _set(pill, 'top', 950)
                _set(pill, 'left', 660)
                for inner in pill.iter('control'):
                    if inner is not pill:
                        for tag in ('left', 'width'):
                            if _num(inner, tag) is not None:
                                _set(inner, tag, _num(inner, tag) * 600 / 972)
                _set(pill, 'width', 600)
    return ET.tostring(root, encoding='unicode')


SCROLL_BAR = 9399
SCROLL_OPEN = '<control type="grouplist" id="9300">'


def add_scrollbar(text):
    """A slim scroll bar at the right edge for a page whose content runs below the screen (owner 2026-12-13: "you just cant scroll, we need a scroll wheel or scroll bar, whatever is applied to
    home"). The wheel is mapped to Up / Down, which only scrolls when something focusable lies below; the bar can be dragged or clicked and shows only when the page is longer than the screen
    (the same bar as the Home hubs: home.scrollbar). It is linked from the page's scrolling column (grouplist 9300) with `pagecontrol`."""
    opener = SCROLL_OPEN if SCROLL_OPEN in text else ('<control type="grouplist" id="9099">' if '<control type="grouplist" id="9099">' in text else '')
    if not opener or ('id="%d"' % SCROLL_BAR) in text:
        return text
    tex = lambda tag, colour: '<%s colordiffuse="%s">special://skin/extras/portrait/white.png</%s>' % (tag, colour, tag)
    bar = ('<control type="scrollbar" id="%d"><left>1902</left><top>130</top><width>10</width><height>940</height>%s%s%s<textureslidernib /><textureslidernibfocus />'
           '<orientation>vertical</orientation><showonepage>false</showonepage></control>'
           % (SCROLL_BAR, tex('texturesliderbackground', '12FFFFFF'), tex('texturesliderbar', '55FFFFFF'), tex('texturesliderbarfocus', 'CCFFFFFF')))
    list_id = opener.split('id="')[1].split('"')[0]
    bar = bar.replace('<orientation>', '<onup>%s</onup><onleft>%s</onleft><orientation>' % (list_id, list_id), 1)
    text = text.replace(opener, opener + '<pagecontrol>%d</pagecontrol>' % SCROLL_BAR, 1)
    at = text.rfind('</controls>')
    text = text[:at] + bar + text[at:] if at >= 0 else text
    return wheel_to_bar(text, list_id)


FOCUSABLE = ('button', 'togglebutton', 'radiobutton', 'edit', 'slider')


def wheel_to_bar(text, list_id):
    """The wheel is Up / Down (keymaps/desktop.xml), so a page stopped scrolling where nothing below could take focus: the game page's stats and plays, Live Now's
    last cards (owner and tester, PC #139). Every control in the scrolling column whose Down has no plain target gets the scroll bar as its last Down: once
    nothing below takes focus, the bar does, and Kodi's bar scrolls its list on Up / Down (and the wheel) itself. Up at the top of the bar goes back into the list."""
    head = ''
    if text.startswith('<?xml'):
        head, text = text.split('\n', 1)
        head += '\n'
    root = ET.fromstring(text)
    lst = next((c for c in root.iter('control') if c.get('id') == list_id), None)
    if lst is None:
        return head + text
    for node in lst.iter('control'):
        if node.get('type') not in FOCUSABLE or not node.get('id'):
            continue
        if any(not d.get('condition') for d in node.findall('ondown')):
            continue                                     # it already goes somewhere when nothing else is on screen
        ET.SubElement(node, 'ondown').text = str(SCROLL_BAR)
    return head + ET.tostring(root, encoding='unicode')


BAR_PAGES = ('IOSFavourites.xml', 'IOSLibraryFiles.xml', 'IOSLibraryStatus.xml')     # long desktop pages built by their own modules (favourites, librarymanager, status): a scrolling column 9300 and no bar


def install_bars(skin, pages=BAR_PAGES):
    """The slim draggable bar (add_scrollbar) for the pages above, run after their own installs. A page that is not there yet is skipped; a second run changes nothing."""
    done = []
    for name in pages:
        target = Path(skin) / '1080i' / name
        if not target.is_file():
            continue
        text = target.read_text(encoding='utf-8')
        new = add_scrollbar(text)
        if new != text:
            target.write_text(new, encoding='utf-8')
            done.append(name)
    return done


def install(skin, pages=PAGES, lists=LISTS):
    done = []
    for name in lists:
        target = Path(skin) / '1080i' / name
        if not target.is_file():
            raise ValueError('Place the shared page first (column.install): ' + name)
        text = target.read_text(encoding='utf-8')
        if name == 'IOSSportsLive.xml':
            new = live_now(place(text, stretch=True, header=True))       # the Live cards keep the 1920 layout (their pictures are placed by live_now); zoom is for the other pages
        else:
            new = compact(text, finish=game_page if name == 'IOSSportsGame.xml' else center_play) if name in ('IOSSportsGame.xml', 'IOSSportsGameFacts.xml') else compact(text)
        new = add_scrollbar(new)
        if new != text:
            target.write_text(new, encoding='utf-8')
            done.append(name)
    for name in FAV_PAGES:
        target = Path(skin) / '1080i' / name
        if not target.is_file():
            raise ValueError('Place the shared page first (column.install): ' + name)
        text = target.read_text(encoding='utf-8')
        new = fav_pages(place(text, stretch=True), pick=True) if name == 'IOSFavPick.xml' else fav_manage(text)
        if new != text:
            target.write_text(new, encoding='utf-8')
            done.append(name)
    for name in pages:
        target = Path(skin) / '1080i' / name
        if not target.is_file():
            raise ValueError('Place the shared page first (column.install): ' + name)
        text = target.read_text(encoding='utf-8')
        new = add_scrollbar(place(text))
        if new != text:
            target.write_text(new, encoding='utf-8')
            done.append(name)
    return done

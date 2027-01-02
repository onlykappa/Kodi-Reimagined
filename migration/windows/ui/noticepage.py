"""Windows-only Notifications page (owner approved 2026-12-19, 40 Design/windows-notifications-board/page.png).

The shared page (notifications_skin.page, stretched to the window by fullwidth.py) puts the four filters in a segmented switch over one full-width list. On the PC:
  - the filters are a column on the left (All, General, Downloads, Problems), each with its glyph tile and how many messages it holds (count.<key>, set by
    notifications.py), the chosen one lit;
  - under them a "Working now: N" card (live.count) that says downloads and copies keep running while a video plays;
  - the list (RUNNING NOW, the messages under TODAY / EARLIER, the Fix links) is the right column, 1344 wide, its rows moved by fullwidth's rules;
  - the title sits beside the back button at the top, Clear All stays at the top right.
Ids, properties and the page script are the shared ones: the filter buttons keep 9101-9104, so notifications.py needs no change for them. Runs after fullwidth.
"""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fullwidth  # noqa: E402
import portrait as p  # noqa: E402

NAME = 'IOSNotifications.xml'
MARK = 'Windows notifications page'
COLUMN_LEFT = 36                 # the page's column group (fullwidth)
SIDE_X, SIDE_W = 36, 420         # the filter column, inside the column group (x 72 on screen)
LIST_X = 468                     # the list, inside the column group (x 504 on screen)
LIST_W = 1848 - LIST_X - 36      # 1344: ends 72 from the right edge
ROW_H = 96
SIDE_Y = 140
FILTERS = (('all', 'All', 'list.png', '8E8E93'), ('general', 'General', 'circle-info.png', '8E8E93'),
           ('downloads', 'Downloads', 'circle-down.png', '0A84FF'), ('problems', 'Problems', 'triangle-exclamation.png', 'FF453A'))
SURFACE, SURF2 = 'FF1C1C1E', 'FF2C2C2E'
MEDIA, ICONS = 'special://skin/extras/portrait/', 'special://skin/extras/icons/'


def _p(key):
    return '$INFO[Window().Property(%s)]' % key


def _image(x, y, w, h, texture, colour, extra='', border=None):
    b = ' border="%s"' % border if border else ''
    return ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><texture%s colordiffuse="%s">%s</texture>%s</control>'
            % (x, y, w, h, b, colour, texture, extra))


def _label(x, y, w, h, text, font, colour, align='left', extra=''):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><font>%s</font><textcolor>%s</textcolor><align>%s</align>'
            '<aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>' % (x, y, w, h, font, colour, align, text, extra))


def sidebar():
    """The filter column and the Working now card, as controls of the column group."""
    out = _image(SIDE_X, SIDE_Y, SIDE_W, ROW_H * len(FILTERS), MEDIA + 'r27.png', SURFACE, border=27)
    rows = ''
    for i, (key, title, glyph, tint) in enumerate(FILTERS):
        on = 'String.IsEqual(Window().Property(filter),%s)' % key
        focus = 'Control.HasFocus(%d)' % (9101 + i)
        row = _image(0, 0, SIDE_W, ROW_H, MEDIA + 'r21.png', 'FF2C2C2E', '<visible>%s | %s</visible>' % (on, focus), border=21)
        row += _image(26, 28, 40, 40, MEDIA + 'r21.png', '33' + tint, border=12)
        row += _image(26, 28, 40, 40, ICONS + glyph, 'FF' + tint, '<aspectratio>keep</aspectratio>')
        row += _label(86, 0, 240, ROW_H, title, 'wd_s_label', 'FFFFFFFF')
        row += _label(SIDE_W - 26 - 100, 0, 100, ROW_H, _p('count.%s' % key), 'wd_body', '99EBEBF5', 'right')
        if i:
            row += _image(26, 0, SIDE_W - 52, 2, MEDIA + 'white.png', '1FEBEBF5')
        row += ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus />'
                '<onright>9300</onright></control>' % (9101 + i, SIDE_W, ROW_H))
        rows += '<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s</control>' % (SIDE_X, SIDE_Y + i * ROW_H, SIDE_W, ROW_H, row)
    out += rows
    wy = SIDE_Y + ROW_H * len(FILTERS) + 24
    work = _image(0, 0, SIDE_W, 168, MEDIA + 'r27.png', SURFACE, border=27)
    work += _label(26, 18, SIDE_W - 52, 44, '[B]Working now: %s[/B]' % _p('live.count'), 'wd_body', 'FFFFFFFF')
    work += ('<control type="textbox"><left>26</left><top>62</top><width>%d</width><height>96</height><font>wd_caption</font><textcolor>99EBEBF5</textcolor>'
             '<label>Downloads keep going while you watch and slow down during playback.</label></control>' % (SIDE_W - 52))
    out += ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>168</height><visible>!String.IsEmpty(Window().Property(live.count))</visible>%s</control>'
            % (SIDE_X, wy, SIDE_W, work))
    return out


ROW_X, ROW_W, TEXT_X = 54, LIST_W - 108, 194      # a message card in the list, and where its words start (beside the 81 tile)
TITLE_W = ROW_X + ROW_W - TEXT_X - 190 - 20 - 40     # beside the time and the chevron


def rows(grouplist):
    """The message rows' words start beside the tile and use the card's width. (The full-width page moved a row's title and its divider towards the middle as if
    they were centred: a stretch rule meant for buttons; on the PC the title read 'Update available: buil'. The text box kept the phone's width.)"""
    for part in grouplist.findall('control'):
        if 'msg.' not in (part.findtext('visible') or ''):
            continue
        for c in part.findall('control'):
            label, kind = c.findtext('label') or '', c.get('type')
            if kind == 'grouplist' and c.find("control[@type='label']") is not None and '.title)' in (c.find("control[@type='label']").findtext('label') or ''):
                fullwidth._set(c, 'left', TEXT_X)
                fullwidth._set(c, 'width', TITLE_W)
                for inner in c.findall("control[@type='label']"):
                    width = inner.find('width')
                    if width is not None and width.get('max'):
                        width.set('max', str(TITLE_W - 100 if (c.findtext('visible') or '').startswith('!String.IsEmpty') else TITLE_W))      # the chip's variant leaves it room
            elif kind == 'textbox' and '.title)' in label:
                fullwidth._set(c, 'left', TEXT_X)
                fullwidth._set(c, 'width', TITLE_W)
            elif kind == 'textbox' and '.text)' in label:
                fullwidth._set(c, 'left', TEXT_X)
                fullwidth._set(c, 'width', ROW_X + ROW_W - TEXT_X - 32)
            elif kind == 'image' and c.findtext('height') == '3':
                fullwidth._set(c, 'left', TEXT_X)
                fullwidth._set(c, 'width', ROW_X + ROW_W - TEXT_X)


# Owner 2026-12-19 on the first build ("looks ugly, fix up the text"): the page kept the phone's fonts (title 92, headings and titles 40, text 35). The board's
# sizes on the PC: title 64, section headings small grey capitals, a message's title 28 bold, its text 26, times and lines 22.
FONTS = {'p_large': 'wd_title', 'p_title': 'wd_title', 'p_h2': 'wd_page', 'p_h3': 'wd_page', 'p_body': 'wd_body', 'p_sub': 'wd_body', 'p_pill': 'wd_s_label',
         'p_pill_s': 'wd_body', 'p_foot': 'wd_body', 'p_foot_b': 'wd_button', 'p_cap': 'wd_caption', 'p_btn': 'wd_button', 'p_row': 'wd_s_label', 'p_row_sub': 'wd_body'}
HEADING = 'wd_s_chip'       # RUNNING NOW, TODAY, EARLIER: 20 bold


def fonts(column):
    for c in column.iter('control'):
        font = c.find('font')
        if font is None or not (font.text or '').startswith('p_'):
            continue
        label = c.findtext('label') or ''
        heading = label in ('RUNNING NOW',) or label.endswith('.section)]') or label == "You're all caught up"
        font.text = HEADING if heading and label != "You're all caught up" else FONTS.get(font.text, font.text)


HEAD, TEXT, FIX, END = 9500, 9700, 9600, 9800      # + a message's number: the ids of its tap areas (notifications_skin)


def _set_moves(button, tag, targets, last):
    """`tag` on the button: the first target whose row is on screen, else `last`."""
    for old in button.findall(tag):
        button.remove(old)
    for condition, ident in targets:
        ET.SubElement(button, tag, {'condition': condition}).text = str(ident)
    ET.SubElement(button, tag).text = str(last)


CORNER, LINE = 43, 4          # the message card's corner (row_first.png, row_last.png) and the ring's line


def _end_ring(top):
    """The ring's first or last piece, round where the card is round: the square lines stood out of its corners (HOME PC, 2026-12-31)."""
    return p._draw_png(96, 48, lambda x, y: (255, 255, 255, int(round(255 * max(
        p.coverage(x, y if top else y + 48, 96, 96, CORNER) - p.coverage(x, y if top else y + 48, 96, 96, CORNER, LINE), 0)))))


PICTURES = {'notice_ring_first.png': lambda: _end_ring(True), 'notice_ring_last.png': lambda: _end_ring(False)}


def _edge(part, x, y, w, h, ident, when='', texture='white.png', border=None):
    shown = '<visible>Control.HasFocus(%d) | Control.HasFocus(%d)</visible>' % (ident, ident - HEAD + END) + ('<visible>%s</visible>' % when if when else '')
    part.append(ET.fromstring(_image(x, y, w, h, MEDIA + texture, 'FFFFFFFF', shown, border)))


def keys(root, grouplist):
    """The arrow keys and the wheel through the list (page check, 2026-12-27: from Clear All, Down went to the list and the ring was gone: the rows are groups, most of them hidden, and
    nothing moved). One stop per running card, per message and per Fix link, each naming the next one that is on screen; a white ring goes round the whole message.
    A message is several parts and the page scrolls only as far as the part in focus: Down stops on a message's LAST part and Up on its first, so the whole of it comes into view
    (test copy, 2026-12-27: the last message stayed half under the screen)."""
    stops = []
    for part in grouplist.findall('control'):
        shown = ' + '.join(v.text for v in part.findall('visible'))
        for button in part.iter('control'):
            if button.get('type') != 'button' or not (button.get('id') or '').isdigit():
                continue
            ident = int(button.get('id'))
            if TEXT < ident < TEXT + 100 or END < ident < END + 100:
                continue                          # the mouse's: the keys stop on the message's head
            if HEAD < ident < HEAD + 100:
                condition = '!String.IsEmpty(Window().Property(msg.%d.title))' % (ident - HEAD)
            else:
                condition = shown
            if ident not in [i for i, _ in stops]:
                stops.append((ident, condition))
    buttons = {}
    for button in grouplist.iter('control'):
        if button.get('type') == 'button' and (button.get('id') or '').isdigit():
            buttons.setdefault(int(button.get('id')), []).append(button)
    up = [(c, i) for i, c in stops]
    down = [(c, i - HEAD + END if HEAD < i < HEAD + 100 and i - HEAD + END in buttons else i) for i, c in stops]
    for n, (ident, _) in enumerate(stops):
        same = buttons[ident]
        if HEAD < ident < HEAD + 100:
            same = same + buttons.get(ident - HEAD + TEXT, []) + buttons.get(ident - HEAD + END, [])
        for button in same:
            _set_moves(button, 'ondown', down[n + 1:], int(button.get('id')))
            _set_moves(button, 'onup', up[:n][::-1], 9002)
            for old in button.findall('onleft'):
                button.remove(old)
            ET.SubElement(button, 'onleft').text = '9101'
    # the ring: the sides on every part of the message, the top on its head, the bottom on its end
    for part in grouplist.findall('control'):
        shown = ' + '.join(v.text for v in part.findall('visible'))
        number = shown.partition('msg.')[2].partition('.')[0]
        if not number.isdigit() or '.section' in shown:
            continue
        backs = [c for c in part.findall('control') if c.get('type') == 'image' and any(n in (c.findtext('texture') or '') for n in ('white.png', 'row_'))
                 and int(c.findtext('height') or 0) > 3 and int(c.findtext('width') or 0) > LIST_W // 2]
        height = part.findtext('height')
        if not backs or not height:
            continue
        x, w, h, ident = int(backs[0].findtext('left') or 0), int(backs[0].findtext('width')), int(height), HEAD + int(number)
        has = lambda wanted: any(c.get('id') == str(wanted) for c in part.iter('control'))
        name, border, y = (('row_first.png', '43,43,43,0', 0) if has(ident) else ('row_last.png', '43,0,43,43', h - LINE) if has(END + int(number)) else ('', None, 0))
        rounded = next((c.findtext('visible') for c in backs if name and (c.findtext('texture') or '').endswith(name)), '')      # the first and the last message of a card
        square = '![%s]' % rounded if rounded else ''
        if rounded:
            _edge(part, x, 0, w, h, ident, rounded, name.replace('row_', 'notice_ring_'), border)
        _edge(part, x, 0, LINE, h, ident, square)
        _edge(part, x + w - LINE, 0, LINE, h, ident, square)
        if name:
            _edge(part, x, y, w, LINE, ident, square)
    for button in [b for i, b in buttons.items() for b in b]:
        for old in button.findall('onright'):
            button.remove(old)
        ET.SubElement(button, 'onright').text = '9002'
    # from Clear All and the filters: the first row on screen, never the list itself
    for ident in ('9002', '9101', '9102', '9103', '9104'):
        for button in root.iter('control'):
            if button.get('id') == ident and button.get('type') == 'button':
                _set_moves(button, 'ondown' if ident == '9002' else 'onright', down, 9101 if ident == '9002' else ident)


def place(page_xml):
    head, _, body = page_xml.partition('\n<window')
    root = ET.fromstring('<window' + body)
    controls = root.find('controls')
    column = next(c for c in controls.findall('control') if c.get('type') == 'group' and c.findtext('width') == '1848')
    kids = column.findall('control')
    switch = [c for c in kids if c.get('id') in ('9101', '9102', '9103', '9104')]
    start = kids.index(switch[0]) - 2          # the track (r27) and the first lit segment (r21) before the first button
    end = next(i for i, c in enumerate(kids) if c.get('id') == '9300')
    for c in kids[start:end]:
        column.remove(c)                       # the segmented switch: its buttons come back in the filter column
    title = next(c for c in kids if c.get('type') == 'label' and (c.findtext('label') or '') == 'Notifications')
    title.find('left').text, title.find('top').text = '150', '30'
    grouplist = next(c for c in column.findall('control') if c.get('id') == '9300')
    grouplist.find('top').text = str(SIDE_Y - 10)
    fullwidth._set(grouplist, 'left', LIST_X)
    fullwidth.widen(grouplist, 1848, LIST_W - 1848)
    grouplist.find('width').text = str(LIST_W)
    rows(grouplist)
    fonts(column)
    clear = next((c for c in column.iter('control') if c.get('id') == '9002'), None)
    if clear is not None:      # the board's "Clear all": a dark pill at the top right
        for tag, value in (('left', 1848 - 36 - 200), ('top', 40), ('width', 200), ('height', 64)):
            fullwidth._set(clear, tag, value)
        clear.find('font').text = 'wd_button'
        for tag in ('align', 'aligny'):
            node = clear.find(tag) if clear.find(tag) is not None else ET.SubElement(clear, tag)
            node.text = 'center'
        for tag in ('texturenofocus', 'texturefocus'):
            node = clear.find(tag)
            if node is None:
                node = ET.SubElement(clear, tag)
            node.text, node.attrib = MEDIA + 'pill_72.png', {'border': '32', 'colordiffuse': 'FF2C2C2E' if tag == 'texturenofocus' else 'FF3A3A3C'}
        clear.find('focusedcolor').text = 'FFFFFFFF'
        for node in clear.findall('animation'):
            clear.remove(node)                             # the 70% dim on focus made it fainter still
        ring = ET.fromstring('<control type="image"><left>1608</left><top>36</top><width>208</width><height>72</height><texture border="32" colordiffuse="FF0A84FF">%spill_72.png</texture>'
                             '<visible>Control.HasFocus(9002)</visible></control>' % MEDIA)     # the app's blue focus ring: a blue pill 4 px larger than the button, drawn behind it (qc_box_line.png pinched into a lens at this height)
        for parent in column.iter():
            if clear in list(parent):
                parent.insert(list(parent).index(clear), ring)
                break
        for tag, value in (('ondown', '9300'), ('onleft', '9101')):   # the phone's targets are cards that are often hidden, so Down went nowhere
            node = clear.find(tag)
            if node is None:
                node = ET.SubElement(clear, tag)
            node.text = value
    if grouplist.find('onleft') is None:
        ET.SubElement(grouplist, 'onleft').text = '9101'
    index = list(column).index(grouplist)
    for n, node in enumerate(ET.fromstring('<x>%s</x>' % sidebar())):
        column.insert(index + n, node)
    keys(root, grouplist)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Kodi-iOS desktop: full width. %s (approved board, 2026-12-19) -->\n%s\n' % (MARK, ET.tostring(root, encoding='unicode'))


def install(skin):
    path = Path(skin) / '1080i' / NAME
    if not path.is_file():
        return []
    text = path.read_text(encoding='utf-8')
    if MARK in text:
        return []
    path.write_text(place(text), encoding='utf-8')
    media = Path(skin) / 'extras/portrait'
    media.mkdir(parents=True, exist_ok=True)
    for name, draw in PICTURES.items():
        (media / name).write_bytes(draw())
    return [NAME]

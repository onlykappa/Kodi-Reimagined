"""Shows one install help card (IOSInstallCard.xml) and says which button was pressed. The words come from install_cards.py. Python 3.8."""
NAME = 'IOSInstallCard.xml'
LEFT, RIGHT, ONE = 9201, 9202, 9203
TOP, LOW, LINK, STACKED = 9204, 9205, 9206, 9318      # two buttons under each other and a blue line (the VPN reminder, board addon-windows-08 screen 1)
BACK_ACTIONS = (9, 10, 92)
CARD, TILE, STEP, TITLE, BODY, BAR, HEADER, BUTTONS, FOOT, ROW = 9300, 9310, 9311, 9312, 9313, 9314, 9315, 9316, 9317, 9320
CARD_W, PAD = 1144, 52
X, IN = (1920 - CARD_W) // 2, CARD_W - 2 * PAD
# The tile at the top: an add-on's own picture ('addon'), or one of these: (glyph, its colour, the tile's).
AMBER = ('FFFF9F0A', '33FF9F0A')
PLAIN = ('FFC7C7CC', 'FF2C2C2E')
TILES = {'ok': ('check', 'FF30D158', '2E30D158'), 'wifi': ('wifi',) + AMBER, 'drive': ('drive',) + AMBER, 'boxoff': ('boxoff',) + PLAIN,
         'screen': ('screen',) + PLAIN, 'filex': ('filex',) + AMBER, 'lock': ('lock',) + AMBER, 'stop': ('stop',) + PLAIN, 'warn': ('warn',) + AMBER,
         'vpnoff': ('shieldx',) + AMBER, 'vpnok': ('shieldok', 'FF30D158', '2E30D158')}


def lines(text, width):
    """How many lines a centred text takes, at `width` characters a line (a safe count: words are not split)."""
    count, used = 0, 0
    for word in text.split():
        if used and used + 1 + len(word) <= width:
            used += 1 + len(word)
        else:
            count, used = count + 1, len(word)
    return count


def part_icon(row):
    name, _line, tag, mark = row
    if mark or not name:
        return ''
    if tag == 'VPN':
        return 'vpn'
    if tag == 'Installed':
        return 'check'
    return 'box' if 'repository' in name.lower() else 'plug'


def layout(spec):
    """(card height, {control id: top}) from the card's own top: only as high as what it shows. Sizes are the board's times two."""
    top, y = {}, PAD

    def place(ident, height, before=0):
        nonlocal y
        y += before
        top[ident] = y
        y += height

    place(TILE, 120)
    y += 24
    if spec.get('step'):
        place(STEP, 34)
        y += 8
    place(TITLE, 56 * lines(spec['title'], 44))
    if spec['body']:
        place(BODY, 40 * lines(spec['body'], 74), 12)
    if spec.get('step'):
        place(BAR, 16, 28)
    y += 28 if spec['rows'] else 12
    header = False
    for i, row in enumerate(spec['rows']):
        if row[3]:
            place(ROW + i, 60)
            continue
        if row[2] == 'Installed' and not header:
            header = True
            place(HEADER, 32, 8)
            y += 12
        place(ROW + i, 108)
        y += 12
    if spec.get('stack'):
        place(STACKED, 104 + 20 + 104 + 24 + 72, 16)
    elif spec['buttons']:
        place(BUTTONS, 104, 16)
    if spec['foot']:
        place(FOOT, 36 * lines(spec['foot'], 86), 24)
    return y + 44, top


def properties(spec):
    """The window properties of a card: every one the page reads, empty ones too, so a second card leaves nothing of the first."""
    out = {'title': spec['title'], 'body': spec['body'], 'foot': spec['foot'], 'step': spec.get('step', ''), 'pct': str(spec.get('pct', '')),
           'working': 'yes' if spec.get('step') else '', 'tile': spec.get('tile', 'addon'), 'letter': spec.get('letter', ''), 'picture': spec.get('picture', ''),
           'have': 'yes' if any(r[2] == 'Installed' and not r[3] for r in spec['rows']) else ''}
    buttons = list(spec['buttons'])
    if spec.get('stack'):
        out.update({'b1': '', 'b2': '', 's1': buttons[0], 's2': buttons[1], 'link': spec.get('link', '')})
    else:
        out.update({'b1': buttons[0] if buttons else '', 'b2': buttons[1] if len(buttons) > 1 else '', 's1': '', 's2': '', 'link': ''})
    for i in range(4):
        row = spec['rows'][i] if i < len(spec['rows']) else ('', '', '', '')
        for key, value in zip(('name', 'line', 'tag', 'mark'), row):
            out['r%d.%s' % (i, key)] = value
        out['r%d.icon' % i] = part_icon(row)
    return out


def focus_of(spec):
    """The button chosen first, or None on a card with nothing to press."""
    if spec.get('stack'):
        return TOP
    if not spec['buttons']:
        return None
    if len(spec['buttons']) == 1:
        return ONE
    return RIGHT if spec.get('focus') == 1 else LEFT


def pressed_of(control):
    """The button's place in the card: 0 for the first, 1 for the second, 2 for the blue line under them."""
    return 2 if control == LINK else 1 if control in (RIGHT, LOW) else 0


def close_on_quit(xbmc, dialog, done):
    """Kodi closing while a card is open: doModal must end, or the script holds up the quit."""
    monitor = xbmc.Monitor()
    while not done.is_set():
        if monitor.waitForAbort(0.2):
            dialog.close()
            return


def window(xbmc, xbmcgui, addon_path):
    """A card that can be shown and refilled (the steps of screen 3). ask(spec) waits for a button: its place, or None for Back."""

    class Card(xbmcgui.WindowXMLDialog):
        chosen = None
        spec = None
        waiting = False

        def onInit(self):
            self.fill(self.spec)

        def fill(self, spec):
            self.spec = spec
            for key, value in properties(spec).items():
                self.setProperty('ic.%s' % key, value)
            height, tops = layout(spec)
            card = self.getControl(CARD)
            start = (1080 - height) // 2
            card.setPosition(X, start)
            card.setHeight(height)
            for ident, top in tops.items():
                self.getControl(ident).setPosition(X + PAD + (8 if ident in (BAR, HEADER) else 0), start + top)
            if focus_of(spec) is None:
                return
            for _ in range(10):                 # a button appears a frame or more after its property is set (the first card after a start is slowest)
                xbmc.sleep(100)
                self.setFocusId(focus_of(spec))
                try:
                    if self.getFocusId() == focus_of(spec):
                        break
                except RuntimeError:            # nothing has the focus yet
                    pass

        def onClick(self, control):
            if control in (LEFT, RIGHT, ONE, TOP, LOW, LINK):
                self.chosen = pressed_of(control)
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.chosen = None
                self.close()

        def ask(self, spec):
            import threading
            self.spec, self.chosen = spec, None
            done = threading.Event()
            watch = threading.Thread(target=close_on_quit, args=(xbmc, self, done), daemon=True)
            watch.start()
            try:
                self.doModal()
            finally:
                done.set()
            return self.chosen

    return Card(NAME, addon_path, 'Default', '1080i')

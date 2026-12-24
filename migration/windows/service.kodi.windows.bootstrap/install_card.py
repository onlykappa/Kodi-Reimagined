"""Shows one install help card (IOSInstallCard.xml) and says which button was pressed. The words come from install_cards.py. Python 3.8."""
NAME = 'IOSInstallCard.xml'
LEFT, RIGHT, ONE = 9201, 9202, 9203
BACK_ACTIONS = (9, 10, 92)


def properties(spec):
    """The window properties of a card: every one the page reads, empty ones too, so a second card leaves nothing of the first."""
    out = {'title': spec['title'], 'body': spec['body'], 'foot': spec['foot'], 'step': spec.get('step', ''), 'pct': str(spec.get('pct', '')),
           'n': str(len(spec['rows'])), 'b1': spec['buttons'][0], 'b2': spec['buttons'][1] if len(spec['buttons']) > 1 else ''}
    for i in range(4):
        row = spec['rows'][i] if i < len(spec['rows']) else ('', '', '', '')
        for key, value in zip(('name', 'line', 'tag', 'mark'), row):
            out['r%d.%s' % (i, key)] = value
    return out


def focus_of(spec):
    if len(spec['buttons']) == 1:
        return ONE
    return RIGHT if spec.get('focus') == 1 else LEFT


def pressed_of(control):
    """The button's place in the card: 0 for the first, 1 for the second."""
    return 1 if control == RIGHT else 0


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
            xbmc.sleep(100)                     # a button appears a frame after its property is set; focused before that, nothing is chosen
            self.setFocusId(focus_of(spec))

        def onClick(self, control):
            if control in (LEFT, RIGHT, ONE):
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

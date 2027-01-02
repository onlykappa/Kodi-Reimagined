"""The number pad for a VPN's forwarded port (board v1.2/settings-20-p2p-port-mockups.html). Windows. Kodi's own number window cannot stay open on a wrong number, say why or offer
Automatic, so this is a window of its own with the same look (migration/windows/ui/portpad.py). Pad is the logic without Kodi. The number is shown on screen only, never logged."""
import vpn_port

NAME = 'IOSWinPort.xml'
CLEAR, DELETE, DONE, CLOSE, AUTOMATIC = 9820, 9821, 9822, 9823, 9824
DIGIT = 9830                      # 9830-9839
CARET = '[COLOR FF0A84FF]|[/COLOR]'
KEYS = {9830 + n: str(n) for n in range(10)}
KEYS.update({CLEAR: 'clear', DELETE: 'delete', DONE: 'done', CLOSE: 'close', AUTOMATIC: 'automatic'})
BACKSPACE = 0xF008                # Kodi's button code of that key; everywhere outside its own number window it means Back
LEAVE = (9, 10, 92, 216, 247, 257, 275)


class Pad(object):
    """`number`, `kind`: what the pill shows ('auto', 'yours' or ''). result: None while open and when nothing changes, else ('set', port) or ('automatic',)."""
    def __init__(self, number=None, kind=''):
        self.text = str(number or '')
        self.opened, self.kind = self.text, kind
        self.over = bool(self.text)      # the number it opened with: the first digit replaces it
        self.bad = self.closed = False
        self.result = None

    def press(self, key):
        """-> False once the pad closes."""
        if key.isdigit():
            if self.over:
                self.text = ''
            if len(self.text) < 5:
                self.text += key
            self.over = self.bad = False
        elif key in ('clear', 'delete'):
            self.text = '' if key == 'clear' else self.text[:-1]
            self.over = self.bad = False
        elif key == 'done' and self.text:
            port = vpn_port.parse(self.text)
            if port is None:
                self.bad = True
            else:
                self.closed = True
                if self.text != self.opened:      # the number it opened with, untouched: nothing was typed, so a found one stays a found one
                    self.result = ('set', port)
        elif key == 'automatic' and self.kind == 'yours':
            self.closed, self.result = True, ('automatic',)
        elif key == 'close':
            self.closed = True
        return not self.closed

    def props(self):
        return {'n.text': self.text + CARET, 'n.bad': '1' if self.bad else '', 'n.typed': '1' if self.text else '', 'n.own': '1' if self.kind == 'yours' else ''}


def digit_of(action, code):
    """The digit of a key on a real keyboard or remote, or ''."""
    if 58 <= action <= 67:
        return str(action - 58)
    if action and 0xF030 <= (code & 0xFFFF) <= 0xF039:
        return str((code & 0xFFFF) - 0xF030)
    return ''


def ask(number=None, kind=''):
    """-> ('set', port), ('automatic',) or None (closed: nothing changes)."""
    import xbmcaddon
    import xbmcgui
    pad = Pad(number, kind)

    class Window(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.paint()
            try:
                self.setFocusId(DIGIT + 1)
            except Exception:
                pass

        def paint(self):
            for key, value in pad.props().items():
                if value:
                    self.setProperty(key, value)
                else:
                    self.clearProperty(key)

        def do(self, key):
            if pad.press(key):
                self.paint()
            else:
                self.close()

        def onClick(self, control):
            if control in KEYS:
                self.do(KEYS[control])

        def onAction(self, action):
            ident, code = action.getId(), action.getButtonCode()
            digit = digit_of(ident, code)
            if digit:
                self.do(digit)
                self.setFocusId(DONE)      # typed on a keyboard: Enter is Done
            elif (code & 0xFFFF) == BACKSPACE:
                self.do('delete')
            elif ident in LEAVE:
                self.do('close')
    window = Window(NAME, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window
    return pad.result

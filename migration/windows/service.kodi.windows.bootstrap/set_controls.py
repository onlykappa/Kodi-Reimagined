"""The shared pop-ups of the Windows settings pages (Version 1.2 Set 2 board 11; drawn by migration/windows/ui/setcontrols.py).

choose(title, rows, current, sub)      pick one: rows are (label, grey line) pairs; returns the index picked, or -1 for Close / Back.
tick(title, rows, ticked, sub)         tick several: returns the set of ticked indexes after Save, or None for Cancel / Back.
number(title, value, low, high, step, unit, sub)   minus and plus: the new value after Done, or None for Close / Back.
ask(title, text, first, second, risky) a question: True for the second button (Turn on, Reset...), False for the first (Cancel) or Back.
                                       risky draws the second button red; focus starts on the first button, so a double press changes nothing.
message(title, text, button)           one button, OK.
type_text(title, text, sub, hidden)    the only keyboard: the typed text after Done, or None for Close / Back.
"""
import os

BACK_ACTIONS = (9, 10, 92)
LIST, CLOSE, SAVE, CANCEL = 9300, 9310, 9311, 9312
MINUS, PLUS, DONE_N, CLOSE_N = 9401, 9402, 9403, 9404
B1, B2 = 9501, 9502
EDIT, KEYS = 9601, 9610
SHIFT, SYMBOLS, SPACE, PASTE, DELETE, DONE_K, CLOSE_K, SHOW = 9621, 9622, 9623, 9624, 9625, 9626, 9627, 9628
LETTERS = '1234567890qwertyuiopasdfghjkl:zxcvbnm./-'
SYMBOL_KEYS = '1234567890@_!?#$%&*+=()[]{};\'"<>,^~|\\./-'


def _path():
    import xbmcaddon
    return xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')


def keys_for(shift, symbols):
    """The forty keys shown: letters (capitals with Shift) or symbols."""
    if symbols:
        return list(SYMBOL_KEYS)
    return [k.upper() if shift else k for k in LETTERS]


def step_value(value, step, low, high, direction):
    return max(low, min(high, value + direction * step))


def clipboard_text():
    """The text on the Windows clipboard ('' when there is none). Windows only."""
    if os.name != 'nt':
        return ''
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    if not user32.OpenClipboard(None):
        return ''
    try:
        handle = user32.GetClipboardData(13)          # CF_UNICODETEXT
        if not handle:
            return ''
        pointer = kernel32.GlobalLock(handle)
        try:
            return ctypes.wstring_at(pointer) if pointer else ''
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _dialog(name, cls):
    return cls(name, _path(), 'Default', '1080i')


def choose(title, rows, current=-1, sub='', several=False, ticked=()):
    import xbmcgui

    class Choice(xbmcgui.WindowXMLDialog):
        result = None

        def onInit(self):
            self.setProperty('sc.title', title)
            self.setProperty('sc.sub', sub)
            self.setProperty('sc.mode', 'several' if several else 'one')
            self.marks = set(ticked) if several else ({current} if current >= 0 else set())
            control = self.getControl(LIST)
            control.reset()
            for n, (label, line) in enumerate(rows):
                item = xbmcgui.ListItem(label, line or '')
                item.setProperty('ticked', 'true' if n in self.marks else '')
                control.addItem(item)
            self.setFocusId(LIST)
            if rows:
                control.selectItem(min(max(current, 0), len(rows) - 1) if not several else 0)

        def onClick(self, ident):
            if ident == LIST:
                n = self.getControl(LIST).getSelectedPosition()
                if not several:
                    self.result = n
                    self.close()
                    return
                self.marks ^= {n}
                self.getControl(LIST).getListItem(n).setProperty('ticked', 'true' if n in self.marks else '')
            elif ident == SAVE:
                self.result = set(self.marks)
                self.close()
            elif ident in (CLOSE, CANCEL):
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.close()
    dialog = _dialog('IOSChoice.xml', Choice)
    dialog.doModal()
    result = dialog.result
    del dialog
    if several:
        return result
    return -1 if result is None else result


def tick(title, rows, ticked=(), sub=''):
    return choose(title, rows, -1, sub, True, ticked)


def number(title, value, low, high, step=1, unit='', sub='Press − or +'):
    import xbmcgui

    class Number(xbmcgui.WindowXMLDialog):
        result = None

        def onInit(self):
            self.value = value
            self.setProperty('sn.title', title)
            self.setProperty('sn.sub', sub)
            self.show_value()
            self.setFocusId(MINUS)

        def show_value(self):
            self.setProperty('sn.value', '%s%s' % (self.value, unit))

        def onClick(self, ident):
            if ident in (MINUS, PLUS):
                self.value = step_value(self.value, step, low, high, -1 if ident == MINUS else 1)
                self.show_value()
            elif ident == DONE_N:
                self.result = self.value
                self.close()
            elif ident == CLOSE_N:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.close()
    dialog = _dialog('IOSNumber.xml', Number)
    dialog.doModal()
    result = dialog.result
    del dialog
    return result


def ask(title, text, first='Cancel', second='', risky=False):
    import xbmcgui

    class Ask(xbmcgui.WindowXMLDialog):
        result = False

        def onInit(self):
            for key, value in (('sa.title', title), ('sa.text', text), ('sa.b1', first), ('sa.b2', second), ('sa.danger', 'true' if risky else '')):
                self.setProperty(key, value)
            self.setFocusId(B1 + 10 if second else B1)      # the first (safe) button has the focus

        def onClick(self, ident):
            self.result = ident in (B2, B2 + 10)
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.close()
    dialog = _dialog('IOSAsk.xml', Ask)
    dialog.doModal()
    result = dialog.result
    del dialog
    return result


def message(title, text, button='OK'):
    ask(title, text, button, '')


def type_text(title, text='', sub='Type it, or paste what you copied.', hidden=False, hint=''):
    import xbmcgui

    class Keys(xbmcgui.WindowXMLDialog):
        result = None

        def onInit(self):
            self.shift = False
            self.symbols = False
            self.shown = False
            for key, value in (('sk.title', title), ('sk.sub', sub), ('sk.hint', hint), ('sk.password', 'true' if hidden else ''),
                               ('sk.symbolslabel', '@ _ #'), ('sk.shiftlabel', '⇧ Shift'), ('sk.showlabel', 'Show')):
                self.setProperty(key, value)
            self.edit = self.getControl(EDIT)
            if hidden:
                self.edit.setType(xbmcgui.INPUT_TYPE_PASSWORD, title)
            self.edit.setText(text)
            self.fill_keys()
            self.setFocusId(PASTE if not text else EDIT)

        def fill_keys(self):
            control = self.getControl(KEYS)
            position = control.getSelectedPosition() if control.size() else 0
            control.reset()
            for k in keys_for(self.shift, self.symbols):
                control.addItem(xbmcgui.ListItem(k))
            control.selectItem(max(0, position))
            self.setProperty('sk.symbolslabel', 'abc' if self.symbols else '@ _ #')

        def add(self, chunk):
            self.edit.setText(self.edit.getText() + chunk)

        def onClick(self, ident):
            if ident == KEYS:
                item = self.getControl(KEYS).getSelectedItem()
                if item:
                    self.add(item.getLabel())
                    if self.shift:              # one capital, as a phone keyboard does
                        self.shift = False
                        self.fill_keys()
            elif ident == SHIFT:
                self.shift = not self.shift
                self.symbols = False
                self.fill_keys()
            elif ident == SYMBOLS:
                self.symbols = not self.symbols
                self.shift = False
                self.fill_keys()
            elif ident == SPACE:
                self.add(' ')
            elif ident == PASTE:
                self.add(clipboard_text().strip())
            elif ident == DELETE:
                self.edit.setText(self.edit.getText()[:-1])
            elif ident == SHOW:
                self.shown = not self.shown
                self.edit.setType(xbmcgui.INPUT_TYPE_TEXT if self.shown else xbmcgui.INPUT_TYPE_PASSWORD, title)
                self.setProperty('sk.showlabel', 'Hide' if self.shown else 'Show')
            elif ident == DONE_K:
                self.result = self.edit.getText()
                self.close()
            elif ident == CLOSE_K:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS and self.getFocusId() != EDIT:
                self.close()
            elif action.getId() == 10:          # Esc in the text box still closes
                self.close()
    dialog = _dialog('IOSKeys.xml', Keys)
    dialog.doModal()
    result = dialog.result
    del dialog
    return result

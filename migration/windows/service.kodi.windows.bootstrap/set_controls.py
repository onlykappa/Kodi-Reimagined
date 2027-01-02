"""The shared pop-ups of the Windows settings pages (Version 1.2 Set 2 board 11; drawn by migration/windows/ui/setcontrols.py).

choose(title, rows, current, sub)      pick one: rows are (label, grey line) pairs; returns the index picked, or -1 for Close / Back.
tick(title, rows, ticked, sub)         tick several: returns the set of ticked indexes after Save, or None for Cancel / Back.
number(title, value, low, high, step, unit, sub)   minus and plus: the new value after Done, or None for Close / Back.
ask(title, text, first, second, risky) a question: True for the second button (Turn on, Reset...), False for the first (Cancel) or Back.
                                       risky draws the second button red; focus starts on the first button, so a double press changes nothing.
message(title, text, button)           one button, OK.
type_text(title, text, sub, hidden)    the one keyboard (Kodi's, drawn as board 11): the typed text after Done, or None for Close / Back.
"""
from shared import t      # what a caller says is translated here; anything not in the word list (a file or TV name) stays as it is

BACK_ACTIONS = (9, 10, 92)
LIST, CLOSE, SAVE, CANCEL = 9300, 9310, 9311, 9312
MINUS, PLUS, DONE_N, CLOSE_N = 9401, 9402, 9403, 9404
B1, B2 = 9501, 9502


def _path():
    import xbmcaddon
    return xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')


def step_value(value, step, low, high, direction):
    return max(low, min(high, value + direction * step))


def text_width(text, size):
    """About how wide the app's font draws this, in skin pixels. A little too much rather than too little: a card one line too tall is fine, a cut line is not."""
    return size * sum(0.32 if c in " ilj.,'|!:;ftrI()" else 0.88 if c in 'mwMW@%\u2026' else 0.70 if c.isupper() else 0.60 for c in text)


def text_lines(text, width, size):
    """How many lines the text takes in a box this wide, broken between words as Kodi does."""
    lines = 0
    for part in text.replace('[CR]', '\n').split('\n'):
        used = 0
        lines += 1
        for word in part.split():
            wide = text_width(word, size)
            if used and used + 0.32 * size + wide > width:
                lines += 1
                used = 0
            used += wide + (0.32 * size if used else 0)
    return lines


CARD_TEXT, NAME_SIZE, LINE_SIZE = 804, 36, 30         # setcontrols.py: the words' width in a question's 900 card, a row's name and its grey line
ROW_TEXT, SIDE_TEXT = 516, 260                        # a row's words after the tick; the most the grey line gets at the right


def choice_look(rows):
    """(window, side): the grey lines stand at the right of their rows when every one fits there; lines too long for a card 750 wide get the wider one."""
    lined = [(label, line) for label, line in rows if line]
    side = bool(lined) and all(text_width(line, LINE_SIZE) <= SIDE_TEXT and text_width(label, NAME_SIZE) * 1.05 <= ROW_TEXT - SIDE_TEXT - 14 for label, line in lined)
    wide = not side and any(text_width(line, 24) > ROW_TEXT for _, line in lined)
    return ('IOSChoiceWide.xml' if wide else 'IOSChoice.xml'), side


def _dialog(name, cls):
    return cls(name, _path(), 'Default', '1080i')


def choose(title, rows, current=-1, sub='', several=False, ticked=()):
    import xbmcgui
    title, sub, rows = t(title), t(sub), [(t(label), t(line) if line else line) for label, line in rows]

    window, side = choice_look(rows)

    class Choice(xbmcgui.WindowXMLDialog):
        result = None

        def onInit(self):
            self.setProperty('sc.title', title)
            self.setProperty('sc.sub', sub)
            self.setProperty('sc.side', '1' if side else '')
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
    dialog = _dialog(window, Choice)
    dialog.doModal()
    result = dialog.result
    del dialog
    if several:
        return result
    return -1 if result is None else result


def tick(title, rows, ticked=(), sub=''):
    return choose(title, rows, -1, sub, True, ticked)


def number(title, value, low, high, step=1, unit='', sub='Press − or +', none=''):
    """none: the word for 0 when 0 means off (No limit, Never)."""
    import xbmcgui
    title, sub, none = t(title), t(sub), t(none) if none else none
    unit = ' ' + t(unit.strip()) if unit.startswith(' ') else unit

    class Number(xbmcgui.WindowXMLDialog):
        result = None

        def onInit(self):
            self.value = value
            self.setProperty('sn.title', title)
            self.setProperty('sn.sub', sub)
            self.show_value()
            self.setFocusId(MINUS)

        def show_value(self):
            self.setProperty('sn.value', none if none and not self.value else '%s%s' % (self.value, unit))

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


def ask(title, text, first='Cancel', second='', risky=False, top=False, seconds=0):
    """top: the upper, white button (second) is the safe one: it has the focus, and Back counts as it.
    seconds: left alone that long it closes as with Back; the number in the text counts down. Kodi's own Dialog.Close would only hide it: doModal then never comes back."""
    import threading
    import xbmcgui
    over = threading.Event()
    title, text = t(title), t(text)
    first, second = t(first) if first else first, t(second) if second else second

    class Ask(xbmcgui.WindowXMLDialog):
        result = top

        def onInit(self):
            for key, value in (('sa.title', title), ('sa.text', text), ('sa.lines', str(min(max(text_lines(text, CARD_TEXT, LINE_SIZE), 1), 7))), ('sa.b1', first), ('sa.b2', second), ('sa.danger', 'true' if risky else '')):
                self.setProperty(key, value)
            self.setFocusId(B2 if top else B1 + 10 if second else B1)      # the safe button has the focus
            if seconds and not getattr(self, 'counting', False):      # the count starts once the box is up: a change of screen takes a few seconds
                self.counting = True
                threading.Thread(target=self.count, daemon=True).start()

        def count(self):
            for left in range(seconds - 1, -1, -1):
                if over.wait(1):
                    return
                if left:
                    self.setProperty('sa.text', text.replace(str(seconds), str(left)))
            self.close()

        def onClick(self, ident):
            self.result = ident in (B2, B2 + 10)
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.close()
    dialog = _dialog('IOSAsk.xml', Ask)
    dialog.doModal()
    over.set()
    result = dialog.result
    del dialog
    return result


def message(title, text, button='OK'):
    ask(title, text, button, '')


def type_text(title, text='', sub='', hidden=False, hint=''):
    """The one keyboard (Kodi's keyboard dialog, drawn as board 11 by keyboard12.py): the typed text after Done, or None for Close / Back."""
    import xbmcgui
    option = xbmcgui.ALPHANUM_HIDE_INPUT if hidden else 0
    typed = xbmcgui.Dialog().input(t(title), text, xbmcgui.INPUT_ALPHANUM, option)
    return typed or None          # Kodi gives '' for Close; an empty answer cannot be told apart, so it counts as Close

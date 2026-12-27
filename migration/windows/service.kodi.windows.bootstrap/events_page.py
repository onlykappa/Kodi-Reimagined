"""What happened lately: the app's message history in plain words (Version 1.2 Set 2 board 10 screens 3-7, migration/windows/ui/eventspage.py).
Opened from System > Help and logs: RunScript(service.kodi.windows.bootstrap,events_page). Compatible with Kodi's embedded Python 3.8.

The entries are the messages the app keeps (notices.json, newest first: what Play on TV, copies, updates and sign-ins had to say). Each is explained in plain words
by notice_help.explain, so the one-entry screen can give its fix line and its one fix button. Only problems keeps the problems; Clear the list asks first and starts
on Cancel. Nothing here reaches the network. Every word shown goes through
the bug report's scrub first: no key, address or account name appears.
"""
import re
import time
from shared import t, words

BACK, LIST, ONLY, CLEAR_ALL, FIX, CLOSE, CLEAR, CANCEL, EMPTY_BACK = 9001, 9200, 9210, 9211, 9230, 9231, 9240, 9241, 9250
BACK_KEYS = (9, 10, 92)
SIGN_IN = re.compile(r'(?i)\bsign(?:ed)?[ -]?(?:in|out)\b')      # "Sign-in needed", "Signed out"; never "No signal"
GREEN_KINDS = ('download', 'drive', 'update')


def dot_for(item):
    """red for a problem, yellow for one that waits for the person ("Sign-in needed"), green for something that worked, grey for the rest."""
    if item.get('kind') == 'problem':
        found, title = words(), str(item.get('title') or '')      # kept in the language it was shown in
        return 'yellow' if SIGN_IN.search(found.english(title) if found else title) else 'red'
    return 'green' if item.get('kind') in GREEN_KINDS else 'grey'


def _day(then, now):
    a, b = time.localtime(then), time.localtime(now)
    if a[:3] == b[:3]:
        return t('Today')
    y = time.localtime(now - 86400)
    return t('Yesterday') if a[:3] == y[:3] else '%d %s' % (a[2], t(time.strftime('%b', a), 'month'))


def when_words(then, now=None, long=False):
    """The list's time ("18:40", "Yesterday", "12 Dec") or, long, the entry's ("Today 18:40", "Yesterday 18:40", "12 Dec 18:40")."""
    now = time.time() if now is None else now
    clock = time.strftime('%H:%M', time.localtime(then))
    day = _day(then, now)
    if long:
        return '%s %s' % (day, clock)
    return clock if day == t('Today') else day


def clean(text):
    from bug_report import scrub
    return scrub(str(text or ''))


def entries(items, only_problems=False, explain=None, now=None):
    """[{title, line, when, long, dot, fix, fixlabel, index}] for the list, newest first (the store keeps them so); index is the place in `items`."""
    out = []
    for n, item in enumerate(items):
        if only_problems and item.get('kind') != 'problem':
            continue
        say = (explain(item) if explain else None) or {}
        fixes = say.get('fixes') or []
        out.append({'title': clean(say.get('title') or item.get('title')), 'line': clean(say.get('line') or item.get('text')),
                    'when': when_words(item.get('time') or 0, now), 'long': when_words(item.get('time') or 0, now, True), 'dot': dot_for(item),
                    'fix': clean(say.get('safe') or say.get('happened'))[:240], 'fixlabel': fixes[0][0] if fixes else '', 'action': fixes[0][2] if fixes else '', 'index': n})
    return out


def card_words(row):
    """(grey line, fix text, its number of lines) of the one-entry card. A grey line too long for the card's one line moves into the text below, so nothing is
    cut with dots; the card grows with the text (ui/eventspage.py, five lines at most)."""
    import textwrap
    sub, fix = ' \u00b7 '.join(w for w in (row['long'], row['line']) if w), row['fix']
    if len(sub) > 48:
        sub, fix = row['long'], ' '.join(w for w in (row['line'], fix if fix != row['line'] else '') if w)
    wrapped = textwrap.wrap(fix, 46)
    if len(wrapped) > 5:
        fix, wrapped = textwrap.shorten(' '.join(wrapped[:5]), 225, placeholder='\u2026'), wrapped[:5]
    return sub, fix, len(wrapped)


def positions(count):
    from set_values import positions as spots
    return spots([False] * count)


def show():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs
    import shared
    notices, helper = shared.module('notices'), shared.module('notice_help')
    profile = xbmcvfs.translatePath('special://profile/')
    if not xbmcvfs.exists('special://skin/1080i/IOSEvents.xml'):      # a skin without the page: Kodi's own Event log, as before
        xbmc.executebuiltin('ActivateWindow(eventlog)')
        return
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')

    class Page(xbmcgui.WindowXMLDialog):
        only = False
        shown = []
        items = []

        def read(self):
            try:
                self.items = list(notices.load(__import__('pathlib').Path(profile))) if notices else []
            except Exception as error:   # an unreadable history is an empty one, never a page that does not open
                xbmc.log('[kodi-windows] what happened lately: %r' % (error,), xbmc.LOGWARNING)
                self.items = []
            self.shown = entries(self.items, self.only, helper.explain if helper else None)

        def fill(self, keep=0):
            self.read()
            self.setProperty('ev.onlylabel', t('Show all') if self.only else t('Only problems'))
            self.setProperty('ev.count', str(len(self.shown)))     # the buttons sit under a short list (ui/eventspage.py)
            control = self.getControl(LIST)
            control.reset()
            for row, pos in zip(self.shown, positions(len(self.shown))):
                item = xbmcgui.ListItem(row['title'], row['when'])
                for key, value in (('line', row['line']), ('dot', row['dot']), ('pos', pos)):
                    item.setProperty(key, value)
                control.addItem(item)
            if not self.shown:
                return self.mode('empty')
            control.selectItem(min(keep, len(self.shown) - 1))
            self.mode('list')

        def mode(self, mode):
            self.setProperty('ev.mode', mode)
            focus = {'list': LIST, 'entry': FIX if self.property_has_fix() else CLOSE, 'clear': CANCEL, 'empty': EMPTY_BACK}[mode]
            try:
                self.setFocusId(focus)
            except Exception:
                pass

        def property_has_fix(self):
            return bool(self.getProperty('ev.fixlabel'))

        def onInit(self):
            self.fill()

        def open_entry(self):
            n = self.getControl(LIST).getSelectedPosition()
            if not 0 <= n < len(self.shown):
                return
            row = self.shown[n]
            sub, fix, count = card_words(row)
            for key, value in (('title', row['title']), ('sub', sub), ('fix', fix), ('lines', str(count)), ('fixlabel', row['fixlabel'])):
                self.setProperty('ev.' + key, value)
            self.at = n
            self.mode('entry')

        def run_fix(self):
            row = self.shown[self.at]
            item = self.items[row['index']]
            action = row['action']
            builtin = item.get('action') if action == 'notice' else (helper.FIX_ACTIONS.get(action) if helper else '')
            if builtin:
                self.close()
                xbmc.executebuiltin(builtin)

        def back(self):
            current = self.getProperty('ev.mode')
            if current in ('entry', 'clear'):
                self.mode('list' if self.shown else 'empty')
            elif current == 'empty' and self.only:
                self.only = False
                self.fill()
            else:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.back()

        def onClick(self, control):
            if control == BACK or control == EMPTY_BACK:
                self.back()
            elif control == LIST:
                self.open_entry()
            elif control == ONLY:
                self.only = not self.only
                self.fill()
            elif control == CLEAR_ALL:
                self.mode('clear')
            elif control == CLOSE or control == CANCEL:
                self.back()
            elif control == FIX:
                self.run_fix()
            elif control == CLEAR:
                try:
                    notices.clear(__import__('pathlib').Path(profile))
                except Exception as error:
                    xbmc.log('[kodi-windows] what happened lately: clear failed %r' % (error,), xbmc.LOGWARNING)
                self.only = False
                self.fill()

    page = Page('IOSEvents.xml', path, 'Default', '1080i')
    page.doModal()
    del page

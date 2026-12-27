"""Keeps every notification on the Notifications page (approved board 2026-12-23, addon-windows-04-notifications). Compatible with Kodi's embedded Python 3.8.

An add-on hands its message straight to Kodi, which tells nobody. While Kodi's notification window is up this thread reads the clear text boxes the skin keeps in it
(migration/windows/ui/toasts.py, TAP_*), a few times a second. So it sees what reaches that window: a message that was replaced, or not drawn over a full-screen video, is kept;
one that is on for less than EVERY seconds, or that Kodi drops as a repeat of the one before it, is not seen.

It also finds the logo of the add-on a message with no picture is named after, and shows a long message again when it had to wait for the player's controls and ran out of time.

Keys, codes, passwords and addresses are never kept: clean() takes them out, and a message about a code keeps only the fact that it came. Nothing here writes a message in the log.
"""
import json
import re
import time
from shared import t

EVERY = 0.3
WINDOW = 10107                                  # Kodi's notification window
UP = 'Window.IsVisible(notification)'
CONTROLS = 'Window.IsActive(fullscreenvideo) + Window.IsVisible(videoosd)'
TAP_ICON, TAP_HEAD, TAP_TEXT, HELD, DRAWN = 410, 411, 412, 430, 431
FOR, LOGO = 'KodiWindows.ToastFor', 'KodiWindows.ToastLogo'
SAME = 600                                      # the same words within this many seconds are one message
AGAIN = 300                                     # a message that waited longer than this is only on the page
NAMES_FOR = 600                                 # how long the list of add-on names is trusted

MARKUP = re.compile(r'(?i)\[/?(?:b|i|u|light|uppercase|lowercase|capitalize|color|colour)(?:[ =][^\]]*)?\]')
STRONG = re.compile(r'(?i)\b(?:codes?|pin|otp|passcode|password|passwd|token|secret|api[ _-]?key|key|enter|activate|activation)\b')
WEAK = re.compile(r'(?i)\b(?:sign(?:ing)?[ -]?in|log[ -]?in|authori[sz]\w*|pair(?:ing)?|verif\w+|link)\b')
WORD = re.compile(r'[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*')
PLAIN = re.compile(r'(?i)^(?:\d{3,4}p|(?:19|20)\d\d|s\d+e\d+|\d+(?:st|nd|rd|th)|[hx]26[45])$')     # 1080p, 2026, S2E10, x265: not a code
ADDRESSES = (
    re.compile(r'(?i)\bmagnet:\S+'),
    re.compile(r'(?i)\b[a-z][a-z0-9+.-]*://\S+'),
    re.compile(r'(?i)\bwww\.\S+'),
    re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*'),
    re.compile(r'(?i)\b(?:[a-z0-9-]+\.)+[a-z]{2,}(?::\d+|/\S*)'),                                    # a host with a port or a path
    re.compile(r'(?i)\b(?:[a-z0-9-]+\.){2,}(?:com|net|org|io|tv|me|co|uk|app|dev|xyz|info|local|lan|home)\b'),
    re.compile(r'\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b'),
    re.compile(r'(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b'),
    re.compile(r'(?i)(?:\b[0-9a-f]{1,4}:){3,}(?::?[0-9a-f]{1,4})*'),
    re.compile(r'(?i)\b[a-z]:[\\/][^\r\n]*'),
    re.compile(r'\\\\[^\r\n]+'),
)
LONG_KEY = re.compile(r'\b(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{20,}\b')
CODE_TITLE, CODE_TEXT = 'A message with a code', 'It had a code or key in it, so its words were not kept.'
HOUSEKEEPING = re.compile(r'(?i)elementum daemon|updates available')


def plain(words):
    """A message's words without Kodi's markup, on one line."""
    return ' '.join(MARKUP.sub('', str(words or '').replace('[CR]', ' ')).split())


def _code(words, capitals):
    """Whether a word in it looks like a code: four or more letters and digits with a digit in them or, with capitals, all in capitals."""
    for word in WORD.findall(words):
        letters = word.replace('-', '')
        if len(letters) < 4 or PLAIN.match(word):
            continue
        if any(c.isdigit() for c in letters) or (capitals and letters.isupper()):
            return True
    return False


def _without(words):
    for pattern in ADDRESSES:
        words = pattern.sub('(address left out)', words)
    return LONG_KEY.sub('(key left out)', words)


def clean(title, text, scrub=None):
    """(title, text) as they may be kept. scrub: the bug report's own scrub, run last."""
    title, text = plain(title), plain(text)
    both = '%s %s' % (title, text)
    strong = bool(STRONG.search(both))
    if (strong or WEAK.search(both)) and _code(both, strong):
        return (t(CODE_TITLE) if _code(title, strong) or STRONG.search(title) else _without(title)) or t(CODE_TITLE), t(CODE_TEXT)
    title, text = _without(title), _without(text)
    if scrub:
        title, text = scrub(title), scrub(text)
    return title or t('Kodi'), text


def problem(icon):
    return any(word in str(icon).lower() for word in ('triangle-exclamation', 'defaulticonerror', 'defaulticonwarning'))


def housekeeping(title, text):
    """What the card leaves out on every start (ui/toasts.py QUIET): not news on the page either. Elementum's other notes are kept."""
    return 'magneto' in title.lower() or bool(HOUSEKEEPING.search(text))


def kept(items, title, text, now):
    """Whether these words are on the page already: the app keeps its own messages itself (notices.add) and then shows them, cut at 120 and 200 letters."""
    for item in items:
        if now - float(item.get('time') or 0) <= SAME and plain(item.get('title'))[:110] == title[:110] and any(
                plain(item.get(key))[:190] == text[:190] for key in ('text', 'last') if item.get(key) or key == 'text'):
            return True
    return False


def keep(notices, profile, icon, title, text, now, scrub=None):
    """Put one message on the page unless it is there. True when it was new. `notices` is the watcher's own copy, whose toast() is silent."""
    title, text = plain(title), plain(text)
    if not (title or text) or housekeeping(title, text):
        return False
    items = notices.load(profile)
    if kept(items, title, text, now):
        return False
    title, text = clean(title, text, scrub)
    if kept(items, title, text, now):
        return False
    counted = lambda words: re.sub(r'\d+', '#', words)
    for n, item in enumerate(items):      # "Downloading 12%", "13%", ...: one row that moves on, so it does not push the others off the page
        if item.get('toast') and text != counted(text) and now - item.get('time', 0) <= SAME and item.get('title') == title and counted(item.get('text') or '') == counted(text):
            notices.save(profile, [dict(item, text=text, time=now)] + items[:n] + items[n + 1:])
            return False
    extra = {'toast': True}
    if text == CODE_TEXT:
        extra['log'] = False      # and no lines of kodi.log are copied next to it: the code may be in them
    return bool(notices.add(profile, 'problem' if problem(icon) else 'general', title, text, now=now, extra=extra))


class Watch:
    """What to do with each look at the window. look: None (no notification) or {'icon', 'title', 'text', 'held', 'drawn'}."""

    def __init__(self, record, show, logo):
        self.record, self.show, self.logo = record, show, logo
        self.now_on = None        # (icon, title, text)
        self.held = self.drawn = False
        self.waiting = None       # (icon, title, text, when): a long one that never got to be drawn
        self.ours = None          # the one shown again: it is on the page already

    def _over(self, now):
        """The message on screen went away or was replaced."""
        if self.now_on and self.held and not self.drawn:
            self.waiting = self.now_on + (now,)
        self.now_on, self.held, self.drawn = None, False, False

    def look(self, seen, controls, now):
        key = (seen['icon'], seen['title'], seen['text']) if seen else None
        if key != self.now_on:
            self._over(now)
            if key:
                self.waiting = None       # one at a time: a newer message takes the place of one that waits
                self.now_on = key
                if key == self.ours:
                    self.ours = None
                else:
                    self.logo(*key)
                    self.record(*key)
        if seen:
            self.held = self.held or seen['held']
            self.drawn = self.drawn or seen['drawn']
        elif self.waiting and not controls:
            icon, title, text, when = self.waiting
            self.waiting = None
            if now - when <= AGAIN:
                self.ours = (icon, title, text)
                self.show(icon, title, text)


def read(xbmcgui):
    """The notification on screen, read from a fresh Window each time: Kodi's wrapper keeps the control it found, which a skin reload frees."""
    window = xbmcgui.Window(WINDOW)
    icon, title, text = (window.getControl(ident).getText() for ident in (TAP_ICON, TAP_HEAD, TAP_TEXT))
    if not (title or text):
        return None
    return {'icon': icon, 'title': title, 'text': text, 'held': bool(window.getControl(HELD).isVisible()), 'drawn': bool(window.getControl(DRAWN).isVisible())}


def quiet_notices(lib):
    """notices.py under a name of its own, with toast() doing nothing: keeping a message that Kodi has just shown must not show it a second time."""
    import importlib.util
    import os
    spec = importlib.util.spec_from_file_location('kodi_windows_quiet_notices', os.path.join(lib, 'notices.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.toast = lambda *args, **kwargs: False
    return module


class Logos:
    """The logo of the installed add-on a message is named after."""

    def __init__(self, ask, clock=time.monotonic):
        self.ask, self.clock, self.names, self.at = ask, clock, {}, None

    def find(self, title):
        if self.at is None or self.clock() - self.at > NAMES_FOR:
            self.at = self.clock()
            answer = json.loads(self.ask(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.GetAddons', 'params': {'properties': ['name', 'thumbnail']}})))
            self.names = {plain(a.get('name')).lower(): a.get('thumbnail') or '' for a in (answer.get('result') or {}).get('addons') or []}
        return self.names.get(plain(title).lower(), '')


def run(xbmc, xbmcgui, monitor, profile, lib, log):
    notices, home = quiet_notices(lib), xbmcgui.Window(10000)
    logos, said = Logos(xbmc.executeJSONRPC), set()
    try:
        from bug_report import scrub
    except Exception:
        scrub = None

    def trouble(where, error):
        if (where, type(error).__name__) not in said:          # once each, and never the message itself
            said.add((where, type(error).__name__))
            log('Kodi Windows notifications: %s: %s' % (where, type(error).__name__))

    def record(icon, title, text):
        try:
            keep(notices, profile, icon, title, text, time.time(), scrub)
        except Exception as error:
            trouble('keep', error)

    def logo(icon, title, text):
        try:
            picture = ''
            if (not icon or icon.startswith('Default')) and not problem(icon) and not kept(notices.load(profile), plain(title), plain(text), time.time()):
                picture = logos.find(title)                    # the app's own messages keep the bell
            if picture:
                home.setProperty(LOGO, picture)
                home.setProperty(FOR, title)
            else:
                home.clearProperty(FOR)
        except Exception as error:
            trouble('logo', error)

    def show(icon, title, text):
        xbmcgui.Dialog().notification(title, text, icon, 9000, False)

    watch = Watch(record, show, logo)
    while not monitor.waitForAbort(EVERY):
        try:
            seen = read(xbmcgui) if xbmc.getCondVisibility(UP) else None
            if seen:
                again = read(xbmcgui)                          # the three boxes are read one by one: only words that stay the same are one message
                if not again or any(seen[k] != again[k] for k in ('icon', 'title', 'text')):
                    continue
            watch.look(seen, bool(xbmc.getCondVisibility(CONTROLS)), time.time())
        except Exception as error:
            trouble('read', error)

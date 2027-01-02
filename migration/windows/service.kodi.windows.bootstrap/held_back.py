"""Back pressed while a list loads is held, not passed on (2026-12-24): cancelling the load stops the add-on's script, and Kodi crashes on that (c0000409, TMDb Helper season lists).
keymaps/desktop.xml sets kr.backheld on the busy box instead of Back. The press counts: the cover says "Going back…" at once, and when the list is there this leaves it, which is
where the person was. A list that never comes is cancelled as Kodi would, LIMIT seconds after the press. Anything that is not a list loading in a browsing window (a film or
trailer starting, settings, an install) is cancelled at once, as before. A remote-control app's Input.Back goes past the keymap: a known limit.
Our own trailer window while its video is being looked up: Back closes that window and cancels nothing (see trailer_page.py).
A live channel or a game that opens under our own card: the busy box lies over that card, where Back only took the box away and the channel played on. The box goes, and the card
gets the Back.
"""
import time

import continue_watch
import give_way
import let_go

PROPERTY = 'kr.backheld'
TRAILER, TRAILER_LEAVE = 'KodiIOS.Trailer.Resolving', 'KodiIOS.Trailer.Leave'      # trailer_page.py: Back closes its window, nothing is cancelled
TRAILER_OLD = 60.0      # a trailer still "looking up" after this: its script was stopped by force and never cleared the property
LIMIT = 8.0             # a list that never comes must not trap anybody
SETTLE = 1.5            # after leaving, the cover stays until the window shows something else, at most this long
GRACE = 1.0             # the busy box can close a moment before the window names the new list (seen in the test copy: the press was forgotten)
ROOTS = ('', 'library://video', 'library://video/', 'addons://')
BUSY = 'Window.IsActive(busydialog)'          # busydialognocancel is left alone: Back never did anything there
CARDS = 'Window.IsVisible(IOSWinLiveOpening.xml) | Window.IsVisible(IOSSportsOpening.xml)'      # live_opening_ring.py, sports_opening.py
MEDIA = 'Window.IsActive(videos) | Window.IsActive(music) | Window.IsActive(programs) | Window.IsActive(pictures) | Window.IsActive(addonbrowser)'


class Held:
    """step() returns None, 'cancel' (the Back Kodi would have had), 'leave' (the list is there: Back from it) or 'clear' (take the cover away)."""

    def __init__(self):
        self.reset()
        self.before = ''          # the list the person was looking at in this window before the load
        self.candidate, self.stable = '', 0.0

    def seen(self, path, rows, now):
        """Kodi names the NEW list as soon as its load begins (seen in the test copy: the arrived list then looked like the old one). A list only counts as looked at once it
        has had rows for a second with nothing loading."""
        if not rows:
            self.candidate = ''
            if path in ROOTS:
                self.before = ''
        elif path != self.candidate:
            self.candidate, self.stable = path, now
        elif now - self.stable >= 1.0:
            self.before = path

    def reset(self):
        self.since, self.left, self.shown, self.gone = None, None, '', None

    def step(self, pressed, busy, media, loads_list, path, now, rows=True):
        if not pressed:
            self.reset()
            if not busy:
                self.seen(path, rows, now)
            return None
        if self.left is not None:                             # leaving: wait for the page to change
            if not media or path != self.shown or now - self.left >= SETTLE:
                self.reset()
                return 'clear'
            return None
        if self.since is None:
            if not media or busy and not loads_list:          # not ours to hold
                self.reset()
                return 'cancel' if busy else 'clear'
            self.since = now
        if busy:
            self.gone = None
            if now - self.since >= LIMIT:
                self.reset()
                return 'cancel'
            return None
        if media and rows and path not in ROOTS and path != self.before:
            self.left, self.shown = now, path
            return 'leave'
        self.gone = now if self.gone is None else self.gone
        if media and now - self.gone < GRACE:
            return None
        self.reset()                                          # it failed, or the window is gone
        return 'clear'


FAILED = 16026          # Kodi's "Playback failed", which it can put up after the person's own Back on a starting film
QUIET = 8.0
ENDED = 'kr.ended'              # when a start was ended here: back_shield.py, whose script may not listen to Kodi yet
CANCELLED = 'kr.cancelled'      # a play the person ended with Back or Cancel, or a card of ours answered (own_play.person_cancelled): the same box can follow


def stale(value, now):
    """True for a trailer mark that is set and older than TRAILER_OLD, or is not a time at all."""
    try:
        return bool(value) and not 0 <= now - float(value) <= TRAILER_OLD
    except ValueError:
        return True


def close_failed_box(xbmc):
    """True when that box was there and is closed. Only that one: it is told by its heading."""
    if not xbmc.getCondVisibility('Window.IsActive(okdialog)') or xbmc.getInfoLabel('Control.GetLabel(1)') != xbmc.getLocalizedString(FAILED):
        return False
    xbmc.executebuiltin('Dialog.Close(okdialog,true)')
    return True


def nameless(xbmc, home, media, busy, rows):
    """True when the list on screen was that of an add-on waiting for its restart ("Later" on the card): a tile or a list opens it without its page, with no names.
    It is left (only once it has loaded: leaving a loading list is the crash above) and the restart card is shown."""
    if not media or busy or not rows:
        return False
    ident = xbmc.getInfoLabel('Container.PluginName')
    if not ident or not home.getProperty('kr.restart.%s' % ident):
        return False
    xbmc.executebuiltin('Action(Back)')
    xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,restart_card,%s)' % ident)
    return True


def run(xbmc, xbmcgui, monitor, log, clock=time.monotonic):
    """Never raises."""
    home, held = xbmcgui.Window(10000), Held()
    home.clearProperty(PROPERTY)
    quiet = 0.0
    while not monitor.waitForAbort(0.1):
        try:
            if home.getProperty(CANCELLED):
                home.clearProperty(CANCELLED)
                quiet = clock() + QUIET
                continue_watch.forget_start(home)
            if clock() < quiet and close_failed_box(xbmc):
                quiet = 0.0
            pressed = bool(home.getProperty(PROPERTY))
            if stale(home.getProperty(TRAILER), clock()):      # also gives the spinner its tap button back
                home.clearProperty(TRAILER)
            if pressed and home.getProperty(TRAILER):      # also a second press while the add-on finishes: swallowed
                home.setProperty(TRAILER_LEAVE, '1')
                home.clearProperty(PROPERTY)
                log('Kodi Windows held Back: trailer')
                continue
            if pressed and xbmc.getCondVisibility(CARDS):
                home.clearProperty(PROPERTY)
                log('Kodi Windows held Back: opening card')
                xbmc.executebuiltin('Dialog.Close(busydialog,true)')
                xbmc.executebuiltin('Action(Back)')      # Kodi does this after the line above: the card is on top then
                continue
            if pressed and home.getProperty(let_go.RUNS):      # a film of ours is being found: Play itself answers Kodi, at once. A cancel by Kodi can stand still for good (let_go.py)
                home.setProperty(ENDED, '%.3f' % time.time())
                continue_watch.forget_start(home)
                if let_go.hand_over(home, monitor.waitForAbort):
                    quiet = clock() + QUIET
                    home.clearProperty(PROPERTY)
                    log('Kodi Windows held Back: our Play answered')
                    continue
            if not pressed and give_way.scrolling():        # five questions less, ten times a second, while a page scrolls; a held Back is still seen at once
                continue
            busy = bool(xbmc.getCondVisibility(BUSY))
            path = xbmc.getInfoLabel('Container.FolderPath') or ''
            media, loads = False, False
            rows = xbmc.getInfoLabel('Container.NumItems') not in ('', '0')
            if not pressed:
                if nameless(xbmc, home, xbmc.getCondVisibility(MEDIA), busy, rows):
                    monitor.waitForAbort(1.5)          # one card: the list is still there for a moment
            else:
                media = bool(xbmc.getCondVisibility(MEDIA))
                # A film or episode starting from a list leaves a file under the cursor; a list that is loading has a folder there, or no rows yet.
                loads = not rows or bool(xbmc.getCondVisibility('ListItem.IsFolder'))
            action = held.step(pressed, busy, media, loads, path, clock(), rows)
            if action is None:
                continue
            log('Kodi Windows held Back: %s' % action)
            if action != 'leave':
                home.clearProperty(PROPERTY)
            if action == 'cancel':
                continue_watch.forget_start(home)
                if not (media and loads):      # a start, not a list: on Home there is no list under the cursor to go by
                    quiet = clock() + QUIET
                    home.setProperty(ENDED, '%.3f' % time.time())
            if action != 'clear':
                xbmc.executebuiltin('Action(Back)')
        except Exception as error:
            log('Kodi Windows held Back: ' + type(error).__name__)
            home.clearProperty(PROPERTY)
            monitor.waitForAbort(5)
    home.clearProperty(PROPERTY)

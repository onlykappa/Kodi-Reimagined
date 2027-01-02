"""Windows: one tap opens one page (Sir, 2026-12-23: a tap on a slow start showed nothing, so it was tapped again and "then a bunch of boxes would open").

Every RunScript is a new script that Kodi starts at once, so five taps started five copies of a page. For the pages that open a window (IOS_PAGES, WINDOWS_PAGES):
- begin(): while the same page with the same words after it is still opening, another tap ends right away. The mark is kept fresh by the script that is opening the page and
  counts for STALE seconds without that, so a script that died never blocks its page. Once the page has been on the screen for as long as it took to open (SETTLED seconds at
  least, LATE at most) a new start is let through: the copies of a slow start come spread over about that time, and a tap that comes later comes from something on top of it.
- the white circle (windows/ui/tapcircle.py) is on while PROPERTY is set. The skin sets it with the tap itself, before any Python; it goes when the window is there, when the
  script ends and, whatever happens, after 8 seconds (the circle's own alarm).
- windows opened by the script do not take a press that was made before they were there (settled_window).
The phone does not use this file (default.py asks os.name)."""
import threading
import time
from reimagined_words import t

PROPERTY = 'KodiWindows.Opening'
MARK = 'KodiWindows.Open.'
STALE = 8.0          # seconds a mark counts without a sign of life from its script
BEAT = 1.0
SETTLED = 1.5
LATE = 15.0
GIVE_UP = 10.0
OPENING = 20.0       # a script that has shown nothing for this long is not opening its page any more: the next press may
EARLY = .35          # a press this soon after a window came was meant for the page under it
AFTER_INIT = .1      # presses kept by Kodi while the window filled itself arrive at once afterwards

# Pages of service.kodi.ios.bootstrap that open a window. Not here: commands that may repeat (refresh_rows, tabs_sync, reimagined_values, download, next_episode ...), the
# player's own buttons (cast, tracks, speed, picture_page), and the pages under Sports, which have had their own check in default.py since version 1.
IOS_PAGES = frozenset(('sports', 'files_browser', 'onboarding', 'drive_accounts_page', 'addon_changelog', 'addon_search', 'addon_zip', 'setup_open', 'setup_home', 'drive_attention',
                       'debrid_signin_page', 'torbox_signin_page', 'more_signin_page', 'premiumize_cloud_page', 'simkl_signin_page', 'simkl_page', 'trakt_page', 'watch_history_page',
                       'download_route_page', 'live', 'live_edit', 'playlist_page', 'debrid_choose_page', 'notifications', 'airplay_settings', 'accounts_page', 'profiles_page',
                       'favourites_page', 'how_it_works_page', 'providers_page', 'favourites_manager', 'favourites_import_page', 'settings_search', 'addon_updates', 'season_menu',
                       'library_status', 'tool_pages', 'customise_rows', 'section_page', 'settings_category', 'subtitle_test', 'addon_settings', 'skin_settings_page',
                       'upscale_settings', 'library_manager', 'library_repair_page', 'copy_problems', 'peer_details', 'p2p_page', 'saved_sources', 'transfers'))
WINDOWS_PAGES = frozenset(('subtitlekey', 'exit', 'addons', 'addons_list', 'setpage', 'files', 'events_page', 'addons_zip', 'addons_repo_search', 'custom', 'videosettings',
                           'update', 'person', 'trailer', 'report'))
# Behind the app lock (Settings > Interface > Lock, board settings-06: it "keeps others out of settings and profiles"): every page of ours that shows an account or changes a
# setting. The settings list itself is Kodi's window and only holds the names of these pages.
BOXES = ('input', 'yesno', 'yesnocustom', 'ok', 'select', 'multiselect', 'contextmenu', 'browse', 'browseSingle', 'browseMultiple', 'numeric', 'textviewer', 'info', 'colorpicker')
PLAIN_WORDS = ('setpage', 'custom', 'addons_list')      # the words after these are names of our own sections, never something typed
LOCKED = frozenset(('setpage', 'addons', 'addons_list', 'addons_zip', 'addons_repo_search', 'files', 'custom', 'videosettings', 'subtitlekey',
                    'accounts_page', 'profiles_page', 'drive_accounts_page', 'debrid_choose_page', 'debrid_signin_page', 'torbox_signin_page', 'more_signin_page',
                    'simkl_signin_page', 'simkl_page', 'trakt_page', 'watch_history_page', 'download_route_page', 'providers_page', 'playlist_page',
                    'setup_open', 'setup_home', 'drive_attention', 'addon_search', 'addon_zip', 'addon_updates', 'addon_settings', 'settings_search', 'settings_category',
                    'section_page', 'skin_settings_page', 'customise_rows', 'upscale_settings', 'p2p_page', 'saved_sources'))
ADDONS = {'service.kodi.ios.bootstrap': IOS_PAGES, 'service.kodi.windows.bootstrap': WINDOWS_PAGES}


def page_of(command):
    """The page a RunScript command opens, or '' when it is not one of ours that opens a window."""
    text = str(command).strip()
    if not text.lower().startswith('runscript(') or not text.endswith(')'):
        return ''
    words = [w.strip().strip('"') for w in text[10:-1].split(',')]
    return words[1] if len(words) > 1 and words[1] in ADDONS.get(words[0], ()) else ''


class Guard:
    def __init__(self, home, page, words=(), clock=time.time, sleep=time.sleep):
        self.home, self.page, self.clock, self.sleep = home, page, clock, sleep
        self.mark = MARK + ','.join([page] + [str(w) for w in words])
        self.token = '%s-%d' % (id(self), int(clock() * 1000) % 100000000)
        self.state, self.began, self.took = 'opening', clock(), 0.0
        self.over = threading.Event()
        self.why = ''            # begin() said no: the reason, for the log

    def _write(self):
        self.home.setProperty(self.mark, '%s|%.2f|%s|%.2f' % (self.token, self.clock(), self.state, self.took))

    def _read(self):
        try:
            token, stamp, state, took = self.home.getProperty(self.mark).split('|')
            return token, self.clock() - float(stamp), state, min(max(SETTLED, float(took)), LATE)
        except ValueError:
            return '', 0.0, '', 0.0

    def begin(self, beat=True):
        """True when this script may open its page; False when the page is already opening (or has only just come)."""
        token, age, state, late = self._read()
        if token and (state == 'opening' and 0 <= age < STALE or state == 'shown' and 0 <= age < late):
            self.why = '%s, mark %.1f s old' % ('it is still opening' if state == 'opening' else 'it is on the screen and came just now', age)
            if state == 'shown':
                self.home.clearProperty(PROPERTY)
            return False
        self._write()
        self.sleep(.03)                       # two taps in the same instant: the one that wrote last opens the page
        if self._read()[0] != self.token:
            self.why = 'another press of the same instant opens it'
            return False
        self.home.setProperty(PROPERTY, self.page)
        if beat:
            threading.Thread(target=self._beat, name='kodi-windows-page-guard', daemon=True).start()
        return True

    def _beat(self):
        while not self.over.wait(BEAT) and self.state == 'opening':
            if self.clock() - self.began > OPENING:
                if self.home.getProperty(PROPERTY) == self.page:
                    self.home.clearProperty(PROPERTY)
                return
            self._write()

    def shown(self):
        """Its window is there: the circle goes, and the mark says so."""
        if self.state == 'opening' and not self.over.is_set():
            self.state, self.took = 'shown', self.clock() - self.began
            self._write()
            self.home.clearProperty(PROPERTY)

    def end(self):
        """Closed, failed or nothing to show."""
        self.over.set()
        if self._read()[0] == self.token:
            self.home.clearProperty(self.mark)
        if self.state == 'opening' and self.home.getProperty(PROPERTY) == self.page:
            self.home.clearProperty(PROPERTY)


def keep_opening(window, there, blocked, current, clock=time.monotonic, sleep=time.sleep):
    """Kodi refuses a page while a pop-up is still up, says so only in its log, and the script then waits for a page that never came (Sir's copy, 2026-12-23: the Interface page
    did not open again until Kodi was restarted). So: ask again once the pop-up is gone, and give up after a while. Only while the window it was called from is still the one on the screen: a page that is there and slow is left alone.
    there(): the page came, or the script is done. current(): the window on the screen."""
    began = tried = clock()
    before = current()
    while not there():
        sleep(.2)
        now = clock()
        if there() or current() != before:
            return
        if now - began > GIVE_UP:
            window.close()
            return
        if now - tried > 1 and not blocked():
            tried = now
            window.show()


def settled_window(base, shown, clock=time.monotonic, blocked=None, current=None):
    """`base` (WindowXMLDialog or WindowXML) whose windows tell `shown` they are there and pass over presses made before that."""
    class Settled(base):
        def doModal(self):
            init, press, state = self.onInit, self.onClick, {'from': clock() + 3600, 'there': False}

            def on_init():
                state['there'] = True
                state['from'] = clock() + EARLY
                try:
                    shown()
                except Exception:
                    pass
                try:
                    init()
                finally:
                    state['from'] = max(state['from'], clock() + AFTER_INIT)

            def on_click(control):
                if clock() >= state['from']:
                    press(control)
            self.onInit, self.onClick = on_init, on_click
            if blocked:
                end = clock() + 2                   # a pop-up on its way out takes a third of a second
                while blocked() and clock() < end:
                    time.sleep(.05)
                threading.Thread(target=keep_opening, args=(self, lambda: state['there'], blocked, current), name='kodi-windows-page-opening', daemon=True).start()
            try:
                base.doModal(self)
            finally:
                state['there'] = True
                del self.onInit, self.onClick      # they hold the window: Kodi frees it when the script lets go
    return Settled


def telling(real, names, shown):
    """`real` (xbmcgui.Dialog, xbmcgui.DialogProgress or xbmc.Keyboard) whose methods in `names`, which put a box on the screen, tell `shown` first."""
    class Box:
        def __init__(self, *args, **kwargs):
            self._real = real(*args, **kwargs)

        def __getattr__(self, name):
            found = getattr(self._real, name)
            if name not in names:
                return found

            def call(*args, **kwargs):
                try:
                    shown()
                except Exception:
                    pass
                return found(*args, **kwargs)
            return call
    return Box


def install(xbmc, xbmcgui, guard):
    """In this script only: its windows are settled windows, Kodi's own boxes (the keyboard, a question, a list) count as its page being there too, so the circle never lies
    over them (Sir's PC, 2026-12-23: 8 seconds over the keyboard), and a RunScript that opens one of our pages puts the circle on at once."""
    pop_up = lambda: bool(xbmc.getCondVisibility('System.HasActiveModalDialog'))
    for name, blocked in (('WindowXMLDialog', None), ('WindowXML', pop_up)):
        setattr(xbmcgui, name, settled_window(getattr(xbmcgui, name), guard.shown, blocked=blocked, current=getattr(xbmcgui, 'getCurrentWindowId', None)))
    for module, name, methods in ((xbmcgui, 'Dialog', BOXES), (xbmcgui, 'DialogProgress', ('create',)), (xbmc, 'Keyboard', ('doModal',))):
        if hasattr(module, name):
            setattr(module, name, telling(getattr(module, name), methods, guard.shown))
    run = xbmc.executebuiltin

    def executebuiltin(command, *rest):
        page = page_of(command)
        if page:
            guard.home.setProperty(PROPERTY, page)
        return run(command, *rest)
    xbmc.executebuiltin = executebuiltin


def unlocked(xbmc, home, say):
    """True when this page may open: no lock, or the PIN (or the pad or the text the person chose on Kodi's own page) was given since the app opened. Kodi asks and keeps the
    answer. When the lock cannot be read the page stays shut and says so; nothing is remembered, so the next press asks again."""
    try:
        if not xbmc.getCondVisibility('System.HasLocks') or xbmc.getCondVisibility('System.IsMaster'):
            return True                             # never call Mastermode here: it is a toggle and would lock again
        if home:
            home.clearProperty(PROPERTY)            # Kodi's pad comes up: no circle over it
        xbmc.executebuiltin('Mastermode', True)
        return bool(xbmc.getCondVisibility('System.IsMaster'))
    except Exception as error:
        try:
            xbmc.log('Kodi Windows lock: not read (%s), page kept shut' % type(error).__name__, xbmc.LOGWARNING)
            say(t('The lock could not be checked'), t('Press it once more.'))
        except Exception:
            pass                                    # shut all the same
        return False


def start(xbmc, xbmcgui, page, words=(), pages=IOS_PAGES):
    """For the two script entries. None: not a page this looks after. False: already opening, or behind the lock: stop here. Else the guard, to be ended when the script is done.
    A page may open without the tap guard when that fails (None), never without the lock."""
    if page not in pages:
        return None
    guard = None
    try:
        guard = Guard(xbmcgui.Window(10000), page, words)
        if not guard.begin():
            _refused(xbmc, page, words, guard.why)
            return False
    except Exception as error:
        guard = _without(xbmc, guard, error)
    if page in LOCKED:
        if not unlocked(xbmc, guard and guard.home, lambda title, text: xbmcgui.Dialog().notification(title, text)):
            if guard:
                _refused(xbmc, page, words, 'it is behind the lock')
                _without(xbmc, guard)               # nothing was opened, so the row that was pressed still has the focus
            return False
        if guard:
            guard.began = guard.clock()             # the time the PIN took is not the page being slow
    try:
        if guard:
            install(xbmc, xbmcgui, guard)
    except Exception as error:
        guard = _without(xbmc, guard, error)
    return guard


def _refused(xbmc, page, words, why):
    """One line that says why a press opened nothing. Words that a person may have typed stay out of the log."""
    named = ' '.join(str(w) for w in words) if page in PLAIN_WORDS else ''
    try:
        xbmc.log('Kodi Windows page: %s not opened: %s' % (' '.join(filter(None, (page, named))), why), xbmc.LOGINFO)
    except Exception:
        pass


def _without(xbmc, guard, error=None):
    """Let go of the mark, whatever happens; the page goes on without the tap guard."""
    try:
        if error:
            xbmc.log('Kodi Windows page: tap guard not used (%s)' % type(error).__name__, xbmc.LOGINFO)
        if guard:
            guard.end()
    except Exception:
        pass
    return None


class OneAtATime:
    """Set up Kodi (onboarding.py): one sign-in at a time, also for the sign-ins of other add-ons, which never pass through start().
    take() is asked before a sign-in starts. After it: started() for a step that only hands a command to Kodi (it lets go when the dialog that came has gone, or after `patience`
    seconds when none came), finished() for a step that has already waited for its own window."""

    def __init__(self, xbmc, xbmcgui, clock=time.monotonic, patience=8.0, quiet=.3):
        self.xbmc, self.gui, self.clock, self.patience, self.quiet = xbmc, xbmcgui, clock, patience, quiet
        self.lock, self.busy, self.free_at = threading.Lock(), False, 0.0
        self.home = xbmcgui.Window(10000)

    def take(self, name='signin'):
        with self.lock:
            if self.busy or self.clock() < self.free_at:
                return False
            self.busy = True
        try:
            self.home.setProperty(PROPERTY, name)
        except Exception:
            pass                        # no circle, but the step goes on
        return True

    def handed(self, began):
        """After a step that may or may not have waited for its window: one that came back within a second did not."""
        self.started() if self.clock() - began < 1 else self.finished()

    def finished(self):
        with self.lock:                 # first: whatever fails after this, the rows can be pressed again
            self.busy, self.free_at = False, self.clock() + self.quiet     # presses kept by Kodi meanwhile arrive now: passed over
        try:
            self.home.clearProperty(PROPERTY)
        except Exception:
            pass

    def started(self):
        try:
            self._follow()
        except Exception:               # its window cannot be followed: do not keep the rows waiting for it
            self.finished()

    def _follow(self):
        threading.Thread(target=self._watch, args=(self.gui.getCurrentWindowDialogId(),), name='kodi-windows-one-sign-in', daemon=True).start()

    def _watch(self, own):
        monitor = self.xbmc.Monitor()
        until, seen = self.clock() + self.patience, False
        try:
            while not monitor.waitForAbort(.1):
                other = self.gui.getCurrentWindowDialogId() != own
                if other and not seen:
                    seen = True
                    self.home.clearProperty(PROPERTY)
                elif seen and not other or not seen and self.clock() >= until:
                    break
        except Exception:
            pass
        self.finished()

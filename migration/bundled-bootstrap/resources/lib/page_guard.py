"""Windows: one tap opens one page (Sir, 2026-12-23: a tap on a slow start showed nothing, so it was tapped again and "then a bunch of boxes would open").

Every RunScript is a new script that Kodi starts at once, so five taps started five copies of a page. For the pages that open a window (IOS_PAGES, WINDOWS_PAGES):
- begin(): while the same page with the same words after it is still opening, another tap ends right away. The mark is kept fresh by the script that is opening the page and
  counts for STALE seconds without that, so a script that died never blocks its page. Once the page has been on the screen for SETTLED seconds a new start is let through:
  a tap that comes then comes from something on top of it, never from the row that opened it.
- the white circle (windows/ui/tapcircle.py) is on while PROPERTY is set. The skin sets it with the tap itself, before any Python; it goes when the window is there, when the
  script ends and, whatever happens, after 8 seconds (the circle's own alarm).
- windows opened by the script do not take a press that was made before they were there (settled_window).
The phone does not use this file (default.py asks os.name)."""
import threading
import time

PROPERTY = 'KodiWindows.Opening'
MARK = 'KodiWindows.Open.'
STALE = 8.0          # seconds a mark counts without a sign of life from its script
BEAT = 1.0
SETTLED = 1.5
EARLY = .35          # a press this soon after a window came was meant for the page under it
AFTER_INIT = .1      # presses kept by Kodi while the window filled itself arrive at once afterwards

# Pages of service.kodi.ios.bootstrap that open a window. Not here: commands that may repeat (refresh_rows, tabs_sync, reimagined_values, download, next_episode ...), the
# player's own buttons (cast, tracks, speed, picture_page), and the Sports pages, which have had their own check in default.py since version 1.
IOS_PAGES = frozenset(('files_browser', 'onboarding', 'drive_accounts_page', 'addon_changelog', 'addon_search', 'addon_zip', 'setup_open', 'setup_home', 'drive_attention',
                       'debrid_signin_page', 'torbox_signin_page', 'more_signin_page', 'premiumize_cloud_page', 'simkl_signin_page', 'simkl_page', 'trakt_page', 'watch_history_page',
                       'download_route_page', 'live', 'live_edit', 'playlist_page', 'debrid_choose_page', 'notifications', 'airplay_settings', 'accounts_page', 'profiles_page',
                       'favourites_page', 'how_it_works_page', 'providers_page', 'favourites_manager', 'favourites_import_page', 'settings_search', 'addon_updates', 'season_menu',
                       'library_status', 'tool_pages', 'customise_rows', 'section_page', 'settings_category', 'subtitle_test', 'addon_settings', 'skin_settings_page',
                       'upscale_settings', 'library_manager', 'library_repair_page', 'copy_problems', 'peer_details'))
WINDOWS_PAGES = frozenset(('subtitlekey', 'exit', 'addons', 'addons_list', 'setpage', 'files', 'events_page', 'addons_zip', 'addons_repo_search', 'custom', 'videosettings',
                           'update'))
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
        self.state = 'opening'
        self.over = threading.Event()

    def _write(self):
        self.home.setProperty(self.mark, '%s|%.2f|%s' % (self.token, self.clock(), self.state))

    def _read(self):
        try:
            token, stamp, state = self.home.getProperty(self.mark).split('|')
            return token, self.clock() - float(stamp), state
        except ValueError:
            return '', 0.0, ''

    def begin(self, beat=True):
        """True when this script may open its page; False when the page is already opening (or has only just come)."""
        token, age, state = self._read()
        if token and (state == 'opening' and 0 <= age < STALE or state == 'shown' and 0 <= age < SETTLED):
            if state == 'shown':
                self.home.clearProperty(PROPERTY)
            return False
        self._write()
        self.sleep(.03)                       # two taps in the same instant: the one that wrote last opens the page
        if self._read()[0] != self.token:
            return False
        self.home.setProperty(PROPERTY, self.page)
        if beat:
            threading.Thread(target=self._beat, name='kodi-windows-page-guard', daemon=True).start()
        return True

    def _beat(self):
        while not self.over.wait(BEAT) and self.state == 'opening':
            self._write()

    def shown(self):
        """Its window is there: the circle goes, and the mark says so."""
        if self.state == 'opening' and not self.over.is_set():
            self.state = 'shown'
            self._write()
            self.home.clearProperty(PROPERTY)

    def end(self):
        """Closed, failed or nothing to show."""
        self.over.set()
        if self._read()[0] == self.token:
            self.home.clearProperty(self.mark)
        if self.state == 'opening' and self.home.getProperty(PROPERTY) == self.page:
            self.home.clearProperty(PROPERTY)


def settled_window(base, shown, clock=time.monotonic):
    """`base` (WindowXMLDialog or WindowXML) whose windows tell `shown` they are there and pass over presses made before that."""
    class Settled(base):
        def doModal(self):
            init, press, state = self.onInit, self.onClick, {'from': clock() + 3600}

            def on_init():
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
            try:
                base.doModal(self)
            finally:
                del self.onInit, self.onClick      # they hold the window: Kodi frees it when the script lets go
    return Settled


def install(xbmc, xbmcgui, guard):
    """In this script only: its windows are settled windows, and a RunScript that opens one of our pages puts the circle on at once."""
    for name in ('WindowXMLDialog', 'WindowXML'):
        setattr(xbmcgui, name, settled_window(getattr(xbmcgui, name), guard.shown))
    run = xbmc.executebuiltin

    def executebuiltin(command, *rest):
        page = page_of(command)
        if page:
            guard.home.setProperty(PROPERTY, page)
        return run(command, *rest)
    xbmc.executebuiltin = executebuiltin


def start(xbmc, xbmcgui, page, words=(), pages=IOS_PAGES):
    """For the two script entries. None: not a page this looks after. False: already opening, stop here. Else the guard, to be ended when the script is done."""
    if page not in pages:
        return None
    guard = Guard(xbmcgui.Window(10000), page, words)
    if not guard.begin():
        return False
    install(xbmc, xbmcgui, guard)
    return guard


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
        self.home.setProperty(PROPERTY, name)
        return True

    def handed(self, began):
        """After a step that may or may not have waited for its window: one that came back within a second did not."""
        self.started() if self.clock() - began < 1 else self.finished()

    def finished(self):
        self.home.clearProperty(PROPERTY)
        with self.lock:
            self.busy, self.free_at = False, self.clock() + self.quiet     # presses kept by Kodi meanwhile arrive now: passed over

    def started(self):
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

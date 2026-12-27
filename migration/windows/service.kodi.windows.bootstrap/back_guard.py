"""Back never lands on an add-on's plain root menu (PC 2026-12-14: Back from the Episodes page showed the TMDb Helper root list, Movies / TV shows / People / Search).

Kodi computes the parent of a plugin folder from its address when the window has no history to go back to (a page opened with ActivateWindow, a season list opened by the season link).
For TMDb Helper that parent is `plugin://plugin.video.themoviedb.helper/`, a plain list nobody wants. This watcher keeps the last few folders the Videos window showed. When the folder
becomes a plugin root that was never asked for, it logs one line (the add-on id and a count, never a path) and returns to the folder before the one that was left (the show page, the season
list, the search results); with nothing before it, it goes Home. A root the person did open on purpose (the previous folder was not a plugin folder, e.g. Home or a different add-on's root
entry) is left alone only if it is not in ROOTS_BLOCKED. Compatible with Kodi's embedded Python 3.8.
"""
import re
import time

ROOT = re.compile(r'^plugin://([^/?]+)/?$')
BLOCKED = ('plugin.video.themoviedb.helper',)      # roots to redirect; other add-ons keep theirs (Umbrella's own menu is a real page)
DEPTH = 8
HOLD = 1.5                                          # seconds before a second redirect is allowed (a root that keeps coming back must not loop)
# Kodi's own root of the Videos window (Files, Playlists, Video add-ons): never a page of ours (Sir, 2026-12-24: "this page gotta go"). Kodi gets there when Back follows a parent
# or the window history into Videos without a path.
VIDEO_ROOT = ('', 'library://video', 'library://video/')
BROWSER_ROOT = ('addons://',)                        # the add-on browser's start page, the same case (Advisor 2026-12-24): it holds Kodi's own "Install from zip file"
# Kodi's own "Add-ons" lists (addons://sources/video and the like), our helpers among them: never a page (Sir's photo, 2026-12-24). Kodi gets there as the parent of an
# add-on's front page. The list before it is the add-on just left, so this is only ever left for the window before, never 'update' (that would go round and round).
SOURCES = 'addons://sources'
MEDIA = 'Window.IsActive(videos) | Window.IsActive(music) | Window.IsActive(programs) | Window.IsActive(pictures)'
SETTLE = 1.0                                        # an empty path with no rows and nothing loading must last this long: a normal page has one for a moment while it loads


class Guard:
    def __init__(self, depth=DEPTH):
        self.stack = []
        self.depth = depth
        self.redirects = 0
        self.last_redirect = -HOLD
        self.empty_since = None
        self.tried = []          # ways off the video root already taken for this arrival
        self.candidate, self.since = None, 0.0
        self.last_sources = -5.0

    def shown(self, path, rows, loading, now):
        """A list the person really saw: rows and nothing loading for a second. Kodi names a new list as soon as its load begins, so one that never came used to count as
        "the page before" and was opened again (seen in the test copy)."""
        if not rows or loading:
            self.candidate = None
            return False
        if path != self.candidate:
            self.candidate, self.since = path, now
        return now - self.since >= 1.0

    def off_root(self, since):
        """Where the person came from: the list shown before in this window, else the window before this one (Kodi's own PreviousMenu, so Search stays Search), else Home.
        Each is tried once; the next one only when the root is back or still there."""
        if since >= 5:
            self.tried = []
        earlier = [p for p in self.stack if not ROOT.match(p) and p not in VIDEO_ROOT]
        if earlier and not self.tried:
            way = ('update', earlier[-1], 'video')
        elif 'leave' not in self.tried:
            way = ('leave', None, 'video')
        else:
            way = ('home', None, 'video')
        self.tried.append(way[0])
        return way

    def root(self, on, path, now, items, loading, roots=VIDEO_ROOT):
        """True when one of Kodi's root pages is really on screen: its path and either its rows, or nothing at all coming for SETTLE seconds."""
        if not on or path not in roots or loading:
            self.empty_since = None
            return False
        if self.empty_since is None:
            self.empty_since = now
        return items > 0 or now - self.empty_since >= SETTLE

    def step(self, videos, path, now, items=0, loading=False, browser=False, seen=True, media=False):
        """Returns None, or (what, folder, whose root) - what: 'update', 'leave', 'home' or 'addons' - when Back landed on a blocked root or Kodi's video root. Logs nothing itself."""
        if (videos or media) and path.startswith(SOURCES):
            if not self.root(True, path, now, items, loading, (path,)) or now - self.last_redirect < HOLD:
                return None
            self.empty_since, self.last_redirect = None, now
            self.redirects += 1
            again, self.last_sources = now - self.last_sources < 5, now
            return ('addons' if again else 'leave', None, 'add-ons list')          # still there after leaving: our Add-ons page
        if browser:
            if not self.root(True, path, now, items, loading, BROWSER_ROOT) or now - self.last_redirect < HOLD:
                return None
            self.empty_since, self.last_redirect, self.stack = None, now, []
            self.redirects += 1
            return ('addons', None, 'add-on')
        if self.root(videos, path, now, items, loading):
            self.empty_since = None
            if now - self.last_redirect < HOLD:
                return None
            since, self.last_redirect = now - self.last_redirect, now
            self.redirects += 1
            return self.off_root(since)
        if not videos or not path:
            if not videos:
                self.stack = []
            return None
        if self.stack and self.stack[-1] == path:
            return None
        match = ROOT.match(path)
        if match and match.group(1) in BLOCKED:
            if now - self.last_redirect < HOLD:
                return None
            self.last_redirect = now
            self.redirects += 1
            earlier = [p for p in self.stack[:-1] if not ROOT.match(p)]
            if earlier:
                target = earlier[-1]
                del self.stack[self.stack.index(target) + 1:]
                return ('update', target, match.group(1))
            self.stack = []
            return ('home', None, match.group(1))
        if not seen:
            return None
        self.stack.append(path)
        del self.stack[:-self.depth]
        return None


def run(xbmc, monitor, log, clock=time.monotonic):
    """Never raises. Looks four times a second."""
    guard = Guard()
    while not monitor.waitForAbort(0.25):
        try:
            videos = bool(xbmc.getCondVisibility('Window.IsActive(videos)'))
            path = xbmc.getInfoLabel('Container.FolderPath') or ''
            items, loading = 0, False
            browser = not videos and bool(xbmc.getCondVisibility('Window.IsActive(addonbrowser)'))
            media = path.startswith(SOURCES) and bool(xbmc.getCondVisibility(MEDIA))
            if videos or media or browser and path in BROWSER_ROOT:
                count = xbmc.getInfoLabel('Container.NumItems') or ''
                items = int(count) if count.isdigit() else 0
                loading = bool(xbmc.getCondVisibility('Container.IsUpdating | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'))
            now = clock()
            action = guard.step(videos, path, now, items, loading, browser, guard.shown(path, items, loading, now), media)
            if action is None:
                continue
            log('Kodi Windows back: landed on the %s root menu (redirect %d), %s' % (action[2], guard.redirects, {'update': 'returning to the page before', 'leave': 'leaving for the window before', 'home': 'going Home', 'addons': 'going to our Add-ons page'}[action[0]]))
            if action[0] == 'addons':
                xbmc.executebuiltin('ActivateWindow(home)', True)
                xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,addons)')
            elif action[0] == 'leave':
                xbmc.executebuiltin('Action(PreviousMenu)')
            elif action[0] == 'update':
                xbmc.executebuiltin('Container.Update(%s,replace)' % action[1])
            else:
                xbmc.executebuiltin('ActivateWindow(home)')
        except Exception as error:
            log('Kodi Windows back: ' + type(error).__name__)
            monitor.waitForAbort(5)

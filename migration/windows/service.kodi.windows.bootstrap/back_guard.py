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
SETTLE = 1.0                                        # an empty path with no rows and nothing loading must last this long: a normal page has one for a moment while it loads


class Guard:
    def __init__(self, depth=DEPTH):
        self.stack = []
        self.depth = depth
        self.redirects = 0
        self.last_redirect = -HOLD
        self.empty_since = None

    def root(self, videos, path, now, items, loading):
        """True when Kodi's video root is really on screen: its path and either its rows, or nothing at all coming for SETTLE seconds."""
        if not videos or path not in VIDEO_ROOT or loading:
            self.empty_since = None
            return False
        if self.empty_since is None:
            self.empty_since = now
        return items > 0 or now - self.empty_since >= SETTLE

    def step(self, videos, path, now, items=0, loading=False):
        """Returns None, or ('update', folder) / ('home', None) when Back landed on a blocked root or Kodi's video root. Logs nothing itself."""
        if self.root(videos, path, now, items, loading):
            self.empty_since = None
            if now - self.last_redirect < HOLD:
                return None
            self.last_redirect = now
            self.redirects += 1
            self.stack = []                 # Home: going back into a page from here could open a list whose script is still being stopped
            return ('home', None, 'video')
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
            if videos and path in VIDEO_ROOT:          # asked only then
                count = xbmc.getInfoLabel('Container.NumItems') or ''
                items = int(count) if count.isdigit() else 0
                loading = bool(xbmc.getCondVisibility('Container.IsUpdating | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'))
            action = guard.step(videos, path, clock(), items, loading)
            if action is None:
                continue
            log('Kodi Windows back: landed on the %s root menu (redirect %d), %s' % (action[2], guard.redirects, 'returning to the page before' if action[0] == 'update' else 'no page before, going Home'))
            if action[0] == 'update':
                xbmc.executebuiltin('Container.Update(%s,replace)' % action[1])
            else:
                xbmc.executebuiltin('ActivateWindow(home)')
        except Exception as error:
            log('Kodi Windows back: ' + type(error).__name__)
            monitor.waitForAbort(5)

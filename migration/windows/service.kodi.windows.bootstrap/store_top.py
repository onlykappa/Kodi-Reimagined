"""The Add-ons browser opens every folder it enters at the top (beta 2: the Video add-ons list opened on row 133 of 189, the row last used).

Kodi remembers the row last picked in a folder and puts you back on it when you walk into that folder again. That is right for Back (the category list
keeps its place) and wrong for going in. This watcher sees the browser (window addonbrowser) change folder, and when the new folder is not the parent of
the one just left, it puts the list on its first row once the rows are there. It only moves a list that already has the focus, so it never takes the focus
from Back or Search. Compatible with Kodi's embedded Python 3.8.
"""
LISTS = (50, 51, 52)    # the browser's list views (migration/windows/ui/addonstore.py)


class Guard:
    def __init__(self):
        self.last = None
        self.pending = False

    def step(self, active, path, rows, current, in_list):
        """True when the focused list should go to its first row now."""
        if not active:
            self.last, self.pending = None, False
            return False
        if path != self.last:
            came_back = bool(self.last) and self.last.startswith(path) and len(self.last) > len(path)   # Back lands on the parent: Kodi keeps its place there
            self.pending = not came_back
            self.last = path
        if not self.pending or rows <= 0:
            return False
        self.pending = False
        return bool(in_list) and current > 1


def run(xbmc, monitor, log):
    """Never raises. Looks four times a second."""
    guard = Guard()
    while not monitor.waitForAbort(0.25):
        try:
            active = bool(xbmc.getCondVisibility('Window.IsActive(addonbrowser)'))
            if not active and guard.last is None:
                continue
            focus = [n for n in LISTS if xbmc.getCondVisibility('Control.HasFocus(%d)' % n)]
            try:
                rows = int(xbmc.getInfoLabel('Container.NumItems') or 0)
                current = int(xbmc.getInfoLabel('Container.CurrentItem') or 0)
            except ValueError:
                rows, current = 0, 0
            if guard.step(active, xbmc.getInfoLabel('Container.FolderPath') or '', rows, current, bool(focus)):
                xbmc.executebuiltin('SetFocus(%d,0,absolute)' % focus[0])
        except Exception as error:
            log('Kodi Windows store top: ' + type(error).__name__)
            monitor.waitForAbort(5)

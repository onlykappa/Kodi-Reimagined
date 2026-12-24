"""The Add-ons browser opens every folder it enters at the top (beta 2: the Video add-ons list opened on row 133 of 189, the row last used).

Kodi remembers the row last picked in a folder and puts you back on it when you walk into that folder again. That is right for Back (the category list
keeps its place) and wrong for going in. This watcher sees the browser (window addonbrowser) change folder, and when the new folder is not the parent of
the one just left, it puts the list on its first row once the rows are there. It only moves a list that already has the focus, so it never takes the focus
from Back or Search.

One exception: My add-ons and its search open a folder for one add-on (addons_list.py). go_to() then puts the list on that add-on's row and opens its
page; while it looks, HOLD on the Home window tells the watcher to leave that folder alone. Not found: the folder opens at the top as always.
Compatible with Kodi's embedded Python 3.8.
"""
import time

LISTS = (50, 51, 52)    # the browser's list views (migration/windows/ui/addonstore.py)
HOLD = 'KodiWindows.StoreRow'   # Home window: 'wait|<folder>' while go_to() looks for a row there, 'placed|<folder>' once the list is on it
FIND, SETTLE, PAGE = 10, 2, 3   # seconds at most: to find the row, for the list to be on it, for the add-on's page to open
LOOKS = 3                       # times a loaded list is read without the add-on in it before giving up
BROWSER = 'Window.IsActive(addonbrowser)'


def held(value, path):
    """'wait' or 'placed' when HOLD's value is about this folder, else ''."""
    state, _, folder = (value or '').partition('|')
    return state if folder and folder.rstrip('/') == path.rstrip('/') else ''


def number(text):
    try:
        return int(text or 0)
    except ValueError:
        return 0


def is_addon(xbmc, item, addonid):
    """item: 'Container(50).ListItemAbsolute(3)'. Kodi gives every add-on row its id; the end of its path is the same id."""
    ident = xbmc.getInfoLabel(item + '.Property(Addon.ID)') or (xbmc.getInfoLabel(item + '.FileNameAndPath') or '').rstrip('/').rsplit('/', 1)[-1]
    return ident == addonid


def go_to(xbmc, monitor, folder, addonid, placed=lambda: None, clock=time.monotonic):
    """Put the browser, just opened on folder, on the add-on's row and press it. 'page': its page is open; 'row': the list is on its row but no page
    opened; '': the row was not found, nothing was moved. placed() is called once the list is on the row. Every wait is bounded."""
    if not (folder and addonid):
        return ''
    end, looks, view, row = clock() + FIND, 0, None, None
    while row is None:
        if looks >= LOOKS or clock() >= end or not xbmc.getCondVisibility(BROWSER):
            return ''
        rows = number(xbmc.getInfoLabel('Container.NumItems'))
        view = next((n for n in LISTS if xbmc.getCondVisibility('Control.IsVisible(%d)' % n)), None)
        if rows > 0 and view and (xbmc.getInfoLabel('Container.FolderPath') or '').rstrip('/') == folder.rstrip('/'):
            looks += 1
            for n in range(rows + 1):          # + 1: Kodi may put a ".." row, which it does not count, first
                if clock() >= end:
                    return ''
                if is_addon(xbmc, 'Container(%d).ListItemAbsolute(%d)' % (view, n), addonid):
                    row = n
                    break
        if row is None and monitor.waitForAbort(0.2):
            return ''
    end = clock() + SETTLE
    while True:
        xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (view, row))
        if monitor.waitForAbort(0.1):
            return ''
        if xbmc.getCondVisibility('Control.HasFocus(%d)' % view) and is_addon(xbmc, 'Container(%d).ListItem' % view, addonid):
            break
        if clock() >= end or not xbmc.getCondVisibility(BROWSER):
            return ''
    placed()
    if xbmc.getCondVisibility('System.HasActiveModalDialog | Container(%d).ListItem.IsFolder' % view):
        return 'row'                           # something else is asking, or pressing would open a folder
    xbmc.executebuiltin('Action(Select,addonbrowser)')
    end = clock() + PAGE
    while clock() < end:
        if xbmc.getCondVisibility('Window.IsActive(addoninformation)'):
            return 'page'
        if monitor.waitForAbort(0.1):
            break
    return 'row'


class Guard:
    def __init__(self):
        self.last = None
        self.pending = False

    def step(self, active, path, rows, current, in_list, hold=''):
        """True when the focused list should go to its first row now."""
        if not active:
            self.last, self.pending = None, False
            return False
        if not path:                # Kodi could not say just now: not a change of folder
            return False
        if path != self.last:
            came_back = bool(self.last) and self.last.startswith(path) and len(self.last) > len(path)   # Back lands on the parent: Kodi keeps its place there
            self.pending = not came_back
            self.last = path
        if hold == 'placed':        # go_to() put the list on the add-on asked for
            self.pending = False
        if hold == 'wait' or not self.pending or rows <= 0:
            return False
        self.pending = False
        return bool(in_list) and current > 1


def run(xbmc, monitor, log, pictures=None, updates=None):
    """Never raises. Looks four times a second, ten times while the browser is open. pictures: addon_icons.Pictures, told what the browser shows. updates: windows_updates.Watch."""
    guard = Guard()
    if pictures:
        pictures.save()
    active = False
    while not monitor.waitForAbort(0.1 if active else 0.25):
        try:
            active = bool(xbmc.getCondVisibility('Window.IsActive(addonbrowser)'))
            if updates and not active:
                updates.step(False, '')
            if not active and guard.last is None:
                if pictures:
                    pictures.step(False, '', 0, 0)
                continue
            focus = [n for n in LISTS if xbmc.getCondVisibility('Control.HasFocus(%d)' % n)]
            rows, current = number(xbmc.getInfoLabel('Container.NumItems')), number(xbmc.getInfoLabel('Container.CurrentItem'))
            path = xbmc.getInfoLabel('Container.FolderPath') or ''
            if pictures:
                ours = path.startswith('addons://outdated')          # our own rows (windows_updates.py) are the ones on the screen
                pictures.step(active, path, rows, number(xbmc.getInfoLabel('Container(53).CurrentItem')) or 1 if ours else current)
            if updates and active:
                updates.step(True, path)
            hold = held(xbmc.getInfoLabel('Window(home).Property(%s)' % HOLD), path) if active else ''
            if guard.step(active, path, rows, current, bool(focus), hold):
                xbmc.executebuiltin('SetFocus(%d,0,absolute)' % focus[0])
            if hold == 'placed':        # taken note of: walking into this folder again later opens it at the top
                xbmc.executebuiltin('ClearProperty(%s,home)' % HOLD)
        except Exception as error:
            log('Kodi Windows store top: ' + type(error).__name__)
            monitor.waitForAbort(5)

"""Available updates, for the add-ons the person installed (Sir, 2026-12-23: a fresh start says 0 updates, and what comes with the app updates with the app). Python 3.8.

Kodi's own list (addons://outdated/) and number (System.AddonUpdateCount) also hold the parts we ship. Watch leaves those out, by the list the package build saved, and puts the
rest on the Home window: kw.up.count, and for the page (AddonBrowser.xml, migration/windows/ui/addonstore.py) kw.up.<n>.id, .name, .line, .icon and .state for n = 1, 2, ...
Kodi's list stays on that page as list 51, drawn as nothing: only from there does Kodi open an add-on's page and update it.

open_page(): a press on one of ours opens Kodi's page of it. update_all(): Kodi's own "Update all" when its list holds nothing but ours, else one after the other.
"""
import addons_data as data
import store_top
from shared import t

FOLDER = 'addons://outdated/'
KODI_LIST, OURS, BUTTON_CHECK = 51, 53, 9011
SLOTS = 40                              # rows the page has room for (addonstore.py draws as many)
COUNT, READY = 'kw.up.count', 'kw.up.ready'
PRESS = 'kw.up.press'                   # 'page' or 'quiet' while a script works in Kodi's list: it keeps the focus; 'quiet' also hides the add-on's page
NOTIFY = 1                              # general.addonupdates: tell me
DETAIL = 'Window.IsActive(addoninformation)'
BUSY = 'System.HasActiveModalDialog'


def mine(ids, shipped):
    """Of these add-ons, in Kodi's order, the ones the person updates: their own (a library an add-on of theirs brought along is theirs too), and the built-in
    ones we did not change (YouTube)."""
    may = data.updatable()
    return [i for i in ids if i and (i in may or (i not in data.OURS and i not in shipped and not i.startswith(data.KODI)))]


def words(n):
    return (t('%d add-on can be updated') if n == 1 else t('%d add-ons can be updated')) % n


class Watch:
    """step() is called by the store's watcher (store_top.run), often. home: the Home window. listdir: xbmcvfs.listdir. tell(n): a notification."""
    def __init__(self, xbmc, home, listdir, tell, log, shipped=None):
        self.xbmc, self.home, self.listdir, self.tell, self.log = xbmc, home, listdir, tell, log
        self.shipped = data.shipped() if shipped is None else shipped
        self.kodis = None                # Kodi's number when ours was last counted
        self.told = 0
        self.seen, self.versions = None, {}
        self.wait = self.shown = 0

    def put(self, name, value):
        if self.home.getProperty(name) != value:
            self.home.setProperty(name, value)

    def count(self):
        """Only when Kodi's own number changed: its list is not cheap to make."""
        number = self.xbmc.getInfoLabel('System.AddonUpdateCount') or ''
        if number == self.kodis or not number:
            return
        ids = []
        if number != '0':
            folders, files = self.listdir(FOLDER)
            ids = [i for i in list(files) + list(folders) if i not in ('update_all', 'update_allowed')]
        self.kodis = number
        self.publish_count(len(mine(ids, self.shipped)))

    def publish_count(self, n):
        self.put(COUNT, str(n) if n else '')
        self.put(READY, 'true')
        if n > self.told and data.rpc(self.xbmc, 'Settings.GetSettingValue', {'setting': 'general.addonupdates'}).get('value') == NOTIFY:
            self.tell(n)
        self.told = n

    def label(self, row, name):
        return self.xbmc.getInfoLabel('Container(%d).ListItemAbsolute(%d).%s' % (KODI_LIST, row, name)) or ''

    def rows(self):
        """The page's rows, read from Kodi's list on it."""
        total = store_top.number(self.xbmc.getInfoLabel('Container(%d).NumItems' % KODI_LIST))
        ids = [self.label(n, 'Property(Addon.ID)') for n in range(total + 1)]        # + 1: a ".." row Kodi does not count
        ours = set(mine(ids, self.shipped))
        if (total, ids) != self.seen:
            self.seen = (total, ids)
            self.versions = {a.get('addonid'): a.get('version') for a in data.rpc(self.xbmc, 'Addons.GetAddons', {'installed': True, 'properties': ['version']}).get('addons') or []}
        out = []
        for n, ident in enumerate(ids):
            if ident in ours:
                old, new = data.plain_version(self.versions.get(ident)), data.plain_version(self.label(n, 'AddonVersion'))
                loading = self.label(n, 'Property(Addon.Downloading)') == 'true'
                out.append({'id': ident, 'name': self.label(n, 'Label'), 'line': '%s \u2192 %s' % (old, new) if old else t('Version ') + new, 'icon': self.label(n, 'Icon'),
                            'state': (t('Installing ') + self.label(n, 'Label2')).strip() if loading else ''})
        return out

    def page(self):
        found = self.rows()
        for n in range(1, SLOTS + 1):
            row = found[n - 1] if n <= len(found) else {}
            for key in ('name', 'line', 'icon', 'state', 'id'):
                self.put('kw.up.%d.%s' % (n, key), row.get(key, ''))
        self.publish_count(len(found))
        if self.shown and not found and not self.xbmc.getInfoLabel('System.CurrentControlId'):      # the last one is done: the focus was on it
            self.xbmc.executebuiltin('SetFocus(%d)' % BUTTON_CHECK)
        self.shown = len(found)

    def step(self, active, path):
        self.wait -= 1
        if self.wait > 0:
            return
        try:
            if active and path.startswith(FOLDER.rstrip('/')):
                self.wait = 5                               # twice a second
                if self.xbmc.getCondVisibility('Control.IsVisible(%d)' % KODI_LIST) and not self.xbmc.getCondVisibility('Container.IsUpdating'):
                    self.page()
            else:
                self.wait, self.seen = 20, None
                self.count()
        except Exception as error:
            self.wait = 50
            self.log('Kodi Windows add-on updates: ' + type(error).__name__)


def leave(xbmc, home):
    home.clearProperty(PRESS)
    if xbmc.getCondVisibility(store_top.BROWSER):
        xbmc.executebuiltin('SetFocus(%d)' % (OURS if xbmc.getCondVisibility('Integer.IsGreater(Container(%d).NumItems,0)' % OURS) else BUTTON_CHECK))


def wait_while(xbmc, monitor, condition, seconds):
    for _ in range(int(seconds * 5)):
        if not xbmc.getCondVisibility(condition):
            return True
        if monitor.waitForAbort(.2):
            break
    return False


def open_page(xbmc, home, monitor, ident, quiet=False):
    """Kodi's page of this add-on, opened from its own list. True when it opened."""
    home.setProperty(PRESS, 'quiet' if quiet else 'page')
    return store_top.go_to(xbmc, monitor, FOLDER, ident) == 'page'


def press(ident):
    import xbmc, xbmcgui
    home, monitor = xbmcgui.Window(10000), xbmc.Monitor()
    if not ident or home.getProperty(PRESS):
        return
    try:
        if open_page(xbmc, home, monitor, ident):
            wait_while(xbmc, monitor, DETAIL, 3600)
    finally:
        leave(xbmc, home)


def waiting(home):
    """The page's rows that are not being installed already."""
    rows = [(home.getProperty('kw.up.%d.id' % n), home.getProperty('kw.up.%d.state' % n)) for n in range(1, SLOTS + 1)]
    return [i for i, state in rows if i and not state]


def update_all(xbmc=None, home=None, monitor=None):
    """Only what the page shows. Kodi has one button for its whole list, so with a part of ours in that list each add-on is updated from its own page, which stays unseen."""
    if xbmc is None:
        import xbmc
        import xbmcgui
        home, monitor = xbmcgui.Window(10000), xbmc.Monitor()
    if home.getProperty(PRESS):
        return 0
    done, ids = 0, waiting(home)
    try:
        total = store_top.number(xbmc.getInfoLabel('Container(%d).NumItems' % KODI_LIST))
        kodis = [xbmc.getInfoLabel('Container(%d).ListItemAbsolute(%d).Property(Addon.ID)' % (KODI_LIST, n)) for n in range(total + 1)]
        own = [n for n in range(total) if xbmc.getInfoLabel('Container(%d).ListItemAbsolute(%d).FolderPath' % (KODI_LIST, n)) == 'addons://update_all/']
        if ids and own and set(i for i in kodis if i) == set(ids):
            home.setProperty(PRESS, 'page')
            xbmc.executebuiltin('SetFocus(%d,%d,absolute)' % (KODI_LIST, own[0]))
            if monitor.waitForAbort(.3):
                return 0
            if xbmc.getInfoLabel('Container(%d).ListItem.FolderPath' % KODI_LIST) == 'addons://update_all/':
                xbmc.executebuiltin('Action(Select,addonbrowser)')
                monitor.waitForAbort(1)
                return len(ids)
        for ident in ids:
            if monitor.abortRequested() or not xbmc.getCondVisibility(store_top.BROWSER):
                break
            if not open_page(xbmc, home, monitor, ident, quiet=True):
                continue
            if xbmc.getCondVisibility('Control.IsEnabled(6) + String.IsEqual(Control.GetLabel(6),$LOCALIZE[24138])'):      # it reads Update
                xbmc.executebuiltin('SendClick(6)')
                done += 1
            else:
                xbmc.executebuiltin('Dialog.Close(addoninformation,true)')
            wait_while(xbmc, monitor, DETAIL, 5)
            wait_while(xbmc, monitor, BUSY, 120)            # Kodi asks when an add-on needs other add-ons too
        return done
    finally:
        leave(xbmc, home)

"""My add-ons, by category, and add-on search (IOSAddonsList.xml, drawn by migration/windows/ui/addonslist.py), Version 1.2 Set 1 board 2. Compatible with Kodi's
embedded Python 3.8.

Search shows the installed matches at once. What the repositories offer is read by a second thread (Finder) while the white circle turns, and its matches are added below; only when
both are done can the page say Nothing found. The pictures of the offered add-ons are fetched for the rows on the screen, several at once, and kept; a puzzle piece stands there until one is found.

Opened from the Add-ons home: My add-ons (RunScript(service.kodi.windows.bootstrap,addons_list)) and Search (...,addons_list,search). Every add-on shows its own icon
(Kodi's thumbnail for it). Moving up and down the categories changes the list at once; pressing an add-on opens its page (addon_detail.py, board 3) and the list is read
again when that page closes. The add-on page is Kodi's own add-on dialog (redrawn by addondetail.py), which Kodi opens only from its own add-on
lists, so a press opens Kodi's add-on list at the folder that holds the add-on, goes to its row and presses it (store_top.go_to); if the row is not found the list stays open at the top. Typing uses Kodi's keyboard until the Set 2 text entry exists. Reads only through Kodi's APIs (addons_data.py).
"""
import threading

import addons_data as data
import store_top
from shared import t

BACK, SEARCH, CATS, ADDONS, RESULTS = 9001, 9002, 9100, 9200, 9300
CARD_LIST, CARD_RESULTS = 9201, 9301
LIST_EMPTY, RESULTS_EMPTY = 9210, 9310   # board 8 screen 5: Install from repository / Search again
ROW_H, ROWS_SHOWN = 126, 6          # addonslist.py: rows of 126, six fit above the bottom of the 1080 page
BACK_ACTIONS = (9, 10, 92)


def line(addon, with_category):
    version = t('Version %s') % addon['version'] if addon['version'] else ''
    if with_category:
        return ' \u00b7 '.join(x for x in (t(data.NAMES.get(addon['category'], '')), version) if x)
    return version


PIECE = 'special://skin/extras/icons/puzzle-piece.png'       # until a picture is found and loaded


def shown_picture(icon):
    """An installed add-on's picture straight from this PC (Kodi's own name for it goes through its picture cache first), or the puzzle piece."""
    import addon_icons
    return PIECE if not icon or 'DefaultAddon' in icon else addon_icons.on_disk(icon) or icon


def rows(items, with_category):
    """What each list row shows: (label, properties, icon)."""
    return [(a['name'], {'line': line(a, with_category), 'state': 'new' if a.get('installed') is False else 'on' if a['enabled'] else 'off', 'update': 'true' if a['update'] else '', 'addonid': a['id'],
                         'folder': a.get('folder', '')}, shown_picture(a['icon']))
            for a in items]


def results_line(n):
    return t('%d RESULT' if n == 1 else '%d RESULTS') % n


def card_height(n):
    return max(1, min(n, ROWS_SHOWN)) * ROW_H


NEAR = 9               # rows above and below the chosen one that can be on the screen (a 3:2 screen shows eight)
AT_ONCE = 6            # pictures looked for at the same time


def picture_of(addon, known, find):
    """An offered add-on's picture, or ''. known: what was found before, by add-on id. find(id, addresses): addon_icons.get, which keeps it on this PC."""
    if addon['id'] not in known:
        try:
            known[addon['id']] = find(addon['id'], addon.get('pictures') or ()) or ''
        except Exception:
            known[addon['id']] = ''            # the puzzle piece stays
    return known[addon['id']]


class Finder:
    """One search in the repositories, away from the page's own thread. stop() ends it: nothing it finds after that reaches the page.
    read() -> the add-ons offered; done(found, failed) and paint(row, address) are the page's; near() -> the chosen row."""

    def __init__(self, read, done, paint, near, first, known, wait, find, at_once=AT_ONCE):
        self.read, self.done, self.paint, self.near, self.first, self.known, self.wait, self.find = read, done, paint, near, first, known, wait, find
        self.at_once = at_once
        self.picking = threading.Lock()
        self.stopped = threading.Event()
        self.lock = threading.RLock()          # held while the page is touched, and by stop(): the page never goes in the middle of a change

    def touch(self, change, *args):
        """change(*args) on the page, or None when the search was stopped."""
        with self.lock:
            return None if self.stopped.is_set() else change(*args)

    def start(self):
        threading.Thread(target=self.run, name='kodi-windows-addon-search', daemon=True).start()
        return self

    def stop(self):
        with self.lock:
            self.stopped.set()

    def run(self):
        found, failed = [], False
        try:
            found = self.read()
        except Exception:
            failed = True
        if self.stopped.is_set():
            return
        try:
            self.touch(self.done, found, failed)
            self.pictures(found)
        except Exception:                   # the page went while its rows were being changed
            if not self.stopped.is_set():
                raise

    def pictures(self, found):
        """Several at a time, the rows nearest the chosen one first."""
        left = set(range(len(found)))

        def more():
            try:
                self.some(found, left)
            except Exception:
                if not self.stopped.is_set():
                    raise
        for _ in range(min(self.at_once, len(left)) - 1):
            threading.Thread(target=more, name='kodi-windows-addon-search-picture', daemon=True).start()
        self.some(found, left)

    def some(self, found, left):
        while left and not self.stopped.is_set():
            at = self.touch(self.near)
            if at is None:
                return
            at -= self.first
            with self.picking:
                seen = sorted((n for n in left if abs(n - at) <= NEAR), key=lambda n: abs(n - at))[:1]
                left.difference_update(seen)
            if not seen:
                if self.wait(.3):
                    return
                continue
            address = picture_of(found[seen[0]], self.known, self.find)
            if address:
                self.touch(self.paint, self.first + seen[0], address)


def await_install(xbmc, control, addonid, stop, seconds=180):
    """Kodi downloads after the add-on's page has closed, so the search row still read "Not installed" (2026-12-24, Twitch). Waits for it and marks the row."""
    for _ in range(seconds):
        if stop.wait(1):
            return
        if xbmc.getCondVisibility('System.HasAddon(%s)' % addonid):
            for n in range(control.size()):
                row = control.getListItem(n)
                if row.getProperty('addonid') == addonid:
                    row.setProperty('state', 'on')
            return


def visit(xbmc, home, folder, addonid):
    """The add-on's page (Kodi opens it only from its own list, which stays black meanwhile), until it is closed: Back comes straight here (Sir's copy, 2026-12-23: it stopped at Kodi's list)."""
    import preintegrated
    preintegrated.visit(xbmc, home, xbmc.Monitor(), addonid, folder=folder, name=t('My add-ons'), stay=True)


def show(mode='list'):
    import xbmc, xbmcgui, xbmcaddon
    import addon_icons

    class Page(xbmcgui.WindowXML):
        items, key, query, catalog = [], 'all', '', None   # catalog: what the repositories offer, read once on the first search
        started = mode                     # search opened straight from the Add-ons home closes on Back; from My add-ons it goes back to the list
        ready = False
        finder, touched, looked = None, False, None      # looked: pictures found, by add-on id
        gone = threading.Event()                          # the page is closed

        def onInit(self):
            if not self.ready:
                self.ready = True
                self.nothing()
                self.setProperty('al.mode', self.mode)     # the right title and the circle while the installed add-ons are read
                self.setProperty('al.wait', 'true' if self.mode == 'search' else '')
                self.reload()
                if self.mode == 'search' and not self.query and not self.ask():
                    self.close()
                    return
                self.show_mode(first=True)

        # --- data -------------------------------------------------------------------
        def reload(self):
            try:
                shipped, waiting = data.shipped(), ()
                if xbmcgui.Window(10000).getProperty('kw.up.count'):
                    import xbmcvfs
                    import windows_updates
                    folders, files = xbmcvfs.listdir(windows_updates.FOLDER)
                    waiting = windows_updates.mine(list(files) + list(folders), shipped)
                self.items = data.addons(xbmc, shipped, waiting)
            except Exception as error:
                xbmc.log('[kodi-windows] My add-ons: reading add-ons failed: %r' % (error,), xbmc.LOGWARNING)
                self.items = []

        def fill(self, control_id, entries, card_id, more=False):
            control = self.getControl(control_id)
            if not more:
                control.reset()
            out = []
            for label, props, icon in entries:
                item = xbmcgui.ListItem(label, offscreen=True)
                item.setArt({'icon': icon, 'thumb': icon})
                for key, value in props.items():
                    item.setProperty(key, value)
                out.append(item)
            control.addItems(out)
            self.getControl(card_id).setHeight(card_height(control.size()))

        def fill_categories(self):
            counts = data.counts(self.items)
            control = self.getControl(CATS)
            control.reset()
            for key, name in data.CATEGORIES if self.items else data.CATEGORIES[:1]:      # none installed: All 0 alone (board addon-windows-06 screen 6)
                item = xbmcgui.ListItem(t(name), str(counts.get(key, 0)), offscreen=True)
                item.setProperty('key', key)
                item.select(key == self.key)
                control.addItem(item)
            control.selectItem([k for k, _ in data.CATEGORIES].index(self.key) if self.items else 0)

        def fill_list(self):
            self.fill(ADDONS, rows(data.in_category(self.items, self.key), False), CARD_LIST)
            name = data.NAMES.get(self.key, '')
            if self.items:
                self.nothing(t('No %s add-ons yet') % t(name.lower(), 'kind'), t('Install one from a repository.'), t('Browse add-ons'))
            else:
                self.nothing(t('You have not installed any add-ons yet'), t('Add-ons you install yourself will show up here.'), t('Browse add-ons'))

        def nothing(self, title='', line='', button=''):
            """The words of an empty page. Without a button's word the page draws none of it."""
            self.setProperty('al.empty', title)
            self.setProperty('al.empty.line', line)
            self.setProperty('al.empty.button', button)

        def offered(self):
            """Add-ons in the repositories on this PC that are not installed: a search finds them too (board 1 "Find an add-on by name")."""
            if self.catalog is None:
                self.catalog = data.available(xbmc, [a['id'] for a in self.items] + list(data.shipped()))
            return self.catalog

        def fill_results(self, want=''):
            """The installed matches now; the repositories' when they are read. want: the add-on whose page was open."""
            self.leave()
            mine, query = data.search(self.items, self.query), self.query
            self.fill(RESULTS, rows(mine, True), CARD_RESULTS)
            self.setProperty('al.query', query)
            self.setProperty('al.results', results_line(len(mine)))
            self.setProperty('al.wait', 'true')
            self.touched = False
            import xbmcvfs
            kept = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/addon_icons')
            monitor = xbmc.Monitor()
            if self.looked is None:
                self.looked = {}

            def read():
                try:
                    return data.search(self.offered(), query)
                except Exception as error:
                    xbmc.log('[kodi-windows] Add-on search: reading the repositories failed: %s' % type(error).__name__, xbmc.LOGWARNING)
                    raise

            def done(found, failed):
                self.fill(RESULTS, rows(found, True), CARD_RESULTS, more=True)
                self.setProperty('al.results', results_line(len(mine) + len(found)))
                if not mine and not found:
                    self.nothing(t('Nothing found for \u201c%s\u201d') % query,
                                 t('Your repositories could not be read. Try again.') if failed else t('Check the spelling or try a shorter word.'), t('Search again'))
                self.clearProperty('al.wait')
                spot = next((n for n, a in enumerate(mine + found) if a['id'] == want), -1)
                if not self.touched and (not mine or spot >= len(mine)):
                    if spot >= 0:
                        self.getControl(RESULTS).selectItem(spot)
                    self.focus(RESULTS, RESULTS_EMPTY)

            def paint(row, address):
                self.getControl(RESULTS).getListItem(row).setArt({'icon': address, 'thumb': address})
            self.finder = Finder(read, done, paint, lambda: self.getControl(RESULTS).getSelectedPosition(), len(mine), self.looked, monitor.waitForAbort,
                                 lambda ident, addresses: addon_icons.get(kept, ident, addresses)).start()

        def leave(self):
            """The search under way stops: another one starts, or the page goes."""
            if self.finder:
                self.finder.stop()
            self.finder = None
            self.clearProperty('al.wait')

        def show_mode(self, first=False, want=''):
            self.nothing()                                  # no words, so no empty button while a list is read
            self.setProperty('al.mode', self.mode)
            if self.mode == 'search':
                self.fill_results(want)
                self.focus(RESULTS, SEARCH)
            else:
                self.leave()
                if not self.items:
                    self.key = 'all'
                self.fill_categories()
                self.fill_list()
                if first:
                    self.focus(ADDONS, LIST_EMPTY)

        def focus(self, *ids):
            for ident in ids:
                try:
                    if ident in (ADDONS, RESULTS, CATS) and self.getControl(ident).size() == 0:
                        continue
                    self.setFocusId(ident)
                    return
                except Exception:
                    continue

        # --- input -------------------------------------------------------------------
        def ask(self):
            text = xbmcgui.Dialog().input(t('Search add-ons'), self.query)
            if not text.strip():
                return False
            self.query = text.strip()
            self.mode = 'search'
            return True

        def chosen_category(self):
            item = self.getControl(CATS).getSelectedItem()
            return item.getProperty('key') if item else self.key

        def onAction(self, action):
            if action.getId() not in (0, 107):            # 107: the mouse only moved
                self.touched = True
            if action.getId() in BACK_ACTIONS:
                self.go_back()
                return
            if self.mode == 'list' and self.getFocusId() == CATS:
                key = self.chosen_category()
                if key != self.key:          # moving through the categories changes the list at once (board screen 2)
                    self.key = key
                    for n in range(self.getControl(CATS).size()):
                        entry = self.getControl(CATS).getListItem(n)
                        entry.select(entry.getProperty('key') == key)
                    self.fill_list()

        def go_back(self):
            if self.mode == 'search' and self.started == 'list':
                self.mode = 'list'
                self.show_mode()
                self.setFocusId(SEARCH)
                return
            self.leave()
            self.close()

        def onClick(self, control):
            if control == BACK:
                self.go_back()
            elif control in (SEARCH, RESULTS_EMPTY):
                if self.ask():
                    self.show_mode()
            elif control == LIST_EMPTY:
                xbmc.executebuiltin('ActivateWindow(addonbrowser,addons://repos/,return)')
            elif control == CATS:
                self.focus(ADDONS)
            elif control in (ADDONS, RESULTS):
                item = self.getControl(control).getSelectedItem()
                if item:
                    self.open(item.getProperty('folder'), item.getProperty('addonid'), control)

        def open(self, folder, addonid, control):
            position = self.getControl(control).getSelectedPosition()
            if folder:
                visit(xbmc, xbmcgui.Window(10000), folder, addonid)
            self.reload()                    # it may have been turned off, updated or removed
            self.catalog = None              # or installed from the repository list
            self.show_mode(want=addonid)
            if control == RESULTS:
                threading.Thread(target=await_install, args=(xbmc, self.getControl(control), addonid, self.gone), name='kodi-windows-addon-install-watch', daemon=True).start()
            target = self.getControl(control)
            if target.size() and position < target.size() or control == ADDONS and target.size():
                target.selectItem(min(position, target.size() - 1))
                self.setFocusId(control)
            elif control == ADDONS:
                self.focus(LIST_EMPTY)               # the last one was removed

    query = ''
    if mode == 'search':
        # beta 1: the keyboard opened over My add-ons. From the Add-ons home it is asked here, before this page opens, so it shows over the page it was
        # called from, and Close leaves you there
        query = (xbmcgui.Dialog().input(t('Search add-ons'), '') or '').strip()
        if not query:
            return
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    page = Page('IOSAddonsList.xml', path, 'Default', '1080i')
    page.mode = mode
    page.query = query
    try:
        page.doModal()
    finally:
        page.leave()                     # however it closed, the search under way stops
        page.gone.set()
    del page

"""My add-ons, by category, and add-on search (IOSAddonsList.xml, drawn by migration/windows/ui/addonslist.py), Version 1.2 Set 1 board 2. Compatible with Kodi's
embedded Python 3.8.

Opened from the Add-ons home: My add-ons (RunScript(service.kodi.windows.bootstrap,addons_list)) and Search (...,addons_list,search). Every add-on shows its own icon
(Kodi's thumbnail for it). Moving up and down the categories changes the list at once; pressing an add-on opens its page (addon_detail.py, board 3) and the list is read
again when that page closes. The add-on page is Kodi's own add-on dialog (redrawn by addondetail.py), which Kodi opens only from its own add-on
lists, so a press opens Kodi's add-on list at the folder that holds the add-on, goes to its row and presses it (store_top.go_to); if the row is not found the list stays open at the top. Typing uses Kodi's keyboard until the Set 2 text entry exists. Reads only through Kodi's APIs (addons_data.py).
"""
import addons_data as data
import store_top

BACK, SEARCH, CATS, ADDONS, RESULTS = 9001, 9002, 9100, 9200, 9300
CARD_LIST, CARD_RESULTS = 9201, 9301
LIST_EMPTY, RESULTS_EMPTY = 9210, 9310   # board 8 screen 5: Install from repository / Search again
ROW_H, ROWS_SHOWN = 126, 6          # addonslist.py: rows of 126, six fit above the bottom of the 1080 page
BACK_ACTIONS = (9, 10, 92)


def line(addon, with_category):
    version = 'Version %s' % addon['version'] if addon['version'] else ''
    if with_category:
        return ' \u00b7 '.join(x for x in (data.NAMES.get(addon['category'], ''), version) if x)
    return version


def rows(items, with_category):
    """What each list row shows: (label, properties, icon)."""
    return [(a['name'], {'line': line(a, with_category), 'state': 'new' if a.get('installed') is False else 'on' if a['enabled'] else 'off', 'update': 'true' if a['update'] else '', 'addonid': a['id'],
                         'folder': a.get('folder', '')}, a['icon'])
            for a in items]


def results_line(n):
    return '%d RESULT%s' % (n, '' if n == 1 else 'S')


def card_height(n):
    return max(1, min(n, ROWS_SHOWN)) * ROW_H


def visit(xbmc, home, folder, addonid):
    """Open Kodi's add-on list at folder, on the add-on's row with its page open when Kodi allows it, and wait until the list is left."""
    monitor = xbmc.Monitor()
    home.setProperty(store_top.HOLD, 'wait|' + folder)      # the store_top watcher must not put this folder on its first row meanwhile
    try:
        xbmc.executebuiltin('ActivateWindow(addonbrowser,%s,return)' % folder, True)
        xbmc.sleep(300)
        try:
            found = store_top.go_to(xbmc, monitor, folder, addonid, lambda: home.setProperty(store_top.HOLD, 'placed|' + folder))
        except Exception as error:
            found = ''
            xbmc.log('[kodi-windows] My add-ons: going to the add-on failed: ' + type(error).__name__, xbmc.LOGWARNING)
        xbmc.log('[kodi-windows] My add-ons: %s in %s: %s' % (addonid, folder, {'page': 'its page opened', 'row': 'on its row, no page'}.get(found, 'row not found')), xbmc.LOGINFO)
        if not found:
            home.clearProperty(store_top.HOLD)              # the folder opens at the top, as when walked into
        while xbmc.getCondVisibility(store_top.BROWSER) and not monitor.abortRequested():
            xbmc.sleep(250)
    finally:
        home.clearProperty(store_top.HOLD)


def show(mode='list'):
    import xbmc, xbmcgui, xbmcaddon

    class Page(xbmcgui.WindowXML):
        items, key, query, catalog = [], 'all', '', None   # catalog: what the repositories offer, read once on the first search
        started = mode                     # search opened straight from the Add-ons home closes on Back; from My add-ons it goes back to the list
        ready = False

        def onInit(self):
            if not self.ready:
                self.ready = True
                self.reload()
                if self.mode == 'search' and not self.query and not self.ask():
                    self.close()
                    return
                self.show_mode(first=True)

        # --- data -------------------------------------------------------------------
        def reload(self):
            try:
                self.items = data.addons(xbmc, data.system_from_kodi())
            except Exception as error:
                xbmc.log('[kodi-windows] My add-ons: reading add-ons failed: %r' % (error,), xbmc.LOGWARNING)
                self.items = []

        def fill(self, control_id, entries, card_id):
            control = self.getControl(control_id)
            control.reset()
            out = []
            for label, props, icon in entries:
                item = xbmcgui.ListItem(label, offscreen=True)
                item.setArt({'icon': icon, 'thumb': icon})
                for key, value in props.items():
                    item.setProperty(key, value)
                out.append(item)
            control.addItems(out)
            self.getControl(card_id).setHeight(card_height(len(out)))

        def fill_categories(self):
            counts = data.counts(self.items)
            control = self.getControl(CATS)
            control.reset()
            for key, name in data.CATEGORIES:
                item = xbmcgui.ListItem(name, str(counts.get(key, 0)), offscreen=True)
                item.setProperty('key', key)
                item.select(key == self.key)
                control.addItem(item)
            control.selectItem([k for k, _ in data.CATEGORIES].index(self.key))

        def fill_list(self):
            self.fill(ADDONS, rows(data.in_category(self.items, self.key), False), CARD_LIST)
            name = data.NAMES.get(self.key, '')
            self.setProperty('al.empty', 'No add-ons yet' if self.key == 'all' else 'No %s add-ons yet' % name.lower())   # board 8 screen 5
            self.setProperty('al.empty.line', 'Install one from a repository.')
            self.setProperty('al.empty.button', 'Install from repository')

        def offered(self):
            """Add-ons in the repositories on this PC that are not installed: a search finds them too (board 1 "Find an add-on by name")."""
            if self.catalog is None:
                try:
                    self.catalog = data.available(xbmc, [a['id'] for a in self.items])
                except Exception as error:
                    xbmc.log('[kodi-windows] Add-on search: reading the repositories failed: %r' % (error,), xbmc.LOGWARNING)
                    self.catalog = []
            return self.catalog

        def fill_results(self):
            found = data.search(self.items, self.query) + data.search(self.offered(), self.query)
            self.fill(RESULTS, rows(found, True), CARD_RESULTS)
            self.setProperty('al.results', results_line(len(found)))
            self.setProperty('al.query', self.query)
            self.setProperty('al.empty', 'Nothing found for \u201c%s\u201d' % self.query)
            self.setProperty('al.empty.line', 'Check the spelling or try a shorter word.')
            self.setProperty('al.empty.button', 'Search again')

        def show_mode(self, first=False):
            self.setProperty('al.mode', self.mode)
            if self.mode == 'search':
                self.fill_results()
                self.focus(RESULTS, RESULTS_EMPTY, SEARCH)
            else:
                self.fill_categories()
                self.fill_list()
                if first:
                    self.focus(ADDONS, CATS)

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
            text = xbmcgui.Dialog().input('Search add-ons', self.query)
            if not text.strip():
                return False
            self.query = text.strip()
            self.mode = 'search'
            return True

        def chosen_category(self):
            item = self.getControl(CATS).getSelectedItem()
            return item.getProperty('key') if item else self.key

        def onAction(self, action):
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
            self.show_mode()
            target = self.getControl(control)
            if target.size():
                target.selectItem(min(position, target.size() - 1))
                self.setFocusId(control)

    query = ''
    if mode == 'search':
        # beta 1: the keyboard opened over My add-ons. From the Add-ons home it is asked here, before this page opens, so it shows over the page it was
        # called from, and Close leaves you there
        query = (xbmcgui.Dialog().input('Search add-ons', '') or '').strip()
        if not query:
            return
    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    page = Page('IOSAddonsList.xml', path, 'Default', '1080i')
    page.mode = mode
    page.query = query
    page.doModal()
    del page

"""Settings > Reimagined settings > Pre-integrated add-ons (IOSAddonsKept.xml, migration/windows/ui/preintegrated.py; board addon-windows-06). Python 3.8.

The add-ons of addons_data.INTEGRATED with their pictures and versions. A press opens Kodi's own page of the add-on (redrawn by addondetail.py), which Kodi opens only from its
own list: that list stays black meanwhile (OPEN on the Home window, drawn by addonstore.py) and is left the moment the page closes, so Back comes straight here.
"""
import addons_data as data
import store_top

BACK, LIST = 9001, 9200
FOLDER = 'addons://user/all/'
OPEN = 'kw.kept.open'
UPDATES, UPDATES_VIEW = 'addons://outdated/', 51
DETAIL = 'Window.IsActive(addoninformation)'


def visit(xbmc, home, monitor, ident, in_store=False):
    """The add-on's page, until it is closed and Kodi's list behind it is gone too. in_store: we came from Available updates, in the same window of Kodi's: Kodi would drop our
    page from its way back, so the list changes in that window instead and goes back to the updates. True when our page is to be shown (again)."""
    home.setProperty(OPEN, 'true')
    home.setProperty(store_top.HOLD, 'wait|' + FOLDER)
    try:
        xbmc.executebuiltin(('Container.Update(%s)' if in_store else 'ActivateWindow(addonbrowser,%s,return)') % FOLDER, True)
        opened = store_top.go_to(xbmc, monitor, FOLDER, ident)
        xbmc.log('[kodi-windows] Pre-integrated add-ons: %s: %s' % (ident, opened or 'row not found'), xbmc.LOGINFO)
        idle = 0
        while not monitor.waitForAbort(.1):
            if xbmc.getCondVisibility(DETAIL + ' | System.HasActiveModalDialog'):
                idle = 0
                continue
            idle += 1
            if idle < 3:                                    # between two windows nothing is open for a moment
                continue
            if xbmc.getCondVisibility(store_top.BROWSER):
                if in_store:
                    xbmc.executebuiltin('Container.Update(%s,replace)' % UPDATES)
                    xbmc.executebuiltin('Container.SetViewMode(%d)' % UPDATES_VIEW)
                    return True
                xbmc.executebuiltin('Action(Back,addonbrowser)')
                monitor.waitForAbort(.5)
            if not xbmc.getCondVisibility(store_top.BROWSER):
                break                                       # back on our page, or Open started the add-on
        return not in_store
    finally:
        home.clearProperty(store_top.HOLD)
        if not in_store:
            home.clearProperty(OPEN)


def show():
    import xbmc, xbmcgui, xbmcaddon
    import addons_list
    home, monitor = xbmcgui.Window(10000), xbmc.Monitor()
    in_store = xbmc.getCondVisibility(store_top.BROWSER)

    class Page(xbmcgui.WindowXML):
        spot, chosen = 0, ''

        def onInit(self):
            self.fill()
            home.clearProperty(OPEN)

        def fill(self):
            rows = []
            for addon in data.integrated(xbmc):
                item = xbmcgui.ListItem(addon['name'], offscreen=True)
                item.setArt({'icon': addons_list.shown_picture(addon['icon'])})
                item.setProperty('line', 'Version ' + addon['version'])
                item.setProperty('addonid', addon['id'])
                rows.append(item)
            control = self.getControl(LIST)
            control.reset()
            control.addItems(rows)
            if rows:
                control.selectItem(min(self.spot, len(rows) - 1))
            self.setFocusId(LIST if rows else BACK)

        def onClick(self, control):
            if control == BACK:
                self.close()
            elif control == LIST:
                self.spot = self.getControl(LIST).getSelectedPosition()
                ident = self.getControl(LIST).getListItem(self.spot).getProperty('addonid')
                if in_store:
                    self.chosen = ident
                    home.setProperty(OPEN, 'true')          # the window under this one stays black
                    self.close()
                else:
                    visit(xbmc, home, monitor, ident)
                    self.fill()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()

    spot, again = 0, True
    try:
        while again and not monitor.abortRequested():
            page = Page('IOSAddonsKept.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
            page.spot = spot
            page.doModal()
            spot, chosen = page.spot, page.chosen
            del page
            again = bool(chosen) and visit(xbmc, home, monitor, chosen, True)
    finally:
        home.clearProperty(OPEN)

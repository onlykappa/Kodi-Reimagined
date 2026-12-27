"""The Add-ons home (IOSAddonsHome.xml, drawn by migration/windows/ui/addonshome.py), Version 1.2 Set 1 board 1. Compatible with Kodi's embedded Python 3.8.

Opened from Settings > Add-ons. It only reads: every count comes from Kodi's own add-on folders and JSON-RPC (Files.GetDirectory on addons://, Addons.GetAddons),
never from Kodi's add-on database. The rows themselves (in the window XML) open Kodi's add-on browser at the right folder or the shared zip / search scripts;
Back (9001) and the remote's back key close the page. The counts are read again each time the page comes back into view, so an update or install shows.
"""
from shared import t
BACK = 9001


def plural(n, one, many):
    return '%d %s' % (n, one if n == 1 else many)


def lines(installed, updates, running, repos):
    """The window properties for these counts (board 1 screens 1 and 2: a plain line when nothing waits, and no blue number).
    Only what the person installed counts (Sir, 2026-12-23); that can still be a part one of their add-ons needs."""
    return {
        'ah.installed': t('%d installed') % installed,
        'ah.updates': str(updates) if updates else '',
        'ah.updates.line': t('Add-ons and the parts they need') if updates else t('Everything is up to date'),
        'ah.running': (t('%d working in the background') % running) if running else t('Only the app\'s own parts'),       # Kodi's Running list shows those too (Sir's copy, 2026-12-23: it said nothing runs, then listed eight)
        'ah.repos': t('Browse add-ons \u00b7 ') + t('%d repository' if repos == 1 else '%d repositories') % repos,
    }


def counts(kodi, system=(), updates=0):
    """(installed, updates, running, repositories). Installed is the same list as My add-ons' All, so the two numbers always agree."""
    import addons_data as data
    items = data.addons(kodi, system)
    return (len(items), updates, len(data.running(items)), len(data.repositories(kodi)))


def show():
    import xbmc, xbmcgui, xbmcaddon

    class Page(xbmcgui.WindowXML):
        spot = 0                    # the row a page was opened from: Back lands there, not on the first one (Sir's copy, 2026-12-23)

        def onInit(self):
            self.fill()
            if self.spot:
                self.setFocusId(self.spot)

        def fill(self):
            try:
                import addons_data
                try:
                    waiting = int(xbmcgui.Window(10000).getProperty('kw.up.count') or 0)     # the person's own only (addon_updates.py)
                except ValueError:
                    waiting = 0
                values = lines(*counts(xbmc, addons_data.shipped(), waiting))
            except Exception as error:   # a count that fails leaves its line empty, never the page
                xbmc.log('[kodi-windows] add-ons home: counts failed: %r' % (error,), xbmc.LOGWARNING)
                return
            for key, value in values.items():
                self.setProperty(key, value)

        def onClick(self, control):
            self.spot = control
            if control == BACK:
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):   # back / previous menu
                self.close()

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    page = Page('IOSAddonsHome.xml', path, 'Default', '1080i')
    page.doModal()
    del page

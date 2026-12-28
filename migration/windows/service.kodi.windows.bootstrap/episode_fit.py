"""Size the desktop episode block to its loaded rows, without blocking loading."""

ROW_HEIGHT = 232
ROWS_AT = 9562   # the rows under the episodes (ui/show.py ROWS_GROUP): a layer over the list, placed just under its last episode
LIST_TOP = 762   # ui/show.py LIST_TOP
WRAP = 9560      # the group round list 60 (ui/show.py): the page's grouplist spaces its children by this group's height, so it is sized with the list
FITTED = 'KodiWinFitted'   # the folder path of the list last sized (window videos): the page bar waits for it (ui/show.py PAGE_BAR_SETTLED), so it never changes length in sight


def fit_once(xbmc, window, previous, log):
    """Resize the settled episode block on both a show and a season page."""
    if not xbmc.getCondVisibility('Window.IsActive(videos) + [Container.Content(seasons) | Container.Content(episodes)]'):
        return None
    ident = 60 if xbmc.getCondVisibility('Container.Content(seasons)') else 52
    if not xbmc.getCondVisibility('Control.IsVisible(%d) + !Container(%d).IsUpdating' % (ident, ident)):
        return previous
    try:
        count = int(xbmc.getInfoLabel('Container(%d).NumItems' % ident) or 0)
    except ValueError:
        return previous
    if count <= 0:
        return previous  # A short empty viewport must not interfere with its provider's first load.
    path = xbmc.getInfoLabel('Container(%d).FolderPath' % ident)
    key = (ident, path, count)
    if key == previous:   # the mark set with this fit is still on the window: any other list fitted since would have changed `previous`
        return previous
    # Keep the Window proxy alive until after the control call. Dropping a
    # temporary Window immediately after getControl invalidates its wrappers.
    owner = window()
    height = count * ROW_HEIGHT   # every row laid out: the list never scrolls by itself, the whole page does (page_scroll)
    # Only what stacks the page is sized: list 60's group, or list 52 itself. Kodi counts a list's rows per page when it first lays it out and not again after setHeight
    # (seen 2026-12-26: a list grown from 928 to 7 rows still scrolled inside itself after its 4th), so both lists are laid out too tall to scroll (ui/show.py).
    owner.getControl(WRAP if ident == 60 else ident).setHeight(height)
    owner.getControl(ROWS_AT).setPosition(0, LIST_TOP + height)
    owner.setProperty(FITTED, path)
    log('Kodi Windows episode fit: %d rows, %d px' % (count, height))
    return key


def run(xbmc, monitor, log):
    import xbmcgui
    previous = None
    while not monitor.waitForAbort(0.5):
        try:
            previous = fit_once(xbmc, lambda: xbmcgui.Window(10025), previous, log)
        except Exception as error:
            log('Kodi Windows episode fit: %s' % type(error).__name__)
            monitor.waitForAbort(2)

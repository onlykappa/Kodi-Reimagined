"""Long lists on a TV: no "Next page" tile (owner, 2026-12-24). A full page of posters asks for more titles by itself when the selection comes near its end, and keeps
its place. TMDb Helper says so on the list it made (migration/tv/ui/apply.py: titles): TV.Key names the list, TV.Length its pages now, TV.More that there are more."""
import json

NEAR = 21            # this many titles from the end: three rows of posters, so the next ones are there before a person is
STEP = 3             # pages of 20 titles added each time
LONGEST = 25         # 500 titles is where the source itself stops


def wanted(more, current, total, length):
    """How many pages the list should have now, or 0 to leave it alone."""
    if more != '1' or not current.isdigit() or not total.isdigit() or not length.isdigit():
        return 0
    if int(total) - int(current) > NEAR or int(length) >= LONGEST:
        return 0
    return min(int(length) + STEP, LONGEST)


def run(xbmc, xbmcgui, monitor, log):
    home, asked, ready = xbmcgui.Window(10000), None, set()
    info = xbmc.getInfoLabel
    while not monitor.waitForAbort(.4):
        if not xbmc.getCondVisibility('Window.IsActive(videos) + !Container.IsUpdating + !System.HasActiveModalDialog'):
            continue
        key, length = info('Container.Property(TV.Key)'), info('Container.Property(TV.Length)')
        pages = wanted(info('Container.Property(TV.More)'), info('Container.CurrentItem'), info('Container.NumItems'), length)
        path = info('Container.FolderPath')
        if key and length.isdigit() and info('Container.Property(TV.More)') == '1' and int(length) < LONGEST:
            ahead = min(int(length) + STEP, LONGEST)
            if (key, ahead) not in ready:      # fetched while the person looks at the first rows: the page itself then only stops for a moment
                ready.add((key, ahead))
                xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': path + ('&' if '?' in path else '?') + 'length=%d' % ahead}}))
                continue
        if not key or not pages or asked == (key, pages):      # a list that could not grow is not asked for again and again
            continue
        asked = (key, pages)
        home.setProperty('TV.Pages.' + key, str(pages))
        xbmc.executebuiltin('Container.Refresh')
        log('Kodi TV: list grows to %d pages' % pages)

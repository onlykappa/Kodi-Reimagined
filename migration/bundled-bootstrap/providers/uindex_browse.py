"""On-demand UIndex metadata browser, using the current Kodi selection dialogs."""
import re
import threading
import time

from provider_candidate_uindex import Featured, UIndex, unique
from reimagined_words import t


def read(path, get):
    adapter = UIndex()
    if path == 'combined':
        return adapter.collect(get, {}), 0
    if path.startswith('/featured.php'):
        text = get(adapter.host + path)
        parser = Featured()
        parser.feed(text)
        pages = [int(n) for n in re.findall(r'featured\.php\?p=(\d+)', text)]
        # Catalog films are never presented as hash-bearing torrent results.
        rows = list({r['path']: r for r in parser.rows}.values())
        return rows, max(pages or [1])
    public_top = bool(re.fullmatch(r'/top\.php\?c=[127](?:&t=(?:1y|all))?', path))
    if path not in adapter.paths and not public_top and not path.startswith('/search.php?'):
        raise ValueError('Unknown UIndex list')
    return unique(adapter.parse(get(adapter.host + path), {})), 0


def load(path):
    import xbmc
    import xbmcgui
    import torrent_gate
    import provider_addresses
    import provider_check
    if not torrent_gate.ask():
        return None
    stop = threading.Event()
    done = threading.Event()
    result = {}
    progress = xbmcgui.DialogProgress()
    progress.create('UIndex', 'Reading list…')

    def work():
        try:
            def transport(url, timeout):
                return provider_addresses.public_fetch(url, timeout, follow_redirects=False)[1]
            with torrent_gate.search(transport) as gate:
                budget = provider_check.Budget(gate.guard(transport), time.monotonic,
                                              stop.is_set, {'requests': 0}, site='uindex')
                result['value'] = read(path, budget.get)
        except Exception as error:
            result['error'] = error
        finally:
            done.set()

    threading.Thread(target=work, daemon=True).start()
    monitor = xbmc.Monitor()
    while not done.wait(.05):
        if progress.iscanceled() or monitor.abortRequested():
            stop.set()
            progress.close()
            return None
    progress.close()
    if 'error' in result:
        error = result['error']
        if getattr(error, 'code', 0) == 403:
            xbmcgui.Dialog().ok('UIndex', t('UIndex refused this request. Its public lists may still work.'))
        else:
            xbmcgui.Dialog().ok('UIndex', t('This list could not be read. Try again later.'))
        return None
    return result['value']


def size_text(size):
    """The reader keeps a size in bytes; the page printed that number with "GB" after it (seen in build 17: "2566242959.36 GB")."""
    if not size:
        return 'not named'
    return '%.1f GB' % (size / 1024 ** 3) if size >= 1024 ** 3 else '%d MB' % round(size / 1024 ** 2)


def show_rows(title, rows):
    import xbmcgui
    dialog = xbmcgui.Dialog()
    if not rows:
        dialog.ok(title, t('No results in this list.'))
        return
    while True:
        choice = dialog.select(title, [r['name'] for r in rows])
        if choice < 0:
            return
        row = rows[choice]
        dialog.textviewer(row['name'], 'Seeders: %s\nSize: %s\nTorrent hash: %s' %
                          (row.get('seeders', 0), size_text(row.get('size', 0)), row['torrent_hash']))


def run():
    """Return True only for the existing provider settings page."""
    import xbmcgui
    dialog = xbmcgui.Dialog()
    labels = ['All lists', 'Trending', 'Top 100 · 7 days', 'Top 100 · 1 year',
              'Top 100 · All time', 'Featured movies', 'Provider settings',
              'Movies · Top 100', 'TV · Top 100', 'Anime · Top 100']
    paths = ['combined', '/', '/top.php', '/top.php?t=1y', '/top.php?t=all']
    while True:
        choice = dialog.select('UIndex', labels)
        if choice < 0:
            return False
        if choice == 6:
            return True
        if choice >= 7:
            category = ('1', '2', '7')[choice - 7]
            period = dialog.select(labels[choice], ['7 days', '1 year', 'All time'])
            if period < 0:
                continue
            suffix = ('', '&t=1y', '&t=all')[period]
            value = load('/top.php?c=' + category + suffix)
            if value:
                show_rows(labels[choice], value[0])
            continue
        if choice != 5:
            value = load(paths[choice])
            if value:
                show_rows(labels[choice], value[0])
            continue
        page = 1
        while True:
            value = load('/featured.php' + ('?p=%d' % page if page > 1 else ''))
            if value is None:
                break
            films, last = value
            options = [r['name'] for r in films]
            actions = []
            if page > 1:
                actions.append(('Previous page', page - 1))
            if page < last:
                actions.append(('Next page', page + 1))
            pick = dialog.select('Featured movies · Page %d' % page,
                                 options + [a[0] for a in actions])
            if pick < 0:
                break
            if pick >= len(films):
                page = actions[pick - len(films)][1]
                continue
            releases = load(films[pick]['path'])
            if releases:
                show_rows(films[pick]['name'], releases[0])

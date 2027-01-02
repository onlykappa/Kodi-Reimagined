"""Search results in sections (owner-approved board 12, docs/design/fuse-windows-mockups.html): MOVIES, then TV SHOWS,
each under a header row, for the Search page's All filter. TMDb Helper still does the searching: its movie and TV
searches run side by side (Files.GetDirectory), and this list hands their items back grouped. A Kodi list cannot
draw a heading between items, so each heading is an item of its own (property header) that the page draws as a
small grey caption (portrait.search_window)."""
try:from ios_words import t as _w
except ImportError:_w=lambda english:english   # loaded by itself (a test): English
import json
import re
import threading
from urllib.parse import quote

TMDB = 'plugin://plugin.video.themoviedb.helper/?info=search&tmdb_type=%s&query=%s'
SECTIONS = (('movie', 'MOVIES'), ('tv', 'TV SHOWS'))
PER_SECTION = 6   # All shows the best few of each, so TV SHOWS is not pushed off the screen; the filters list them all
PROPERTIES = ['title', 'year', 'art', 'plot', 'genre', 'rating', 'mpaa']   # Files.GetDirectory's own field names only


def grouped(results):
    """[(kind, title, [files])] -> [('header', title) | ('item', kind, file)]; a section without results is left out."""
    out = []
    for kind, title, files in results:
        if not files:
            continue
        out.append(('header', title))
        out.extend(('item', kind, f) for f in files[:PER_SECTION])
    return out


API = 'https://api.themoviedb.org/3/search/%s?api_key=%s&include_adult=false&language=en-US&page=1&query=%s'
IMAGE = 'https://image.tmdb.org/t/p/'
HELPER_PATH = {'movie': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=%s',
               'tv': 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=%s'}


def direct(kind, query, key, urlopen, timeout=4):
    """TMDb's own search, one web request (about 0.3 s), shaped like a TMDb Helper search item so the page and its click work the same. Starting TMDb Helper's plugin for
    the same answer took 6 to 12 s on the PC (tester, package #78). [] on any failure or no key: the caller then asks TMDb Helper as before."""
    if not key:
        return []
    try:
        with urlopen(API % (kind, key, quote(query)), timeout=timeout) as response:
            rows = json.loads(response.read().decode('utf-8')).get('results') or []
    except Exception:
        return []
    out = []
    for r in rows[:PER_SECTION * 2]:
        title = r.get('title') or r.get('name') or ''
        if not r.get('id') or not title:
            continue
        date = r.get('release_date') or r.get('first_air_date') or ''
        art = {}
        if r.get('poster_path'):
            art.update(poster=IMAGE + 'w500' + r['poster_path'], thumb=IMAGE + 'w500' + r['poster_path'], icon=IMAGE + 'w500' + r['poster_path'])
        if r.get('backdrop_path'):
            art.update(fanart=IMAGE + 'w780' + r['backdrop_path'], landscape=IMAGE + 'w780' + r['backdrop_path'])
        out.append({'label': title, 'title': title, 'year': int(date[:4]) if date[:4].isdigit() else 0, 'plot': r.get('overview') or '', 'art': art,
                    'file': HELPER_PATH[kind] % r['id'], 'filetype': 'file' if kind == 'movie' else 'directory'})
    return out


def _key():
    try:
        import xbmcvfs
        from ios_library import boot_path
        boot_path(xbmcvfs)
        import source_match
        return source_match.tmdb_key()
    except Exception:
        return ''


CACHE_SECONDS = 15 * 60      # Windows only: a query searched in the last 15 minutes is answered from the saved result (build 152: a search takes about 2 s after the last key)
CACHE_KEEP = 24


def _cache_file():
    try:
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/search-cache.json')
    except Exception:
        return ''


def cached(query, path, now, read=None):
    """[(kind, title, files)] saved for this query lately, or None."""
    try:
        data = json.loads((read or (lambda p: open(p, encoding='utf-8').read()))(path))
        entry = data.get(query.lower())
        if entry and now - float(entry.get('at') or 0) < CACHE_SECONDS and any(files for _, _, files in entry.get('found') or []):
            return [(k, t, f) for k, t, f in entry['found']]
    except Exception:
        pass
    return None


def remember(query, found, path, now, read=None, write=None):
    """Keeps the newest CACHE_KEEP queries; a result with nothing in it is not kept. Never raises."""
    try:
        if not any(files for _, _, files in found):
            return
        try:
            data = json.loads((read or (lambda p: open(p, encoding='utf-8').read()))(path))
        except Exception:
            data = {}
        data[query.lower()] = {'at': now, 'found': [[k, t, f] for k, t, f in found]}
        for old in sorted(data, key=lambda q: data[q].get('at', 0))[:-CACHE_KEEP]:
            del data[old]
        (write or (lambda p, text: open(p, 'w', encoding='utf-8').write(text)))(path, json.dumps(data))
    except Exception:
        pass


def fetch(rpc, query, urlopen=None, key=None):
    """Both TMDb Helper searches at once: [(kind, title, files)] in SECTIONS order."""
    found = {}
    if urlopen is None:
        import urllib.request

        def urlopen(url, timeout):
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KodiReimagined'}), timeout=timeout)
    key = _key() if key is None else key

    def one(kind):
        quick = direct(kind, query, key, urlopen)
        if quick:
            found[kind] = quick
            return
        request = {'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                   'params': {'directory': TMDB % (kind, quote(query)), 'media': 'video', 'properties': PROPERTIES}}
        try:
            found[kind] = (json.loads(rpc(json.dumps(request))).get('result') or {}).get('files') or []
        except (ValueError, TypeError, AttributeError):
            found[kind] = []
    threads = [threading.Thread(target=one, args=(kind,), daemon=True) for kind, _ in SECTIONS]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    # One Pace is not on TMDb as a show we can open: our own entry leads the TV SHOWS part when the query is about it (onepace_show.search_rows).
    try:
        import xbmcvfs
        from ios_library import boot_path
        boot_path(xbmcvfs)
        import onepace_show
        profile = xbmcvfs.translatePath('special://profile')
        mine = onepace_show.search_rows(query, profile)   # with the chosen poster (ISSUE-503)
        found['tv'] = mine + (found.get('tv') or [])
    except Exception:
        pass
    return [(kind, _w(title), found.get(kind) or []) for kind, title in SECTIONS]


WARM_PROPERTY = 'KodiIOS.WarmShows'
WARM_COUNT = 3


def tv_ids(found, count=WARM_COUNT):
    """TMDb ids (comma separated) of the first `count` TV results, in order. found: [(kind, title, [files])] as fetch() returns."""
    ids = []
    for kind, _title, files in found or []:
        if kind != 'tv':
            continue
        for f in files or []:
            match = re.search(r'tmdb_id=(\d+)', str(f.get('file') or ''))
            if match and match.group(1) not in ids:
                ids.append(match.group(1))
            if len(ids) >= count:
                return ','.join(ids)
    return ','.join(ids)


def directory(handle, query, kind=''):
    import xbmc
    import xbmcgui
    import xbmcplugin
    query = ' '.join(str(query or '').split())
    rows = []
    found = []
    if query:
        import os
        import time
        path = _cache_file() if os.name == 'nt' else ''
        began = time.time()
        found = (cached(query, path, time.time()) if path else None) or []
        kept = bool(found)
        if not found:
            found = fetch(xbmc.executeJSONRPC, query)
            if path:
                remember(query, found, path, time.time())
        if path:
            xbmc.log('Kodi iOS search: results in %.2f s (%s, %d letters)' % (time.time() - began, 'saved result' if kept else 'searched', len(query)), xbmc.LOGINFO)
            xbmcgui.Window(10000).setProperty(WARM_PROPERTY, tv_ids(found))   # the service warms these shows' pages while the person looks at the results
    if kind in ('movie', 'tv'):     # a Movies or TV chip: that kind only, without the section header, every result
        entries = [('item', k, f) for k, _, files in found if k == kind for f in files]
    else:
        entries = grouped(found)
    for entry in entries:
        if entry[0] == 'header':
            li = xbmcgui.ListItem(entry[1])
            li.setProperty('header', 'true')
            rows.append(('', li, False))
            continue
        _, kind, f = entry
        li = xbmcgui.ListItem(f.get('label') or f.get('title') or '')
        li.setArt(f.get('art') or {})
        tag = li.getVideoInfoTag()
        tag.setMediaType('movie' if kind == 'movie' else 'tvshow')
        tag.setTitle(f.get('title') or f.get('label') or '')
        if f.get('year'):
            tag.setYear(int(f['year']))
        if f.get('plot'):
            tag.setPlot(f['plot'])
        li.setProperty('tmdb_type', kind)
        rows.append((f.get('file') or '', li, f.get('filetype') == 'directory'))
    xbmcplugin.addDirectoryItems(handle, rows)
    xbmcplugin.setContent(handle, 'videos')
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)

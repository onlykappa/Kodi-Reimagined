"""The Favourite and Watched buttons on a movie's page: what state they show, and what a press does.

RunScript(service.kodi.ios.bootstrap,item_state,<sync|favourite|watched>,tmdb=...,title=...,year=...,path=...,thumb=...)

sync       sets Window(Home) KodiIOS.Info.Fav / KodiIOS.Info.Watched for the title the page shows (the page reads them: outline star or gold star, open eye or shut eye)
favourite  adds the title to Kodi's favourites, or takes it off again (Favourites.AddFavourite toggles), then syncs
watched    marks the title watched or not and keeps it in the watch history (watch_history.json in the add-on's data folder: the list the Library's Watch history page will show), then syncs
A title in Kodi's own library also gets Kodi's own watched mark. No title: nothing happens."""
import json
import os
import sys
import time

HISTORY = 'watch_history.json'
MOVIE_LABELS = (('title', 'ListItem.Title'), ('year', 'ListItem.Year'), ('tmdb', 'ListItem.UniqueID(tmdb)'), ('path', 'ListItem.FileNameAndPath'), ('thumb', 'ListItem.Art(poster)'))
# A show's page: the open show is the seasons row (list 50) or, on a season's own page, the episode list (52); the focused item is an episode or a season, not the show.
SHOW_LABELS = (('title', 'Container(50).ListItem.TVShowTitle'), ('year', 'Container(50).ListItem.Year'), ('tmdb', 'Container(50).ListItem.Property(tvshow.tmdb_id)'),
               ('path', 'Container.FolderPath'), ('thumb', 'Container(50).ListItem.Art(tvshow.poster)'))
SHOW_FALLBACK = {'title': 'Container(52).ListItem.TVShowTitle', 'year': 'Container(52).ListItem.Year', 'tmdb': 'Container(52).ListItem.Property(tvshow.tmdb_id)',
                 'thumb': 'Container(52).ListItem.Art(tvshow.poster)'}


def values(args):
    return dict(a.split('=', 1) for a in args if '=' in a)


def key(found):
    return ('tmdb:' + found['tmdb']) if found.get('tmdb') else ('%s|%s' % (found.get('title', '').lower(), found.get('year', '')))


def load(folder):
    try:
        with open(os.path.join(folder, HISTORY), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(folder, rows):
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, HISTORY + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(rows, handle, ensure_ascii=False)
    os.replace(tmp, os.path.join(folder, HISTORY))


def toggle_watched(rows, found, now=None):
    """(rows, watched now): the title is added at the top of the history, or taken out of it."""
    mine = key(found)
    if any(r.get('key') == mine for r in rows):
        return [r for r in rows if r.get('key') != mine], False
    row = {'key': mine, 'title': found.get('title', ''), 'year': found.get('year', ''), 'tmdb': found.get('tmdb', ''),
           'poster': found.get('thumb', ''), 'path': found.get('path', ''), 'time': int(now if now is not None else time.time())}
    return [row] + rows, True


def run(args, xbmc=None, xbmcgui=None, xbmcvfs=None):
    if xbmc is None:
        import xbmc, xbmcgui, xbmcvfs
    mode, found = (args[0] if args else ''), values(args[1:])
    # The page's own labels are the source: Kodi does not always fill $INFO values in a RunScript's arguments on this page, but the page's ListItem is readable here.
    show = found.get('page') == 'show'
    for name, label in (SHOW_LABELS if show else MOVIE_LABELS):
        if not found.get(name):
            found[name] = xbmc.getInfoLabel(label)
            if show and not found[name] and name in SHOW_FALLBACK:
                found[name] = xbmc.getInfoLabel(SHOW_FALLBACK[name])
    if mode not in ('sync', 'favourite', 'watched') or not (found.get('title') or found.get('tmdb')):
        return False
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    home = xbmcgui.Window(10000)
    rows = load(folder)
    def listed():
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Favourites.GetFavourites', 'params': {'properties': ['path']}})))
        return any(f.get('path') == found['path'] for f in (answer.get('result') or {}).get('favourites') or [])
    fav = listed() if found.get('path') else False
    if mode == 'favourite' and found.get('path'):
        # Kodi's list lags a moment behind the call that changes it, so the new state is worked out from the old one, not read straight back.
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Favourites.AddFavourite',
                'params': {'title': found.get('title', ''), 'type': 'media', 'path': found['path'], 'thumbnail': found.get('thumb', '')}})))
        if 'error' not in answer:
            fav = not fav
        xbmcgui.Dialog().notification('Favourites', found.get('title', '') if 'error' not in answer else 'Could not change favourites', xbmcgui.NOTIFICATION_INFO, 3000)
    if mode == 'watched':
        rows, now_watched = toggle_watched(rows, found)
        save(folder, rows)
        if not show and xbmc.getInfoLabel('ListItem.DBID'):
            seen = int(xbmc.getInfoLabel('ListItem.PlayCount') or 0) > 0
            if seen != (not now_watched):
                xbmc.executebuiltin('Action(ToggleWatched)')
    watched = any(r.get('key') == key(found) for r in rows) or (not show and int(xbmc.getInfoLabel('ListItem.PlayCount') or 0) > 0)
    home.setProperty('KodiIOS.Info.Fav', 'true' if fav else '')
    home.setProperty('KodiIOS.Info.Watched', 'true' if watched else '')
    return True


if __name__ == '__main__':
    run(sys.argv[1:])

"""The star on the show and movie pages: add the title to Kodi's favourites (Kodi toggles, so a second press removes it). Compatible with Kodi's embedded Python 3.8.

Run as `RunScript(service.kodi.windows.bootstrap,favourite,title=...,path=...,thumb=...)`. A show opens in the Videos window (the same place a click goes), so that is
what the favourite is; nothing else is written. No title or path means nothing happens.
"""
import json
import os, sys   # this script is also loaded straight from disk
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from shared import t


def parameters(args):
    """{'title', 'path', 'thumb'} from the key=value arguments after the command; None when there is nothing to add."""
    values = dict(a.split('=', 1) for a in args if '=' in a)
    title, path = values.get('title', '').strip(), values.get('path', '').strip()
    if not title or not path:
        return None
    if values.get('kind') == 'media':   # a movie: the favourite plays it
        return {'title': title, 'type': 'media', 'path': path, 'thumbnail': values.get('thumb', '')}
    return {'title': title, 'type': 'window', 'window': 'videos', 'windowparameter': path, 'thumbnail': values.get('thumb', '')}


def run(args, xbmc=None, xbmcgui=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
    found = parameters(args)
    if found is None:
        return False
    answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Favourites.AddFavourite', 'params': found})))
    ok = 'error' not in answer
    xbmcgui.Dialog().notification(t('Favourites'), found['title'] if ok else t('Could not change favourites'), xbmcgui.NOTIFICATION_INFO, 3000)
    return ok

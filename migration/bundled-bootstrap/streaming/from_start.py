"""Did the person choose "Play from beginning"? (Laptop tester 2026-12-30: a film found again after a dead link began at 0 and its saved place was written over.)

Our own player starts a title at its saved place, whatever way it was opened. Kodi asks "Resume from ... / Play from beginning" by itself when it has a place for the address in its own
database, and tells an add-on only `resume:true` or `resume:false`; the second also comes when nothing was asked. So: `resume:false` for an address Kodi has a place for is that choice.
The answer is noted for the title in a Home property: own_play and the remembered link start at 0 then, and the progress tracker lets the new place count at once."""
import time

NOTE = 'KodiIOS.FromStart'
FRESH = 900      # seconds: a quality card may stand open for a while
NEAR = 5         # seconds Kodi's place may differ from ours
STEP = 60        # seconds from the first address to the second
OWN = ('lost_step=', 'lost_id=', 'wait_for=')      # a start by the app itself (stream_recovery): nobody was asked


def _open(folder):
    """Kodi's video database, read only; None when there is none."""
    import glob
    import os
    import re
    import sqlite3
    import urllib.request
    files = [(int(m.group(1)), path) for path in glob.glob(os.path.join(folder, 'MyVideos*.db')) for m in [re.search(r'MyVideos(\d+)\.db$', path)] if m]
    return sqlite3.connect('file:%s?mode=ro' % urllib.request.pathname2url(max(files)[1]), uri=True, timeout=.3) if files else None


def place_of(address, folder):
    """Seconds Kodi has for an address, 0 when it has none. Read only; a locked or strange database counts as none."""
    base = _open(folder)
    if base is None:
        return 0
    try:
        row = base.execute('select b.timeInSeconds from bookmark b join files f on f.idFile=b.idFile where f.strFilename=? and b.type=1', (address,)).fetchone()
    finally:
        base.close()
    return float(row[0] or 0) if row else 0


def places(entry, folder):
    """[(address, seconds)]: every address of this title Kodi has a place for. The same film has several: our own link, TMDb Helper's, one with a year and one without."""
    import urllib.parse
    film = entry.get('kind') == 'movie'
    ident = str(entry.get('tmdb_id') or '')
    want = [str(entry.get(name) if entry.get(name) is not None else '') for name in ('season', 'episode')]
    base = _open(folder) if ident else None
    if base is None:
        return []
    try:
        rows = base.execute("select f.strFilename, b.timeInSeconds from bookmark b join files f on f.idFile=b.idFile where b.type=1 and (f.strFilename like 'plugin://plugin.video.kodi.ios.watch/%' "
                            "or f.strFilename like 'plugin://plugin.video.themoviedb.helper/%')").fetchall()
    finally:
        base.close()
    out = []
    for address, seconds in rows:
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(address).query))
        kind = query.get('type') or query.get('tmdb_type') or ''
        if (query.get('action') == 'own_play' or query.get('info') == 'play') and ident == (query.get('tmdb') or query.get('tmdb_id')) and film == (kind == 'movie') and (
                film or want == [query.get('season', ''), query.get('episode', '')]):
            out.append((address, float(seconds or 0)))
    return out


def follow(entry, folder, rpc, over=False):
    """Kodi's place for this title becomes ours: it keeps one per address, and a film that went on by itself after a dead link left an old one behind, so the question said one time and the
    film started at another (Laptop tester 2026-12-30: Kodi 3639 s, ours 2909; the call works there). `over`: watched to the end, no question any more. -> how many were changed."""
    here, total, done = 0 if over else round(float(entry.get('position') or 0)), round(float(entry.get('total') or 0)), 0
    if not over and (here <= 0 or total <= here):
        return 0
    for address, seconds in places(entry, folder):
        if abs(seconds - here) > NEAR:
            rpc('Files.SetFileDetails', {'file': address, 'media': 'video', 'resume': {'position': here, 'total': 0 if over else total}})
            done += 1
    return done


def follow_kodi(entry, over=False, log=None):
    """follow() inside Kodi."""
    import json
    import xbmc
    import xbmcvfs
    done = follow(entry, xbmcvfs.translatePath('special://database/'),
                  lambda method, params: xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})), over)
    if done and log:
        log("continue watching: Kodi's own place for this title set to %s" % ('none, it was watched to the end' if over else '%d s' % round(float(entry.get('position') or 0))))


def chosen(argv, folder):
    """True for a start the person asked for from the beginning."""
    if len(argv) < 4 or argv[3] != 'resume:false' or any(word in argv[2] for word in OWN):
        return False
    try:
        return place_of(argv[0] + argv[2], folder) > 0
    except Exception:
        return False


def look(home, argv, key, folder, first=True, now=time.time):
    """Called where a title's opening begins. `first`: this address is the one that was opened; False: it may be a second step (TMDb Helper hands over to own_play), then an answer already
    noted for this title stays."""
    try:
        if chosen(argv, folder):
            home.setProperty(NOTE, '%s@%d' % (key, now()))
        elif first or argv[3:4] == ['resume:true'] or not wanted(home, key, now, STEP):
            home.clearProperty(NOTE)
    except Exception:
        pass


def wanted(home, key, now=time.time, fresh=FRESH):
    try:
        noted, _, at = home.getProperty(NOTE).rpartition('@')
        return bool(key) and noted == key and 0 <= now() - float(at) < fresh
    except Exception:
        return False


def kodi_wants(key, clear=False):
    """wanted() inside Kodi; False anywhere else."""
    try:
        import xbmcgui
        home = xbmcgui.Window(10000)
        answer = wanted(home, key)
        if clear:
            home.clearProperty(NOTE)
        return answer is True
    except Exception:
        return False

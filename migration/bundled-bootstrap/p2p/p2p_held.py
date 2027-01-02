"""Windows: downloads from other people that were not finished when P2P was switched off. The engine ends then and reloads no torrent by itself (engine_net.LOCK), so what it was
doing is written down here: it stays in the download lists and goes on when P2P is on again and the gate has passed. What the person had paused stays paused. Streams are not
downloads and are left out. The list is on this PC only and never logged. Python 3.8."""
import json
import os
import threading
import time
from file_lock import replace as atomic_replace

NAME = 'p2p-held.json'      # {hash: {'name', 'size', 'progress', 'paused': by the person, 'added'}}
DONE = ('seeding', 'finished')
_LOCK = threading.Lock()


def folder():
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')


def load(where=None):
    try:
        with open(os.path.join(where or folder(), NAME), encoding='utf-8') as handle:
            data = json.load(handle)
        return {str(k).lower(): v for k, v in data.items() if isinstance(v, dict)}
    except Exception:
        return {}


def _write(data, where):
    path = os.path.join(where, NAME)
    try:
        if not data:
            if os.path.exists(path):
                os.remove(path)
            return True
        os.makedirs(where, exist_ok=True)
        part = '%s.%d.%d.part' % (path, os.getpid(), threading.get_ident())
        with open(part, 'w', encoding='utf-8') as handle:
            json.dump(data, handle)
        atomic_replace(part, path)
        return True
    except OSError:
        return False


def _raw(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def save(rows, where=None):
    """`rows`: the engine's /torrents/list, before anything is paused. An entry that is there already keeps what it says about the person's pause: the session may be paused by
    now. -> how many are held."""
    import p2p_streams
    import p2p_test
    where = where or folder()
    with _LOCK:
        data = load(where)
        streams = {h for h in p2p_streams.hashes(where) if not p2p_streams.theirs(where, h)}
        for row in rows or ():
            ident, status = str(row.get('id') or '').lower(), str(row.get('status') or '').lower()
            if len(ident) != 40 or ident in streams or ident == p2p_test.TEST_HASH or ident in data:
                continue
            progress = _raw(row.get('progress'))
            if status in DONE or (progress >= 100 and status not in ('stalled', 'queued', 'checking', 'finding')):
                continue
            data[ident] = {'name': str(row.get('name') or ''), 'size': _raw(row.get('size_bytes')), 'progress': 0.0 if progress >= 100 else progress,
                           'paused': row.get('status_code') == 8 or status == 'paused', 'added': _raw(row.get('added_time'))}
        _write(data, where)
        return len(data)


def save_now():
    """Ask the engine for its list and keep it. Called before P2P's traffic is stopped."""
    import notices
    import engine_want
    if engine_want.off():
        return 0
    try:
        rows = notices.torrent_list(ttl=0)
    except Exception:
        return 0
    return save(rows)


def rows(have=(), where=None):
    """The held ones as rows of the engine's list, all paused; `have`: the rows the engine itself shows, which are not repeated."""
    seen = {str(r.get('id') or '').lower() for r in have or ()}
    return [{'id': ident, 'name': e.get('name') or '', 'size_bytes': e.get('size') or 0, 'progress': e.get('progress') or 0, 'status': 'Paused', 'status_code': 8,
             'added_time': e.get('added') or 0} for ident, e in load(where).items() if ident not in seen]


def has(ident, where=None):
    return str(ident or '').lower() in load(where)


def pause(ident, where=None):
    """The person paused one that is waiting: it stays when P2P comes on."""
    where = where or folder()
    with _LOCK:
        data = load(where)
        entry = data.get(str(ident).lower())
        if entry is None:
            return False
        entry['paused'] = True
        return _write(data, where)


def forget(idents, where=None):
    where = where or folder()
    with _LOCK:
        data = load(where)
        for ident in idents:
            data.pop(str(ident).lower(), None)
        return _write(data, where)


def cancel(ident, where=None, folders=None, clock=time.time):
    """The person cancelled one while the engine is off: it leaves the list, and its files go with p2p_files' own rules (only this torrent's, none another one names, none
    written since). What cannot be removed now is noted for the next start."""
    import p2p_files
    where, ident, now = where or folder(), str(ident).lower(), clock()
    if not forget([ident], where):
        return False
    try:
        if folders is None:
            import peer_download
            folders = peer_download._folders()
        download, torrents = folders
        paths = p2p_files.files_of(torrents, ident, download)
        if paths:
            paths = paths + [os.path.join(download, '.%s.parts' % ident)]
            if p2p_files._take(paths, download, torrents, ident, now):
                p2p_files._forget_resume(torrents, ident)
            else:
                p2p_files.remember(where, ident, {'paths': paths, 'after': now})
    except Exception as error:
        __import__('quiet').note('p2p held cancel', error)
    return True


def go_on(engine=None, only=None, where=None, sleep=time.sleep, tries=16, wake=None, log=lambda text: None):
    """P2P is on again AND the gate has just passed: the caller's to see to. Those the person had not paused are given back to the engine; `only`: this one, whatever its
    pause. One leaves the list here once the engine shows it. -> how many it took back."""
    where = where or folder()
    data = load(where)
    todo = [only] if only in data else [] if only else [i for i, e in data.items() if not e.get('paused')]
    if not todo:
        return 0
    if engine is None:
        import elementum_download
        import peer_download
        engine = peer_download.Engine(elementum_download.ENGINE)
    if wake is None:
        import p2p_engine_rest
        wake = p2p_engine_rest.wake      # it looks at the VPN once more
    if not wake():
        return 0
    import direct_stream
    for ident in todo:
        engine.start(direct_stream.magnet_with_trackers(ident, {}))
    taken = set()
    for _ in range(tries):
        try:
            taken = {r.get('id') for r in engine.torrents()} & set(todo)
        except Exception:
            pass
        if len(taken) == len(todo):
            break
        sleep(0.5)
    forget(taken, where)
    log('p2p: %d of %d waiting download(s) go on' % (len(taken), len(todo)))
    return len(taken)

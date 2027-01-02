"""A history of the sources checks and searches have found, so Settings > Providers does not forget them (Sir, 2026-12-27).

One small file in the app's data folder (link-history.json), so an update keeps it like the sign-ins. It is written after results are in, on its own thread, and
nothing that searches, ranks or plays ever reads it: only the "sources known" number does. Every error is silent.

Stored per link: a digest (never the link, a key, a token, a magnet or the title searched for), when it was first and last seen, how often, and which providers gave it.
The same link from two providers is one link that lists both. Pure Python.

The file also keeps how many links were ever known (Sir, 2026-12-28: the total only goes up). It does not fall when a link breaks or is removed from the saved links,
when the oldest make room at LIMIT, or with an update; a file from before that number was kept starts at what it holds."""
import hashlib
import json
import os
import threading
import time
from urllib.parse import urlsplit
from file_lock import replace as atomic_replace

FILE = 'link-history.json'
LIMIT = 20000            # links kept; the longest unseen go first
STALE = 30               # seconds: a lock older than this was left by a process that died
WAIT = 2                 # seconds one writer waits for another, then this write is skipped: closing Kodi is never held up
FRESH = 0.1              # seconds: two saves this close can carry the same time (a clock tick is up to 16 ms) and the same size, so such a file is read again
_lock = threading.Lock()
_read_cache = {}


def folder_of(profile):
    """The app's data folder inside Kodi's userdata folder; '' when there is none."""
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap') if profile else ''


def path(folder=None):
    import free_http
    folder = free_http.data_folder(folder)
    return os.path.join(folder, FILE) if folder else ''


def identity(torrent_hash='', url='', name='', size=0):
    """A digest for one link. A hosted file: its name with its size, because a site may put a changing part in the address; without both, the address without its query."""
    if torrent_hash:
        said = 't:' + str(torrent_hash).strip().lower()
    elif name and size:
        said = 'f:%s|%s' % (str(name).strip().lower(), size)
    else:
        parts = urlsplit(str(url or '').split('|')[0])
        if not parts.netloc:
            return ''
        said = 'h:' + parts.netloc.lower() + parts.path
    return hashlib.sha256(said.encode('utf-8', 'replace')).hexdigest()[:24]


def links_of(items, provider=''):
    """[(provider, digest)] for candidate rows of any provider."""
    out = []
    for item in items or []:
        if isinstance(item, dict):
            key = identity(item.get('torrent_hash'), item.get('url'), item.get('name'), item.get('size'))
            names = [provider] if provider else item.get('sites') or [item.get('site') or item.get('provider')]
            out += [(str(name), key) for name in names if key and name]
    return out


def _read(folder):
    """(the links, how many were ever known); ({}, 0) when there is no file or it cannot be read."""
    try:
        with open(path(folder), encoding='utf-8') as handle:
            stored = json.load(handle)
        data = {k: v for k, v in stored['links'].items() if isinstance(v, list) and len(v) == 4 and isinstance(v[3], list)}
        ever = stored.get('total')
        return data, max(len(data), ever if type(ever) is int else 0)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}, 0


def load(folder=None):
    """{digest: [first seen, last seen, times seen, [providers]]}; {} when there is no file or it cannot be read."""
    return _read(folder)[0]


def total(folder=None, providers=None):
    """How many links were ever known; with `providers`, how many of the links kept now any of them gave. The file is read again only when it changed."""
    try:
        where = path(folder)
        asked = time.time()
        info = os.stat(where)
        stamp = (info.st_mtime_ns, info.st_size) if asked - info.st_mtime > FRESH else None
        held = _read_cache.get(where)
        if not held or stamp is None or held[0] != stamp:
            data, ever = _read(folder)
            held = _read_cache[where] = (stamp, [set(v[3]) for v in data.values()], ever)
        return held[2] if providers is None else sum(1 for names in held[1] if names & set(providers))
    except Exception:      # noqa: BLE001
        return 0


def _acquire(lock):
    until = time.time() + WAIT
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except OSError:
            try:
                if time.time() - os.path.getmtime(lock) > STALE:
                    os.remove(lock)
                    continue
            except OSError:
                pass
            if time.time() >= until:
                return False
            time.sleep(0.05)


def add(folder, links, now=None):
    """Put [(provider, digest)] into the history. Never raises."""
    try:
        where = path(folder)
        if not where or not links:
            return
        now = int(time.time() if now is None else now)
        seen = {}
        for provider, key in links:
            seen.setdefault(key, set()).add(provider)
        if not _lock.acquire(timeout=WAIT):
            return
        try:
            os.makedirs(os.path.dirname(where), exist_ok=True)
            if not _acquire(where + '.lock'):
                return
            try:
                data, ever = _read(folder)
                ever += sum(1 for key in seen if key not in data)
                for key, providers in seen.items():
                    first, _last, times, names = data.get(key) or [now, now, 0, []]
                    data[key] = [first, now, times + 1, sorted(set(names) | providers)]
                if len(data) > LIMIT:
                    data = dict(sorted(data.items(), key=lambda pair: pair[1][1], reverse=True)[:LIMIT])
                temp = '%s.%d.tmp' % (where, os.getpid())
                with open(temp, 'w', encoding='utf-8') as handle:
                    json.dump({'total': ever, 'links': data}, handle, separators=(',', ':'))
                for attempt in range(5):          # Windows refuses the swap while a page is reading the old file
                    try:
                        atomic_replace(temp, where)
                        break
                    except OSError:
                        time.sleep(0.05 * (attempt + 1))
                else:
                    os.remove(temp)
            finally:
                os.remove(where + '.lock')
        finally:
            _lock.release()
    except Exception:      # noqa: BLE001 - a history never gets in anyone's way
        pass


def note(folder, items, provider=''):
    """Remember these results without holding anyone up. -> the thread writing them, or None."""
    try:
        links = links_of(items, provider)
        if not links or not path(folder):
            return None
        thread = threading.Thread(target=add, args=(folder, links), name='link-history')
        thread.start()
        return thread
    except Exception:      # noqa: BLE001
        return None

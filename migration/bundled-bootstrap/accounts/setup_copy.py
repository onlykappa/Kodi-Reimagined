"""The setup copy: settings, sign-ins, library, favourites and link bank saved before an update, and put back when the new version does not start well.

Only Python's own library, no Kodi and none of our other files, so it also runs OUTSIDE Kodi (Windows: with the add-on's own Python 3.11, lib_airplay/python311, after Kodi has
closed). Nothing uses it yet. Phones: written for them, but NOT MEASURED: no phone profile has been looked at.

What goes in: everything in userdata, except what comes back by itself (SKIP), downloads and films, links and junctions, and one unknown file above LIMIT. So something new is never
forgotten. A copy is a folder `setup-<date>` in the store: `files/<root>/<path>` and `list.json` (size and SHA-256 of each, and what is missing and why). It gets that name only when
all of it is there and right.

Putting back replaces only what is in the copy; every other file on the disk is left alone. All files are first laid ready inside userdata and checked, then moved in one by one with
the old ones kept beside them. A stop at any moment is mended by recover(): before the last move everything goes back to the old state, after it the new state stands.

It holds sign-ins: log lines have counts, sizes and one-word reasons, never a name, a path or a value. An error's own text can hold a path, so only its kind is logged."""
import errno
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import sys
import time
from html import unescape
from pathlib import Path

FORM = 1
MB = 1024 * 1024
LIMIT = 50 * MB           # one file nobody listed that is larger than this stays out
RESERVE = 200 * MB        # room left over after saving or laying ready
BUSY_SECONDS = 3.0        # Windows: a file somebody is just reading is waited for
LIST, FILES = 'list.json', 'files'
WORK = '.setup-putback'   # inside userdata: the same disk and the same rights
JOURNAL = 'journal.json'
NEW = '.new-'
NAME = re.compile(r'setup-\d{8}-\d{6}(-\d+)?$')
ENGINE = 'addon_data/plugin.video.elementum/'
BOOT = 'addon_data/service.kodi.ios.bootstrap/'

SKIP = re.compile('|'.join('(?:%s)' % part for part in (
    r'\.setup-putback/',
    r'Thumbnails/', r'Database/Textures\d+\.db$',
    r'.*-(wal|shm|journal)$', r'.*\.(lock|log|tmp|part|pyc)$', r'.*\.part\.json$', r'(.*/)?\.lockfile[^/]*$', r'.*/\.library-\w+$', r'(.*/)?__pycache__/',
    r'addon_data/plugin\.video\.elementum/(bin/|cache\.db$)',
    r'addon_data/plugin\.video\.themoviedb\.helper/(database_\d+|showcache|blur_v\d+|crop_v\d+)/',
    r'addon_data/service\.kodi\.ios\.bootstrap/(umbrella-opening|live_cache|live_logos|sports-logos|quality-art)/',
    r'addon_data/service\.kodi\.ios\.bootstrap/(own-prefetch|source_match_cache|live_snapshot|sports-snapshot|search-cache|details-warm)\.json$',
    r'addon_data/plugin\.video\.kodi\.ios\.watch/listings/',
    r'addon_data/service\.kodi\.windows\.bootstrap/(genre_photos/|addon_icons/|(startup|workers)\.json$|Kodi-Reimagined-Setup)',      # the installer: it is running when the copy is put back, and cannot be replaced then
    r'addon_data/(plugin\.googledrive|script\.module\.clouddrive\.common)/cache_\w+\.db$',
    r'addon_data/script\.module\.simplecache/', r'addon_data/plugin\.video\.youtube/(.*/)?data_cache\.sqlite$')), re.I)
KNOWN = re.compile(r'(Database/[^/]+\.db|[^/]+\.xml|addon_data/service\.kodi\.ios\.bootstrap/[^/]+\.(json|db|sqlite3))$', re.I)      # these may be large: a big library
FILM = re.compile(r'\.(mkv|mp4|avi|m4v|mov|ts|m2ts|mts|wmv|webm|mpg|mpeg|flv|vob|iso|ogm|divx|rmvb|3gp)$', re.I)
KODI_FOLDERS = ('addon_data', 'database', 'keymaps', 'playlists', 'library', 'peripheral_data', 'media', 'savestates', 'thumbnails')
DOWNLOAD_NAMES = ('kodi downloads',)
DOWNLOAD_PARTS = ('Movies', 'TV Shows', 'Kodi Downloads')
SIDES = ('-wal', '-shm', '-journal')      # an old one of these beside a database put back would spoil it


class Refused(Exception):
    """Carries one of our own words, safe to log."""


def _step(what):
    """Tests stop the work here."""


def _say(log, text):
    if log:
        try:
            log('setup copy: ' + text)
        except Exception:      # noqa: BLE001  a log that fails never stops a copy
            pass


def _why(error):
    if isinstance(error, Refused):
        return str(error)
    return 'room' if getattr(error, 'errno', None) == errno.ENOSPC else 'failed'


# --- small file work --------------------------------------------------------------------------------------------------------------------------------------------

def _is_link(path_or_entry):
    """A symbolic link, or on Windows a junction (any "name surrogate")."""
    try:
        found = path_or_entry.stat(follow_symlinks=False) if hasattr(path_or_entry, 'stat') and hasattr(path_or_entry, 'is_symlink') and not isinstance(path_or_entry, Path) \
            else os.lstat(str(path_or_entry))
    except OSError:
        return False
    return stat.S_ISLNK(found.st_mode) or bool(getattr(found, 'st_reparse_tag', 0) & 0x20000000)


def _real(path):
    return os.path.normcase(os.path.realpath(str(path)))


def _inside(path, folder):
    """`path` is `folder` or lies in it."""
    path, folder = _real(path), _real(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _sync_folder(folder):
    if os.name != 'nt':
        try:
            handle = os.open(folder, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(handle)
        except OSError:
            pass
        finally:
            os.close(handle)


def _sync_file(path):
    with open(path, 'r+b') as handle:
        os.fsync(handle.fileno())


def _move(source, target):
    """os.replace; on Windows a short wait for somebody who is just reading."""
    until = time.monotonic() + BUSY_SECONDS
    _step('before a move')
    while True:
        try:
            os.replace(source, target)
            break
        except PermissionError:
            if os.name != 'nt' or time.monotonic() > until:
                raise
            time.sleep(0.05)
    _sync_folder(os.path.dirname(target))
    _step('after a move')


def _write(path, data):
    """A small JSON file, whole or not at all."""
    with _private(path + '.tmp') as handle:
        handle.write(json.dumps(data, sort_keys=True).encode('utf-8'))
        handle.flush()
        os.fsync(handle.fileno())
    _move(path + '.tmp', path)


def _read(path):
    with open(path, 'rb') as handle:
        return json.loads(handle.read().decode('utf-8'))


def _private(path):
    """A new file only this user can read until it gets the rights of the file it is a copy of."""
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_BINARY', 0), 0o600), 'wb')


def _sum(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(MB), b''):
            digest.update(block)
    return digest.hexdigest()


def _same_rights(source, target):
    """`target` may be opened by whoever may open `source`, and by nobody else. Raises when that cannot be made so."""
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        api = ctypes.WinDLL('advapi32', use_last_error=True)
        api.GetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
        api.SetFileSecurityW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
        need = wintypes.DWORD()
        api.GetFileSecurityW(source, 4, None, 0, ctypes.byref(need))      # 4: who may do what (the DACL)
        held = ctypes.create_string_buffer(max(1, need.value))
        if not api.GetFileSecurityW(source, 4, held, need.value, ctypes.byref(need)) or not api.SetFileSecurityW(target, 4, held):
            raise Refused('rights')
        return
    wanted = stat.S_IMODE(os.stat(source).st_mode)
    try:
        os.chmod(target, wanted)
    except OSError:                                                       # some phone storage knows no rights of its own
        pass
    if stat.S_IMODE(os.stat(target).st_mode) & ~wanted:
        raise Refused('rights')


def _make(folder):
    """A new folder nobody else can look into yet; _same_rights comes next. On Windows it takes the rights of the folder it lies in: newer Pythons turn 0o700 into rights of its
    own there, which files moved out of it later would keep."""
    os.mkdir(folder) if os.name == 'nt' else os.mkdir(folder, 0o700)


def _folder_like(folder, top, model):
    """Makes `folder` and those between it and `top`; on phones each with the rights of `model` (Windows hands them down by itself)."""
    todo = []
    while not os.path.isdir(folder) and _real(folder) != _real(top):
        todo.append(folder)
        folder = os.path.dirname(folder)
    for one in reversed(todo):
        _make(one)
        if os.name != 'nt':
            _same_rights(model, one)


def _room(folder, need, reserve):
    while not os.path.isdir(folder) and os.path.dirname(folder) != folder:
        folder = os.path.dirname(folder)
    if shutil.disk_usage(folder).free < need + reserve:
        raise Refused('room')


# --- what goes in -------------------------------------------------------------------------------------------------------------------------------------------------

def download_folders(userdata):
    """The folders for downloads a person chose, as our own setting and Elementum's keep them."""
    found = []
    try:
        found.append((_read(os.path.join(userdata, *(BOOT + 'download_route.json').split('/'))) or {}).get('pc_folder'))
    except (OSError, ValueError, AttributeError):
        pass
    try:
        with open(os.path.join(userdata, *(ENGINE + 'settings.xml').split('/')), 'r', encoding='utf-8', errors='replace') as handle:
            found += [unescape(value) for value in re.findall(r'<setting id="(?:download_path|completed_movies_path|completed_shows_path)"[^>]*>([^<]+)<', handle.read())]
    except OSError:
        pass
    out = []
    for path in found:
        path = str(path or '').strip()
        for start, base in (('special://profile/', userdata), ('special://masterprofile/', userdata), ('special://userdata/', userdata), ('special://home/', os.path.dirname(userdata))):
            if path.lower().startswith(start):
                path = os.path.join(base, *path[len(start):].split('/'))
        if path and '://' not in path:
            out.append(path)
    return out


def _stops(root, folders):
    """The folders under `root` that are not looked into. A folder Kodi or an add-on needs is never left out as a whole, only the films' own folders in it."""
    out, base = set(), _real(root)
    for folder in folders:
        folder = _real(folder)
        if folder == base or not _inside(folder, base):
            continue
        parts = os.path.relpath(folder, base).split(os.sep)
        if (len(parts) == 1 and parts[0].lower() in KODI_FOLDERS) or (len(parts) == 2 and parts[0].lower() == 'addon_data'):
            out.update(os.path.normcase(os.path.join(folder, name)) for name in DOWNLOAD_PARTS)
        else:
            out.add(folder)
    return out


def _look(root, top, stops, skip_top=()):
    """(files, missing, large): [(path in the copy, path on the disk, size)], [path], [size]."""
    files, missing, large = [], [], []
    base = os.path.realpath(root)
    todo = [('', base)]
    while todo:
        rel, folder = todo.pop()
        try:
            with os.scandir(folder) as entries:
                entries = sorted(entries, key=lambda e: e.name)
        except OSError:
            if not rel:
                raise
            missing.append(top + '/' + rel.rstrip('/'))
            continue
        for entry in entries:
            path = rel + entry.name
            if _is_link(entry):
                continue
            if entry.is_dir(follow_symlinks=False):
                if not (SKIP.match(path + '/') or entry.name.lower() in DOWNLOAD_NAMES or os.path.normcase(entry.path) in stops or (not rel and entry.name in skip_top)):
                    todo.append((path + '/', entry.path))
                continue
            if not entry.is_file(follow_symlinks=False) or SKIP.match(path) or FILM.search(path):
                continue
            try:
                size = os.stat(entry.path).st_size
            except OSError:
                continue                         # gone in the meantime
            if size > LIMIT and not (top == 'userdata' and KNOWN.match(path)):
                large.append(size)
                continue
            files.append((top + '/' + path, entry.path, size))
    return files, missing, large


def engine_stopped(userdata):
    """Windows: a program that runs cannot be opened for writing. Nothing is written. Unknown counts as running."""
    program = os.path.join(userdata, *(ENGINE + 'bin/windows_x64/elementum.exe').split('/'))
    return os.name == 'nt' and not os.path.isfile(program) or _not_running(program)


def _not_running(program):
    try:
        with open(program, 'r+b'):
            return os.name == 'nt'
    except OSError:
        return False


# --- saving -------------------------------------------------------------------------------------------------------------------------------------------------------

def _is_sqlite(path):
    with open(path, 'rb') as handle:
        return handle.read(16) == b'SQLite format 3\0'


def _copy_database(source, target):
    """SQLite's own backup: right also while Kodi writes. '' or the reason it did not work."""
    _private(target).close()
    try:
        there = sqlite3.connect(Path(source).as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            here = sqlite3.connect(target)
            try:
                there.backup(here)
                good = here.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            finally:
                here.close()
        finally:
            there.close()
    except sqlite3.Error:
        if shutil.disk_usage(os.path.dirname(target)).free < MB:
            raise OSError(errno.ENOSPC, 'full')
        good = False
    return '' if good else 'unreadable'


def _copy_plain(source, target):
    """A file that changes while it is read is read again. '' or the reason it did not work."""
    for _ in range(3):
        try:
            before, handle = os.stat(source), open(source, 'rb')
        except OSError:
            return 'unreadable'
        with handle, _private(target) as out:
            while True:
                try:
                    block = handle.read(MB)
                except OSError:
                    return 'unreadable'
                if not block:
                    break
                out.write(block)
        try:
            after = os.stat(source)
        except OSError:
            return 'unreadable'
        if (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns) and os.path.getsize(target) == after.st_size:
            return ''
        time.sleep(0.05)
    return 'changing'


def _copy_one(name, source, target, stopped):
    try:
        database = _is_sqlite(source)
    except OSError:
        return 'unreadable'
    if database:
        return _copy_database(source, target)
    engines = name.lower().startswith('userdata/' + ENGINE) and name.lower().endswith('.db')
    if engines and not stopped():
        return 'engine'
    why = _copy_plain(source, target)
    return why or ('engine' if engines and not stopped() else '')


def _sealed(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()


def _drop(folder):
    """Removes a work folder of ours. A link in its place is not followed."""
    if os.path.isdir(folder) and not _is_link(folder):
        for part in ('new', 'old'):                      # the journal goes last: it says which state stands
            shutil.rmtree(os.path.join(folder, part), ignore_errors=True)
            _step('while clearing')
        shutil.rmtree(folder, ignore_errors=True)


def save(userdata, store, version='', addons=None, shipped=(), downloads=(), stopped=None, log=None, reserve=RESERVE, now=None, progress=None):
    """Makes a copy in `store`. {'ok': True, 'copy': folder, 'files': n, 'size': bytes, 'missing': n} or {'ok': False, 'error': 'room' | 'place' | 'rights' | 'stopped' | 'failed'}.
    `progress(done, total)`: bytes, after each file; True stops it and nothing is left of the copy.
    `addons`: Windows' folder for add-ons a person installed; `shipped`: names in it that come with the app. `stopped()`: true when Elementum is not running."""
    work = ''
    try:
        userdata, store = os.path.abspath(str(userdata)), os.path.abspath(str(store))
        roots = [('userdata', userdata)] + ([('addons', os.path.abspath(str(addons)))] if addons and os.path.isdir(str(addons)) else [])
        if any(_inside(store, folder) for _, folder in roots) or (os.name != 'nt' and 'documents' in os.path.realpath(store).lower().split(os.sep)):
            raise Refused('place')                      # Documents is what the iPhone's Files app shows
        stopped = stopped or (lambda: engine_stopped(userdata))
        found, missing, large = [], [], []
        for top, folder in roots:
            stops = _stops(folder, list(downloads) + download_folders(userdata) + [store])
            files, gone, big = _look(folder, top, stops, tuple(shipped) + ('packages', 'temp') if top == 'addons' else ())
            found, missing, large = found + files, missing + [[path, 'unreadable'] for path in gone], large + big
        for size in large:
            _say(log, 'one file of %d MB left out' % (size // MB))
        _room(store, sum(size + (os.path.getsize(path + '-wal') if os.path.isfile(path + '-wal') else 0) for _, path, size in found), reserve)
        if not os.path.isdir(store):
            os.makedirs(os.path.dirname(store), exist_ok=True)
            _make(store)
        _same_rights(userdata, store)
        _no_cloud(store)
        for old in os.listdir(store):
            if old.startswith(NEW):
                _drop(os.path.join(store, old))         # a copy that was never finished
        now = time.time() if now is None else now
        work = os.path.join(store, '%s%d-%d' % (NEW, os.getpid(), int(now * 1000)))
        _make(work)
        _same_rights(userdata, work)
        listed, done, total = [], 0, sum(row[2] for row in found)
        for name, source, size in found:
            if progress and progress(done, total):
                raise Refused('stopped')
            done += size
            target = os.path.join(work, FILES, *name.split('/'))
            _folder_like(os.path.dirname(target), work, userdata)
            _step('before a file')
            why = _copy_one(name, source, target, stopped)
            if why:
                if os.path.exists(target):
                    os.remove(target)
                if os.path.exists(source):              # a file that is simply gone now is not missed
                    missing.append([name, why])
                continue
            if os.name != 'nt':
                _same_rights(source, target)
            _sync_file(target)
            listed.append([name, os.path.getsize(target), _sum(target)])
        data = {'form': FORM, 'version': str(version), 'made': int(now), 'system': sys.platform, 'files': listed, 'missing': missing}
        _write(os.path.join(work, LIST), {'data': data, 'sum': _sealed(data)})
        _check(work)
        name = 'setup-' + time.strftime('%Y%m%d-%H%M%S', time.localtime(now))
        place, number = os.path.join(store, name), 1
        while os.path.exists(place):
            number += 1
            place = os.path.join(store, '%s-%d' % (name, number))
        _move(work, place)
        size = sum(row[1] for row in listed)
        if any(why == 'engine' for _, why in missing):
            _say(log, 'the engine is running, its own files are left out')
        _say(log, 'saved %d files, %.1f MB, %d missing' % (len(listed), size / float(MB), len(missing)))
        return {'ok': True, 'copy': place, 'files': len(listed), 'size': size, 'missing': len(missing)}
    except Exception as error:      # noqa: BLE001
        if work:
            _drop(work)
        _say(log, 'not saved: %s (%s)' % (_why(error), type(error).__name__))
        return {'ok': False, 'error': _why(error)}


def _no_cloud(folder):
    """The phone: iOS's own mark that keeps a folder out of the iCloud backup."""
    if os.name != 'nt':
        try:
            import pc_downloads
            pc_downloads.no_backup(folder)
        except Exception:      # noqa: BLE001
            pass


def _good_name(name):
    parts = name.split('/') if isinstance(name, str) else []
    return len(parts) > 1 and parts[0] in ('userdata', 'addons') and all(part not in ('', '.', '..') and not re.search(r'[\\:\0]' if os.name == 'nt' else r'\0', part) for part in parts) and parts[1].lower() != WORK


def _data(copy):
    try:
        held = _read(os.path.join(copy, LIST))
        data = held['data']
        if held['sum'] != _sealed(data) or data['form'] != FORM or not all(_good_name(row[0]) and isinstance(row[1], int) and isinstance(row[2], str) for row in data['files']):
            raise ValueError
        return data
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        raise Refused('damaged')


def _check(copy):
    """Every file of the copy is there and right, else Refused('damaged')."""
    data = _data(copy)
    for name, size, digest in data['files']:
        path = os.path.join(copy, FILES, *name.split('/'))
        try:
            right = os.path.getsize(path) == size and _sum(path) == digest
        except OSError:
            right = False
        if not right:
            raise Refused('damaged')
    return data


def newest(store):
    """The newest finished copy's folder, '' when there is none."""
    try:
        names = sorted((n for n in os.listdir(store) if NAME.match(n)), key=lambda n: (n[:21], int(n[22:] or 1)))
    except OSError:
        return ''
    for name in reversed(names):
        try:
            _data(os.path.join(store, name))
            return os.path.join(store, name)
        except Refused:
            continue
    return ''


def forget(copy, store):
    """A copy nothing came of. Only one of ours, right in the store, and none that waits to be put back."""
    copy = os.path.abspath(str(copy))
    if os.path.dirname(copy) == os.path.abspath(str(store)) and NAME.match(os.path.basename(copy)) and not os.path.exists(copy + '.hold'):
        _drop(copy)


def keep_newest(store, log=None):
    """Once the new version started well: older copies go. One that could not be put back stays, and so does every one when the newest is not right."""
    last = newest(store)
    try:
        _check(last)
    except Refused:
        return 0
    gone = 0
    for name in os.listdir(store):
        path = os.path.join(store, name)
        if NAME.match(name) and path != last and not os.path.exists(path + '.hold'):
            _drop(path)
            gone += 1
    if gone:
        _say(log, '%d older removed' % gone)
    return gone


# --- putting back ----------------------------------------------------------------------------------------------------------------------------------------------------

def _places(userdata, addons):
    return {'userdata': os.path.abspath(str(userdata)), 'addons': os.path.abspath(str(addons)) if addons else ''}


def _on_disk(places, name):
    top, rest = name.split('/', 1)
    return os.path.join(places[top], *rest.split('/'))


def _way_is_clear(places, name):
    """No link and no file in the way of `name`: a link would lead the write out of the setup."""
    top, rest = name.split('/', 1)
    folder = places[top]
    for part in rest.split('/')[:-1]:
        folder = os.path.join(folder, part)
        if not os.path.lexists(folder):
            return True
        if _is_link(folder) or not os.path.isdir(folder):
            return False
    last = os.path.join(folder, rest.split('/')[-1])
    return not os.path.isdir(last) and not _is_link(last)


def put_back(copy, userdata, in_use, addons=None, log=None, reserve=RESERVE):
    """Puts the copy's files back. `in_use()` must say whether Kodi is running: while it is, nothing is touched. {'ok': True, 'files': n} or {'ok': False, 'error': 'in use' |
    'damaged' | 'room' | 'blocked' | 'failed' | 'halfway'}. All but 'halfway' leave the old setup as it was; after 'halfway' (or a stop) recover() does that."""
    places = _places(userdata, addons)
    work = os.path.join(places['userdata'], WORK)
    going = False
    try:
        if in_use():
            raise Refused('in use')
        if os.path.lexists(work) and recover(userdata, in_use, addons, log) == 'halfway':
            raise Refused('halfway')
        data = _check(copy)                              # all of it, before anything is touched
        names = [row for row in data['files'] if places[row[0].split('/', 1)[0]]]
        if not all(_way_is_clear(places, row[0]) for row in names):
            raise Refused('blocked')
        _room(places['userdata'], sum(row[1] for row in names), reserve)
        _make(work)
        _same_rights(places['userdata'], work)
        for name, _, digest in names:
            source, ready = os.path.join(copy, FILES, *name.split('/')), os.path.join(work, 'new', *name.split('/'))
            _folder_like(os.path.dirname(ready), work, places['userdata'])
            _step('before laying ready')
            with open(source, 'rb') as handle, _private(ready) as out:
                shutil.copyfileobj(handle, out, MB)
                out.flush()
                os.fsync(out.fileno())
            if os.name != 'nt':
                _same_rights(source, ready)
            if _sum(ready) != digest:
                raise Refused('damaged')
        moves = []
        for name, _, _ in names:
            here = _on_disk(places, name)
            moves.append([name, os.path.lexists(here), True])
            moves += [[name + side, True, False] for side in SIDES if os.path.lexists(here + side)]
        if in_use():
            raise Refused('in use')
        going = True
        _write(os.path.join(work, JOURNAL), {'state': 'going', 'moves': moves})
        for name, had, new in moves:
            here, old, ready = _on_disk(places, name), os.path.join(work, 'old', *name.split('/')), os.path.join(work, 'new', *name.split('/'))
            if had:
                os.makedirs(os.path.dirname(old), exist_ok=True)
                _move(here, old)
            if new:
                os.makedirs(os.path.dirname(here), exist_ok=True)
                _move(ready, here)
        _write(os.path.join(work, JOURNAL), {'state': 'done', 'moves': []})      # from here on the new state stands
        _step('done')
        _drop(work)
        _say(log, 'put back %d files, %d were not in the copy' % (len(names), len(data['missing'])))
        return {'ok': True, 'files': len(names)}
    except Exception as error:      # noqa: BLE001
        why = _why(error)
        if going:
            why = 'halfway' if recover(userdata, in_use, addons, log) == 'halfway' else why
        elif why not in ('in use', 'halfway'):
            _drop(work)
        if why != 'in use':
            try:
                open(str(copy) + '.hold', 'ab').close()      # keep_newest never removes it
            except OSError:
                pass
        _say(log, 'not put back: %s (%s)' % (why, type(error).__name__))
        return {'ok': False, 'error': why}


def recover(userdata, in_use, addons=None, log=None):
    """After a stop while putting back; call it before Kodi uses the files. 'nothing', 'old' (the setup as it was before), 'new' (the copy's), or 'halfway' when it could not be
    done now (Kodi is running, or a file is held): call it again."""
    places = _places(userdata, addons)
    work = os.path.join(places['userdata'], WORK)
    if not os.path.isdir(work) or _is_link(work):
        return 'nothing'
    try:
        if in_use():
            return 'halfway'
        journal = os.path.join(work, JOURNAL)
        data = _read(journal) if os.path.exists(journal) else {'state': 'ready'}
        if data['state'] == 'going':
            for name, had, new in reversed(data['moves']):
                here, old, ready = _on_disk(places, name), os.path.join(work, 'old', *name.split('/')), os.path.join(work, 'new', *name.split('/'))
                if os.path.lexists(old):
                    _move(old, here)
                elif new and not had and not os.path.lexists(ready) and os.path.lexists(here):
                    _step('before a removal')
                    os.remove(here)                      # it came from the copy; there was none before
            _write(journal, {'state': 'undone', 'moves': []})
        _step('before clearing')
        _drop(work)
        out = 'new' if data['state'] == 'done' else 'old'
        _say(log, 'mended after a stop: %s' % out)
        return out
    except Exception as error:      # noqa: BLE001
        _say(log, 'not mended yet (%s)' % type(error).__name__)
        return 'halfway'


# --- outside Kodi (Windows) -------------------------------------------------------------------------------------------------------------------------------------------

CODES = {'in use': 2, 'damaged': 3, 'room': 4, 'blocked': 5, 'failed': 6, 'halfway': 7}      # for who runs this and cannot read what it prints; anything else: 1


def main(arguments):
    """setup_copy.py save|put-back|recover <the app's folder> <store> [version]: for the time Kodi is closed. Putting back is refused while kodi.exe or the engine runs. Prints counts, never a name."""
    what, root, store = arguments[:3]
    userdata, addons = os.path.join(root, 'portable_data', 'userdata'), os.path.join(root, 'portable_data', 'addons')

    def in_use():
        return not (_not_running(os.path.join(root, 'kodi.exe')) and engine_stopped(userdata))
    if what == 'save':
        ours = os.path.join(root, 'addons')
        out = save(userdata, store, arguments[3] if len(arguments) > 3 else '', addons, os.listdir(ours) if os.path.isdir(ours) else (), log=print)
    elif what == 'put-back':
        last = newest(store)
        out = put_back(last, userdata, in_use, addons, log=print) if last else {'ok': False}
    else:
        out = {'ok': recover(userdata, in_use, addons, log=print) != 'halfway'}
    return 0 if out['ok'] else CODES.get(out.get('error'), 1)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

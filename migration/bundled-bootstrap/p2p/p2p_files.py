"""The files of one torrent, read from the engine's own <hash>.torrent, so that a stream's files are deleted only when the stream made them (B3 and B4 of the 1.3 P2P review).
Plain Python, no Kodi."""
import hashlib
import json
import os
import threading
import time

SLACK = 2.0                       # seconds between the clock and a file's time stamp
FORBIDDEN = '<>:"/\\|?*'          # the engine renames these on a PC, so a path built from such a name would not be the file's
END_SLACK = 1.0                   # after a stream was found cut short


def _item(data, at):
    """-> (value, where the next one starts) of a bencoded item."""
    kind = data[at:at + 1]
    if kind == b'i':
        end = data.index(b'e', at)
        return int(data[at + 1:end]), end + 1
    if kind in (b'l', b'd'):
        at, found = at + 1, []
        while data[at:at + 1] != b'e':
            value, at = _item(data, at)
            found.append(value)
        return (found if kind == b'l' else dict(zip(found[::2], found[1::2]))), at + 1
    colon = data.index(b':', at)
    end = colon + 1 + int(data[at:colon])
    if end > len(data):
        raise ValueError('cut short')
    return data[colon + 1:end], end


def _info(data, info_hash):
    """The info dictionary, only when its SHA-1 is this torrent's hash."""
    at = 1
    while data[:1] == b'd' and data[at:at + 1] != b'e':
        key, at = _item(data, at)
        value, end = _item(data, at)
        if key == b'info':
            return value if hashlib.sha1(data[at:end]).hexdigest() == info_hash else None
        at = end
    return None


def _part(raw):
    name = raw.decode('utf-8')
    if name in ('', '.', '..') or name[-1] in ' .' or any(c in FORBIDDEN or ord(c) < 32 for c in name):
        raise ValueError('not a plain file name')
    return name


def files_of(torrents_folder, info_hash, download_folder):
    """The full paths of this torrent's files under the download folder. None when they cannot be told: no .torrent, another torrent's, or a name that is not plain."""
    try:
        with open(os.path.join(torrents_folder, '%s.torrent' % info_hash), 'rb') as handle:
            info = _info(handle.read(), info_hash)
        top = _part(info.get(b'name.utf-8') or info[b'name'])
        if not download_folder:
            return None
        if b'files' not in info:
            return [os.path.join(download_folder, top)]
        return [os.path.join(download_folder, top, *[_part(p) for p in (f.get(b'path.utf-8') or f[b'path'])]) for f in info[b'files']]
    except Exception:
        return None


def made(path):
    status = os.stat(path)
    return getattr(status, 'st_birthtime', status.st_ctime)       # on Windows st_ctime is when the file was made


def before(paths, since):
    """True when one of these files was on the disk before `since`, or that cannot be told."""
    if not since:
        return True
    for path in paths:
        try:
            if made(path) < since - SLACK:
                return True
        except FileNotFoundError:
            pass
        except OSError:
            return True
    return False


def only_new(folders, info_hash, since):
    """True when the torrent's files are known, none was on the disk before the stream and no other torrent names one of them: they are the stream's to delete. Another
    torrent's .torrent that cannot be read is left out here: one odd file would keep every streamed film on the disk for good."""
    if not folders:
        return False
    paths = files_of(folders[1], info_hash, folders[0])
    if paths is None or before(paths, since):
        return False
    try:
        taken = _others(folders[1], folders[0], {info_hash}, skip_unreadable=True)
    except OSError:
        return False
    return not any(os.path.normcase(p) in taken for p in paths)


def older_data(folders, info_hash, since, row):
    """True when the torrent has, or may have, a file that is not the stream's. `row`: the engine's own line for it (peer_download.normal), None when it has none or did not
    answer. With no .torrent this is False only while that line shows no size: the engine has no file list yet, so nothing of it can be on the disk. Otherwise the folder is
    the wrong one or the file could not be written, and what is on the disk cannot be told."""
    if not folders:
        return True
    if not os.path.exists(os.path.join(folders[1], '%s.torrent' % info_hash)):
        return row is None or bool(row.get('size'))
    return not only_new(folders, info_hash, since)


LEFTOVERS = 'p2p-leftovers.json'      # {hash: {'paths': the torrent's files, 'after': when it was deleted}}, kept until they are gone: the engine drops the .torrent that named them
_LEFT_LOCK = threading.Lock()


def leftovers(state_dir):
    try:
        with open(os.path.join(state_dir, LEFTOVERS), encoding='utf-8') as handle:
            data = json.load(handle)
        return {str(h): v for h, v in data.items() if isinstance(v, dict)}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def remember(state_dir, info_hash, entry):
    """Write (entry) or forget (None) one torrent's leftover note."""
    with _LEFT_LOCK:
        data = leftovers(state_dir)
        if entry is None:
            data.pop(info_hash, None)
        else:
            data[info_hash] = entry
        try:
            os.makedirs(state_dir, exist_ok=True)
            with open(os.path.join(state_dir, LEFTOVERS), 'w', encoding='utf-8') as handle:
                json.dump(data, handle)
        except OSError:
            pass


def _take(paths, download_folder, torrents_folder, info_hash, after):
    """One round: removes what is still the deleted torrent's. A file another torrent names, or one made or written after the delete, is someone else's and is left.
    -> True when nothing of this torrent's is left to remove."""
    try:
        taken = _others(torrents_folder, download_folder, {info_hash}, skip_unreadable=True)
    except OSError:
        return False              # it cannot be told whose these are: nothing is removed this round
    left = False
    for path in paths:
        if not os.path.lexists(path) or os.path.normcase(path) in taken or not _inside(path, download_folder) or changed_after(path, after):
            continue
        try:
            os.remove(path)
        except OSError:
            left = True           # still held
    if not left:
        _empty_folders(paths, download_folder)
    return not left


def _empty_folders(paths, download_folder):
    """Takes the folders these files lay in, under the download folder, and only ever an empty one."""
    root = os.path.join(os.path.realpath(download_folder), '')
    for folder in sorted({os.path.dirname(p) for p in paths}, key=len, reverse=True):
        while os.path.realpath(folder).startswith(root):
            try:
                os.rmdir(folder)
            except OSError:
                break
            folder = os.path.dirname(folder)


def _forget_resume(torrents_folder, info_hash):
    """The engine writes its resume note again after a delete (PC 2026-12-26): left there, the next stream of this version took it for data of the person's own."""
    if os.name != 'nt':
        return
    try:
        os.remove(os.path.join(torrents_folder, '%s.fastresume' % info_hash))
    except OSError:
        pass


VIDEO = ('.mkv', '.mp4', '.avi', '.m4v', '.mov', '.ts', '.m2ts', '.wmv', '.webm', '.mpg', '.mpeg')
BUFFER_BYTES = 1024 * 1024      # the engine's start and end buffer on the PC (bootstrap.elementum_pc_buffer), each rounded to whole pieces


def details(torrents_folder, info_hash, pick=None):
    """From the engine's own .torrent: {'videos': how many real videos it holds, 'size': the biggest one's bytes, 'need': the bytes the engine loads before it starts,
    'head': of those, the ones at the front}.
    pick(paths) -> the index of the wanted file: for a pack, the numbers are that file's. No such file in it (-1): {'videos': n, 'missing': True}. None: it cannot say, the biggest.
    'path', 'at', 'piece': the file's name in the torrent, where it begins, and the size of a piece.
    None while there is no .torrent yet, or it cannot be read. A video under a tenth of the biggest one (a sample) is not counted."""
    try:
        with open(os.path.join(torrents_folder, '%s.torrent' % info_hash), 'rb') as handle:
            info = _info(handle.read(), info_hash)
        piece = int(info[b'piece length'])
        files = info.get(b'files') or [{b'length': info[b'length'], b'path': [info.get(b'name.utf-8') or info[b'name']]}]
        found, offset, total = [], 0, 0
        for entry in files:
            path, length = entry.get(b'path.utf-8') or entry[b'path'], int(entry[b'length'])
            if path[-1].decode('utf-8', 'replace').lower().endswith(VIDEO):
                found.append((length, offset, '/'.join(p.decode('utf-8', 'replace') for p in path), path))
            offset += length
            total = offset
        if not found or piece <= 0:
            return None
        biggest = max(found, key=lambda f: f[0])[0]
        videos = sum(1 for f in found if f[0] * 10 >= biggest)
        if pick is None:
            size, at, _path, raw = max(found, key=lambda f: f[0])
        else:
            chosen = pick([f[2] for f in found])
            if chosen is None:
                chosen = max(range(len(found)), key=lambda n: found[n][0])
            if not 0 <= chosen < len(found):
                return {'videos': videos, 'missing': True}
            size, at, _path, raw = found[chosen]
        last = max(0, (total + piece - 1) // piece - 1)

        def pieces(begin, length):      # as the engine counts them: from the piece the range begins in to the one after it ends
            return set(range(begin // piece, min(last, (begin + length + piece - 1) // piece) + 1))
        wanted = pieces(at, BUFFER_BYTES) | pieces(at + max(0, size - BUFFER_BYTES), BUFFER_BYTES)
        try:      # as the engine names it in its file addresses; None when it would have to rename it
            name = '/'.join([_part(info.get(b'name.utf-8') or info[b'name'])] + ([_part(p) for p in raw] if b'files' in info else []))
        except (ValueError, KeyError):
            name = None
        return {'path': name, 'at': at, 'piece': piece, 'videos': videos, 'size': size, 'need': len(wanted) * piece, 'head': len(pieces(at, BUFFER_BYTES)) * piece}
    except Exception:
        return None


def reach(folder, path, length, make=False):
    """Make the engine's half-written file `length` bytes long (its final size), so that any place in it can be asked for. -> True when it is that long.
    The engine serves a file only as long as it is on the disk: a request past that is refused at once, so the engine never learns that the end is waited for and fetches it
    last (Sir's round 4, 2026-12-26). Nothing is written: the file is marked sparse and only its end is moved, so it takes no room. make: the engine has not written the
    file yet and is past its look at what is on the disk, so it is made here, and both ends can be asked for at once. Only ever for a stream's own torrent. Where it cannot
    be done (a drive without sparse files) nothing is changed."""
    full = os.path.join(folder, *path.split('/'))
    try:
        if os.name != 'nt':
            return False
        if os.path.exists(full):
            return os.path.getsize(full) >= length or _lengthen(full, length)
        if not make or not os.path.isdir(folder):
            return False
        os.makedirs(os.path.dirname(full), exist_ok=True)
        return _lengthen(full, length)
    except OSError:
        return False


def _lengthen(path, length):
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    kernel.DeviceIoControl.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
    kernel.SetFileInformationByHandle.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    full = os.path.abspath(path)
    handle = kernel.CreateFileW(full if len(full) < 250 else '\\\\?\\' + full, 0xC0000000, 7, None, 4, 0x80, None)      # read and write, shared with the engine
    if handle is None or handle == wintypes.HANDLE(-1).value:
        return False
    try:
        done = wintypes.DWORD()
        if not kernel.DeviceIoControl(handle, 0x900C4, None, 0, None, 0, ctypes.byref(done), None):      # FSCTL_SET_SPARSE: without it the gap would be filled with zeros
            return False
        end = ctypes.c_longlong(length)
        return bool(kernel.SetFileInformationByHandle(handle, 6, ctypes.byref(end), ctypes.sizeof(end)))      # FileEndOfFileInfo
    finally:
        kernel.CloseHandle(handle)


class Present:
    """How many of the bytes an opening needs are really on the disk. Old resume data once showed 100 % of a film of which nothing was there, and the race picked it (PC,
    2026-12-26). A stretch that was never written reads as zeros or lies past the end of the file: neither counts. One per race: what was seen once is not read again."""
    STEP = 256 * 1024

    def __init__(self, download_folder):
        self.folder, self.seen = download_folder, set()

    def __call__(self, detail):
        """detail: details() or p2p_direct.for_race() of it. -> bytes; the whole of detail['need'] only when every part of it is there."""
        path, size, at, piece = detail.get('path'), detail['size'], detail['at'], detail['piece']
        if not path or not self.folder:
            return 0
        front = min(size, (at // piece + detail['head'] // piece) * piece - at)
        wanted = [(0, front)]
        ends = (detail['need'] - detail['head']) // piece      # the engine's own way waits for the file's last pieces too
        if ends > 0:
            wanted.append((max(front, ((at + size - 1) // piece - ends + 1) * piece - at), size))
        full, found = True, 0
        try:
            with open(os.path.join(self.folder, *path.split('/')), 'rb', buffering=0) as handle:
                for begin, end in wanted:
                    for offset in range(begin, end, self.STEP):
                        length = min(self.STEP, end - offset)
                        key = (path, offset, length)
                        if key not in self.seen:
                            handle.seek(offset)
                            data = handle.read(length)
                            if len(data) != length or data.count(0) == length:
                                full = False
                                continue
                            self.seen.add(key)
                        found += length
        except OSError:
            return 0
        return max(found, detail['need']) if full else min(found, detail['need'] - 1)


def finish(state_dir, paths, download_folder, torrents_folder, info_hash, after, again, waits=(1, 2, 4, 8), sleep=time.sleep):
    """The engine's delete can fail while the player still holds the file (PC 2026-12-25: "The directory is not empty", 1.2 GB stayed). paths: the files of a torrent that was
    just removed with its files at `after`, all the stream's own. What is still there is removed a little later. again(): the same torrent was claimed again, so this thread
    stops. The note stays until the files are gone, so the next start takes what could not be removed now. -> True when done."""
    for wait in waits:
        sleep(wait)
        if again():
            return False
        if _take(paths, download_folder, torrents_folder, info_hash, after):
            _forget_resume(torrents_folder, info_hash)
            remember(state_dir, info_hash, None)
            return True
    return False


def drop(state_dir, folders, info_hash, forget, start=lambda work: threading.Thread(target=work, name='p2p-leftover', daemon=True).start()):
    """The background loop removes a stream's torrent that stayed in the engine. forget(hash): the engine's own delete, True when it answered. On a PC that delete can fail on a file that
    is still open, and the engine then knows the torrent no more (laptop, 2026-12-31: 577 MB stayed for good): the files are noted first and looked after. -> True when the engine answered."""
    import p2p_streams
    ident, paths = str(info_hash or '').lower(), None
    if os.name == 'nt' and only_new(folders, ident, p2p_streams.notes(state_dir).get(ident)):
        paths = files_of(folders[1], ident, folders[0]) + [os.path.join(folders[0], '.%s.parts' % ident)]
        remember(state_dir, ident, {'paths': paths, 'after': time.time()})      # before the delete, in case Kodi closes now
    if not forget(ident):
        return False
    p2p_streams.discard(state_dir, ident)
    if paths:
        after = time.time()
        remember(state_dir, ident, {'paths': paths, 'after': after})

        def again():
            return p2p_streams.theirs(state_dir, ident) or ident in p2p_streams.notes(state_dir)
        start(lambda: finish(state_dir, paths, folders[0], folders[1], ident, after, again))
    return True


# ---- Kodi was closed in the middle of a stream (B4) ---------------------------------------------------------------------------------------------------------------------

SWEPT = 'KodiIOS.P2PSwept'       # Home window property: the cleanup runs once in a Kodi session, before anything can stream


def _others(torrents_folder, download_folder, mine, skip_unreadable=False):
    """Every file of every other torrent the engine keeps a .torrent of: a download may use the same name as a streamed film. None when one of them cannot be read, unless
    `skip_unreadable`, which leaves that one out."""
    taken = set()
    for name in os.listdir(torrents_folder):
        ident, ext = os.path.splitext(name)
        if ext == '.torrent' and ident.lower() not in mine:
            found = files_of(torrents_folder, ident.lower(), download_folder)
            if found is None:
                if skip_unreadable:
                    continue
                return None
            taken.update(os.path.normcase(p) for p in found)
    return taken


def _inside(path, folder):
    """A plain file that really lies under the folder: not a folder, not a link, not reached through one that leads elsewhere."""
    return os.path.isfile(path) and not os.path.islink(path) and os.path.realpath(path).startswith(os.path.join(os.path.realpath(folder), ''))


def changed_after(path, when):
    """True when the file was made or written after `when`, or that cannot be told."""
    try:
        return max(made(path), os.stat(path).st_mtime) > when + END_SLACK
    except OSError:
        return True


def sweep(state_dir, folders, log=lambda text: None):
    """Removes what streams that were cut short left on the disk. -> how many files. Only torrents a stream noted as its own, that are no download, whose files the engine's
    .torrent names and none of which was there before the stream. A folder only when it is empty then, never by name alone, and the engine is not asked: no network. When it cannot be told, the files
    stay and the note is forgotten. A file that cannot be removed just now (in use) is tried again at the next start, and only if nothing was made or written under that name
    after the first of those starts: it would be someone else's."""
    import p2p_streams
    p2p_streams.mark_cut(state_dir)
    if not folders or not folders[0]:
        return 0
    download, torrents = folders
    for ident, entry in leftovers(state_dir).items():      # deleted last time while still held
        if p2p_streams.theirs(state_dir, ident):
            remember(state_dir, ident, None)      # the person has since asked to download it: nothing of it is a leftover
        elif _take([str(p) for p in entry.get('paths') or ()], download, torrents, ident, float(entry.get('after') or 0)):
            _forget_resume(torrents, ident)
            remember(state_dir, ident, None)
    notes, cuts = p2p_streams.notes(state_dir), p2p_streams.cuts(state_dir)
    mine = {h for h in notes if not p2p_streams.theirs(state_dir, h)}
    removed = 0
    for ident, since in notes.items():
        paths = files_of(torrents, ident, download) if ident in mine else None
        if paths is None or before(paths, since) or ident not in cuts:
            p2p_streams.discard(state_dir, ident)
            continue
        try:
            taken = _others(torrents, download, mine)
        except OSError:
            continue
        if taken is None:      # another torrent's files cannot be told, so any of these might be one of them
            p2p_streams.discard(state_dir, ident)
            continue
        left = kept = False
        for path in paths + [os.path.join(download, '.%s.parts' % ident)]:
            if not os.path.lexists(path):
                continue
            if path.endswith('.parts') and (left or kept):
                continue              # the pieces beside data that stays, stay
            if os.path.normcase(path) in taken or not _inside(path, download) or changed_after(path, cuts[ident]):
                kept = True
                continue
            try:
                os.remove(path)
                removed += 1
            except OSError:
                left = True
        if left:
            continue
        if not kept:
            _empty_folders(paths, download)
            for name in ('%s.fastresume' % ident, '%s.torrent' % ident):      # the engine's own notes about data that is gone now
                try:
                    os.remove(os.path.join(torrents, name))
                except OSError:
                    pass
        p2p_streams.discard(state_dir, ident)
    if removed:
        log('p2p: removed %d file(s) left by a stream that was cut short' % removed)
    return removed


def at_start(xbmc, xbmcaddon, xbmcgui, xbmcvfs, log):
    """The PC service, before anything can stream (the phone's own service.py does this through the engine)."""
    import p2p_streams
    home = xbmcgui.Window(10000)
    if home.getProperty(SWEPT):
        return 0                 # the service started again in this session: a film may be streaming now
    home.setProperty(SWEPT, '1')
    state_dir = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')
    p2p_streams.mark_cut(state_dir, time.time())      # first: even when the engine's settings cannot be read, these are old notes from here on
    engine = xbmcaddon.Addon('plugin.video.elementum')
    return sweep(state_dir, p2p_streams.engine_folders(engine.getSetting, xbmcvfs.translatePath), log)

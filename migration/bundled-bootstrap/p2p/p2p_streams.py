"""Torrents Elementum holds only because a peer-to-peer stream used them (owner, 2026-12-07: "i dont remember asking to download that movie").

A streamed torrent stays in Elementum's list after the picture closes; every later resume of the engine and every app start let it carry on downloading to 100 %, and the Drive
uploader then filed the finished file as if it had been a download (log 25c87300: Road to Ninja, streamed on 6 Dec in build 1077). The hash of every torrent a stream started is
written here; the stream's own end removes it, and the Drive loop removes what is left (an app closed mid-stream) instead of uploading it. Plain Python.

A stream deletes files only when they are certainly its own (B2 of the 1.3 P2P review): claim() says so before the torrent is added. A torrent the engine already had, a download
this app started, or data already on the disk for that hash is never deleted.
"""
import json
import os
import time

NAME = 'p2p-streams.json'
STARTING = 60.0      # a P2P start ticks KodiIOS.P2PBeat about every second; so long after its last tick it may still be on its way to the picture
YOUNG = 300.0        # a torrent this session's stream added is no leftover before this: the stream's own end removes it


def _path(state_dir):
    return os.path.join(state_dir, NAME)


def _load(state_dir):
    """{hash: (when the stream that noted it began, when it was found cut short)}. 0: not known, or not cut."""
    try:
        with open(_path(state_dir), encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            return {str(h).lower(): (0.0, 0.0) for h in data}
        return {str(h).lower(): (float(v[0] or 0), float(v[1] or 0)) if isinstance(v, list) else (float(v or 0), 0.0) for h, v in data.items()}
    except (OSError, ValueError, TypeError, AttributeError, IndexError):
        return {}


def notes(state_dir):
    """{hash: when the stream that noted it began}."""
    return {h: since for h, (since, _cut) in _load(state_dir).items()}


def cuts(state_dir):
    """{hash: when}, for the notes of streams that were cut short: what changed after that time is not theirs, and claim() no longer calls them the stream's."""
    return {h: cut for h, (_since, cut) in _load(state_dir).items() if cut}


def mark_cut(state_dir, when=None):
    """At the start of a Kodi session, before anything streams: every note that is still there is of a stream that was cut short."""
    found = _load(state_dir)
    if any(not cut for _since, cut in found.values()):
        when = time.time() if when is None else when
        _save(state_dir, {h: (since, cut or when) for h, (since, cut) in found.items()})


def hashes(state_dir):
    return set(notes(state_dir))


def _save(state_dir, found):
    try:
        os.makedirs(state_dir, exist_ok=True)
        with open(_path(state_dir), 'w', encoding='utf-8') as f:
            json.dump({h: [since, cut] if cut else since for h, (since, cut) in found.items()}, f, sort_keys=True)
    except OSError:
        pass


def note(state_dir, info_hash, since=None):
    info_hash = str(info_hash or '').lower()
    if info_hash:
        found = _load(state_dir)
        found.setdefault(info_hash, (time.time() if since is None else since, 0.0))
        _save(state_dir, found)


def discard(state_dir, info_hash):
    found = _load(state_dir)
    found.pop(str(info_hash or '').lower(), None)
    _save(state_dir, found)


def theirs(state_dir, info_hash):
    """True when this torrent is a download the person asked for: one this app started, or the one it is looking for right now."""
    info_hash = str(info_hash or '').lower()
    try:
        from pathlib import Path
        import peer_download
        folder = Path(state_dir)
        return info_hash in peer_download.added(folder / peer_download.ADDED_NAME) or peer_download.read(folder / peer_download.STATE_NAME).get('id') == info_hash
    except Exception:
        return True      # it cannot be told, so it is not the stream's to delete


def ours(state_dir, info_hash):
    """Noted by a stream, and not a download since."""
    return str(info_hash or '').lower() in notes(state_dir) and not theirs(state_dir, info_hash)


def engine_folders(get_setting, translate):
    """(Elementum's download folder, its folder of .torrent and .fastresume files). The first is '' when it keeps downloads in memory."""
    download = str(get_setting('download_path') or '')
    torrents = str(get_setting('torrents_path') or '') or 'special://temp/elementum_torrents/'
    return (translate(download) if download else ''), translate(torrents)


def marks(info_hash, folders):
    """The files Elementum leaves beside data it kept on the disk for this torrent (.fastresume, .parts). None when its folders are not known."""
    if not folders:
        return None
    download, torrents = folders
    found = [os.path.join(torrents, '%s.fastresume' % info_hash)]
    if download:
        found.append(os.path.join(download, '.%s.parts' % info_hash))
    return found


def claim(state_dir, info_hash, rows, kept_marks, since):
    """Before a stream adds a torrent: whose will it be? `rows`: the engine's torrents, None when it did not answer.
    'ours'    noted: its torrent and files go when the stream ends
    'theirs'  a download, or a torrent the engine already had: left alone
    'kept'    the stream adds it, but data of it is on the disk from before (or that cannot be told): the files stay
    'unsure'  the engine did not answer: nothing is touched"""
    info_hash = str(info_hash or '').lower()
    if not info_hash:
        return 'unsure'
    if theirs(state_dir, info_hash):
        return 'theirs'
    if info_hash in notes(state_dir):
        return 'kept' if info_hash in cuts(state_dir) else 'ours'      # a leftover of a stream that was cut short may since have become someone else's
    if rows is None:
        return 'unsure'
    if any(str(row.get('id') or '').lower() == info_hash for row in rows):
        return 'theirs'
    if kept_marks is None or any(os.path.exists(mark) for mark in kept_marks if not (os.name == 'nt' and mark.endswith('.fastresume'))):
        # PC: a resume note alone says nothing (the engine writes it again after a delete); older_data() decides at the end by the real file times
        return 'kept'
    note(state_dir, info_hash, since)
    return 'ours'


def starting(home, now=None):
    """True while a P2P start is under way, or was a moment ago."""
    try:
        now = time.time() if now is None else now
        return abs(now - float(home.getProperty('KodiIOS.P2PBeat') or 0)) < STARTING
    except (TypeError, ValueError):
        return False


def left_over(info_hash, home, playing, now=None):
    """May the background loop remove this streamed torrent? Laptop, 2026-12-31: it took a film away that was at 69 % of its first part. Never while something plays (or is paused) or a
    P2P start runs; one that a try of this session added (KodiIOS.P2PNoted.<hash>, its value begins with the time) only when it is no longer young. A note without one is of an earlier session."""
    now = time.time() if now is None else now
    if playing or starting(home, now):
        return False
    added = str(home.getProperty('KodiIOS.P2PNoted.' + str(info_hash or '').lower()) or '').split(' ')[0]
    try:
        return not added or now - float(added) >= YOUNG
    except ValueError:
        return False


def split(torrents, state_dir):
    """(streamed, others): Elementum's torrent rows whose id is a streamed hash (and no download's), and the rest."""
    mine = {h for h in hashes(state_dir) if not theirs(state_dir, h)}
    streamed = [t for t in torrents or [] if str(t.get('id') or '').lower() in mine]
    return streamed, [t for t in torrents or [] if t not in streamed]

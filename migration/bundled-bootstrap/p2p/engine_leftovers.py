"""What a phone keeps of the removed download engine (Version 1.5, no P2P): where its finished videos are, so the Library still lists them, and never a video deleted.
Before the engine's add-on goes, its folders are written to the app's own profile. A file in its download folder counts as finished only when the engine's own record of
that torrent (.fastresume) has every piece the file lies in; anything that cannot be read counts as not finished. The file itself stays on the phone either way."""
import json
import os
import xml.etree.ElementTree as ET

import file_lock

FILE = 'engine_folders.json'
ADDON = 'plugin.video.elementum'
KEYS = ('completed_movies_path', 'completed_shows_path', 'download_path')
VIDEO = ('.mkv', '.mp4', '.avi', '.mov', '.m4v', '.ts', '.m2ts', '.webm', '.mpg', '.mpeg', '.wmv', '.flv', '.iso', '.vob')


def has_video(folder):
    """True when a video, finished or not, lies anywhere under `folder`, or when that cannot be told."""
    failed = []
    for _root, _dirs, files in os.walk(folder, onerror=failed.append):
        for name in files:
            low = name.lower()
            if any(low.endswith(ext) or ext + '.' in low for ext in VIDEO):
                return True
    return bool(failed)


def _settings(data_dir):
    """The engine's settings; {} when there are none, None when they are there and cannot be read."""
    try:
        root = ET.parse(os.path.join(str(data_dir), ADDON, 'settings.xml')).getroot()
        return {e.get('id'): (e.text or e.get('value') or '').strip() for e in root.iter('setting')}
    except FileNotFoundError:
        return {}
    except (OSError, ET.ParseError, ValueError, LookupError):
        return None


def _finished_files(torrents, download, translate):
    """Paths under the download folder ('/' between the parts) whose every piece the engine recorded as there."""
    import dht_peers
    out = []
    try:
        names = os.listdir(torrents)
    except OSError:
        return out
    for name in names:
        if not name.endswith('.torrent'):
            continue
        try:
            with open(os.path.join(torrents, name), 'rb') as handle:
                info = dht_peers.bdecode(handle.read())[b'info']
            with open(os.path.join(torrents, name[:-len('.torrent')] + '.fastresume'), 'rb') as handle:
                have = dht_peers.bdecode(handle.read())[b'pieces']
            size = info[b'piece length']
            top = info[b'name'].decode('utf-8')
            files = [([top] + [p.decode('utf-8') for p in f[b'path']], f[b'length'], b'p' in f.get(b'attr', b'')) for f in info[b'files']] if b'files' in info \
                else [([top], info[b'length'], False)]
            at = 0
            for parts, length, padding in files:
                first, last = at // size, (at + length - 1) // size
                at += length
                if padding or length <= 0 or last >= len(have) or any(p in ('..', '') for p in parts):
                    continue
                if all(have[i] & 1 for i in range(first, last + 1)):
                    path = os.path.join(download, *parts)
                    if os.path.isfile(path) and os.path.getsize(path) == length:
                        out.append('/'.join(parts))
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError):
            continue
    return sorted(out)


def save(profile_folder, data_dir, translate=lambda path: path):
    """Write what the engine knew, once, while its settings are still there. -> False only when it should have been written and could not."""
    where = os.path.join(str(profile_folder), FILE)
    if os.path.exists(where):
        return True
    values = _settings(data_dir)
    if values is None:
        return False
    folders = [translate(values[k]) if values.get(k) else '' for k in KEYS]
    if not any(folders):
        return True
    torrents = translate(values.get('torrents_path') or 'special://temp/elementum_torrents/')
    record = {'folders': folders, 'finished': _finished_files(torrents, folders[2], translate) if folders[2] else []}
    try:
        os.makedirs(str(profile_folder), exist_ok=True)
        with open(where + '.new', 'w', encoding='utf-8') as handle:      # whole or not at all: a half file would count as written
            json.dump(record, handle)
        file_lock.replace(where + '.new', where)
    except OSError:
        return False
    return True

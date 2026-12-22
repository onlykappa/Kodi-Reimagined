"""Library › Movies / TV Shows: the videos in the signed-in Premiumize cloud ("My Files"), scanned like Google Drive › Kodi Downloads (drivelibrary.py) and shown together with it
(Version 1.1, boards docs/design/premiumize-cloud-mockups.html and download-routing-mockups.html, approved by the owner 2026-12-22).

Whoever is signed in to Premiumize gets their cloud videos in the Library by themselves; someone signed in to Google Drive and Premiumize gets both. Names come from the
release folders and files (drivelibrary.parse), so films and episodes are matched to TMDb the same way as Drive's. The scan is one walk of My Files (a few folder/list calls),
kept in `premiumize-library.json` so a Library page opens at once; the service scans again when the saved list is older than TTL. Playing a file asks Premiumize for its link
at that moment (item/details) through the watch add-on's pm_play route; no link is ever saved. Plain Python: the Premiumize client is the one more_stream builds, so host tests
pass a fake `request`."""
import json
import os
import re
import time
import urllib.parse

import drivelibrary as dl
import more_token

FILE = 'premiumize-library.json'
TTL = 300
MAX_FOLDERS = 150          # folder/list calls in one scan
DEPTH = 4
MIN_MOVIE = 50 * 1024 * 1024   # smaller video files (samples, trailers) are not films
SOURCE = 'premiumize'
ID = 'premiumize'          # the "drive id" of this source, as drivelibrary.listing's second answer
SHOW = 'pm:'               # a show's folder id in listing('tv', folder=...)
ME = 'plugin://plugin.video.kodi.ios.watch/'
GENERIC = ('movie', 'video', 'feature', 'episode', 'film', 'main')
SKIP_FOLDER = re.compile(r'^(?:season\b|s\d+\b|specials?\b|extras?\b|subs?\b|featurettes?\b)', re.I)
ROOT_NAMES = ('kodi downloads', 'movies', 'tv shows', 'downloads', 'my files')


def signed(profile=None):
    try:
        return more_token.has('premiumize', profile)
    except Exception:
        return False


OPTIONS = 'premiumize-options.json'


def shown(profile):
    """The 'Show in Library' switch on the Premiumize cloud page: on unless the person turned it off."""
    try:
        with open(os.path.join(str(profile), OPTIONS), 'r', encoding='utf-8') as handle:
            return json.loads(handle.read()).get('library') is not False
    except (OSError, ValueError, AttributeError, TypeError):
        return True


def set_shown(profile, on):
    where = os.path.join(str(profile), OPTIONS)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        with open(where, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps({'library': bool(on)}))
        return True
    except OSError:
        return False


def play_url(item_id):
    """The Library's play link for one cloud file; pm_play (the watch add-on) asks Premiumize for the real link when it is pressed."""
    return ME + '?' + urllib.parse.urlencode({'action': 'pm_play', 'id': item_id})


def client(profile=None, request=None):
    import more_stream
    kwargs = {'request': request} if request else {}
    return more_stream.Premiumize(profile, **kwargs)


# --- the walk of My Files --------------------------------------------------------------------------------------------------------------------------------------

def scan(api, folders=MAX_FOLDERS, depth=DEPTH):
    """Every video of My Files: [{id, name, size, trail}] (trail = the folder names above it). A folder that cannot be read is skipped; the root must be readable."""
    left = [folders]
    files = []

    def walk(folder_id, trail, level, root=False):
        left[0] -= 1
        path = '/api/folder/list' + ('?id=' + urllib.parse.quote(str(folder_id), safe='') if folder_id else '')
        try:
            data = api.call('GET', path)
        except Exception:
            if root:
                raise
            return
        for item in data.get('content') or []:
            name = str(item.get('name') or '')
            if item.get('type') == 'folder':
                if level > 0 and left[0] > 0 and item.get('id'):
                    walk(item['id'], trail + [name], level - 1)
            elif item.get('id') and dl.is_video(name) and not name.lower().startswith('sample'):
                try:
                    size = int(float(item.get('size') or 0))
                except (TypeError, ValueError):
                    size = 0
                files.append({'id': str(item['id']), 'name': name, 'size': size, 'trail': trail})
    walk(None, [], depth, root=True)
    return files


def folder_items(api, folder_id=''):
    """One folder of My Files for the Browse page: [{'kind': 'folder'|'video', 'id', 'name', 'size'}], folders first, then videos, each in name order. Files that are not videos are left out."""
    path = '/api/folder/list' + ('?id=' + urllib.parse.quote(str(folder_id), safe='') if folder_id else '')
    folders, videos = [], []
    for item in (api.call('GET', path).get('content') or []):
        name = str(item.get('name') or '')
        if not item.get('id'):
            continue
        if item.get('type') == 'folder':
            folders.append({'kind': 'folder', 'id': str(item['id']), 'name': name, 'size': 0})
        elif dl.is_video(name):
            try:
                size = int(float(item.get('size') or 0))
            except (TypeError, ValueError):
                size = 0
            videos.append({'kind': 'video', 'id': str(item['id']), 'name': name, 'size': size})
    key = lambda row: row['name'].lower()
    return sorted(folders, key=key) + sorted(videos, key=key)


# --- names ------------------------------------------------------------------------------------------------------------------------------------------------------

def info_of(file):
    """drivelibrary.parse of the file, with the folders above it filling what a bare name leaves out ('S01E02.mkv' in 'Show.2021.1080p', 'movie.mkv' in 'Film.2023')."""
    info = dl.parse(file['name'])
    bare = (not info['title'] or info['title'].casefold() in GENERIC or re.match(r'^(?:s\d+[ ._-]*e\d+|\d+x\d+)', info['title'], re.I))
    for parent in reversed(file.get('trail') or []):
        if not parent or parent.casefold() in ROOT_NAMES or SKIP_FOLDER.match(parent):
            continue
        folder = dl.parse(parent)
        if bare:
            info['title'] = folder['title']
            bare = False
        if not info['year'] and dl.show_key(folder['title']) == dl.show_key(info['title']):
            info['year'] = folder['year']
        break
    return info


def _grouped(files):
    """{show key: [(file, info)]} for the files named with a season and episode."""
    groups = {}
    for file in files:
        info = info_of(file)
        if info['season'] and info['episode'] and info['title']:
            groups.setdefault(dl.show_key(info['title']), []).append((file, info))
    return groups


def entries(kind, files, folder=None):
    """The Library's entries in drivelibrary's shapes: movies (id = file id), shows (id = 'pm:<key>'), or one show's episodes (id = file id)."""
    if folder:
        key = str(folder)[len(SHOW):] if str(folder).startswith(SHOW) else str(folder)
        group = _grouped(files).get(key) or []
        out = [dict(info, id=file['id'], name=file['name'], show=info['title'], size=file['size']) for file, info in group]
        return sorted(out, key=lambda e: (int(e['season'] or 0), int(e['episode'] or 0), e['name'].lower()))
    if kind == 'movie':
        out = []
        for file in files:
            info = info_of(file)
            if not info['title'] or info['season'] or file['size'] < MIN_MOVIE:
                continue
            out.append(dict(info, id=file['id'], name=file['name'], size=file['size']))
        return sorted(out, key=lambda e: (e['title'].lower(), e['year']))
    out = []
    for key, group in _grouped(files).items():
        first = group[0][1]
        out.append({'title': first['title'], 'year': first['year'], 'id': SHOW + key, 'name': first['title']})
    return sorted(out, key=lambda e: e['title'].lower())


# --- the saved list ---------------------------------------------------------------------------------------------------------------------------------------------

def _path(state_dir):
    return os.path.join(state_dir, FILE)


def held(state_dir):
    data = dl.load_json(_path(state_dir), {})
    return data if isinstance(data, dict) and isinstance(data.get('files'), list) else {}


def refresh(state_dir, profile=None, request=None, now=time.time):
    """Scan My Files and keep the answer; returns the files. Raises when the cloud cannot be read (the old list stays)."""
    files = scan(client(profile or state_dir, request))
    dl.save_json(_path(state_dir), {'time': now(), 'files': files})
    return files


def files_of(state_dir, now=time.time, fresh=False, stale_ok=False, profile=None, request=None):
    """The files of My Files: the saved list while it is younger than TTL (or whatever its age with stale_ok), else a new scan."""
    saved = held(state_dir)
    if saved and not fresh and (stale_ok or now() - float(saved.get('time') or 0) < TTL):
        return saved['files']
    try:
        return refresh(state_dir, profile, request, now)
    except Exception:
        if saved and not fresh:
            return saved['files']      # offline: the last list is better than an empty page
        raise


def listing(kind, state_dir, folder=None, now=time.time, strict=False, fresh=False, stale_ok=False, profile=None, request=None):
    """drivelibrary.listing's twin: (entries, 'premiumize'), or ([], None) when Premiumize is not signed in."""
    profile = profile or state_dir
    if not signed(profile) or not shown(profile):
        return [], None
    return entries(kind, files_of(state_dir, now, fresh, stale_ok, profile, request), folder), ID


def refresh_stale(state_dir, now=time.time, ttl=TTL, profile=None, request=None):
    """The service's part: scan again when the saved list is older than ttl. Returns ['premiumize'] when it did."""
    profile = profile or state_dir
    if not signed(profile) or not shown(profile):
        return []
    saved = held(state_dir)
    if saved and now() - float(saved.get('time') or 0) < ttl:
        return []
    refresh(state_dir, profile, request, now)
    return [SOURCE]


def invalidate(state_dir):
    """Library › Refresh: the saved list is older than any TTL, so the next look scans again."""
    saved = held(state_dir)
    if saved:
        saved['time'] = 0
        dl.save_json(_path(state_dir), saved)


def forget(state_dir):
    """Signing out of Premiumize removes its saved list (the Library shows nothing from it)."""
    try:
        os.unlink(_path(state_dir))
    except OSError:
        pass


def resolve(item_id, profile=None, request=None):
    """The playable link of one cloud file, asked for now (item/details); '' when Premiumize gives none."""
    data = client(profile, request).call('GET', '/api/item/details?id=' + urllib.parse.quote(str(item_id), safe=''))
    return str(data.get('link') or data.get('stream_link') or '')

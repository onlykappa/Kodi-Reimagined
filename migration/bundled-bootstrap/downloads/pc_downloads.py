"""Downloads that go to This PC (Version 1.1 on Windows, 1.5 on the phone as This iPhone; board docs/design/download-routing-mockups.html): the file is fetched from the debrid service's direct link straight into
`Videos\\Kodi Downloads` (the folder Windows already saves peer downloads to, peer_folder.py; the phone, since 1.5: Documents/Kodi Downloads, only while Kodi is running): `Movies\\<Title>.<ext>` and `TV Shows\\<Show>\\<Show> S01E02.<ext>`. Nothing is uploaded and
no PC copy is removed. The job (which release, which title) is kept in `pc-downloads.json` in the profile, so the service, which is always running, does the work even after the Download
card's script has ended; it resumes a half-finished file. A partial file is `<name>.part`, which the Library never lists. Plain Python: the link lookup, the network and the clock are injected."""
import contextlib
import errno
import hashlib
import http.client
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import web_name
from file_lock import exclusive, replace as atomic_replace

import device_words
import download_fallback
from reimagined_words import say, t

NAME = 'pc-downloads.json'
TOP = 'Kodi Downloads'
SECTION = {'movie': 'Movies', 'episode': 'TV Shows'}
VIDEO = ('.mkv', '.mp4', '.avi', '.m4v', '.mov', '.ts', '.wmv', '.webm', '.m2ts', '.mpg', '.mpeg')      # the endings our library reads too (ios_downloaded.VIDEO)
VIDEOS_ID = '{18989B1D-99B5-455B-841C-AB7C74E4DDFC}'      # FOLDERID_Videos (follows a Videos folder the user moved)
DOWNLOADS_ID = '{374DE290-123F-4565-9164-39C4925E467B}'   # FOLDERID_Downloads: Windows' Controlled folder access does not guard it
CHUNK = 1 << 20


def videos_folder(environ=None, known=None):
    """The user's Videos folder: Windows' known folder first, else %USERPROFILE%\\Videos."""
    try:
        found = (known or _known_folder)(VIDEOS_ID)
        if found:
            return found
    except Exception:
        pass
    environ = os.environ if environ is None else environ
    return os.path.join(environ.get('USERPROFILE') or os.path.expanduser('~'), t('Videos'))


def _known_folder(folder_id):
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD), ('Data3', wintypes.WORD), ('Data4', ctypes.c_ubyte * 8)]
    guid = GUID()
    ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(folder_id), ctypes.byref(guid))
    path = ctypes.c_wchar_p()
    ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(path))
    try:
        return path.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(path)


def phone_documents():
    """The phone: the Documents folder Kodi shares with the Files app, else next to Kodi's home (the rule of updates.updates_folder and ios_downloaded.default_completed_folder, so
    the Library already looks here)."""
    import pathlib
    import xbmcvfs
    home = pathlib.Path(xbmcvfs.translatePath('special://home/'))
    return str(next((p for p in (home,) + tuple(home.parents) if p.name == 'Documents'), home.parent))


def default_root(videos=None):
    """Videos\\Kodi Downloads; on the phone, the app's own Kodi Downloads folder."""
    return os.path.join(videos or (videos_folder() if os.name == 'nt' else phone_documents()), TOP)


def on_pc():
    return os.name == 'nt'


def second_root():
    """Downloads\\Kodi Downloads: where downloads go when Windows does not let Kodi save in Videos."""
    try:
        folder = _known_folder(DOWNLOADS_ID)
    except Exception:      # noqa: BLE001
        folder = ''
    return os.path.join(folder or os.path.join(os.environ.get('USERPROFILE') or os.path.expanduser('~'), 'Downloads'), TOP)


def _chosen():
    try:
        import download_route
        return download_route.saved_pc_folder()
    except Exception:      # noqa: BLE001
        return ''


def usable_folder(ask=False, leave=True):
    """-> (folder, folder_check state): where a download is saved now, tried by making a file there. The folder the person chose is never replaced; without one it is Videos\\Kodi Downloads, and
    Downloads\\Kodi Downloads when Windows refuses that. A state other than FINE: neither can. `ask`, `leave`: folder_check.once."""
    import folder_check
    first = _chosen() or default_root()
    state = folder_check.once(first, ask, leave)
    if state != folder_check.REFUSED or _chosen() or not on_pc():
        return first, state
    second = second_root()
    return (second, folder_check.FINE) if folder_check.once(second, ask, leave) == folder_check.FINE else (first, state)


def roots():
    """Every folder this app saves downloads in, the one in use first: a film stays where it was saved when the folder changes."""
    out = []
    for folder in [root()] + ([default_root(), second_root()] if on_pc() else []):
        if folder and os.path.normcase(folder) not in [os.path.normcase(other) for other in out]:
            out.append(folder)
    return out


def rebase(path, base=None):
    """The phone: an app update moves the app's folder, so a kept full path is re-pointed at today's Kodi Downloads."""
    mark = '/' + TOP + '/'
    text = str(path or '')
    if os.name == 'nt' or mark not in text or os.path.exists(text):
        return path
    try:
        return os.path.join(base or default_root(), *text.split(mark, 1)[1].split('/'))
    except Exception:
        return path


def root(videos=None):
    """Where downloads to This PC are saved: the folder chosen on the Where downloads go page (download_route.py keeps it), else Videos\\Kodi Downloads, or the second place when
    Windows refused that one in this run of Kodi. Only a name: nothing is tried here (usable_folder does)."""
    if videos is None:
        chosen = _chosen()
        if chosen:
            return chosen
        return root_unchosen()
    return default_root(videos)


def root_unchosen():
    import folder_check
    if on_pc() and folder_check.refused_before(default_root()) and not folder_check.refused_before(second_root()):
        return second_root()
    return default_root()


def _base_of(job):
    """The folder a half file of this job was saved under, while it can still be used; '' when there is none."""
    part = str(job.get('part') or '')
    if not part or not os.path.isfile(part):
        return ''
    folder = os.path.dirname(part)
    while os.path.basename(folder) not in SECTION.values():
        folder, below = os.path.dirname(folder), folder
        if folder == below:
            return ''
    folder = os.path.dirname(folder)
    import folder_check
    return folder if folder_check.once(folder) == folder_check.FINE else ''


def clean(name):
    """A name Windows accepts as a file or folder name: no \\ / : * ? " < > |, no trailing dot or space, never empty."""
    text = re.sub(r'[\\/:*?"<>|]+', ' ', str(name or '')).strip().rstrip('. ')
    return re.sub(r'\s+', ' ', text) or t('Download')


def ext_of(url, default='.mkv'):
    """The video extension a link's file name ends with, else `default`."""
    path = urllib.parse.unquote(urllib.parse.urlsplit(str(url).split('|', 1)[0]).path)
    ext = os.path.splitext(path)[1].lower()
    return ext if ext in VIDEO else default


def target(kind, title, season='', episode='', ext='.mkv', base=None):
    """Where the finished file goes."""
    base = base or root()
    name = clean(title)
    if kind == 'episode':
        label = '%s S%02dE%02d' % (name, int(season), int(episode)) if str(season).isdigit() and str(episode).isdigit() else name
        return os.path.join(base, SECTION['episode'], name, label + ext)
    return os.path.join(base, SECTION['movie'], name + ext)


# --- the kept jobs -----------------------------------------------------------------------------------------------------------------------------------------------

def _path(profile):
    return os.path.join(str(profile), NAME)


def _read(profile):
    """The list as it is in the file. No file: an empty one. Raises OSError when it cannot be read right now, ValueError when it is broken."""
    try:
        with open(_path(profile), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except FileNotFoundError:
        return {'jobs': []}
    if not (isinstance(data, dict) and isinstance(data.get('jobs'), list)):
        raise ValueError('not a list of downloads')
    data['jobs'] = [job for job in data['jobs'] if isinstance(job, dict)]      # one spoiled entry never hides the others
    for job in data['jobs']:
        for key in ('path', 'part'):
            if job.get(key):
                job[key] = rebase(job[key])
    return data


def load(profile):
    try:
        return _read(profile)
    except (OSError, ValueError):
        return {'jobs': []}


def _save(profile, data):
    """True when the list is in its file; a full disk leaves the old one, and nothing half written beside it."""
    where, tmp = _path(profile), ''
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.pcdl-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        atomic_replace(tmp, where)
        return True
    except OSError:
        if tmp:
            _remove(tmp)
        return False


@contextlib.contextmanager
def changing(profile):
    """`with changing(profile) as data:` read, change and save as one step. Every page and the service are a Python of their own, so the lock is a file: without it the one who saved
    last took the others' downloads out of the list again. Raises OSError when the list cannot be read or saved; it is then as it was. Never one inside another."""
    where = _path(profile)
    os.makedirs(os.path.dirname(where), exist_ok=True)
    with exclusive(where + '.lock'):
        for left in range(20, -1, -1):
            try:
                data = _read(profile)
                break
            except ValueError:      # broken: kept aside, never written over
                atomic_replace(where, where + '.broken')
                data = {'jobs': []}
                break
            except OSError:      # somebody else has it open for a moment
                if not left:
                    raise
                time.sleep(.05)
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before and not _save(profile, data):
            raise OSError(errno.ENOSPC, 'the list of downloads could not be saved')


def _number(value):
    text = str(value or '')
    return str(int(text)) if text.isdigit() else text


def _other_title(one, two):
    """Two titles of one name (a film and its remake), as far as their numbers say."""
    one, two = one or {}, two or {}
    return any(one.get(key) and two.get(key) and str(one[key]) != str(two[key]) for key in ('tmdb', 'imdb'))


def _same(job, kind, title, season, episode, request=None):
    return (job.get('kind'), str(job.get('title')).lower(), _number(job.get('season')), _number(job.get('episode'))) == (kind, str(title).lower(), _number(season), _number(episode)) \
        and not _other_title(job.get('request'), request)


def _file_title(jobs, kind, title, season, episode, request):
    """The name its file gets: the title, or with its year (or a number) when another title in the list already has that file name."""
    place = lambda name, season, episode: target(kind, name, _number(season), _number(episode), base='x').lower()
    used = {place(job.get('file_title') or job.get('title'), job.get('season'), job.get('episode')) for job in jobs
            if job.get('kind') == kind and job.get('status') != 'gone' and not _same(job, kind, title, season, episode, request)}
    year = str((request or {}).get('year') or '')
    names = [title] + (['%s (%s)' % (title, year)] if year else []) + ['%s (%d)' % (title, n) for n in range(2, 99)]
    return next((name for name in names if place(name, season, episode) not in used), title)


def full(job):
    """Paused because the phone was full."""
    return job.get('status') == 'paused' and job.get('error') == ROOM


def add(profile, item, request, kind, title, season='', episode='', now=None, service=''):
    """Queue one download to This PC. The same title (or episode) already queued, working, paused or done is not queued twice. `service` is the debrid service the link comes from
    (its name, e.g. 'Real-Debrid'), kept for the Transfers page. Returns the job.
    Raises OSError when the list cannot be saved: then nothing is queued."""
    now = time.time() if now is None else now
    auto = bool((request or {}).get('auto'))      # nobody tapped it (own_download.quiet_one): on a phone it waits for Wi-Fi
    if auto:
        request = {k: v for k, v in request.items() if k != 'auto'}
    alternates = item.get('alternates') if isinstance(item, dict) else None
    if alternates is not None:                 # own_download: the next-best sources, kept small on the job (download_fallback)
        item = {k: v for k, v in item.items() if k != 'alternates'}
    with changing(profile) as data:
        data['jobs'] = [job for job in data['jobs'] if not (full(job) and _same(job, kind, title, season, episode, request))]      # asked again: a new try, which finds the half file
        for job in data['jobs']:
            if _same(job, kind, title, season, episode, request) and job.get('status') in ('queued', 'working', 'paused', 'done'):
                if job.get('status') == 'done' and not (job.get('path') and os.path.isfile(job['path'])):
                    job['status'] = 'gone'             # the saved file was moved or deleted: asking for it again downloads it again, it is not "already here"
                    continue
                if not auto:
                    job.pop('auto', None)      # asked for by hand now
                return dict(job, duplicate=True)
        job = {'id': '%d-%s' % (now * 1000, uuid.uuid4().hex[:8]), 'status': 'queued', 'kind': kind, 'title': title, 'season': '' if season is None else str(season), 'episode': '' if episode is None else str(episode),
               'item': item, 'request': request, 'at': now, 'percent': 0, 'destination': 'pc', 'service': str(service or ''), 'poster': str((request or {}).get('poster') or '')}
        name = _file_title(data['jobs'], kind, title, season, episode, request)
        if name != title:
            job['file_title'] = name
        if auto:
            job['auto'] = True
        if isinstance(alternates, list):
            job['alternates'], job['source'] = list(alternates), 1
        data['jobs'].append(job)
        over = [old for old in data['jobs'] if old.get('status') not in ('queued', 'working', 'paused')][:-60]      # finished ones are only kept for the duplicate check and the history
        data['jobs'] = [old for old in data['jobs'] if not any(old is gone for gone in over)]
        return dict(job)


def update(profile, job_id, only=None, **fields):
    """Changes one download. `only`: just while its status is one of these (somebody may have pressed Cancel in between). -> True when it was changed and kept."""
    try:
        with changing(profile) as data:
            job = next((job for job in data['jobs'] if job.get('id') == job_id), None)
            if job is None or (only and job.get('status') not in only):
                return False
            job.update(fields)
        return True
    except OSError:      # a full disk: the download itself goes on, the list says so later
        return False


LONGEST_WAIT = 7 * 86400


def _n(value):
    """A number out of the list; one that is damaged is 0 and stops nobody else."""
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return value if 0 <= value < 1e15 else 0.0


def waits(job, now=None):
    """Until when the site asked this download to wait (a time), or 0. Others go first meanwhile."""
    until, now = _n(job.get('not_before')), time.time() if now is None else now
    return until if job.get('status') == 'queued' and now < until < now + LONGEST_WAIT else 0


def _phone():
    return os.name != 'nt'


def on_mobile():
    """A phone on mobile data (never Windows)."""
    if not _phone():
        return False
    try:
        import cache_tune
        return bool(cache_tune.on_mobile())
    except Exception:
        return False


def for_wifi(job, mobile=on_mobile):
    """An automatic download that waits because the phone is on mobile data. A tap on Resume, Start now or Try again makes it an ordinary one."""
    return bool(job.get('auto')) and job.get('status') in ('queued', 'working') and mobile()


def next_job(profile, now=None):
    for job in load(profile)['jobs']:
        if job.get('status') == 'queued' and not waits(job, now) and not for_wifi(job):
            return job
    return None


def get(profile, job_id):
    for job in load(profile)['jobs']:
        if job.get('id') == job_id:
            return job
    return None


def status_of(profile, job_id):
    """The job's status in the file ('cancelled' when it is not there any more)."""
    job = get(profile, job_id)
    return job.get('status') if job else 'cancelled'


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _drop_part(job):
    part = job.get('part')
    if part:
        _remove(part)
        _remove(_note_path(part))


def pause(profile, job_id):
    """Stop a queued or running download and keep its `.part` file (the downloader resumes from it). The loop in the service sees the status change within a second."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('queued', 'working'):
        return False
    return update(profile, job_id, ('queued', 'working'), status='paused', rate=0)


def resume(profile, job_id):
    """A paused download goes back in the line (and carries on from its `.part` file)."""
    job = get(profile, job_id)
    if not job or job.get('status') != 'paused':
        return False
    return update(profile, job_id, ('paused',), status='queued', error='', auto=False)


def cancel(profile, job_id, now=None):
    """Stop for good: the `.part` file is deleted. A job that is not finished (queued, paused or running) becomes 'cancelled' (History offers Retry)."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('queued', 'working', 'paused'):
        return False
    if not update(profile, job_id, ('queued', 'working', 'paused'), status='cancelled', rate=0, ended=time.time() if now is None else now):
        return False
    _drop_part(job)          # a running download stops on its next block and removes the file again (run_one)
    return True


def retry(profile, job_id):
    """A failed or cancelled download is queued again."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('failed', 'cancelled'):
        return False
    import folder_check
    folder_check.forget()      # Kodi may have been allowed in Windows Security meanwhile
    return update(profile, job_id, ('failed', 'cancelled'), status='queued', percent=0, sent=0, rate=0, error='', fresh=0, drops=0, drop_at=0, auto=False)


def remove(profile, job_id):
    """A failed download leaves the list and its half file goes. History still offers Retry."""
    job = get(profile, job_id)
    if not job or job.get('status') != 'failed' or not update(profile, job_id, ('failed',), status='cancelled'):
        return False
    part = os.path.normcase(job.get('part') or '')
    for other in load(profile)['jobs']:      # a newer try of the same title goes on with this half file (one that has not started yet names none): it stays
        if other.get('id') != job_id and other.get('status') in ('queued', 'working', 'paused'):
            theirs = os.path.normcase(other.get('part') or '')
            if theirs == part if theirs else _same(other, job.get('kind'), job.get('title'), job.get('season'), job.get('episode'), job.get('request')):
                return True
    _drop_part(job)
    return True


def start_now(profile, job_id):
    """A waiting (queued or paused) download goes first; one that is running steps aside to the line (its `.part` file is kept) and carries on after it."""
    try:
        with changing(profile) as data:
            target = next((j for j in data['jobs'] if j.get('id') == job_id and j.get('status') in ('queued', 'paused')), None)
            if target is None:
                return False
            for job in data['jobs']:
                if job.get('status') == 'working':
                    job['status'] = 'queued'
            target.update(status='queued', error='', auto=False)
            data['jobs'].remove(target)
            data['jobs'].insert(0, target)
        return True
    except OSError:
        return False


def recover(profile):
    """At start-up a job that was working when the app closed is queued again (its .part file is resumed)."""
    changed = False
    try:
        with changing(profile) as data:
            for job in data['jobs']:
                broke = bool(job.pop('broke', None)) and job.get('status') == 'queued'      # it was running when Kodi closed in good order
                if job.get('status') == 'working':
                    job['status'] = 'queued'
                    changed = broke = True
                if broke or job.get('carried'):
                    job['carried'], changed = broke, True      # it goes on after this start (the phone's page says so)
    except OSError:
        return False
    return changed


# --- the download ------------------------------------------------------------------------------------------------------------------------------------------

def _open(url, headers=None, start=0):
    request = web_name.request(url, headers=dict(headers or {}, **({'Range': 'bytes=%d-' % start} if start else {})))
    return urllib.request.urlopen(request, timeout=60)


def split_link(link):
    """('https://...', {headers}) from a link that may carry '|Header=value&...' after it."""
    url, _, extra = str(link).partition('|')
    return url, dict(urllib.parse.parse_qsl(extra, keep_blank_values=True)) if extra else {}


SPARE = 500 * 1024 * 1024      # this much stays free
HEAD = 256 * 1024              # a hosted file is judged on its first bytes, before the rest is fetched
WAIT = 900                     # seconds, when a site says "slow down" and not for how long
LOOK = 64 * CHUNK              # and looks again after this much was written: a server may not say the size, and something else may fill the phone meanwhile
ROOM = 'room'                  # a paused job's `error` when the disk was full (nobody pressed Pause)
DROPS = 5                      # on any device (Windows too, for a debrid file, since 2026-12-31): how many times in a row a cut connection is carried on from the .part file


def no_room(folder, need, usage=None):
    """True when `need` more bytes would leave less than SPARE free (Windows was not checked before 2026-12-30: a download filled the disk and then failed)."""
    if need <= 0:
        return False
    try:
        import shutil
        return (usage or shutil.disk_usage)(folder).free < need + SPARE
    except OSError:
        return False


CF = '/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation'


def no_backup(path, load=None):
    """The phone: put iOS's "exclude from backup" mark (NSURLIsExcludedFromBackupKey) on a folder or file, so films that can be downloaded again do not fill iCloud. Through the
    system's CoreFoundation with ctypes (no native code of ours). False when there is no such system (Windows, Android, host tests) or iOS says no."""
    if os.name == 'nt' or not path or not os.path.exists(path):
        return False
    try:
        import ctypes
        cf = (load or ctypes.CDLL)(CF)
        create = cf.CFURLCreateFromFileSystemRepresentation
        create.restype, create.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_ubyte]
        mark = cf.CFURLSetResourcePropertyForKey
        mark.restype, mark.argtypes = ctypes.c_ubyte, [ctypes.c_void_p] * 4
        cf.CFRelease.restype, cf.CFRelease.argtypes = None, [ctypes.c_void_p]
        key = ctypes.c_void_p.in_dll(cf, 'kCFURLIsExcludedFromBackupKey')
        yes = ctypes.c_void_p.in_dll(cf, 'kCFBooleanTrue')
        name = os.fsencode(path)
        url = create(None, name, len(name), 1 if os.path.isdir(path) else 0)
        if not url:
            return False
        try:
            return bool(mark(url, key, yes, None))
        finally:
            cf.CFRelease(url)
    except Exception:      # a mark that cannot be set never stops a download
        return False


def top_of(path):
    """The Kodi Downloads folder a saved file sits in, or its own folder."""
    head = os.path.dirname(path)
    while head and os.path.basename(head) != TOP and os.path.dirname(head) != head:
        head = os.path.dirname(head)
    return head if os.path.basename(head) == TOP else os.path.dirname(path)


def local(error):
    """A folder or file on this device said no (not there, no right to write, a file in its place): never the line. Python names the file in such an error, and only there.
    One that another program holds for a moment (32, 33: a virus scanner) is simply tried again."""
    return isinstance(error, OSError) and getattr(error, 'winerror', None) not in (32, 33) and not isinstance(error, urllib.error.URLError) and getattr(error, 'filename', None) is not None


def told(error):
    """What went wrong, for the log: the kind, its number and our own fixed words, never an address, a folder or a title."""
    if isinstance(error, SourcesFailed) and error.args and isinstance(error.args[0], BaseException):
        error = error.args[0]
    out = [type(error).__name__]
    number = getattr(error, 'code', None) or getattr(error, 'winerror', None) or getattr(error, 'errno', None)
    if number:
        out.append(str(number))
    if isinstance(error, urllib.error.URLError) and not isinstance(error, urllib.error.HTTPError):
        import hosted_sources
        out.append(hosted_sources.reason_of(error))
    elif not local(error) and not isinstance(error, urllib.error.HTTPError) and not re.search(r'[/\\\\]', str(error)):
        out.append(str(error)[:120])
    return ' '.join(x for x in out if x)


def dropped(error):
    """A cut connection (iOS stops an app that is not on screen), not an answer from the server or a full disk."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code >= 500
    if getattr(error, 'errno', None) == errno.ENOSPC or local(error):
        return False
    return isinstance(error, (OSError, http.client.HTTPException))


def source_of(item):
    """Which source a job's item is, without its link (a debrid service gives a new link each time)."""
    item = item if isinstance(item, dict) else {'item': str(item)}
    if item.get('hosted'):      # its link and headers change with every ask
        item = {key: item.get(key) for key in ('hosted', 'site', 'name', 'bytes')}
    return str(item.get('torrent_hash') or '').lower() or hashlib.sha256(json.dumps(item, sort_keys=True, default=str).encode('utf-8')).hexdigest()


def _note_path(part):
    return part + '.json'


def _note(part):
    """What is known of a half file: {'source', 'size' of the whole file, 'etag'}. {} when nothing is (a half file from an older version has no note)."""
    try:
        with open(_note_path(part), 'r', encoding='utf-8') as handle:
            note = json.loads(handle.read())
        return note if isinstance(note, dict) and isinstance(note.get('size'), int) and note['size'] > 0 else {}
    except (OSError, ValueError):
        return {}


def _write_note(part, source, size, etag):
    """Without a size there is no telling later whether it is the same file, so no note. A note that cannot be written only means starting again."""
    if size:
        try:
            with open(_note_path(part), 'w', encoding='utf-8') as handle:
                handle.write(json.dumps({'source': source, 'size': size, 'etag': etag}))
        except OSError:
            _remove(_note_path(part))


def _etag(response):
    return str(response.headers.get('ETag') or '')


def _whole(response, start):
    """The size of the whole file, from an answer that begins at `start` and goes to the end; 0 when the server does not say, or sends another piece than asked."""
    said = re.match(r'\s*bytes\s+(\d+)-(\d+)/(\d+)', str(response.headers.get('Content-Range') or ''))
    if said:
        first, last, size = (int(number) for number in said.groups())
        return size if first == start and last == size - 1 else 0
    if start or getattr(response, 'status', 200) == 206:
        return 0
    try:
        return max(0, int(response.headers.get('Content-Length') or 0))
    except (TypeError, ValueError):
        return 0


def _page(head, kind):
    """A web page (sign in, too many requests, a check for robots) or an error in words, where the film should be. A video has a zero byte early on, words have none."""
    head = head[:512]
    return b'\0' not in head and (head.lstrip(b'\xef\xbb\xbf \t\r\n')[:1] in (b'<', b'{') or bool(re.match(r'(text/html|application/(json|xml|xhtml))', str(kind or '').strip().lower())))


OVERLAP = 1 << 16      # bytes of a half file that are fetched again and compared: two files are never glued together


def save(link, path, open_url=_open, progress=None, cancel=None, source='', judge=None, last=None):
    """Download `link` to `path` (through `path`.part) and return the size. `progress(done, total)`; `cancel()` true stops with a Canceled. A half file is carried on only when its
    note names the same `source`, the server's file has the same size, and the last bytes of the half file are the same there (a fresh link of the same file may have another ETag);
    else it starts again: two files are never mixed. A web page, a part nobody asked for, nothing at all or more than was said is not the film.
    `judge(first bytes, size, last bytes)` raises WrongFile when this is not the film (a hosted file); it is asked before the file is fetched. Such a file must also name its size.
    `last()` true: stopped in the last moment, asked right before the file gets its name."""
    url, headers = split_link(link)
    part = path + '.part'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    no_backup(top_of(path))
    held = os.path.getsize(part) if os.path.isfile(part) else 0
    note = _note(part) if held else {}
    have = held if note and note.get('source') == source and held <= note['size'] else 0
    stopped = lambda: bool((cancel and cancel()) or (last and last()))
    if have and have == note['size']:                # all of it is here; only its name was missing
        if stopped():
            raise Canceled('stopped')
        return _finish(part, path, have)
    start = have - min(OVERLAP, max(1, have // 2)) if have else 0
    try:
        response = open_url(url, headers, start)
    except urllib.error.HTTPError as error:
        if not have or error.code != 416:
            raise
        error.close()                                # "there is no more": the server's file is shorter than the half one
        have = start = 0
        response = open_url(url, headers, 0)
    close = lambda: getattr(response, 'close', lambda: None)()
    try:
        if have and getattr(response, 'status', 200) != 206:
            have = start = 0                         # the server sent the whole file again
        elif have:
            again = _exactly(response, have - start) if _whole(response, start) == note['size'] else None
            if again is not None and len(again) < have - start:
                raise IOError('The line broke.')
            with open(part, 'rb') as handle:
                handle.seek(start)
                same = again is not None and handle.read(have - start) == again
            if not same:                             # another file than the half one: from the beginning
                close()
                have = start = 0
                response = open_url(url, headers, 0)
        total = note['size'] if have else _whole(response, 0)
        if not have and not total and getattr(response, 'status', 200) == 206:
            raise IOError('The server sent a part of the file only.')
        if judge and not total:
            raise WrongFile('no size')
        block = b'' if have else response.read(CHUNK)
        if not have:                                 # looked at before anything that is here is touched
            while judge and block and len(block) < min(HEAD, total):
                more = response.read(HEAD - len(block))
                if not more:
                    break
                block += more
            if not block:
                raise IOError('The server sent nothing.')
            if _page(block, response.headers.get('Content-Type')):
                raise WrongFile('a web page')
            if judge:
                judge(block, total, _tail(open_url, url, headers, total) if block[4:8] == b'ftyp' and b'mvhd' not in block else b'')
        done = looked = have
        if total and no_room(os.path.dirname(path), total - held):      # what is held is carried on or written over
            full_ = OSError(errno.ENOSPC, t(device_words.here('Not enough free space on this PC.')))
            full_.total = total      # progress() has said nothing yet: how much must be freed (needs)
            raise full_
        if not have:
            _remove(_note_path(part))                # the old note, then the old bytes, then the new note: a stop in between only means starting again
            open(part, 'wb').close()
            _write_note(part, source, total, _etag(response))
        with open(part, 'ab') as handle:
            while True:
                if cancel and cancel():
                    raise Canceled('stopped')
                block = block or response.read(CHUNK)
                if not block:
                    break
                handle.write(block)
                done += len(block)
                block = b''
                if done - looked >= LOOK:
                    looked = done
                    if no_room(os.path.dirname(path), CHUNK):
                        raise OSError(errno.ENOSPC, t(device_words.here('Not enough free space on this PC.')))
                if progress:
                    progress(done, total)
    finally:
        close()
    if total and done < total:
        raise IOError('The download stopped early (%d of %d bytes).' % (done, total))
    if total and done > total:
        _drop_part({'part': part})
        raise IOError('More came than the server had said (%d of %d bytes).' % (done, total))
    if not total and _more(open_url, url, headers, done):
        raise IOError('The download stopped early (%d bytes).' % done)
    if stopped():
        raise Canceled('stopped')
    return _finish(part, path, done)


def _exactly(response, count):
    data = b''
    while len(data) < count:
        more = response.read(count - len(data))
        if not more:
            break
        data += more
    return data


def _more(open_url, url, headers, done):
    """The server never named a size: has it more than this? Only a clear yes counts (416 is a clear no, and a server that knows no Range cannot say)."""
    try:
        response = open_url(url, headers, done)
        try:
            return getattr(response, 'status', 200) == 206 and bool(response.read(1))
        finally:
            getattr(response, 'close', lambda: None)()
    except Exception:      # noqa: BLE001
        return False


def _tail(open_url, url, headers, total):
    """The last bytes of an MP4 whose length stands at its end; b'' when the server will not say."""
    try:
        response = open_url(url, headers, max(0, total - 4 * CHUNK))
        try:
            return response.read(4 * CHUNK) if getattr(response, 'status', 200) == 206 else b''
        finally:
            getattr(response, 'close', lambda: None)()
    except Exception:      # noqa: BLE001 - an unknown length says nothing against the file
        return b''


def _finish(part, path, size):
    atomic_replace(part, path)
    _remove(_note_path(part))
    no_backup(path)
    return size


class Canceled(Exception):
    pass


class WrongFile(Exception):
    """Not the film: a web page; for a hosted file also another length, or no size."""


class Waits(Exception):
    """The site asked for a wait: `until` (a time). It is not asked before that."""
    def __init__(self, until):
        Exception.__init__(self, 'waits')
        self.until = until


def wait_of(error, now=None):
    """Until when a site's own "too many" (429, or 503 with a time) asks us to wait, or 0."""
    if not isinstance(error, urllib.error.HTTPError) or error.code not in (429, 503):
        return 0
    import stremio_source
    seconds = stremio_source.retry_after({'retry-after': error.headers.get('Retry-After')} if error.headers else {})
    if not seconds and error.code == 503:
        return 0
    return (time.time() if now is None else now) + (seconds or WAIT)


GONE = (401, 403, 404, 410)      # what a link that ran out says


class SourcesFailed(Exception):
    """Every source tried for a download failed."""


def label(job):
    s, e = job.get('season'), job.get('episode')
    return '%s%s' % (job.get('title') or t('Download'), ' \u00b7 S%02d E%02d' % (int(s), int(e)) if str(s).isdigit() and str(e).isdigit() else '')


def run_one(profile, job, resolve, open_url=_open, notify=None, base=None, cancel=None, judge=None, log=None):
    """Do one queued job: ask the service for the direct link (`resolve(item, request)`), save it, say so. Returns the status it ended with ('done' or 'failed').
    A hosted item (`item['hosted']`) is judged by `judge(request)(first bytes, size, last bytes)`, waits when its site says so ('waiting'), and gives way to the next file when it is dead."""
    notify = notify or (lambda head, text: None)
    hosted = bool(isinstance(job.get('item'), dict) and job['item'].get('hosted'))
    if not update(profile, job['id'], ('queued', 'working'), status='working', percent=0, started=time.time(), not_before=0):      # paused or cancelled in the same moment, or a list that cannot be saved
        return status_of(profile, job['id'])
    checked = [0.0, False]
    at = ['link']

    def note(error):
        """One line for every try that ended badly: where, why, and which file it was."""
        if log and not isinstance(error, Canceled):
            now_job = get(profile, job['id']) or {}
            log('PC download: %s failed at %s: %s (%s, file %d of %d, %d of %d bytes, dropped before %d)' % (
                'hosted file' if hosted else 'file', at[0], told(error), job['item'].get('site') or 'debrid' if isinstance(job.get('item'), dict) else 'debrid', _n(job.get('source')) or 1,
                (_n(job.get('source')) or 1) + len(job.get('alternates') or []), _n(now_job.get('sent')), _n(job['item'].get('bytes') if hosted else now_job.get('total')), _n(now_job.get('drops'))))

    def failed(why, head, text):
        now_status = end('failed', error=why, ended=time.time(), reason=(text % '').strip(' :'))
        if now_status == 'failed':
            notify(t(head), text % label(job))
        return now_status

    def no_folder(state):
        return failed('folder', device_words.here("Couldn't save to this PC"), '%s: ' + folder_check.words(state, where).replace('%', '%%'))

    def end(status, **fields):
        """How this turn ended, unless somebody paused or cancelled it (that stays, and a cancelled one leaves no half file). -> the status it has now."""
        if update(profile, job['id'], ('working',), status=status, **fields):
            return status
        now_status = status_of(profile, job['id'])
        if now_status == 'cancelled':
            _drop_part(get(profile, job['id']) or {})
        return now_status

    def stop(at_once=False):
        """The app is closing, or the page paused / cancelled / moved this one back in the line (checked about once a second)."""
        if cancel and cancel():
            return True
        now = time.time()
        if at_once or now - checked[0] >= 1.0:
            checked[0] = now
            checked[1] = status_of(profile, job['id']) != 'working'
        return checked[1]
    import folder_check
    held_in = '' if base else _base_of(job)
    where, state = (base, folder_check.look(base)) if base else (held_in, folder_check.FINE) if held_in else usable_folder()      # before any site is asked
    if state:
        if log:
            log('PC download: not started, the folder is %s' % state)
        return no_folder(state)
    try:
        link = None
        while True:
            try:
                asked = job['item'].get('url') if hosted else None
                link = resolve(job['item'], job['request'])
                if not link:
                    raise ValueError('The service did not give a link.')
                if hosted and job['item'].get('url') != asked:      # a new search found another file: kept, and searched for once (`fresh`)
                    update(profile, job['id'], item=job['item'], fresh=1)
                break
            except Exception as error:
                # A source the service could not fetch (failed, or 120 s without moving: integrated_stream.resolve has already taken it off the account) is replaced by the next-best one:
                # same quality first, then the next quality down, up to download_fallback.TOTAL in all. Closing the app or pausing never counts as a dead source.
                if isinstance(error, Waits) or (hosted and dropped(error)) or local(error) or stop() or not download_fallback.enabled(job):
                    raise
                if job.get('alternates'):      # the last one is told where the download ends
                    note(error)
                nxt = download_fallback.advance(job)
                if nxt is None:
                    raise SourcesFailed(error)
                job['item'] = dict(job['item'], **nxt)
                update(profile, job['id'], item=job['item'], asked=job.get('asked'), alternates=job['alternates'], source=job['source'], fetch=None, error='')
                notify(download_fallback.trying(job), label(job))
        path = target(job['kind'], job.get('file_title') or job['title'], job.get('season'), job.get('episode'), ext_of(link, ext_of(job['item'].get('name') or '') if hosted else '.mkv'), where)
        at[0] = 'save'
        before = (get(profile, job['id']) or {}).get('part') or ''
        if before and before != path + '.part' and os.path.isfile(before):      # a fresh link may end in another way than the one before
            if os.path.dirname(before) == os.path.dirname(path) and _note(before).get('source') == source_of(job['item']):
                path = before[:-len('.part')]
            else:
                _drop_part({'part': before})
        if not base and not os.path.isfile(path) and not os.path.isfile(path + '.part'):      # saved before, in another of our folders
            others = [os.path.join(place, os.path.relpath(path, where)) for place in roots() if os.path.normcase(place) != os.path.normcase(where)]
            path = next((other for other in others if os.path.isfile(other) and os.path.getsize(other) > 0), path)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            now_status = end('done', percent=100, path=path, ended=time.time(), size=os.path.getsize(path))
            if now_status == 'done':
                notify(t(device_words.here('Already on this PC')), label(job))
            return now_status
        mark = [time.time(), 0, 0.0]               # when, bytes then, bytes per second (smoothed)

        def progress(done, total):
            now = time.time()
            if not mark[1]:
                mark[1] = done
            if now - mark[0] >= 1.0:
                rate = (done - mark[1]) / (now - mark[0])
                mark[2] = rate if not mark[2] else mark[2] * 0.6 + rate * 0.4
                mark[0], mark[1] = now, done
                update(profile, job['id'], percent=int(done * 100 // total) if total else 0, sent=done, total=total, rate=int(mark[2]))
        update(profile, job['id'], part=path + '.part')
        save(link, path, open_url, progress, stop, source_of(job['item']), judge(job['request']) if hosted and judge else None, last=lambda: stop(True))
    except Canceled:
        now_status = end('queued')            # the app closed: it carries on from the .part file
        if now_status != 'queued':
            update(profile, job['id'], rate=0)
        return now_status                     # 'paused', 'cancelled' or 'queued' (also moved back by Start now)
    except SourcesFailed as error:
        note(error)
        return failed(download_fallback.FAILED_TEXT, download_fallback.FAILED_HEAD, t('%s: Choose another source.'))
    except Exception as error:
        note(error)
        until = error.until if isinstance(error, Waits) else wait_of(error)
        if until:
            now_status = end('queued', not_before=until, rate=0)
            return 'waiting' if now_status == 'queued' else now_status
        now_job = get(profile, job['id']) or {}
        if dropped(error):
            sent = float(now_job.get('sent') or 0)
            drops = 1 if sent > float(now_job.get('drop_at') or 0) else int(now_job.get('drops') or 0) + 1
            if drops <= DROPS:
                return end('queued', drops=drops, drop_at=sent, rate=0)
        if not hosted and not now_job.get('fresh') and (isinstance(error, WrongFile) or getattr(error, 'code', None) in GONE):      # its link ran out: the service gives a new one, once
            return end('queued', fresh=1, rate=0)
        try:
            held = os.path.getsize(now_job.get('part') or '')
        except OSError:
            held = 0
        # The line stayed away, or the server is down for a while and there is no other file: what is here is kept for Try again.
        half = held > 0 and dropped(error) and not (isinstance(error, urllib.error.HTTPError) and job.get('alternates'))
        if hosted and not half and getattr(error, 'errno', None) != errno.ENOSPC and not local(error):      # dead, refused or not the film: its half file is worth nothing, the next file has its turn
            _drop_part(now_job)
            nxt = download_fallback.advance(job)
            if nxt is not None:
                now_status = end('queued', item=dict(job['item'], **nxt), asked=job.get('asked'), alternates=job['alternates'], source=job['source'], percent=0, sent=0, total=0, rate=0, drops=0, drop_at=0)
                return 'next' if now_status == 'queued' else now_status
            if getattr(error, 'code', None) in GONE and not now_job.get('fresh'):      # the last file: its host answers the look at one byte and refuses the file (HOME PC, 2026-12-31: one episode of a season)
                now_status = end('queued', item=dict(job['item'], url=''), fresh=1, percent=0, sent=0, total=0, rate=0, drops=0, drop_at=0)      # no link: hosted_download searches once more
                return 'next' if now_status == 'queued' else now_status
            return failed(download_fallback.FAILED_TEXT, download_fallback.FAILED_HEAD, t('%s: Choose another source.'))
        if getattr(error, 'errno', None) == errno.ENOSPC:
            now_status = end('paused', error=ROOM, rate=0, total=getattr(error, 'total', 0) or now_job.get('total') or 0)      # the half file stays, and SPARE keeps the device usable
            if now_status == 'paused' and full(get(profile, job['id']) or {}):
                notify(t(device_words.here("Couldn't save to this PC")), '%s: %s' % (label(job), t(device_words.here('Not enough free space on this PC.'))))
            return now_status
        state = folder_check.look(where) if local(error) else ''      # it went away meanwhile
        if state:
            return no_folder(state)
        import diagnostics
        why = say(diagnostics.redact(error)) or type(error).__name__      # never a link: it can carry the service's key
        return failed(type(error).__name__, device_words.here("Couldn't save to this PC"), '%s: ' + why.replace('%', '%%'))
    started = float((get(profile, job['id']) or {}).get('started') or time.time())
    ended = time.time()
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    now_status = end('done', percent=100, path=path, ended=ended, size=size, rate=0, avg=int(size / max(1.0, ended - started)) if size else 0,
                     **({'item': dict(job['item'], url='', headers={}), 'alternates': []} if hosted else {}))      # its link is of no more use
    if now_status == 'done':
        less = download_fallback.lower(job)      # a lower quality than was asked for is told, with its size
        name = ' \u00b7 '.join([label(job)] + ([less, _mb(size)] if less else []))
        if on_pc() and not base and where not in (default_root(), _chosen()):      # not where people look for it: the notice names the folder
            import download_route
            notify(t(device_words.here('Saved to this PC')), '%s \u00b7 %s' % (name, download_route.short_path(where)))
        else:
            notify(t(device_words.here('Saved to this PC')), t('%s \u00b7 in Library') % name)
    elif now_status == 'cancelled':
        _remove(path)
    return now_status


def _mb(n):
    n = float(n or 0)
    return '%.1f GB' % (n / 1024 ** 3) if n >= 1024 ** 3 else '%d MB' % (n // 1024 ** 2)


def _half(job):
    """Bytes of a job's half file here."""
    try:
        return os.path.getsize(job.get('part') or '')
    except OSError:
        return 0


def needs(job, usage=None):
    """How many bytes must be freed before a download that stopped for lack of room can go on, SPARE included. 0: not known, or there is room now."""
    total = _n(job.get('total'))
    if total <= 0:
        return 0
    try:
        import shutil
        free = (usage or shutil.disk_usage)(os.path.dirname(job.get('part') or '') or root()).free
    except OSError:
        return 0
    return max(0, int(total - _half(job) + SPARE - free))


def _phone_facts(job):
    """What only the phone's Transfers page draws (transfers_page.phone, board mobile-15): why a job waits, and that it went on after a restart."""
    out = {}
    if full(job):
        out.update(hold='room', needs=needs(job))
    elif for_wifi(job):
        out.update(hold='wifi')
    elif job.get('status') == 'queued' and int(job.get('drops') or 0) > 0:
        out.update(hold='connection')      # the line broke; it is in the line again
    if job.get('carried') and job.get('status') == 'working':
        out['carried'] = True
    return out


FAILED_SHOWN = 24 * 3600      # after a day a failed download is only in History


def failed_rows(profile, now=None):
    """The failed downloads the phone's Transfers page keeps in its list, newest first, in the shape of the status model's jobs."""
    now = time.time() if now is None else now
    out = []
    for job in load(profile)['jobs']:
        if job.get('status') != 'failed' or now - _n(job.get('ended')) > FAILED_SHOWN:
            continue
        reason = str(job.get('reason') or t("couldn't finish"))
        out.append({'kind': 'down', 'id': 'pc:' + str(job.get('id')), 'title': label(job), 'name': label(job), 'state': 'failed', 'failed': True, 'reason': reason, 'line': reason, 'step': reason,
                    'tried': max(1, int(_n(job.get('source')) or 1)), 'kept': _half(job) > 0, 'pct': int(min(100, _n(job.get('percent')))), 'sent': _n(job.get('sent')), 'total': _n(job.get('total')),
                    'rate': 0.0, 'eta_s': 0, 'dest': 'pc', 'service': str(job.get('service') or ''), 'poster': str(job.get('poster') or ''), 'can_pause': True, 'ended': _n(job.get('ended')),
                    'tint': 'FFFF6961', 'tint_now': 'FFFF6961'})
    out.sort(key=lambda row: -row['ended'])
    return out


def active_rows(profile):
    """Queued and working jobs in the shape notices.downloads() gives torrents, so Library status, the bell and the Notification centre draw them with percent, size and speed."""
    out = []
    for job in load(profile)['jobs']:
        if job.get('status') not in ('queued', 'working', 'paused'):
            continue
        working = job.get('status') == 'working'
        paused = job.get('status') == 'paused'
        sent, total, rate = _n(job.get('sent')), _n(job.get('total')), _n(job.get('rate'))
        percent = int(min(100, _n(job.get('percent'))))
        eta = (total - sent) / rate if rate > 0 and total > sent else 0
        if paused:
            line, speed = t('Paused \u00b7 %s of %s') % (_mb(sent), _mb(total)) if total else t('Paused'), ''
            rate, eta = 0.0, 0
            if full(job):
                line = '%s \u00b7 %s' % (t('Paused'), t(device_words.here('Not enough free space on this PC.')))
        elif waits(job):
            line, speed = t(device_words.here('Asked this PC to wait until %s')) % time.strftime('%H:%M', time.localtime(waits(job))), ''
        elif not working and for_wifi(job):
            line, speed = t('Paused \u00b7 waiting for Wi-Fi'), ''
        elif not working:
            line, speed = download_fallback.words(job, t(device_words.here('Waiting to save to This PC'))), ''
        elif total:
            line = '%d%%  \u00b7  ' % percent + t('%s of %s') % (_mb(sent), _mb(total))
            speed = '%.1f MB/s%s' % (rate / 1024 ** 2, '  \u00b7  ' + t('%d min left') % max(1, int(eta // 60)) if eta >= 60 else '  \u00b7  ' + t('under a minute left') if eta > 0 else '') if rate > 0 else t('Starting\u2026')
        else:
            line, speed = (t('%s is fetching it \u00b7 %d%%') % (job.get('fetch_service') or t('The service'), int(job['fetch'])) if job.get('fetch') is not None else t('Finding the file\u2026')), ''
            if job.get('fetch') is not None:
                percent = int(job['fetch'])
            if download_fallback.trying(job):      # "Trying another source (2 of 3)" leads; the service's own progress follows it
                line, speed = download_fallback.trying(job), (speed or (line if job.get('fetch') is not None else ''))
        out.append({'id': 'pc:' + str(job.get('id')), 'title': label(job), 'progress': percent, 'paused': paused, 'sent': sent, 'total': total, 'rate': rate, 'eta_s': eta,
                    'line': line, 'speed': speed, 'peer_line': ' \u00b7 '.join(x for x in (line, speed) if x),
                    'dest': 'pc', 'service': str(job.get('service') or ''), 'poster': str(job.get('poster') or ''), 'queued': not working and not paused, 'can_pause': True, 'trying': download_fallback.trying(job)})
        if _phone():
            out[-1].update(_phone_facts(job))
            if out[-1].get('hold') == 'connection':
                out[-1]['line'] = t('Waiting for a connection')
    return out


def status_rows(profile):
    """The jobs for Library status on the PC: (downloading, ready) rows in the shapes prepare_downloads.library_view() uses. Queued and working jobs are Downloading; done ones are Ready (they play as they are)."""
    downloading, ready = [], []
    for job in load(profile)['jobs']:
        name = label(job)
        if job.get('status') in ('queued', 'working', 'paused'):
            percent = int(job.get('percent') or 0)
            downloading.append({'id': 'pc:' + str(job.get('id')), 'title': name, 'progress': percent,
                                'line': t(device_words.here('Saving to This PC')) if job.get('status') == 'working' else t('Paused') if job.get('status') == 'paused' else t(device_words.here('Waiting to save to This PC')), 'speed': ''})
        elif job.get('status') == 'done' and job.get('path'):
            try:
                size = os.path.getsize(job['path'])
            except OSError:
                continue                     # the file was moved or deleted: it is not in the Library either
            ready.append({'id': 'pc:' + str(job.get('id')), 'title': name, 'name': os.path.basename(job['path']), 'folder': '', 'size': size,
                          'sub': t(device_words.here('Saved on this PC \u00b7 %.1f GB')) % (size / 1024 ** 3) if size >= 1024 ** 3 else t(device_words.here('Saved on this PC \u00b7 %d MB')) % (size // 1024 ** 2),
                          'state': 'ready', 'reencode': False, 'probe': None, 'completed': None, 'started_at': None, 'stream_only': False, 'pc': True})
    return downloading, ready


def add_to_view(view, downloading, ready):
    """Put the PC rows into a library_view() result and keep its counts true."""
    if not (downloading or ready):
        return view
    rows = view['rows']
    for r in downloading:
        rows['downloading'].append({'id': r['id'], 'title': r['title'], 'state': 'downloading', 'pct': r['progress'], 'sent': 0, 'total': 0, 'rate': 0, 'eta_s': 0,
                                    'sub': t('Downloading \u00b7 %s') % r['line']})
    rows['ready'].extend(ready)
    view['pc_ready'] = len(ready)                # page_properties adds these to the Library index's Ready count
    view['downloading'] = len(rows['downloading'])
    view['ready'] = len(rows['ready'])
    view['total'] = view['ready'] + view['todo'] + view['kept']
    view['pct'] = int(round(100 * view['ready'] / view['total'])) if view['total'] else 0
    return view

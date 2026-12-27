"""Downloads that go to This PC (Version 1.1, Windows only; board docs/design/download-routing-mockups.html): the file is fetched from the debrid service's direct link straight into
`Videos\\Kodi Downloads` (the folder Windows already saves peer downloads to, peer_folder.py): `Movies\\<Title>.<ext>` and `TV Shows\\<Show>\\<Show> S01E02.<ext>`. Nothing is uploaded and
no PC copy is removed. The job (which release, which title) is kept in `pc-downloads.json` in the profile, so the service, which is always running, does the work even after the Download
card's script has ended; it resumes a half-finished file. A partial file is `<name>.part`, which the Library never lists. Plain Python: the link lookup, the network and the clock are injected."""
import json
import os
import re
import tempfile
import time
import urllib.parse
import urllib.request

import download_fallback
from reimagined_words import say, t

NAME = 'pc-downloads.json'
TOP = 'Kodi Downloads'
SECTION = {'movie': 'Movies', 'episode': 'TV Shows'}
VIDEO = ('.mkv', '.mp4', '.avi', '.m4v', '.mov', '.ts', '.wmv')
VIDEOS_ID = '{18989B1D-99B5-455B-841C-AB7C74E4DDFC}'      # FOLDERID_Videos (follows a Videos folder the user moved)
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


def default_root(videos=None):
    """Videos\\Kodi Downloads."""
    return os.path.join(videos or videos_folder(), TOP)


def root(videos=None):
    """Where downloads to This PC are saved: the folder chosen on the Where downloads go page (download_route.py keeps it), else Videos\\Kodi Downloads."""
    if videos is None:
        try:
            import download_route
            chosen = download_route.saved_pc_folder()
            if chosen:
                return chosen
        except Exception:
            pass
    return default_root(videos)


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


def load(profile):
    try:
        with open(_path(profile), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return {'jobs': []}
    return data if isinstance(data, dict) and isinstance(data.get('jobs'), list) else {'jobs': []}


def _save(profile, data):
    where = _path(profile)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.pcdl-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        os.replace(tmp, where)
        return True
    except OSError:
        return False


def _same(job, kind, title, season, episode):
    return (job.get('kind'), str(job.get('title')).lower(), str(job.get('season') or ''), str(job.get('episode') or '')) == (kind, str(title).lower(), str(season or ''), str(episode or ''))


def add(profile, item, request, kind, title, season='', episode='', now=None, service=''):
    """Queue one download to This PC. The same title (or episode) already queued, working, paused or done is not queued twice. `service` is the debrid service the link comes from
    (its name, e.g. 'Real-Debrid'), kept for the Transfers page. Returns the job."""
    data = load(profile)
    for job in data['jobs']:
        if _same(job, kind, title, season, episode) and job.get('status') in ('queued', 'working', 'paused', 'done'):
            if job.get('status') == 'done' and not (job.get('path') and os.path.isfile(job['path'])):
                job['status'] = 'gone'             # the saved file was moved or deleted: asking for it again downloads it again, it is not "already here"
                continue
            return dict(job, duplicate=True)
    now = time.time() if now is None else now
    alternates = item.get('alternates') if isinstance(item, dict) else None
    if alternates is not None:                 # own_download: the next-best sources, kept small on the job (download_fallback)
        item = {k: v for k, v in item.items() if k != 'alternates'}
    job = {'id': '%d-%d' % (now * 1000, len(data['jobs'])), 'status': 'queued', 'kind': kind, 'title': title, 'season': str(season or ''), 'episode': str(episode or ''),
           'item': item, 'request': request, 'at': now, 'percent': 0, 'destination': 'pc', 'service': str(service or ''), 'poster': str((request or {}).get('poster') or '')}
    if isinstance(alternates, list):
        job['alternates'], job['source'] = list(alternates), 1
    data['jobs'].append(job)
    data['jobs'] = data['jobs'][-60:]          # finished jobs are only kept for the duplicate check
    _save(profile, data)
    return job


def update(profile, job_id, **fields):
    data = load(profile)
    for job in data['jobs']:
        if job.get('id') == job_id:
            job.update(fields)
    _save(profile, data)


def next_job(profile):
    for job in load(profile)['jobs']:
        if job.get('status') == 'queued':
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


def _drop_part(job):
    part = job.get('part')
    if part:
        try:
            os.remove(part)
        except OSError:
            pass


def pause(profile, job_id):
    """Stop a queued or running download and keep its `.part` file (the downloader resumes from it). The loop in the service sees the status change within a second."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('queued', 'working'):
        return False
    update(profile, job_id, status='paused', rate=0)
    return True


def resume(profile, job_id):
    """A paused download goes back in the line (and carries on from its `.part` file)."""
    job = get(profile, job_id)
    if not job or job.get('status') != 'paused':
        return False
    update(profile, job_id, status='queued')
    return True


def cancel(profile, job_id, now=None):
    """Stop for good: the `.part` file is deleted. A job that is not finished (queued, paused or running) becomes 'cancelled' (History offers Retry)."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('queued', 'working', 'paused'):
        return False
    update(profile, job_id, status='cancelled', rate=0, ended=time.time() if now is None else now)
    _drop_part(job)          # a running download stops on its next block and removes the file again (run_one)
    return True


def retry(profile, job_id):
    """A failed or cancelled download is queued again."""
    job = get(profile, job_id)
    if not job or job.get('status') not in ('failed', 'cancelled'):
        return False
    update(profile, job_id, status='queued', percent=0, sent=0, rate=0, error='')
    return True


def start_now(profile, job_id):
    """A waiting (queued or paused) download goes first; one that is running steps aside to the line (its `.part` file is kept) and carries on after it."""
    data = load(profile)
    target = next((j for j in data['jobs'] if j.get('id') == job_id and j.get('status') in ('queued', 'paused')), None)
    if target is None:
        return False
    for job in data['jobs']:
        if job.get('status') == 'working':
            job['status'] = 'queued'
    target['status'] = 'queued'
    data['jobs'].remove(target)
    data['jobs'].insert(0, target)
    return _save(profile, data)


def recover(profile):
    """At start-up a job that was working when the app closed is queued again (its .part file is resumed)."""
    data = load(profile)
    changed = False
    for job in data['jobs']:
        if job.get('status') == 'working':
            job['status'] = 'queued'
            changed = True
    if changed:
        _save(profile, data)
    return changed


# --- the download ------------------------------------------------------------------------------------------------------------------------------------------

def _open(url, headers=None, start=0):
    request = urllib.request.Request(url, headers=dict(headers or {}, **({'Range': 'bytes=%d-' % start} if start else {})))
    return urllib.request.urlopen(request, timeout=60)


def split_link(link):
    """('https://...', {headers}) from a link that may carry '|Header=value&...' after it."""
    url, _, extra = str(link).partition('|')
    return url, dict(urllib.parse.parse_qsl(extra, keep_blank_values=True)) if extra else {}


def save(link, path, open_url=_open, progress=None, cancel=None):
    """Download `link` to `path` (through `path`.part, resumed when it is there) and return the size. `progress(done, total)`; `cancel()` true stops with a Canceled."""
    url, headers = split_link(link)
    part = path + '.part'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    have = os.path.getsize(part) if os.path.isfile(part) else 0
    response = open_url(url, headers, have)
    status = getattr(response, 'status', 200)
    if have and status != 206:
        have = 0                                     # the server sent the whole file again
    try:
        length = int(response.headers.get('Content-Length') or 0)
    except (TypeError, ValueError):
        length = 0
    total = (have + length) if length else 0
    done = have
    with open(part, 'ab' if have else 'wb') as handle:
        while True:
            if cancel and cancel():
                raise Canceled('stopped')
            block = response.read(CHUNK)
            if not block:
                break
            handle.write(block)
            done += len(block)
            if progress:
                progress(done, total)
    if total and done < total:
        raise IOError('The download stopped early (%d of %d bytes).' % (done, total))
    os.replace(part, path)
    return done


class Canceled(Exception):
    pass


class SourcesFailed(Exception):
    """Every source tried for a download failed."""


def label(job):
    s, e = job.get('season'), job.get('episode')
    return '%s%s' % (job.get('title') or t('Download'), ' \u00b7 S%02d E%02d' % (int(s), int(e)) if str(s).isdigit() and str(e).isdigit() else '')


def run_one(profile, job, resolve, open_url=_open, notify=None, base=None, cancel=None):
    """Do one queued job: ask the service for the direct link (`resolve(item, request)`), save it, say so. Returns the status it ended with ('done' or 'failed')."""
    notify = notify or (lambda head, text: None)
    update(profile, job['id'], status='working', percent=0, started=time.time())
    checked = [0.0, False]

    def stop():
        """The app is closing, or the page paused / cancelled / moved this one back in the line (checked about once a second)."""
        if cancel and cancel():
            return True
        now = time.time()
        if now - checked[0] >= 1.0:
            checked[0] = now
            checked[1] = status_of(profile, job['id']) != 'working'
        return checked[1]
    try:
        link = None
        while True:
            try:
                link = resolve(job['item'], job['request'])
                if not link:
                    raise ValueError('The service did not give a link.')
                break
            except Exception as error:
                # A source the service could not fetch (failed, or 120 s without moving: integrated_stream.resolve has already taken it off the account) is replaced by the next-best one:
                # same quality first, then the next quality down, up to download_fallback.TOTAL in all. Closing the app or pausing never counts as a dead source.
                if stop() or not download_fallback.enabled(job):
                    raise
                nxt = download_fallback.advance(job)
                if nxt is None:
                    raise SourcesFailed(error)
                job['item'] = dict(job['item'], **nxt)
                update(profile, job['id'], item=job['item'], alternates=job['alternates'], source=job['source'], fetch=None, error='')
                notify(download_fallback.trying(job), label(job))
        path = target(job['kind'], job['title'], job.get('season'), job.get('episode'), ext_of(link), base)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            update(profile, job['id'], status='done', percent=100, path=path, ended=time.time(), size=os.path.getsize(path))
            notify(t('Already on this PC'), label(job))
            return 'done'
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
        save(link, path, open_url, progress, stop)
    except Canceled:
        now_status = status_of(profile, job['id'])
        if now_status == 'working':
            update(profile, job['id'], status='queued')            # the app closed: it carries on from the .part file
            return 'queued'
        if now_status == 'cancelled':
            _drop_part(get(profile, job['id']) or {})
        update(profile, job['id'], rate=0)
        return now_status                                           # 'paused', 'cancelled' or 'queued' (moved back by Start now)
    except SourcesFailed:
        update(profile, job['id'], status='failed', error=download_fallback.FAILED_TEXT, ended=time.time())
        notify(t(download_fallback.FAILED_HEAD), t('%s: Choose another source.') % label(job))
        return 'failed'
    except Exception as error:
        update(profile, job['id'], status='failed', error=type(error).__name__, ended=time.time())
        notify(t("Couldn't save to this PC"), '%s: %s' % (label(job), say(str(error)) or type(error).__name__))
        return 'failed'
    started = float((get(profile, job['id']) or {}).get('started') or time.time())
    ended = time.time()
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    update(profile, job['id'], status='done', percent=100, path=path, ended=ended, size=size, rate=0,
           avg=int(size / max(1.0, ended - started)) if size else 0)
    notify(t('Saved to this PC'), t('%s \u00b7 in Library') % label(job))
    return 'done'


def _mb(n):
    n = float(n or 0)
    return '%.1f GB' % (n / 1024 ** 3) if n >= 1024 ** 3 else '%d MB' % (n // 1024 ** 2)


def active_rows(profile):
    """Queued and working jobs in the shape notices.downloads() gives torrents, so Library status, the bell and the Notification centre draw them with percent, size and speed."""
    out = []
    for job in load(profile)['jobs']:
        if job.get('status') not in ('queued', 'working', 'paused'):
            continue
        working = job.get('status') == 'working'
        paused = job.get('status') == 'paused'
        sent, total, rate = float(job.get('sent') or 0), float(job.get('total') or 0), float(job.get('rate') or 0)
        percent = int(job.get('percent') or 0)
        eta = (total - sent) / rate if rate > 0 and total > sent else 0
        if paused:
            line, speed = t('Paused \u00b7 %s of %s') % (_mb(sent), _mb(total)) if total else t('Paused'), ''
            rate, eta = 0.0, 0
        elif not working:
            line, speed = download_fallback.words(job, t('Waiting to save to This PC')), ''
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
    return out


def status_rows(profile):
    """The jobs for Library status on the PC: (downloading, ready) rows in the shapes prepare_downloads.library_view() uses. Queued and working jobs are Downloading; done ones are Ready (they play as they are)."""
    downloading, ready = [], []
    for job in load(profile)['jobs']:
        name = label(job)
        if job.get('status') in ('queued', 'working', 'paused'):
            percent = int(job.get('percent') or 0)
            downloading.append({'id': 'pc:' + str(job.get('id')), 'title': name, 'progress': percent,
                                'line': t('Saving to This PC') if job.get('status') == 'working' else t('Paused') if job.get('status') == 'paused' else t('Waiting to save to This PC'), 'speed': ''})
        elif job.get('status') == 'done' and job.get('path'):
            try:
                size = os.path.getsize(job['path'])
            except OSError:
                continue                     # the file was moved or deleted: it is not in the Library either
            ready.append({'id': 'pc:' + str(job.get('id')), 'title': name, 'name': os.path.basename(job['path']), 'folder': '', 'size': size,
                          'sub': t('Saved on this PC \u00b7 %.1f GB') % (size / 1024 ** 3) if size >= 1024 ** 3 else t('Saved on this PC \u00b7 %d MB') % (size // 1024 ** 2),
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

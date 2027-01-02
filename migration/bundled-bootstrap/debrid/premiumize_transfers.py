"""Progress of downloads sent to Premiumize cloud (Version 1.1, board docs/design/download-routing-mockups.html).

Premiumize fetches the file itself, so the app only has to ask how far along it is. `send` (premiumize_cloud.py) hands over the torrent; own_download records the transfer
here; the service asks `transfer/list` every few seconds while one is open (poll) and the pages read the saved rows (active_rows), so no page ever waits on the network.
A row says "Sending to Premiumize cloud · 42%" while it runs and the service notes "In Premiumize cloud" once it is finished. Plain Python: tests pass a fake `call`."""
import json
import os
import tempfile
import time
from file_lock import replace as atomic_replace

import download_fallback
from reimagined_words import t

NAME = 'pm-transfers.json'
DONE = ('finished', 'seeding')
FAILED = ('error', 'timeout', 'banned', 'deleted')
KEEP = 40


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
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.pmt-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(data))
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def label(job):
    s, e = job.get('season'), job.get('episode')
    return '%s%s' % (job.get('title') or t('Download'), ' \u00b7 S%02d E%02d' % (int(s), int(e)) if str(s).isdigit() and str(e).isdigit() else '')


def add(profile, transfer, kind, title, season='', episode='', now=None, digest='', service='Premiumize', alternates=None, name='', source=1):
    """Remember one sent transfer so its progress can be shown. A transfer without an id is not tracked (nothing to ask about). `digest` (the torrent's info hash) lets History send it again."""
    if not transfer:
        return None
    data = load(profile)
    job = {'id': str(transfer), 'kind': kind, 'title': title, 'season': str(season or ''), 'episode': str(episode or ''), 'status': 'running', 'percent': 0,
           'at': time.time() if now is None else now, 'digest': str(digest or ''), 'service': service}
    job['moved'] = job['at']                  # when its progress last changed (a transfer that stands still for download_fallback.STALL seconds is given up)
    if isinstance(alternates, list):          # own_download: the next-best sources, tried when this one fails or stands still
        job['alternates'], job['source'], job['name'] = list(alternates), int(source or 1), str(name or '')
    data['jobs'] = [j for j in data['jobs'] if j.get('id') != job['id']] + [job]
    data['jobs'] = data['jobs'][-KEEP:]
    _save(profile, data)
    return job


def open_jobs(data):
    return [j for j in data['jobs'] if j.get('status') == 'running']


def _next_source(job, call, send, now):
    """This transfer failed or stood still: Premiumize is asked to delete it, then the next source is sent. Returns True when it was sent (the job now carries the new transfer id and
    source), False when there is no source left or none could be sent."""
    try:
        call('POST', '/api/transfer/delete', {'id': job['id']})      # a dead transfer is not left in the account
    except Exception:
        pass
    while True:
        nxt = download_fallback.advance(job)
        if nxt is None or send is None:
            return False
        try:
            sent = send(str(nxt.get('torrent_hash') or ''), job.get('kind', 'movie'), job.get('title', ''))
        except Exception:
            continue                       # this alternate could not even be sent: the next one is tried
        if not sent or not sent.get('transfer'):
            continue
        job.update(id=str(sent['transfer']), status='running', percent=0, moved=now, at=now, digest=str(nxt.get('torrent_hash') or ''), name=str(nxt.get('name') or ''), note='')
        return True


def poll(profile, call, send=None, now=None):
    """One look at Premiumize for the open transfers. `call('GET', path)` answers the parsed JSON. Returns the jobs that ended on this look as [(job, 'done' | 'failed')].
    A transfer Premiumize no longer lists is dropped quietly (cleared or deleted there); an answer that cannot be had changes nothing."""
    data = load(profile)
    if not open_jobs(data):
        return []
    try:
        listed = {str(t.get('id')): t for t in (call('GET', '/api/transfer/list') or {}).get('transfers') or []}
    except Exception:
        return []
    ended = []
    now = time.time() if now is None else now
    for job in open_jobs(data):
        t = listed.get(job['id'])
        if t is None:
            job.update(status='gone')      # cleared or deleted at premiumize.me: no longer ours to show, and not said to be finished
            continue
        status = str(t.get('status') or '').lower()
        try:
            percent = int(round(float(t.get('progress') or 0) * 100))
        except (TypeError, ValueError):
            percent = 0
        if percent != job.get('percent') or not job.get('moved'):
            job['moved'] = now
        job['percent'] = max(0, min(100, percent))
        job['note'] = str(t.get('message') or '')
        fallback = download_fallback.enabled(job)
        if status not in DONE and fallback and ((status in FAILED and status != 'deleted') or now - float(job.get('moved') or now) >= download_fallback.STALL):
            if _next_source(job, call, send, now):
                ended.append((job, 'switched'))
                continue
            job.update(status='failed', ended=now, error=download_fallback.FAILED_TEXT)
            ended.append((job, 'failed'))
            continue
        if status in DONE:
            job.update(status='done', percent=100, ended=time.time())
            ended.append((job, 'done'))
        elif status in FAILED:
            job.update(status='failed', ended=time.time())
            ended.append((job, 'failed'))
    _save(profile, data)
    return ended


def cancel(profile, transfer_id, call, now=None):
    """Stop a transfer for good: Premiumize is asked to delete it (`call('POST', '/api/transfer/delete', {'id': ...})`), then the job is marked gone (and cancelled, so History can offer Retry).
    Returns True when it is no longer ours to show; False (the job stays) when Premiumize could not be reached or refused."""
    data = load(profile)
    job = next((j for j in data['jobs'] if j.get('id') == str(transfer_id) and j.get('status') == 'running'), None)
    if job is None:
        return False
    try:
        answer = call('POST', '/api/transfer/delete', {'id': job['id']})
    except Exception:
        return False
    if isinstance(answer, dict) and str(answer.get('status') or 'success').lower() == 'error':
        return False
    job.update(status='gone', cancelled=True, ended=time.time() if now is None else now)
    _save(profile, data)
    return True


def retry(profile, transfer_id, send):
    """Send a cancelled or failed transfer again. `send(digest, kind, title)` -> {'transfer': id} (premiumize_cloud.send). Returns the new job or None."""
    data = load(profile)
    job = next((j for j in data['jobs'] if j.get('id') == str(transfer_id) and (j.get('status') == 'failed' or j.get('cancelled'))), None)
    if job is None or not job.get('digest'):
        return None
    try:
        sent = send(job['digest'], job.get('kind', 'movie'), job.get('title', ''))
    except Exception:
        return None
    return add(profile, sent.get('transfer'), job.get('kind', 'movie'), job.get('title', ''), job.get('season', ''), job.get('episode', ''), digest=job['digest'], service=job.get('service', 'Premiumize'))


def active_rows(profile):
    """The open transfers in the shape notices.downloads() gives torrents, so Library status, the bell and the Notification centre draw them."""
    out = []
    for job in open_jobs(load(profile)):
        percent = int(job.get('percent') or 0)
        line = t('Sending to Premiumize cloud \u00b7 %d%%') % percent if percent else t('Sending to Premiumize cloud')
        trying = download_fallback.trying(job)
        out.append({'id': 'pm:' + job['id'], 'title': label(job), 'progress': percent, 'paused': False, 'sent': 0, 'total': 0, 'rate': 0, 'eta_s': 0,
                    'line': trying or line, 'speed': t('Premiumize is fetching it'), 'peer_line': ' \u00b7 '.join(x for x in (trying, line) if x), 'trying': trying,
                    'dest': 'premiumize', 'service': job.get('service') or 'Premiumize', 'cloud': True, 'can_pause': False})
    return out

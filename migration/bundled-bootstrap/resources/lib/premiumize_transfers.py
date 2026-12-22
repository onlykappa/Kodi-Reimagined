"""Progress of downloads sent to Premiumize cloud (Version 1.1, board docs/design/download-routing-mockups.html).

Premiumize fetches the file itself, so the app only has to ask how far along it is. `send` (premiumize_cloud.py) hands over the torrent; own_download records the transfer
here; the service asks `transfer/list` every few seconds while one is open (poll) and the pages read the saved rows (active_rows), so no page ever waits on the network.
A row says "Sending to Premiumize cloud · 42%" while it runs and the service notes "In Premiumize cloud" once it is finished. Plain Python: tests pass a fake `call`."""
import json
import os
import tempfile
import time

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
        os.replace(tmp, where)
        return True
    except OSError:
        return False


def label(job):
    s, e = job.get('season'), job.get('episode')
    return '%s%s' % (job.get('title') or 'Download', ' \u00b7 S%02d E%02d' % (int(s), int(e)) if str(s).isdigit() and str(e).isdigit() else '')


def add(profile, transfer, kind, title, season='', episode='', now=None):
    """Remember one sent transfer so its progress can be shown. A transfer without an id is not tracked (nothing to ask about)."""
    if not transfer:
        return None
    data = load(profile)
    job = {'id': str(transfer), 'kind': kind, 'title': title, 'season': str(season or ''), 'episode': str(episode or ''), 'status': 'running', 'percent': 0,
           'at': time.time() if now is None else now}
    data['jobs'] = [j for j in data['jobs'] if j.get('id') != job['id']] + [job]
    data['jobs'] = data['jobs'][-KEEP:]
    _save(profile, data)
    return job


def open_jobs(data):
    return [j for j in data['jobs'] if j.get('status') == 'running']


def poll(profile, call):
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
        job['percent'] = max(0, min(100, percent))
        job['note'] = str(t.get('message') or '')
        if status in DONE:
            job.update(status='done', percent=100)
            ended.append((job, 'done'))
        elif status in FAILED:
            job.update(status='failed')
            ended.append((job, 'failed'))
    _save(profile, data)
    return ended


def active_rows(profile):
    """The open transfers in the shape notices.downloads() gives torrents, so Library status, the bell and the Notification centre draw them."""
    out = []
    for job in open_jobs(load(profile)):
        percent = int(job.get('percent') or 0)
        line = 'Sending to Premiumize cloud \u00b7 %d%%' % percent if percent else 'Sending to Premiumize cloud'
        out.append({'id': 'pm:' + job['id'], 'title': label(job), 'progress': percent, 'paused': False, 'sent': 0, 'total': 0, 'rate': 0, 'eta_s': 0,
                    'line': line, 'speed': 'Premiumize is fetching it', 'peer_line': line})
    return out

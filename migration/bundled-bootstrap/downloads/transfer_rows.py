"""What the Transfers page says about each job, and what its buttons do (Version 1.1, owner-approved board docs/design/transfers-page-mockups.html).

One job from any destination (This PC, Google Drive, Premiumize cloud, a conversion) becomes the same `describe()` dictionary, so the top card and the rows below it read every job the
same way; only the words differ. The jobs come from work_state.current() (the one status model; This PC and Premiumize jobs are in it through download_jobs.py). Plain Python: Kodi is
never imported here, the page (transfers.py) and the tests call these functions.

Pause is offered only where it really stops the transfer: conversions and Drive copies (transfer_control), and downloads to This PC (the `.part` file is kept). A Premiumize cloud
transfer runs on Premiumize's servers, so it has no Pause (never a fake one) and no speed graph (Premiumize only tells a percent).
"""
import os
import time

import device_words
import transfer_history as th
import wide_page
from reimagined_words import say, t, thousands

MB = 1048576.0
GB = 1024.0 ** 3
GREY, GREEN, PINK, PURPLE, BLUE = 'FF8E8E93', 'FF30D158', 'FFFF2D55', 'FFBF5AF2', 'FF0A84FF'
GRAPH_SECONDS = 120.0
# destination -> (name, row colour, card colour, what it is doing)
DEST = {'pc': ('This PC', GREY, BLUE, 'Saving to This PC'),
        'device': ('This device', GREY, BLUE, 'Downloading'),
        'drive': ('Google Drive', GREEN, GREEN, 'Saving to Google Drive'),
        'premiumize': ('Premiumize cloud', PINK, PINK, 'Sending to Premiumize cloud'),
        'conv': ('Conversion', PURPLE, PURPLE, 'Converting')}
CONV_KINDS = ('conv', 'repack', 'check')
DRIVE_KINDS = ('copy', 'upload')


def dest_of(job):
    kind = (job or {}).get('kind')
    if kind in DRIVE_KINDS:
        return 'drive'
    if kind in CONV_KINDS:
        return 'conv'
    return (job or {}).get('dest') or 'device'


def dest_name(dest):
    name = t(device_words.here(DEST.get(dest, DEST['device'])[0]))
    return t('This iPhone') if name == 'This device' and os.name != 'nt' else t('This PC') if name == 'This device' else name


def service_of(job):
    """The debrid service the file comes from ('' when it did not come from one)."""
    if (job or {}).get('service'):
        return str(job['service'])
    return 'AllDebrid' if (job or {}).get('kind') == 'copy' else ''


def size_text(done, total=0):
    """'412 / 1,430 MB' (a whole GB or more: '3.2 / 14.5 GB'); '' while the size is not known."""
    done, total = float(done or 0), float(total or 0)
    if total <= 0:
        return ''
    if total >= 10 * GB:
        return '%.1f / %.1f GB' % (done / GB, total / GB)
    return '%s / %s MB' % (thousands(int(done // MB)), thousands(int(total // MB)))


def total_text(total):
    total = float(total or 0)
    return '' if total <= 0 else '%.1f GB' % (total / GB) if total >= GB else '%d MB' % (total // MB)


def left_text(seconds):
    """'1 min 9 s' / '40 s' / '2 h 5 min' (the board's words), '' when there is nothing to say."""
    seconds = int(float(seconds or 0))
    if seconds <= 0:
        return ''
    if seconds < 60:
        return '%d s' % seconds
    if seconds < 600:
        return t('%d min %d s') % (seconds // 60, seconds % 60)
    if seconds < 3600:
        return t('%d min') % (seconds // 60)
    return '%d h %d min' % (seconds // 3600, seconds % 3600 // 60) if seconds % 3600 // 60 else '%d h' % (seconds // 3600)


def window(points, seconds=GRAPH_SECONDS):
    """The samples of about the last two minutes (the page keeps up to 120 samples in memory per job)."""
    points = [list(p) for p in points or []]
    if not points:
        return []
    last = points[-1][0]
    return [p for p in points if p[0] >= last - seconds]


def can_pause(job):
    kind = (job or {}).get('kind')
    if kind in ('conv', 'repack'):
        return True
    if kind in DRIVE_KINDS:
        return True
    return kind == 'down' and bool(job.get('can_pause')) and not job.get('cloud')


def can_cancel(job):
    kind = (job or {}).get('kind')
    if kind in ('conv', 'repack'):
        return bool(job.get('id'))
    if kind == 'copy':
        return bool(job.get('hash'))
    if kind == 'down':
        return str(job.get('id') or '').startswith(('pc:', 'pm:'))
    return False


def describe(job, now=None):
    """Everything the page shows for one job, the same way for every destination."""
    now = time.time() if now is None else now
    dest = dest_of(job)
    name, row_tint, card_tint, verb = DEST.get(dest, DEST['device'])
    name, verb = t(device_words.here(name)), t(device_words.here(verb))
    name = dest_name(dest)
    state = job.get('state')
    cloud = bool(job.get('cloud'))
    rate = float(job.get('rate') or 0) if state in ('running', 'slowed') else 0.0
    sent, total = float(job.get('sent') or 0), float(job.get('total') or 0)
    pct = float(job.get('pct') or 0)
    pts = [] if cloud else window(job.get('speed_history') or [])
    peak = max([float(job.get('peak') or 0)] + [float(p[1]) for p in pts])
    paused = state == 'paused_by_you'
    queued = state == 'queued'
    service = service_of(job)
    left = left_text(job.get('eta_s')) if rate > 0 else ''
    if job.get('hold') or job.get('failed'):      # a phone: why it waits or what went wrong
        words = job.get('line') or t('Paused')
    elif paused:
        words = t('Paused')
    elif queued:
        words = job.get('line') or t('Waiting for a free slot')
    elif cloud:
        words = job.get('trying') or t('Premiumize is fetching it')      # "Trying another source (2 of 3)" while a fallback source is sent
    else:
        words = job.get('line') or ''
    extra = words if (paused or queued or cloud or job.get('failed')) else ''
    if not extra and left:
        extra = t('%s left') % left
    return {
        'key': job.get('id') or job.get('hash') or job.get('name') or job.get('title'),
        'title': job.get('title', ''), 'kind': job.get('kind'), 'dest': dest, 'dest_name': name, 'poster': str(job.get('poster') or ''),
        'tint': card_tint, 'row_tint': row_tint, 'service': service,
        'where': verb + (t(' \u00b7 from %s') % service if service and dest in ('pc', 'device', 'drive') else ''),
        'state': state, 'paused': paused, 'queued': queued, 'cloud': cloud,
        'pct': pct, 'pct_text': '%d%%' % pct if (pct >= 1 or total) else '',
        'rate': rate, 'rate_number': '%.1f' % (rate / MB) if rate > 0 else '', 'rate_units': 'MB/s',
        'sent': sent, 'total': total, 'done_text': size_text(sent, total), 'size_text': total_text(total),
        'left_text': left, 'peak': peak, 'peak_text': th.mb(peak) if peak > 0 else '',
        'points': pts, 'has_graph': (not cloud) and len(pts) > 1 and any(p[1] > 0 for p in pts),
        'words': words, 'note': t('Premiumize is fetching it') if cloud else '',
        'can_pause': can_pause(job), 'can_cancel': can_cancel(job),
        'pause_label': t('Resume') if paused else t('Pause'),
        'sub': ' \u00b7 '.join(x for x in (name, extra) if x),
        'row_rate': (th.mb(rate) if rate > 0 else ''), 'wait': (words if (paused or queued) else ''),
    }


# --- what the buttons do ---------------------------------------------------------------------------------------------------------------------------------------

def _state_dir(profile):
    try:
        import own_download
        return own_download.state_dir(profile)
    except Exception:
        return str(profile)


def _pc_id(job):
    text = str(job.get('id') or '')
    return text[3:] if text.startswith('pc:') else ''


def _pm_id(job):
    text = str(job.get('id') or '')
    return text[3:] if text.startswith('pm:') else ''


def pause(profile, job):
    """Pause (or resume, when it is paused) the job. Returns True when something was done."""
    kind = job.get('kind')
    resume = job.get('state') == 'paused_by_you'
    if not can_pause(job):
        return False
    if job.get('failed'):      # its button says Try again
        import pc_downloads
        return pc_downloads.retry(_state_dir(profile), _pc_id(job))
    if kind == 'down':
        import pc_downloads
        folder = _state_dir(profile)
        return (pc_downloads.resume if resume else pc_downloads.pause)(folder, _pc_id(job))
    import transfer_control
    transfer_control.set_paused(profile, 'conv' if kind in ('conv', 'repack') else 'up', not resume)
    return True


def cancel(profile, job, call=None):
    """Stop the job for good. `call` is the Premiumize API (tests pass a fake). Returns True when it is stopped."""
    kind = job.get('kind')
    if not can_cancel(job):
        return False
    if kind == 'down':
        folder = _state_dir(profile)
        if job.get('failed'):      # its button says Remove
            import pc_downloads
            return pc_downloads.remove(folder, _pc_id(job))
        if _pc_id(job):
            import pc_downloads
            line = pc_downloads.get(folder, _pc_id(job))
            stopped = pc_downloads.cancel(folder, _pc_id(job))
            if stopped and line:
                try:
                    import notices
                    notices.dismiss_download(profile, pc_downloads.label(line))      # the "Saving to This PC" row goes with the download
                except Exception:
                    pass
            return stopped
        import premiumize_transfers
        if call is None:
            import more_stream
            call = more_stream.Premiumize(folder).call
        return premiumize_transfers.cancel(folder, _pm_id(job), call)
    if kind == 'copy':
        import transfer_control
        transfer_control.cancel_copy(profile, job['hash'])
        return True
    import prepare_downloads
    prepare_downloads.request(profile, 'keep', job['id'])
    return True


def can_start_now(entry):
    """Queued conversions and downloads to This PC can be moved first; a Drive copy has no way to jump the line, so it has no Start now."""
    return bool(entry.get('start_ref'))


def start_now(profile, entry):
    ref = entry.get('start_ref') or ()
    if not ref:
        return False
    if ref[0] == 'pc':
        import pc_downloads
        return pc_downloads.start_now(_state_dir(profile), ref[1])
    if ref[0] == 'conv':
        import prepare_downloads
        prepare_downloads.request(profile, 'now', ref[1])
        return True
    return False


def queued_rows(model):
    """The Queued section: [{title, line, start_ref}] from waiting downloads to This PC, the Drive copies in line and the conversions in line."""
    out = []
    for j in (model or {}).get('jobs') or []:
        if j.get('hold') == 'connection':
            continue      # a card of its own (transfers.page_state)
        if j.get('state') == 'queued' and j.get('kind') == 'down' and str(j.get('id') or '').startswith('pc:'):
            d = describe(j)
            out.append({'title': j['title'], 'line': '%s \u00b7 %s' % (j['line'], d['dest_name']) if j.get('hold') else t('Waits for a free slot \u00b7 %s') % d['dest_name'], 'start_ref': ('pc', _pc_id(j))})
        elif j.get('state') == 'queued':
            d = describe(j)
            out.append({'title': j['title'], 'line': '%s \u00b7 %s' % (j.get('line') or t('Waits for a free slot'), d['dest_name']), 'start_ref': ()})
    for j in (model or {}).get('drive_next') or []:
        out.append({'title': j['title'], 'line': j.get('line') or t('Waits for a free slot \u00b7 Google Drive'), 'start_ref': ()})
    for j in (model or {}).get('next') or []:
        out.append({'title': j['title'], 'line': j.get('line') or '%s \u00b7 %.1f GB' % (say(j.get('what', 'prepare')), float(j.get('size') or 0) / GB),
                    'start_ref': ('conv', j['id']) if j.get('id') and not j.get('paused') else ()})
    return out


# --- History ---------------------------------------------------------------------------------------------------------------------------------------------------

def _day(end, now):
    today = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    return t('TODAY') if end >= today else t('YESTERDAY') if end >= today - 86400 else t('EARLIER')


def _speed_took(job):
    took = float(job.get('ended') or 0) - float(job.get('started') or 0)
    bits = []
    if job.get('avg') and wide_page.wide():      # a phone's row holds place, size and time; with the speed the time was cut off
        bits.append(t('avg %s') % th.mb(job['avg']))
    if took >= 1:
        bits.append(left_text(took))
    return bits


def history(profile, now=None, limit=40):
    """Finished, failed and cancelled transfers, newest first: [{title, sub, status, tone ('ok' | 'bad'), action ('Play' | 'Retry' | ''), ref, end, day, dest, tint, stopped ('true': by a person, whatever the language of `status`)}].
    Done downloads to This PC play; failed and cancelled ones can be tried again. Drive and conversion history comes from transfer_history (as the old History page did)."""
    now = time.time() if now is None else now
    out = []
    folder = _state_dir(profile)
    try:
        import pc_downloads
        for j in pc_downloads.load(folder)['jobs']:
            st = j.get('status')
            if st not in ('done', 'failed', 'cancelled'):
                continue
            end = float(j.get('ended') or j.get('at') or 0)
            title = pc_downloads.label(j)
            more = {'poster': str(j.get('poster') or ''), 'percent': 100 if st == 'done' else int(j.get('percent') or 0), 'stopped': 'true' if st == 'cancelled' else ''}
            if st == 'done':
                playable = bool(j.get('path')) and os.path.isfile(j['path'])
                sub = ' \u00b7 '.join(x for x in [t(device_words.here('This PC'))] + ([total_text(j.get('size'))] + _speed_took(j) if playable else [t('The file is not there any more')]) if x)
                out.append({'title': title, 'sub': sub, 'status': t('Done'), 'tone': 'ok', 'action': t('Play') if playable else '', 'ref': ('play', j['path']) if playable else (), 'end': end, 'dest': 'pc', **more})
            else:
                sub = t(device_words.here('This PC \u00b7 %s at %d%%')) % (t('stopped') if st == 'cancelled' else t("couldn't finish"), int(j.get('percent') or 0))
                out.append({'title': title, 'sub': sub, 'status': t('Cancelled') if st == 'cancelled' else t('Failed'), 'tone': 'bad', 'action': t('Retry'), 'ref': ('retry_pc', j['id']), 'end': end, 'dest': 'pc', **more})
    except Exception:
        pass
    try:
        import premiumize_transfers as pm
        for j in pm.load(folder)['jobs']:
            st = j.get('status')
            cancelled = st == 'gone' and j.get('cancelled')
            if st not in ('done', 'failed') and not cancelled:
                continue
            end = float(j.get('ended') or j.get('at') or 0)
            title = pm.label(j)
            more = {'poster': str(j.get('poster') or ''), 'percent': 100 if st == 'done' else int(j.get('percent') or 0), 'stopped': 'true' if cancelled else ''}
            if st == 'done':
                out.append({'title': title, 'sub': t('Premiumize cloud \u00b7 in your cloud library'), 'status': t('Done'), 'tone': 'ok', 'action': '', 'ref': (), 'end': end, 'dest': 'premiumize', **more})
            else:
                out.append({'title': title, 'sub': t('Premiumize cloud \u00b7 %s at %d%%') % (t('stopped') if cancelled else t("couldn't finish"), int(j.get('percent') or 0)),
                            'status': t('Cancelled') if cancelled else t('Failed'), 'tone': 'bad', 'action': t('Retry') if j.get('digest') else '', 'ref': ('retry_pm', j['id']) if j.get('digest') else (),
                            'end': end, 'dest': 'premiumize', **more})
    except Exception:
        pass
    try:
        import library_tools as lt
        import tool_windows
        entries = lt.history_entries(th.load(profile).get('finished') or [], th.failures(profile, now))
        for e in entries:
            retry = tool_windows.retry_target(profile, e) if e.get('tone') != 'ok' else None
            dest = 'conv' if e.get('kind') == 'conv' else 'drive'
            out.append({'title': e['title'], 'sub': ' \u00b7 '.join(x for x in (t(device_words.here(DEST[dest][0])), e.get('line')) if x),
                        'status': t('Done') if e.get('tone') == 'ok' else e.get('result') or t('Stopped'), 'tone': 'ok' if e.get('tone') == 'ok' else 'bad',
                        'action': t('Retry') if retry else '', 'ref': ('retry_old', retry) if retry else (), 'end': float(e['end']), 'dest': dest})
    except Exception:
        pass
    out.sort(key=lambda r: -r['end'])
    last = None
    for r in out:
        r.setdefault('poster', '')
        r.setdefault('percent', 100 if r['tone'] == 'ok' else 0)
        r['day'] = _day(r['end'], now)
        r['head'] = r['day'] if r['day'] != last else ''
        last = r['day']
        r['tint'] = DEST.get(r['dest'], DEST['device'])[1]
    return out[:limit]


def act_on_history(profile, ref, play=None, send=None):
    """Play / Retry from a History row. `play(path)` starts a file (the page passes Kodi's PlayMedia); `send(digest, kind, title)` re-sends to Premiumize. Returns True when it did something."""
    if not ref:
        return False
    what, arg = ref[0], ref[1]
    folder = _state_dir(profile)
    if what == 'play':
        if play:
            play(arg)
            return True
        return False
    if what == 'retry_pc':
        import pc_downloads
        return pc_downloads.retry(folder, arg)
    if what == 'retry_pm':
        import premiumize_transfers as pm
        if send is None:
            import premiumize_cloud

            def send(digest, kind, title):
                return premiumize_cloud.send(folder, digest, kind, title)
        return bool(pm.retry(folder, arg, send))
    if what == 'retry_old':
        import tool_windows
        tool_windows.retry_history(profile, arg)
        return True
    return False

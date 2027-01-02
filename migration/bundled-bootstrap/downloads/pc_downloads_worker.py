"""The background job that fetches what was sent to This PC / This phone (pc_downloads.py), one download at a time. Every device's service starts this same one; it was a loop inside
the phones' service.py, and Windows, which has a service of its own, had none, so its downloads stayed in the list (found 2026-12-30). No Kodi imports. Python 3.8."""
import time

import debrid_token
import download_notice
import integrated_stream
import notices
import own_download
import pc_downloads
from reimagined_words import english

EVERY = 5      # seconds between two looks at the list


def run(state_dir, wait, log, failed, aborted=None):
    """Until `wait(seconds)` says Kodi ends. `failed(error)`: told what went wrong; the job goes on with the next look. `aborted()`: Kodi ends, stop the file under way."""
    pc_downloads.recover(state_dir)
    while not wait(EVERY):
        try:
            one(state_dir, log, aborted)
        except Exception as error:      # noqa: BLE001 - one bad download never ends the job for all
            failed(error)


def one(state_dir, log, aborted=None):
    """The next download of the list. -> its outcome, None when there is nothing to do."""
    download_notice.settle('pc', lambda: [download_notice.season_of(other) for other in pc_downloads.load(state_dir)['jobs']
                                          if other.get('status') in ('queued', 'working') and not pc_downloads.waits(other) and not pc_downloads.for_wifi(other)])
    job = pc_downloads.next_job(state_dir)
    if not job:
        return None
    said = []

    def resolve(item, request):
        def fetching(label, fraction):
            pc_downloads.update(state_dir, job['id'], fetch=int(max(0, min(1, fraction)) * 100), fetch_service=label)
        if isinstance(item, dict) and item.get('hosted'):
            import hosted_download
            return hosted_download.link(item, request, last=not job.get('alternates'), cancel=stop)
        return integrated_stream.resolve(item, request, debrid_token.get(), pool=own_download._services({}), timeout=600, progress=fetching, stall=120)

    def tell(head, text):      # a failure is a problem row: the warning icon, red, under Problems
        action = ''
        failed = str(english(head)).startswith("Couldn't")      # head is in the person's language already
        if failed:      # its page, where Try again is: a failed one stands under History, one without room is still running
            ended = pc_downloads.status_of(state_dir, job['id']) == 'failed'
            action = 'RunScript(service.kodi.ios.bootstrap,transfers%s)' % (',history,' + job['id'] if ended else '')
        notices.note('problem' if failed else 'download', head, text, action=action)
        said[:] = [head, text]
    more = {}
    if isinstance(job.get('item'), dict) and job['item'].get('hosted'):
        import hosted_download
        more = {'open_url': hosted_download.open_url, 'judge': hosted_download.judge}
    seen = [0.0, False]

    def left_wifi():      # an automatic one steps back into the line when the phone leaves Wi-Fi; asked every 5 s
        if job.get('auto') and time.monotonic() - seen[0] >= EVERY:
            seen[:] = [time.monotonic(), pc_downloads.for_wifi(pc_downloads.get(state_dir, job['id']) or {})]
        return seen[1]

    def stop():
        return bool(aborted and aborted()) or left_wifi()
    log('PC download: %s' % pc_downloads.label(job))
    result = pc_downloads.run_one(state_dir, job, resolve, notify=tell, cancel=stop, log=log, **more)
    if result == 'queued' and aborted and aborted():
        pc_downloads.update(state_dir, job['id'], ('queued',), broke=True)      # Kodi closes: recover() says at the next start that it went on
    log('PC download %s: %s' % (result, pc_downloads.label(job)))
    if said and result in ('done', 'failed', 'paused'):      # paused with a word said: no room on this device
        download_notice.ended('pc', said[0], said[1], download_notice.season_of(job), failed=result != 'done')
    return result

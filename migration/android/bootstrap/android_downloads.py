"""Android: a film is fetched by Android's own download service, so it can go on while Kodi is closed (plan: "Android background downloads", way 2).

NOT PLUGGED IN: scripts/android_payload.py does not know this file, so the app downloads as before. It waits for a trial on a running Android. Only then comes the
real door, and only then one line that puts Hands(...).save in the place of pc_downloads.save and one that calls settle() before the downloads' loop starts.

pc_downloads.py stays the one that keeps the list, asks for links, takes the next source and says things. This is only another way to fetch one file:
save() has the arguments and the errors of pc_downloads.save. One film at a time is with Android; the next one is handed over when Kodi is open.

The door (anything with these four; each may raise when Android does not answer):
  start(url, headers, part, title, wifi) -> Android's number     wifi: only on Wi-Fi
  ask(number) -> None when Android does not know it, else {'state': 'waiting' | 'running' | 'done' | 'failed', 'sent': bytes, 'reason': Android's number for it}
  find(part) -> the numbers of this app's downloads that write to that file
  remove(number)      also deletes what was fetched

What must always hold: two never write one .part. As long as a number is noted for it, the old way does not touch the file.
What it cannot do: pause (what was fetched is lost), and take another source while Kodi is closed."""
import errno
import json
import os
import tempfile
import time
import urllib.error

import pc_downloads as pc

NAME = 'android-downloads.json'
PLAIN = ('user-agent', 'referer', 'accept')      # headers that are no key. The link is stored with Android, outside the app: what needs a sign-in in its headers stays here
NO_ROOM = 1006                                   # DownloadManager.ERROR_INSUFFICIENT_SPACE
SILENT = 5                                       # asked this often without an answer: later again


class Hands:
    def __init__(self, folder, door, old=pc.save, sleep=time.sleep):
        self.folder, self.door, self.old, self.sleep = folder, door, old, sleep

    # --- what is with Android: {part file: {'id', 'source', 'size', 'wifi'}}; 'id' None: perhaps with Android. Never a link.

    def notes(self):
        try:
            with open(os.path.join(self.folder, NAME), encoding='utf-8') as handle:
                notes = json.load(handle)
            return {part: note for part, note in notes.items() if isinstance(note, dict) and {'id', 'source', 'size', 'wifi'} <= set(note)}
        except (OSError, ValueError, AttributeError):
            return {}

    def _keep(self, part, note):
        """Notes it, or takes it out (None). False when that cannot be saved."""
        notes = self.notes()
        notes.pop(part, None)
        if note:
            notes[part] = note
        temporary = ''
        try:
            handle, temporary = tempfile.mkstemp(dir=self.folder, prefix='.android-')
            with os.fdopen(handle, 'w', encoding='utf-8') as out:
                json.dump(notes, out)
            os.replace(temporary, os.path.join(self.folder, NAME))
            return True
        except OSError:
            pc._remove(temporary)
            return False

    def _job(self, part):
        return next((job for job in pc.load(self.folder)['jobs'] if job.get('part') == part), None)

    def _drop(self, part):
        """Android stops and what it fetched is gone. False when that is not sure: then nobody else may write the file."""
        note = self.notes().get(part)
        try:
            for number in ([note['id']] if note and note['id'] is not None else []) + list(self.door.find(part)):
                self.door.remove(number)
                if self.door.ask(number) is not None:
                    return False
        except Exception:      # noqa: BLE001 - Android did not answer
            return False
        if note and not self._keep(part, None):
            return False
        pc._drop_part({'part': part})
        return True

    def names(self):
        """{id as the pages have it: name} of what is with Android now: Android shows its own notice for each (android_notices.py)."""
        found = {part: self._job(part) for part, note in self.notes().items() if note['id'] is not None}
        return {'pc:' + str(job['id']): pc.label(job) for job in found.values() if job}

    # --- one file

    def save(self, link, path, open_url=pc._open, progress=None, cancel=None, source='', judge=None, last=None):
        part = path + '.part'
        self.sweep()
        note = self.notes().get(part)
        if note and not self._still_good(part, note, source):
            if not self._drop(part):
                raise ConnectionError('Android does not answer.')
            note = None
        if not note:
            size = 0 if judge else self._may_go(link, path, open_url, source)      # a hosted file is judged on its own bytes first: the old way
            if (cancel and cancel()) or (last and last()):
                raise pc.Canceled('stopped')
            note = self._start(link, part, source, size) if size else None
            if not note:
                return self.old(link, path, open_url, progress, cancel, source, judge, last)
        if not self._follow(part, path, note, progress, cancel, last):
            return self.old(link, path, open_url, progress, cancel, source, judge, last)
        return note['size']

    def _still_good(self, part, note, source):
        """A noted download is followed, unless it is another source's, waits for Wi-Fi although a person has tapped it since, or has failed (its link ran out: there is a new one now)."""
        if note['id'] is None or note['source'] != source or (note['wifi'] and not (self._job(part) or {}).get('auto')):
            return False
        try:
            now = self.door.ask(note['id'])
        except Exception:      # noqa: BLE001
            return True        # _follow asks again
        return now is None or now['state'] != 'failed'

    def _may_go(self, link, path, open_url, source):
        """The film's size when Android may fetch it, 0 for the old way. The link is tried first, so a dead one, a web page or a full phone is the same error as in the old way."""
        url, headers = pc.split_link(link)
        part = path + '.part'
        if not url.lower().startswith('https://') or any(name.lower() not in PLAIN for name in headers):
            return 0
        if os.path.isfile(part) and pc._note(part).get('source') == source:      # Android cannot go on with a half file
            return 0
        response = open_url(url, headers, 0)
        try:
            size, head = pc._whole(response, 0), response.read(512)
            kind = response.headers.get('Content-Type')
        finally:
            getattr(response, 'close', lambda: None)()
        if not size or not head:
            return 0
        if pc._page(head, kind):
            raise pc.WrongFile('a web page')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if pc.no_room(os.path.dirname(path), size):
            raise _full(size)
        return size

    def _start(self, link, part, source, size):
        """The note of the download that now runs with Android, or None for the old way."""
        if not self._drop(part):      # one of ours whose number was never saved (Kodi ended in between), or an old half file
            return self._later() if part in self.notes() else None      # never noted, so never handed over
        url, headers = pc.split_link(link)
        job = self._job(part) or {}
        note = {'source': source, 'size': size, 'wifi': bool(job.get('auto')), 'id': None}
        if not self._keep(part, note):      # noted before it is handed over: from here on Android may be writing the file, whatever happens
            return None
        try:
            note['id'] = self.door.start(url, headers, part, pc.label(job) if job else os.path.basename(part)[:-len('.part')], note['wifi'])
            if note['id'] is not None and self._keep(part, note):
                pc._write_note(part, source, size, '')      # so a fresh link that ends in another way still finds this file (pc_downloads.run_one)
                return note
        except Exception:      # noqa: BLE001 - it may have begun all the same
            pass
        return None if self._drop(part) else self._later()

    def _later(self):
        raise ConnectionError('Android does not answer.')

    def _follow(self, part, path, note, progress, cancel, last):
        """Until the film is here (True). False: Android could not do it and has let go of the file, so the old way may."""
        silent = 0
        while True:
            if cancel and cancel():
                self._leave(part)
            try:
                now, silent = self.door.ask(note['id']), 0
            except Exception:      # noqa: BLE001
                silent += 1
                if silent >= SILENT:
                    self._later()
                self.sleep(1)
                continue
            if now is None:      # taken away in Android's own list: a person did that
                self._gone(part)
            if now['state'] == 'done':
                if last and last():
                    self._leave(part)
                self._finish(part, path, note)
                return True
            if now['state'] == 'failed':
                return self._failed(part, note, int(now.get('reason') or 0))
            if progress:
                progress(int(now.get('sent') or 0), note['size'])
            self.sleep(1)

    def _leave(self, part):
        """Kodi ends, Wi-Fi is gone or another one goes first: Android goes on. Paused or cancelled: Android stops, and a pause begins from zero."""
        job = self._job(part)
        if not job or job.get('status') not in ('working', 'queued'):
            self._drop(part)      # not sure? sweep() tries again
            if job and job.get('status') == 'paused':
                pc.update(self.folder, job['id'], ('paused',), percent=0, sent=0)
        raise pc.Canceled('stopped')

    def _gone(self, part):
        job = self._job(part)
        self._keep(part, None)
        pc._drop_part({'part': part})
        if job:
            pc.update(self.folder, job['id'], ('queued', 'working'), status='cancelled', rate=0, ended=time.time())
        raise pc.Canceled('stopped')

    def _finish(self, part, path, note):
        """Its real name, when it is the whole film. Android is not told to remove it: that would delete the film."""
        held = pc._half({'part': part})
        head = b''
        if held:
            with open(part, 'rb') as handle:
                head = handle.read(512)
        if held != note['size'] or pc._page(head, ''):
            if not self._drop(part):
                self._later()
            raise pc.WrongFile('not the whole film')
        pc._finish(part, path, held)
        self._keep(part, None)      # not saved? sweep() finds the job done and forgets it then

    def _failed(self, part, note, reason):
        job = self._job(part)
        if not self._drop(part):
            self._later()
        if job:
            pc.update(self.folder, job['id'], percent=0, sent=0)      # nothing is left of it: the page must not promise to go on from there
        if reason == NO_ROOM:
            raise _full(note['size'])
        if 400 <= reason < 600:      # the server's own answer: a link that ran out gets a new one, once (pc_downloads.run_one)
            raise urllib.error.HTTPError('https://file.invalid/', reason, 'The server said no.', None, None)
        return False

    # --- the start of Kodi, and between two downloads

    def sweep(self):
        """Stops what nobody waits for any more: paused, cancelled or removed while no one followed it, or replaced by another source's file."""
        jobs = {job.get('part'): job.get('status') for job in pc.load(self.folder)['jobs'] if job.get('part')}
        for part in self.notes():
            if jobs.get(part) == 'done':
                self._keep(part, None)
            elif jobs.get(part) not in ('queued', 'working'):
                self._drop(part)

    def settle(self, notify=lambda head, text: None):
        """`notify`: the app's own list, never a notice of the phone, which Android has shown already. Once at the start of Kodi, before the loop: what Android finished meanwhile gets its name without asking anybody for a link. -> how many."""
        self.sweep()
        count = 0
        for part, note in self.notes().items():
            job, path = self._job(part), part[:-len('.part')]
            try:
                now = self.door.ask(note['id'])
                if not job or note['id'] is None or not now or now['state'] != 'done':
                    continue      # the loop comes to it: it goes on, or gets a new link
                self._finish(part, path, note)
            except Exception:      # noqa: BLE001 - the loop tries again, and says what is wrong
                continue
            if pc.update(self.folder, job['id'], ('queued', 'working'), status='done', percent=100, path=path, ended=time.time(), size=note['size'], rate=0):
                notify(pc.t(pc.device_words.here('Saved to this PC')), pc.t('%s \u00b7 in Library') % pc.label(job))
                count += 1
            elif pc.status_of(self.folder, job['id']) == 'cancelled':
                pc._remove(path)
        return count


def _full(size):
    error = OSError(errno.ENOSPC, pc.t(pc.device_words.here('Not enough free space on this PC.')))
    error.total = size
    return error

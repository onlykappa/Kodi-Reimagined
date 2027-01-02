"""The next episode's free hosted files, looked for once while this one still plays (next_ahead.py) and taken over by its play.

The checked files wait in a property of the Home window: in memory, never in a file, never in the log. The play takes them once, for that very episode, within FRESH seconds, and then asks
no site again; it only looks whether the file still opens, and takes the next one of that quality when it does not. A play that comes while the search is still running waits for it. A clean "nothing found" is an answer too; one with errors on the way is not, and the play looks itself."""
import json
import threading
import time

import hosted_shelf

PROPERTY = 'KodiIOS.NextHosted'
FRESH = 600          # the files were checked at most this long ago
JUST_CHECKED = 20    # files checked this short ago are not looked at again
RUNNING = 45         # a search marked as running for longer has died with its process


def _read(home):
    try:
        data = json.loads(home.getProperty(PROPERTY) or '{}')
        return data if isinstance(data, dict) else {}
    except (TypeError, ValueError):
        return {}


def opens(item, timeout=6):
    """Does this file still open? The read Kodi makes (bytes=0-), one byte of it."""
    import hosted_sources
    try:
        answer = hosted_sources.default_fetch(item['url'], headers=dict(item.get('headers') or {}, Accept='*/*'), byte_range='bytes=0-', timeout=timeout)
    except Exception:      # noqa: BLE001
        return False
    kind = (answer.get('headers') or {}).get('content-type', '').lower()
    return answer.get('status') in (200, 206) and not kind.startswith('text/html') and 'json' not in kind


def still_open(files, timeout=6):
    """The files without those that no longer open, looked at quality by quality until one does."""
    import own_pipeline
    groups, gone = {}, []

    def look(group):
        for item in group:
            if opens(item, timeout):
                return
            gone.append(item)
    for item in files:
        groups.setdefault(own_pipeline.bucket_of(item.get('quality')), []).append(item)
    threads = [threading.Thread(target=look, args=(group,), daemon=True) for group in groups.values()]
    for thread in threads:
        thread.start()
    end = time.monotonic() + 8
    for thread in threads:
        thread.join(max(0.0, end - time.monotonic()))
    return [item for item in files if item not in gone]


def prepare(values, request, stop, home, begin, kept='', auto=False, log=None, clock=time.time, sleep=time.sleep):
    """One search, blocking. kept: the season's quality is looked for, then nothing more; auto (Best match): the first file; else (the quality is asked) every quality. -> kept anything?"""
    import own_pipeline
    import own_play
    import own_prefetch
    key = own_prefetch.key_of(values)
    if not key or stop.is_set():
        return False
    if kept:
        request = dict(request, prefer=kept)
    home.setProperty(PROPERTY, json.dumps({'key': key, 'at': clock(), 'running': True}))
    answer, scan = None, None
    try:
        own_pipeline.line(log, 'next episode: hosted files are looked for while this one plays')
        scan = begin(request, cancel=stop.is_set, log=log)
        found = scan.wait(own_play.hosted_sources_wait()) if scan is not None else None
        if found:
            shelf = scan.shelf
            shelf.add(found)
            if not auto and not (kept and kept in shelf.boxes()):
                shelf.asked.set()
                while shelf.looking() and not stop.is_set() and not (kept and kept in shelf.boxes()):
                    sleep(0.1)
            scan.stop()
            with shelf.lock:
                files = list(shelf.files)
            answer = {'key': key, 'at': clock(), 'files': files}
        elif scan is not None and scan.outcome.get('clean_none'):
            answer = {'key': key, 'at': clock(), 'files': []}
        if answer is not None and not stop.is_set():
            home.setProperty(PROPERTY, json.dumps(answer))
            own_pipeline.line(log, 'next episode: %d hosted file(s) ready' % len(answer['files']))
            return True
    except Exception as error:      # noqa: BLE001 - the play looks itself
        own_pipeline.line(log, 'next episode: hosted files not prepared (%s)' % type(error).__name__)
    if scan is not None:
        scan.stop()
    home.clearProperty(PROPERTY)
    return False


class Ready(object):
    """What was prepared, in the shape of hosted_sources.Scan. `begin()` starts the play's own search, when a running preparation ends without an answer."""
    def __init__(self, home, key, begin=None, files=None, look=False, timeout=6):
        self.home, self.key, self.begin = home, key, begin
        self.outcome, self.found, self.scan = {}, None, None
        self.shelf = hosted_shelf.Shelf(0)
        self.waiting, self.look = files is None, look and bool(files)
        self.timeout = timeout      # seconds one look may take
        if files is not None:
            self._answer(files)

    vpn_refused = property(lambda self: bool(getattr(self.scan, 'vpn_refused', False)))

    def _fill(self, files):
        import hosted_memory
        self.waiting = False
        for item in files:
            if not hosted_memory.unopened({'file': item}, self.home):
                self.shelf.add(item)
        self.found = self.shelf.files[0] if self.shelf.files else None

    def _answer(self, files):
        """What the preparation found. Nothing at all: it left out 111477, which is asked only for a Play, so this play asks that one."""
        self._fill(files)
        if files and not self.found:      # Kodi could not open any of them a moment ago: this play looks itself
            self.look, self.scan = False, self.begin() if self.begin else None
            return
        part = getattr(self.begin, 'part', None)
        if not files and part:
            self.scan = part('111477')

    def wait(self, seconds=25, check=None, offers=False):
        """offers: passed on to the play's own search (hosted_sources.Scan.wait); what was prepared is checked already."""
        end = time.monotonic() + seconds
        while self.waiting:
            data = _read(self.home)
            if data.get('key') == self.key and data.get('files') is not None:
                self.home.clearProperty(PROPERTY)
                self._answer(data['files'])
            elif data.get('key') != self.key:      # it ended without an answer
                self.waiting = False
                self.scan = self.begin() if self.begin else None
            elif (check and check()) or time.monotonic() >= end:
                return None
            else:
                time.sleep(0.1)
        if self.look:
            self.look = False
            files = still_open(self.shelf.files, self.timeout)
            self.shelf = hosted_shelf.Shelf(0)
            self._fill(files)
            if not files:
                self.scan = self.begin() if self.begin else None
        if self.scan is None:
            return None if check and check() else self.found
        self.shelf = self.scan.shelf
        left = max(0.0, end - time.monotonic())
        return self.scan.wait(left, **dict({} if check is None else {'check': check}, **({'offers': True} if offers else {})))

    def stop(self):
        self.shelf.closed.set()
        if self.scan is not None:
            self.scan.stop()


def take(values, home, begin=None, clock=time.time):
    """The files prepared for this play, or None."""
    import own_prefetch
    data = _read(home)
    if not data or data.get('key') != own_prefetch.key_of(values):
        return None
    try:
        age = clock() - float(data.get('at') or 0)
    except (TypeError, ValueError):
        return None
    if data.get('running'):
        return Ready(home, data['key'], begin) if -5 < age < RUNNING else None
    home.clearProperty(PROPERTY)
    return Ready(home, data['key'], begin, data.get('files') or [], look=age > JUST_CHECKED) if -5 < age < FRESH else None

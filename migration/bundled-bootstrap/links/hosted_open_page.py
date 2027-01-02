"""The free hosted files of a film, looked for while its page is open, and taken over by its Play (Sir, 2026-12-31: yes to exactly this).

The search begins only once the page has stood still (search_ahead.py), only where the hosted files are the route, once per film in FRESH seconds, and never at 111477, which allows few
requests: Play asks that one itself, as before. It ends when the page is left.
It runs in the service, Play in a Python of its own: they meet in a property of the Home window, in memory only. Each checked file is there the moment it is found, so a Play pressed in
the middle opens its card with what there is and goes on from there: no site is asked twice. A file checked longer than JUST_CHECKED seconds ago shows its box at once and is looked at
again meanwhile, one byte. No address and no title goes into the log. Python 3.8."""
import json
import threading
import time

import hosted_shelf

PROPERTY = 'KodiIOS.PageHosted'
SEEN = 'KodiIOS.PageHosted.Seen'
FRESH = 600          # seconds: so long the files are used, and so long no second search is made for the same film
JUST_CHECKED = 20
RUNNING = 45         # a search marked as running for longer has died with its process
FILMS = 6            # so many films' files are kept
AN_HOUR = 20         # searches from open pages at most: respect every limit (Sir, 2026-12-31). Play always searches
SECONDS = 30         # hosted_sources.SCAN_SECONDS: the longest a play looks


def _read(home, name=PROPERTY):
    try:
        data = json.loads(home.getProperty(name) or '{}')
        return data if isinstance(data, dict) else {}
    except (TypeError, ValueError):
        return {}


def _put(home, key, entry):
    data = _read(home)
    data.pop(key, None)
    if entry is not None:
        data[key] = entry
    home.setProperty(PROPERTY, json.dumps(dict(list(data.items())[-FILMS:])))


def seen(home, key, clock=time.time):
    """This film's sites were asked now: by a page, or by a play itself."""
    if key:
        now = clock()
        home.setProperty(SEEN, json.dumps(dict({k: at for k, at in _read(home, SEEN).items() if 0 <= now - at < FRESH}, **{key: now})))


def due(home, key, clock=time.time):
    return bool(key) and not 0 <= clock() - (_read(home, SEEN).get(key) or 0) < FRESH


class Count(object):
    """How many searches this made in the last hour, for the log: what it costs the sites."""
    def __init__(self, clock=time.time):
        self.clock, self.times = clock, []

    def room(self):
        now = self.clock()
        return len([at for at in self.times if now - at < 3600]) < AN_HOUR

    def one(self):
        now = self.clock()
        self.times = [at for at in self.times if now - at < 3600] + [now]
        return len(self.times)


def look(key, request, cancel, home, begin, kept='', auto=False, log=None, clock=time.time, sleep=time.sleep):
    """One search, blocking. kept: the quality this season is watched in, auto (Best match): then one file is enough; else every quality. -> how many files."""
    import hosted_sources
    seen(home, key, clock)
    entry = {'at': clock(), 'running': True, 'files': [], 'offers': []}
    _put(home, key, entry)
    scan, had = None, {}
    try:
        scan = begin(dict(request, prefer=kept) if kept else request, cancel)
        if scan is not None and not (kept or auto):
            scan.shelf.asked.set()
        while scan is not None:
            busy = scan.busy()
            with scan.shelf.lock:
                files = list(scan.shelf.files)
                offers = [item for one in scan.shelf.offers.values() for item in one.values()]
            for item in files:
                had.setdefault(item['url'], dict(hosted_sources.checked(item), at=clock()))
            now = dict(entry, files=list(had.values()), offers=offers)
            if now != entry:
                entry = now
                _put(home, key, entry)
            boxes = scan.shelf.boxes(checked=True)
            if not busy or cancel() or (auto and boxes) or (kept and kept in boxes):
                break
            sleep(.1)
    finally:
        left = bool(cancel())
        if scan is not None:
            scan.stop()
        clean = bool(scan is not None and scan.outcome.get('clean_none')) and not left
        _put(home, key, dict(entry, running=False, offers=[], stopped=left, clean=clean) if had or clean else None)
    if log:
        log('search ahead: %d hosted file(s) ready%s' % (len(had), ', the page was left' if left else ''))
    return len(had)


def first_choice(home, key, clock=time.time):
    """The checked file a Play of this film would most likely take, or None: the best of what its page found."""
    import own_pipeline
    boxes = {}
    for item in (_read(home).get(key) or {}).get('files') or [] if key else []:
        if 0 <= clock() - (item.get('at') or 0) < FRESH:
            boxes.setdefault(hosted_shelf.bucket(item), item)
    ranked = own_pipeline.rank([hosted_shelf.row(item) for item in boxes.values()]) if boxes else []
    return ranked[0]['file'] if ranked else None


def take(key, home, begin, part=None, log=None, kept=None, clock=time.time):
    """What the page's search has for this play, in the shape of hosted_sources.Scan, or None: then the play searches by itself.
    begin(): the play's own search; part('111477') / part('rest'): that one site, or all the others."""
    entry = _read(home).get(key) if key else None
    if not entry or not 0 <= clock() - float(entry.get('at') or 0) < FRESH:
        return None
    running = entry.get('running') and clock() - entry['at'] < RUNNING
    files = [item for item in entry.get('files') or [] if 0 <= clock() - (item.get('at') or 0) < FRESH]
    if not (running or files or entry.get('clean')):
        return None
    if part is None:
        return None
    return Taken(key, home, [begin() if entry.get('stopped') else part('111477')], lambda: part('rest'), kept, clock)


class Taken(object):
    """The page's files and what the play still asks itself, on one shelf."""
    def __init__(self, key, home, scans, again, kept=None, clock=time.time, opens=None):
        self.key, self.home, self.again, self.clock, self.opens = key, home, again, clock, opens
        self.scans = [scan for scan in scans if scan is not None]
        self.outcome, self.found, self.looks, self.good, self.old, self.clean = {}, None, 0, False, set(), False
        self.shelf = hosted_shelf.Shelf(SECONDS)
        self.shelf.kept, self.shelf.lanes = kept, 1
        self.lock = threading.Lock()
        self._copy(True)
        threading.Thread(target=self._feed, daemon=True).start()

    vpn_refused = property(lambda self: any(getattr(scan, 'vpn_refused', False) for scan in self.scans))

    def _offers(self, lane, items):
        with self.shelf.lock:
            old = list(self.shelf.offers.get(lane, {}).values())
        urls = {item.get('url') for item in items}
        for item in old:
            if item['url'] not in urls:
                self.shelf.offer(lane, item, True)
        for item in items:
            self.shelf.offer(lane, dict(item, size=item['size'] / hosted_shelf.GIB))      # it counts in GB there

    def _copy(self, first=False):
        """-> True while the page's search runs."""
        entry = _read(self.home).get(self.key) or {}
        running = bool(entry.get('running')) and self.clock() - entry['at'] < RUNNING
        old = {}
        with self.shelf.lock:
            have = {item['url'] for item in self.shelf.files} | self.old
        for item in entry.get('files') or []:
            file = {k: v for k, v in item.items() if k != 'at'}
            if first and self.clock() - (item.get('at') or 0) > JUST_CHECKED:
                old.setdefault(hosted_shelf.bucket(file), []).append(file)
            elif file['url'] not in have:      # one of the old ones comes from _look alone
                self.shelf.add(file)
        if first:
            self.old, self.looks = {file['url'] for files in old.values() for file in files}, len(old)
            for quality, files in old.items():
                self._offers('look ' + quality, files[:1])
                threading.Thread(target=self._look, args=(quality, files), daemon=True).start()
        self._offers('page', (entry.get('offers') or []) if running else [])
        self.clean = bool(entry.get('clean'))
        return running

    def _look(self, quality, files):
        import hosted_ahead
        try:
            for number, file in enumerate(files):
                if self.shelf.closed.is_set():
                    return
                self._offers('look ' + quality, [file])
                if (self.opens or hosted_ahead.opens)(file, 6):
                    self.good = True
                    for one in files[number:]:
                        self.shelf.add(one)
                    return
        finally:
            self.shelf.offer('look ' + quality)
            with self.lock:
                self.looks -= 1

    def _feed(self):
        try:
            looked = bool(self.old)
            while not self.shelf.closed.is_set() and time.monotonic() < self.shelf.end:
                busy = [scan.busy() for scan in self.scans]      # asked before their files are read: nothing found in between is missed
                with self.lock:
                    looking = self.looks > 0
                wish = self.shelf.tapped      # a quality that was tapped: passed on, and whether any of them may still have it
                for scan in self.scans:
                    scan.shelf.tapped = wish
                may = any(one and (not scan.shelf.lanes or scan.shelf.may(wish)) for one, scan in zip(busy, self.scans))
                running = self._copy()
                for number, scan in enumerate(self.scans):
                    if self.shelf.asked.is_set():
                        scan.shelf.asked.set()
                    with scan.shelf.lock:
                        files, offers = list(scan.shelf.files), [item for one in scan.shelf.offers.values() for item in one.values()]
                        self.shelf.spare = self.shelf.spare or scan.shelf.spare
                    for item in files:
                        self.shelf.add(item)
                    self._offers('own %d' % number, offers)
                with self.shelf.lock:
                    self.shelf.left = {'page': set(hosted_shelf.own_pipeline.BUCKETS) - {wish}} if wish and not (may or running or looking or looked and not self.good) else {}
                if looked and not looking and not self.good:      # none of them opens any more: the sites are asked again
                    looked = False
                    scan = self.again()
                    if scan is not None:
                        self.scans.append(scan)
                    continue
                if not (running or looking or any(busy)):
                    self.outcome['clean_none'] = not self.shelf.files and self.clean and all(scan.outcome.get('clean_none') for scan in self.scans)
                    return
                time.sleep(.1)
        finally:
            for lane in list(self.shelf.offers):
                self.shelf.offer(lane)
            self.shelf.lanes = 0

    def busy(self):
        return self.shelf.looking()

    def wait(self, seconds=25, check=None, offers=False):
        """As hosted_sources.Scan.wait."""
        end = time.monotonic() + max(0.0, seconds)
        while True:
            busy = self.shelf.looking()      # before the files are read
            if self.shelf.closed.is_set():
                return None
            if check is not None:
                try:
                    left = bool(check())
                except Exception:      # noqa: BLE001 - one that fails counts as no cancel
                    left = False
                if left:
                    self.stop()
                    return None
            with self.shelf.lock:
                files = list(self.shelf.files)
            if files:
                self.found = dict(files[0], alternatives=files[1:])
                return self.found
            if offers:
                first = next(iter(self.shelf.boxes().values()), None)
                if first:
                    return first
            if not busy or time.monotonic() >= end:
                return None
            time.sleep(.05)

    def stop(self):
        self.shelf.closed.set()
        for scan in self.scans:
            scan.stop()

"""The file a hosted film goes on with when its host holds it back (HOME PC, 2026-12-31: four plays of three films stood still 9 to 22 s after the first picture; twice nothing followed, twice only a message).

stream_recovery.py asks for it as soon as the picture stands still, and takes it when the picture has not moved after 10 s: the same quality, from another host, at the same second.
First the files the play's own search had already checked, then one quiet search that leaves out every host that was lost. A host that held a film back is remembered for SLOW_FOR
seconds, in memory only: whatever else has the film goes first then (hosted_sources asks 111477 last, the remembered link is not used). No address goes into the log."""
import json
import threading
import time

LOOK_FOR = 30        # seconds one search for another file may take (hosted_sources.SCAN_SECONDS)
AGAIN = 120          # a search that found nothing is not made again for the same film before this
SLOW_FOR = 1800      # so long a host that held a film back comes last
BIGGER = 2.0         # a file more than this many times bigger than the lost one is only taken when there is no other
SLOW = 'KodiIOS.Own.SlowHosts'


def _held(home, now):
    try:
        return {host: until for host, until in json.loads(home.getProperty(SLOW) or '{}').items() if 0 < until - now <= SLOW_FOR}
    except Exception:      # noqa: BLE001
        return {}


def slow(home, clock=time.time):
    """The hosts (families) that held a film back in the last SLOW_FOR seconds."""
    return sorted(_held(home, clock()))


def note_slow(home, host, clock=time.time):
    if host:
        home.setProperty(SLOW, json.dumps(dict(_held(home, clock()), **{host: clock() + SLOW_FOR})))


def pick(files, quality, leave, size=0, last=False):
    """The file to go on with: of this quality, on none of these hosts, about as big as the lost one; a much bigger one only at the end of the search (`last`)."""
    import own_pipeline
    from stream_recovery import host_of
    fit = [item for item in files if item.get('url') and item.get('size') and own_pipeline.bucket_of(item.get('quality')) == quality and host_of(item['url']) not in leave]
    near = [item for item in fit if not size or item['size'] <= size * BIGGER]
    return near[0] if near else min(fit, key=lambda item: item['size']) if fit and last else None


def find(link, stop, log=None, home=None, start=None, opens=None, sleep=time.sleep):
    """-> a checked file, or None. Blocking. `link`: what plays (stream_recovery.note_link)."""
    import hosted_ahead
    import own_pipeline
    import stream_recovery
    quality, size = link.get('quality') or '', float((link.get('file') or {}).get('size') or 0)
    leave = {link.get('host')} | set(link.get('lost_hosts') or ()) | set(slow(home) if home is not None else ())
    leave.discard('')
    leave.discard(None)
    if not quality:
        return None
    known = list(link.get('others') or [])
    while known and not stop():
        item = pick(known, quality, leave, size, last=True)
        if item is None:
            break
        if (opens or hosted_ahead.opens)(item, 3):
            return item
        known.remove(item)
    values = {k: v for k, v in (link.get('values') or {}).items() if k not in stream_recovery.OWN_VALUES}
    scan = (start or search)(values, quality, sorted(leave), stop, log)
    if scan is None:
        return None
    try:
        shelf = scan.shelf
        found = scan.wait(LOOK_FOR, check=stop)
        if found:
            shelf.add(found)
        shelf.asked.set()      # the first file may be of another quality: the sources go on until this one is there
        while not stop():
            looking = shelf.looking()
            with shelf.lock:
                files = list(shelf.files)
            item = pick(files, quality, leave, size, last=not looking)
            if item or not looking:
                return item
            sleep(0.1)
        return None
    finally:
        scan.stop()


def search(values, quality, leave, stop, log=None):
    """The same search the play makes, for one quality, without these hosts -> the running scan, or None (the hosted files are not in use here, the title cannot be read)."""
    import debrid_pick
    import hosted_sources
    import own_pipeline
    import own_play
    if not hosted_sources.enabled(profile=own_play.profile_dir()):
        return None
    request = own_pipeline.request_from_params(values, enrich=own_play.tv_details if values.get('type') == 'episode' else None, offset=own_play.season_offset)
    if request is None or stop():
        return None
    who = {'after_debrid': True} if debrid_pick.signed_in() else {'has_debrid': False}
    return hosted_sources.start(dict(request, prefer=quality, only=quality, leave_hosts=leave), cancel=stop, log=log, **who)


class Spare(object):
    """One look at a time, on its own thread, for the film on screen."""
    def __init__(self, look, clock=time.monotonic, log=lambda text: None, offline=lambda: False):
        self.look, self.clock, self.log, self.offline = look, clock, log, offline
        self.blind = False      # the last look was made without internet: what it did not find says nothing
        self.lock = threading.Lock()
        self.key = self.file = None
        self.running, self.at, self.end = False, 0.0, threading.Event()

    @staticmethod
    def _key(link):
        return link.get('asked'), link.get('url')

    def start(self, link):
        with self.lock:
            if self.key == self._key(link) and (self.running or self.file or self.clock() - self.at < AGAIN):
                return
            self.end.set()
            self.end = end = threading.Event()
            self.key, self.file, self.running, self.at = self._key(link), None, True, self.clock()
        self.log('lost stream: looking for another file while it stands still')
        threading.Thread(target=self._work, args=(dict(link), end), daemon=True).start()

    def _work(self, link, end):
        file, blind = None, self._no_line()
        try:
            file = self.look(link, end.is_set)
        except Exception as error:      # noqa: BLE001 - the old way stays
            self.log('lost stream: no other file (%s)' % type(error).__name__)
        blind = file is None and (blind or self._no_line())      # before and after: the signal may come back in the middle of it
        with self.lock:
            if self.end is not end or end.is_set():
                return
            self.file, self.blind, self.running, self.at = file, blind, False, self.clock()
        self.log('lost stream: another file is ready' if file else 'lost stream: looked without internet' if blind else 'lost stream: no other file of this quality')

    def found(self, link):
        with self.lock:
            return self.file if self.key == self._key(link) else None

    def _no_line(self):
        try:
            return bool(self.offline())
        except Exception:      # noqa: BLE001
            return True        # not known: the patient way

    def nothing(self, link):
        """Looked for with the internet there, and there is no other one."""
        with self.lock:
            return self.key == self._key(link) and not self.running and not self.file and not self.blind

    def drop(self):
        with self.lock:
            self.end.set()
            self.key, self.file, self.running = None, None, False

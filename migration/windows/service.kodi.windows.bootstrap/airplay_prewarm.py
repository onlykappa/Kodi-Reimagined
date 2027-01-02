"""Play on TV, made near instant (advisor order, 2026-12-15: tap to the TV's picture in 20 s, it was 100 to 129 s).

When a streamed video that the TV cannot play as it is (Matroska, AVI, TS) has played steadily for a few seconds, the service starts the remux into an MP4 in the background
(the same Converter the tap used to start), in a folder named from the source. The tap then finds the file ready, or still being made, and only waits for the rest.
Cancel works while it waits; backing out leaves the file for the next tap. The service removes a folder nobody claimed when the video changes or stops.

Never started for: a loopback link (the app's own Drive and relay paths), a live playlist, a link with headers, a link that does not answer ranges when its size is needed, or a disk without room.
Compatible with Kodi's embedded Python 3.8. Nothing here is logged with an address or a name."""
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time

ROOT = os.path.join(tempfile.gettempdir(), 'kodi-windows-prewarm')
STEADY = 12          # seconds the same video has played before the background run starts (the picture on this PC is never starved at its start)
BEAT = 2.0           # the run writes its heartbeat this often; a state without one for QUIET seconds is dead
QUIET = 20.0
GRACE = 120.0        # an unclaimed run is kept this long after its video stops
STALE = 6 * 3600     # old folders from an earlier Kodi are removed at start
MAX_BYTES = 60 * 1024 ** 3
BLOCKED_HOSTS = ('drive.google', 'googleusercontent', 'googleapis')


def key(source):
    return hashlib.sha1(str(source).encode('utf-8')).hexdigest()[:16]


def folder_for(source, root=None):
    return os.path.join(root or ROOT, key(source))


def read_state(folder):
    try:
        with open(os.path.join(folder, 'state.json'), encoding='utf-8') as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def write_state(folder, **values):
    state = read_state(folder)
    state.update(values)
    state['beat'] = time.time()
    os.makedirs(folder, exist_ok=True)
    temp = os.path.join(folder, 'state.tmp')
    with open(temp, 'w', encoding='utf-8') as handle:
        json.dump(state, handle)
    os.replace(temp, os.path.join(folder, 'state.json'))


def quiet(state, now=None):
    return (now or time.time()) - float(state.get('beat') or 0) > QUIET


def claim(folder):
    try:
        with open(os.path.join(folder, 'claimed'), 'w') as handle:
            handle.write(str(time.time()))
    except OSError:
        pass


def release(folder):
    try:
        os.remove(os.path.join(folder, 'claimed'))
    except OSError:
        pass


def claimed(folder):
    return os.path.isfile(os.path.join(folder, 'claimed'))


def existing(source, root=None, sound=0):
    """The folder of a background run for this source that a tap may use (running with a live heartbeat, or done), else None: also when it has another sound track than the one wanted."""
    folder = folder_for(source, root)
    state = read_state(folder)
    if int(state.get('sound') or 0) != sound:
        return None
    if state.get('status') == 'done' and os.path.isfile(os.path.join(folder, 'video.mp4')):
        return folder
    if state.get('status') == 'running' and not quiet(state):
        return folder
    return None


def tap_busy(source, root=None):
    """True while a tap (not the background run) is making the file for this source: the service must not start a second run beside it. Owner 2026-12-15, build 153: a 5 GB episode
    was fetched twice at once (the tap's convert and the background run 8 s later), 16 connections made the link refuse, each copy crawled at 1.3 MB/s and the TV never got it."""
    state = read_state(folder_for(source, root))
    return state.get('status') == 'tap' and not quiet(state)


def tap_mark(source, root=None):
    """The tap's heartbeat for as long as it is making the file; returns a function that stops it and removes the mark. Never raises."""
    folder = folder_for(source, root)
    stop = threading.Event()

    def mark():
        try:
            if read_state(folder).get('status') in (None, 'tap', 'failed'):
                write_state(folder, status='tap')
        except Exception:
            pass

    def beat():
        while not stop.wait(BEAT):
            mark()
    mark()      # at once: the service's next look must already see it
    thread = threading.Thread(target=beat, name='kodi-windows-tap-mark', daemon=True)
    thread.start()

    def done():
        stop.set()
        thread.join(3)
        try:
            if read_state(folder).get('status') == 'tap':
                shutil.rmtree(folder, ignore_errors=True)
        except Exception:
            pass
    return done


def eligible(source, own=False):
    """A web link worth remuxing ahead of the tap: not loopback, not a live playlist, no headers, not a Drive host. `own`: the video was started by the app's own stream route
    (action=own_play), so its loopback link is the stream broker, which is fine to read ahead; the Drive proxy is never an own_play link (quota)."""
    low = str(source or '').lower()
    if not low.startswith(('http://', 'https://')) or '|' in low:
        return False
    host = low.split('//', 1)[1].split('/', 1)[0].split('@')[-1].split(':')[0]
    if (host in ('127.0.0.1', 'localhost', '::1', '[::1]') and not own) or any(x in host for x in BLOCKED_HOSTS):
        return False
    path = low.split('?')[0]
    return not (path.endswith(('.m3u8', '.mpd')) or '.m3u8' in low)


def room(size, free):
    """True when the disk has space for the file (the local copy of the source plus the MP4, plus a margin)."""
    if size:
        return size <= MAX_BYTES and free >= size * 2.3 + 2 * 1024 ** 3
    return free >= 20 * 1024 ** 3


def sweep(root=None, now=None):
    """Remove folders nobody claimed that are older than STALE (an earlier Kodi run's)."""
    root = root or ROOT
    removed = 0
    now = now or time.time()
    try:
        names = os.listdir(root)
    except OSError:
        return 0
    for name in names:
        folder = os.path.join(root, name)
        state = read_state(folder)
        if not claimed(folder) and now - float(state.get('beat') or os.path.getmtime(folder)) > STALE:
            shutil.rmtree(folder, ignore_errors=True)
            removed += 1
    return removed


class Run(object):
    """One background remux: a worker thread running Converter.prepare() and keeping the state file up to date."""

    def __init__(self, source, make, folder):
        self.source, self.make, self.folder = source, make, folder
        self.converter = None
        self.thread = None
        self.finished = threading.Event()
        self.dropped = False

    def start(self):
        write_state(self.folder, status='running', began=time.time())
        self.thread = threading.Thread(target=self._work, name='kodi-windows-prewarm', daemon=True)
        self.thread.start()
        threading.Thread(target=self._beat, name='kodi-windows-prewarm-beat', daemon=True).start()

    def _beat(self):
        while not self.finished.wait(BEAT):
            try:
                if not self.dropped:
                    write_state(self.folder)
            except Exception:
                pass

    def _work(self):
        try:
            self.converter = self.make(self.folder)
            write_state(self.folder, sound=getattr(self.converter, 'sound', 0))
            out = self.converter.prepare()
            if self.dropped:
                return
            if out and os.path.isfile(out):
                write_state(self.folder, status='done', says=self.converter.says, subtitles=self.converter.subtitle_count, english=self.converter.english_state,
                            mb=os.path.getsize(out) // (1024 * 1024))
            else:
                write_state(self.folder, status='failed')
        except Exception as error:   # noqa: BLE001 - a background run must never reach the person
            try:
                write_state(self.folder, status='failed', why=type(error).__name__)
            except Exception:
                pass
        finally:
            self.finished.set()

    def cancel(self):
        if self.converter is not None:
            self.converter.cancelled.set()
            process = self.converter.process
            if process is not None and process.poll() is None:
                try:
                    process.kill()
                except Exception:
                    pass

    def drop(self):
        """Stop and remove, unless a tap has claimed the file."""
        if claimed(self.folder):
            return False
        self.dropped = True
        self.cancel()
        if self.thread is not None:
            self.thread.join(5)
        shutil.rmtree(self.folder, ignore_errors=True)
        return True


def run(xbmc, xbmcvfs, monitor, log, make_converter, clock=time.monotonic, skip=lambda: False):
    """The service thread: watches what plays and starts one background run per steady streamed video. `make_converter(source, folder)` builds the Converter. Never raises.
    `skip()` true: no run starts (the live remux, airplay_stream, is on). PC 2026-12-18: the whole-file run began 12 s into the video, before the tap; a running one makes
    the tap adopt it (whole file, 4+ min for 1.5 GB), and it would share the debrid link's two connections with the live remux."""
    sweep()
    current = {'source': None, 'since': None, 'run': None, 'tried': set(), 'stopped': None}
    while not monitor.waitForAbort(1.0):
        try:
            playing = xbmc.Player().isPlayingVideo()
            source = xbmc.Player().getPlayingFile() if playing else None
            now = clock()
            if source != current['source']:
                previous = current['run']
                if previous is not None and current['stopped'] is None:
                    current['stopped'] = now
                if previous is not None and source is not None:      # another video started: the old run goes at once
                    if previous.drop():
                        log('prewarm: dropped (another video)')
                    current['run'] = None
                current['source'], current['since'] = source, (now if source else None)
                if source is None:
                    current['stopped'] = current['stopped'] or now
                else:
                    current['stopped'] = None
            if source is None:
                if current['run'] is not None and now - (current['stopped'] or now) > GRACE:
                    if current['run'].drop():
                        log('prewarm: dropped (playback ended)')
                    current['run'] = None
                continue
            try:
                own = 'action=own_play' in (xbmc.getInfoLabel('Player.Filenameandpath') or '')
            except Exception:   # noqa: BLE001
                own = False
            if current['run'] is not None or source in current['tried'] or now - current['since'] < STEADY:
                continue
            try:
                live = bool(skip())
            except Exception:   # noqa: BLE001
                live = False
            if live:
                current['tried'].add(source)
                log('prewarm: not started, the live remux is on (the TV starts from the first segments)')
                continue
            if not eligible(source, own):
                current['tried'].add(source)
                log('prewarm: not started, this link is not eligible (own stream route %s, %s)' % (own, 'loopback' if '127.0.0.1' in str(source) else 'web link'))
                continue
            current['tried'].add(source)
            folder = folder_for(source)
            if existing(source):
                continue
            if tap_busy(source):
                log('prewarm: not started, the tap is already making this file')
                continue
            try:
                import airplay_relay
                size, _ = airplay_relay.upstream_head(source, timeout=8)
            except Exception:
                size = None
            os.makedirs(ROOT, exist_ok=True)
            if not room(size, shutil.disk_usage(ROOT).free):
                log('prewarm: no room on the disk, not started')
                continue
            maker = make_converter(source)
            if maker is None:
                log('prewarm: not started, nothing to convert (an MP4 or no ffmpeg)')
                continue
            shutil.rmtree(folder, ignore_errors=True)
            job = Run(source, maker, folder)
            job.start()
            current['run'] = job
            log('prewarm: started in the background (%s MB)' % ((size or 0) // 1048576))
        except Exception as error:   # noqa: BLE001
            log('prewarm: %s' % type(error).__name__)

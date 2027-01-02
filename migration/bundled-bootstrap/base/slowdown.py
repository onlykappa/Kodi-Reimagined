"""Work never stops; it only slows down while a video or AirPlay plays (owner, build 192: "stuff should ALWAYS be moving
even if an AirPlay movie is playing, just slower"). Build 193 replaces every playback hold (service.py idle(),
preparation.paused, Sink.hold, DriveStream.hold, the AllDebrid copy's keep_going) with this one rule:

- reason() is 'airplay' while AirPlay plays, 'video' while Kodi plays a video, '' otherwise. The service tells it
  (configure) from Player.HasVideo and airplay.busy; it is never guessed from a page.
- Each worker calls Gate.after(seconds) after a piece of work that took `seconds` (a Drive block read, an upload
  piece, an AllDebrid copy piece, a converter progress tick). While slowed it rests so that it is busy only SHARE of
  the time: the line and the CPU are left to the video.
- AirPlay must not stutter: the TV reads the movie from Kodi's in-app server, whose request lines (KodiAirPlay
  "GET /video/x 206 1834567 B 412 ms") come through airplay.relay. A slow read (STRAIN_MS) cuts the share to
  STRAINED for STRAIN_HOLD seconds.
- The owner's Pause (transfer_control) is not this: it stays a real pause.
"""
import re
import threading
import time

SHARE = {'video': 0.35, 'airplay': 0.25, 'buffering': 0.05, 'sports': 0.10}
# 'sports': a Sports page is opening or open (owner log 31acf32c, iPhone 16, build 1075: a Drive video preparation started one second before the Sports tap and the hub took 4.9 s
# to its first frame, 3.4 s of it in one load). Background work rests to a tenth of the time then; it is not held, and a video or AirPlay still takes priority.
# Build 206 (owner, build 205: seeking an Umbrella episode "completely nearly broke the app ... it should use download
# speeds"): a share of the time still let a background read take the whole line in bursts (an AllDebrid copy read
# 32 MB in 2.4 s, 13 MB/s, while the episode played). Downloads get a speed cap while something plays, and none at all
# while Kodi buffers (after a seek, a stall): they wait until its buffer is full again. Uploads keep the time share.
CAP = {'video': 1.0 * 1024 * 1024, 'airplay': 1.0 * 1024 * 1024, 'buffering': 0.0}   # bytes/s for background downloads
HOLD = ('video', 'buffering')   # build 208: Kodi playing a video holds all background work (AirPlay only slows it)
BUFFER_WAIT = 30.0        # the longest one wait for Kodi's buffer (then a cap of 0.25 MB/s for that piece)
STRAINED = 0.08           # share while the TV's reads are slow
STRAIN_MS = 1500          # one TV read slower than this (for a sizeable range) counts as strain
STRAIN_BYTES = 256 * 1024
STRAIN_HOLD = 60
MAX_REST = 8.0            # never rest longer than this at once (a Stop or Pause is noticed within it)
WORDS = {'airplay': 'Slower while AirPlay plays', 'video': 'Slower while a video plays', 'buffering': 'Waiting while a video opens or buffers'}
# ISSUE-261: a write the TV gave up on is logged with a minus sign ("-200 786432 B 11995 ms: Receiver write failed").
SERVED = re.compile(r'^(?:GET|HEAD) /\S+ (?:bytes=\S+ )?(-?\d{3}) (\d+) B (\d+) ms')
# Apple's player saying the TV went without a segment, and KodiAirPlay's own note that the TV waits for one.
TV_STARVED = ('Media file not received', 'No response for media file', 'the TV is waiting for a video segment')
STRAIN_WAIT = 30.0        # ISSUE-261: while the TV is short of the movie, background work waits (at most this per piece)
STRAIN_CAP = 0.25 * 1024 * 1024   # then a background download keeps under this until the TV keeps up again

# ISSUE-309 (owner, build 477, log 47ee1590: "Umbrella still takes 20 seconds to open, then it glitches for a second"):
# the rule above only saw Player.HasVideo and Player.Caching. While Umbrella resolved a link and Kodi opened the file
# (9 s, before any video exists) and in the first seconds of playback, an AllDebrid 4K copy and an AirPlay preparation
# downloaded at full speed: Drive pieces went from 0.3 s to 3-9 s, the stream cache missed its 5 s opening budget once
# (direct, 28 s), and the audio stalled 4 s after the picture. A play starting (the watch add-on's KodiIOS.Open mark)
# now counts as 'buffering' (background downloads wait) until the video has played SETTLE seconds, OPENING_LIMIT at most.
OPENING_LIMIT = 120.0
SETTLE = 15.0
# Owner, 2026-11-25 (build 698 log 8e545f74): Library status said "Paused for playback" for a download while nothing played: choosing Download left the "a play is opening" mark (KodiIOS.Open,
# via elementum) up for its 120 s, and background work waited the whole time with no way to say "go on". Resume now (Library status) sets KodiIOS.ForceRun for FORCE_SECONDS: while nothing is
# playing, caching or casting, the opening mark does not hold work.
FORCE_PROPERTY = 'KodiIOS.ForceRun'
FORCE_SECONDS = 180.0
MARKS = ('KodiIOS.Open', 'KodiIOS.OpenResolved', 'KodiIOS.OpenWanted')
_play = {'video_since': None, 'asked': 0.0}


def force_run(window, now=None, seconds=FORCE_SECONDS):
    """Resume now: work that waits only for an opening that never became a video goes on. Returns the time the release ends."""
    now = time.time() if now is None else now
    for name in MARKS:
        window.clearProperty(name)
    until = now + seconds
    window.setProperty(FORCE_PROPERTY, repr(until))
    _play['asked'] = 0.0
    return until


def forced_until(raw):
    try:
        return float(raw or 0)
    except (TypeError, ValueError):
        return 0.0


def play_reason(airplay, caching, has_video, open_raw, now=None, forced=0.0, sports=False):
    """reason() for the service: 'airplay' | 'buffering' | 'video' | ''. open_raw is the KodiIOS.Open property
    ({"t": time the play was asked for, "via": ...}); the opening and the first SETTLE s of the video hold downloads."""
    now = time.time() if now is None else now
    if has_video:
        if _play['video_since'] is None:
            _play['video_since'] = now
    else:
        _play['video_since'] = None
    if airplay:
        return 'airplay'
    if caching:
        return 'buffering'
    if forced and now < forced and not has_video:
        _play['asked'] = 0.0
        return 'sports' if sports else ''           # Resume now: nothing is playing, caching or casting; an opening mark that never became a video holds nothing
    asked = 0.0
    try:
        import json
        asked = float((json.loads(open_raw) or {}).get('t') or 0) if open_raw else 0.0
    except (ValueError, TypeError, AttributeError):
        asked = 0.0
    # ISSUE-321 (owner log a30fb0aa, build 486: "Slower while a video plays" 1 s after the picture, then the stream
    # stuttered): the open-timing line clears KodiIOS.Open as soon as the picture plays, so the SETTLE hold ended there.
    # The play's start is remembered until the video stops.
    if asked:
        _play['asked'] = asked
    elif has_video:
        asked = _play.get('asked') or 0.0
    else:
        _play['asked'] = 0.0
    if asked and 0 <= now - asked < OPENING_LIMIT:
        since = _play['video_since']
        if since is None or now - since < SETTLE:
            return 'buffering'
    return 'video' if has_video else ('sports' if sports else '')


_lock = threading.Lock()
_state = {'reason': lambda: '', 'cached': '', 'at': -10.0, 'strain_until': 0.0, 'watched': False}


def configure(reason):
    """reason() -> 'airplay' | 'buffering' | 'video' | ''. Called once by the service."""
    with _lock:
        _state.update(reason=reason, at=-10.0)


def _ask():
    try:
        value = _state['reason']() or ''
    except Exception:
        value = ''
    return value if value in SHARE else ''


def reason(clock=time.monotonic):
    """Why work is slowed now ('' when it runs at full speed), checked at most once a second.

    Build 207 (build-206 log d85fe349: a season copy read AllDebrid at 1.3 MB/s with nothing playing, 13-16 MB/s in
    build 205): build 206 asks this after every 1 MB a download reads, and the answer comes from Kodi's GUI
    (Player.HasVideo, Player.Caching). In the background that call waits for Kodi's GUI lock, so each MB waited for
    it. Once watch() runs (the service starts it) the workers only read the value it keeps; nothing they call waits
    for Kodi."""
    with _lock:
        if _state['watched']:
            return _state['cached']
    now = clock()
    with _lock:
        if now - _state['at'] < 1.0:
            return _state['cached']
        _state['at'] = now
    value = _ask()
    with _lock:
        _state['cached'] = value
        return value


def watch(wait, every=1.0, log=lambda message: None):
    """The service's thread: asks reason() once a second so workers never do. wait(seconds) is True to stop.
    Each change is logged, so a slow download in a log says whether it was slowed on purpose."""
    with _lock:
        _state['watched'] = True
    last = None
    try:
        while True:
            value = _ask()
            with _lock:
                _state.update(cached=value, at=time.monotonic())
            if value != last:
                if last is not None or value:
                    log('Kodi iOS slowdown: ' + (WORDS.get(value, value) if value else 'full speed'))
                last = value
            if wait(every):
                break
    finally:
        with _lock:
            _state['watched'] = False


def holding():
    """True while Kodi itself plays a video (or buffers one): background work waits until it stops."""
    return reason() in HOLD


def preparation_holding():
    """Owner (2026-11-13): "Id like it all to be ready before i watch ... preparing in the background if im watching
    something else". Preparation keeps going while a video plays, at its share of the time (SHARE) and the download cap
    (CAP), and waits only while Kodi buffers (after a seek), so the seek stays smooth (ISSUE-136/137: the freeze was the
    buffering dialog, background work was ruled out in build 209). Copies and uploads keep HOLD."""
    return reason() == 'buffering'


def strained(now=None):
    return (time.time() if now is None else now) < _state['strain_until']


def share(why=None, now=None):
    """The share of the time a worker may be busy (1.0 at full speed)."""
    why = reason() if why is None else why
    if not why:
        return 1.0
    if why == 'airplay' and strained(now):
        return STRAINED
    return SHARE[why]


def rest_for(seconds, part):
    """How long to rest after `seconds` of work so the work takes `part` of the time."""
    if part >= 1.0 or seconds <= 0:
        return 0.0
    return min(MAX_REST, seconds * (1.0 / part - 1.0))


def note_served(lines, now=None):
    """airplay.relay's lines: a slow read of the movie by the TV marks strain. Returns True when strain was marked."""
    now = time.time() if now is None else now
    hit = False
    for line in lines or ():
        line = str(line)
        if any(word in line for word in TV_STARVED):
            hit = True
            continue
        m = SERVED.match(line)
        if not m:
            continue
        status, size, ms = abs(int(m.group(1))), int(m.group(2)), int(m.group(3))
        if status in (200, 206) and size >= STRAIN_BYTES and ms >= STRAIN_MS:
            hit = True
    if hit:
        with _lock:
            _state['strain_until'] = now + STRAIN_HOLD
    return hit


class Gate(object):
    """One per worker. after(seconds): rest while slowed. sleep() is replaceable for tests; keep_going() ends a rest
    early (Stop, Pause, Kodi closing)."""
    def __init__(self, why=None, sleep=time.sleep, keep_going=lambda: True, now=None):
        self.why = why or reason
        self.sleep = sleep
        self.keep_going = keep_going
        self.now = now
        self.rested = 0.0

    def after(self, seconds, nbytes=0, download=False):
        """Rest after a piece of work. A download (nbytes read in `seconds`) also keeps under CAP while something plays,
        and waits while Kodi buffers."""
        why = self.why()
        # Build 208 (owner, build 207: "completely freezing is unacceptable ... umbrella streams downloaded movies and
        # shows everywhere everything needs to be smooth"): while Kodi plays a video every worker waits until it
        # stops (an upload, an AllDebrid copy and the converter shared the phone with a 4K episode and its seek froze
        # for 100 s). AirPlay keeps the build-193 rule (slower, never stopped): the TV plays, not the phone.
        if why in HOLD:
            waited = 0.0
            while self.keep_going() and self.why() in HOLD:
                self.sleep(1.0)
                waited += 1.0
            self.rested += waited
            return waited
        # Build 208 (owner, build 207: seeking a downloaded episode "froze the app ... did nothing for 30 seconds"; log
        # 34cd7aac: a phone-to-Drive upload kept sending 8-28 MB/s and preparation kept reading Drive while Kodi
        # buffered from 15:07:09 to 15:08:38). Every worker waits while Kodi buffers, not only downloads, and uploads
        # (download=True with the bytes sent) keep under the same cap while something plays: Wi-Fi is shared both ways.
        if why == 'buffering':
            waited = 0.0
            while waited < BUFFER_WAIT and self.keep_going() and self.why() == 'buffering':
                self.sleep(0.5)
                waited += 0.5
            self.rested += waited
            why = self.why()
            if why == 'buffering':
                why = 'video'
        # ISSUE-261 (owner log dd13eb14, build 406: an Apple TV spun on a Drive movie for 2 minutes; the phone sent it
        # seg0 at about 1 Mbit/s while two AllDebrid copies and a preparation shared the Wi-Fi): while the TV is short of
        # the movie every worker waits (as for Kodi's buffer), then goes on slowly until the TV keeps up again.
        starved = why == 'airplay' and strained(self.now() if self.now else None)
        if starved:
            waited = 0.0
            while waited < STRAIN_WAIT and self.keep_going() and self.why() == 'airplay' and strained(self.now() if self.now else None):
                self.sleep(1.0)
                waited += 1.0
            self.rested += waited
        wait = rest_for(seconds, share(why, self.now() if self.now else None))
        cap = (STRAIN_CAP if starved else CAP.get(why)) if download else None
        if cap and nbytes > 0:
            wait = max(wait, min(4 * MAX_REST, nbytes / cap - seconds))
        left = wait
        while left > 0 and self.keep_going():
            step = min(1.0, left)
            self.sleep(step)
            left -= step
        self.rested += wait - max(0.0, left)
        return wait

    def timed(self, fn, *args, **kwargs):
        """Run fn, then rest for its share."""
        began = time.monotonic()
        try:
            return fn(*args, **kwargs)
        finally:
            self.after(time.monotonic() - began)

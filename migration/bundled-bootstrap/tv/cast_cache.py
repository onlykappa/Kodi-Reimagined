"""Keeping the Drive playback cache alive while a TV is being fed (owner log f93a3233, build 657: a Drive episode cast to an Apple TV froze after 40 s).

Play on TV stops Kodi's own player, which fires Player.OnStop, and the service answered every OnStop by wiping the playback cache and stopping the filler
(drive_proxy.clear_cache): exactly when the converter starts reading the same file through the same proxy. This keeps both while AirPlay (or a TV fed by
the phone's server) is starting or running, and clears them once, when it has ended and Kodi is not playing.

Pure logic: the service passes the callables, tests pass fakes.
"""
import time

RECHECK = 2.0   # seconds between looks at whether the cast has ended


class Keep(object):
    def __init__(self, active, playing, clear, log=lambda text: None, clock=time.monotonic):
        """active() -> True while a TV is being fed or is starting; playing() -> True while Kodi plays something; clear() wipes the cache."""
        self.active, self.playing, self.clear, self.log, self.clock = active, playing, clear, log, clock
        self.kept = False   # a stop was answered with "keep" and the cache still has to be cleared when the cast ends

    def stopped(self):
        """Kodi's player stopped (Player.OnStop). Returns 'kept' or 'cleared'."""
        if self._casting():
            if not self.kept:
                self.log('Kodi iOS Drive cache: kept for the TV (Kodi stopped to hand the video over)')
            self.kept = True
            return 'kept'
        self.kept = False
        self.clear()
        return 'cleared'

    def tick(self):
        """Called every RECHECK seconds: clears a kept cache once the cast is over and nothing plays. Returns True when it cleared."""
        if not self.kept or self._casting():
            return False
        try:
            if self.playing():
                self.kept = False   # Kodi plays again (the next video); its own stop will clear
                return False
        except Exception:
            pass
        self.kept = False
        self.log('Kodi iOS Drive cache: the TV is done, cache cleared')
        self.clear()
        return True

    def _casting(self):
        try:
            return bool(self.active())
        except Exception:
            return False


# --- the cushion before the TV starts (owner log f93a3233) --------------------------------------------------------------------------------
# Build 657 told the TV to start after ONE segment (1.6 s of source reads) and the phone then made every next 6 s segment in about 6.4 s while also sending
# to the TV: no cushion, the TV starved at 40 s. Before native start, the app asks the Drive proxy to fill the file from where Kodi is and waits (bounded)
# until about 25 s of the video are already on the phone, so the converter reads the cache, not Drive, for the segments it makes first.
import json
import re
import threading
import urllib.parse

CUSHION_SECONDS = 25      # seconds of video that should be on the phone before the TV is told to start
CUSHION_HARD = 45         # a wait that is clearly going to finish (the cushion grows fast enough) may run to this many seconds
CUSHION_LIMIT = 20        # the longest wait, in seconds; after it the TV starts anyway (owner, build 659 log a8919a24: 33 s of "preparing" before the owner pressed Stop)
ASKED_AGAIN = 12.0      # a head start whose server left a connection without a word gets this much longer: it was closed after 8 s and asked again (log 32bb906a)
AUDIO_GRACE = 4           # seconds the audio stretch may take to catch up once the picture's cushion is there (it is not worth holding the TV for)
CUSHION_MIN = 24 * 1024 * 1024
CUSHION_MAX = 240 * 1024 * 1024
POLL = 1.0
BACK_OFF = 0.02           # start the fill this share of the file before the estimated position (a bitrate that is not constant)
DRIVE_PATH = re.compile(r'^/drive/([^/]+)/')


def proxy_target(source):
    """(base, path) of a Drive proxy source on this phone ('http://127.0.0.1:PORT', '/drive/<id>/<name>'), or None for anything else."""
    try:
        parts = urllib.parse.urlsplit(str(source).split('|', 1)[0])
    except ValueError:
        return None
    if parts.scheme != 'http' or parts.hostname not in ('127.0.0.1', 'localhost') or not parts.port or not DRIVE_PATH.match(parts.path):
        return None
    return 'http://127.0.0.1:%d' % parts.port, parts.path


def cushion_bytes(size, duration, seconds=CUSHION_SECONDS):
    """The bytes that make `seconds` of this video: size / duration * seconds, kept between sensible limits (the file's own size caps it)."""
    try:
        wanted = int(size / duration * seconds) if size and duration and duration > 0 else CUSHION_MIN
    except (TypeError, ValueError, ZeroDivisionError):
        wanted = CUSHION_MIN
    return max(1, min(int(size or CUSHION_MAX), max(CUSHION_MIN, min(CUSHION_MAX, wanted))))


def _on_its_way(samples, need, waited):
    """True when the cushion is still growing fast enough to be there before CUSHION_HARD seconds (owner log bf405ebe, 6bc33738: a slow source filled the cushion just
    after the 20 s limit, and the TV started on a thin one). Looks at the last 6 s of samples (seconds waited, bytes ahead)."""
    if waited >= CUSHION_HARD or len(samples) < 2:
        return False
    recent = [s for s in samples if waited - s[0] <= 6.0]
    if len(recent) < 2 or recent[-1][0] <= recent[0][0]:
        return False
    rate = (recent[-1][1] - recent[0][1]) / (recent[-1][0] - recent[0][0])
    if rate <= 0:
        return False
    return (need - recent[-1][1]) / rate <= CUSHION_HARD - waited


def warm(source, position, duration, get_json, log=lambda text: None):
    """Start filling a Drive file at the place Play on TV will read, the moment the button is tapped (the start sequence needs seconds before it asks; owner log
    bf405ebe: a start at 848 s took 38 s on cold reads). Runs in the background; returns False for a source that is not a Drive file on this phone."""
    target = proxy_target(source)
    if not target:
        return False
    base, path = target

    def run():
        try:
            probe = get_json('%s%s?at=0&probe=1' % (base, path.replace('/drive/', '/cushion/', 1))) or {}
            size = int(probe.get('size') or 0)
            if not size:
                return
            try:
                share = max(0.0, min(0.999, float(position) / float(duration)))
            except (TypeError, ValueError, ZeroDivisionError):
                share = 0.0
            at = max(0, int(size * max(0.0, share - BACK_OFF)))
            get_json('%s%s?at=%d&need=%d' % (base, path.replace('/drive/', '/cushion/', 1), at, max(1, min(cushion_bytes(size, duration), size - at))))
            log('Kodi iOS Play on TV: cushion: filling started at the tap, %d MB into the file' % (at // 1048576))
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()
    return True


def wait_for_cushion(source, position, duration, get_json, wait, log=lambda text: None, canceled=lambda: False, publish=lambda need: None):
    """Ask the proxy to fill the file from about `position` seconds and wait until the cushion is there, the limit passes, the user cancels or the proxy
    says it is not filling (not on Wi-Fi, no room, no cache). get_json(url) -> dict or raises; wait(seconds) -> True when the user cancelled or Kodi quits.
    Returns 'ready', 'timeout', 'not filling', 'canceled' or 'not a Drive source'; always logs one summary line (no ids, no links)."""
    target = proxy_target(source)
    if not target:
        return 'not a Drive source'
    base, path = target
    waited, size, need, answer = 0.0, 0, 0, {}
    met = None   # when the picture's cushion was first there
    at = 0
    samples = []
    outcome = 'timeout'
    while True:
        try:
            answer = get_json('%s%s?at=%d%s%s' % (base, path.replace('/drive/', '/cushion/', 1), at, '&need=%d' % need if need else '', '' if size else '&probe=1')) or {}
        except Exception:
            answer = {}
            outcome = 'not filling'
            log('Kodi iOS Play on TV: cushion: the proxy did not answer; the TV starts now')
            break
        if not answer.get('size'):
            outcome = 'not filling'
            log('Kodi iOS Play on TV: cushion: no Drive cache for this source (%s); the TV starts now' % answer.get('state', 'unknown'))
            break
        if not size:
            size = int(answer['size'])
            need = cushion_bytes(size, duration)
            try:
                share = max(0.0, min(0.999, float(position) / float(duration)))
            except (TypeError, ValueError, ZeroDivisionError):
                share = 0.0
            at = max(0, int(size * max(0.0, share - BACK_OFF)))
            need = max(1, min(need, size - at))   # near the end of the file there is less than a cushion left to have
            try:
                publish(need)   # the filler's pacing reads it while the TV is fed
            except Exception:
                pass
            continue   # ask again from the estimated byte; the first answer only told us the size
        if int(answer.get('ahead') or 0) >= need:
            met = waited if met is None else met
            if answer.get('ready', True):   # the proxy also says the audio stretch is ahead
                outcome = 'ready'
                break
            if waited - met >= AUDIO_GRACE:   # build 659 log a8919a24: the picture had 64-96 MB ahead (24 needed) and the TV still waited 25-33 s for an audio stretch that never filled
                outcome = 'ready'
                break
        if str(answer.get('state', '')).startswith('filler idle') and waited >= 2 * POLL:
            outcome = 'not filling'   # asked twice and nothing is filling: not on Wi-Fi, or no room (the proxy logged why)
            break
        ahead_now = int(answer.get('ahead') or 0)
        samples.append((waited, ahead_now))
        if waited >= CUSHION_LIMIT and not _on_its_way(samples, need, waited):
            outcome = 'timeout'
            break
        if canceled() or wait(POLL):
            outcome = 'canceled'
            break
        waited += POLL
    log('Kodi iOS Play on TV: cushion: %s, %d of %d MB ahead after %d s (%s)' % (outcome, int(answer.get('ahead') or 0) // 1048576, need // 1048576, int(waited),
                                                                                    answer.get('state', 'no answer')))
    return outcome


LEAD_ENOUGH = 20    # seconds of film that do when the source is LEAD_FAST times as fast as the film
LEAD_FAST = 2.0


def rate_of(samples):
    """Bytes a second over the samples (seconds, bytes ahead), or None when there is too little to judge."""
    if len(samples) < 6 or samples[-1][0] <= samples[0][0]: return None
    return (samples[-1][1] - samples[0][1]) / (samples[-1][0] - samples[0][0])


def wait_for_lead(ask, wait, log=lambda text: None, canceled=lambda: False, measured=None, show=lambda answer: None):
    """A4 (Sir, 2026-12-28): a debrid link gets a head start too; the four logs began with one piece, and one slow minute emptied the TV. ask() -> remote_media's head_start.
    At most CUSHION_LIMIT seconds, up to CUSHION_HARD when it is clearly coming; any problem starts the TV at once, as before."""
    waited, answer, samples, outcome = 0.0, {}, [], 'timeout'
    while True:
        try: answer = ask() or {}
        except Exception: answer = {'state': 'not used'}
        show(answer)      # the card's number
        if answer.get('state') == 'not used':
            outcome = 'not used'; break
        need, ahead, rate = int(answer.get('need') or 0), int(answer.get('ahead') or 0), float(answer.get('rate') or 0)
        if need:
            samples.append((waited, ahead))
            if ahead >= need: outcome = 'ready'; break
            speed = (ahead - samples[0][1]) / (waited - samples[0][0]) if waited > samples[0][0] else 0
            if rate and ahead >= rate * LEAD_ENOUGH and speed >= rate * LEAD_FAST: outcome = 'fast enough'; break
        if waited >= CUSHION_LIMIT + (ASKED_AGAIN if answer.get('again') else 0):
            if need and rate and ahead >= rate * LEAD_ENOUGH: outcome = 'enough'; break   # log 13cfa992: nobody is held for the rest of 38 MB
            if not (need and _on_its_way(samples, need, waited)): break
        if canceled() or wait(POLL): outcome = 'canceled'; break
        waited += POLL
    if measured is not None and outcome == 'timeout' and rate_of(samples) and answer.get('rate'):
        measured.update(rate=rate_of(samples), need=float(answer['rate']), slow=rate_of(samples) < float(answer['rate']))   # it cannot even keep up: the person chooses (cast_preflight's card). Nothing read at all says nothing about the link
    log('Kodi iOS Play on TV: head start: %s, %.1f of %.1f MB after %d s' % (outcome, int(answer.get('ahead') or 0) / 1048576, int(answer.get('need') or 0) / 1048576, int(waited)))
    return outcome


# --- the TV's link first (cause D of the handoff) -----------------------------------------------------------------------------------------
# The phone's radio cannot read Drive and send to the TV at full speed at once (build 657: sends of 6-8 Mbit/s while producing, 33 Mbit/s with nothing else
# running). Once the cushion is comfortably full the filler rests, and it goes on when the cushion has shrunk to about one and a half times the minimum:
# bursts of Drive reading with the TV link free in between. Production is never starved: below LOW the filler always runs.
CUSHION_PROPERTY = 'KodiIOS.CastCushion'   # Home window property: the bytes that make the cushion of the file being cast (set by cast.py)
HIGH = 4.0                                  # the filler rests when this many cushions are ahead
LOW = 2.0                                   # ... and goes on when fewer than this many are ahead
REST = 0.5                                  # seconds it sleeps between looks while resting


class Pacing(object):
    """Filler.pace: how many seconds the filler should rest before its next chunk (0 = go on). Callable as pacing(file_id, ahead_bytes)."""
    def __init__(self, casting, cushion, log=lambda text: None):
        self.casting, self.cushion, self.log = casting, cushion, log
        self.resting = False

    def __call__(self, file_id, ahead):
        try:
            if not self.casting():
                self.resting = False
                return 0
            cushion = int(self.cushion() or 0)
        except Exception:
            self.resting = False
            return 0
        if cushion <= 0:
            self.resting = False
            return 0
        if self.resting:
            if ahead < LOW * cushion:
                self.resting = False
                self.log('Kodi iOS Drive cache: the TV link has had its rest, filling again (%d MB ahead)' % (ahead // 1048576))
                return 0
            return REST
        if ahead >= HIGH * cushion:
            self.resting = True
            self.log('Kodi iOS Drive cache: %d MB ahead, resting so the TV link has the radio' % (ahead // 1048576))
            return REST
        return 0


# --- one line every 30 s while a TV is fed (so the next owner log says which cause is still true) ------------------------------------------
SEG_MADE = re.compile(r'^copy: video segment (\d+) in (\d+) ms')
SEG_SENT = re.compile(r'^GET /video/seg(\d+)\.m4s 200 (\d+) B (\d+) ms')
SEG_WAIT = re.compile(r'^request: video segment (\d+) waited (\d+) ms, production (\d+) ms')
SEGMENT_SECONDS = 6
INTERVAL = 30.0
def source_note(stats, now, before=None):
    """ISSUE-764 (owner log a23260cf: after 20:07 the stall lines repeated the same counters and said only 'nothing was being read'): what the stall line
    says about the source reader, so the next log shows whether it read at all. Counters only, no URL, id or token. before: the counters the previous
    stall line saw; the same requests and bytes again mean the reader is idle (or the TV reads another source)."""
    if not stats:
        return 'no source cache (direct link)'
    bits = []
    last = stats.get('last_read')
    if isinstance(last, (int, float)) and last > 0:
        bits.append('last read %.0f s ago' % max(0.0, now - last))
    else:
        bits.append('nothing read yet')
    for key in ('last_status', 'http_errors', 'http_retries', 'cached_blocks', 'pending_blocks'):
        if isinstance(stats.get(key), (int, float)) and not isinstance(stats.get(key), bool):
            bits.append('%s %s' % (key, stats[key]))
    if stats.get('read_error'):
        bits.append('read error: %s' % str(stats['read_error'])[:80])
    if before and all(before.get(k) == stats.get(k) for k in ('http_requests', 'read_bytes')):
        bits.append('IDLE: no new request or byte since the last stall line')
    return 'source cache ' + ', '.join(bits)


STALL_MS = 8000        # a video segment that the TV waited this long for is said at once, with who is reading the source (owner log bf405ebe: video stopped, nothing said why)
STALL_EVERY = 20.0     # seconds between two such lines


class CastDiag(object):
    """Counts the AirPlay server's own lines (segments made, segments sent) and says it once per INTERVAL seconds: no URLs, no ids, no tokens."""
    def __init__(self, log=lambda text: None, state=lambda: '', clock=time.monotonic):
        self.log, self.state, self.clock = log, state, clock
        self.who = lambda: ''   # the service says what else reads the source: the phone's own player, the source cache (no URL, id or token)
        self.stalled_at = None
        self.reset()

    def reset(self):
        self.began = None
        self.made, self.sent_to = [], []
        self.top_made = self.top_sent = 0
        self.last = None
        self.total = {'made': 0, 'made_ms': 0, 'worst': 0, 'late': 0, 'stalls': 0, 'first': None, 'segments': 0}   # for the one line at the end of a cast

    def feed(self, lines, now=None):
        now = self.clock() if now is None else now
        for line in lines or ():
            text = str(line).strip()
            made = SEG_MADE.match(text)
            sent = SEG_SENT.match(text)
            if made:
                self.began = now if self.began is None else self.began
                self.made.append(int(made.group(2)))
                self.top_made = max(self.top_made, int(made.group(1)))
                took = int(made.group(2))
                self.total['made'] += 1
                self.total['made_ms'] += took
                self.total['worst'] = max(self.total['worst'], took)
                self.total['late'] += 1 if took > SEGMENT_SECONDS * 1000 else 0
                self.total['first'] = took if self.total['first'] is None else self.total['first']
            elif sent:
                self.began = now if self.began is None else self.began
                self.sent_to.append((int(sent.group(2)), int(sent.group(3))))
                self.top_sent = max(self.top_sent, int(sent.group(1)))
            elif text.startswith(('player: closed', 'player: stopped')):
                self.summary(now)
                self.reset()
            else:
                late = SEG_WAIT.match(text)
                if late and int(late.group(2)) >= STALL_MS and (self.stalled_at is None or now - self.stalled_at >= STALL_EVERY):
                    self.stalled_at = now
                    self.total['stalls'] += 1
                    self.stall(int(late.group(1)), int(late.group(2)), int(late.group(3)))
        if self.began is None:
            return None
        if self.last is None:
            self.last = now
        if now - self.last < INTERVAL:
            return None
        self.last = now
        return self.emit()

    def summary(self, now):
        """One line when a cast ends: how it went, to compare casts between logs (no URL, id or token)."""
        t = self.total
        if not t['made'] or self.began is None:
            return None
        text = ('Kodi iOS Play on TV: cast ended after %d s: %d video segments made, %d slower than real time (%.0f%%), the first took %.1f s, the slowest %.1f s, '
                'on average %.1f s; %d stall line(s)' % (now - self.began, t['made'], t['late'], 100.0 * t['late'] / t['made'], (t['first'] or 0) / 1000.0,
                                                           t['worst'] / 1000.0, t['made_ms'] / t['made'] / 1000.0, t['stalls']))
        self.log(text)
        return text

    def stall(self, segment, waited, production):
        try:
            who = self.who() or ''
        except Exception:
            who = ''
        text = 'Kodi iOS Play on TV: stalled: video segment %d waited %.1f s, the phone spent %.1f s making it%s%s' % (
            segment, waited / 1000.0, production / 1000.0, ('; ' + who) if who else '', '; nothing was being read' if production == 0 else '')
        self.log(text)
        return text

    def emit(self):
        made, sent = self.made, self.sent_to
        self.made, self.sent_to = [], []
        lead = max(0, self.top_made - self.top_sent)
        parts = ['segment %d made, the TV has asked for %d: a lead of %d segments (%d s)' % (self.top_made, self.top_sent, lead, lead * SEGMENT_SECONDS)]
        if made:
            parts.append('%d made in %.1f s each on average (a segment is %d s)' % (len(made), sum(made) / len(made) / 1000.0, SEGMENT_SECONDS))
        if sent:
            rate = sum(b for b, ms in sent) * 8.0 / max(1, sum(ms for b, ms in sent)) / 1000.0
            parts.append('%d sent at %.1f Mbit/s, the slowest took %.1f s' % (len(sent), rate, max(ms for b, ms in sent) / 1000.0))
        try:
            parts.append(self.state() or '')
        except Exception:
            pass
        text = 'Kodi iOS Play on TV: cast: ' + ', '.join(p for p in parts if p)
        self.log(text)
        return text


DIAG = CastDiag()   # the service gives it a logger and the filler's state (service.py); airplay.activity() feeds it the server's lines


# --- a TV seek (owner log 4f1691fe: after every jump the converter read a cold place; segment 54 took 14 s and segment 76 took 17 s) ---------------
JUMP = re.compile(r'^seek: the receiver jumped from segment (\d+) to (\d+) \((\d+(?:\.\d+)?) s\)')


class Reseek(object):
    """When the TV jumps to another part of the video, tell the proxy to start filling there at once (no waiting: the TV is already asking)."""
    def __init__(self, fetch=None, log=lambda text: None):
        self.fetch, self.log = fetch, log
        self.source, self.duration = '', 0.0
        self.last = None

    def arm(self, source, duration):
        """Set by cast.py when a Drive source is being cast."""
        self.source, self.duration, self.last = source, float(duration or 0), None

    def disarm(self):
        self.source, self.duration, self.last = '', 0.0, None

    def feed(self, lines):
        """Returns the number of requests started (for tests)."""
        started = 0
        for line in lines or ():
            match = JUMP.match(str(line).strip())
            if not match or not self.source or self.duration <= 0 or not self.fetch:
                continue
            target = proxy_target(self.source)
            if not target:
                continue
            second = float(match.group(3))
            if self.last is not None and abs(self.last - second) < 2:
                continue   # the same jump said twice
            self.last = second
            base, path = target
            try:
                self.fetch(base, path, second, self.duration)
                started += 1
            except Exception:
                pass
        return started


def reseek_fetch(get_json, wait_thread=None):
    """The callable Reseek uses: asks the proxy for /cushion/ at the byte of `second` (size and byte estimate as wait_for_cushion makes them), in a thread."""
    import threading

    def run(base, path, second, duration):
        def work():
            try:
                url = '%s%s' % (base, path.replace('/drive/', '/cushion/', 1))
                size = int((get_json(url + '?at=0') or {}).get('size') or 0)
                if size:
                    share = max(0.0, min(0.999, second / duration))
                    get_json('%s?at=%d' % (url, int(size * max(0.0, share - BACK_OFF))))
            except Exception:
                pass
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        if wait_thread:
            thread.join(5)
    return run


SEEK = Reseek()   # cast.py arms it and gives it the fetch; airplay.activity() feeds it the server's lines

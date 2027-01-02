"""Playing a web video or a file on a TV with tvOS 26 and newer (PC #134: the TV accepted POST /play, answered HTTP 500 to every playback-info poll and only showed a loading circle).

pyatv 0.18.0 still plays a video the old way (POST /play, then polling GET /playback-info). From tvOS 26 the TV wants the newer flow, which pyatv's open pull request 2846 describes (the same
symptom is pyatv issues 2906 and 2821): a stream of type 130 is set up, the video is queued with `POST /command` messages (insertPlayQueueItem, setProperty, setRate), and what the TV is doing
comes back on the event channel (playbackState), not from a poll. This module puts that flow into the running pyatv without changing its files: apply() swaps four methods.
The requests follow the pull request; where the TV's answer is not known yet the helper logs it, so the next PC log shows it.
"""
import asyncio
import plistlib
import re
import time
from uuid import uuid4

SESSION_ID = str(uuid4()).upper()
USER_AGENT = 'AirPlay/870.14.1'
ACTIVE = {'protocol': None, 'state': None, 'events': 0, 'command_error': None, 'position': None, 'duration': None, 'at': None, 'unhandled_url': False}
WAIT_SECONDS = 240      # a big file is scanned by the TV through the relay: minutes (PC #137), so the wait for the first 'playing' is long; Stop cancels it at any time
FALLBACK_SECONDS = 15   # `start` is answered after this long even when the TV said nothing yet (the video is then shown as 'preparing')


JUMPS = []   # (when, seconds) of each timeJumped event the TV sent; a seek is confirmed by one that lands near its target
PRESSED = [None]   # when Play on TV was pressed, on this process's clock (set from the start message), for the timeline lines
BEGIN = [0.0]     # the second the TV was asked to start at: the count begins there until the TV names a position
LENGTH = [None]   # the film's length in seconds, from Kodi's own player (PC #139: the TV event carries no length and no position)



TV_STATE = ('readyToPlay', 'playbackLikelyToKeepUp', 'playbackBufferEmpty', 'playbackBufferFull', 'rate', 'position', 'duration', 'loadedTimeRanges')


def tv_state(fields):
    """The TV's playback state from an event's params, as text: true/false and numbers only (loadedTimeRanges as start+length pairs). '' when none is there."""
    out = []
    for key in TV_STATE:
        if key not in fields:
            continue
        value = fields[key]
        if isinstance(value, bool):
            out.append('%s=%s' % (key, 'yes' if value else 'no'))
        elif isinstance(value, (int, float)):
            out.append('%s=%.1f' % (key, value))
        elif isinstance(value, (list, tuple)):
            spans = []
            for span in value[:4]:
                if isinstance(span, dict):
                    numbers = [span.get(k) for k in sorted(span) if isinstance(span.get(k), (int, float)) and not isinstance(span.get(k), bool)]
                    spans.append('+'.join('%.1f' % n for n in numbers))
            out.append('%s=[%s]' % (key, ' '.join(spans)))
    return ', '.join(out)

def reset():
    ACTIVE.update(protocol=None, state=None, events=0, command_error=None, position=None, duration=None, at=None, unhandled_url=False, item=None, url=None, tv_error=None, seek_route=None, seek_failed=0, scrub_dead=False, params_logged=False, words=None, worded=0, played=False)


def start_decision(state, command_error, elapsed, fallback=FALLBACK_SECONDS):
    """What the helper's `start` does now: 'failed' (a command was refused or the TV stopped), 'playing' (the TV reported loading or playing), 'fallback' (nothing heard for `fallback` s), else 'wait'."""
    if command_error or state == 'stopped':
        return 'failed'
    if state in ('loading', 'playing'):
        return 'playing'
    return 'fallback' if elapsed >= fallback else 'wait'


def track(active, state, now):
    """The position counted here when the TV names none (PC #139: no event carried one). It runs from the first 'playing' (from where the TV was asked to start),
    stops when the TV stops playing and goes on when it plays again; a position the TV does name replaces it (handle_received)."""
    old, position, at = active.get('state'), active.get('position'), active.get('at')
    if old == 'playing' and position is not None and at is not None:
        position += max(0.0, now - at)
        active['position'] = min(position, active['duration']) if active.get('duration') else position
    elif position is None and state == 'playing':
        active['position'] = BEGIN[0]
    if state == 'playing':
        active['played'] = True
    if state == 'playing' or active.get('position') is not None:
        active['at'] = now


def play_over(active, elapsed, limit=WAIT_SECONDS):
    """Why the video counts as ended `elapsed` seconds after it was sent, None while it goes on. One "playing" event is enough for good: a Roku said "playing" for 0.4 s, then "loading",
    and took the film on; a look at the state once a second missed that, and the film was ended after 240 s (2026-12-31)."""
    state = active.get('state')
    if state == 'stopped' and (active.get('played') or elapsed > 3):
        return 'the TV reports stopped'
    if not active.get('played') and elapsed > limit:
        return 'the TV never reported playing in %d s (last state %s)' % (limit, state)
    return None


def cmtime_seconds(value):
    """Seconds in an Apple CMTime ({'flags': 1, 'value': 90000, 'timescale': 600, 'epoch': 0}, what the TV's timeJumped event carries as `position`), None when it is not a valid time."""
    if not isinstance(value, dict):
        return None
    number, scale, flags = value.get('value'), value.get('timescale'), value.get('flags', 1)
    if isinstance(number, bool) or isinstance(scale, bool) or not isinstance(number, (int, float)) or not isinstance(scale, (int, float)):
        return None
    if scale <= 0 or number < 0 or not (int(flags) & 1 if isinstance(flags, (int, float)) and not isinstance(flags, bool) else True):
        return None
    return float(number) / float(scale)


def event_progress(plist):
    """(position, duration) in seconds named by an event message (top level or in params), None for what it does not name. A position or duration may be a plain number or a CMTime."""
    found = {}
    for source in (plist, (plist or {}).get('params') if isinstance(plist, dict) else None):
        if not isinstance(source, dict):
            continue
        for key, names in (('position', ('position', 'currentTime', 'elapsedTime')), ('duration', ('duration', 'totalTime', 'total_time'))):
            for name in names:
                value = source.get(name)
                if isinstance(value, dict):
                    value = cmtime_seconds(value)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 and key not in found:
                    found[key] = float(value)
    return found.get('position'), found.get('duration')


def progress(active, now, playing=None):
    """(position, total) to show: (None, None) when the TV never said, (position, None) while it named a position but no length yet (board F). While playing the last position is
    carried forward with the clock."""
    position, duration, at = active.get('position'), active.get('duration'), active.get('at')
    if position is None:
        return None, None
    if not duration:
        return position, None
    if (playing if playing is not None else active.get('state') == 'playing') and at is not None:
        position += max(0.0, now - at)
    return min(position, duration), duration


def command_body(data):
    """The body of POST /command: a plist whose params.data is the command as a binary plist."""
    return plistlib.dumps({'params': {'data': plistlib.dumps(data, fmt=plistlib.FMT_BINARY, sort_keys=False)}}, fmt=plistlib.FMT_BINARY)


def play_commands(url, position, item_uuid):
    """The queue messages that start a video: queue it, the two properties the Apple player sets, then play at normal speed."""
    commands = [
        {'type': 'insertPlayQueueItem', 'item': {'uuid': item_uuid, 'mediaType': 'file', 'Content-Location': url}},
        {'type': 'setProperty', 'value': True, 'property': 'isInterestedInDateRange', 'item': {'uuid': item_uuid}},
        {'type': 'setProperty', 'value': 1, 'property': 'actionAtItemEnd'},
        {'type': 'setRate', 'rate': 1.0},
    ]
    if position:
        commands[0]['item']['Start-Position-Seconds'] = position
    return commands


def event_state(plist):
    """The state a playbackState event names ('playing', 'paused', 'stopped', ...), or None for any other message."""
    if not isinstance(plist, dict) or plist.get('type') != 'playbackState':
        return None
    params = plist.get('params')
    return str((params or {}).get('playbackState') or plist.get('name') or '') or None


def event_words(plist):
    """What an event says, for the log: its type, name and state and plain values only (never links, ids or titles). None for a message that says nothing of that."""
    if not isinstance(plist, dict):
        return None
    params = plist.get('params') if isinstance(plist.get('params'), dict) else {}
    out = [str(plist[key])[:40] for key in ('type', 'name', 'reason') if isinstance(plist.get(key), str) and re.match(r'[A-Za-z]{1,40}$', plist[key])]
    for source, names in ((plist, ('value',)), (params, ('playbackState', 'rate', 'readyToPlay', 'playbackLikelyToKeepUp'))):
        for name in names:
            value = source.get(name)
            if isinstance(value, (bool, int, float)) or name == 'playbackState' and isinstance(value, str) and re.match(r'[A-Za-z]{1,20}$', value):
                out.append('%s=%s' % (name, value))
    if 'MediaRemoteCommand' in str(plist.get('type')):      # the TV asks this PC for something (seen first 2026-12-31): which command, words and numbers only
        for source in (plist, params):
            for name in sorted(source, key=str)[:12]:
                value = source[name]
                if isinstance(value, (bool, int, float)) or isinstance(value, str) and re.match(r'[A-Za-z]{1,40}$', value):
                    out.append('%s=%s' % (str(name)[:30], value))
                elif source is params or name != 'params':
                    out.append('%s: %s' % (str(name)[:30], type(value).__name__))
    return ' '.join(out) or None


SAY = [lambda text: None]


def apply(say=lambda text: None):
    SAY[0] = say
    from pyatv.protocols.airplay import channels, player
    from pyatv.protocols.airplay.utils import decode_plist_body
    from pyatv.protocols.raop.protocols import airplayv2
    from pyatv.support.http import HttpResponse

    # 1) The event channel keeps the TV's playbackState and logs what it sends (first 6 messages, keys only).
    def handle_received(self):
        while self.buffer:
            try:
                request, _, self.buffer = self.parse_request(self.buffer)
                if request is None:
                    break
                plist = decode_plist_body(request.body) if request.body else None
                if isinstance(plist, dict) and isinstance(plist.get('params'), dict) and 'data' in plist['params']:
                    plist = decode_plist_body(plist['params']['data'])
                if ACTIVE['events'] < 6:
                    ACTIVE['events'] += 1
                    inner = plist.get('params') if isinstance(plist, dict) else None
                    say('event: %s' % (', '.join('%s=%s' % (k, str(plist[k])[:30]) for k in sorted(plist)[:8]) if isinstance(plist, dict) else type(plist).__name__))
                    if isinstance(inner, dict):   # the fields that carry the position (PC #137 did not show them yet): names only, no values of links
                        say('event params: %s' % ', '.join(sorted(str(k) for k in inner)[:12]))
                words = event_words(plist)
                if words and words != ACTIVE.get('words') and ACTIVE.get('worded', 0) < 200:      # a TV took a whole film while its last state here was "loading" (2026-12-31): what else did it say?
                    ACTIVE['words'], ACTIVE['worded'] = words, ACTIVE.get('worded', 0) + 1
                    say('tv says %s: %s' % ('+%.1f s' % (time.monotonic() - PRESSED[0]) if PRESSED[0] else '', words))
                position, duration = event_progress(plist)
                fields = plist.get('params') if isinstance(plist, dict) else None
                if isinstance(fields, dict) and not ACTIVE.get('params_logged') and 'readyToPlay' in fields:
                    ACTIVE['params_logged'] = True      # what a playing event carries: names, and numbers only (no links, no ids)
                    say('event fields: ' + ', '.join('%s=%s' % (k, fields[k]) if isinstance(fields[k], (int, float)) and not isinstance(fields[k], bool) else str(k) for k in sorted(fields, key=str)[:30]))
                if isinstance(fields, dict):
                    # PC 2026-12-18: the TV said 'playing', the owner saw no picture, and the log had the field names only. Each change of the TV's own buffer state
                    # (numbers and true/false only, never links or ids) is logged now, so a send shows whether it stalls on data or never decodes.
                    seen = tv_state(fields)
                    if seen and seen != ACTIVE.get('tv_state') and ACTIVE.get('tv_states', 0) < 60:
                        ACTIVE['tv_state'], ACTIVE['tv_states'] = seen, ACTIVE.get('tv_states', 0) + 1
                        say('tv state: ' + seen)
                if isinstance(plist, dict) and plist.get('name') == 'timeJumped' and position is not None:
                    JUMPS.append((time.monotonic(), position))      # the TV's own proof that a seek landed (seek waits for it)
                    del JUMPS[:-20]
                    say('timeJumped: the TV is at %.1f s' % position)
                if position is not None or duration is not None:
                    if position is not None:
                        ACTIVE['position'], ACTIVE['at'] = position, time.monotonic()
                    if duration is not None:
                        ACTIVE['duration'] = duration
                if isinstance(plist, dict) and (plist.get('type') == 'unhandledURL' or 'FCUP_Response_URL' in str(plist.get('request', ''))[:400]):
                    # The TV asks this sender to fetch a web link for it (PC #137, https .mp4). Answering it is not understood yet: remember it, log the shape (keys, no addresses).
                    ACTIVE['unhandled_url'] = True
                    request = plist.get('request')
                    say('event: unhandledURL, keys %s, request keys %s' % (','.join(sorted(str(k) for k in plist)[:10]), ','.join(sorted(str(k) for k in request)[:10]) if isinstance(request, dict) else type(request).__name__))
                if isinstance(plist, dict) and plist.get('type') == 'error' and isinstance(plist.get('error'), dict) and ACTIVE.get('state') != 'playing':
                    code = plist['error'].get('code')
                    ACTIVE['tv_error'] = code if isinstance(code, (int, float)) and not isinstance(code, bool) else 0      # the TV took the video but cannot play it (a Roku sent -12927 for a web link)
                    say('the TV could not play the video (error %s)' % ACTIVE['tv_error'])
                state = event_state(plist)
                if state:
                    if state != ACTIVE.get('state'):
                        say('timeline %s: state change %s -> %s' % ('+%.1f s' % (time.monotonic() - PRESSED[0]) if PRESSED[0] else '', ACTIVE.get('state'), state))   # the log gives each line its time: the timeline from Play to picture (PC #139)
                        track(ACTIVE, state, time.monotonic())
                    ACTIVE['state'] = state
                    ACTIVE['last'] = plist
                headers = {'Content-Length': '0', 'Audio-Latency': '0'}
                if 'Server' in request.headers:
                    headers['Server'] = request.headers['Server']
                if 'CSeq' in request.headers:
                    headers['CSeq'] = request.headers['CSeq']
                self.send(self.format_response(HttpResponse(request.protocol, request.version, 200, 'OK', headers, b'')))
            except Exception as error:
                say('event channel: %s' % type(error).__name__)
    channels.EventChannel.handle_received = handle_received

    # 2) The same session id in the SETUP and in every later request (the TV matches them), and the sender named like a current Apple device.
    async def send_command(self, data):
        headers = {'User-Agent': USER_AGENT, 'Content-Type': 'application/x-apple-binary-plist', 'X-Apple-ProtocolVersion': '1', 'X-Apple-Session-ID': SESSION_ID,
                   'X-Apple-StreamID': str(getattr(self, 'kodi_stream_id', '1')), 'CSeq': '1'}
        reply = await self.rtsp.connection.post('/command', headers=headers, body=command_body(data), allow_error=True)
        say('command %s answered %s' % (data.get('type'), reply.code))
        if reply.code >= 300:
            ACTIVE['command_error'] = '%s %s' % (data.get('type'), reply.code)
        return reply

    async def play_url(self, timing_server_port, url, position=0.0):
        reset()
        ACTIVE['protocol'] = self
        ACTIVE['duration'] = LENGTH[0]
        original_setup = self.rtsp.setup

        async def setup(body=None, **more):
            if isinstance(body, dict) and 'deviceID' in body:
                body = dict(body, sessionUUID=SESSION_ID, sessionCorrelationUUID=str(uuid4()).upper())
            return await original_setup(body=body, **more)
        self.rtsp.setup = setup
        try:
            await self._setup_base(timing_server_port)
        finally:
            self.rtsp.setup = original_setup
        await self.start_feedback()
        try:
            await self.rtsp.info()
        except Exception as error:
            say('info: %s' % type(error).__name__)
        await self.rtsp.record()
        reply = await self.rtsp.setup(body={'streams': [{'clientUUID': str(uuid4()).upper(), 'clientTypeUUID': 'A6B27562-B43A-4F2D-B75F-82391E250194',
                                                         'channelID': '36:CB:3F:E1:93:B0-RCS-1', 'controlType': 1, 'type': 130}]})
        info = decode_plist_body(reply.body) or {}
        streams = info.get('streams') or [{}]
        self.kodi_stream_id = streams[0].get('streamID', 1)
        say('stream set up: id %s' % self.kodi_stream_id)
        item = str(uuid4()).upper()
        ACTIVE['item'], ACTIVE['url'] = item, url
        for command in play_commands(url, position, item):
            await send_command(self, command)
        return None
    airplayv2.AirPlayV2.play_url = play_url
    airplayv2.AirPlayV2.send_command = send_command
    airplayv2.AirPlayV2.playbackState = lambda self: ACTIVE.get('state')

    # 3) The player waits for the TV's events, not for the playback-info poll.
    async def play(self, url, position=0):
        async with player.timing_server(self.rtsp) as server:
            await self.stream_protocol.play_url(server.port, url, position)
            began = asyncio.get_event_loop().time()
            while True:
                over = play_over(ACTIVE, asyncio.get_event_loop().time() - began)
                if over:
                    say(over)
                    return
                await asyncio.sleep(1.0)
    player.AirPlayPlayer.play_url = play
    return True


def scrub_path(position):
    """The AirPlay request that moves the video to `position` seconds (POST /scrub?position=..., what an iPhone sends a receiver to seek)."""
    return '/scrub?position=%.3f' % max(0.0, float(position))


SEEK_CONFIRM_SECONDS = 1.5   # how long a seek waits for the TV's own timeJumped before it says the TV did not move
SEEK_NEAR_SECONDS = 4.0      # a timeJumped this close to the target counts as the TV having landed there


def confirmed_jump(jumps, since, target, near=SEEK_NEAR_SECONDS):
    """The seconds of the first timeJumped after `since` that lands within `near` s of `target`, else None."""
    for when, seconds in jumps:
        if when >= since and abs(seconds - target) <= near:
            return seconds
    return None


def cmtime(seconds):
    """Seconds as an Apple CMTime, the shape the TV uses in its own events."""
    return {'flags': 1, 'value': int(round(float(seconds) * 600)), 'timescale': 600, 'epoch': 0}


def reinsert_commands(url, position, item):
    """Put the video in the queue again at `position` (the start message with a Start-Position-Seconds), the one way of moving that uses only messages the TV already took at the start."""
    return play_commands(url, position, item)


def seek_routes(position, item, url=''):
    """The seek requests tried in turn when /scrub is refused (a Roku TV answers it 404). Each is (name, queue command or list of commands): the first one the TV confirms with its own
    timeJumped is remembered for the rest of the video. The last re-inserts the video at the position, which uses only messages the play start already proved."""
    routes = []
    if url:
        routes.append(('reinsert', reinsert_commands(url, position, str(uuid4()).upper())))
    return routes + [
        ('seekToTime', {'type': 'seekToTime', 'time': cmtime(position), 'item': {'uuid': item}}),
        ('setCurrentTime', {'type': 'setProperty', 'property': 'currentTime', 'value': cmtime(position), 'item': {'uuid': item}}),
        ('setPlaybackPosition', {'type': 'setPlaybackPosition', 'position': float(position)}),
        ('seek', {'type': 'seek', 'position': float(position)}),
        ('setRateTime', {'type': 'setRate', 'rate': 1.0, 'time': cmtime(position)}),
        ('seekToSeconds', {'type': 'seekToTime', 'position': float(position), 'item': {'uuid': item}}),
        ('setCurrentSeconds', {'type': 'setProperty', 'property': 'currentTime', 'value': float(position), 'item': {'uuid': item}}),
    ]


async def _confirm(position, since, sleep, clock, wait):
    waited = 0.0
    while True:
        landed = confirmed_jump(JUMPS, since, float(position))
        if landed is not None or waited >= wait:
            return landed
        await sleep(0.1)
        waited += 0.1


async def seek(position, sleep=asyncio.sleep, clock=time.monotonic, wait=SEEK_CONFIRM_SECONDS, quick=False):
    """Move the playing video to `position` seconds. Returns the seconds the TV says it is at (its own timeJumped event, near the target) when it landed; None when every route
    failed, nothing plays, or the TV sent no timeJumped (the position counted here is then left alone, never moved on a guess: a seek that did nothing used to move the bar).
    Routes: the one that worked before, then /scrub (what an iPhone sends a receiver), then the queue messages of seek_routes. The answer code and the verdict of each are logged.
    quick: only the first two of these; the page has a better way for a TV they do not move (a Roku TV took 13 s to refuse all of them, 2026-12-31)."""
    protocol = ACTIVE.get('protocol')
    if protocol is None:
        return None
    headers = {'User-Agent': USER_AGENT, 'X-Apple-Session-ID': SESSION_ID, 'Content-Length': '0', 'CSeq': '1'}

    async def scrub():
        reply = await protocol.rtsp.connection.post(scrub_path(position), headers=headers, body=b'', allow_error=True)
        SAY[0]('seek /scrub answered %s' % reply.code)
        if reply.code == 404:
            ACTIVE['scrub_dead'] = True      # this TV has no /scrub: it is not asked again for this video
        return reply.code < 300

    async def queue(name, command):
        ok = True
        for one in (command if isinstance(command, list) else [command]):
            reply = await protocol.send_command(one)
            code = getattr(reply, 'code', 0)
            ok = ok and code < 300
            if name != 'reinsert':
                SAY[0]('seek route %s answered %s' % (name, code))
        if name == 'reinsert':
            SAY[0]('seek route reinsert sent, last answer %s' % code)
            if ok and isinstance(command, list) and command and command[0].get('item', {}).get('uuid'):
                ACTIVE['item'] = command[0]['item']['uuid']
        return ok
    attempts = [] if ACTIVE.get('scrub_dead') else [('scrub', scrub)]
    item = ACTIVE.get('item') or ''
    for name, command in seek_routes(position, item, ACTIVE.get('url') or ''):
        attempts.append((name, lambda n=name, c=command: queue(n, c)))
    known = ACTIVE.get('seek_route')
    attempts.sort(key=lambda a: 0 if a[0] == known else 1)      # the route that worked before goes first; the rest follow in order if it stops working
    if quick:
        attempts = [a for a in attempts if a[0] in ('scrub', known)]
    for name, send in attempts:
        sent = clock()
        try:
            if not await send():
                continue
        except Exception as error:
            SAY[0]('seek route %s: %s' % (name, type(error).__name__))
            continue
        landed = await _confirm(position, sent, sleep, clock, wait)
        if landed is not None:
            ACTIVE['position'], ACTIVE['at'], ACTIVE['seek_route'], ACTIVE['seek_failed'] = landed, clock(), name, 0
            SAY[0]('seek confirmed by %s: the TV is at %.1f s after %.1f s' % (name, landed, clock() - sent))
            return landed
        SAY[0]('seek route %s not confirmed: no timeJumped near %.0f s in %.1f s' % (name, float(position), wait))
    ACTIVE['seek_failed'] = ACTIVE.get('seek_failed', 0) + 1
    return None


async def remote(action):
    """pause / play / toggle / stop of the video that is playing, as queue messages (the remote control of pyatv does not reach this stream). Returns the action sent ('pause' or 'play' for a toggle), False when nothing was sent."""
    protocol = ACTIVE.get('protocol')
    if protocol is None:
        return False
    if action == 'toggle':   # one press, decided from what the TV last said, so a stale button state cannot send 'pause' to a paused TV (PC #139: Space did nothing the first time)
        action = 'play' if ACTIVE.get('state') == 'paused' else 'pause'
    command = {'pause': {'type': 'setRate', 'rate': 0.0}, 'play': {'type': 'setRate', 'rate': 1.0}, 'stop': {'type': 'stop'}}.get(action)
    if command is None:
        return False
    await protocol.send_command(command)
    return action

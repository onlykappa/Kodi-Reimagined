"""Android: Play on TV without Apple's AirPlay framework (DEC-AND-008). The TV opens the video's own address, so it must be one it can reach.

A free channel plays here from a copy on the phone itself that is gone after 20 s (android_channel.py): the TV gets the channel's own address.
Added by scripts/android_payload.py; not in the iPhone app."""
import concurrent.futures
import errno
import re
import selectors
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

CHANNEL = 'KodiIOS.Android.Channel'       # Home window property, set by live.py: the copy's address, a line break, the channel's own address
PHONE_ONLY = 'This video reaches Kodi through the phone, and a TV cannot open that yet. Videos from a debrid service and Live channels work.'


SITE_ONLY = 'This source gives the video to this phone only, so a TV cannot open it. Try another version or another channel.'
NO_ANSWER = 'The video did not answer. Check your connection and try again.'
REFUSALS = (401, 403, 404, 410)
# After a TV took the link (handed_over): it may take it and never show anything.
WAITING = 'Waiting for the TV to start the video…'
NOT_STARTED = 'The TV took the video but did not start it. You can go on watching on this phone, or try another version.'
IS_IT_PLAYING = 'This TV does not say whether the video started. Is it playing on the TV?'
LEFT_HERE = 'The TV may not show the subtitle you chose.'      # android_subs.py: a chosen one that cannot go along


def _channel(playing, channel):
    """The channel's own address (with its headers) while the phone's copy of it plays, else what plays."""
    copy, _, own = (channel or '').partition('\n')
    return own if copy and own and (playing or '').split('|', 1)[0] == copy else None


def address(playing, url, needs_phone, channel):
    """(address for the TV, whether only this phone can open it). channel: the CHANNEL property."""
    own = _channel(playing, channel)
    if own:
        return own.split('|', 1)[0], False
    return url, needs_phone


def say(text):
    """One of the sentences above in the app's language (migration/android/words.py)."""
    from reimagined_words import t
    return t(text)


def not_sent(xbmc, playing, reason):
    """The log's line for a video no TV can open: said before a TV is chosen, so the line names no kind of TV."""
    try:
        import send_log
        send_log.Send(xbmc, '', playing).end('failed', reason)
    except Exception:
        pass


def refused(playing, url, channel, opener=urllib.request.urlopen):
    """What to tell the person when a TV could not open the video, else ''. Kodi may send headers with a link ('address|Referer=...'), a TV is given the address alone. So for such a
    link the address is asked once as a TV asks it, with none of them: a playlist is followed to its first piece. No headers: nothing is asked.
    Only a clear no (REFUSALS, or a web page) blames the site; a time-out or a server's bad moment asks to try again."""
    if '|' not in (_channel(playing, channel) or playing or ''):
        return ''
    try:
        for _ in range(3):      # a list of qualities, one quality's list, a piece
            with opener(urllib.request.Request(url, headers={'Range': 'bytes=0-65535'}), timeout=6) as answer:
                kind = (answer.headers.get('Content-Type') or '').split(';')[0].strip().lower()
                if kind == 'text/html':
                    return SITE_ONLY
                start, base = answer.read(65536), answer.geturl()
            if not start.startswith(b'#EXTM3U'):
                return ''
            entry = next((line.strip() for line in start.decode('utf-8', 'replace').splitlines() if line.strip() and not line.startswith('#')), '')
            if not entry:
                return ''
            url = urllib.parse.urljoin(base, entry)
        return ''
    except urllib.error.HTTPError as error:
        return SITE_ONLY if error.code in REFUSALS else NO_ANSWER
    except Exception:
        return NO_ANSWER


def answering(places, wait):
    """Which of these (address, port) have something listening: all asked at once from one thread. One thread per address took so much of a slow phone
    that a TV's answer came too late, twice in a row (Android 11, runs 51523374699 and 51526814575)."""
    found = set()
    with selectors.DefaultSelector() as waiting:
        try:
            for place in places:
                try:
                    link = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                except OSError:
                    break                       # no more connections allowed at once
                link.setblocking(False)
                state = link.connect_ex(place)
                if state in (0, errno.EINPROGRESS):
                    waiting.register(link, selectors.EVENT_WRITE, place)
                else:
                    link.close()
            end = time.monotonic() + wait
            while waiting.get_map() and time.monotonic() < end:
                for key, _ in waiting.select(max(0, end - time.monotonic())):
                    if key.fileobj.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                        found.add(key.data)
                    waiting.unregister(key.fileobj)
                    key.fileobj.close()
        finally:
            for key in list(waiting.get_map().values()):
                key.fileobj.close()
    return found


def find(cast, phone, log, waits=(3, 6)):
    """1.1's own search, but it talks only to the addresses that answer. A search that finds nothing runs again and waits longer."""
    hosts, tvs = cast.network_hosts(phone), []
    for turn, wait in enumerate(waits, 1):
        began = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            smart = pool.submit(cast.ssdp_locations, hosts, wait)                                        # other smart TVs
            there = answering([(host, port) for port in (8060, 8008) for host in hosts], wait)          # Roku, Chromecast
            locations = smart.result()

        def get(url, timeout):
            to = urllib.parse.urlsplit(url)
            if to.port in (8060, 8008) and (to.hostname, to.port) not in there:
                raise OSError('nothing listens there')
            return cast.http_get(url, timeout + 2)
        tvs = cast.find_tvs(phone, get, workers=8, locations=locations)
        log('Kodi iOS Play on TV: search %d found %d (%d of %d addresses answered, %.1f s)' % (turn, len(tvs), len(there), len(hosts), time.monotonic() - began))
        if tvs:
            break
    return tvs


# Taking the link is not playing it. Until the TV says it plays, the phone's video is only paused; it is stopped after that, and goes on when the TV gives up.
START_WAIT = 45         # seconds a TV gets: a Roku first opens its Media Assistant channel, then loads
SILENT = 10             # seconds without any answer about the video before the person is asked
MEDIA = 'urn:x-cast:com.google.cast.media'


class Watch:
    """What a Roku or smart TV says about its player. Made before the link is sent, so what was on that TV before is not taken for our video."""

    def __init__(self, tv, cast, post=None):
        self.tv, self.cast, self.post = tv, cast, post or _soap
        self.old = self._read()
        self.fresh = self.old[0] in ('', 'idle') or tv['kind'] == 'dlna' and self.old[0] != 'failed'      # a smart TV is stopped first and given a new address
        self.last = ''

    def _read(self):
        """(state, position in ms or None). state: playing, loading, idle, failed; '' when the TV does not say."""
        try:
            if self.tv['kind'] == 'roku':
                said = self.cast.roku_player(self.tv['host'], self.cast.http_get)
                if not said:
                    return '', None
                if said.get('player_id') not in (self.cast.MEDIA_ASSISTANT, '15985', '', None):
                    return 'idle', None         # another app of the Roku
                if said.get('error'):
                    return 'failed', None
                state = {'play': 'playing', 'playing': 'playing', 'pause': 'playing', 'buffer': 'loading', 'startup': 'loading', 'open': 'loading'}
                return state.get(said.get('state', '').lower(), 'idle'), said.get('position_ms')
            body = self.post(self.tv['control'], self.cast.soap('GetTransportInfo', [('InstanceID', '0')]), 'GetTransportInfo')
            state = re.search(r'<CurrentTransportState[^>]*>\s*(\w+)', body)
            if not state:
                return '', None
            if re.search(r'<CurrentTransportStatus[^>]*>\s*ERROR', body):
                return 'failed', None
            return {'PLAYING': 'playing', 'PAUSED_PLAYBACK': 'playing', 'TRANSITIONING': 'loading'}.get(state.group(1).upper(), 'idle'), None
        except Exception:
            return '', None

    def outcome(self, wait):
        """playing, failed, unknown (the TV does not say) or aborted. wait(seconds) is true when it should end."""
        began, before, spoke, active = time.monotonic(), '', False, False
        while True:
            state, position = self._read()
            spoke = spoke or bool(state)
            if state and not self.fresh:          # still the video from before, or its error?
                self.fresh = state != self.old[0] or (position is not None and self.old[1] is not None and position < self.old[1])
            if state and self.fresh:
                self.last = state
                active = active or state in ('playing', 'loading')
                if state == before and (state in ('playing', 'failed') or state == 'idle' and active):       # said twice in a row: some say "playing" for a moment and stop
                    return 'playing' if state == 'playing' else 'failed'
                before = state
            else:
                before = ''
            gone = time.monotonic() - began
            if gone >= START_WAIT:
                return 'unknown' if not spoke or not self.fresh and self.old[0] == 'playing' else 'failed'
            if gone >= SILENT and not spoke:
                return 'unknown'
            if wait(1):
                return 'aborted'

    def stop(self):
        """The TV gave up or took too long: it must not start later by itself while the phone plays."""
        try:
            if self.tv['kind'] == 'dlna':
                self.post(self.tv['control'], self.cast.soap('Stop', [('InstanceID', '0')]), 'Stop')
            elif self.fresh and self.last == 'loading':          # only while our own channel is loading: Home closes whatever the Roku shows
                self.cast.http_post('http://%s:%d/keypress/Home' % (self.tv['host'], self.cast.PORT))
        except Exception:
            pass


def _soap(control, body, action):
    asked = urllib.request.Request(control, data=body.encode('utf-8'), method='POST',
                                   headers={'Content-Type': 'text/xml; charset="utf-8"', 'SOAPAction': '"urn:schemas-upnp-org:service:AVTransport:1#%s"' % action})
    with urllib.request.urlopen(asked, timeout=3) as answer:
        return answer.read(65536).decode('utf-8', 'replace')


def begin(tv, cast, dialog):
    """Just before the link goes out. The Watch for handed_over(); None for a Chromecast, which answers for itself (CastState)."""
    dialog.notification('Play on TV', say(WAITING), 'info', 5000)
    return None if tv['kind'] == 'chromecast' else Watch(tv, cast)


def handed_over(watch, xbmc, dialog, player, stopped=lambda: False, sent=lambda outcome, reason='': None):
    """After the TV took the link: whether the phone may stop its video. '' = it may; 'left' = the person went on by themselves, nothing to say;
    else the sentence for the person, who gets the phone's video back (the caller plays it on)."""
    def file():
        try:
            return player.getPlayingFile() if player.isPlayingVideo() else ''
        except Exception:
            return ''
    ours, monitor = file(), xbmc.Monitor()
    outcome = watch.outcome(lambda seconds: stopped() or file() != ours or monitor.waitForAbort(seconds))
    xbmc.log('Kodi iOS Play on TV: %s after the link: %s (last said: %s)' % (watch.tv['kind'], outcome, watch.last or 'nothing'), xbmc.LOGINFO)
    sent(outcome, 'not_started' if outcome == 'failed' else '')
    if outcome == 'unknown' and dialog.yesno('Play on TV', say(IS_IT_PLAYING)):
        outcome = 'playing'
    if outcome == 'playing':
        return '' if file() == ours else 'left'
    if outcome == 'aborted':
        return 'left'
    watch.stop()
    return say(NOT_STARTED)


class CastState:
    """Reads a Chromecast's media messages after LOAD. The first one used to count as playing, also when it said the video had failed."""

    def __init__(self, url):
        self.url, self.others = url, set()

    def feed(self, payload):
        """playing, failed or '' (go on waiting). The answer to our own LOAD (request 2) is about our video, whatever address it names."""
        for status in payload.get('status') or []:
            session, media = status.get('mediaSessionId'), (status.get('media') or {}).get('contentId')
            if payload.get('requestId') == 2:
                self.others.discard(session)
            elif media and media != self.url:
                self.others.add(session)            # the video from before, on its way out
            if session is not None and session in self.others:
                continue
            state = status.get('playerState')
            if state in ('PLAYING', 'PAUSED'):
                return 'playing'
            if state == 'IDLE' and status.get('idleReason') in ('ERROR', 'CANCELLED', 'FINISHED'):
                return 'failed'
        return ''

"""A film or episode from debrid or a hosted file whose host stops sending (PC test, 2026-12-30: the picture froze for 47 s and the player closed with nothing said;
ISSUE-647 before it: the same after a seek on a debrid link).

Kodi says the playback ENDED, far from the end. Then, never more than three tries in all:
  1. the same file again with a fresh link, at the same place;
  2. if that ends early or does not start: the next link of the same quality (a hosted file: from another host);
  3. then one card in plain words, with "Try again" and "Choose another".
Never another quality and never a question before the card. A person pressing Stop or Back, or choosing another film, ends it at once. Without internet, or while the
app is not in front, it waits. Live TV, a trailer, a title of unknown length and a video that is on a TV are left alone. While the picture stands still for STILL_SECONDS
the app says "Reconnecting", and a hosted film goes on with another file of its quality from another host, as soon as one is there (stream_spare.py looks from LOOK_SECONDS on);
without one, after DEAD_SECONDS without a filling buffer (a file too big for the line) it stops that file itself and goes on with 2: the same one would be as slow. Nothing is marked watched: the place stays on Continue (the same 92 % line ios_continue uses), and no next episode starts.

A film from P2P (Windows) is never tried again by itself: there is no other sender to go to. It waits as long as its server has something to give (p2p_direct), and after PEER_SECONDS
without a new piece, or when Kodi ends it far from its end, the card comes at once.

The retry is our own route run again (own_play), told through window properties what to prefer and leave out; no address or file name goes into a link or the log.
Kodi-free but for kodi_watch at the end: everything Kodi does is passed in, so the rules are tested without it."""
import hashlib
import json
import os
import time
import urllib.parse
import uuid

NEAR_END = 0.92          # ios_continue.FINISHED: a stop this far in is the end, not a lost stream
STILL_SECONDS = 10       # a picture that has not moved this long gets the word "Reconnecting"
LOOK_SECONDS = 3         # a hosted film that has not moved this long: another file is looked for, quietly
DRY_LEFT = 45            # a hosted film with so many seconds left in the buffer whose host sends too little: another file is looked for while the picture still runs (laptop, 2026-12-31: the
DRY_SPAN = 8             # reader timed out four times in the 90 s before the picture stood). Too little: less than half of what was played, over so many seconds
DRY_SECONDS = 2          # such a film that then stands still goes on with the other file after so long
STUCK_SECONDS = 6        # and any other one whose buffer does not fill at all
SOON = 5                 # a buffer that will be full in this many seconds is waited for first
HELD_SECONDS = 60        # a hosted film is given up after standing still this long although its buffer still creeps up: a host that holds us back never stops doing that (HOME PC, 2026-12-31)
MOST_HOSTS = 3           # so many hosts are left behind for one film before the card
JUMP_SECONDS = 15        # so long a jump into a picture that stands still may take, and JUMPS_SECONDS all of them together, before that verdict falls
JUMPS_SECONDS = 30
DEAD_SECONDS = 45        # a picture that stands still this long while the buffer does not fill is lost, though Kodi has not said "ended" (it can go on filling for good)
ALONE_SECONDS = 15       # the same for a hosted film when the look for another file is over and found none: 25 s after the picture stood still, not 65 (laptop, 2026-12-31)
BOX_COUNTS = 2           # seconds a closed "Playback failed" box explains a stop
CLOSING_SECONDS = 6      # the lost video may still be closing this long
CLOSE_LOOK = 0.1         # seconds between two looks while a retry opens: Kodi's own "Playback failed" is gone before it can be read
FAILS_IN = 3             # seconds after a "stopped" in which Kodi's own "Playback failed" must be there to explain it
JUST_HANDED = 120        # seconds: a link handed over at most this long ago that ends without a picture died at its start
PEER_SECONDS = 60        # a P2P film whose next piece has not come for so long: the card
WAITS = 'KodiIOS.Peer.Waits'     # since when (time of day) the running P2P film waits for a piece (p2p_skip)
RETRY_WAIT = 90          # seconds a retry may take to show a picture before the card is shown instead
LINK = 'KodiIOS.Own.Link'        # what our route handed to Kodi (own_play, note_link)
RETRY = 'KodiIOS.Own.Retry'      # what the next run of our route must prefer and leave out (take_retry)
ASKED = 'KodiIOS.Own.Asked'      # the number of the last start anyone asked for
SAID = 'KodiIOS.Own.Retry.Said'  # what became of a retry that shows no picture (canceled, failed)
PLACE = 'KodiIOS.Play.Place'     # "seconds total" of the video that plays, for anyone who has to know whether an end was early (binge)
CANCELLED = 'kr.cancelled'      # when a card or Back ended a start (own_play.person_cancelled, back_shield)
ENDED = 'kr.ended'       # Windows, held_back.py: when it handed on a Back that ends a start
TV = ('KodiIOS.TV.Starting', 'KodiIOS.AirPlay.Card')      # set while the video is being sent to, or is on, a TV
RECONNECTING = 'Reconnecting'
TITLE = 'The video stopped'
MESSAGE = 'The source stopped sending, and two other tries did the same. Your place is saved.'
SLOW = 'The source sends too slowly to play this file. Your place is saved.'
OFFLINE = 'No internet connection'
OWN_VALUES = ('lost_step', 'lost_id', 'choose', 'wait_for', 'ios_next', 'reload')      # what a start before this one was told, not what the film is
AGAIN, ANOTHER, CLOSE = 'Try again', 'Choose another', 'Close'


def identity(item):
    """A short stand-in for one file: never its name or address."""
    item = item or {}
    name = str(item.get('torrent_hash') or item.get('name') or '').lower()
    return hashlib.sha1(name.encode('utf-8', 'replace')).hexdigest()[:16] if name else ''


def host_of(url):
    """The host's family (every file of one service has a sub-domain of its own), as hosted_sources.family."""
    try:
        host = urllib.parse.urlsplit(str(url or '').split('|')[0]).hostname or ''
    except ValueError:
        return ''
    return '.'.join(host.split('.')[-2:])


def early(position, total):
    return total > 0 and 0 <= position < NEAR_END * total


def ended_early(home):
    """True when the video that just ended stopped far from its end (the last place seen)."""
    try:
        position, total = (float(part) for part in str(home.getProperty(PLACE) or '').split())
    except ValueError:
        return False
    return early(position, total)


def _read(home, name):
    try:
        value = json.loads(home.getProperty(name) or '{}')
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _fresh():
    return uuid.uuid4().hex[:12]


def note_link(home, url, values, item, quality, source_url='', retry=None):
    """own_play, as it hands a link to Kodi: what plays now, for a retry. In memory only (a window property). `retry`: what take_retry gave this run."""
    retry = retry or {}
    hosted = (item or {}).get('source') == 'hosted'
    home.setProperty(LINK, json.dumps({'url': str(url or '').split('|')[0], 'values': dict(values or {}), 'quality': _bucket(quality), 'id': identity(item),
                                       'host': host_of(source_url or url) if hosted else '', 'asked': home.getProperty(ASKED), 'handed': time.time(),
                                       'lost': retry.get('lost') or [], 'lost_hosts': retry.get('lost_hosts') or [], 'at': retry.get('at') or 0, 'total': retry.get('total') or 0,
                                       'file': (item or {}).get('checked') if hosted else None, 'others': (item or {}).get('others') if hosted else None}))


def note_peers(home, url, values):
    """A P2P film has its picture: the watch takes care of it from here (until then P2P goes through its own list of versions)."""
    asked = home.getProperty(ASKED)
    retry = _read(home, RETRY)
    home.setProperty(LINK, json.dumps({'url': str(url or '').split('|')[0], 'values': dict(values or {}), 'quality': '', 'id': '', 'host': '', 'asked': asked, 'handed': time.time(), 'peers': True,
                                       'lost': [], 'lost_hosts': [], 'at': retry.get('at') or 0 if retry.get('ask') == asked else 0, 'total': 0, 'file': None, 'others': None}))


def site_of(home, url):
    """Which site the film that plays came from ('111477', '4khdhub'), '' when it is not known: for Continue, which keeps it with the link (ios_continue.update)."""
    file = _read(home, LINK).get('file') or {}
    return str(file.get('site') or '') if file.get('url') and file['url'] == str(url or '').split('|')[0] else ''


def take_retry(home, values):
    """own_play, at its start -> what this run must prefer and leave out; {} for a run a person asked for; None for a retry nobody wants any more (another film was
    chosen, or it was given up). A run a person asked for ends every retry still under way."""
    mine = str((values or {}).get('lost_id') or '')
    if mine:
        note = _read(home, RETRY)
        return note if wanted(home, values) and note.get('ask') == mine and _read(home, SAID).get('ask') != mine else None      # (Kodi may run a route again after a no)
    home.setProperty(ASKED, _fresh())
    for name in (RETRY, LINK, SAID):
        home.clearProperty(name)
    return {}


def wanted(home, values):
    """False once a retry is out of date. own_play asks it all the way to the hand-over."""
    mine = str((values or {}).get('lost_id') or '')
    return not mine or home.getProperty(ASKED) == mine


def by_itself(values):
    """The two tries nobody pressed for: they take the same quality or nothing, and ask nothing."""
    return str((values or {}).get('lost_step') or '') in ('1', '2')


def _say(home, values, what):
    mine = str((values or {}).get('lost_id') or '')
    if mine and wanted(home, values):
        home.setProperty(SAID, json.dumps({'ask': mine, 'what': what}))


def canceled(home, values):
    """own_play: the person pressed Back or Cancel: nothing more is tried or asked."""
    if not wanted(home, values):      # the film chosen since keeps what is its own
        return
    _say(home, values, 'canceled')
    for name in (RETRY, LINK):
        home.clearProperty(name)


def failed(home, values):
    """own_play: a try nobody pressed for found nothing that starts in this quality: the next step follows at once."""
    _say(home, values, 'failed')


def arrange(items, retry):
    """Ranked rows for a retry: the files that were lost are gone, a try nobody pressed for keeps to its quality, and the file wanted again comes first.
    For every start: what Kodi could not open a moment ago is left out (hosted_memory.cannot_open)."""
    import hosted_memory
    items = [item for item in items if not hosted_memory.unopened({'id': identity(item)})]
    if not retry:
        return items
    leave, same, only = set(retry.get('leave') or ()) - {''}, retry.get('same') or '', retry.get('only') or ''
    kept = [item for item in items if identity(item) not in leave and (not only or _bucket(item.get('quality') or 'sd') == only)]
    return sorted(kept, key=lambda item: 0 if same and identity(item) == same else 1)


def _bucket(quality):
    """The quality as the picker names it (own_pipeline.BUCKETS); '' stays ''."""
    if not quality:
        return ''
    import own_pipeline
    return own_pipeline.bucket_of(quality)


def quality_of(resolution):
    """Kodi's own word for the height of the picture (VideoPlayer.VideoResolution) -> the quality to ask for again."""
    word = str(resolution or '').lower()
    if word in ('4k', '8k', '2160', '4320'):
        return '4k'
    return '%sp' % word if word in ('1080', '720') else 'sd' if word.isdigit() and int(word) < 720 else ''


def _url(values):
    return 'plugin://plugin.video.kodi.ios.watch/?' + urllib.parse.urlencode(values)


def retry_url(link, step, ask=''):
    values = {k: v for k, v in (link.get('values') or {}).items() if k not in OWN_VALUES}
    values.update(lost_step=step, lost_id=ask)
    if link.get('quality'):
        values['wait_for'] = link['quality']      # the same quality, without asking
    return _url(values)


def choose_url(link, ask=''):
    values = {k: v for k, v in (link.get('values') or {}).items() if k not in OWN_VALUES}
    values.update(choose='1', lost_step=0, lost_id=ask)      # the same place
    return _url(values)


class Watch(object):
    """One per app run. Call started / seek / stopped from Kodi's notices and tick about once a second.
    playing() -> (address playing now, position, total, paused) or None; play(url) starts a plugin link; ask(title, text) -> 'again', 'another' or '';
    say(text) shows a short notice; idle() -> nothing is playing or being opened; jump(seconds) moves the picture; quality() -> that of the picture, for a link that came without;
    stop() ends what plays; leave() ends what Kodi is still opening; level() -> how full Kodi's buffer is, 0 to 100;
    away() -> 'background' (the app is not in front, the phone is locked), 'offline' or ''; box(sure) -> True when Kodi says that a start failed (its box is closed then;
    sure: only the one with that heading).

    Every start has a number of its own (ASKED). A retry counts only while its number is the last one: a film the person chose since then, or a retry given up, ends it."""

    def __init__(self, home, playing, play, ask, say, idle=lambda: True, clock=time.monotonic, log=lambda text: None, jump=lambda seconds: None, quality=lambda: '',
                 away=lambda: '', box=lambda sure=False: False, stop=lambda: None, level=lambda: 0, spare=None, leave=None, ahead=lambda total: None):
        self.home, self.playing, self.play, self.ask, self.say, self.idle, self.clock, self.log = home, playing, play, ask, say, idle, clock, log
        self.jump, self.quality, self.away, self.box, self.stop, self.level = jump, quality, away, box, stop, level
        self.leave = leave or stop
        self.ahead = ahead         # ahead(total): seconds of the film in the buffer after the picture, or None
        self.opening = False       # a link was handed over a moment ago and has no picture yet
        self.spare = spare         # stream_spare.Spare: start(link), found(link) -> a checked file or None, drop()
        self.pending = None        # a retry with no picture yet: {'ask', 'until', 'link', 'step', 'stopped'}
        self.seen = ''             # the start (ASKED) that had its picture, or whose early death was dealt with
        self.fell = None           # when Kodi last said "stopped" while nothing had a picture: a person's Stop, or a file it could not open
        self.due = None            # a lost stream nothing was done about yet: {'link', 'step', 'since', 'offline', 'look'}
        self._reset()

    def _reset(self):
        self.link = None
        self.position = self.total = self.moved_at = self.want = 0.0
        self.told = False
        self.low = None            # (when, how full) at the beginning of a standstill
        self.ends, self.dry = [], False      # (when, picture, end of the buffer) of the last seconds; True: the host sends too little
        if self.spare:
            self.spare.drop()
        self.gone_at = float('-inf')      # when the internet was last seen gone
        self.full, self.filled_at = 0, 0.0      # the most the buffer held since the picture stood still, and when
        self.goal, self.jumped_at, self.said_at = None, float('-inf'), float('-inf')      # a jump Kodi has not carried out yet, and when it was asked for

    def on_tv(self):
        return any(self.home.getProperty(name) for name in TV)

    def started(self):
        """A first picture: is it the link our own route handed over?"""
        if self._person_left():
            return
        self._reset()
        self.home.clearProperty(PLACE)
        pending, self.pending, self.due, self.fell = self.pending, None, None, None
        link = _read(self.home, LINK)
        self.seen = link.get('asked') or ''      # whatever has a picture now: that link's start is over
        now = self.playing()
        if not link or not now or str(now[0]).split('|')[0] != link.get('url') or link.get('asked') != self.home.getProperty(ASKED):
            if pending:
                self._give_up(pending['ask'])      # another film plays: the retry under way must not replace it
            return
        if str((link.get('values') or {}).get('type') or '') not in ('movie', 'episode'):
            return
        self.link, self.moved_at = link, self.clock()
        self.want = float(link.get('at') or 0)      # where the lost try stopped

    def _give_up(self, ask):
        if self.home.getProperty(ASKED) == ask:
            self.home.setProperty(ASKED, _fresh())
            self.home.clearProperty(RETRY)

    def pace(self):
        """Seconds until the next tick."""
        return CLOSE_LOOK if self.pending or self.opening else 1

    def _person_left(self):
        """Back while the film opened. Kodi has the file by then and shows its circle for the buffer: Back took only that circle away, and the film came to full screen all the same
        (laptop, 2026-12-31). So what is being opened is ended here, and nothing is tried in its place. -> True when it was."""
        link = _read(self.home, LINK)
        asked, handed = link.get('asked'), float(link.get('handed') or 0)
        self.opening = bool(asked) and asked != self.seen and asked == self.home.getProperty(ASKED) and 0 <= time.time() - handed < JUST_HANDED
        if not self.opening:
            return False
        try:
            if float(self.home.getProperty(ENDED) or 0) <= handed:      # that Back was for a start before this one
                return False
        except ValueError:
            return False
        self.log('lost stream: Back while it was being opened')
        self.seen, self.opening, self.pending, self.due = asked, False, None, None
        self._reset()
        self._give_up(asked)
        self.home.clearProperty(LINK)
        self.leave()
        return True

    def tick(self):
        if self._person_left():
            return
        if self.due:
            return self._go()
        if self.pending:
            return self._wait()
        if self.fell is not None:
            return self._could_not_open()
        now = self.playing()
        if not now:
            return
        address, position, total, paused = now
        if self.link is not None and str(address).split('|')[0] != self.link.get('url') and not self.on_tv():      # Kodi names the next film as soon as it is opened, and still waits for
            self.log('lost stream: another film is being opened')                                                  # this one: a stop now would end them both (laptop, 2026-12-31)
            self._reset()
        if total > 0:
            self.home.setProperty(PLACE, '%.1f %.1f' % (position, total))
        if self.link is None and not self._from_peers(address):
            return
        if not self.link.get('quality'):
            self.link['quality'] = self.quality()
        if total <= 0:      # its length is not known yet: nothing can be decided, and the place to go back to is kept
            return
        self.total = total
        if self.want:
            want, self.want = self.want, 0.0
            if position < want - 15 and want < total:      # Kodi did not start a restarted link where it was told to (PC, 2026-12-30): jump there
                self.log('lost stream: back to %d s' % want)
                self.jump(want)
                self.position, self.moved_at = want, self.clock()
                return
        if paused or self.on_tv() or abs(position - self.position) >= 0.3:
            self.moved_at, self.told, self.goal, self.low = self.clock(), False, None, None
            self.position = position
            self._look_ahead(position, total, paused)
            return
        if self.link.get('peers'):
            if early(position, total) and self._no_piece():
                return self._frozen(total, least=3)
            self.position = position
            return
        if early(position, total) and self._other_file():
            return self._frozen(total, self.spare.found(self.link))
        if not self.told and self.clock() - self.moved_at >= STILL_SECONDS and early(position, total):
            self.told = True
            self.log('lost stream: the picture stands still')
            self._reconnecting()
            self.full, self.filled_at = self.level(), self.clock()
        elif self.told:
            level = self.level()
            if level > self.full:
                self.full, self.filled_at = level, self.clock()
            elif self.clock() - self.filled_at >= ALONE_SECONDS and self.clock() - self.jumped_at >= JUMP_SECONDS and self._alone():
                return self._frozen(total, least=3)      # nothing is left to search for: the card at once
            elif self.clock() - self.filled_at >= DEAD_SECONDS and (self.clock() - self.jumped_at >= JUMP_SECONDS
                                                                     or self.clock() - self.moved_at >= STILL_SECONDS + DEAD_SECONDS + JUMPS_SECONDS):
                return self._frozen(total)
            if self._held_back():
                return self._frozen(total)
        self.position = position

    def _from_peers(self, address):
        link = _read(self.home, LINK)
        if not link.get('peers') or link.get('url') != str(address).split('|')[0] or not link.get('asked') or link['asked'] != self.home.getProperty(ASKED):
            return False
        self._reset()
        self.link, self.seen, self.opening = link, link['asked'], False
        self.moved_at, self.want = self.clock(), float(link.get('at') or 0)
        return True

    def _no_piece(self):
        try:
            since = float(self.home.getProperty(WAITS) or 0)
        except ValueError:
            return False
        return since > 0 and time.time() - since >= PEER_SECONDS

    def _look_ahead(self, position, total, paused):
        """The picture runs: does its hosted file still arrive? When it does not and the buffer is nearly used up, another file is looked for now, not when the picture stands."""
        now = self.clock()
        if paused or not self.spare or not self.link.get('host') or not self.link.get('quality') or not early(position, total) or self.on_tv():
            self.ends = []
            return
        if self.ends and now - self.ends[-1][0] < 2:
            return
        left = self.ahead(total)
        if left is None or (self.ends and not 0 <= position - self.ends[-1][1] <= 3 * (now - self.ends[-1][0]) + 1):      # not known, or a jump: anew
            self.ends, self.dry = [], False
            return
        self.ends = [one for one in self.ends if now - one[0] <= DRY_SPAN + 4] + [(now, position, position + left)]
        first = self.ends[0]
        if now - first[0] < DRY_SPAN:
            return
        dry = left <= DRY_LEFT and position + left < total * NEAR_END and self.ends[-1][2] - first[2] < (position - first[1]) / 2.0
        if dry and not self.dry:
            self.log('lost stream: the host sends too little, %d s are left' % left)
        self.dry = dry
        if dry:
            self.spare.start(self.link)

    def _held_back(self):
        return bool(self.link.get('host')) and self.clock() - self.moved_at >= HELD_SECONDS + (JUMPS_SECONDS if self.clock() - self.jumped_at < JUMP_SECONDS else 0)

    def _other_file(self):
        """A hosted film stands still: another file is looked for. -> True when it is there and this one had its STILL_SECONDS."""
        still = self.clock() - self.moved_at
        if not self.spare or not self.link.get('host') or not self.link.get('quality') or still < (DRY_SECONDS if self.dry else LOOK_SECONDS):
            return False
        if self.low is None:
            self.low = self.clock(), self.level()
        self.spare.start(self.link)
        if not self.spare.found(self.link):
            return False
        if self.level() <= self.low[1] and self.clock() - self.jumped_at >= STILL_SECONDS and still >= (DRY_SECONDS if self.dry else STUCK_SECONDS):      # nothing arrives
            return True
        if still < STILL_SECONDS or not self.told:
            return False
        if self.clock() - self.jumped_at < STILL_SECONDS and still < STILL_SECONDS + JUMPS_SECONDS:      # a jump gets as long as the picture did
            return False
        (at, low), level = self.low, self.level()
        coming = level > low and (100 - level) * (self.clock() - at) <= SOON * (level - low)
        return not coming or still >= STILL_SECONDS + SOON

    def _alone(self):
        """No other file of this quality exists. A gap in the signal looks the same from here, and Kodi goes on by itself after one: then the old time counts (iPhone chat, 2026-12-31:
        films were stopped one second after the signal was back). A phone has such gaps all the time: always the old time."""
        import pack_rule
        if pack_rule.phone() or not (self.spare and self.link.get('host') and self.spare.nothing(self.link)):
            return False
        if self.away():
            self.gone_at = self.clock()
        return self.clock() - self.gone_at >= DEAD_SECONDS

    def _reconnecting(self):
        self.said_at = self.clock()
        self.say(RECONNECTING)

    def _slow_host(self, link):
        if link.get('host'):      # it comes last for a while
            import stream_spare
            stream_spare.note_slow(self.home, link['host'])

    def _frozen(self, total, file=None, least=2):
        link, position = self.link, self.position
        if self.goal is not None and early(self.goal, total):
            position = self.goal      # they had jumped on: the next file starts there
        self.log('lost stream: it does not go on; stopped at %d of %d s' % (position, total))
        self._slow_host(link)
        self._reset()
        self._lost(link, position, total, least, slow=True, closing=20, file=file)
        self.stop()

    def _lost(self, link, position, total, least=1, slow=False, closing=0, file=None):
        try:
            step = int((link.get('values') or {}).get('lost_step') or 0) + 1
        except ValueError:
            step = 1
        self.due = {'link': dict(self._with_lost(link), at=int(position), total=int(total), slow=slow, spare=file), 'step': max(step, least), 'since': self.clock() + closing, 'offline': 0.0, 'look': 0.0,
                    'asked': link.get('asked')}

    def seek(self, position):
        """A jump by the person: the place is where they went (a jump to the end is an end). It is no movement of the picture: Kodi says it before it is done, and with a host that
        sends nothing it is never done (laptop, 2026-12-31: every press began the wait anew, 3.5 minutes)."""
        self.goal, self.jumped_at, self.want = float(position), self.clock(), 0.0
        if self.total > 0:
            self.home.setProperty(PLACE, '%.1f %.1f' % (self.goal, self.total))
        if self.told and self.clock() - self.said_at >= STILL_SECONDS:
            self._reconnecting()

    def stopped(self, end):
        """-> '' (nothing to do), 'fresh', 'other', 'ask', or 'later' (it waits: something is still closing, no internet, the app is not in front)."""
        link, position, total = self.link, self.want or (self.position if self.goal is None else self.goal), self.total
        still, file = self.told, self.spare.found(link) if self.spare and link else None
        self._reset()
        if link is None:
            died = self._died_at_its_start() if end else None
            if self.pending:      # a retry that never had a picture: a person's Stop, or Kodi could not open it. _wait tells them apart
                self.pending['stopped'] = self.clock()
                if died and died.get('asked') == self.pending['ask']:
                    self.pending['failed'] = True
                return ''
            if not died:
                self.fell = None if end else self.clock()
                return ''
            return self._after_a_dead_start(died, 'ended before its first picture')
        total = total or float(link.get('total') or 0)
        if not end or not early(position, total) or self.on_tv():
            return ''
        self.log('lost stream: ended early at %d of %d s' % (position, total))
        if still and link.get('host'):      # it stood still before the host let go: not that host again
            self._slow_host(link)
        self._lost(link, position, total, 3 if link.get('peers') else 2 if file or (still and link.get('host')) else 1, file=file)
        return self._go() or 'later'

    def _died_at_its_start(self):
        """The link that was just handed over, when it ended before it had a picture: Kodi says "ended" only when the file itself had nothing more to give (laptop, 2026-12-31: the
        server refused the bytes at the saved place: Home, and not a word). A person's Stop or Back is never an "ended", and a link of another day has its own guard."""
        link = _read(self.home, LINK)
        if not link.get('asked') or link['asked'] == self.seen or link['asked'] != self.home.getProperty(ASKED) or not link.get('quality') or self.on_tv():
            return None
        if str((link.get('values') or {}).get('type') or '') not in ('movie', 'episode') or not 0 <= time.time() - float(link.get('handed') or 0) < JUST_HANDED:
            return None
        return link

    def _after_a_dead_start(self, link, what):
        self.log('lost stream: ' + what)
        self._leave_out(link)
        self.seen = link['asked']
        self._lost(link, float(link.get('at') or 0), float(link.get('total') or 0), 2)      # that file does not play: not the same one again
        return self._go() or 'later'

    def _leave_out(self, link):
        """Kodi could not open this file: for a while no start takes it, also not one the person asks for. Without internet it says nothing about the file."""
        if self.away() != 'offline':
            import hosted_memory
            hosted_memory.cannot_open(link, self.home)

    def _by_the_person(self, link):
        """Did a card or Back end this start? Kodi's second place for that box (PlayListPlayer.cpp, after 20 s without a file, also after a Back) cannot be meant here: it never began
        to open a film then, so it said no "stopped" either, and without one nobody looks for the box. Time says nothing: the card may have waited for the tap (laptop, 2026-12-31)."""
        try:
            return float(self.home.getProperty(CANCELLED) or 0) > float(link.get('handed') or 0)
        except ValueError:
            return False

    def _could_not_open(self):
        """Kodi said "stopped" before a first picture. It says so for a person's Stop and for a file it could not open (laptop, 2026-12-31: a server that passed the check and
        then closed the line or answered 503: the box, and the second good file was never asked). Only for the second it also shows its own "Playback failed" (CVideoPlayer::OnExit:
        never after a close). A phone tries a hosted file itself first (own_play.open_hosted), so there it is rare: a debrid link, or a file handed over without the cache."""
        link = self._died_at_its_start()
        if link and self._by_the_person(link):
            link = None
        if link and self.box(True):
            self.fell = None
            return self._after_a_dead_start(link, 'could not be opened')
        if not link or self.clock() - self.fell >= FAILS_IN:
            self.fell = None
            if link and self.idle():      # a person's Stop: that start is over, and a box that comes later belongs to something else
                self.seen = link['asked']

    @staticmethod
    def _with_lost(link):
        """The link, itself added to what was lost."""
        out = dict(link)
        for names, own in (('lost', 'id'), ('lost_hosts', 'host')):
            out[names] = [x for x in link.get(names) or [] if x != link.get(own)] + ([link[own]] if link.get(own) else [])
        return out

    def _go(self):
        """What a lost stream asks for, once nothing else plays and the line is there. -> '' while it waits or when it is over."""
        due = self.due
        link, now = due['link'], self.clock()
        playing = self.playing()
        if self.home.getProperty(ASKED) != due['asked'] or (playing and str(playing[0]).split('|')[0] != link.get('url')):
            self.log('lost stream: another film was chosen')
            self.due = None
            return ''
        if now < due['look']:
            return ''
        away = self.away()
        if away == 'background':      # locked or not in front: nothing is searched; it goes on once the person is back
            due['since'], due['look'] = now, now + 2
            return ''
        if away == 'offline':
            if not due['offline']:
                due['offline'] = now
                self.say(RECONNECTING)
            due['look'] = now + 3
            if now - due['offline'] < RETRY_WAIT:
                due['since'] = self.clock()
                return ''
        if not self.idle():
            if now - due['since'] > CLOSING_SECONDS:      # something else is being opened
                self.due = None
            return ''
        self.due = None
        if away == 'offline':
            self._stop_and_ask(link, due['asked'], OFFLINE)
            return 'ask'
        return self._step(link, due['step'], due['asked'])

    def _step(self, link, step, asked):
        file, link = link.get('spare'), {k: v for k, v in link.items() if k != 'spare'}
        if file and len(link.get('lost_hosts') or ()) <= MOST_HOSTS:      # it is there and checked: also after two tries, as long as every host had its one chance
            step = 2
        else:
            file = None
        if step > 2 or not link.get('quality'):      # (a picture whose quality is not known: another file could be a bigger one)
            self.log('lost stream: asking')
            self._stop_and_ask(link, asked, SLOW if link.get('slow') or link.get('peers') else MESSAGE)
            return 'ask'
        ask = _fresh()
        retry = {'ask': ask, 'at': link['at'], 'total': link.get('total') or 0, 'only': link['quality'], 'lost': link['lost'], 'lost_hosts': link['lost_hosts']}
        if step == 1:
            retry['same'] = link.get('id')
            if link.get('file'):      # a hosted file: its own address is looked at before anything is searched (own_play.lost_file)
                retry['file'] = dict(link['file'], quality=link['quality'])
        else:      # the fresh link was lost too: another file, and a hosted one from another host
            retry.update(leave=link['lost'], hosts=link['lost_hosts'])
            if file:
                retry['file'] = dict(file, quality=link['quality'])
        self.log('lost stream: goes on with another file' if file else 'lost stream: try %d of 3' % (step + 1))
        self.say(RECONNECTING)
        self.pending = {'ask': ask, 'until': self.clock() + RETRY_WAIT, 'link': link, 'step': step, 'stopped': None}
        self._start(ask, retry, retry_url(link, step, ask))
        return 'fresh' if step == 1 else 'other'

    def _start(self, ask, retry, url):
        self.home.clearProperty(SAID)
        self.home.setProperty(ASKED, ask)
        self.home.setProperty(RETRY, json.dumps(retry))
        self.play(url)

    def _wait(self):
        """A retry is under way: is it still wanted, did it fail, does it take too long?"""
        pending = self.pending
        said = _read(self.home, SAID)
        what = said.get('what') if said.get('ask') == pending['ask'] else ''
        if self.home.getProperty(ASKED) != pending['ask'] or what == 'canceled':
            self.pending = None
            return
        stopped = pending['stopped'] is not None
        if self.box(not stopped):      # it can come a moment before the notice of the stop; alone it proves nothing (the try before may have left it)
            pending['box'] = self.clock()
        if stopped and not what:
            if self.clock() - pending.get('box', float('-inf')) < BOX_COUNTS or pending.get('failed'):
                what, pending['failed'] = 'failed', True      # kept: Kodi may still be closing the file
            elif self.clock() - pending['stopped'] < 1:
                return
            else:      # a person's Stop
                self.pending = None
                self._give_up(pending['ask'])
                return
        if not what and self.clock() < pending['until']:
            return
        if not self.idle():      # Kodi is still opening it, or closing it
            return
        self.pending = None
        link = pending['link']
        handed = _read(self.home, LINK)
        if handed.get('asked') == pending['ask']:      # what this try handed over is lost as well
            link = dict(self._with_lost(dict(link, id=handed.get('id'), host=handed.get('host'))), id=link.get('id'), host=link.get('host'))
            if pending.get('failed'):
                self._leave_out(handed)
        if what:
            self._step(link, pending['step'] + 1, pending['ask'])
        else:
            self._stop_and_ask(link, pending['ask'])

    def _stop_and_ask(self, link, asked, text=MESSAGE):
        if self.home.getProperty(ASKED) != asked:
            return
        ask = _fresh()
        self.home.setProperty(ASKED, ask)      # a retry still searching ends here
        self.home.clearProperty(RETRY)
        answer = self.ask(TITLE, text)
        if answer not in ('again', 'another') or self.home.getProperty(ASKED) != ask or not self.idle():
            return
        retry = {'ask': ask, 'at': link.get('at') or 0, 'total': link.get('total') or 0}      # a new start by the person: any file may be used, at the same place
        if answer == 'another':      # never one of those that were just lost
            retry.update(leave=link.get('lost') or [], hosts=link.get('lost_hosts') or [], lost=link.get('lost') or [], lost_hosts=link.get('lost_hosts') or [])
        self._start(ask, retry, retry_url(link, 0, ask) if answer == 'again' else choose_url(link, ask))


FAILED_BOX = 16026       # Kodi's words "Playback failed"


def kodi_watch(xbmc, xbmcgui, log, words=lambda text: text, background=lambda: False):
    """The Watch joined to the running Kodi: -> a Monitor that also has tick(); call tick from the thread that made it, pace() seconds apart.
    `background()`: True while the app is not in front or the phone is locked (the PC has no such thing)."""
    home = xbmcgui.Window(10000)
    player = xbmc.Player()

    def playing():
        try:
            if not player.isPlayingVideo():
                return None
            return player.getPlayingFile(), float(player.getTime()), float(player.getTotalTime()), bool(xbmc.getCondVisibility('Player.Paused'))
        except Exception:
            return None

    def ahead(total):
        """Seconds of the film Kodi holds after the picture (its own answer, in percent of the film)."""
        try:
            for one in rpc('Player.GetActivePlayers'):
                if one.get('type') == 'video':
                    said = rpc('Player.GetProperties', playerid=one['playerid'], properties=['cachepercentage', 'percentage'])
                    return max(0.0, (float(said['cachepercentage']) - float(said['percentage'])) * total / 100.0)
        except Exception:      # noqa: BLE001 - not told: the standstill itself is waited for
            pass
        return None

    def rpc(method, **params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))['result']

    def ask(title, text):
        heading, message = words(title), words(text)
        if os.name == 'nt':
            try:
                import win_dialogs
                return {0: 'again', 1: 'another'}.get(win_dialogs.card(heading, message, words(AGAIN), words(ANOTHER), start=0, third=words(CLOSE)), '')
            except Exception as error:
                log('Kodi iOS lost stream: card %s' % type(error).__name__)
        return {1: 'again', 0: 'another'}.get(xbmcgui.Dialog().yesnocustom(heading, message, words(CLOSE), words(ANOTHER), words(AGAIN)), '')

    def say(text):
        xbmcgui.Dialog().notification('Kodi', words(text), xbmcgui.NOTIFICATION_INFO, 5000, False)

    def away():
        if background():
            return 'background'
        import why_not
        return 'offline' if why_not.offline() else ''

    def box(sure=False):
        if not xbmc.getCondVisibility('Window.IsActive(okdialog)'):
            return False
        if sure and xbmc.getInfoLabel('Control.GetLabel(1)') != xbmc.getLocalizedString(FAILED_BOX):
            return False
        xbmc.executebuiltin('Dialog.Close(okdialog,true)')
        return True

    import stream_spare
    watch = Watch(home, playing, lambda url: xbmc.executebuiltin('PlayMedia(%s,resume)' % url), ask, say,
                  idle=lambda: not xbmc.getCondVisibility('Player.HasMedia'),
                  log=lambda text: log('Kodi iOS ' + text), jump=lambda seconds: player.seekTime(seconds),
                  quality=lambda: quality_of(xbmc.getInfoLabel('VideoPlayer.VideoResolution')), away=away, box=box,
                  stop=lambda: __import__('p2p_leave').first(xbmc, own=True) or player.stop(), level=lambda: int(xbmc.getInfoLabel('Player.CacheLevel') or 0),
                  leave=lambda: __import__('p2p_leave').stop(xbmc, player), ahead=ahead,
                  spare=stream_spare.Spare(lambda link, stop: stream_spare.find(link, stop, home=home), log=lambda text: log('Kodi iOS ' + text),
                                           offline=lambda: __import__('why_not').offline()))

    class Monitor(xbmc.Monitor):
        pace = staticmethod(watch.pace)

        def onNotification(self, sender, method, data):
            try:
                if method == 'Player.OnAVStart':
                    watch.started()
                elif method == 'Player.OnSeek':
                    at = ((json.loads(data or '{}').get('player') or {}).get('time') or {})
                    watch.seek(at.get('hours', 0) * 3600 + at.get('minutes', 0) * 60 + at.get('seconds', 0))
                elif method == 'Player.OnStop':
                    watch.stopped(bool(json.loads(data or '{}').get('end')))
            except Exception as error:
                log('Kodi iOS lost stream: %s' % type(error).__name__)

        def tick(self):
            try:
                watch.tick()
            except Exception as error:
                log('Kodi iOS lost stream: %s' % type(error).__name__)
    return Monitor()

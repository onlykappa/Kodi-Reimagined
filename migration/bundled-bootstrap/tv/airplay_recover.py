"""A cast that sits still is restarted once, then the person is told (owner, 2026-11-23, logs 72c1c0ac / 7f62ba9c).

The log showed Apple's player waiting at 1101.4 s with the TV receiving about 0.2 MB/s. The app noticed (`buffering_without_progress`, three times) and did nothing for
2 min 40 s until the TV dropped; a second start a minute later worked in 5 s at 2-9 MB/s. So: when the TV is connected, should be playing, and its position has not moved for
STALL seconds, the stream is started again from where the TV was (one restart per cast); if that stalls too, one clear message instead of a silent spinner.

Bytes on their way to the TV are progress too (Sir, 2026-12-28, logs 734b1dea / 25e9536f / c677f00c: a 5.25 MB piece needed 17.7 s at 2.4 Mbit/s, the TV was loading the next one, and
the restart at 25 s threw both away, every time). So the limit counts from the last piece that reached the TV, and a piece under way gets the time its size needs.

Pure rules; the phone's actions are injected (airplay.restart, a notice)."""
import re
import time

STALL = 25.0     # seconds the position may stay still while the TV is waiting to play
GRACE = 30.0     # after a restart: how long it has to start moving again before it counts as stuck again
HEALTHY = 60.0   # moving this long after a restart: the restart worked, a later stall may be restarted once more
TEXT = 'The TV is not receiving the video fast enough. Move closer to the router or put the Apple TV on Ethernet, then try Play on TV again.'
PRODUCING = 40.0   # a segment (video or audio) finished this recently: the phone is still making the movie, not hung (15 -> 40: owner log a048629b, a slow stream took 8 to 26 s a segment, so the cast was started again at 25 s with segments still arriving)
PATIENCE = 90.0    # then the stall limit is this long (owner log 474232a6: a restart at 25 s threw away the segment being made and the cast took 54 s to start again)
MADE = re.compile(r'copy: video segment \d+ in \d+ ms.*result 0|audio: copy segment=\d+ .*result=0')
LONGEST = 120.0  # still this long although bytes keep reaching the TV: a new start would only send them again, so the person is told instead
SPEED = 2.0      # Mbit/s taken for a delivery before one has been measured; the four logs had 2 to 5
SLOWEST = 0.5    # Mbit/s: below this a delivery is not waited for any longer
NEXT_PIECE = 1.0   # this close to the end of a piece a new start begins with the next one, not with the whole old piece again (log 734b1dea: 250.2 s, the piece ended at 250.29)
WINDOW = re.compile(r'window_end=([\d.]+)')
FAILED = re.compile(r'player: (?:error log: .*(?:No response for media file|Media file not received)|(?:still )?stuck at .* after a source stall)')
FAILED_FOR = 15.0   # the player's own failure line this shortly before the speed dropped: a stall
LINES_LATE = 6.0    # the lines come in batches of up to about 5 s: one this long after the drop still belongs to it
PEER = re.compile(r'network: TV receiver peer=(\S+)')
ASKED = re.compile(r'request: peer=(\S+) GET \S*?/(video|audio/\d+)/seg(\d+)\.m4s')
PIECE = re.compile(r'request: trace id=(\d+) generation=\d+ rendition=(\d+) segment=(\d+) phase=begin')
SIZE = re.compile(r'request: trace id=(\d+) phase=complete .*bytes=(\d+) result=0')
SENT = re.compile(r'GET \S*?/(video|audio/\d+)/seg(\d+)\.m4s(?: bytes=\S+)? -?\d+ (\d+) B (\d+) ms')
MOVED = 0.25     # seconds of position that count as movement
PLAYED = 20.0    # the cast must have been moving this long before a dropped route counts as a drop (not a start that never worked)
RECONNECTS = 2   # tries per cast after the TV route drops by itself (owner log 68132f41: the route ended at 24:12 and the movie fell back to the phone, the TV showing nothing)
RECONNECT_GAP = 45.0   # seconds between two tries
RECONNECT_TEXT = 'The TV connection dropped. Starting the movie on the TV again where it stopped.'
RECONNECT_FAILED = 'The TV connection dropped and did not come back. The movie is playing on this iPhone; try Play on TV again.'


class Recover:
    def __init__(self, restart, tell, log=lambda text: None, now=time.monotonic, reconnecting=None, dropped=None, cast=None):
        self.restart, self.tell, self.log, self.now = restart, tell, log, now
        self.dropped = dropped   # the message for a route that dropped and would not come back (default: tell)
        self.reconnecting = reconnecting   # called with (position, try number) when a dropped route is started again
        self.cast, self.cast_id = cast, None   # what tells one press of Play on TV from the next: the count of tries belongs to a press, not to a player that closes for our own restart
        self.tv, self.speed, self.alert = None, None, False
        self.edges = []        # where the pieces of this film end, from the framework's lines
        self.address = ''      # the phone's own address: the TV reads from it, so a new one means the old stream is out of reach
        self.reset()

    def reset(self):
        self.generation = None
        self.position = None
        self.still_since = None
        self.restarted_at = None
        self.moving_since = None
        self.told = False
        self.restarts = 0
        self.made_at = None
        self.waited = False
        self.external = False
        self.failed_at = self.dropped_at = None
        self.last_rate, self.paused = 0.0, False   # paused: the person stopped it on the TV; its buffer may run empty meanwhile
        self.fed_at, self.media, self.under_way, self.sizes, self.traces = None, None, [], {}, {}
        # The native player closes and opens again during a reconnect, which looks like an idle moment: the count of tries survives it for a few minutes.
        recent = getattr(self, 'reconnected_at', None) is not None and self.now() - self.reconnected_at < 180
        if not recent:
            self.reconnects, self.reconnected_at = 0, None

    def made(self, lines):
        """The framework's log lines: a finished video or audio segment means the phone is still producing."""
        if any(MADE.search(line) for line in lines):
            self.made_at = self.now()
        for line in lines:
            if 'start: ' in line: self.alert = False
            elif FAILED.search(line):
                self.failed_at = self.now()
                if self.dropped_at is not None and self.failed_at - self.dropped_at <= LINES_LATE: self.paused = False
            elif 'player: stopped: ' in line: self.alert = True   # Apple's own alert is open on the player: closing it now would leave the empty player over Kodi
            edge = WINDOW.search(line)
            if edge: self.edges = self.edges[-39:] + [float(edge.group(1))]
            self._delivery(line)

    def _begin_at(self, position):
        after = [e for e in self.edges if 0 <= e - position < NEXT_PIECE]
        return min(after) + 0.05 if after else position

    def _delivery(self, line):
        """Which pieces the TV asked for, how big they are and when they had gone out. A running delivery writes no line until it ends."""
        now = self.now()
        found = PEER.search(line)
        if found:
            self.tv = found.group(1); return
        found = ASKED.search(line)
        if found:
            if found.group(1) == self.tv:   # the phone's own player asks for the same pieces over the loopback
                self.under_way = [d for d in self.under_way if d[1] != found.group(2, 3)][-7:] + [(now, found.group(2, 3))]
            return
        found = PIECE.search(line)
        if found:
            if len(self.traces) > 40: self.traces.clear()
            self.traces[found.group(1)] = ('video' if found.group(2) == '0' else 'audio', found.group(3)); return
        found = SIZE.search(line)
        if found:
            piece = self.traces.pop(found.group(1), None)
            if piece:
                if len(self.sizes) > 40: self.sizes.clear()
                self.sizes[piece] = (now, int(found.group(2)))
            return
        found = SENT.search(line)
        if found:
            count, took = int(found.group(3)), int(found.group(4)) / 1000.0
            mine = [d for d in self.under_way if d[1] == found.group(1, 2) and abs(now - took - d[0]) < 1.5]
            if mine:
                self.under_way = [d for d in self.under_way if d not in mine]
                if count >= 65536: self.fed_at = now
                if count >= 262144 and took > 0.5: self.speed = count * 8 / took / 1e6
            elif count >= 65536 and any(d[1] == found.group(1, 2) and abs(now - took - d[0]) < LINES_LATE for d in self.under_way):
                self.fed_at = now   # lines that came late in a batch: probably this delivery, so only wait longer; it stays under way

    def _fed(self, network, now):
        """When bytes last reached the TV: `now` while a delivery is within the time its size needs."""
        media = (network or {}).get('tv_media')
        if media is not None:   # the framework counts a piece once 64 KB of it are out
            if self.media is not None and media > self.media: self.fed_at = now
            self.media = media
        speed = max(SLOWEST, self.speed or SPEED)
        for asked, (kind, number) in list(self.under_way):
            known = self.sizes.get((kind.split('/')[0], number))
            if known and now - max(asked, known[0]) <= known[1] * 8 / 1e6 / speed * 1.5 + 5: return now
        return self.fed_at

    def producing(self):
        return self.made_at is not None and self.now() - self.made_at <= PRODUCING

    def observe(self, player, network=None, address=None):
        """One look at Apple's player (the health sample's `player` dict, and its `network` dict). Returns 'restart', 'tell' or None."""
        now = self.now()
        if not player or not player.get('generation'):
            return None
        press = self.cast() if self.cast else None
        if press and press != self.cast_id:
            if self.cast_id is not None: self.reconnected_at = None; self.reset()
            self.cast_id = press
        dropped = self.external and not player.get('external') and player.get('active') and not player.get('stop_reason') \
            and self.moving_since is not None and now - self.moving_since >= PLAYED
        self.external = bool(player.get('external'))
        if dropped:
            return self._reconnect(float(player.get('position') or 0), now)
        if not player.get('active') or not player.get('external'):
            # not connected to a TV (or not casting): nothing to watch; a fresh cast starts clean
            self.still_since = None
            if not player.get('active'):
                tries = (self.restarts, self.restarted_at, self.told)
                self.reset()
                if self.cast: self.restarts, self.restarted_at, self.told = tries   # our own restart closes the player for a moment (log 734b1dea: started again twice)
            return None
        if self.alert:
            return None
        # A restart starts a new generation: the same cast, so the counters stay; a different cast starts clean once it has been idle.
        if player.get('generation') != self.generation: self.last_rate, self.paused, self.dropped_at = 0.0, False, None
        self.generation = player.get('generation')
        position = float(player.get('position') or 0)
        rate = float(player.get('rate') or 0)
        # A stall takes the speed to 0 with an empty buffer and the player's failure line just before it (log 849aefcd, 20:17:23 and :28). Without that line, or with film still
        # in the buffer, a person paused it, also while it was loading. A player that is loading again (item_status 0) says nothing about a person.
        if rate > 0: self.paused, self.dropped_at = False, None
        elif self.last_rate > 0 and player.get('item_status') != 0:
            empty = bool(player.get('buffer_empty'))
            self.paused = not (empty and self.failed_at is not None and now - self.failed_at <= FAILED_FOR)
            self.dropped_at = now if empty else None
        self.last_rate = rate
        first = self.position is None
        if first and address: self.address = address   # this cast began here; the address of an earlier one says nothing
        if not first and position < 1 < self.position and player.get('item_status') == 0:
            position = self.position   # Apple's player is loading again: 0.0 s is not where the TV was (log 849aefcd)
        if first or abs(position - self.position) > MOVED:
            self.position = position
            self.still_since = now
            self.fed_at = None
            # The first look at a cast is not movement. Owner log 2026-12-19 (build 1366): a cast whose TV never got past 0.0 s counted as "playing" from its first sample, so when
            # the route ended 20 s later it was treated as a healthy cast that dropped ("the TV route ended at 0.0 s while playing") and started again on the same failing stream.
            if not first:
                self.moving_since = self.moving_since or now
            self.waited = False
            if self.restarts and self.moving_since is not None and now - self.moving_since >= HEALTHY:
                self.restarts, self.told, self.restarted_at = 0, False, None   # it works: the next stall may be restarted again
                self.reconnects, self.reconnected_at = 0, None
            return None
        self.moving_since = None
        waiting = player.get('time_control') == 2 or player.get('buffer_empty')
        if self.paused or not waiting or ((player.get('rate') or 0) <= 0 and not player.get('buffer_empty')):   # paused on the TV, or playing: not a stall; rate 0 with nothing left to play is one (log 849aefcd)
            self.still_since = now
            return None
        if self.still_since is None:
            self.still_since = now
        if self._moved_house(address) and self.restart(self._begin_at(position)):
            self.still_since = now
            self.log('airplay recover: the phone has a new network address; starting the stream again at %.1f s' % position)
            return 'restart'
        limit = GRACE if self.restarts else STALL   # after a restart the stream gets GRACE seconds to start moving
        if self.producing():
            limit = max(limit, PATIENCE)   # segments are still being made: a restart would only start the same slow work again
            if now - self.still_since >= STALL and not self.waited:
                self.waited = True
                self.log('airplay recover: the TV has not moved for %d s at %.1f s but segments are still being made; waiting up to %d s before starting again' % (now - self.still_since, position, PATIENCE))
        stuck = now - self.still_since
        fed = self._fed(network, now)
        if stuck >= LONGEST and fed is not None and now - fed < limit:
            return self._tell(position, stuck)
        if stuck < limit:
            return None
        if fed is not None and now - fed < limit:
            if not self.waited:
                self.waited = True
                self.log('airplay recover: the TV has not moved for %d s at %.1f s but bytes are reaching it; waiting up to %d s' % (stuck, position, LONGEST))
            return None
        if self.restarts == 0:
            self.restarts += 1
            self.restarted_at = now
            self.still_since = now
            self.moving_since = None
            self.log('airplay recover: the TV has not moved for %d s at %.1f s; starting the stream again' % (stuck, position))
            return 'restart' if self.restart(self._begin_at(position)) else self._tell(position, stuck, restart_failed=True)
        return self._tell(position, stuck)

    def _moved_house(self, address):
        """True once when the phone's address changed while the TV stands still (another Wi-Fi, or mobile data and back). No address (no Wi-Fi yet) is waited for."""
        if not address or address.startswith('127.'):
            return False
        old, self.address = self.address, address
        return bool(old) and old != address

    def _reconnect(self, position, now):
        """The TV route ended while the cast was healthy: start the same stream on the TV again where it stopped, twice at most. 'stop_reason' (the person closed it) never gets here.
        Turning AirPlay off in Control Center looks the same as a drop, so the person is told at once and can stay on the phone."""
        if self.reconnects >= RECONNECTS or (self.reconnected_at is not None and now - self.reconnected_at < RECONNECT_GAP):
            if self.reconnects >= RECONNECTS and not self.told:
                self.told = True
                self.log('airplay recover: the TV route dropped again at %.1f s; not starting it a third time' % position)
                (self.dropped or self.tell)(position)
                return 'tell'
            return None
        self.reconnects += 1
        self.reconnected_at = now
        self.moving_since = None
        self.log('airplay recover: the TV route ended at %.1f s while playing; starting the stream on the TV again (try %d of %d)' % (position, self.reconnects, RECONNECTS))
        if self.reconnecting:
            try:
                self.reconnecting(position, self.reconnects)
            except Exception:
                pass
        return 'reconnect' if self.restart(self._begin_at(position)) else self._tell(position, 0, restart_failed=True)

    def _tell(self, position, stuck, restart_failed=False):
        if self.told:
            return None
        self.told = True
        self.log('airplay recover: still not moving at %.1f s after %d s%s; the person is told' % (position, stuck, ' (the stream could not be restarted)' if restart_failed else ''))
        self.tell(position)
        return 'tell'


class SlowSource:
    """A5: the speed is judged while it plays too. True once per send: for 30 s the film came slower than it plays and hardly anything is left ahead of the TV."""
    LEFT, HOLD = 10.0, 30.0
    def __init__(self, now=time.monotonic): self.now, self.since, self.generation, self.told = now, None, None, False
    def observe(self, player, source):
        if player.get('generation') != self.generation: self.generation, self.since = player.get('generation'), None
        if not player.get('active'): self.told, self.since = False, None; return False
        rate, pace, ahead = (float(source.get(k) or 0) for k in ('film_rate', 'lead_pace', 'lead_ahead'))
        if not (rate and pace) or pace >= rate or ahead >= rate * self.LEFT or not player.get('external'): self.since = None; return False
        self.since = self.now() if self.since is None else self.since
        if self.told or self.now() - self.since < self.HOLD: return False
        self.told = True; return True

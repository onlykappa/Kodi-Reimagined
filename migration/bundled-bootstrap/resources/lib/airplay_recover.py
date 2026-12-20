"""A cast that sits still is restarted once, then the person is told (owner, 2026-11-23, logs 72c1c0ac / 7f62ba9c).

The log showed Apple's player waiting at 1101.4 s with the TV receiving about 0.2 MB/s. The app noticed (`buffering_without_progress`, three times) and did nothing for
2 min 40 s until the TV dropped; a second start a minute later worked in 5 s at 2-9 MB/s. So: when the TV is connected, should be playing, and its position has not moved for
STALL seconds, the stream is started again from where the TV was (one restart per cast); if that stalls too, one clear message instead of a silent spinner.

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
MOVED = 0.25     # seconds of position that count as movement
PLAYED = 20.0    # the cast must have been moving this long before a dropped route counts as a drop (not a start that never worked)
RECONNECTS = 2   # tries per cast after the TV route drops by itself (owner log 68132f41: the route ended at 24:12 and the movie fell back to the phone, the TV showing nothing)
RECONNECT_GAP = 45.0   # seconds between two tries
RECONNECT_TEXT = 'The TV connection dropped. Starting the movie on the TV again where it stopped.'
RECONNECT_FAILED = 'The TV connection dropped and did not come back. The movie is playing on this iPhone; try Play on TV again.'


class Recover:
    def __init__(self, restart, tell, log=lambda text: None, now=time.monotonic, reconnecting=None, dropped=None):
        self.restart, self.tell, self.log, self.now = restart, tell, log, now
        self.dropped = dropped   # the message for a route that dropped and would not come back (default: tell)
        self.reconnecting = reconnecting   # called with (position, try number) when a dropped route is started again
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
        # The native player closes and opens again during a reconnect, which looks like an idle moment: the count of tries survives it for a few minutes.
        recent = getattr(self, 'reconnected_at', None) is not None and self.now() - self.reconnected_at < 180
        if not recent:
            self.reconnects, self.reconnected_at = 0, None

    def made(self, lines):
        """The framework's log lines: a finished video or audio segment means the phone is still producing."""
        if any(MADE.search(line) for line in lines):
            self.made_at = self.now()

    def producing(self):
        return self.made_at is not None and self.now() - self.made_at <= PRODUCING

    def observe(self, player):
        """One look at Apple's player (the health sample's `player` dict). Returns 'restart', 'tell' or None."""
        now = self.now()
        if not player or not player.get('generation'):
            return None
        dropped = self.external and not player.get('external') and player.get('active') and not player.get('stop_reason') \
            and self.moving_since is not None and now - self.moving_since >= PLAYED
        self.external = bool(player.get('external'))
        if dropped:
            return self._reconnect(float(player.get('position') or 0), now)
        if not player.get('active') or not player.get('external'):
            # not connected to a TV (or not casting): nothing to watch; a fresh cast starts clean
            self.still_since = None
            if not player.get('active'):
                self.reset()
            return None
        # A restart starts a new generation: the same cast, so the counters stay; a different cast starts clean once it has been idle.
        self.generation = player.get('generation')
        position = float(player.get('position') or 0)
        first = self.position is None
        if first or abs(position - self.position) > MOVED:
            self.position = position
            self.still_since = now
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
        if not waiting or (player.get('rate') or 0) <= 0:   # paused on the TV, or playing: not a stall
            self.still_since = now
            return None
        if self.still_since is None:
            self.still_since = now
        limit = GRACE if self.restarts else STALL   # after a restart the stream gets GRACE seconds to start moving
        if self.producing():
            limit = max(limit, PATIENCE)   # segments are still being made: a restart would only start the same slow work again
            if now - self.still_since >= STALL and not self.waited:
                self.waited = True
                self.log('airplay recover: the TV has not moved for %d s at %.1f s but segments are still being made; waiting up to %d s before starting again' % (now - self.still_since, position, PATIENCE))
        stuck = now - self.still_since
        if stuck < limit:
            return None
        if self.restarts == 0:
            self.restarts += 1
            self.restarted_at = now
            self.still_since = now
            self.moving_since = None
            self.log('airplay recover: the TV has not moved for %d s at %.1f s; starting the stream again' % (stuck, position))
            return 'restart' if self.restart(position) else self._tell(position, stuck, restart_failed=True)
        return self._tell(position, stuck)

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
        return 'reconnect' if self.restart(position) else self._tell(position, 0, restart_failed=True)

    def _tell(self, position, stuck, restart_failed=False):
        if self.told:
            return None
        self.told = True
        self.log('airplay recover: still not moving at %.1f s after %d s%s; the person is told' % (position, stuck, ' (the stream could not be restarted)' if restart_failed else ''))
        self.tell(position)
        return 'tell'

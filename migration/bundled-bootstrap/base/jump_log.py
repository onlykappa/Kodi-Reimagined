"""One log line per jump in a playing video: how long the file is, where the jump went, whether a button or the bar asked for it, and when the picture moved on.
Never a title or an address."""
import time

GIVE_UP = 20.0


def asked_by(focused):
    """`focused(id)` -> is that control of the player page chosen."""
    return 'bar' if focused(7131) or focused(7133) else 'button' if focused(7111) or focused(7113) else 'other'


def follow(target, total, by, position, log, wait, clock=time.monotonic):
    """After a jump to `target`: until the clock runs on from there -> 'moved on', or 'did not move on'. wait(seconds) is True when Kodi closes."""
    began, first = clock(), None
    said = 'Kodi iOS jump: to %d s of %s by %s: ' % (target, '%d s' % total if total > 0 else 'an unknown length', by)
    while clock() - began < GIVE_UP:
        try:
            now = position()
        except Exception:      # noqa: BLE001 - the video ended
            log(said + 'the video closed after %.1f s' % (clock() - began))
            return 'closed'
        if abs(now - target) <= 30:      # Kodi lands on the picture before the place
            if first is None:
                first = now
            elif now > first:
                log(said + 'moved on after %.1f s, at %d s' % (clock() - began, now))
                return 'moved on'
        if wait(0.1):
            return 'closed'
    log(said + 'did not move on in %d s' % GIVE_UP)
    return 'did not move on'


def run(xbmc, monitor, log):
    """The service's loop: Kodi tells of a jump on this player object; a newer jump takes the place of one still followed."""
    jumps = []

    class Player(xbmc.Player):
        def onPlayBackSeek(self, target, offset):
            jumps.append((target / 1000.0, asked_by(lambda ident: xbmc.getCondVisibility('Control.HasFocus(%d)' % ident))))

    player = Player()
    while not monitor.waitForAbort(0.2):
        if not jumps:
            continue
        target, by = jumps[-1]
        del jumps[:]
        try:
            follow(target, player.getTotalTime(), by, player.getTime, log, lambda seconds: bool(jumps) or monitor.waitForAbort(seconds))
        except Exception as error:      # noqa: BLE001
            log('Kodi iOS jump: not followed (%s)' % type(error).__name__)

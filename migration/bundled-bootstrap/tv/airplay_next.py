"""An episode that ended on the TV starts the next one there (A10; Sir's AirPlay list, 2026-12-28). During a send Kodi's own player is only paused, so its end never comes and auto-play
(binge.py) never heard that the episode was over. Here the end on the TV is handed to it, and the next episode goes to the same TV once its picture is there.

Auto-play's own switch and its "Still watching?" question count as always. Pure logic: Kodi and the framework are passed in."""
import json
import time

NEXT = 'KodiIOS.AirPlayNext'   # Home property: the next episode asked for after an end on the TV (when, the show, the one that ended, the one to come); its first picture sends it on
WAIT = 180.0                   # a search for the next episode may take this long
BINGER = [None]                # the service's binge.Binge


def ended(player):
    """True for a sample of Apple's player that ran to the end of the film (not one that was closed, failed or stopped half way)."""
    try:
        total, at = float(player.get('duration') or 0), float(player.get('position') or 0)
    except (TypeError, ValueError):
        return False
    return player.get('stop_reason') == 1 and total > 60 and total - at <= max(10.0, min(30.0, total * .01))


class Watch:
    """seen(sample) once per look; calls finished() once for each send that ran to its end."""
    def __init__(self, finished):
        self.finished, self.done = finished, None

    def seen(self, player):
        generation = player.get('generation')
        if generation and generation != self.done and ended(player):
            self.done = generation
            self.finished()


def _show(item):
    return ''.join(c for c in str((item or {}).get('showtitle') or '').casefold() if c.isalnum())


def _place(item):
    try:
        return [int(item['season']), int(item['episode'])]
    except (KeyError, TypeError, ValueError):
        return None


def _mark(window):
    try:
        mark = json.loads(window.getProperty(NEXT) or '{}')
    except ValueError:
        mark = {}
    return mark if isinstance(mark, dict) else {}


def expect(window, target):
    """next_episode.play_after says which one it starts ({'season', 'episode'}, {} when it cannot tell), or None when it starts nothing: then the mark goes."""
    mark = _mark(window)
    if mark:
        window.setProperty(NEXT, '' if target is None else json.dumps(dict(mark, next=_place(target))))


def finished(window, player, close, wait, binger=None, now=time.time):
    """The episode ended on the TV: Apple's player goes, Kodi's paused one too, and auto-play is told. -> True when the next one was asked for."""
    binger = binger or BINGER[0]
    item = getattr(binger, 'item', None)
    if item is None:
        return False
    close()
    if player.isPlayingVideo():
        import xbmc
        __import__('p2p_leave').stop(xbmc, player, window)      # Player.stop() keeps Python locked while Kodi waits for a silent host
        for _ in range(20):
            if not player.isPlayingVideo() or wait(.25):
                break
        wait(.5)   # Kodi's own "stopped" is heard first; it carries no end and would forget the episode
    binger.item = item
    window.setProperty(NEXT, json.dumps({'at': now(), 'show': _show(item), 'after': _place(item)}))
    if binger.stopped({'end': True}):
        return True
    window.setProperty(NEXT, '')
    return False


def wanted(window, item, now=time.time):
    """The video that just started (binge.Binge.item) is the episode the TV waits for (asked once: any other video ends the wait)."""
    mark, place = _mark(window), _place(item)
    window.setProperty(NEXT, '')
    if not mark or not place or not 0 <= now() - float(mark.get('at') or 0) < WAIT or not mark.get('show') or _show(item) != mark['show']:
        return False
    return place == mark['next'] if mark.get('next') else bool(mark.get('after')) and place > mark['after']

"""Keep the app's own background work off the phone's CPU while the person is opening pages (owner, 2026-12-03: "startup work should be done upon opening, no?").

Logs b36e1e9e (iPhone 16) and 983388ce (iPhone 7): a game opened 10 s after launch took 29-36 s to find its sources because the library scan, the Drive list
refresh, One Pace, the episode check, the AllDebrid-to-Drive pass and the bell all started in the same seconds. Each of those now starts through `after`: it
waits until set-up and the first-run checklist are over, then until the screen has been quiet for `delay` seconds, and for as long as a Sports page was
opened in the last `HOLD` seconds. After `LIMIT` seconds it starts anyway, so nothing is skipped for good. Pure apart from the callables it is given.
"""
HOLD = 90      # seconds after a Sports page opens during which deferred work keeps waiting
LIMIT = 600    # the longest a start is put off


def settled(wait, ready, sports_age, delay, limit=LIMIT, step=1.0, hold=HOLD):
    """Block until the app is quiet; False if the app is ending. wait(seconds) -> True when it is ending (Monitor.waitForAbort)."""
    quiet = waited = 0.0
    while waited < limit:
        if wait(step):
            return False
        waited += step
        age = sports_age()
        if ready() and (age is None or age >= hold):
            quiet += step
            if quiet >= delay:
                return True
        else:
            quiet = 0.0
    return True


def after(wait, ready, sports_age, delay, target, limit=LIMIT, step=1.0):
    """target, started only once `settled`."""
    def run(*args, **kwargs):
        if settled(wait, ready, sports_age, delay, limit, step):
            return target(*args, **kwargs)
    return run


SPORTS_WINDOWS = ('IOSSports.xml', 'IOSSportsLive.xml', 'IOSSportsGame.xml', 'IOSSportsGameFacts.xml', 'IOSSportsLeagues.xml', 'IOSSportsEdit.xml',
                  'IOSSportsOpening.xml', 'IOSSportsUpcoming.xml', 'IOSSportsUpcomingLong.xml', 'IOSSportsRemind.xml')
FOCUS_CONDITION = ' | '.join('Window.IsActive(%s)' % name for name in SPORTS_WINDOWS)
PAUSE_LIMIT = 300   # one wait is held for at most this long, so a long stay on a Sports page cannot stop the work for good


class Calm:
    """A stand-in for xbmc.Monitor for the app's own background loops: every wait they make is held while `focus()` is true (a Sports page is open: the search for
    sources needs the phone's CPU, owner 2026-12-03, "pause work when someone is pressing the sports page"). Work already running is not interrupted; the next step
    waits. Everything else is the real monitor's."""

    def __init__(self, monitor, focus, limit=PAUSE_LIMIT, step=0.5):
        self._monitor, self._focus, self._limit, self._step = monitor, focus, limit, step

    def waitForAbort(self, timeout=0):
        if self._monitor.waitForAbort(timeout):
            return True
        held = 0.0
        while held < self._limit and self._focus():
            if self._monitor.waitForAbort(self._step):
                return True
            held += self._step
        return False

    def __getattr__(self, name):
        return getattr(self._monitor, name)


def build(xbmc, monitor, window, ready, now):
    """(sports_focus, calm, defer) for one thread owner: `ready()` is what must be true before deferred work starts; `now()` is the clock the Sports page's
    open time (Window(home) property KodiIOS.SportsSeen, set by default.py) is read against."""
    def focus():
        try:
            return bool(xbmc.getCondVisibility(FOCUS_CONDITION))
        except Exception:
            return False

    def age():
        seen = window.getProperty('KodiIOS.SportsSeen')
        try:
            return now() - float(seen) if seen else None
        except ValueError:
            return None
    return focus, Calm(monitor, focus), lambda delay, target: after(monitor.waitForAbort, ready, age, delay, target)


SPORTS_GRACE = 8   # seconds after a Sports page is asked for during which it counts as open (its window is not active until its skin has loaded)


def sports_now(focus, window, now, grace=SPORTS_GRACE):
    """True while a Sports page is on screen or was opened a moment ago: the CPU is the page's (slowdown.play_reason 'sports')."""
    try:
        if focus():
            return True
        seen = window.getProperty('KodiIOS.SportsSeen')
        return bool(seen) and 0 <= now() - float(seen) < grace
    except Exception:
        return False

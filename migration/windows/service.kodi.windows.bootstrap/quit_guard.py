"""Windows-only: lets every service thread end when Kodi quits (1.2 beta 1: after "Application stopped" kodi.exe stayed for minutes while
service.py logged "waiting on thread ...").

At stop Kodi raises SystemExit in each of the service's Python threads and waits for every one of them, daemon or not. A thread blocked in a wait with
no time limit (queue.get(), Event.wait(), Lock.acquire()) never runs Python again, so it never sees the SystemExit, and Kodi waits on it. Threads that
wait for work therefore wait in short steps and look at Kodi's abort between them: next_job() below.
"""
import queue

STEP = 0.5          # how often a waiting thread looks at the abort; Kodi then exits within about this long

_monitor = []


def stopping():
    """True once Kodi is closing (xbmc.Monitor().abortRequested()); False outside Kodi (host tests)."""
    try:
        if not _monitor:
            import xbmc
            _monitor.append(xbmc.Monitor())
        return bool(_monitor[0].abortRequested())
    except Exception:
        return False


def next_job(jobs, quitting=stopping, step=STEP):
    """The next item of the queue, or None once quitting() is true. Never waits more than `step` without looking."""
    while not quitting():
        try:
            return jobs.get(timeout=step)
        except queue.Empty:
            continue
    return None


def pause(seconds, quitting=stopping, step=STEP):
    """Sleeps for `seconds` in steps; True (stop now) if Kodi began closing meanwhile."""
    import time
    end = time.monotonic() + seconds
    while True:
        if quitting():
            return True
        left = end - time.monotonic()
        if left <= 0:
            return False
        time.sleep(min(step, left))

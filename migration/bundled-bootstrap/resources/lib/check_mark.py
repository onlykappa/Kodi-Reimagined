"""One check of the providers at a time, whoever started it.

A check runs on when its window is left, so it leaves a mark on Kodi's home window: the time, renewed every few seconds while its thread lives. A window opened
meanwhile says a check is running and can stop it, and Kodi's own quiet checks wait. A mark nobody renews (the script was ended under it) counts for nothing
after STALE seconds, so it can never hold the pages for good."""
import threading
import time

BUSY, HALT = 'Reimagined.providers.busy', 'Reimagined.providers.stop'
BEAT, STALE = 3.0, 30.0


def running(home, now=None):
    try:
        at = float(home.getProperty(BUSY) or 0)
    except Exception:      # noqa: BLE001 - no home window, or words in the mark: nothing is running
        return False
    return 0 <= (time.time() if now is None else now) - at < STALE


def halt(home):
    """Stop the check that is running."""
    if home:
        home.setProperty(HALT, '1')


def halted(home):
    return bool(home) and home.getProperty(HALT) == '1'


def hold(home, thread, beat=None):
    """Start `thread`, the check, and keep the mark fresh for as long as it lives."""
    if not home:
        thread.start()
        return None
    home.setProperty(HALT, '')
    home.setProperty(BUSY, str(time.time()))
    thread.start()

    def renew():
        while thread.is_alive():
            home.setProperty(BUSY, str(time.time()))
            thread.join(BEAT if beat is None else beat)
        home.setProperty(BUSY, '')
        home.setProperty(HALT, '')

    keeper = threading.Thread(target=renew, daemon=True)
    keeper.start()
    return keeper

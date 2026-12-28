"""Windows only: the Sports pages' ESPN answer is fetched and saved soon after Kodi starts, and kept fresh while nobody is on Sports (owner 2026-12-18, fresh build:
"clicking sports took awhile"; log: the hub's first frame waited 4.1 s, then pages waited 20.2 s and 19.8 s for ESPN "no saved answer", the hub came up after 28.7 s).

The phone's service does this from its first second (bundled-bootstrap service.py sports_data_loop: provider.refresh(block=True), then every 10 to 300 s). The PC runs its own
service, which never started that loop; its sports prefetch (sports_prefetch.py) only searches games' sources while a Sports page is open. So on a new profile nothing was
saved until the person opened Sports and waited for ESPN. Pages already draw a saved answer at once (sports_espn.EspnProvider.refresh: an answer under SHOW_SAVED is drawn as
current, an older one as "Updating" while the new one loads), so saving one is all that is missing.

This asks ESPN FIRST seconds after start (after Home's own start-up work), with a TIMEOUT per try and up to TRIES tries RETRY seconds apart, then again every EVERY seconds
(under SHOW_SAVED, so a page opened later still finds a current answer). It never asks while a video plays or while a Sports page is open (the page asks itself), and never
starts a second fetch while one is still running.

After each saved answer the league logos and the crests of its live and upcoming games are fetched into the files the pages read (the phone's sports_crest_warm,
which the PC service never ran either: owner 2026-12-18 "the images took a min to appear"). Anything already on disk is skipped. Compatible with Kodi's embedded Python 3.8."""
import os
import sys
import threading
import time

FIRST = 20          # seconds after start: after Home's start-up work, well inside the first minute
TIMEOUT = 30.0      # seconds one fetch may take before it counts as failed (it may still finish and save in the background)
RETRY = 15          # seconds between tries when ESPN did not answer
TRIES = 3
EVERY = 540         # seconds between later fetches: under sports_espn.SHOW_SAVED (600), so a saved answer is always drawn as current
PICTURES_CAP = 120.0   # seconds the logos and crests may take after a saved answer (the phone's background run uses the same)
BUSY_WAIT = 30      # seconds to look again when a video plays or a Sports page is open


def fetch_once(refresh, timeout=TIMEOUT, running=None, clock=time.monotonic):
    """refresh() on its own daemon thread, waiting at most `timeout`. Returns ('saved' | 'timeout' | 'error <Name>' | 'running', seconds). `running` is a one-item
    list holding the thread of a fetch that has not finished: no second one starts beside it."""
    running = running if running is not None else [None]
    if running[0] is not None and running[0].is_alive():
        return 'running', 0.0
    outcome = {}

    def work():
        try:
            refresh()
            outcome['result'] = 'saved'
        except Exception as error:
            outcome['result'] = 'error ' + type(error).__name__
    began = clock()
    thread = threading.Thread(target=work, name='kodi-windows-sports-answer-fetch', daemon=True)
    running[0] = thread
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return 'timeout', clock() - began
    running[0] = None
    return outcome.get('result', 'error Unknown'), clock() - began


def keep(refresh, busy, wait, log, live=lambda: 0, first=FIRST, tries=TRIES, retry=RETRY, every=EVERY, timeout=TIMEOUT, after=None):
    """The loop. `wait(seconds)` returns True when Kodi is closing; `busy()` is True while a video plays or a Sports page is open."""
    if wait(first):
        return
    running, said = [None], False
    while True:
        if busy():
            if wait(BUSY_WAIT):
                return
            continue
        for attempt in range(1, tries + 1):
            result, seconds = fetch_once(refresh, timeout, running)
            if result == 'saved':
                if not said:
                    said = True
                    log('Kodi Windows sports: ESPN answer saved in %.1f s, %d live (try %d)' % (seconds, live(), attempt))
                if after is not None:   # the pictures of what was just saved (skips what is on disk); never stops the loop
                    try:
                        after()
                    except Exception as error:
                        log('Kodi Windows sports: pictures not fetched (%s)' % type(error).__name__)
                break
            log('Kodi Windows sports: ESPN answer not saved (%s after %.1f s, try %d of %d)' % (result, seconds, attempt, tries))
            if result == 'running' or attempt == tries or wait(retry):
                break
        if wait(every):
            return


def run(xbmc, xbmcgui, monitor, root, log):
    try:
        shared = os.path.join(str(root), 'addons', 'service.kodi.ios.bootstrap', 'resources', 'lib')
        if shared not in sys.path:
            sys.path.insert(0, shared)
        import sports_presence
        import stream_wait
        import sports_provider
        home = xbmcgui.Window(10000)
        provider = sports_provider.real()

        def refresh():
            provider.refresh(block=True)

        def live():
            try:
                return len(provider.live_games())
            except Exception:
                return 0

        def busy():
            return bool(xbmc.Player().isPlayingVideo() or sports_presence.is_open(home) or stream_wait.waiting(xbmc, home) or
                        xbmc.getCondVisibility('Skin.HasSetting(Portrait.TabOff.sports)'))      # nothing is loaded for a tab that is switched off
        def pictures():
            import sports_crest_warm
            import xbmcvfs
            games = list(provider.live_games()) + list(provider.upcoming_games())
            sports_crest_warm.warm(xbmcvfs.translatePath('special://profile/'), games, cap=PICTURES_CAP, log=lambda text: log('Kodi Windows ' + text))
        keep(refresh, busy, monitor.waitForAbort, log, live=live, after=pictures)
    except Exception as error:
        log('Kodi Windows sports: early ESPN answer not started (%s)' % type(error).__name__)

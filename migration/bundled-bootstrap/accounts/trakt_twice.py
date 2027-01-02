"""Trakt's full sync twice a day (Sir, 2026-12-26: "2x a day instead of every second"). script.trakt itself has no clock: it syncs when it is asked, or after a library update when that switch is on.

Shared by the PC and the phones. Asked here every 12 hours while Trakt is the service in use, silently, never while a video plays or the library is being read. Marking what is watched is script.trakt's own work while it
plays and does not wait for this. Sync now on the Trakt page counts: the 12 hours start again (trakt_settings.last_sync). While Simkl is in use nothing is asked: script.trakt's pause leaves
its collection and ratings switches on, so a sync then would still write to Trakt. Compatible with Kodi's embedded Python 3.8."""
import time

EVERY = 12 * 3600
FIRST = 180          # seconds after the start: not with the start-up work
LOOK = 300
ACTION = 'RunScript(script.trakt,action=sync,silent=true)'


def due(last, now):
    """12 hours since the last one, never synced, or the clock was put back."""
    return not last or now - last >= EVERY or last > now + 60


def step(profile, signed, use, busy, run, settings, now):
    """One look. True when a sync was asked."""
    if not signed() or not due(settings.last_sync(profile), now) or busy() or use() != 'trakt':
        return False
    run(ACTION)
    settings.mark_synced(profile, now)
    return True


def run(xbmc, monitor, profile, log):
    import trakt_page_ui
    import trakt_settings
    wait = FIRST
    while not monitor.waitForAbort(wait):
        wait = LOOK
        if not xbmc.getCondVisibility('System.AddonIsEnabled(script.trakt)'):
            continue
        if step(profile, trakt_page_ui.trakt_signed, lambda: trakt_page_ui.use_of(profile),
                lambda: xbmc.getCondVisibility('Player.HasVideo | Library.IsScanningVideo'), xbmc.executebuiltin, trakt_settings, time.time()):
            log('Trakt: the twice-a-day sync was asked')

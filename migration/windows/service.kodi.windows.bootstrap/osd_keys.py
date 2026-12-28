"""The video controls with the arrow keys or a remote (board v1.2/player-01-arrow-keys, approved 2026-12-27): what the skin cannot do by itself.

skip()  Left or Right while only the film shows: the film skips at once and the controls open with the ring on the progress bar (a key has one action, so the keymap runs this).
cards() Continue Watching was opened with the keys: the ring goes on its first card once the row is there.
hold()  The controls stay while the film is paused, whatever paused it (Space, a headset's key, a remote): the hide time that was already running is stopped, and starts again on Play.
"""

BAR, CONTINUE, CARDS = 7133, 7142, 7201
PANEL = 'Skin.HasSetting(ios_osd_continue)'
SHEET = 'Window(Home).Property(kr.osd.sheet)'        # set by a menu or card over the controls (migration/windows/ui/player.holds)


def skip(xbmc, way):
    if not xbmc.getCondVisibility('Window.IsActive(fullscreenvideo)'):
        return
    xbmc.executebuiltin('Action(%s)' % ('StepForward' if way == 'forward' else 'StepBack'))       # Kodi's own skip: the Skip steps, quick presses go further
    xbmc.executebuiltin('ActivateWindow(videoosd)')
    for _ in range(40):
        if xbmc.getCondVisibility('Control.IsVisible(%d)' % BAR):
            xbmc.executebuiltin('SetFocus(%d)' % BAR)
            return
        xbmc.sleep(25)


def cards(xbmc):
    for _ in range(60):                # the row is only fetched once the panel is asked for
        xbmc.sleep(100)
        if not xbmc.getCondVisibility(PANEL) or not xbmc.getCondVisibility('Window.IsActive(videoosd)'):
            return
        if xbmc.getCondVisibility('Control.IsVisible(%d) + !Container(%d).IsUpdating + Integer.IsGreater(Container(%d).NumItems,0)' % (CARDS, CARDS, CARDS)):
            if xbmc.getCondVisibility('Control.HasFocus(%d)' % CONTINUE):       # not if the person has moved on
                xbmc.executebuiltin('SetFocus(%d)' % CARDS)
            return


def step(xbmc, was_paused):
    """One look: whether the film is paused now, after stopping or starting the controls' hide time as that changed."""
    paused = bool(xbmc.getCondVisibility('Player.Paused'))
    if paused == was_paused or not xbmc.getCondVisibility('Window.IsActive(videoosd)'):
        return paused
    if paused:
        xbmc.executebuiltin('CancelAlarm(osd_timeout,true)')
    elif not xbmc.getCondVisibility('%s | !String.IsEmpty(%s)' % (PANEL, SHEET)):
        try:
            seconds = int(xbmc.getInfoLabel('Skin.String(OSD_Timeout)'))
        except ValueError:
            seconds = 0                # empty: the controls never hide by themselves
        if seconds > 0:
            xbmc.executebuiltin('CancelAlarm(osd_timeout,true)')
            xbmc.executebuiltin('AlarmClock(osd_timeout,Dialog.Close(videoosd),00:%02d,silent)' % seconds)
    return paused


def hold(xbmc, monitor):
    paused = False
    while not monitor.waitForAbort(0.25 if xbmc.getCondVisibility('Player.HasVideo') else 1):
        paused = step(xbmc, paused)

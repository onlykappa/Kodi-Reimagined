"""Page loops sleep here instead of in monitor.waitForAbort(n) (performance 1E.6).

Kodi keeps a script open until every Python thread of it has ended ("CPythonInvoker ... waiting on thread"), daemon
threads included. A refresh loop asleep in waitForAbort(2) ignored its page closing, so closing Settings, Play on TV or
Notifications waited for the sleep to end. idle() wakes the moment the page sets its stop event."""
import re
import time

WAITS='KodiIOS.Waits.'     # + the page's name: 'asked' by until_done, then 'open' and '' by default.py

def idle(stop,monitor,seconds,slice=0.5):
    """True when the loop should end (page closed or Kodi quitting); False after `seconds` of waiting."""
    end=time.monotonic()+seconds
    while True:
        if stop.is_set() or monitor.abortRequested():return True
        left=end-time.monotonic()
        if left<=0:return False
        stop.wait(min(slice,left))

def until_done(xbmc,action,window='',stop=None,patience=150,longest=12000):
    """Runs `action` and comes back when what it opened has really ended; True then, False when nothing came, `stop` was set or Kodi quits.

    executebuiltin(action,True) is not enough: for RunScript Kodi waits only until the script was STARTED (AddonBuiltins.cpp, ExecuteAsync). The sheet that asked was drawn
    again at once, stood under the sign-in page and still said "Not signed in" when that closed (Sir's phone, 2027-01-01).
    A page of ours tells by itself that it runs and that it has ended (default.py). Another add-on's script does not: `window` is the file of the window it opens, and its end
    is when that one has gone. After `patience` without a start the wait is over; `longest` is only for a page that died without a word (that nothing is on the
    screen says nothing: a phone's own keyboard is no window of Kodi's).
    The numbers are tenths of a second in which this script ran, not the clock: with the browser in front for minutes a phone lets nothing run, and that is no silence."""
    import xbmcgui
    home,monitor=xbmcgui.Window(10000),xbmc.Monitor()
    ours=re.match(r'RunScript\(service\.kodi\.ios\.bootstrap,(\w+)',action)
    mark=WAITS+ours.group(1) if ours else ''
    if mark:home.setProperty(mark,'asked')
    xbmc.executebuiltin(action,True)
    seen,left=False,patience
    while left>0 and not (stop and stop.is_set()):
        word=home.getProperty(mark) if mark else ''
        if mark and not word:return True
        there=word=='open' if mark else xbmc.getCondVisibility('Window.IsActive(%s)'%window)
        if there and not seen:seen,left=True,longest
        elif seen and not there:return True
        if monitor.waitForAbort(.1):break
        left-=1
    if mark:home.clearProperty(mark)
    return False

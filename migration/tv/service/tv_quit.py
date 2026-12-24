# SPDX-License-Identifier: GPL-2.0-or-later
"""Quit has to end the program on Android.

Kodi waits for every script when it closes, and one background request that hangs holds it: its window is gone, the program stays (TV rig run 51655542894, Android TV 9
and 14; Android 14 even freezes it half way). Opened again, Android would hand the new window to that half-closed program. So a few seconds after Quit, when Kodi has
saved its settings, the program is ended here. Only on Kodi's own message that it is quitting: an update of this add-on stops the service too, and must not end Kodi."""
import os
import threading
import time

SECONDS = 4.5       # Kodi itself stops waiting for a script after 5, Android 14 freezes a closed app after about 10


def end(log, seconds=SECONDS, sleep=time.sleep, leave=os._exit):
    try:
        sleep(seconds)
        log('Kodi TV: Kodi did not end by itself, ended after Quit')
    finally:
        leave(0)


def watch(xbmc, log, start=None):
    """Keep what this returns: Kodi calls it as long as it lives."""
    if start is None and not xbmc.getCondVisibility('System.Platform.Android'):
        return None
    start = start or (lambda: threading.Thread(target=end, args=(log,), name='kodi-tv-quit', daemon=True).start())

    class Quit(xbmc.Monitor):
        begun = False

        def onNotification(self, sender, method, data):
            if method == 'System.OnQuit' and not self.begun:
                self.begun = True
                log('Kodi TV: quitting')
                start()
    return Quit()

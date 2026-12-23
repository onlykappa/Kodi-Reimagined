"""Shows the PC notices that were kept for later (episode air dates, "game starts in 15 minutes"). Compatible with Kodi's embedded Python 3.8.

native_notify.send(..., when) on Windows keeps the notice in a file (windows_toast.add); this thread looks every 20 s and shows what is due. Runs for the life of Kodi; Close only hides
the window, so the alerts still arrive then. Quit ends it, and a notice more than 6 hours late is dropped on the next start rather than shown as news.

It also starts the thread that keeps the notifications inside Kodi, add-ons' ones too, on the Notifications page (toast_watch.py).
"""
import os
import sys
import threading

EVERY = 20.0


def run(xbmc, xbmcvfs, monitor, root, log):
    lib = os.path.join(str(root), 'addons', 'service.kodi.ios.bootstrap', 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import windows_toast
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    try:
        import toast_watch
        import xbmcgui
        profile = xbmcvfs.translatePath('special://profile/')
        threading.Thread(target=toast_watch.run, args=(xbmc, xbmcgui, monitor, profile, lib, log), name='kodi-windows-notifications', daemon=True).start()
    except Exception as error:
        log('Kodi Windows notifications: %s' % type(error).__name__)
    shown = 0
    while not monitor.waitForAbort(EVERY):
        try:
            for title, text in windows_toast.due(folder):
                if windows_toast.post(title, text):
                    shown += 1
                    log('Kodi Windows alerts: showed a notice (%d so far)' % shown)
        except Exception as error:
            log('Kodi Windows alerts: %s' % type(error).__name__)

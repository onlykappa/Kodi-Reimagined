"""Settings > Notifications > "Send a test notification": asks iOS for permission if it has not been asked, then sends one notification ten seconds later, so the phone can be locked
or Kodi left to see it arrive. RunScript(service.kodi.ios.bootstrap,notify_test). Logic is resources/lib/native_notify.py (the framework's r8 functions)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))
import native_notify as nn
from reimagined_words import t

DELAY = 10
HEADING = 'Test notification'
PROP = 'KodiIOS.NotifyStatus'   # the value on Settings > Notifications
SHORT = {nn.NOT_ASKED: 'Not set up', nn.ALLOWED: 'On', nn.REFUSED: 'Off in iPhone Settings', nn.ASKING: 'Asking'}


def status_text(state):
    """What Settings shows beside Notifications."""
    return t('Not in this version') if state is None else SHORT.get(state, '')


def message(state):
    """(text, send) for what the framework says: whether to send and what to tell the person first."""
    if state is None:
        return 'This build has no iPhone notifications yet. They need the newer Kodi framework (r8). In-app messages still work.', False
    if state == nn.REFUSED:
        return 'iPhone notifications are off for Kodi. Turn them on in iPhone Settings > Notifications > Kodi, then try again.', False
    return 'A test notification will arrive in %d seconds. You can lock your phone or leave Kodi to see it.' % DELAY, True


def run(xbmc=None, xbmcgui=None, wait=time.sleep, clock=time.time):
    if xbmc is None:
        import xbmc
        import xbmcgui
    state = nn.status()
    if state == nn.NOT_ASKED and nn.ask():
        end = clock() + 60
        while clock() < end:   # iOS shows its question; wait for the answer
            wait(0.5)
            state = nn.status()
            if state not in (nn.NOT_ASKED, nn.ASKING):
                break
    try:
        xbmcgui.Window(10000).setProperty(PROP, status_text(state))
    except Exception:
        pass
    text, go = message(state)
    xbmcgui.Dialog().ok(HEADING, text)
    sent = False
    if go:
        sent = nn.send('Kodi', 'Test notification: iPhone alerts work.', clock() + DELAY, 'kodi-test')
        xbmc.log('Kodi iOS notify: test notification %s (iPhone setting: %s)' % ('sent' if sent else 'not sent', nn.WORDS.get(nn.status(), 'unknown')), xbmc.LOGINFO)
    return sent


if __name__ == '__main__':
    run()

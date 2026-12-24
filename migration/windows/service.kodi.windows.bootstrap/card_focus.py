"""A question or message that an add-on asks while Kodi is still loading its list can open with its button drawn as chosen but not registered as the window's focus
(System.CurrentControlID is empty): Select does nothing and only Back closes it (2026-12-24, Twitch without a sign-in: 2 of 3 tries; started directly too, so
nothing of ours opens it). Choosing the same button again is all it takes. Compatible with Kodi's embedded Python 3.8.
"""
CARD = 'Window.IsActive(okdialog) | Window.IsActive(yesnodialog)'
PROGRESS = 'Control.IsVisible(20)'                  # Kodi's progress box is the same window and may have no button at all
OK, NO = 9121, 9120                                 # 9121 is OK on a message and Yes on a question
BUTTONS = (OK, NO, 9122, 9123)                      # the card's OK / Yes, No, third answer, Close (ui/kodiconfirm.py)
YESNO = 'Window.IsActive(yesnodialog)'


def stuck(xbmc):
    """The button to choose again, or None: the one drawn as chosen. When none is, never an automatic Yes: a yes / no card gets No (or nothing), only an OK card OK."""
    if not xbmc.getCondVisibility(CARD) or xbmc.getCondVisibility(PROGRESS) or xbmc.getInfoLabel('System.CurrentControlID'):
        return None
    chosen = next((i for i in BUTTONS if xbmc.getCondVisibility('Control.HasFocus(%d)' % i)), None)
    if chosen:
        return chosen
    if xbmc.getCondVisibility(YESNO):
        return NO if xbmc.getCondVisibility('Control.IsVisible(%d)' % NO) else None
    return OK


def run(xbmc, monitor, log):
    """Never raises. Looks four times a second; acts when two looks in a row agree (a card just opening has no focus yet)."""
    seen = 0
    while not monitor.waitForAbort(.25):
        try:
            button = stuck(xbmc)
            seen = seen + 1 if button else 0
            if seen == 2:
                xbmc.executebuiltin('SetFocus(%d)' % button)
                log('Kodi Windows cards: a question had no focus; button %d chosen again' % button)
                seen = -8                           # two seconds before another try
        except Exception as error:      # noqa: BLE001
            log('Kodi Windows cards: ' + type(error).__name__)
            monitor.waitForAbort(5)

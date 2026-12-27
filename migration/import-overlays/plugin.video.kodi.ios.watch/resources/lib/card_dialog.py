"""Kodi's dialog for the watch add-on; on Windows its yes/no and OK boxes are the approved card (board download-4, win_dialogs in the
bootstrap add-on's shared lib). Anywhere the card is not available it is Kodi's own box, so the phone is unchanged."""


def get():
    import xbmcgui
    try:
        import win_dialogs
    except Exception:
        try:
            import os
            import sys
            import xbmcaddon
            sys.path.append(os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib'))
            import win_dialogs
        except Exception:
            return xbmcgui.Dialog()
    return win_dialogs.wrap(xbmcgui.Dialog())

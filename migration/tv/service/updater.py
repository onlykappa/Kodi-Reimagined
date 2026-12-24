"""The TV version's updater. There is nothing to download for a TV yet: the PC's updater, which this file replaces, offers the Windows installer.
A TV update needs its own releases first, and those need the owner's go-ahead (docs/TV-ROADMAP.md)."""


def run(check_only=False):
    if check_only:
        return
    import xbmcgui
    xbmcgui.Dialog().ok('Check for updates', 'The TV version does not update itself yet.')


def background(xbmc, monitor, wait=90):
    """Nothing to look for."""

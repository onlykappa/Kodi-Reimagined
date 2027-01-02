"""Is the page on the screen a wide one: a PC's, or the same page on a tablet held sideways? (Sir, 2026-12-31: tablets come with 1.5.)

Ask this only where a script fills or steers a WIDE PAGE (how many cards stand beside each other, which window it opens, which ids it has). Where the code means
the PC itself (files, drives, P2P, updates, Play on TV, notices) os.name or p2p_switch.windows() stays the question: a tablet is a phone there.
No on every phone, and on a tablet as long as its skin has no folder for sideways pages (scripts/tablet_pages.py makes it): deleting that folder turns it all off."""
import os

FOLDER = 'tablet'
_has = {}


def _pages(skin):
    if skin not in _has:
        _has[skin] = os.path.isfile(os.path.join(skin, FOLDER, 'Home.xml'))
    return _has[skin]


def wide(screen=None, skin=None, upright_tablet=None):
    """Asked anew each time, because a tablet is turned while the app runs. The three answers can be given by a test."""
    import p2p_switch
    if p2p_switch.windows():
        return True
    try:
        if screen is None:
            import xbmc
            screen = [int(xbmc.getInfoLabel('System.Screen' + side)) for side in ('Width', 'Height')]
        if screen[0] <= screen[1]:
            return False
        if skin is None:
            import xbmcvfs
            skin = xbmcvfs.translatePath('special://skin/')
        if not _pages(skin):
            return False
        if upright_tablet is None:
            import tablet
            upright_tablet = tablet.here()
        return bool(upright_tablet)
    except Exception:
        return False                    # not known: the phone's way, which every device has

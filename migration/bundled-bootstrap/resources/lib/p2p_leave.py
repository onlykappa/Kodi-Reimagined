"""Before a script of ours stops or replaces what plays.

Player.stop(), .play() and .playnext() wait inside Kodi with Python locked. Kodi, closing a P2P film, waits for that film's server, which is our Python. Both stood still until
Kodi's own reads timed out: 59 s (measured in the test Kodi, 2026-12-26; the same stop handed to Kodi as a builtin took 1.4 s). So such a film is first stopped by a builtin,
which is handed to Kodi and not waited for, and the close is waited out here with Python free."""
import time


def _home(home):
    if home is not None:
        return home
    import xbmcgui
    return xbmcgui.Window(10000)


def ours(xbmc, home=None):
    """Is a P2P film of ours playing? Never raises."""
    try:
        player = xbmc.Player()
        if not player.isPlaying():
            return False
        import p2p_direct
        return p2p_direct.is_ours(player.getPlayingFile(), _home(home))
    except Exception:
        return False


def leaving(xbmc, home=None):
    """For a switch Kodi does itself (the next item of a playlist): the film's server lets its waiting reads go. True when what plays is a P2P film of ours. Never raises."""
    try:
        if not ours(xbmc, home):
            return False
        import p2p_direct
        window = _home(home)
        window.setProperty(p2p_direct.LEAVE, window.getProperty(p2p_direct.FILE))
        return True
    except Exception:
        return False


def first(xbmc, home=None, limit=15.0):
    """True when what played was a P2P film of ours and it has been stopped. Never raises: the caller's own stop or play comes next either way."""
    try:
        if not ours(xbmc, home):
            return False
        import p2p_direct
        xbmc.executebuiltin('PlayerControl(Stop)')
        end = time.monotonic() + limit
        p2p_direct.probe(xbmc.executebuiltin, _home(home).getProperty, over=lambda: time.monotonic() > end)()      # Kodi takes it after the stop: the film is closed then
        return True
    except Exception:
        return False

"""Before a script of ours stops or replaces what plays.

Player.stop(), .play() and .playnext() wait inside Kodi with Python locked. Kodi, closing a P2P film, waits for that film's server, which is our Python. Both stood still until
Kodi's own reads timed out: 59 s (measured in the test Kodi, 2026-12-26; the same stop handed to Kodi as a builtin took 1.4 s). So such a film is first stopped by a builtin,
which is handed to Kodi and not waited for, and the close is waited out here with Python free.

This file loads nothing but os and time (on Windows the small stuck_close too): each stop is a fresh script, and p2p_direct with all it brings took 5.6 s to load on the Android test device, after the film was gone.
So what both need (the two names, is_ours, probe) stands here, and p2p_direct takes it from here."""
import os
import time

FILE = 'KodiIOS.P2PFile'      # Home window: the address of the running film, so that the VPN guard knows it is P2P
LEAVE = 'KodiIOS.P2PLeave'     # Home window: that address again when a script of ours is about to put another video in its place (p2p_leave)


def is_ours(playing, home):
    """Is the playing address a P2P film of ours (p2p_direct.Film)?"""
    ours = home.getProperty(FILE)
    return bool(ours) and str(playing or '').startswith(ours)


def probe(post, read, over=lambda: False, sleep=time.sleep):
    """ask() for p2p_direct.Pulse, and for a stop here. post(builtin) hands a line to Kodi's main thread and returns at once; read(name) reads a Home property. Kodi keeps Python locked while a script waits
    for a builtin, so a waiting call here stopped every script at once: Next Episode froze Kodi for 64 s until its own reads timed out (Sir's round 6, 2026-12-26)."""
    def ask():
        name = 'KodiIOS.P2PPulse.%s' % os.urandom(6).hex()      # a name of its own: with one name two askers overwrote each other's answer, and one waited for nothing
        post('SetProperty(%s,1,home)' % name)
        while not read(name) and not over():
            sleep(0.05)
        post('ClearProperty(%s,home)' % name)
    return ask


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
        return is_ours(player.getPlayingFile(), _home(home))
    except Exception:
        return False


def web_film(xbmc, own=False):
    """Windows: does Kodi read what plays from the web by itself? Its close waits for that server, and stuck_close.py, which ends the wait, needs Python free. Never raises.
    `own`: also one that comes through our own server on this PC (a kept opening), which waits for that server in its turn. Not asked for by default: a live channel is one too."""
    if os.name != 'nt':
        return False
    try:
        import stuck_close
        player = xbmc.Player()
        address = player.getPlayingFile() if player.isPlaying() else ''
        host = stuck_close.web_host(address)
        return bool(host) and (own or not host.startswith('127.') or stuck_close.INDEX in address)
    except Exception:
        return False


def leaving(xbmc, home=None):
    """For a switch Kodi does itself (the next item of a playlist): the film's server lets its waiting reads go. True when what plays is a P2P film of ours. Never raises."""
    try:
        if not ours(xbmc, home):
            return False
        window = _home(home)
        window.setProperty(LEAVE, window.getProperty(FILE))
        return True
    except Exception:
        return False


def first(xbmc, home=None, limit=15.0, own=False):
    """True when what played was a P2P film of ours (on Windows: or any film from the web) and it has been stopped. Never raises: the caller's own stop or play comes next either way."""
    try:
        if not ours(xbmc, home) and not web_film(xbmc, own):
            return False
        _handed_over(xbmc, _home(home), limit)
        return True
    except Exception:
        return False


def _handed_over(xbmc, home, limit):
    xbmc.executebuiltin('PlayerControl(Stop)')
    end = time.monotonic() + limit
    probe(xbmc.executebuiltin, home.getProperty, over=lambda: time.monotonic() > end)()      # Kodi takes it after the stop: the film is closed then


def stop(xbmc, player=None, home=None, limit=15.0):
    """What a script of ours calls in place of Player.stop(), whatever plays: back when it is closed, at most `limit` seconds later.

    Always the builtin, on the phones too (2026-12-31). A film Kodi is still opening does not count as playing yet (first() says no), and a live or sports stream comes from our own server on this PC:
    Player.stop() would keep Python, and with it that server, locked for as long as Kodi waits."""
    try:
        window = _home(home)
        return _handed_over(xbmc, window, limit)
    except Exception:      # a test's stand-in, or no window yet
        pass
    (player or xbmc.Player()).stop()

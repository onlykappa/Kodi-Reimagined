"""Android: no P2P yet (owner, DEC-AND-002: debrid, Live TV and Sports first; P2P says "in development").

The iPhone app moves on to P2P when no debrid service is signed in or none can play a title. Here the first asks the person to sign in, before
anything is searched, and the second says what happened. Added by scripts/android_payload.py; not in the iPhone app."""

SIGN_IN = ('Sign in to stream', 'Movies and shows play through a debrid service, and none is signed in yet. Playing without one (P2P) is in development.')
WHY = {
    'vpn_blocked': 'AllDebrid blocks this VPN. Allow it at alldebrid.com/vpn, or turn the VPN off.',
    'slow_fetch': 'Your debrid service is still fetching this. Try again in a few minutes, or pick another quality.',
}
OTHER = 'Your debrid service could not play this one. Playing without it (P2P) is in development.'


def missing():
    """No debrid service is signed in. A state that cannot be read counts as signed in: the play then goes on and says what fails."""
    try:
        import debrid_pick
        import debrid_token
        return not debrid_pick.services(alldebrid_token=debrid_token.get())
    except Exception:
        return False


def ask():
    import xbmc
    import xbmcgui
    if xbmcgui.Dialog().yesno(SIGN_IN[0], SIGN_IN[1], nolabel='Not now', yeslabel='Sign in'):
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,debrid_choose_page)')


def say(why=''):
    if missing():
        return ask()
    import xbmcgui
    xbmcgui.Dialog().ok('Can’t play this now', WHY.get(why, OTHER))

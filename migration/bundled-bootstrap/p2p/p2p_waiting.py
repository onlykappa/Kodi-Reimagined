"""Windows: the title that found no hosted file, kept for the P2P page's Try again (board v1.2/settings-18). It lives on Kodi's Home window, so only while Kodi runs: nothing is
written to disk. Forgotten when a video plays (this title or another), when a newer title takes its place, and when a debrid service is in use."""
import json
import urllib.parse

KEY = 'KodiIOS.P2PWaiting'
ROUTE = 'plugin://plugin.video.kodi.ios.watch/?'      # the address a Stream starts from (resources/players/ios.own.json)


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def remember(values, window=None):
    """values: own_play.params() of the request that found nothing."""
    (window or _home()).setProperty(KEY, json.dumps(values))


def forget(window=None):
    (window or _home()).clearProperty(KEY)


def get(window=None, debrid=None):
    """-> the waiting request's values, or None."""
    window = window or _home()
    try:
        values = json.loads(window.getProperty(KEY) or 'null')
    except ValueError:
        values = None
    if not values:
        return None
    try:
        import p2p_switch
        if (debrid or p2p_switch.debrid_name)():
            forget(window)
            return None
    except Exception:
        return None      # whether a debrid service is in use cannot be told: nothing is offered
    return values


def playing(has_video, window=None):
    """The service's look: a video is on, so nothing is waiting any more."""
    window = window or _home()
    if has_video and window.getProperty(KEY):
        forget(window)


def url(values):
    return ROUTE + urllib.parse.urlencode(values)

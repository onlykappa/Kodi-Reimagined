"""Android only: sign-in links open in the phone's browser. Takes the place of the iPhone's native_open.py (android_payload.py)."""
from urllib.parse import urlsplit


def allowed(address):
    """Only plain web addresses are handed to Android; a quote or a space would end Kodi's command early."""
    text = str(address or '')
    try:
        parsed = urlsplit(text)
    except ValueError:
        return False
    return parsed.scheme in ('https', 'http') and bool(parsed.hostname) and len(text) < 600 and not any(ord(c) < 33 or c in '"\\' for c in text)


def library(xbmcvfs=None):
    return True


def open_url(address):
    if not allowed(address):
        return False
    import xbmc
    xbmc.executebuiltin('StartAndroidActivity("","android.intent.action.VIEW","","%s")' % address)
    return True

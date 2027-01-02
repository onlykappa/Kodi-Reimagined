"""Open a link in Safari from Kodi (the framework's kodi_open_url, KodiGlassBar r9). Used by the Google Drive sign-in dialog's "Open link" button (open_url.py): the QR code on that dialog cannot be scanned by
the phone that shows it, and its address already carries the sign-in code. Without the r9 framework nothing happens and False comes back."""
import ctypes

_lib = [None, False]


def library(xbmcvfs=None):
    if _lib[1]:
        return _lib[0]
    _lib[1] = True
    try:
        if xbmcvfs is None:
            import xbmcvfs
        import glassbar
        path = glassbar.library_path(xbmcvfs.translatePath('special://xbmc/'))
        lib = glassbar.load(path) if path else None
        if lib is not None and hasattr(lib, 'kodi_open_url'):
            lib.kodi_open_url.argtypes = [ctypes.c_char_p]
            lib.kodi_open_url.restype = ctypes.c_int
            _lib[0] = lib
    except Exception:
        _lib[0] = None
    return _lib[0]


def use(lib):
    _lib[0], _lib[1] = lib, lib is not None


def allowed(address):
    """Only plain web addresses are handed to iOS."""
    text = str(address or '')
    return text.startswith(('https://', 'http://')) and ' ' not in text and len(text) < 600


def open_url(address):
    """True when iOS was handed the address."""
    lib = library()
    if lib is None or not allowed(address):
        return False
    try:
        return int(lib.kodi_open_url(str(address).encode('utf-8'))) == 1
    except Exception:
        return False

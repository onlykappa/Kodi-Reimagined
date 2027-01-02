"""Hand one report to the phone's own share sheet. The app cannot do that from Python: it needs one native call on each system, and says False while the build has none (the page then
tells where the file is). Nothing is sent from here: the person picks where it goes in the phone's own sheet."""
import ctypes
import os

BUILTIN, ANSWER = 'ReimaginedShare', 'Reimagined.Share'


def share(path, android):
    """True when the phone's sheet was asked for."""
    if not os.path.isfile(path):
        return False
    try:
        return _android(path) if android else _apple(path)
    except Exception as error:      # noqa: BLE001
        import quiet
        quiet.note('report share', error)
        return False


def _apple(path):
    import native_open
    lib = native_open.library()
    if lib is None or not hasattr(lib, 'kodi_share_file'):
        return False
    lib.kodi_share_file.argtypes, lib.kodi_share_file.restype = [ctypes.c_char_p], ctypes.c_int
    return lib.kodi_share_file(str(path).encode('utf-8')) == 1


def _android(path, wait=1500):
    """The app's own Kodi library answers on Home: 'asked' or 'failed'; nothing when it does not know the command."""
    import xbmc
    import xbmcgui
    home = xbmcgui.Window(10000)
    home.clearProperty(ANSWER)
    xbmc.executebuiltin('%s("%s")' % (BUILTIN, str(path).replace('"', '')))
    for _ in range(wait // 100):
        if home.getProperty(ANSWER):
            break
        xbmc.sleep(100)
    return home.getProperty(ANSWER) == 'asked'

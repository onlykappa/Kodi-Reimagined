"""Windows only: downloads from peers are saved to "Kodi Downloads" in the user's Videos folder (owner decision 2026-12-19).

Elementum has no settings on a new PC, so it keeps a download in memory (download_storage 1, its default) and nothing is ever saved (PC test 2026-12-19:
The Office S2E1 reached 99% and left no file). The phone sets a folder at set-up (bootstrap.elementum_defaults / elementum_library); the PC now does the
same with its own folder: download_storage 0 (file) and download_path <Videos>\\Kodi Downloads\\. Only while Elementum has no download folder of its own,
so a folder the owner picks in Elementum's settings stays. Compatible with Kodi's embedded Python 3.8.
"""
import os

NAME = 'Kodi Downloads'
VIDEOS_ID = '{18989B1D-99B5-455B-841C-AB7C74E4DDFC}'   # FOLDERID_Videos (follows a Videos folder the user moved, e.g. to D:\ or OneDrive)


def videos_folder(environ=None, known=None):
    """The user's Videos folder: Windows' known folder first, else %USERPROFILE%\\Videos."""
    try:
        found = (known or _known_folder)(VIDEOS_ID)
        if found:
            return found
    except Exception:
        pass
    environ = os.environ if environ is None else environ
    home = environ.get('USERPROFILE') or os.path.expanduser('~')
    return os.path.join(home, 'Videos')


def _known_folder(folder_id):
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD), ('Data3', wintypes.WORD), ('Data4', ctypes.c_ubyte * 8)]

    guid = GUID()
    ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(folder_id), ctypes.byref(guid))
    path = ctypes.c_wchar_p()
    ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(path))
    try:
        return path.value
    finally:
        ctypes.windll.ole32.CoTaskMemFree(path)


def apply(get_setting, set_setting, videos=None, makedirs=os.makedirs, is_windows=None):
    """Point Elementum at Videos\\Kodi Downloads when it has no download folder. Returns the folder set, or None when nothing changed."""
    if not (os.name == 'nt' if is_windows is None else is_windows):
        return None
    if str(get_setting('download_path') or '').strip():
        return None   # Elementum already saves somewhere (this step ran before, or the owner chose a folder)
    folder = os.path.join(videos or videos_folder(), NAME)
    makedirs(folder, exist_ok=True)
    set_setting('download_storage', '0')
    set_setting('download_path', folder.rstrip('\\/') + os.sep)
    return folder

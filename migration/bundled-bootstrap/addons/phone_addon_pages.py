"""The phone's part of the pages inside an outside add-on (addon_folder_page.py). The rules are the PC's own files, addon_browse.py (which add-ons are ours, the add-on's one line) and
addon_meta.py (posters and years from TMDb for titles whose add-on gives none), copied in by the build like addon_selfupdate.py (scripts/phone_selfupdate.py)."""
import sys
import threading
import types

SHOWN_AS_OUTSIDE = ('plugin.video.dailymotion_com',)      # the board shows this one in the new look


def rules():
    """(addon_browse, addon_meta) as a phone uses them, or None where the build did not put them (a desktop checkout)."""
    if 'shared' not in sys.modules:      # addon_meta asks the PC's helper for the app's words
        def words():
            import reimagined_words
            return reimagined_words
        sys.modules['shared'] = types.ModuleType('shared')
        sys.modules['shared'].words = words
    try:
        import addon_browse
        import addon_meta
    except ImportError:
        return None
    addon_browse.OWN = tuple(i for i in addon_browse.OWN if i not in SHOWN_AS_OUTSIDE)
    addon_browse.CARDS = 0      # the PC changes a deeper folder's view; here one list serves both
    addon_browse.POLL = 0.5
    addon_meta.VIEWS = (55,)    # addon_folder_page.POSTERS
    addon_meta.POLL = 0.6
    return addon_browse, addon_meta


def start(xbmc, xbmcgui, monitor, note, folder):
    """For the life of Kodi, on threads of their own. -> whether it started."""
    found = rules()
    if found is None:
        return False
    browse, meta = found
    threading.Thread(target=browse.run, args=(xbmc, monitor, note), name='add-on pages', daemon=True).start()
    threading.Thread(target=meta.run, args=(xbmc, xbmcgui, monitor, note, folder), name='add-on titles', daemon=True).start()
    return True

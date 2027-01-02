"""Windows only: downloads from peers are saved where every other download goes (pc_downloads.usable_folder): the folder the person chose, else "Kodi Downloads" in Videos (owner decision
2026-12-19), else the one in Downloads when Windows refuses Videos (Controlled folder access, 2026-12-30).

Elementum has no settings on a new PC, so it keeps a download in memory (download_storage 1, its default) and nothing is ever saved (PC test 2026-12-19: The Office S2E1 reached 99% and
left no file): download_storage 0 (file) and download_path. Only while Elementum has no download folder of its own, so a folder the owner picks in Elementum's settings stays; the one
exception is our own Videos folder once Windows has refused it in this run of Kodi. engine_hold.save_folder calls it when P2P is on, never before (2026-12-30: at every start, also with
P2P off, it tried to make the folder, and Windows refused it each time). Compatible with Kodi's embedded Python 3.8.
"""
import os


def _same(one, other):
    return os.path.normcase(os.path.normpath(one)) == os.path.normcase(os.path.normpath(other))


def apply(get_setting, set_setting, downloads=None, check=None):
    """-> (the folder set, or None when nothing changed; folder_check's word for why there is none, '' when all is well)."""
    if downloads is None:
        import pc_downloads as downloads
    if check is None:
        import folder_check as check
    now = str(get_setting('download_path') or '').strip()
    if now and not (_same(now, downloads.default_root()) and check.refused_before(downloads.default_root())):
        return None, check.FINE   # Elementum already saves somewhere (this step ran before, or the owner chose a folder); nothing is tried
    folder, state = downloads.usable_folder()
    if state != check.FINE or now and _same(now, folder):
        return None, state
    set_setting('download_storage', '0')
    set_setting('download_path', folder.rstrip('\\/') + os.sep)
    return folder, state

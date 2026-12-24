"""The folders Play on TV makes films in (kodi-windows-cast-* in Windows' temp folder): never fill the disk, and never leave them behind (Advisor, 2026-12-23: two films held 16 GB)."""
import os
import shutil
import tempfile
import time

PREFIX, OWNER = 'kodi-windows-cast-', 'owner.pid'
FLOOR = 5 * 1024 ** 3          # nothing more is made under this much free space
OLD = 12 * 3600                # a folder that names no owner (made before this) goes when nothing in it changed for this long
TITLE, TEXT = 'This PC is almost full', 'Less than 5 GB is free, so no more of the film is made. Free some space, then send it again.'


def claim(folder):
    """The folder belongs to this Kodi: another copy that runs beside it leaves it alone."""
    try:
        with open(os.path.join(folder, OWNER), 'w') as handle:
            handle.write(str(os.getpid()))
    except OSError:
        pass


def full(folder, usage=shutil.disk_usage):
    try:
        return usage(folder).free < FLOOR
    except OSError:
        return False


def tell():
    try:
        import xbmcgui
        xbmcgui.Dialog().notification(TITLE, TEXT, xbmcgui.NOTIFICATION_WARNING, 10000)
    except Exception:   # noqa: BLE001
        pass


def _changed(folder):
    newest = os.path.getmtime(folder)
    for name in os.listdir(folder):
        newest = max(newest, os.path.getmtime(os.path.join(folder, name)))
    return newest


def sweep(alive, log=lambda text: None, temp=None, now=None):
    """At start: our folders that no running Kodi uses are removed. alive(pid) -> that program still runs. Returns how many went."""
    temp, gone = temp or tempfile.gettempdir(), 0
    for name in os.listdir(temp):
        folder = os.path.join(temp, name)
        if not name.startswith(PREFIX) or not os.path.isdir(folder) or os.path.islink(folder):
            continue
        try:
            try:
                with open(os.path.join(folder, OWNER)) as handle:
                    owner = int(handle.read())
            except (OSError, ValueError):
                owner = 0
            if owner and (owner == os.getpid() or alive(owner)):
                continue
            if not owner and (now or time.time()) - _changed(folder) < OLD:
                continue
            shutil.rmtree(folder, ignore_errors=True)
            gone += 0 if os.path.exists(folder) else 1
        except OSError:
            continue
    if gone:
        log('Kodi Windows play on TV: %d old film folder(s) removed' % gone)
    return gone

"""How much room Google Drive has left, for the Where downloads go page ("Kodi Downloads · 1.2 TB free", Version 1.1).

The figures are the ones drive_storage.py already keeps in drive-storage.json (Google's `about` answer for the downloads account), so the page reads them from that file and never waits
for the network. `refresh_in_background` asks Google again in a thread when they are old. Any failure means no figure, and the page then shows no free-space text: never an error."""
import threading
import time

import drive_storage


def free_bytes(state_dir):
    """Bytes free in the downloads account, or None when no figure is kept or the account has no fixed limit."""
    try:
        held = drive_storage.held(str(state_dir))
        limit = int(held.get('limit') or 0)
        if limit <= 0:
            return None
        return max(0, limit - int(held.get('usage') or 0))
    except Exception:
        return None


def old(state_dir, now=None):
    """True when there is no kept figure or it is older than drive_storage.TTL."""
    try:
        held = drive_storage.held(str(state_dir))
        now = time.time() if now is None else now
        return not held or now - float(held.get('time') or 0) >= drive_storage.TTL
    except Exception:
        return True


def refresh(state_dir, client=None, now=None):
    """Ask Google when the kept figures are old. `client()` returns (drive, driveid) and the account id comes from drivelibrary (the downloads account). True when a figure was kept."""
    if not old(state_dir, now):
        return False
    try:
        if client is None:
            import drivelibrary
            drive, _ = drivelibrary.client()
            account, name = drivelibrary.LAST_ACCOUNT[0], drivelibrary.LAST_NAME[0]
        else:
            drive, account, name = client()
        if not drive or not account:
            return False
        return bool(drive_storage.refresh(str(state_dir), drive, account, now=now, name=name))
    except Exception:
        return False


def refresh_in_background(state_dir, done=None, client=None):
    """refresh() on a thread; `done()` is called afterwards when a new figure was kept. Returns the thread (None when nothing needed asking)."""
    if not old(state_dir):
        return None

    def work():
        if refresh(state_dir, client) and done:
            try:
                done()
            except Exception:
                pass
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread

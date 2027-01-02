"""A download that ended is told by the device itself too (native_notify: a phone's notification, a Windows notice), wherever it was going: this PC or phone, Google Drive, Premiumize.
Owner: "ensure these notifications will work for ... any and all downloads". Notifications inside the app are written by the callers as before.
A season tells once, when its last episode ended, not once per episode. No Kodi imports. Python 3.8."""
import threading

_LOCK = threading.Lock()
_HELD = {}      # {(route, group): {head: [last text, how many]}}: what ended while others of the same season were still on their way


def in_front():
    """Windows, and Kodi is the window in front: its own card says it already. A phone decides that itself."""
    import os
    if os.name != 'nt':
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(owner))
        return owner.value == os.getpid()
    except Exception:      # noqa: BLE001 - told twice is better than never
        return False


def season_of(job):
    """The group of an episode's download, '' for a film."""
    def said(value):      # 0 is a number here (specials are season 0, a first episode can be 0), only nothing and '' mean none
        return '' if value is None else str(value)
    title, season = str(job.get('title') or ''), said(job.get('season'))
    return '%s|%s' % (title, season) if title and season and said(job.get('episode')) else ''


def ended(route, head, text, group='', send=None, front=in_front, failed=False):
    """A download of this `route` ('pc', 'drive', 'premiumize') ended: `head` and `text` are what the app's own notification says (already in the person's language, so the caller
    says with `failed` whether it did not work). A film is told at once; one of a `group` waits for settle(). -> how many notices went out."""
    if not head and not text:
        return 0
    if not group:
        return _tell({head: [text, 1, failed]}, '%s|%s' % (head, text), send, front)
    with _LOCK:
        kept = _HELD.setdefault((route, group), {}).setdefault(head, [text, 0, failed])
        kept[0], kept[1], kept[2] = text, kept[1] + 1, bool(failed)
    return 0


def settle(route, going, send=None, front=in_front):
    """Each round of the route's own job: tell every group of which nothing is on its way any more, however its last one ended. `going()`: the groups that still have one; asked only
    when something is held back. -> how many notices went out."""
    with _LOCK:
        if not any(key[0] == route for key in _HELD):
            return 0
    busy = set(going())
    with _LOCK:
        ready = [(key, _HELD.pop(key)) for key in list(_HELD) if key[0] == route and key[1] not in busy]
    return sum(_tell(_one_for_a_season(heads), key[1], send, front) for key, heads in ready)


def _one_for_a_season(heads):
    """A season is told once. When some of its episodes were saved and some were not, the notice is the failure's (a problem is what needs the person); each episode is in the app's
    own list, saved or not."""
    failed = {head: held for head, held in heads.items() if held[2]}
    if len(heads) > 1 and failed:
        head = next(iter(failed))
        return {head: [failed[head][0], sum(held[1] for held in failed.values()), True]}
    return heads


def _tell(heads, name, send, front):
    told = 0
    try:
        if front():
            return 0
        import native_notify
        for head, (text, count, *_) in heads.items():
            if count > 1:
                import notices
                text = notices.grouped_text(text, count)
            told += bool((send or native_notify.send)(head, text, 0, native_notify.ident_for('download', name, head)))
    except Exception:      # noqa: BLE001 - a notice never disturbs a download
        pass
    return told

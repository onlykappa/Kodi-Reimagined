"""Which hosted files were no file a moment ago. Every play is a Python of its own, so what a search learned was gone with the next one: the same two rows of one film were refused at 09:13:46,
09:15:54 and 09:16:57, and a lost stream waited for them once more (laptop, 2026-12-31).

Such a file comes last for LAST_FOR seconds; it is never left out, a host may change its mind. In a property of Kodi's Home window, in memory only, as fingerprints: no address, no title."""
import hashlib
import json
import threading
import time

NAME = 'KodiIOS.Own.NoFile'
LAST_FOR = 10 * 60
MOST = 150      # files remembered at most, the newest
_lock = threading.Lock()


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def _key(text):
    return hashlib.sha1(str(text).encode('utf-8', 'replace')).hexdigest()[:12]


def _read(home, now):
    try:
        return {key: until for key, until in json.loads(home.getProperty(NAME) or '{}').items() if 0 < until - now <= LAST_FOR}
    except Exception:      # noqa: BLE001
        return {}


def note(text, home=None, clock=time.time, silent=False):
    """This file was looked at and is none. `silent`: nobody answered (the phone slept, the network changed), which says nothing about the file: it comes last too, but is never left out."""
    try:
        home, now = home or _home(), clock()
        with _lock:
            kept = sorted(dict(_read(home, now), **{_key(text) + ('?' if silent else ''): now + LAST_FOR}).items(), key=lambda pair: -pair[1])[:MOST]
            home.setProperty(NAME, json.dumps(dict(kept)))
    except Exception:      # noqa: BLE001 - without it the order stays what it was
        pass


def last(items, text, home=None, clock=time.time):
    """`items` in their order, those that were no file a moment ago at the end. `text(item)`: what a file is known by from one search to the next."""
    try:
        bad = _read(home or _home(), clock())
        return sorted(items, key=lambda item: _key(text(item)) in bad or _key(text(item)) + '?' in bad) if bad else items
    except Exception:      # noqa: BLE001
        return items


def without(items, text, home=None, clock=time.time):
    """`items` without those that were no file a moment ago: for a second look at one quality, right after the first."""
    try:
        bad = _read(home or _home(), clock())
        return sorted((item for item in items if _key(text(item)) not in bad), key=lambda item: _key(text(item)) + '?' in bad)
    except Exception:      # noqa: BLE001
        return items


def _file(link):
    """What a file is known by once its address is there: its host's family and its exact size (the address itself is another one in the next search); a debrid file by its own id."""
    import hosted_sources
    file = link.get('file') or {}
    if file.get('url'):      # without its size nothing tells it from the host's other files: those must not be left out with it
        return 'unopened|%s|%s' % (hosted_sources.family(file['url']), file['size']) if file.get('size') else ''
    return 'unopened|%s' % link['id'] if link.get('id') else ''


def cannot_open(link, home=None, clock=time.time):
    """It passed our look and Kodi could not open it (stream_recovery). Unlike the others it is left out for that time: our look would find it good again."""
    if _file(link):
        note(_file(link), home, clock)


def unopened(link, home=None, clock=time.time):
    try:
        return bool(_file(link)) and _key(_file(link)) in _read(home or _home(), clock())
    except Exception:      # noqa: BLE001
        return False


def only(request):
    """The one quality this search may give: a lost stream goes on in its own quality or not at all, so no other one is worth a request. '' for every other search."""
    request = request or {}
    return str(request.get('only') or (request.get('lost') or {}).get('only') or '')

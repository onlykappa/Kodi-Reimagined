"""Channel logos kept as files on the phone.

Kodi fetches a remote picture itself, on demand, and gives up after 25 s on a busy link (posters had the same trouble: own_play.local_poster), so a Live row could
show initials for ever. The page hands Kodi a saved file when it has one and a background thread saves the rest for the next draw. Only PNG, JPEG and GIF are kept (Kodi
cannot draw an .ico); a file over 1.5 MB, a slow answer or anything else leaves the address as it was. Never raises.
"""
import hashlib
import os
import threading
import urllib.request

SECONDS = 8
MAX_BYTES = 1500000
PER_RUN = 24
AGENT = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15'
FOLDER = ['']
_tried = set()
_lock = threading.Lock()


def use(profile):
    FOLDER[0] = os.path.join(profile, 'live_logos') if profile else ''


def _stem(url):
    return hashlib.sha1(url.encode('utf-8')).hexdigest()[:20]


def _kind(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if data[:3] == b'\xff\xd8\xff':
        return '.jpg'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return '.gif'
    return ''


def local(url):
    """The saved file for this address, else the address itself (also for anything that is not an http(s) address)."""
    if not url or not str(url).startswith(('http://', 'https://')) or not FOLDER[0]:
        return url
    for ext in ('.png', '.jpg', '.gif'):
        path = os.path.join(FOLDER[0], _stem(url) + ext)
        if os.path.exists(path):
            return path
    return url


def fetch(url, opener=urllib.request.urlopen):
    """Save one logo; its path, or '' when it could not be kept."""
    try:
        request = urllib.request.Request(url, headers={'User-Agent': AGENT})
        with opener(request, timeout=SECONDS) as reply:
            data = reply.read(MAX_BYTES + 1)
        ext = _kind(data)
        if not ext or len(data) > MAX_BYTES or len(data) < 64:
            return ''
        os.makedirs(FOLDER[0], exist_ok=True)
        path = os.path.join(FOLDER[0], _stem(url) + ext)
        temp = path + '.part'
        with open(temp, 'wb') as out:
            out.write(data)
        os.replace(temp, path)
        return path
    except Exception:
        return ''


def warm(urls, redraw, opener=urllib.request.urlopen, log=lambda text: None):
    """In a thread: save the logos that are not saved yet (each address tried once per start), then call redraw() if any arrived. Returns the thread, or None."""
    if not FOLDER[0]:
        return None
    todo = []
    with _lock:
        for url in dict.fromkeys(u for u in urls if u and str(u).startswith(('http://', 'https://'))):
            if len(todo) >= PER_RUN:
                break                 # the rest wait for the next draw; they are not marked as tried
            if url in _tried or local(url) != url:
                continue
            _tried.add(url)
            todo.append(url)
    if not todo:
        return None

    def run():
        saved = sum(1 for url in todo if fetch(url, opener))
        log('live: logos saved %d of %d' % (saved, len(todo)))
        if saved:
            try:
                redraw()
            except Exception:
                pass
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread

"""The add-on pages' pictures, there quickly (Sir, 2026-12-23: "ensure the logos populate quickly"). Compatible with Kodi's embedded Python 3.8.

Kodi gives an add-on that has an update, or that a repository lists, the repository's picture and fetches them a few at a time as rows come on the screen. Here every picture is
kept in one folder under its add-on's id: keep() saves the installed add-ons' own, from this PC, and Pictures fetches the others, several at once and ahead of the rows on the
screen. The next time they are there at once. The pages take a picture from the folder as soon as HAVE on the Home window names its id (addonparts.variables) and show the puzzle
piece until then; FAIL names the ones only Kodi can still try.
"""
import json
import os
import shutil
import threading
import time
import urllib.parse
import urllib.request

HAVE, FAIL = 'kw.icons.have', 'kw.icons.fail'      # on the Home window
KEEP_AGAIN = 50            # looks (5 seconds) between two times keep() runs while the browser is open: an add-on installed there gets its picture too
AT_ONCE = 6                # pictures fetched at the same time
BEHIND, AHEAD = 9, 24      # rows round the chosen one that are fetched: the screen and the next two
FETCH_WAIT = 6             # seconds for one picture
BIGGEST = 4 * 1024 * 1024
OLD = 30 * 86400           # a repository's picture is fetched again after a month


def on_disk(thumbnail):
    """The file behind a picture Kodi names 'image://<the path, encoded>/'; '' for one on the web."""
    text = thumbnail or ''
    if text.startswith('image://'):
        text = urllib.parse.unquote(text[len('image://'):].rstrip('/'))
    return '' if '://' in text and not text.startswith('special://') else text


def keep(kodi, folder, translate=lambda path: path):
    """Save the installed add-ons' pictures; only new and changed ones are copied. Returns the ids that have one."""
    raw = kodi.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.GetAddons',
                                          'params': {'installed': True, 'enabled': 'all', 'properties': ['thumbnail']}}))
    found = (json.loads(raw).get('result') or {}).get('addons') or []
    os.makedirs(folder, exist_ok=True)
    have = []
    for addon in found:
        ident, source = addon.get('addonid') or '', on_disk(addon.get('thumbnail'))
        if not ident or not source:
            continue
        try:
            source, target = translate(source), os.path.join(folder, ident + '.png')      # Kodi tells a JPEG by its content, not its name
            new = os.stat(source)
            old = os.stat(target) if os.path.isfile(target) else None
            if old is None or (old.st_size, int(old.st_mtime)) != (new.st_size, int(new.st_mtime)):
                shutil.copy2(source, target + '.part')
                os.replace(target + '.part', target)
            have.append(ident)
        except OSError:
            continue               # no picture, or Kodi has the old one open: the next time
    return have


def web_address(thumbnail):
    """The web address of a picture as Kodi names it, or ''."""
    text = thumbnail or ''
    if text.startswith('image://'):
        text = urllib.parse.unquote(text[len('image://'):].rstrip('/'))
    text = text.partition('|')[0]
    return text if text.lower().startswith(('http://', 'https://')) else ''


def fetch(address):
    """The picture at this address, or b'' when there is none."""
    request = urllib.request.Request(address, headers={'User-Agent': 'Kodi'})
    with urllib.request.urlopen(request, timeout=FETCH_WAIT) as answer:
        data = answer.read(BIGGEST + 1)
    return data if len(data) <= BIGGEST and (data[:4] == b'\x89PNG' or data[:3] == b'\xff\xd8\xff') else b''


def saved(folder, ident):
    path = os.path.join(folder, ident + '.png')
    return path if os.path.isfile(path) else ''


def get(folder, ident, addresses, load=fetch, now=time.time):
    """The kept picture of an add-on, fetched first when there is none (or an old one); '' when none of the addresses has it."""
    path = saved(folder, ident)
    try:
        if path and now() - os.stat(path).st_mtime < OLD:
            return path
    except OSError:
        pass
    if not ident or os.path.basename(ident) != ident:       # an id is a plain folder name
        return ''
    for address in addresses:
        try:
            data = load(address)
            if data:
                os.makedirs(folder, exist_ok=True)
                target = os.path.join(folder, ident + '.png')
                part = '%s.%d.part' % (target, threading.get_ident())
                with open(part, 'wb') as handle:
                    handle.write(data)
                os.replace(part, target)
                return target
        except Exception:
            continue                                       # not there, or no internet
    return path


class Pictures:
    """Called by the store's watcher (store_top.run) at every look; never raises."""
    def __init__(self, xbmc, folder, translate, log, load=fetch):
        self.xbmc, self.folder, self.translate, self.log, self.load = xbmc, folder, translate, log, load
        self.lock = threading.Lock()
        self.path, self.wait, self.workers, self.said = '', 0, 0, {}
        self.mine, self.ready, self.failed, self.asked, self.queue = [], set(), set(), set(), []

    def save(self):
        try:
            self.mine = keep(self.xbmc, self.folder, self.translate)
            self.publish()
        except Exception as error:
            self.log('Kodi Windows add-on pictures: ' + type(error).__name__)

    def publish(self):
        with self.lock:
            now = {HAVE: sorted(set(self.mine) | self.ready), FAIL: sorted(self.failed)}
        for name, ids in now.items():
            if self.said.get(name) != ids:
                self.said[name] = ids
                self.xbmc.executebuiltin('SetProperty(%s,|%s|,home)' % (name, '|'.join(ids)))

    def work(self):
        while True:
            with self.lock:
                if not self.queue:
                    self.workers -= 1
                    return
                path, ident, address = self.queue.pop(0)
            found = get(self.folder, ident, [address], self.load)
            with self.lock:
                if path == self.path:
                    (self.ready if found else self.failed).add(ident)

    def look(self, path, rows, current):
        """Ask for the pictures of the rows round the chosen one, nearest first."""
        with self.lock:
            if path != self.path:
                self.path, self.queue = path, []
                self.ready, self.failed, self.asked = set(), set(), set()
        view = next((n for n in (50, 51, 52) if self.xbmc.getCondVisibility('Control.IsVisible(%d)' % n)), 0)
        if not view or not path:
            return
        new = []
        for n in range(max(0, current - BEHIND), min(rows + 1, current + AHEAD)):     # + 1: Kodi may put a ".." row, which it does not count, first
            if n in self.asked:
                continue
            item = 'Container(%d).ListItemAbsolute(%d)' % (view, n)
            ident = self.xbmc.getInfoLabel(item + '.Property(Addon.ID)')
            self.asked.add(n)
            if not ident or ident in self.mine:
                continue
            address = web_address(self.xbmc.getInfoLabel(item + '.Icon'))
            if saved(self.folder, ident) or not address:
                with self.lock:
                    (self.ready if address or saved(self.folder, ident) else self.failed).add(ident)
                if not address:
                    continue                                # an old picture is still fetched again below
            new.append((abs(n - current), path, ident, address))
        with self.lock:
            self.queue = [job[1:] for job in sorted(new)] + self.queue            # where the person is now comes first
            start = min(AT_ONCE - self.workers, len(self.queue))
            self.workers += max(0, start)
        for _ in range(start):
            threading.Thread(target=self.work, name='kodi-windows-addon-picture', daemon=True).start()

    def step(self, active, path, rows, current):
        if not active:
            self.wait = 0
            return
        try:
            self.look(path, rows, current)
            self.publish()
        except Exception as error:
            self.log('Kodi Windows add-on pictures: ' + type(error).__name__)
        if self.wait <= 0:
            self.save()
            self.wait = KEEP_AGAIN
        self.wait -= 1

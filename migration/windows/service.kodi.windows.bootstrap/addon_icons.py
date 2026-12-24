"""The add-on pages' pictures (Sir, 2026-12-23: "slow"). Compatible with Kodi's embedded Python 3.8.

Kodi gives an add-on that has an update, or that a repository lists, the repository's picture, so the picture of an add-on already on this PC came from the web. keep() saves
every installed add-on's own picture under its id in this add-on's folder and names the ids on the Home window (HAVE); the pages take it from there (addonparts.variables).

The others do come from the web. Kodi draws nothing in a row until its picture is loaded, but when a row's picture changes it leaves the old one until the new one is ready. So a row
starts with the puzzle piece, and Rows tells the pages which rows have been on the screen (FOLDER, TO): those get their picture. Kodi saves it for the next time.
"""
import json
import os
import shutil
import urllib.parse

FOLDER, TO, HAVE = 'kw.icons.folder', 'kw.icons.to', 'kw.icons.have'      # on the Home window
KEEP_AGAIN = 20            # looks (5 seconds) between two times keep() runs while the browser is open: an add-on installed there gets its picture too
# rows of each list that fit on the screen (migration/windows/ui/addonstore.py), by the skin's shape, and the one that shows partly
FIT = {'16:9': {50: 7, 52: 5, 51: 6}, '16:10': {50: 8, 52: 6, 51: 7}, '3:2': {50: 8, 52: 7, 51: 7}}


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


class Rows:
    """Which rows of the folder on the screen have been seen: (folder, last row) when that changed, else None."""
    def __init__(self):
        self.path, self.to = '', 0

    def step(self, path, current, position, fit):
        """current: the chosen row, from 1; position: its place on the screen, from 0."""
        if not path:
            return None
        if path != self.path:
            self.path, self.to = path, 0
        bottom = max(1, current - position) + fit
        if bottom <= self.to:
            return None
        self.to = bottom
        return path, bottom


class Pictures:
    """Called by the store's watcher (store_top.run) at every look; never raises."""
    def __init__(self, xbmc, folder, translate, log):
        self.xbmc, self.folder, self.translate, self.log = xbmc, folder, translate, log
        self.rows, self.wait, self.had = Rows(), 0, None

    def save(self):
        try:
            have = keep(self.xbmc, self.folder, self.translate)
            if have != self.had:
                self.had = have
                self.xbmc.executebuiltin('SetProperty(%s,|%s|,home)' % (HAVE, '|'.join(have)))
        except Exception as error:
            self.log('Kodi Windows add-on pictures: ' + type(error).__name__)

    def step(self, active, path, current, number):
        if not active:
            self.wait = 0
            return
        try:
            view = next((n for n in (50, 51, 52) if self.xbmc.getCondVisibility('Control.IsVisible(%d)' % n)), 0)
            if view:
                shape = FIT.get(self.xbmc.getInfoLabel('Skin.AspectRatio'), FIT['16:9'])
                seen = self.rows.step(path, current, number(self.xbmc.getInfoLabel('Container(%d).Position' % view)), shape[view])
                if seen:
                    self.xbmc.executebuiltin('SetProperty(%s,%d,home)' % (TO, seen[1]))
                    self.xbmc.executebuiltin('SetProperty(%s,"%s",home)' % (FOLDER, seen[0]))
        except Exception as error:
            self.log('Kodi Windows add-on pictures: ' + type(error).__name__)
        if self.wait <= 0:
            self.save()
            self.wait = KEEP_AGAIN
        self.wait -= 1

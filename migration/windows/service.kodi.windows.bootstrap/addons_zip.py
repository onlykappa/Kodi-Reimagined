"""Install from zip file, Version 1.2 Set 1 board 6 (IOSAddonsZip.xml, migration/windows/ui/addonzip.py). RunScript(service.kodi.windows.bootstrap,addons_zip).

The page lists common folders (Downloads, Desktop, Documents) and the PC's drives, then one folder at a time with only its folders and zip files.
Pressing a zip installs it with the shared zip route (service.kodi.ios.bootstrap/addon_zip.py: unpack, let Kodi see it, install what it needs,
switch it on); its progress moves the thin bar on the row instead of a pop-up, and a short message with the add-on's own logo says when it is done.
While installing from a file is off (Kodi's addons.unknownsources), the page's own warning box asks first; Turn on sets it through JSON-RPC.
Network location opens Kodi's file browser for a zip on the network. Failures use the board 8 wording: what went wrong, Try again or Close.
"""
import os
import string
from pathlib import Path

import addons_data as data
from shared import t

TITLE = 'Install from zip file'
FOLDERS, DRIVES, FILES = 9100 + 10, 9100 + 20, 9100
BACK, CANCEL, TURN_ON = 9001, 9201, 9202
BACK_ACTIONS = (9, 10, 92)
ORANGE, BLUE, GREY, TEAL = 'FFE08A00', 'FF0A84FF', 'FF636366', 'FF40A9C8'


def places(home=None, drives=None):
    """[(name, path, glyph, tint)] for the folders card, and the same for the drives card (Network location last)."""
    home = Path(home or os.path.expanduser('~'))
    folders = [(t(name), str(home / name), glyph, tint) for name, glyph, tint in
               (('Downloads', 'download.png', BLUE), ('Desktop', 'desktop.png', BLUE), ('Documents', 'folder.png', BLUE))   # board 6: folders are blue
               if (home / name).is_dir()]
    if drives is None:
        drives = ['%s:\\' % letter for letter in string.ascii_uppercase if os.path.isdir('%s:\\' % letter)]
    disks = [(t('%s drive') % d[:2], d, 'hard-drive.png', GREY) for d in drives]
    disks.append((t('Network location'), '', 'network-wired.png', TEAL))
    return folders, disks


def place_of(n, count):
    """A row's place in its card: which corners are round and where the thin line goes (addonzip.py, as on the settings page)."""
    return 'only' if count == 1 else 'first' if n == 0 else 'last' if n == count - 1 else 'mid'


def size_text(size):
    for unit in ('bytes', 'KB', 'MB', 'GB'):
        if size < 1024 or unit == 'GB':
            return ('%d %s' % (size, unit)) if unit == 'bytes' else ('%.0f %s' % (size, unit) if size >= 10 or unit == 'KB' else '%.1f %s' % (size, unit))
        size /= 1024.0
    return ''


def entries(folder):
    """A folder's subfolders, then its zip files, each sorted by name (any case). Hidden and unreadable things are left out."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    dirs, zips = [], []
    for name in names:
        if name.startswith('.') or name.startswith('$'):
            continue
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            dirs.append({'name': name, 'path': path, 'kind': 'folder'})
        elif name.lower().endswith('.zip'):
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            zips.append({'name': name, 'path': path, 'kind': 'zip', 'line': t('Zip file · %s') % size_text(size)})
    key = lambda e: e['name'].lower()
    return sorted(dirs, key=key) + sorted(zips, key=key)


def crumb(path, root, root_name):
    """"This PC > Downloads > Old add-ons" for a folder under one of the places."""
    rel = os.path.relpath(path, root) if root else '.'
    parts = [] if rel in ('.', '') else rel.split(os.sep)
    return ' › '.join([t('This PC'), root_name] + parts)


def turn_on_unknown_sources(kodi):
    """Turns "Unknown sources" on. Kodi puts its own yes / no box over it: True only when the setting is really on afterwards (seen 2026-12-24: No, and installing went on)."""
    data.rpc(kodi, 'Settings.SetSettingValue', {'setting': 'addons.unknownsources', 'value': True})
    asked = False
    for look in range(3000):                    # five minutes; the box waits for the person
        kodi.sleep(100)
        if kodi.getCondVisibility('Window.IsActive(yesnodialog)'):
            asked = True
        elif asked or look >= 10:               # it has been answered, or Kodi never asked
            break
    return unknown_sources_on(kodi)


def unknown_sources_on(kodi):
    value = data.rpc(kodi, 'Settings.GetSettingValue', {'setting': 'addons.unknownsources'}).get('value')
    return value is None or bool(value)


def shared_zip_path(xbmcvfs):
    """addon_zip.py of the shared add-on: it ships beside Kodi (special://xbmc/addons), and only a newer copy of it would be in the person's own add-ons folder.
    Looking only there, a fresh install found nothing and a press on a zip did nothing (2026-12-24)."""
    for base in ('special://home/addons/', 'special://xbmc/addons/'):
        path = os.path.join(xbmcvfs.translatePath(base + 'service.kodi.ios.bootstrap/'), 'addon_zip.py')
        if os.path.isfile(path):
            return path
    raise FileNotFoundError('the shared zip route is missing')


def shared_zip_module(xbmcvfs):
    import importlib.util
    path = shared_zip_path(xbmcvfs)
    spec = importlib.util.spec_from_file_location('shared_addon_zip', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs

    class Page(xbmcgui.WindowXML):
        def onInit(self):
            self.root = None
            self.root_name = ''
            self.folder = None
            self.items = []
            self.show_places()
            if not unknown_sources_on(xbmc):
                self.setProperty('az.warn', 'true')
                self.setFocusId(CANCEL)

        # --- the two looks ----------------------------------------------------
        def show_places(self):
            self.setProperty('az.mode', 'places')
            self.setProperty('az.title', t(TITLE))
            self.folder = None
            self.folders, self.drives = places()
            self.setProperty('az.folders', str(len(self.folders)))
            for ident, rows in ((FOLDERS, self.folders), (DRIVES, self.drives)):
                control = self.getControl(ident)
                control.reset()
                for n, (name, path, glyph, tint) in enumerate(rows):
                    item = xbmcgui.ListItem(name)
                    for key, value in (('glyph', glyph), ('tint', tint), ('kind', 'folder'), ('pos', place_of(n, len(rows)))):
                        item.setProperty(key, value)
                    control.addItem(item)
            if not self.getProperty('az.warn'):
                self.setFocusId(FOLDERS if self.folders else DRIVES)

        def open_folder(self, path, focus_name=None):
            self.folder = path
            self.setProperty('az.mode', 'files')
            self.setProperty('az.title', os.path.basename(path.rstrip('\\/')) or path)
            self.setProperty('az.crumb', crumb(path, self.root, self.root_name))
            self.items = entries(path)
            control = self.getControl(FILES)
            control.reset()
            focus = 0
            for n, entry in enumerate(self.items):
                item = xbmcgui.ListItem(entry['name'])
                zipped = entry['kind'] == 'zip'
                for key, value in (('glyph', 'file-zipper.png' if zipped else 'folder.png'), ('tint', ORANGE if zipped else BLUE),
                                   ('kind', entry['kind']), ('line', entry.get('line', '')), ('pos', place_of(n, len(self.items)))):
                    item.setProperty(key, value)
                control.addItem(item)
                if entry['name'] == focus_name:
                    focus = n
            self.setFocusId(FILES if self.items else BACK)       # an empty folder: Back is the one thing to press
            if self.items:
                control.selectItem(focus)

        def go_back(self):
            if self.getProperty('az.warn'):
                self.close()
            elif self.folder is None:
                self.close()
            elif self.root and os.path.normcase(os.path.normpath(self.folder)) == os.path.normcase(os.path.normpath(self.root)):
                self.show_places()
            else:
                parent = os.path.dirname(self.folder.rstrip('\\/'))
                if not parent or parent == self.folder:
                    self.show_places()
                else:
                    self.open_folder(parent, os.path.basename(self.folder.rstrip('\\/')))

        # --- presses ---------------------------------------------------------------
        def onClick(self, ident):
            if ident == BACK:
                self.go_back()
            elif ident == CANCEL:
                self.close()
            elif ident == TURN_ON:
                if not turn_on_unknown_sources(xbmc):
                    self.setFocusId(CANCEL)           # No: the warning stays, nothing can be chosen
                    return
                self.clearProperty('az.warn')
                self.setFocusId(FOLDERS if self.folders else DRIVES)
            elif ident in (FOLDERS, DRIVES):
                rows = self.folders if ident == FOLDERS else self.drives
                name, path, _, _ = rows[self.getControl(ident).getSelectedPosition()]
                if not path:
                    picker = __import__('shared').module('file_picker')   # the picker page (board popups-05)
                    picked = picker.browse(1, t('Choose a zip file'), 'files', '.zip', sub=t('Network location')) if picker else xbmcgui.Dialog().browse(1, t('Network location'), 'files', '.zip')
                    if picked and picked.lower().endswith('.zip'):
                        self.install(picked, None)
                    return
                self.root, self.root_name = path, name
                self.open_folder(path)
            elif ident == FILES and self.items:
                position = self.getControl(FILES).getSelectedPosition()
                entry = self.items[position]
                if entry['kind'] == 'folder':
                    self.open_folder(entry['path'])
                else:
                    self.install(entry['path'], position)

        def onAction(self, action):
            if action.getId() in BACK_ACTIONS:
                self.go_back()

        # --- installing ---------------------------------------------------------------
        def install(self, path, position):
            """install_help.py: the shared zip route, with a card for anything it needs or cannot do (board addon-windows-07)."""
            import install_help
            if not unknown_sources_on(xbmc):              # whatever led here, No means nothing is installed
                self.setProperty('az.warn', 'true')
                self.setFocusId(CANCEL)
                return
            shared = shared_zip_module(xbmcvfs)
            row = self.getControl(FILES).getListItem(position) if position is not None else None
            if row is not None:
                row.setProperty('installing', 'true')
            try:
                install_help.run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared, path)
            finally:
                if row is not None:
                    row.setProperty('installing', '')

    shared = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    page = Page('IOSAddonsZip.xml', shared, 'Default', '1080i')
    page.doModal()
    del page

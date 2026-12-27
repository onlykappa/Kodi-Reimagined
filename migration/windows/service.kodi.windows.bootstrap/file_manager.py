"""Settings > File manager on Windows (Version 1.2 Set 2 board 9): RunScript(service.kodi.windows.bootstrap,files).

One simple list at a time instead of Kodi's two side-by-side lists, drawn in the settings page window (IOSSetPage.xml, migration/windows/ui/setpage.py):
the places on the left (This PC, Google Drive, Premiumize, Network folders, the folders the person added), what is inside on the right. The two left buttons
read Choose several and New folder. A folder opens with Enter or Select; Back goes up one folder, then to the places, then closes. Pressing a file offers Play,
Copy to..., Move to..., Rename, Delete and Close; deleting always asks first with Cancel focused. A copy or move runs in the background with a progress line
and says when it is done (board 9 screen 3).

Google Drive and Premiumize open the app's own pages for them: copying to and from them is not offered here (the board: "where it is not, the choice is not
shown"). Files are read and changed only through xbmcvfs, so network folders (smb://, nfs://) work as Kodi already reaches them.
"""
import json
import os
import threading

import set_controls as ui
import set_values
from shared import t

BACK, SECTIONS, CHOOSE, NEW, ITEMS, SOON_BACK = 9001, 9100, 9150, 9160, 9200, 9170
BACK_ACTIONS = (9, 10, 92)
UP, DOWN = 3, 4
BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'
PLACES_FILE = 'file-places.json'
VIDEO = ('.mkv', '.mp4', '.avi', '.mov', '.m4v', '.wmv', '.ts', '.m2ts', '.webm', '.mpg', '.mpeg')
PICTURE = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.heic')
AUDIO = ('.mp3', '.flac', '.m4a', '.aac', '.ogg', '.wav', '.opus')
TEXT = ('.txt', '.nfo', '.srt', '.log', '.xml', '.json', '.ass', '.sub')
CHUNK = 4 * 1024 * 1024


def kind_of(name):
    low = name.lower()
    for words, ends in ((t('Video'), VIDEO), (t('Picture'), PICTURE), (t('Music'), AUDIO), (t('Text'), TEXT)):
        if low.endswith(ends):
            return words
    return t('File')


def size_words(size):
    for unit, step in (('GB', 1e9), ('MB', 1e6), ('KB', 1e3)):
        if size >= step:
            value = size / step
            return '%s %s' % (('%.1f' % value).rstrip('0').rstrip('.') if value < 10 else '%d' % round(value), unit)
    return '%d bytes' % size


def join(folder, name, is_folder=False):
    sep = '\\' if '://' not in folder and os.name == 'nt' else '/'
    path = folder if folder.endswith(('/', '\\')) else folder + sep
    return path + name + (sep if is_folder else '')


def parent_of(path, root):
    """The folder above path, or None at the place's own top."""
    bare = path.rstrip('/\\')
    if bare == root.rstrip('/\\'):
        return None
    cut = max(bare.rfind('/'), bare.rfind('\\'))
    return bare[:cut + 1] if cut > 0 else None


def crumb(place, root, path):
    rest = path[len(root):].strip('/\\').replace('\\', '/')
    return ' › '.join([place] + [part for part in rest.split('/') if part])


def this_pc_folders(home):
    out = []
    for name, label in (('Videos', t('Videos')), ('Pictures', t('Pictures')), ('Downloads', t('Downloads')), ('Music', t('Music')), ('Documents', t('Documents'))):
        path = os.path.join(home, name)
        if os.path.isdir(path):
            out.append((label, path + os.sep))
    if os.name == 'nt':
        import string
        out += [(t('Drive %s:') % letter, '%s:\\' % letter) for letter in string.ascii_uppercase if os.path.isdir('%s:\\' % letter)]
    return out


def leave_p2p(xbmc):
    """A P2P film of ours still on is stopped before a file is played, or Kodi froze (p2p_leave)."""
    try:
        import sys
        import xbmcvfs
        for base in ('special://home', 'special://xbmc'):
            folder = xbmcvfs.translatePath(base + '/addons/service.kodi.ios.bootstrap/resources/lib')
            if os.path.isdir(folder) and folder not in sys.path:
                sys.path.append(folder)
        import p2p_leave
        p2p_leave.first(xbmc)
    except Exception:
        pass


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')

    def added():
        try:
            with open(os.path.join(profile, PLACES_FILE), encoding='utf-8') as handle:
                return [tuple(entry) for entry in json.load(handle)]
        except (OSError, ValueError):
            return []

    def save_added(entries):
        os.makedirs(profile, exist_ok=True)
        with open(os.path.join(profile, PLACES_FILE), 'w', encoding='utf-8') as handle:
            json.dump([list(e) for e in entries], handle)

    def network_sources():
        raw = xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetSources', 'params': {'media': 'files'}}))
        try:
            sources = (json.loads(raw).get('result') or {}).get('sources') or []
        except ValueError:
            sources = []
        own = [(name, path) for name, path in added() if '://' in path]
        return [(s['label'], s['file']) for s in sources if '://' in s.get('file', '') and not s['file'].startswith(('special://', 'plugin://', 'addons://'))] + own

    def listing(path):
        folders, files = xbmcvfs.listdir(path)
        rows = [{'name': f, 'path': join(path, f, True), 'folder': True} for f in sorted(folders, key=str.lower) if not f.startswith('$')]
        for f in sorted(files, key=str.lower):
            full = join(path, f)
            try:
                size = xbmcvfs.Stat(full).st_size()
            except Exception:
                size = 0
            rows.append({'name': f, 'path': full, 'folder': False, 'size': size})
        return rows

    def copy_file(source, target, moving, done):
        """Copy one file in 4 MB blocks with a progress line; delete the source after a move. Runs in its own thread (Carry on in the background)."""
        name = os.path.basename(source.rstrip('/\\'))
        loading = __import__('shared').module('loading')   # Windows: the corner note (board popups-03, screen 4)
        progress = loading.background(xbmcgui) if loading else xbmcgui.DialogProgressBG()
        progress.create(t('Moving') if moving else t('Copying'), name)
        ok = False
        try:
            total = max(1, xbmcvfs.Stat(source).st_size())
            got = 0
            reader, writer = xbmcvfs.File(source), xbmcvfs.File(target, 'w')
            try:
                while True:
                    block = reader.readBytes(CHUNK)
                    if not block:
                        break
                    if not writer.write(block):
                        raise IOError('write')
                    got += len(block)
                    progress.update(int(got * 100 / total), t('Moving') if moving else t('Copying'), name)
            finally:
                reader.close()
                writer.close()
            ok = got == total or total == 1
            if ok and moving:
                xbmcvfs.delete(source)
        except Exception:
            ok = False
        finally:
            progress.close()
        icon = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('icon')
        xbmcgui.Dialog().notification((t('Moved') if moving else t('Copied')) if ok else t("That didn't work"), name, icon, 4000, False)
        done()

    class Files(xbmcgui.WindowXML):
        def onInit(self):
            self.setProperty('sp.level', '›')
            self.setProperty('sp.levelname', t('Choose several'))
            self.setProperty('sp.resetname', t('New folder'))
            self.place, self.root, self.path = None, '', ''
            self.rows = []
            self.fill_places()
            self.open_place(0)
            self.setFocusId(ITEMS if self.rows else SECTIONS)

        # --- places ---------------------------------------------------------------------
        def fill_places(self):
            home = os.path.expanduser('~')
            nets = network_sources()
            self.places = [(t('This PC'), 'pc', this_pc_folders(home)),
                           ('Google Drive', 'drive', BOOT % 'drive_accounts_page'),
                           ('Premiumize', 'premiumize', BOOT % 'reimagined_values,premiumize'),
                           (t('Network folders'), 'net', nets)]
            self.places += [(name, 'folder', path) for name, path in added() if '://' not in path]
            self.places.append((t('Add a folder'), 'add', None))      # no "＋" in front: that glyph is not in the font (beta 2: a missing-glyph box)
            control = self.getControl(SECTIONS)
            control.reset()
            for (name, _, _), pos in zip(self.places, set_values.positions([False] * len(self.places))):
                item = xbmcgui.ListItem(name)
                item.setProperty('pos', pos)
                control.addItem(item)

        def open_place(self, n):
            self.place = n
            sections = self.getControl(SECTIONS)
            for i in range(sections.size()):
                sections.getListItem(i).select(i == n)
            name, kind, data = self.places[n]
            self.root, self.path = '', ''
            if kind in ('pc', 'net'):
                self.show_rows(name, [{'name': label, 'path': path, 'folder': True, 'root': True} for label, path in data],
                               t('Nothing here yet') if data else (t('No network folders yet. Use Add a folder.') if kind == 'net' else t('Nothing here yet')))
            elif kind == 'folder':
                self.open_folder(data, data)
            else:
                self.show_rows(t('File manager'), [], '')

        # --- folders ------------------------------------------------------------------
        def open_folder(self, path, root=None):
            if root is not None:
                self.root = root
            self.path = path
            try:
                rows = listing(path)
            except Exception:
                rows = []
            self.show_rows(crumb(self.places[self.place][0], self.root, path), rows, t('Nothing here yet'))

        def show_rows(self, title, rows, empty):
            self.setProperty('sp.title', title)
            self.rows = rows
            control = self.getControl(ITEMS)
            control.reset()
            if not rows and empty:
                self.setProperty('sp.soon', 'true')
                self.setProperty('sp.soon.title', empty)        # board 9: these words alone, no "Coming soon"
                self.setProperty('sp.soon.line', '')
                return
            self.clearProperty('sp.soon')
            for row, pos in zip(rows, set_values.positions([False] * len(rows))):
                # the row draws its own chevron: "Folder ›" read as two (beta 2); "⋯" is not in the font (a missing-glyph box)
                value = t('Folder') if row['folder'] else '%s · %s' % (kind_of(row['name']), size_words(row.get('size', 0)))
                item = xbmcgui.ListItem(row['name'], value)
                item.setProperty('kind', 'value')
                item.setProperty('pos', pos)
                control.addItem(item)

        def up(self):
            """Back: one folder up, then the place's list, then close."""
            if self.path:
                above = parent_of(self.path, self.root)
                if above:
                    self.open_folder(above)
                else:
                    self.open_place(self.place)
                self.setFocusId(ITEMS if self.rows else SECTIONS)
                return True
            return False

        # --- moving -------------------------------------------------------------------
        def onAction(self, action):
            ident = action.getId()
            if ident in BACK_ACTIONS:
                if not self.up():
                    self.close()
                return
            focus = self.getFocusId()
            if focus == SECTIONS and ident in (UP, DOWN):
                n = self.getControl(SECTIONS).getSelectedPosition()
                if n != self.place and n >= 0 and self.places[n][1] in ('pc', 'net', 'folder'):
                    self.open_place(n)
            elif focus == ITEMS and ident == UP and self.rows:
                n = self.getControl(ITEMS).getSelectedPosition()
                if n == 0 and getattr(self, 'last', -1) == 0:
                    self.setFocusId(BACK)              # Up from the first row reaches Back
                self.last = n
            if focus == ITEMS and ident == DOWN:
                self.last = self.getControl(ITEMS).getSelectedPosition()

        def onClick(self, ident):
            if ident == BACK:
                self.close()
            elif ident == SOON_BACK:
                if not self.up():
                    self.close()
            elif ident == SECTIONS:
                n = self.getControl(SECTIONS).getSelectedPosition()
                kind, data = self.places[n][1], self.places[n][2]
                if kind in ('drive', 'premiumize'):
                    xbmc.executebuiltin(data)
                elif kind == 'add':
                    self.add_folder()
                else:
                    self.open_place(n)
                    self.setFocusId(ITEMS if self.rows else SOON_BACK)
            elif ident == NEW:
                self.new_folder()
            elif ident == CHOOSE:
                self.choose_several()
            elif ident == ITEMS:
                n = self.getControl(ITEMS).getSelectedPosition()
                if 0 <= n < len(self.rows):
                    row = self.rows[n]
                    if row['folder']:
                        self.open_folder(row['path'], row['path'] if row.get('root') else None)
                        self.setFocusId(ITEMS if self.rows else SOON_BACK)
                    else:
                        self.file_actions(row)

        # --- steps ----------------------------------------------------------------------
        def add_folder(self):
            pick = ui.choose(t('Add a folder'), [(t('A folder on this PC'), ''), (t('A network folder'), 'For example smb://server/share')], -1, t('Where is it?'))
            if pick == 0:
                picker = __import__('shared').module('file_picker')   # the picker page (board popups-05)
                path = picker.browse(0, t('Choose a folder'), 'files', sub=t('Add a folder')) if picker else xbmcgui.Dialog().browse(0, t('Choose a folder'), 'files')
            elif pick == 1:
                path = ui.type_text(t('A network folder'), 'smb://', t('The address of the shared folder.'), hint='smb://server/share')
                if path and not path.endswith('/'):
                    path += '/'
            else:
                return
            if not path or path in ('smb://', 'smb:///'):
                return
            name = os.path.basename(path.rstrip('/\\')) or path
            save_added(added() + [(name, path)])
            self.fill_places()
            self.open_place(len(self.places) - 2 if '://' not in path else 3)

        def new_folder(self):
            if not self.path:
                ui.message(t('New folder'), t('Open a folder first, then press New folder to make one inside it.'))
                return
            name = ui.type_text(t('New folder'), '', t('The name of the new folder.'))
            if name:
                xbmcvfs.mkdir(join(self.path, name, True))
                self.open_folder(self.path)

        def file_actions(self, row):
            words = '%s · %s' % (kind_of(row['name']), size_words(row.get('size', 0)))
            actions = [(t('Play'), ''), (t('Copy to…'), ''), (t('Move to…'), ''), (t('Rename'), ''), (t('Delete'), '')]
            pick = ui.choose(row['name'], actions, -1, words)
            if pick == 0:
                self.close()
                if kind_of(row['name']) == t('Picture'):
                    xbmc.executebuiltin('ShowPicture(%s)' % row['path'])
                else:
                    leave_p2p(xbmc)
                    xbmc.Player().play(row['path'])
            elif pick in (1, 2):
                self.copy_or_move([row], pick == 2)
            elif pick == 3:
                name = ui.type_text(t('Rename'), row['name'], t('The new name.'))
                if name and name != row['name']:
                    xbmcvfs.rename(row['path'], join(self.path, name))
                    self.open_folder(self.path)
            elif pick == 4:
                self.delete([row])

        def delete(self, rows):
            title = t('Delete %s?') % (rows[0]['name'] if len(rows) == 1 else t('%d files') % len(rows))
            if ui.ask(title, t('It goes from this PC and cannot be undone.') if '://' not in self.path else t('It goes from that folder and cannot be undone.'),
                      t('Cancel'), t('Delete'), risky=True):
                for row in rows:
                    xbmcvfs.delete(row['path'])
                self.open_folder(self.path)

        def pick_target(self, moving):
            """Copy to... / Move to...: a place, then its folders; Copy here picks the folder."""
            choices = this_pc_folders(os.path.expanduser('~')) + network_sources() + [(n, p) for n, p in added() if '://' not in p]
            pick = ui.choose(t('Move to…') if moving else t('Copy to…'), [(name, '') for name, _ in choices], -1)
            if pick < 0:
                return None
            here = choices[pick][1]
            while True:
                try:
                    folders = sorted(xbmcvfs.listdir(here)[0], key=str.lower)
                except Exception:
                    folders = []
                rows = [(t('Move here') if moving else t('Copy here'), here)] + [(f, '') for f in folders]
                n = ui.choose(t('Move to…') if moving else t('Copy to…'), rows, -1, here)
                if n < 0:
                    return None
                if n == 0:
                    return here
                here = join(here, folders[n - 1], True)

        def copy_or_move(self, rows, moving):
            target = self.pick_target(moving)
            if not target:
                return
            remaining = [len(rows)]

            def done():
                remaining[0] -= 1

            def run():
                for row in rows:
                    copy_file(row['path'], join(target, row['name']), moving, done)
            threading.Thread(target=run, name='kodi-windows-file-copy', daemon=True).start()
            xbmc.sleep(300)
            if moving:
                self.open_folder(self.path)

        def choose_several(self):
            files = [row for row in self.rows if not row['folder']]
            if not files:
                ui.message(t('Choose several'), t('There are no files in this folder to choose.'))
                return
            ticked = ui.tick(t('Choose files'), [(row['name'], '%s · %s' % (kind_of(row['name']), size_words(row.get('size', 0)))) for row in files], set())
            if not ticked:
                return
            chosen = [files[i] for i in sorted(ticked)]
            n = len(chosen)
            pick = ui.choose(t('%d files') % n, [(t('Copy %d') % n, ''), (t('Move %d') % n, ''), (t('Delete %d') % n, '')], -1)
            if pick in (0, 1):
                self.copy_or_move(chosen, pick == 1)
            elif pick == 2:
                self.delete(chosen)

    window = Files('IOSSetPage.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    del window

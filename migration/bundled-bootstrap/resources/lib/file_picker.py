"""The file and folder picker (Version 1.2 board popups-05, approved by the owner 2026-12-23), in place of Kodi's browse box on Windows.

browse(type, heading, shares, mask='', useThumbs=False, treatAsFolder=False, defaultt='', sub='', fallback=None) takes Kodi's
Dialog().browse arguments and returns what it would: the folder (with its closing separator) or the file, or defaultt when closed.
Type 0 and 3 pick a folder, 1 and 2 a file of mask's kinds ('.txt|.md'). On the phone, and on a skin without the page, it is Kodi's box
(fallback, else Dialog().browse with the same arguments).

The first screen is where to look, the File manager's places: Downloads, Videos, Documents, Other drives, Network folders. Back goes up one
folder; from the first screen it closes. Files of the wrong kind are grey and cannot be picked. A folder with nothing to pick says so.
"""
import os
import string
from reimagined_words import t

WINDOW = 'IOSFilePicker.xml'
BACK, LIST = 9840, 9841
ONE, FOLDER, EMPTY = (9861,), (9871, 9872, 9873), (9881, 9882)
MAX_ROWS = 5
BACK_KEYS = (9, 10, 92, 110)
SEP = ' \u203a '
KINDS = {'.txt': 'text', '.text': 'text', '.md': 'text', '.zip': 'zip', '.m3u': 'playlist', '.m3u8': 'playlist', '.xml': 'XML',
         '.jpg': 'picture', '.jpeg': 'picture', '.png': 'picture'}
NETWORK = ('smb://', 'nfs://', 'ftp://', 'ftps://', 'sftp://', 'dav://', 'davs://', 'http://', 'https://', 'upnp://')


def extensions(mask):
    return [m.strip().lower() for m in str(mask or '').split('|') if m.strip().startswith('.')]


def kind_word(mask):
    """'text' for .txt|.md; '' when the kinds differ or are unknown."""
    words = {KINDS.get(m, '') for m in extensions(mask)}
    return words.pop() if len(words) == 1 else ''


def size_text(n):
    if n is None:
        return ''
    if n < 1024 * 1024:
        return '%d KB' % max(1, round(n / 1024.0))
    if n < 1024 ** 3:
        return '%.1f MB' % (n / 1024.0 ** 2)
    return '%.1f GB' % (n / 1024.0 ** 3)


def join(folder, name, is_folder):
    if '://' in folder:
        out = folder.rstrip('/') + '/' + name
        return out + '/' if is_folder else out
    out = os.path.join(folder, name)
    return out + os.sep if is_folder else out


def drives(isdir=os.path.isdir, system=None):
    system = (system or os.environ.get('SystemDrive') or 'C:').upper()
    return ['%s:' % letter for letter in string.ascii_uppercase if '%s:' % letter != system and isdir('%s:\\' % letter)]


def places(home=None, isdir=os.path.isdir, network=(), drive_list=None):
    """The first screen's rows: (label, detail, path or a special key)."""
    home = home or os.path.expanduser('~')
    rows = []
    for name in ('Downloads', 'Videos', 'Documents'):
        folder = os.path.join(home, name)
        if isdir(folder):
            rows.append((t(name), t('On this PC'), folder + os.sep))
    letters = drives(isdir) if drive_list is None else drive_list
    if letters:
        rows.append((t('Other drives'), ', '.join(letters) + t(' and USB sticks'), ':drives'))
    rows.append((t('Network folders'), t('Ones you have added'), ':network'))
    return rows


def network_sources(xbmc=None):
    """The network folders added in Kodi (its own sources list, read through JSON-RPC)."""
    try:
        import json
        if xbmc is None:
            import xbmc
        reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetSources', 'params': {'media': 'files'}})))
        return [(s.get('label') or s['file'], s['file']) for s in reply.get('result', {}).get('sources', []) if str(s.get('file', '')).lower().startswith(NETWORK)]
    except Exception:
        return []


class State(object):
    """Where the picker is and what it shows; no Kodi in here, so it is tested on its own."""

    def __init__(self, want_file, mask='', sub='', listdir=None, stat=None, mkdir=None, home=None, isdir=os.path.isdir, network=None, drive_list=None):
        self.want_file = want_file
        self.exts = extensions(mask)
        self.word = kind_word(mask)
        self.sub = sub
        self.listdir, self.stat, self.mkdir = listdir, stat, mkdir
        self.home, self.isdir, self.network, self.drive_list = home, isdir, network, drive_list
        self.stack = []          # [(crumb, path)]; empty = the places
        self.rows = []
        self.refresh()

    def where(self):
        return self.stack[-1][1] if self.stack else None

    def path_line(self):
        if not self.stack:
            return self.sub
        crumbs = [t('This PC')] + [c for c, _ in self.stack]
        return SEP.join(crumbs)

    def foot(self):
        if not self.want_file and self.stack and not self.where().startswith(':'):
            return 'folder'
        if self.stack and not self.rows:
            return 'empty'
        return 'one'

    def empty_line(self):
        if self.rows:
            return ''
        if self.want_file:
            return t('No %s files here.') % self.word if self.word else t('No files here.')
        return t('No folders here.')

    def refresh(self):
        here = self.where()
        if here is None:
            self.rows = [dict(label=l, detail=d, path=pth, folder=True, dim=False) for l, d, pth in
                         places(self.home, self.isdir, drive_list=self.drive_list)]
            return
        if here == ':drives':
            letters = drives(self.isdir) if self.drive_list is None else self.drive_list
            self.rows = [dict(label=l, detail='', path=l + '\\', folder=True, dim=False) for l in letters]
            return
        if here == ':network':
            nets = self.network() if callable(self.network) else (self.network or [])
            self.rows = [dict(label=l, detail=pth, path=pth if pth.endswith('/') else pth + '/', folder=True, dim=False) for l, pth in nets]
            return
        try:
            dirs, files = self.listdir(here)
        except Exception:
            dirs, files = [], []
        keep = lambda n: n and not n.startswith(('.', '$'))
        rows = [dict(label=d, detail='', path=join(here, d, True), folder=True, dim=False) for d in sorted(filter(keep, dirs), key=str.lower)]
        if self.want_file:
            for name in sorted(filter(keep, files), key=str.lower):
                ok = not self.exts or os.path.splitext(name)[1].lower() in self.exts
                full = join(here, name, False)
                detail = size_text(self.stat(full)) if ok and self.stat else ''
                if not ok:
                    detail = t('Not a %s file') % self.word if self.word else t('Not the right kind of file')
                rows.append(dict(label=name, detail=detail, path=full, folder=False, dim=not ok))
            rows = [r for r in rows if r['folder']] + [r for r in rows if not r['folder'] and not r['dim']] + [r for r in rows if r['dim']]   # grey ones last
            if not any(not r['dim'] for r in rows):
                rows = [r for r in rows if r['folder']] if any(r['folder'] for r in rows) else []
        self.rows = rows

    def open(self, index):
        """A row was pressed: a folder opens (None back), a file of the right kind is the answer, a grey one does nothing."""
        row = self.rows[index]
        if row['dim']:
            return None
        if not row['folder']:
            return row['path']
        self.stack.append((row['label'], row['path']))
        self.refresh()
        return None

    def up(self):
        """Back: one folder up; False when already on the first screen (the picker closes)."""
        if not self.stack:
            return False
        self.stack.pop()
        self.refresh()
        return True

    def new_folder(self, name):
        name = (name or '').strip().strip('\\/')
        here = self.where()
        if not name or not here or here.startswith(':'):
            return False
        path = join(here, name, True)
        if self.mkdir:
            self.mkdir(path)
        self.stack.append((name, path))
        self.refresh()
        return True

    def items(self):
        """The list's rows as (label, detail, properties)."""
        out, n = [], len(self.rows)
        for k, r in enumerate(self.rows):
            edge = 'both' if n == 1 else ('top' if k == 0 else ('bottom' if k == n - 1 else ''))
            out.append((r['label'], r['detail'], {'sep': '1' if k else '', 'edge': edge, 'dim': '1' if r['dim'] else '', 'more': '1' if r['folder'] else ''}))
        return out


def windows(xbmc=None, xbmcvfs=None):
    try:
        if xbmc is None:
            import xbmc
        if not xbmc.getCondVisibility('System.Platform.Windows'):
            return False
        if xbmcvfs is None:
            import xbmcvfs
        return bool(xbmcvfs.exists('special://skin/1080i/' + WINDOW))
    except Exception:
        return False


def browse(type, heading, shares='files', mask='', useThumbs=False, treatAsFolder=False, defaultt='', sub='', fallback=None,
           xbmcgui=None, xbmc=None, xbmcvfs=None, path=None, state=None):
    if not windows(xbmc, xbmcvfs):
        if fallback is not None:
            return fallback()
        if xbmcgui is None:
            import xbmcgui
        return xbmcgui.Dialog().browse(type, heading, shares, mask, useThumbs, treatAsFolder, defaultt)
    if xbmcgui is None:
        import xbmcgui
    if xbmcvfs is None:
        import xbmcvfs
    if path is None:
        import xbmcaddon
        path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    if state is None:
        def stat(full):
            try:
                return xbmcvfs.Stat(full).st_size()
            except Exception:
                return None
        state = State(type in (1, 2), mask, sub, xbmcvfs.listdir, stat, xbmcvfs.mkdirs, network=lambda: network_sources(xbmc))
    answer = {'value': defaultt}

    class Picker(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.show_state()

        def show_state(self):
            self.setProperty('pk.title', heading or '')
            self.setProperty('pk.path', state.path_line())
            self.setProperty('pk.rows', str(min(len(state.rows), MAX_ROWS)))
            self.setProperty('pk.foot', state.foot())
            self.setProperty('pk.empty', state.empty_line())
            box = self.getControl(LIST)
            box.reset()
            for label, detail, props in state.items():
                item = xbmcgui.ListItem(label, detail)
                for key, value in props.items():
                    item.setProperty(key, value)
                box.addItem(item)
            first = {'one': ONE, 'folder': FOLDER, 'empty': EMPTY}[state.foot()][0]
            self.setFocusId(LIST if state.rows else first)

        def done(self, value):
            answer['value'] = value
            self.close()

        def onClick(self, control):
            if control == LIST:
                picked = state.open(self.getControl(LIST).getSelectedPosition())
                if picked:
                    self.done(picked)
                elif picked is None:
                    self.show_state()
            elif control == BACK or control == EMPTY[0]:
                self.back()
            elif control == FOLDER[0]:
                self.done(state.where())
            elif control == FOLDER[1]:
                name = xbmcgui.Dialog().input(t('New folder'))
                if name and state.new_folder(name):
                    self.show_state()
            elif control in (ONE[0], FOLDER[2], EMPTY[1]):
                self.close()

        def back(self):
            if state.up():
                self.show_state()
            else:
                self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.back()

    picker = Picker(WINDOW, path, 'Default', '1080i')
    picker.doModal()
    del picker
    return answer['value']

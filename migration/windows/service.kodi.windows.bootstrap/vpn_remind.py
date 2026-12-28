"""VPN reminder for torrent add-ons (board addon-windows-08, approved by Sir 2026-12-24; both extra buttons kept, 2026-12-27).

Which add-ons: the video add-ons the person installed, never the ones that come with the app. It starts on for those that use a torrent engine (their needs, or their code),
off for every other, and the row on the add-on's page flips it. Where it is on, a few marked lines stand at the start of the add-on's program (vpn_gate.py does the asking);
they are put back after the add-on updates and taken out byte for byte when the reminder is off. Elementum keeps its own, stricter rule. Python 3.8."""
import io
import json
import os
import re
import tokenize
import xml.etree.ElementTree as ElementTree

from shared import t

BEGIN = b'# >>> Kodi Reimagined: VPN reminder (taken out again when it is off for this add-on)'
END = b'# <<< Kodi Reimagined: VPN reminder'
STATE = 'vpn_reminder.json'          # {add-on id: True/False}: what the person chose; without one the add-on's own code decides
ENGINES = ('plugin.video.elementum', 'script.elementum', 'plugin.video.torrest', 'script.module.torrest', 'plugin.video.quasar', 'script.quasar',
           'script.module.libtorrent', 'script.module.torrent2http', 'plugin.video.torrenter', 'script.module.xbmctorrent')      # needs that bring a torrent engine
SIGNS = re.compile(rb'plugin://plugin\.video\.(?:elementum|torrest|quasar|torrenter)|^\s*(?:import|from)\s+(?:libtorrent|torrent2http)\b|acestream://', re.M)
READ_MOST = 8 * 1000 * 1000          # bytes of an add-on's code looked through
FOLDER = re.compile(r'^[\w.\-]+$')


def manifest(folder):
    """-> {'id', 'name', 'library' (the program's path) or '', 'needs', 'icon'} of a video add-on, else None."""
    try:
        root = ElementTree.parse(os.path.join(folder, 'addon.xml')).getroot()
    except (OSError, ElementTree.ParseError):
        return None
    for extension in root.findall('extension'):
        if extension.get('point') != 'xbmc.python.pluginsource':
            continue
        provides = (extension.findtext('provides') or '').split()
        library = extension.get('library') or ''
        path = os.path.normpath(os.path.join(folder, library))
        if 'video' not in provides or not path.startswith(os.path.normpath(folder) + os.sep) or not os.path.isfile(path):
            continue
        icon = os.path.join(folder, 'icon.png')
        for node in root.findall('extension/assets/icon'):
            icon = os.path.join(folder, node.text or 'icon.png')
        return {'id': root.get('id') or '', 'name': root.get('name') or root.get('id') or '', 'library': path,
                'needs': [node.get('addon') or '' for node in root.findall('requires/import')], 'icon': icon if os.path.isfile(icon) else ''}
    return None


def uses_torrents(folder, found):
    """True when the add-on needs a torrent engine, or its own code names one. No list of add-on names."""
    if any(need == engine or need.startswith(engine + '.') for need in found['needs'] for engine in ENGINES):
        return True
    read = 0
    for where, _folders, files in os.walk(folder):
        for name in files:
            if not name.endswith('.py') or read > READ_MOST:
                continue
            try:
                with open(os.path.join(where, name), 'rb') as handle:
                    data = handle.read(READ_MOST)
            except OSError:
                continue
            read += len(data)
            if SIGNS.search(without_block(data)):
                return True
    return False


def block(ident):
    return [BEGIN,
            b'def _kodi_reimagined_vpn():',
            b'    try:',
            b'        import os, runpy, xbmcaddon, xbmcvfs',
            b"        root = xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))",
            b"        return runpy.run_path(os.path.join(root, 'vpn_gate.py'))['allow']('" + ident.encode('ascii') + b"')",
            b'    except Exception:',
            b'        return True',
            b'if not _kodi_reimagined_vpn():',
            b'    raise SystemExit',
            END]


def without_block(data, begin=BEGIN, end=END):
    """The program as it was: the marked lines taken out, every other byte as it is."""
    out, inside = [], False
    for line in data.splitlines(True):
        bare = line.rstrip(b'\r\n')
        if bare.endswith(begin):
            inside = True
            if bare != begin:                    # a byte order mark stood before it
                out.append(bare[:-len(begin)])
        elif inside and bare == end:
            inside = False
        elif not inside:
            out.append(line)
    return data if inside else b''.join(out)     # no end marker: leave the file alone


def with_block(data, ident, added=None, begin=BEGIN, end=END):
    """The program with the lines before its first own statement (after the comments, the docstring and any __future__ import), or None when that cannot be done safely."""
    import ast
    clean = without_block(data, begin, end)
    try:
        encoding = tokenize.detect_encoding(io.BytesIO(clean).readline)[0]
        tree = ast.parse(clean)
    except (SyntaxError, ValueError, LookupError):
        return None
    first = None
    for i, node in enumerate(tree.body):
        doc = i == 0 and isinstance(node, ast.Expr) and isinstance(getattr(node, 'value', None), (ast.Str, getattr(ast, 'Constant', ast.Str)))
        future = isinstance(node, ast.ImportFrom) and node.module == '__future__'
        if not doc and not future:
            first = min([node.lineno] + [d.lineno for d in getattr(node, 'decorator_list', [])])
            break
    if first is None or not encoding:
        return None
    lines = clean.splitlines(True)
    newline = b'\r\n' if lines[0].endswith(b'\r\n') else b'\n'
    head, tail = b''.join(lines[:first - 1]), b''.join(lines[first - 1:])
    mark = b''
    if not head and tail.startswith(b'\xef\xbb\xbf'):
        mark, tail = tail[:3], tail[3:]
    out = head + mark + newline.join(added or block(ident)) + newline + tail
    try:
        compile(out, 'addon', 'exec')
    except (SyntaxError, ValueError):
        return None
    return out if without_block(out, begin, end) == clean else None


def own_addons(addons_dir, shipped=()):
    """{id: manifest + 'folder'} of the video add-ons the person installed: nothing that came with the app."""
    import addons_data
    out = {}
    try:
        names = os.listdir(addons_dir)
    except OSError:
        return out
    for name in names:
        if not FOLDER.match(name) or addons_data.is_part(name, set(shipped)):
            continue
        folder = os.path.join(addons_dir, name)
        found = manifest(folder)
        if found and found['id'] == name:
            out[name] = dict(found, folder=folder)
    return out


class Reminders(object):
    def __init__(self, addons_dir, state_dir, shipped=(), log=lambda text: None):
        self.addons_dir, self.state_dir, self.shipped, self.log = addons_dir, state_dir, set(shipped), log

    def chosen(self):
        try:
            with open(os.path.join(self.state_dir, STATE), encoding='utf-8') as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def choose(self, ident, on):
        data = dict(self.chosen(), **{ident: bool(on)})
        path = os.path.join(self.state_dir, STATE)
        os.makedirs(self.state_dir, exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump(data, handle, sort_keys=True)
        os.replace(path + '.tmp', path)
        self.sync(only=ident)

    def one(self, ident):
        return own_addons(self.addons_dir, self.shipped).get(ident)

    def on(self, ident, found=None):
        """-> True / False, or None when the reminder has nothing to do with this add-on (no row on its page)."""
        found = found or self.one(ident)
        if not found:
            return None
        chosen = self.chosen().get(ident)
        return bool(chosen) if chosen is not None else uses_torrents(found['folder'], found)

    def sync(self, only=None):
        """Puts the lines where the reminder is on and takes them out where it is off. -> the ids whose program changed."""
        changed = []
        for ident, found in own_addons(self.addons_dir, self.shipped).items():
            if only and ident != only:
                continue
            try:
                with open(found['library'], 'rb') as handle:
                    data = handle.read()
                want = with_block(data, ident) if self.on(ident, found) else without_block(data)
                if want is None:
                    self.log('vpn reminder: the program of %s could not take it' % ident)
                    continue
                if want == data:
                    continue
                with open(found['library'] + '.kr', 'wb') as handle:
                    handle.write(want)
                os.replace(found['library'] + '.kr', found['library'])
                changed.append(ident)
            except OSError as error:
                self.log('vpn reminder: %s not written (%s)' % (ident, type(error).__name__))
        return changed

    def signature(self):
        """Changes when an add-on is added, updated or removed, or a choice is made: stat calls only."""
        out = []
        for path in [os.path.join(self.state_dir, STATE)]:
            out.append(_stamp(path))
        try:
            names = sorted(os.listdir(self.addons_dir))
        except OSError:
            names = []
        for name in names:
            out.append((name, _stamp(os.path.join(self.addons_dir, name, 'addon.xml'))))
        return out


def _stamp(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


def watch(monitor, reminders, every=15):
    """One thread for the life of Kodi: at the start, and whenever the add-ons on the disk change."""
    last = None
    while not monitor.abortRequested():
        now = reminders.signature()
        if now != last:
            reminders.sync()
            last = now
        if monitor.waitForAbort(every):
            return


# The cards, in the words of the board (addon-windows-08, screens 1 to 3)

def first_card(name, picture='', torrents=True):
    """torrents False: an add-on with no torrents whose reminder was switched on by hand; the torrent sentence would be untrue (board addon-windows-08b)."""
    body = (t("%s gets its videos from other people's computers (torrents). They can see your home address, and no VPN seems to be on.") if torrents else
            t('%s plays videos over the internet. Your internet provider can see which sites it uses, and no VPN seems to be on.'))
    return {'title': t('Use a VPN with %s?') % name, 'body': body % name,
            'buttons': [t('Turn on my VPN first'), t('Stream directly anyway')], 'link': t("Don't ask again for %s") % name, 'stack': True,
            'rows': [], 'foot': '', 'tile': 'addon', 'letter': name[:1], 'picture': picture}


def waiting_card(still=False):
    line = t('Still not seen. Turn it on, then press Check again.') if still else t('Not seen yet')
    return {'title': t('Turn on your VPN app, then come back'), 'body': t('Kodi cannot turn your VPN on for you. When it is on, press Check again.'),
            'buttons': [t('Check again'), t('Close')], 'rows': [(t('Your VPN'), line, 'VPN', '')], 'foot': '', 'tile': 'vpnoff', 'letter': ''}


def found_card(playing=False):
    return {'title': t('A VPN seems to be on'), 'body': t('Opening your video...') if playing else t('Carrying on...'), 'buttons': [], 'rows': [], 'foot': '',
            'tile': 'vpnok', 'letter': ''}


def flow(env, name, picture='', playing=False, torrents=True):
    """-> 'go' or 'stop'. env: ask(card) -> the button's place or None for Back, show(card, seconds), vpn_on(), never_again()."""
    first = env.ask(first_card(name, picture, torrents))
    if first == 1:
        return 'go'                       # this one video
    if first == 2:
        env.never_again()
        return 'go'
    if first != 0:
        return 'stop'
    still = False
    while env.ask(waiting_card(still)) == 0:
        if env.vpn_on():
            env.show(found_card(playing), 2)
            return 'go'
        still = True
    return 'stop'


def reminders(xbmcvfs, log=lambda text: None):
    import addons_data
    profile = xbmcvfs.translatePath('special://profile/')
    return Reminders(os.path.join(xbmcvfs.translatePath('special://home/'), 'addons'), os.path.join(profile, 'addon_data', 'service.kodi.windows.bootstrap'),
                     addons_data.shipped(), log)


class Card(object):
    """flow()'s env in Kodi: the install help card's window."""

    def __init__(self, xbmc, xbmcgui, xbmcaddon, book, ident):
        import install_card
        self.xbmc, self.book, self.ident = xbmc, book, ident
        path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
        self.window = lambda: install_card.window(xbmc, xbmcgui, path)

    def ask(self, spec):
        return self.window().ask(spec)

    def show(self, spec, seconds):
        window = self.window()
        window.spec = spec
        window.show()
        self.xbmc.Monitor().waitForAbort(seconds)
        window.close()

    def vpn_on(self):
        import vpn_gate
        try:
            return vpn_gate.vpn_seen()
        except Exception as error:
            self.xbmc.log('Kodi Windows vpn reminder: adapters not read (%s)' % type(error).__name__, self.xbmc.LOGWARNING)
            return False

    def never_again(self):
        self.book.choose(self.ident, False)


def run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, words):
    """RunScript(service.kodi.windows.bootstrap, vpn_gate, id, token, play|list): the card an add-on's program is waiting on. words: what follows 'vpn_gate'."""
    import vpn_gate
    if len(words) < 2 or not FOLDER.match(words[0]) or not words[1].isdigit():
        return
    ident, token, playing = words[0], words[1], words[2:] == ['play']
    home = xbmcgui.Window(10000)
    home.setProperty(vpn_gate.OPEN + token, '1')
    answer = 'go'                          # if the card cannot be shown, the add-on carries on
    try:
        book = reminders(xbmcvfs, lambda text: xbmc.log('Kodi Windows ' + text, xbmc.LOGINFO))
        found = book.one(ident)
        if found:
            answer = flow(Card(xbmc, xbmcgui, xbmcaddon, book, ident), found['name'], found['icon'], playing, uses_torrents(found['folder'], found))
    except Exception as error:
        xbmc.log('Kodi Windows vpn reminder card failed: ' + type(error).__name__, xbmc.LOGWARNING)
    finally:
        home.setProperty(vpn_gate.ANSWER + token, answer)


def row(xbmcgui, book, ident):
    """The add-on page's VPN reminder row: what it says, or nothing on a page that has none."""
    home = xbmcgui.Window(10000)
    found = book.one(ident) if FOLDER.match(ident) else None
    on = book.on(ident, found) if found else None
    if on is None:
        home.clearProperty('kr.vr.on')
        home.clearProperty('kr.vr.sub')
        return
    home.setProperty('kr.vr.sub', (t('Ask before %s plays without a VPN.') if on else t('%s plays without asking.')) % found['name'])
    home.setProperty('kr.vr.on', 'yes' if on else 'no')


def flip(xbmcgui, book, ident):
    """The row pressed."""
    on = book.on(ident) if FOLDER.match(ident) else None
    if on is not None:
        book.choose(ident, not on)
    row(xbmcgui, book, ident)

"""An add-on from a zip file, with help when it needs more (board addon-windows-07). flow() decides and is host-tested with a stand-in for Kodi
(scripts/test_install_help.py); Kodi (below) is the real one. Nothing is fetched from a new place before the person says so, and only from the place the add-on's
own lines name. Python 3.8."""
import glob
import os
import shutil
import sqlite3
import tempfile
import zipfile

import install_cards as cards
import install_reason as why

INSTALLED, CLOSED, ANOTHER, STOPPED = 'installed', 'closed', 'another', 'stopped'
BUILT_IN = ('xbmc.', 'kodi.')


def requirements(path, folder):
    """(the zip's addon.xml bytes, [(id, minimum version)] it cannot do without)."""
    with zipfile.ZipFile(path) as z:
        entry = z.getinfo('%s/addon.xml' % folder)
        data = z.read(entry) if entry.file_size <= why.XML_LIMIT else b''
    root = why.parsed(data)
    needs = [] if root is None else [(i.get('addon'), i.get('version') or '') for i in root.findall('requires/import') if i.get('addon') and i.get('optional') != 'true']
    return data, needs


def newer(asked, have):
    number = lambda v: [int(n) for n in v.split('.') if n.isdigit()]
    return bool(asked and have) and number(asked) > number(have)


def from_repositories(database_folder, ids):
    """{id: repository id} for those of `ids` that a repository the person has offers (Kodi's own add-on database, read only)."""
    found = sorted(glob.glob(os.path.join(database_folder, 'Addons*.db')))
    if not found or not ids:
        return {}
    try:
        base = sqlite3.connect(found[-1])
        try:
            rows = base.execute('select a.addonID, r.addonID from addons a join addonlinkrepo l on l.idAddon = a.id join repo r on r.id = l.idRepo '
                                'where a.addonID in (%s)' % ','.join('?' * len(ids)), list(ids)).fetchall()
        finally:
            base.close()
    except sqlite3.Error:
        return {}
    return dict(rows)


def shown_name(env, ident, asking=''):
    """The words for a part on a card: Kodi's own name for it when it knows one; "<name> Repository" for the repository of the add-on being installed; else its id."""
    if asking and ident.lower() == 'repository.%s' % asking.lower():
        return '%s Repository' % asking
    return env.name_of(ident)


def flow(env, path, inspect):
    """One press on a zip. env: the stand-in below lists what it must do. Returns INSTALLED, STOPPED, CLOSED, or ANOTHER (choose a different file)."""
    info = inspect(path)
    if not info.get('ok'):
        return ANOTHER if env.ask(cards.damaged()) == 0 else CLOSED
    name = info['name']
    data, needs = requirements(path, info['folder'])
    for ident, version in needs:
        if ident == 'xbmc.python' and newer(version, env.python_version()):
            env.ask(cards.other_kodi(name, asked=version, have=env.python_version()))
            return CLOSED
    have = env.installed()
    lacking = [(i, v) for i, v in needs if not i.startswith(BUILT_IN) and i not in have]
    offered = env.offered([i for i, _ in lacking])
    automatic = [(i, env.name_of(offered[i])) for i, _ in lacking if i in offered]
    new = [(i, v) for i, v in lacking if i not in offered]
    added = []
    if new:
        site = why.proven_site(data)
        urls = {}
        if site:
            try:
                urls = {i: env.locate(site[0], i, v) for i, v in new}
            except OSError:
                if env.ask(cards.no_internet(name)) == 0:
                    return flow(env, path, inspect)
                return CLOSED
        if all(urls.get(i) for i, _ in new):
            present = [shown_name(env, i) for i, _ in needs if i in have and not i.startswith(BUILT_IN)]
            if env.ask(cards.needs(name, [(shown_name(env, i, name), site[1]) for i, _ in new], [(shown_name(env, i), r) for i, r in automatic], present)) != 0:
                return CLOSED
            names = [shown_name(env, i, name) for i, _ in new] + [name]
            for step, (ident, version) in enumerate(new, 1):
                env.progress(cards.working(step, names))
                part = env.download(urls[ident], ident, version)
                if part is None:
                    env.ask(cards.damaged(name, added))
                    return CLOSED
                outcome = _put(env, part, inspect(part), name, added)
                if outcome:
                    return outcome
                added.append(shown_name(env, ident, name))
            env.progress(cards.working(len(names), names))
        else:
            ident, version = new[0]
            if env.ask(cards.not_found(name, shown_name(env, ident, name), site[1] if site else '')) != 0:
                return CLOSED
            chosen = env.pick_zip()
            if not chosen:
                return CLOSED
            part = inspect(chosen)
            if not part.get('ok') or part.get('id') != ident:
                return ANOTHER if env.ask(cards.damaged(name)) == 0 else CLOSED
            outcome = _put(env, chosen, part, name, added)
            if outcome:
                return outcome
            return flow(env, path, inspect)          # the first install carries on by itself
    elif lacking:
        env.progress(cards.working(1, [name]))
    outcome = _put(env, path, info, name, added)
    if outcome:
        return outcome
    if added or automatic:
        if env.ask(cards.done(name, added + [shown_name(env, i) for i, _ in automatic], env.can_open(info))) == 0 and env.can_open(info):
            env.open(info['id'])
    else:
        env.installed_note(info)
    return INSTALLED


def _put(env, path, info, name, added):
    """Install one zip, with one retry by itself. None when it is in; else how it ended, after its card."""
    for _ in (1, 2):
        ok, _reason = env.install(path, info)
        if ok:
            return None
        if ok is None:
            env.ask(cards.stopped(name, added))
            return STOPPED
    kind = why.download_reason(env.free_bytes(), env.reachable())
    if kind == why.NO_SPACE:
        spec = cards.no_space(name, why.DISK_FLOOR // 2 ** 20, env.free_bytes() // 2 ** 20, env.drive(), added)
    elif kind == why.NO_NET:
        spec = cards.no_internet(name, added)
    else:
        spec = cards.failed(name, added)
    if env.ask(spec) == 0:
        return _put(env, path, info, name, added)
    return CLOSED


def keeping_the_old(addons, folder, install, log, rmtree=shutil.rmtree, copytree=shutil.copytree):
    """Run install() for a zip. When the add-on was installed already and the install does not succeed, it is put back as it was: the shared route writes over it
    and removes the folder on failure. The copy stays on disk, and its path is logged, when it cannot be put back."""
    target = os.path.join(addons, folder)
    if not os.path.isdir(target):
        return install()
    spare = tempfile.mkdtemp(prefix='kr-old-', dir=os.path.dirname(os.path.normpath(addons)))
    old = os.path.join(spare, folder)
    copytree(target, old)
    done = False
    try:
        result = install()
        done = bool(result[0])
        return result
    finally:
        if not done:
            try:
                if os.path.isdir(target):
                    rmtree(target)
                copytree(old, target)
                done = True
            except OSError:
                log('the old copy of %s could not be put back; it is kept in %s' % (folder, old))
        if done:
            shutil.rmtree(spare, ignore_errors=True)


OPENABLE = ('Video add-on', 'Music add-on', 'Picture add-on', 'Program add-on')


class Kodi:
    """The real Kodi for flow(). shared: the shared zip route (addon_zip.py, also the iPhone's; only its install() and zip_install are used)."""

    def __init__(self, xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared):
        import addons_data
        import install_card
        self.xbmc, self.xbmcgui, self.xbmcvfs, self.shared, self.data = xbmc, xbmcgui, xbmcvfs, shared, addons_data
        self.path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
        self.window = lambda: install_card.window(xbmc, xbmcgui, self.path)
        self.steps = None                 # the card on screen while something installs (screen 3)
        self.folder = tempfile.mkdtemp(prefix='kr-part-')

    def close(self):
        self._done_steps()
        shutil.rmtree(self.folder, ignore_errors=True)

    def _done_steps(self):
        if self.steps is not None:
            self.steps.close()
            self.steps = None

    def ask(self, spec):
        self._done_steps()
        return self.window().ask(spec)

    def progress(self, spec):
        if self.steps is None:
            self.steps = self.window()
            self.steps.spec = spec
            self.steps.show()
        else:
            self.steps.fill(spec)

    def stopped(self):
        return (self.steps is not None and self.steps.chosen is not None) or self.xbmc.Monitor().abortRequested()

    def installed(self):
        return self.shared.installed_ids(self.xbmc)

    def offered(self, ids):
        return from_repositories(self.xbmcvfs.translatePath('special://database/'), ids)

    def _details(self, ident, field):
        answer = self.data.rpc(self.xbmc, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': [field]})
        return (answer.get('addon') or {}).get(field) or ''

    def name_of(self, ident):
        return self._details(ident, 'name') or ident

    def python_version(self):
        return self._details('xbmc.python', 'version')

    def locate(self, address, part, minimum):
        import install_fetch
        return install_fetch.locate(address, part, minimum)

    def download(self, url, part, minimum):
        import install_fetch
        try:
            return install_fetch.download(url, part, self.folder, self.shared.zip_install.inspect, minimum)
        except (OSError, ValueError):
            return None

    def pick_zip(self):
        picker = __import__('shared').module('file_picker')      # the picker page (board popups-05)
        picked = (picker.browse(1, 'Choose a zip file', 'files', '.zip') if picker
                  else self.xbmcgui.Dialog().browse(1, 'Choose a zip file', 'files', '.zip'))
        return picked if picked and picked.lower().endswith('.zip') else None

    def install(self, path, info):
        kodi = self

        class Bar:      # the shared route asks for Kodi's progress box; the card is already up
            def create(self, *args):
                pass

            def update(self, *args):
                pass

            def iscanceled(self):
                return kodi.stopped()

            def close(self):
                pass

        gui = type('CardGui', (), {'DialogProgress': Bar})
        addons = self.xbmcvfs.translatePath('special://home/addons/')
        ok, reason = keeping_the_old(addons, info['folder'], lambda: self.shared.install(self.xbmc, gui, self.xbmcvfs, path, info),
                                     lambda words: self.xbmc.log('Kodi Windows install help: %s' % words, self.xbmc.LOGWARNING))
        if not ok:
            self.xbmc.executebuiltin('UpdateLocalAddons')
        if self.stopped():
            self.steps = None
        return ok, reason

    def free_bytes(self):
        return shutil.disk_usage(self.xbmcvfs.translatePath('special://home/')).free

    def reachable(self):
        import socket
        try:
            socket.create_connection(('api.github.com', 443), 5).close()
            return True
        except OSError:
            return False

    def drive(self):
        return os.path.splitdrive(self.xbmcvfs.translatePath('special://home/'))[0] or 'this PC'

    def can_open(self, info):
        return info.get('kind') in OPENABLE

    def open(self, ident):
        self.xbmc.executebuiltin('RunAddon(%s)' % ident)

    def installed_note(self, info):
        icon = os.path.join(self.xbmcvfs.translatePath('special://home/addons/'), info['folder'], 'icon.png')
        self.xbmcgui.Dialog().notification(info['name'], 'Installed and turned on', icon if os.path.isfile(icon) else self.xbmcgui.NOTIFICATION_INFO, 4000)


def run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared, path):
    env = Kodi(xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared)
    try:
        return flow(env, path, shared.zip_install.inspect)
    except Exception as error:      # never a silent failure: card H
        xbmc.log('Kodi Windows install help: %s' % type(error).__name__, xbmc.LOGWARNING)
        env.ask(cards.failed('The add-on'))
        return CLOSED
    finally:
        env.close()

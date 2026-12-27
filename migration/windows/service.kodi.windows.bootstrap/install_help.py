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
import install_fetch
import install_reason as why
from shared import t

INSTALLED, CLOSED, ANOTHER, STOPPED = 'installed', 'closed', 'another', 'stopped'
KEPT = 'kept'                     # an install failed and the earlier copy could not be put back: it is kept on disk
FULL = 'full'                     # no room even for the spare copy of the installed add-on: nothing was touched
DEP_WAIT = 180                    # seconds each part from a repository may take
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


def python_range(path, xbmc=None):
    """(version, backwards-compatibility abi) of Kodi's xbmc.python; ('', '') when it cannot be read, and then nothing is refused."""
    try:
        with open(path, 'rb') as file:
            root = why.parsed(file.read(why.XML_LIMIT))
    except OSError:
        root = None
    if root is None:
        return '', ''
    older = root.find('backwards-compatibility')
    return root.get('version') or '', (older.get('abi') if older is not None else '') or ''


def from_repositories(database_folder, needs):
    """{id: repository id} for those of `needs` [(id, minimum version)] that a repository the person has offers in a new enough version (Kodi's own add-on database,
    read only)."""
    minimum = dict(needs)
    ids = list(minimum)
    found = sorted(glob.glob(os.path.join(database_folder, 'Addons*.db')))
    if not found or not ids:
        return {}
    try:
        base = sqlite3.connect(found[-1])
        try:
            rows = base.execute('select a.addonID, r.addonID, a.version from addons a join addonlinkrepo l on l.idAddon = a.id join repo r on r.id = l.idRepo '
                                'where a.addonID in (%s)' % ','.join('?' * len(ids)), list(ids)).fetchall()
        finally:
            base.close()
    except sqlite3.Error:
        return {}
    return {ident: repository for ident, repository, version in rows if install_fetch.meets(version or '', minimum[ident])}


def repository_name(database_folder, ident):
    """The name a repository gives an add-on that is not installed yet (Kodi's database, read only), else ''."""
    found = sorted(glob.glob(os.path.join(database_folder, 'Addons*.db')))
    if not found:
        return ''
    try:
        base = sqlite3.connect(found[-1])
        try:
            row = base.execute('select name from addons where addonID = ? order by id desc', (ident,)).fetchone()
        finally:
            base.close()
    except sqlite3.Error:
        return ''
    return (row[0] or '') if row else ''


def install_from_repository(xbmc, ident, name):
    """Kodi's InstallAddon, without its "Add-on required, download it?" box on top of ours: the person has already said yes (pressed Install, or chose the file). Only that
    box is answered: the yes/no one that names this add-on, in the seconds after we asked for it."""
    xbmc.executebuiltin('InstallAddon(%s)' % ident)
    for _ in range(50):
        if xbmc.getCondVisibility('Window.IsActive(yesnodialog)') and name and name in xbmc.getInfoLabel('Control.GetLabel(9)'):
            xbmc.executebuiltin('SendClick(10100,11)')
            return
        if xbmc.getCondVisibility('System.HasAddon(%s)' % ident):
            return
        xbmc.sleep(100)


def shown_name(env, ident, asking=''):
    """The words for a part on a card: Kodi's own name for it when it knows one; "<name> Repository" for the repository of the add-on being installed; else its id."""
    if asking and ident.lower() == 'repository.%s' % asking.lower():
        return '%s Repository' % asking
    return env.name_of(ident)


def lacking_of(needs, have):
    """Those of `needs` [(id, minimum version)] that are not there or are older than asked. have: {id: (version, enabled)}."""
    return [(i, v) for i, v in needs if not i.startswith(BUILT_IN) and (i not in have or not install_fetch.meets(have[i][0], v))]


def short_of(env, needs):
    """What a fetched or chosen part itself needs that nothing can give: (id, True when an older one is there), else None. One level, no further."""
    have = env.installed()
    lacking = lacking_of(needs, have)
    offered = env.offered(lacking)
    for ident, _version in lacking:
        if ident in have or ident not in offered:
            return ident, ident in have
    return None


def flow(env, path, inspect, before=()):
    """One press on a zip. before: names already added for it (a part chosen by hand). env: the stand-in in the tests lists what it must do. Returns INSTALLED, STOPPED, CLOSED, or ANOTHER (choose a different file)."""
    def check(file):      # a zip that would unpack to something huge is refused before anything reads it
        return inspect(file) if install_fetch.reasonable(file) else {'ok': False}

    info = check(path)
    if not info.get('ok'):
        return ANOTHER if env.ask(cards.damaged()) == 0 else CLOSED
    name = info['name']
    env.about(path, info)                           # its picture stands at the top of the cards
    data, needs = requirements(path, info['folder'])
    newest, oldest = env.python_version()           # what this Kodi runs: add-ons made for more, or for less, are refused by Kodi
    for ident, version in needs:
        if ident == 'xbmc.python' and (newer(version, newest) or newer(oldest, version)):
            env.ask(cards.other_kodi(name, asked=version, have=newest if newer(version, newest) else oldest))
            return CLOSED
    have = env.installed()
    lacking = lacking_of(needs, have)
    asleep = [i for i, v in needs if i in have and not have[i][1] and (i, v) not in lacking]      # there, but turned off
    offered = env.offered(lacking)
    for ident, _version in lacking:
        if ident in have and ident in offered:      # Kodi will not replace an installed add-on on request
            env.ask(cards.too_old(name, shown_name(env, ident, name)))
            return CLOSED
    automatic = [(i, env.name_of(offered[i])) for i, _ in lacking if i in offered]
    new = [(i, v) for i, v in lacking if i not in offered]
    added, urls, site = list(before), {}, None
    if new:
        site = why.proven_site(data)
        if site:
            while True:
                try:
                    urls = {i: env.locate(site[0], i, v) for i, v in new}
                    break
                except OSError:
                    if env.ask(cards.no_internet(name)) != 0:
                        return CLOSED
        if not all(urls.get(i) for i, _ in new):
            return _by_hand(env, path, inspect, check, name, new[0], site)
        present = [shown_name(env, i) for i, v in needs if i in have and (i, v) not in lacking and not i.startswith(BUILT_IN)]
        if env.ask(cards.needs(name, [(shown_name(env, i, name), site[1]) for i, _ in new], [(shown_name(env, i), r) for i, r in automatic], present)) != 0:
            return CLOSED

    outcome, done = None, False
    for ident in asleep:
        env.enable(ident, True)
    try:
        names = list(before) + [shown_name(env, i, name) for i, _ in new] + [name]
        for step, (ident, version) in enumerate(new, len(before) + 1):
            env.progress(cards.working(step, names))
            outcome, part = _fetch(env, check, urls[ident], ident, version, name, added)
            if not outcome:
                short = short_of(env, requirements(part, check(part)['folder'])[1])
                if short:
                    env.ask(cards.also_needs(name, shown_name(env, short[0]), added, short[1]))
                    outcome = CLOSED
                else:
                    outcome = _put(env, part, check(part), name, added)
            if outcome:
                return outcome
            added.append(shown_name(env, ident, name))
        if new or lacking or before:
            env.progress(cards.working(len(names), names))
        outcome = _put(env, path, info, name, added)
        if outcome:
            return outcome
        done = True
    finally:
        if not done and not added:      # "Nothing was changed" stays true
            for ident in asleep:
                env.enable(ident, False)
    extra = added + [shown_name(env, i) for i, _ in automatic] + [shown_name(env, i) for i in asleep]
    nameless = getattr(env, 'nameless', lambda: [])()
    if nameless:                                 # no Open: it would show menus without names
        env.later(nameless)
        if not env.quiet and env.ask(cards.restart(name, info['id'] in have)) == 0:
            env.restart()
        return INSTALLED
    if extra:
        if env.ask(cards.done(name, extra, env.can_open(info))) == 0 and env.can_open(info):
            env.open(info['id'])
    else:
        env.installed_note(info)
    return INSTALLED


def _fetch(env, check, url, ident, version, name, added):
    """(None, path) once the part is here; else (how it ended, None), after its card."""
    while True:
        try:
            part = env.download(url, ident, version)
            lost = False
        except OSError:
            part, lost = None, True
        if env.stopped():
            if env.ask(cards.stopped(name, added)) != 0:
                return STOPPED, None
            env.again()
            continue
        if part:
            return None, part
        kind = why.download_reason(env.free_bytes(), env.reachable()) if lost else why.OTHER
        if kind == why.NO_SPACE:
            spec = cards.no_space(name, why.DISK_FLOOR // 2 ** 20, env.free_bytes() // 2 ** 20, env.drive(), added)
        elif kind == why.NO_NET:
            spec = cards.no_internet(name, added)
        else:                           # it came, and it is not what it should be
            spec = cards.failed(name, added)
        if env.ask(spec) != 0:
            return CLOSED, None


def _by_hand(env, path, inspect, check, name, need, site):
    """Screen 5: the part cannot be found, so the person chooses its file; then the first install carries on."""
    ident, version = need
    if env.ask(cards.not_found(name, shown_name(env, ident, name), site[1] if site else '')) != 0:
        return CLOSED
    while True:
        chosen = env.pick_zip()
        if not chosen:
            return CLOSED
        part = check(chosen)
        if part.get('ok') and part.get('id') == ident and install_fetch.meets(part.get('version', ''), version):
            break
        if env.ask(cards.damaged(name)) != 0:
            return CLOSED
    short = short_of(env, requirements(chosen, part['folder'])[1])
    if short:
        env.ask(cards.also_needs(name, shown_name(env, short[0]), (), short[1]))
        return CLOSED
    label = shown_name(env, ident, name)
    env.progress(cards.working(1, [label, name]))
    return _put(env, chosen, part, name, []) or flow(env, path, inspect, (label,))


def _put(env, path, info, name, added):
    """Install one zip, with one retry by itself. None when it is in; else how it ended, after its card."""
    had = info.get('id') in env.installed()      # an update: the cards say the old version is still there
    while True:
        for _ in (1, 2):
            ok, _reason = env.install(path, info)
            if ok is True:
                return None
            if ok in (KEPT, FULL) or ok is None:
                break
        if ok == KEPT:
            env.ask(cards.earlier_kept(name))
            return CLOSED
        if ok is None:
            if env.ask(cards.stopped(name, added, had)) != 0:
                return STOPPED
            env.again()
            continue
        kind = why.download_reason(env.free_bytes(), env.reachable())
        if kind == why.NO_SPACE:      # the space card only when space really is short (a held file also stops the spare copy)
            spec = cards.no_space(name, why.DISK_FLOOR // 2 ** 20, env.free_bytes() // 2 ** 20, env.drive(), added)
        elif kind == why.NO_NET and ok != FULL:
            spec = cards.no_internet(name, added, had)
        else:
            spec = cards.failed(name, added, had)
        if env.ask(spec) != 0:
            return CLOSED


def picture(path, folder, into):
    """The zip's own icon, written to `into`; '' when it has none."""
    try:
        with zipfile.ZipFile(path) as z:
            root = why.parsed(z.read('%s/addon.xml' % folder))
            named = root.findtext('.//assets/icon') if root is not None else ''
            for entry in ((named or '').strip(), 'icon.png'):
                member = '%s/%s' % (folder, entry)
                if entry and member in z.namelist() and z.getinfo(member).file_size <= 4 * 2 ** 20:
                    target = os.path.join(into, 'icon' + os.path.splitext(entry)[1].lower())
                    with open(target, 'wb') as out:
                        out.write(z.read(member))
                    return target
    except (OSError, KeyError, zipfile.BadZipFile):
        pass
    return ''


def _beside(addons, prefix):
    return tempfile.mkdtemp(prefix=prefix, dir=os.path.dirname(os.path.normpath(addons)))


def _discard(spare):
    """A spare copy that is no longer needed. Marked and renamed before it is removed, so a removal cut short is never read as a copy to bring back."""
    gone = spare.replace('kr-old-', 'kr-gone-')
    try:
        open(os.path.join(spare, 'done'), 'w').close()
        os.rename(spare, gone)
    except OSError:
        gone = spare
    shutil.rmtree(gone, ignore_errors=True)


def tidy(addons, rename=os.rename):
    """At the service's start, before any install can begin: what a quit or a power cut left beside the add-ons folder. A spare copy not marked done comes back in
    place of whatever is there (that install never finished). Folders move by renaming only, so an add-on is whole or not there. Returns the ids brought back."""
    home, back = os.path.dirname(os.path.normpath(addons)), []
    try:
        names = os.listdir(home)
    except OSError:
        return back
    for name in names:
        left = os.path.join(home, name)
        try:
            if name.startswith('kr-old-') and not os.path.exists(os.path.join(left, 'done')):
                bad = os.path.join(left, 'bad')
                for folder in os.listdir(left):
                    if folder in ('copying', 'bad'):      # a copy that was never finished: the add-on was not touched yet
                        continue
                    target = os.path.join(addons, folder)
                    if os.path.isdir(target):
                        shutil.rmtree(bad, ignore_errors=True)
                        rename(target, bad)
                    rename(os.path.join(left, folder), target)
                    back.append(folder)
            elif name.startswith('kr-install-'):
                old = os.path.join(left, 'old')
                if os.path.isdir(old):
                    with open(os.path.join(old, 'addon.xml'), 'rb') as file:
                        ident = why.parsed(file.read(why.XML_LIMIT)).get('id')
                    if ident and not os.path.isdir(os.path.join(addons, ident)):
                        rename(old, os.path.join(addons, ident))
                        back.append(ident)
            elif not name.startswith(('kr-old-', 'kr-gone-')):
                continue
        except (OSError, AttributeError):
            continue          # left as it is: it may hold the only copy
        shutil.rmtree(left, ignore_errors=True)
    return back


def keeping_the_old(addons, folder, install, log, rename=os.rename, copytree=shutil.copytree):
    """Run install() for a zip, so that a failure or Stop leaves the add-ons folder as it was: a new add-on's folder goes, an installed one is put back from a copy
    made first. Both by renaming, never by copying over. When it cannot be put back the copy stays on disk, its path is logged and the answer is (KEPT, '')."""
    target = os.path.join(addons, folder)
    had = os.path.isdir(target)
    spare = old = None
    if had:
        spare = _beside(addons, 'kr-old-')
        old = os.path.join(spare, folder)
        try:
            copytree(target, os.path.join(spare, 'copying'))
            os.rename(os.path.join(spare, 'copying'), old)      # from here on the copy is whole
        except OSError as error:          # shutil.Error too: the disk is full, or a file is held
            log('no spare copy of %s could be made: %s' % (folder, type(error).__name__))
            shutil.rmtree(spare, ignore_errors=True)
            return FULL, ''
    result = (False, '')
    try:
        result = install()
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        log('the zip could not be installed: %s' % type(error).__name__)
    if not result[0]:
        try:
            if os.path.isdir(target):
                spare = spare or _beside(addons, 'kr-old-')
                rename(target, os.path.join(spare, 'bad'))
            if had:
                rename(old, target)
        except OSError:
            if had:
                log('the old copy of %s could not be put back; it is kept in %s' % (folder, old))
                return KEPT, ''
            log('the unfinished folder of %s could not be removed' % folder)
    if spare:
        _discard(spare)
    return result


def install_zip(addons, path, info, zip_install, refresh, wait, installed, add_part, enable, cancelled, log):
    """One zip into Kodi: there completely or not at all. (True, ''), (None, '') when stopped, (False, ''), or (KEPT, '').
    zip_install: the shared module; wait(condition, seconds, cancelled): the shared wait; installed(): the installed ids."""
    def work():
        if cancelled():
            return None, ''
        install_fetch.unpack_whole(path, info['folder'], addons, zip_install.unpack)
        refresh()
        if not wait(lambda: info['id'] in installed(), 15):
            return False, ''
        for part in zip_install.missing(info['requires'], installed()):
            add_part(part)
            if not wait(lambda: part in installed(), DEP_WAIT, cancelled):
                return (None if cancelled() else False), ''
        if cancelled():
            return None, ''
        enable(info['id'])
        return True, ''

    result = keeping_the_old(addons, info['folder'], work, log)
    if result[0] is not True:
        refresh()
    return result


OPENABLE = ('Video add-on', 'Music add-on', 'Picture add-on', 'Program add-on')


class Kodi:
    """The real Kodi for flow(). shared: the shared zip route (addon_zip.py, also the iPhone's; its zip_install, wait_for, rpc and installed_ids are used, not its install())."""

    quiet = False           # a part fetched while something else is being installed: no restart card in the middle
    unpacked = ()

    def __init__(self, xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared):
        import addons_data
        import install_card
        self.xbmc, self.xbmcgui, self.xbmcvfs, self.shared, self.data = xbmc, xbmcgui, xbmcvfs, shared, addons_data
        self.path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
        self.window = lambda: install_card.window(xbmc, xbmcgui, self.path)
        self.icon = ''                    # the picture of the add-on being installed
        self.steps = None                 # the card on screen while something installs (screen 3)
        self.folder = tempfile.mkdtemp(prefix='kr-part-')

    def close(self):
        self._done_steps()
        shutil.rmtree(self.folder, ignore_errors=True)

    def _done_steps(self):
        if self.steps is not None:
            self.steps.close()
            self.steps = None

    def about(self, path, info):
        self.icon = picture(path, info['folder'], self.folder) or self.icon

    def ask(self, spec):
        self._done_steps()
        spec['picture'] = self.icon
        return self.window().ask(spec)

    def progress(self, spec):
        spec['picture'] = self.icon
        if self.steps is None:
            self.steps = self.window()
            self.steps.spec = spec
            self.steps.show()
        else:
            self.steps.fill(spec)

    def stopped(self):
        return (self.steps is not None and self.steps.chosen is not None) or self.xbmc.Monitor().abortRequested()

    def again(self):
        self.steps = None

    def installed(self):
        answer = self.data.rpc(self.xbmc, 'Addons.GetAddons', {'installed': True, 'properties': ['version', 'enabled']})
        return {a.get('addonid'): (a.get('version') or '', a.get('enabled') is not False) for a in answer.get('addons', [])}

    def offered(self, needs):
        return from_repositories(self.xbmcvfs.translatePath('special://database/'), needs)

    def enable(self, ident, on):
        self.shared.rpc(self.xbmc, 'Addons.SetAddonEnabled', {'addonid': ident, 'enabled': on})

    def _details(self, ident, field):
        answer = self.data.rpc(self.xbmc, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': [field]})
        return (answer.get('addon') or {}).get(field) or ''

    def name_of(self, ident):
        return self._details(ident, 'name') or repository_name(self.xbmcvfs.translatePath('special://database/'), ident) or ident

    def python_version(self):
        """(version, oldest still accepted), from Kodi's own xbmc.python; JSON-RPC does not know that add-on."""
        return python_range(self.xbmcvfs.translatePath('special://xbmc/addons/xbmc.python/addon.xml'), self.xbmc)

    def locate(self, address, part, minimum):
        return install_fetch.locate(address, part, minimum)

    def download(self, url, part, minimum):
        """The part's zip; None when what came is not it. Raises OSError when it did not come."""
        from urllib.error import HTTPError
        try:
            return install_fetch.download(url, part, self.folder, self.shared.zip_install.inspect, minimum)
        except (HTTPError, ValueError):
            return None

    def pick_zip(self):
        picker = __import__('shared').module('file_picker')      # the picker page (board popups-05)
        picked = (picker.browse(1, t('Choose a zip file'), 'files', '.zip') if picker
                  else self.xbmcgui.Dialog().browse(1, t('Choose a zip file'), 'files', '.zip'))
        return picked if picked and picked.lower().endswith('.zip') else None

    def nameless(self):
        """The add-ons this press unpacked that have words of their own: Kodi has not read them."""
        return list(self.unpacked)

    def later(self, idents):
        """Until Kodi has been restarted (a window property does not live through that), their page offers the restart instead of opening them."""
        for ident in idents:
            self.xbmcgui.Window(10000).setProperty('kr.restart.%s' % ident, 'true')

    def restart(self):
        import exit_page
        playing = bool(self.xbmc.getCondVisibility('Player.HasMedia'))
        if (playing or exit_page.transfers(self.xbmcgui.Window(10000))) and self.ask(cards.restart_busy(playing)) != 1:
            return
        self.close()
        self.xbmc.executebuiltin('RestartApp')

    def install(self, path, info):
        addons = self.xbmcvfs.translatePath('special://home/addons/')
        result = self._install(addons, path, info)
        if result[0] is True and os.path.isdir(os.path.join(addons, info['folder'], 'resources', 'language')):
            self.unpacked = list(self.unpacked) + [info['id']]
        return result

    def _install(self, addons, path, info):
        return install_zip(addons, path, info, self.shared.zip_install,
                           lambda: self.xbmc.executebuiltin('UpdateLocalAddons'),
                           lambda condition, seconds, cancelled=lambda: False: self.shared.wait_for(self.xbmc, condition, seconds, cancelled),
                           lambda: self.shared.installed_ids(self.xbmc), self.install_addon,
                           lambda ident: self.enable(ident, True), self.stopped,
                           lambda words: self.xbmc.log('Kodi Windows install help: %s' % words, self.xbmc.LOGWARNING))

    def install_addon(self, ident):
        install_from_repository(self.xbmc, ident, self.name_of(ident))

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
        return os.path.splitdrive(self.xbmcvfs.translatePath('special://home/'))[0] or t('this PC')

    def can_open(self, info):
        return info.get('kind') in OPENABLE

    def open(self, ident):
        self.xbmc.executebuiltin('RunAddon(%s)' % ident)

    def installed_note(self, info):
        icon = os.path.join(self.xbmcvfs.translatePath('special://home/addons/'), info['folder'], 'icon.png')
        self.xbmcgui.Dialog().notification(info['name'], t('Installed and turned on'), icon if os.path.isfile(icon) else self.xbmcgui.NOTIFICATION_INFO, 4000)


def run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared, path):
    env = Kodi(xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared)
    try:
        return flow(env, path, shared.zip_install.inspect)
    except Exception as error:      # never a silent failure: card H
        xbmc.log('Kodi Windows install help: %s' % type(error).__name__, xbmc.LOGWARNING)
        env.ask(cards.failed(t('The add-on')))
        return CLOSED
    finally:
        env.close()

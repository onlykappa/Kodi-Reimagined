"""Install and Update pressed on an add-on's page: Kodi does the work and tells Python nothing when it fails, so the new end of kodi.log is read for the installer's own
lines about this one add-on (install_reason.parse), only while that install runs. A failure gets its card and a Notifications line that opens the card again; an
install that goes through gets nothing from us. watch() and present() are host-tested with stand-ins (scripts/test_install_watch.py). Python 3.8."""
import json
import os
import re
import time

import install_cards as cards
import install_reason as why

TAIL = 64 * 1024        # only the end of the log is ever read
LIMIT = 120             # seconds one install is watched
ACTION = 'RunScript(service.kodi.windows.bootstrap,install_card,%s)'
_STAMP = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)')
_ID = re.compile(r'^[a-z0-9][a-z0-9._-]{1,80}$', re.I)


def tail(path, size=TAIL):
    try:
        with open(path, 'rb') as file:
            file.seek(0, os.SEEK_END)
            file.seek(max(0, file.tell() - size))
            return file.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def failure(text, ident, since):
    """The reason Kodi gave for this add-on since `since`, else None. No other line is kept or copied."""
    wanted = 'CAddonInstallJob[%s]' % ident
    for line in text.splitlines():
        if wanted not in line:
            continue
        stamp = _STAMP.match(line)
        if not stamp or time.mktime(time.strptime(stamp.group(1), '%Y-%m-%d %H:%M:%S')) < since:
            continue
        found = why.parse(line)
        if found:
            return found
        if ' error <' in line:          # a failure Kodi words some other way: card H
            return {'reason': why.OTHER, 'addon': ident, 'part': '', 'version': ''}
    return None


def watch(env, ident, before, since):
    """Wait while Kodi installs. before: the version there now ('' when not installed). Returns the failure, or None (it went in, Kodi closed, or nothing happened)."""
    end = env.clock() + LIMIT
    while env.clock() < end:
        if env.wait(1):
            return None
        found = failure(env.log(), ident, since)
        if found:
            return found
        now = env.version(ident)
        if now and now != before:
            return None
    return None


def card_for(env, name, found, update):
    if update:
        return cards.update_failed(name)
    reason = found['reason']
    if reason == why.PART and found['part']:
        return cards.not_found(name, env.name_of(found['part']))
    if reason == why.OTHER_KODI:
        return cards.other_kodi(name)
    if reason == why.DOWNLOAD:
        kind = why.download_reason(env.free_bytes(), env.reachable())
        if kind == why.NO_SPACE:
            return cards.no_space(name, why.DISK_FLOOR // 2 ** 20, env.free_bytes() // 2 ** 20, env.drive())
        if kind == why.NO_NET:
            return cards.no_internet(name)
    return cards.failed(name)


def present(env, ident, name, found, update):
    """The card and what its first button does. True when Kodi should try the install again (the caller watches it)."""
    spec = card_for(env, name, found, update)
    if env.ask(spec) != 0 or update or found['reason'] == why.OTHER_KODI:
        return False
    if found['reason'] == why.PART and found['part']:
        while True:
            chosen = env.pick_zip()
            if not chosen:
                return False
            if env.zip_id(chosen) == found['part']:
                break
            if env.ask(cards.damaged(name)) != 0:
                return False
        if not env.install_file(chosen):
            return False
    env.install(ident)
    return True


def line_for(name, found, update):
    """(title, text) of the Notifications line."""
    title = '%s was not %s' % (name, 'updated' if update else 'installed')
    if not update and found['reason'] == why.PART and found['part']:
        return title, 'It needs %s. Press to fix it.' % found['part']
    return title, 'Press to see why.'


def run_watch(env, ident, update=False):
    """One press of Install or Update, through to the card when it fails. A download is tried once more by itself before anything is said."""
    before, since = env.version(ident), env.clock() - 5
    retried = False
    while True:
        found = watch(env, ident, before, since)
        if not found:
            env.forget(ident)
            return None
        if found['reason'] == why.DOWNLOAD and not retried and not update:
            retried, since = True, env.clock()
            env.install(ident)
            continue
        name = env.name_of(ident)
        title, text = line_for(name, found, update)
        env.remember(ident, found, update, title, text)
        if env.playing() or not present(env, ident, name, found, update):
            return found
        retried, since = False, env.clock()


def store(profile):
    return os.path.join(profile, 'addon_data', 'service.kodi.windows.bootstrap', 'failed_installs.json')


def saved(profile):
    try:
        with open(store(profile), encoding='utf-8') as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def keep(profile, ident, entry):
    """entry None forgets the add-on."""
    data = saved(profile)
    if entry is None:
        if data.pop(ident, None) is None:
            return
    else:
        data[ident] = entry
    os.makedirs(os.path.dirname(store(profile)), exist_ok=True)
    with open(store(profile), 'w', encoding='utf-8') as file:
        json.dump(data, file)


def environment(xbmc, xbmcgui, xbmcvfs, xbmcaddon):
    """The real Kodi: install_help's (cards, names, versions, space, the file list) plus what only watching needs."""
    import addons_zip
    import install_help
    shared = addons_zip.shared_zip_module(xbmcvfs)

    class Env(install_help.Kodi):
        def __init__(self):
            install_help.Kodi.__init__(self, xbmc, xbmcgui, xbmcvfs, xbmcaddon, shared)
            self.profile = xbmcvfs.translatePath('special://profile/')
            self.logfile = os.path.join(xbmcvfs.translatePath('special://logpath/'), 'kodi.log')
            self.monitor = xbmc.Monitor()

        clock = staticmethod(time.time)

        def wait(self, seconds):
            return self.monitor.waitForAbort(seconds)

        def log(self):
            return tail(self.logfile)

        def version(self, ident):
            return self.installed().get(ident, ('', False))[0]

        def install(self, ident, info=None):
            xbmc.executebuiltin('InstallAddon(%s)' % ident)

        def install_file(self, path):
            return install_help.flow(self, path, shared.zip_install.inspect) == install_help.INSTALLED

        def zip_id(self, path):
            found = shared.zip_install.inspect(path)
            return found.get('id') if found.get('ok') else ''

        def playing(self):
            return xbmc.getCondVisibility('Player.HasVideo')

        def remember(self, ident, found, update, title, text):
            keep(self.profile, ident, {'found': found, 'update': update})
            import sys
            lib = xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
            if lib not in sys.path:
                sys.path.insert(0, lib)
            import notices
            notices.add(self.profile, 'problem', title, text, action=ACTION % ident)

        def forget(self, ident):
            keep(self.profile, ident, None)

    return Env


def main(xbmc, xbmcgui, xbmcvfs, xbmcaddon, words):
    """words: ['watch', id] | ['update', id] | ['card', id]. The id is checked: it goes into builtins and log searches."""
    what, ident = words[0], words[1] if len(words) > 1 else ''
    if not _ID.match(ident):
        return
    Env = environment(xbmc, xbmcgui, xbmcvfs, xbmcaddon)
    home = xbmcgui.Window(10000)
    if home.getProperty('kr.installwatch') == ident:        # pressed twice: one watcher, one card
        return
    home.setProperty('kr.installwatch', ident)
    env = None
    try:
        env = Env()
        if what == 'card':
            entry = saved(env.profile).get(ident)
            if entry and present(env, ident, env.name_of(ident), entry['found'], entry['update']):
                run_watch(env, ident)
        else:
            run_watch(env, ident, update=what == 'update')
    except Exception as error:      # never a silent failure
        xbmc.log('Kodi Windows install watch: %s' % type(error).__name__, xbmc.LOGWARNING)
    finally:
        home.clearProperty('kr.installwatch')
        if env:
            env.close()

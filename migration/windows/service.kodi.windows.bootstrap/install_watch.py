"""Install and Update pressed on an add-on's page: Kodi does the work and tells Python nothing when it fails, so the new end of kodi.log is read for the installer's own
lines about this one add-on (install_reason.parse), only while that install runs. A failure gets its card and a Notifications line that opens the card again; an
install that goes through gets nothing from us. watch() and present() are host-tested with stand-ins (scripts/test_install_watch.py). Python 3.8."""
import json
import os
import re
import time

import install_cards as cards
import install_reason as why
from shared import t

CHUNK = 1024 * 1024     # the most read in one look
LIMIT = 15 * 60         # seconds one install is watched: a big or slow download fails late
BACK = 32 * 1024        # looked back over at the start: Kodi can fail before this script has begun
RECENT = 10             # seconds: how old a line in that look back may be
ACTION = 'RunScript(service.kodi.windows.bootstrap,install_card,%s)'
_STAMP = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)')
_ID = re.compile(r'^[a-z0-9][a-z0-9._-]{1,80}$', re.I)


class Log:
    """The new lines of kodi.log, from where it ended when the watch began (so an earlier failure is never read again, and a busy log cannot push a line out)."""

    def __init__(self, path, back=0):
        self.path = path
        self.at = max(0, self._size() - back)

    def _size(self):
        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0

    def new(self):
        """Whole lines written since the last look."""
        if self._size() < self.at:          # Kodi began a new log
            self.at = 0
        try:
            with open(self.path, 'rb') as file:
                file.seek(self.at)
                data = file.read(CHUNK)
        except OSError:
            return ''
        end = data.rfind(b'\n')
        if end < 0 and len(data) < CHUNK:
            return ''
        data = data[:end + 1] if end >= 0 else data
        self.at += len(data)
        return data.decode('utf-8', 'replace')


def stamp(line):
    """'2026-12-24 10:00:00.123' from the start of a log line, else ''."""
    found = _STAMP.match(line)
    return found.group(1) if found else ''


def failure(text, ident, since=0, shown=''):
    """The reason Kodi gave for this add-on in these lines, else None. Not from before `since`, nor a line a card already showed (`shown`: its stamp). No other line is kept or copied."""
    wanted = 'CAddonInstallJob[%s]' % ident
    for line in text.splitlines():
        at = stamp(line)
        if wanted not in line or not at or at <= shown or time.mktime(time.strptime(at[:19], '%Y-%m-%d %H:%M:%S')) < int(since):
            continue
        found = why.parse(line)
        if not found and ' error <' in line:          # a failure Kodi words some other way: card H
            found = {'reason': why.OTHER, 'addon': ident, 'part': '', 'version': ''}
        if found:
            return dict(found, at=at)
    return None


IN, UNKNOWN = 'in', None


def went_in(text, ident, since=0):
    """Kodi's line for one add-on just installed. A quick install can be over before this script has begun, when the version "before" is already the new one."""
    wanted = 'FindAddon: %s v' % ident
    for line in text.splitlines():
        at = stamp(line)
        if wanted in line and line.rstrip().endswith(' installed') and at and time.mktime(time.strptime(at[:19], '%Y-%m-%d %H:%M:%S')) >= int(since):
            return True
    return False


def watch(env, log, ident, before, since=0, shown=''):
    """Wait while Kodi installs. before: the version there now ('' when not installed). The failure, IN (it went in), or UNKNOWN (Kodi closed, or nothing happened)."""
    began = env.clock()
    while env.clock() - began < LIMIT:
        if env.wait(1 if env.clock() - began < 60 else 2) or env.replaced():          # a newer press has its own watcher
            return UNKNOWN
        text = log.new()
        found = failure(text, ident, since, shown)
        if found:
            return found
        if went_in(text, ident, since):
            return IN
        now = env.version(ident)
        if now and now != before:
            return IN
    return UNKNOWN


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
    """The card and what its first button does. True when Kodi should try the install again (the caller watches it). A log made before the new try is `env.new_log()`."""
    spec = card_for(env, name, found, update)
    env.close_kodis_box(name)          # after InstallAddon Kodi puts up its own "failed" box: one card, not two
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
    env.kodi_install(ident)
    return True


def line_for(name, found, update):
    """(title, text) of the Notifications line."""
    title = (t('%s was not updated') if update else t('%s was not installed')) % name
    if not update and found['reason'] == why.PART and found['part']:
        return title, t('It needs %s. Press to fix it.') % found['part']
    return title, t('Press to see why.')


def run_watch(env, ident, update=False, log=None):
    """One press of Install or Update, through to the card when it fails. A download is tried once more by itself before anything is said."""
    before, since, shown = env.version(ident), 0, ''
    if log is None:          # started by the press itself: Kodi may already have written its line
        log, since = env.new_log(BACK), env.clock() - RECENT
        shown = ((saved(env.profile).get(ident) or {}).get('found') or {}).get('at', '')
    retried = False
    while True:
        found = watch(env, log, ident, before, since, shown)
        if found == IN:
            env.forget(ident)          # only now: the Notifications line still opens the card while it is not in
            return None
        if not found:
            return None
        if found['reason'] == why.DOWNLOAD and not retried and not update and not env.playing():
            retried, log = True, env.new_log()
            env.kodi_install(ident)
            continue
        name = env.name_of(ident)
        title, text = line_for(name, found, update)
        env.remember(ident, found, update, title, text)
        log = env.new_log()
        if env.playing():
            env.close_kodis_box(name)          # our retry was an InstallAddon: Kodi's own "failed" box would sit over the film. The Notifications line says it.
            return found
        if not present(env, ident, name, found, update):
            return found
        retried = False


def reopen(env, ident, release=lambda: None):
    """A press on the Notifications line. It always does something: the card again, or the add-on's own page when nothing is left to fix."""
    entry = saved(env.profile).get(ident)
    if not entry or (env.version(ident) and not entry['update']):
        release()          # the page stays up as long as the person likes: Install pressed there must get its own watcher
        env.open_page(ident)
        return
    log = env.new_log()
    if present(env, ident, env.name_of(ident), entry['found'], entry['update']):
        run_watch(env, ident, log=log)


def installed_page(env, ident, label, uninstall, seen, now):
    """A repository's page of an add-on that is here from somewhere else says Install, with Open and Configure dead: the add-on's own page is shown instead, as My add-ons shows
    it. label() reads button 6, uninstall is Kodi's word for it; seen is when this was last done for this add-on, so a page that stays unlike this is left alone."""
    if not env.version(ident) or now - seen < 10:
        return False
    for _ in range(10):                       # Kodi writes the buttons a moment after the page is there
        word = label()
        if word:
            break
        env.sleep(0.1)
    if not word or word == uninstall:
        return False
    env.open_page(ident)
    return True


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
    import install_fetch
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

        def new_log(self, back=0):
            return Log(self.logfile, back)

        def version(self, ident):
            return self.installed().get(ident, ('', False))[0]

        def kodi_install(self, ident):          # not named install: that is the zip route's, and flow() calls it
            self.install_addon(ident)

        def open_page(self, ident):
            import addons_data
            import addons_list
            folder = 'addons://user/all/'
            if not self.version(ident):          # not installed: the repositories' list of its kind (their "all" list is empty)
                folder = next((a['folder'] for a in addons_data.available(xbmc) if a['id'] == ident), 'addons://all/xbmc.python.script/')
            addons_list.visit(xbmc, xbmcgui.Window(10000), folder, ident)

        def install_file(self, path):
            self.quiet = True
            return install_help.flow(self, path, shared.zip_install.inspect) == install_help.INSTALLED

        def zip_id(self, path):
            found = shared.zip_install.inspect(path) if install_fetch.reasonable(path) else {}
            return found.get('id') if found.get('ok') else ''

        token = ''

        def replaced(self):
            return bool(self.token) and xbmcgui.Window(10000).getProperty(self.busy) != self.token

        def close_kodis_box(self, name):
            for look in range(100):          # it comes a moment after the line in the log, when Kodi's progress box goes
                words = xbmc.getInfoLabel('Control.GetLabel(1)') + xbmc.getInfoLabel('Control.GetLabel(9)')
                if xbmc.getCondVisibility('Window.IsActive(okdialog)') and name and name in words:
                    xbmc.executebuiltin('Dialog.Close(okdialog,true)')
                    return
                if look >= 20 and not xbmc.getCondVisibility('Window.IsActive(progressdialog)'):
                    return
                xbmc.sleep(100)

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
    if what == 'restart':
        env = Env()
        import install_cards
        try:
            if env.ask(install_cards.restart(env.name_of(ident))) == 0:
                env.restart()
        finally:
            env.close()
        return
    if what == 'same':
        window = xbmcgui.Window(10000)
        window.setProperty('kr.restart.page', ident if window.getProperty('kr.restart.%s' % ident) else '')
        home, mark = xbmcgui.Window(10000), 'kr.samepage.%s' % ident
        now = time.time()
        env = Env()
        env.sleep = lambda seconds: xbmc.sleep(int(seconds * 1000))

        def shown(env=env, open_page=env.open_page):
            home.setProperty(mark, '%f' % now)
            xbmc.log('Kodi Windows add-on page: %s is installed from somewhere else, showing its own page' % ident, xbmc.LOGINFO)
            xbmc.executebuiltin('Dialog.Close(addoninformation,true)', True)      # Kodi changes no window while a page like this is up
            open_page(ident)
        env.open_page = lambda _ident: shown()
        installed_page(env, ident, lambda: xbmc.getInfoLabel('Control.GetLabel(6)'), xbmc.getLocalizedString(24037), float(home.getProperty(mark) or 0), now)
        return
    home, busy = xbmcgui.Window(10000), 'kr.installwatch.%s' % ident          # one property per add-on
    if what == 'card' and home.getProperty(busy):          # still installing: the line shows the add-on's page
        Env().open_page(ident)
        return
    token = '%f' % time.time()          # the newest press watches; an older watcher sees this and ends
    home.setProperty(busy, token)
    env, held = None, [True]

    def release():
        held[0] = False
        home.clearProperty(busy)
    try:
        env = Env()
        env.busy, env.token = busy, token
        xbmc.log('Kodi Windows install watch: %s %s' % (what, ident), xbmc.LOGINFO)
        if what == 'card':
            reopen(env, ident, release)
        else:
            run_watch(env, ident, update=what == 'update')
    except Exception as error:      # never a silent failure
        xbmc.log('Kodi Windows install watch: %s' % type(error).__name__, xbmc.LOGWARNING)
    finally:
        xbmc.log('Kodi Windows install watch: %s %s done' % (what, ident), xbmc.LOGINFO)
        if held[0] and home.getProperty(busy) == token:          # once let go, or replaced, the property belongs to another
            home.clearProperty(busy)
        if env:
            env.close()

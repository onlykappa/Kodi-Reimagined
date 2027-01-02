"""The real work behind safe_update.py's cards, on this PC: the setup copy, the download, the installer (scripts/windows_installer_safe.py) and Kodi's windows. Python 3.8.

updater.SAFE decides whether Check for updates uses it. What an update left to say (afterwards) is always looked at: its note only exists when a safe update was begun."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import safe_update
import updater

SHARED = 'service.kodi.ios.bootstrap'
SKIN = 'skin.arctic.fuse.3'
STORE = 'setup-copies'      # in portable_data, beside userdata; the installer puts back from there
HIDDEN = 0x08000000      # CREATE_NO_WINDOW
PYTHON = 'addons/%s/lib_airplay/python311/python.exe' % updater.ID


def setup_copy(root):
    folder = str(Path(root) / 'addons' / SHARED / 'resources/lib')
    if folder not in sys.path:
        sys.path.append(folder)
    import setup_copy
    return setup_copy


def possible(root, master):
    """Our own folder with the settings inside it, and the Python that can put a setup back while Kodi is closed. Else today's update."""
    root, master = Path(root), Path(master)
    return master.name == 'userdata' and master.parent == root / 'portable_data' and (root / PYTHON).is_file()


def command(exe, root):
    """No window of Setup's own: the card says that Kodi closes and comes back. Setup itself waits until Kodi has closed."""
    return [str(exe), '/safe=1', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=' + str(root)]


class Ops(object):
    def __init__(self, root, master, log, quit, report=None, start=subprocess.Popen, keep=lambda pid: None):
        self.root, self.master, self.log, self.quit, self.report, self.start, self.keep = Path(root), Path(master), log, quit, report, start, keep
        self.top = self.master.parent      # portable_data
        self.work = self.master / 'addon_data' / updater.ID      # always the first profile's: the installer looks nowhere else

    # -- the look
    def releases(self):
        found = updater.releases()
        self.work.mkdir(parents=True, exist_ok=True)
        (self.work / 'update_checked').write_text(str(time.time()), encoding='utf-8')
        return found

    def mine(self, found):
        return updater.version_name(found, updater.installed_build(self.root))

    def newest(self, found):
        update = updater.newest(found, updater.installed_build(self.root))
        if update:
            body = next((r.get('body') for r in found if updater.build_number(r.get('tag_name')) == update['number']), '')
            update.update(name=updater.short_name(update['name']), notes=updater.release_notes(body))
        return update

    # -- the copy
    def save(self, progress):
        ours = self.root / 'addons'
        return setup_copy(self.root).save(self.master, self.top / STORE, str(updater.installed_build(self.root)), self.top / 'addons', os.listdir(str(ours)) if ours.is_dir() else (), log=self.log, progress=progress)

    def forget(self, copy):
        setup_copy(self.root).forget(copy, self.top / STORE)

    # -- the file
    def fetch(self, update, progress):
        self.work.mkdir(parents=True, exist_ok=True)
        for old in self.work.glob('Kodi-Reimagined-Setup*'):
            old.unlink()
        return updater.download(update['url'], self.work / updater.ASSET, update['size'], progress)

    def good(self, path, update):
        return updater.verified(path, update['size'], update['sha256'])

    def remove(self, path):
        Path(path).unlink()

    def install(self, path, note):
        """The note first: when this very moment is cut, the next start says that nothing was changed."""
        safe_update.answered(str(self.top))
        safe_update.write(str(self.top), note)
        try:
            self.start(command(path, self.root), close_fds=True, creationflags=updater.DETACHED)
        except OSError:
            safe_update.answered(str(self.top))
            raise

    # -- the next start
    def load(self, copy):
        """Try again. The setup is only put back while Kodi is closed: a small program of ours waits for that, does it, and opens Kodi again. The answer is on the card then."""
        script = Path(__file__).resolve().parent / 'setup_again.py'
        again = self.start([str(self.root / PYTHON), '-I', '-B', str(script), str(self.root)], close_fds=True, creationflags=updater.DETACHED | HIDDEN, cwd=str(self.root))
        self.keep(again.pid)      # before the quit: quitter.py ends every program of this folder that Kodi started
        self.quit()
        return None

    def done(self):
        safe_update.answered(str(self.top))


def ops(xbmc, root, master):
    def report():
        import report_win
        report_win.show()

    def keep(pid):
        import quitter
        import xbmcgui
        xbmcgui.Window(10000).setProperty(quitter.KEEP, str(pid))
    return Ops(root, master, lambda text: xbmc.log('Kodi Windows safe update: ' + text, xbmc.LOGINFO), lambda: xbmc.executebuiltin('Quit'), report, keep=keep)


def _open(make):
    import xbmcaddon
    window = safe_update.window(make)(safe_update.WINDOW, xbmcaddon.Addon(SHARED).getAddonInfo('path'), 'Default', '1080i')
    window.doModal()
    if window.page is not None:
        window.page.stop = True
    del window


def show(xbmc, root, master):
    """Check for updates."""
    work = ops(xbmc, root, master)
    _open(lambda *given: safe_update.Update(work, *given))


def _home(xbmc, monitor):
    while not xbmc.getCondVisibility('Window.IsVisible(home) + !System.HasModalDialog'):
        if monitor.waitForAbort(1):
            return False
    return True


def our_skin(xbmc, monitor):
    """A new version that spoiled Kodi's settings, and no setup copy to put back: Kodi then starts in its own plain skin, which does not have these cards. Ours on, and Kodi's
    "keep this skin?" answered, as the shared service does it."""
    if xbmc.getSkinDir() == SKIN:
        return True
    xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue', 'params': {'setting': 'lookandfeel.skin', 'value': SKIN}}))
    for _ in range(80):
        if monitor.waitForAbort(0.25):
            return False
        if xbmc.getCondVisibility('Window.IsVisible(yesnodialog)'):
            xbmc.executebuiltin('SendClick(10100,11)')
        elif xbmc.getSkinDir() == SKIN:
            return _home(xbmc, monitor)
    return False      # the note stays: the next start tries again


def afterwards(xbmc, xbmcgui, monitor, root, master, opening=_open):
    """Once at each start, when Home stands: what became of an update. Without its note this is one look for a small file. Answers what was said."""
    folder = str(Path(master).parent)
    note = safe_update.read(folder)
    if not note:
        return ''
    build = updater.installed_build(root)
    said = safe_update.outcome(note, build)
    if not _home(xbmc, monitor):
        return ''
    work = ops(xbmc, root, master)
    while said == safe_update.UPDATED and not safe_update.has_started(str(work.work), build):      # until then the installer may still put the old version back, which needs the note
        if monitor.waitForAbort(1):
            return ''
    work.log('after an update to build %d: %s' % (note['build'], said))
    if said != safe_update.UPDATED and not our_skin(xbmc, monitor):
        work.log('no card: our skin did not come on')
        return ''
    if said == safe_update.UPDATED:
        heading, line = safe_update.updated(note)
        xbmcgui.Dialog().notification(heading, line, xbmcgui.NOTIFICATION_INFO, 6000, False)
        work.done()
        setup_copy(root).keep_newest(str(Path(folder) / STORE), work.log)
    elif said == safe_update.FAILED:
        work.done()      # nothing was changed and nothing has to be answered
        work.forget(note.get('copy') or '')      # it holds the sign-ins, and nothing will need it
        opening(lambda *given: safe_update.Update(work, *given, begin_with=safe_update.FAILED))
    else:
        opening(lambda *given: safe_update.Afterwards(note, mine(note, build), work, *given))      # stays until it is answered: a start without an answer shows it again
    return said


def mine(note, build):
    """The version that runs now, as the update wrote it down; its build number when it did not."""
    return note.get('from') or str(build)

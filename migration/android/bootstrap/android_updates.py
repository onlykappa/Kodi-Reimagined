"""Check for updates on Android (board v1.5/mobile-09, screens A to D). Added by scripts/android_payload.py; not in the iPhone app.

The releases are the same list as the iPhone's, but only a release with an .apk is an Android version: an iPhone file is never offered. The file goes to
My Files > Downloads > Kodi Updates and is only kept when its sha256 is the one GitHub states. Android itself refuses a file signed with another key.

Installing: our Kodi library has the built-in ReimaginedInstall(path) (migration/android/kodi/android_install.py), which answers in Window(10000)
'Reimagined.Install': 'permission' (screen B), 'updating' (C), 'asked' (Android shows its own screen, D), 'cancelled' (the person said no there) or
'failed'. It takes only this app's own update from Download/Kodi Updates. A library without it answers nothing: screen D then opens Android's
Downloads. It is only called after the person's own press (Update now, or the buttons of screens B and D)."""
import json
import re
import threading
import time
from pathlib import Path

import android_files
import updates

PAGE = 'AndroidUpdates.xml'
CHECK_AGAIN, CLOSE, UPDATE_NOW, LATER, CANCEL, TRY_AGAIN, ALLOW, INSTALL, BAR, NOTES = 9611, 9612, 9613, 9614, 9615, 9616, 9618, 9619, 9620, 9630
LATER_ALLOW, LATER_DONE, BACK = 9621, 9622, 9001
ANSWER = 'Reimagined.Install'
BUILTIN = 'ReimaginedInstall'
PACKAGE = 'org.xbmc.kodi'      # written again from foundation.json by scripts/android_payload.py: the app's name is set there


def newest(releases, current):
    """The highest build-N release above the installed build with an Android file (.apk) and a checksum, else None."""
    best = None
    if not current:
        return None
    for release in releases if isinstance(releases, list) else []:
        number = updates.build_number(release.get('tag_name'))
        assets = [a for a in release.get('assets', []) if str(a.get('name', '')).endswith('.apk')]
        if number is None or not assets or release.get('draft') or number <= int(current):
            continue
        sha = updates.digest_of(assets[0], release)
        if sha and (best is None or number > best['number']):
            best = {'number': number, 'name': release.get('name') or release['tag_name'], 'asset': assets[0], 'notes': release.get('body') or '',
                    'size': int(assets[0].get('size') or 0), 'sha256': sha}
    return best


def unsure(releases, current):
    """True when newest() offers nothing and that does not mean "up to date": the installed build has no number, or a newer .apk came without a checksum (as updates.unsure)."""
    if not current:
        return True
    return any((updates.build_number(r.get('tag_name')) or 0) > int(current) and not r.get('draft') and any(str(a.get('name', '')).endswith('.apk') for a in r.get('assets', []))
               for r in (releases if isinstance(releases, list) else []))


def target(update, folder):
    """Where the update's file goes; None for anything that is not a plain .apk name."""
    name = Path(str(update['asset'].get('name') or '')).name
    return Path(folder) / name if re.fullmatch(r'[\w. ()+-]+\.apk', name) else None


def fetch_checked(stream, update, folder):
    """As updates.fetch_checked, for an .apk -> (file, 'done'), (None, 'stopped') or (None, 'failed'). A half or wrong file never stays."""
    dest = target(update, folder)
    if dest is None:
        return None, 'failed'
    temp = dest.with_name(dest.name + '.part')
    try:
        if updates.verified(dest, update['size'], update['sha256']):
            return dest, 'done'       # downloaded before and still whole
        if temp.exists():
            temp.unlink()
        if stream(temp) is None:
            return None, 'stopped'
        if not updates.verified(temp, update['size'], update['sha256']):
            return None, 'failed'
        temp.replace(dest)
        return dest, 'done'
    except Exception:
        return None, 'failed'
    finally:
        if temp.exists():
            temp.unlink()


def ask_install(xbmc, home, path, wait=3000):
    """Ask our library to install the file -> 'permission', 'updating', 'asked', 'failed' or '' (no library that can)."""
    home.clearProperty(ANSWER)
    xbmc.executebuiltin('%s("%s")' % (BUILTIN, str(path).replace('"', '')))
    for _ in range(wait // 100):
        answer = home.getProperty(ANSWER)
        if answer:
            return answer
        xbmc.sleep(100)
    return ''


def open_allowance(xbmc):
    """Android's own switch 'Allow from this source', for Kodi."""
    xbmc.executebuiltin('StartAndroidActivity("","android.settings.MANAGE_UNKNOWN_APP_SOURCES","","package:%s")' % PACKAGE)


ALLOWING, ALLOWING_FOR = 'android-update-allowing', 15 * 60      # a file beside the app's other ones, and how long it counts


def allowing(folder, on):
    """Android 11 closes Kodi the moment its switch is turned (rig run 53091883560: "REQUEST_INSTALL_PACKAGES changed"). Noted here, so the next start opens this page again."""
    try:
        (Path(folder) / ALLOWING).write_text('1') if on else (Path(folder) / ALLOWING).unlink()
    except OSError:
        pass


def closed_by_android(folder, now=time.time):
    """True once, at the start after Android closed Kodi because of its switch. The file that was downloaded is still there and is not fetched again."""
    note = Path(folder) / ALLOWING
    try:
        fresh = 0 <= now() - note.stat().st_mtime < ALLOWING_FOR
        note.unlink()
        return fresh
    except OSError:
        return False


def open_downloads(xbmc):
    xbmc.executebuiltin('StartAndroidActivity("","android.intent.action.VIEW_DOWNLOADS")')


def run(check_only=False):
    import urllib.parse
    import xbmc
    import xbmcaddon
    import xbmcgui
    import xbmcvfs
    addon = xbmcaddon.Addon('service.kodi.ios.bootstrap')
    token = addon.getSettingString('github_token').strip()
    current = updates.installed_build(addon.getAddonInfo('path'))

    def fetch(url, binary=False, progress=None, dest=None):
        url = url + '|' + urllib.parse.urlencode(updates.headers(token, binary))      # Kodi's own curl, as on the iPhone
        if dest is None:
            temp = Path(xbmcvfs.translatePath('special://temp/')) / 'kodi-android-releases.json'
            try:
                return temp.read_bytes() if xbmcvfs.copy(url, str(temp)) else b''
            finally:
                if temp.exists():
                    temp.unlink()
        source = xbmcvfs.File(url)
        try:
            size = source.size() or 0
            done = 0
            with open(dest, 'wb') as out:
                while True:
                    chunk = bytes(source.readBytes(1 << 20))
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    if progress and progress(done, size):
                        return None
            return done
        finally:
            source.close()

    if check_only:
        try:
            update = newest(json.loads(fetch(updates.API) or b'[]'), current)
        except ValueError:
            update = None
        if update:
            import notices
            notices.note('update', update['name'] + ' is available', 'Tap to update', 'RunScript(service.kodi.ios.bootstrap,check_updates)',
                         extra={'installed': int(current or 0), 'notes': updates.release_notes(update.get('notes'))})
        return update
    show_page(xbmc, xbmcgui, addon, current, fetch, token)


def show_page(xbmc, xbmcgui, addon, current, fetch, token):
    import xbmcvfs
    from reimagined_words import t
    home = xbmcgui.Window(10000)
    folder = xbmcvfs.translatePath(addon.getAddonInfo('profile'))

    class Page(xbmcgui.WindowXMLDialog):
        state, update, found, stop, saved = 'checking', None, [], False, None
        allowing = False      # one wait for Android's switch at a time
        asking, turn = False, 0      # one install request at a time; a newer one ends the older one's watching

        def show(self, state, title, sub='', focus=None, **more):
            for key, value in dict(more, title=title, sub=sub).items():
                self.setProperty('up.' + key, value)
            self.state = state
            self.setProperty('up.state', state)
            for _ in range(20 if focus else 0):      # Kodi refuses a button that is not drawn yet
                self.setFocusId(focus)
                try:
                    if self.getFocusId() == focus:
                        break
                except RuntimeError:
                    pass
                xbmc.sleep(50)

        def onInit(self):
            self.check()

        def check(self):
            self.show('checking', t('Checking\u2026'))
            threading.Thread(target=self._check, daemon=True).start()

        def _check(self):
            try:
                found = json.loads(fetch(updates.API) or b'[]')
                if not isinstance(found, list) or not found:
                    raise ValueError('no releases')
            except Exception as error:
                xbmc.log('Kodi iOS update check failed: ' + type(error).__name__, xbmc.LOGWARNING)
                return self.show('nocheck', t('Could not check'), t('Check your internet connection.'), TRY_AGAIN)
            self.found = found
            self.update = newest(found, current)
            mine = updates.version_name(found, current)
            if self.update is None and unsure(found, current):
                return self.show('nocheck', t('Could not check'), t(updates.UNSURE), TRY_AGAIN)
            if self.update is None:
                return self.show('current', t('You are up to date'), t('%s \u00b7 checked just now') % mine, CHECK_AGAIN)
            size = '%.0f MB \u00b7 ' % (self.update['size'] / 1e6) if self.update['size'] else ''
            self.show('ready', t('%s is ready') % updates.short_name(self.update['name']), size + t('your accounts, library and settings stay'), UPDATE_NOW,
                      heading=t('New since %s') % mine if mine.startswith('Version') else t('What is new'),
                      notes=updates.page_notes(self.update['notes']) or t('The release has no notes.'))

        def download(self):
            self.stop = False
            self.show('downloading', t('Downloading %s') % updates.short_name(self.update['name']), t('Keep Kodi open.'), CANCEL, done='')
            try:
                self.getControl(BAR).setPercent(0)
            except Exception:
                pass
            threading.Thread(target=self._download, daemon=True).start()

        def _download(self):
            asset = self.update['asset']
            size = self.update['size']
            monitor = xbmc.Monitor()
            folder = android_files.shared('Kodi Updates')
            if folder is None:
                return self.show('failed', t('Download did not finish'), t('Allow Kodi to use your files, then try again.'), TRY_AGAIN)

            def report(done, total):
                total = total or size
                try:
                    self.getControl(BAR).setPercent(done * 100.0 / (total or 1))
                except Exception:
                    pass
                self.setProperty('up.done', t('%.0f of %.0f MB') % (done / 1e6, (total or done) / 1e6))
                return self.stop or monitor.abortRequested()

            def stream(temp):
                got = fetch(asset['url'] if token else asset['browser_download_url'], binary=True, progress=report, dest=temp)
                return None if self.stop else got
            dest, how = fetch_checked(stream, self.update, folder)
            if dest is not None and self.stop:
                return
            if how == 'stopped':
                return self.check()
            if dest is None:
                return self.show('failed', t('Download did not finish'), t('Nothing was changed. Try again on Wi-Fi.'), TRY_AGAIN)
            self.saved = dest
            self.install()

        def install(self, pressed=False):
            """Screens B, C and D, by what the installer says. On its own thread: waiting inside a press would leave Back and Later unanswered."""
            if self.asking or self.stop:
                return
            self.asking = True
            self.turn += 1
            threading.Thread(target=self._install, args=(pressed, self.turn), daemon=True).start()

        def _install(self, pressed, turn):
            try:
                answer = ask_install(xbmc, home, self.saved)
            finally:
                self.asking = False
            if self.stop:
                return
            self.answered(answer, pressed)
            if answer == 'updating':
                self.follow(turn)

        def answered(self, answer, pressed=False):
            name = updates.short_name(self.update['name'])
            if answer == 'permission':
                self.show('permission', t('Let Kodi update itself'), t('Turn on the switch Android shows you, then come back.'), ALLOW)
            elif answer == 'updating':
                self.show('updating', t('Updating to %s') % name, t('Kodi closes for a moment. Open it again when it is done.'))
            elif answer == 'failed':
                self.show('failed', t('Update was not installed'), t('Nothing was changed.'), TRY_AGAIN)
            else:
                self.show('done', t('Downloaded. One more step'), t('%s is not installed yet') % name, INSTALL)
                if pressed and not answer:
                    open_downloads(xbmc)

        def follow(self, turn):
            """Android answers later: it shows its own screen, the person says no there, or the install fails. When it works, Kodi is closed."""
            monitor = xbmc.Monitor()
            said = 'updating'
            for _ in range(600):
                if self.stop or turn != self.turn or monitor.waitForAbort(0.5):
                    return
                answer = home.getProperty(ANSWER)
                if answer and answer != said:
                    said = answer
                    self.answered(answer)
                    if answer in ('failed', 'cancelled'):
                        return

        def onClick(self, ident):
            if ident == CHECK_AGAIN or (ident == TRY_AGAIN and self.state == 'nocheck'):
                self.check()
            elif (ident == UPDATE_NOW and self.state == 'ready') or (ident == TRY_AGAIN and self.state == 'failed'):
                self.download()
            elif ident == CANCEL:
                self.stop = True
            elif ident == ALLOW and self.state == 'permission':
                allowing(folder, True)
                open_allowance(xbmc)
                if not self.allowing:
                    self.allowing = True
                    threading.Thread(target=self._allowed, daemon=True).start()
            elif ident == INSTALL and self.state == 'done':
                self.install(pressed=True)
            elif ident in (CLOSE, LATER, LATER_ALLOW, LATER_DONE, BACK):
                self.stop = True
                self.close()

        def _allowed(self):
            """Waits for the person to turn the switch on and come back, then goes on."""
            monitor = xbmc.Monitor()
            answer = ''
            try:
                for _ in range(150):
                    if self.stop or self.state != 'permission' or monitor.waitForAbort(2) or self.stop:
                        return
                    answer = ask_install(xbmc, home, self.saved, 1500)
                    if answer not in ('permission', ''):
                        break
                else:
                    return
            finally:
                self.allowing = False
            self.turn += 1
            self.answered(answer)
            if answer == 'updating':
                self.follow(self.turn)

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.stop = True
                if self.state != 'downloading':
                    self.close()      # Back during a download stops it, like Cancel

    page = Page(PAGE, addon.getAddonInfo('path'), 'Default', '1080i')
    page.doModal()
    allowing(folder, False)
    page.stop = True
    del page

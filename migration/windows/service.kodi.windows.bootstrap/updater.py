"""In-app updates for the Windows app: finds a newer build on GitHub, downloads it, checks it and runs the installer over the top.

The installer is the same one-file Setup.exe the app was installed with (same AppId), so it replaces the program files in place and leaves the
profile (accounts, library, settings) alone. No uninstall, no new download by hand. Builds are GitHub releases tagged windows-N (N = the build number
that the installer's build.json carries) with Kodi-Reimagined-Setup-x64.exe attached. The phone's updater (resources/lib/updates.py) is separate.
Plain Python 3.8 (what Kodi on Windows embeds); nothing here imports Kodi at module level.
"""
import hashlib, json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import t

ID = 'service.kodi.windows.bootstrap'
REPO = 'onlykappa/Kodi-Ios'
API = 'https://api.github.com/repos/' + REPO + '/releases?per_page=30'
ASSET = 'Kodi-Reimagined-Setup-x64.exe'
CHECK_EVERY = 12 * 3600
DETACHED = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: the installer outlives Kodi
# Once a build with SAFE = True is out, every later one keeps it True: that app starts the next Setup with /safe=1, and a Setup made without that part does not know the word.
# migration/windows/safe-update-since.json holds the first such build; it is filled in together with the switch (scripts/test_safe_update_win.py).
SAFE = True                          # True: the update that can go back (safe_update_win.py). The one switch: the build reads it here and makes the installer to match (scripts/windows_installer.py)
RESTART_SHOWN = 3                    # seconds "Restarting to update" is up before the installer starts, so it is read


def build_number(tag):
    match = re.fullmatch(r'windows-(\d+)', tag or '')
    return int(match.group(1)) if match else None


def installed_build(root):
    """This install's build number (build.json beside the add-on, written when the installer was built), or 0 for one without."""
    try:
        return int(json.loads((Path(root) / 'addons' / ID / 'build.json').read_text(encoding='utf-8')).get('build') or 0)
    except (OSError, ValueError, TypeError):
        return 0


def digest_of(asset, release):
    """The sha256 GitHub records for the asset ("sha256:<hex>"), else one the release text states for it. Never guessed."""
    value = str(asset.get('digest') or '')
    if value.startswith('sha256:') and re.fullmatch(r'[0-9a-f]{64}', value[7:]):
        return value[7:]
    found = re.search(r'sha256[:\s]+([0-9a-f]{64})', str(release.get('body') or ''), re.I)
    return found.group(1).lower() if found else ''


def newest(releases, current):
    """The highest windows-N release above `current` with the installer attached and a checksum to check it against, else None."""
    best = None
    for release in releases if isinstance(releases, list) else []:
        number = build_number(release.get('tag_name'))
        assets = [a for a in release.get('assets', []) if a.get('name') == ASSET]
        if number is None or not assets or release.get('draft') or number <= (current or 0):
            continue
        sha = digest_of(assets[0], release)
        if sha and (best is None or number > best['number']):
            best = {'number': number, 'name': release.get('name') or release['tag_name'], 'url': assets[0].get('browser_download_url'),
                    'size': int(assets[0].get('size') or 0), 'sha256': sha, 'notes': notes(release.get('body'))}
    return best if best and best['url'] else None


def notes(body, most=4):
    lines = [re.sub(r'^[-*•]\s+', '', l.strip()) for l in str(body or '').splitlines() if re.match(r'^\s*[-*•]\s+\S', l)]
    return [re.sub(r'[`*_]', '', l)[:140] for l in lines][:most]


def verified(path, size, sha256):
    """True only for a finished file of the stated size whose sha256 matches."""
    path = Path(path)
    if not path.is_file() or (size and path.stat().st_size != size):
        return False
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest() == sha256


def command(exe):
    """The installer run quietly over the existing install, closing Kodi if it is still open and opening it again when done."""
    return [str(exe), '/SILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CLOSEAPPLICATIONS', '/FORCECLOSEAPPLICATIONS', '/relaunch=1']


def due(stamp, now=None, every=CHECK_EVERY):
    """Whether the last check (the stamp file's time) is old enough for another."""
    try:
        return (now if now is not None else time.time()) - float(Path(stamp).read_text().strip()) >= every
    except (OSError, ValueError):
        return True


def download(url, dest, size, report=None, opener=None):
    """Stream the file to dest + '.part', then rename. report(done, total) returns True to cancel. Returns the path, or None when cancelled."""
    import urllib.request
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + '.part')
    request = urllib.request.Request(url, headers={'User-Agent': 'Kodi-Reimagined-updater'})
    done = 0
    with (opener or urllib.request.urlopen)(request, timeout=30) as response, open(part, 'wb') as out:
        total = int(response.headers.get('Content-Length') or size or 0)
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if report and report(done, total):
                out.close()
                part.unlink()
                return None
    part.replace(dest)
    return dest


def releases(fetch=None):
    import urllib.request
    request = urllib.request.Request(API, headers={'User-Agent': 'Kodi-Reimagined-updater', 'Accept': 'application/vnd.github+json'})
    with (fetch or urllib.request.urlopen)(request, timeout=20) as response:
        return json.loads(response.read().decode('utf-8'))


LEFT_OUT = re.compile(r'install|checksum|sha-?256|verif|by hand|file code|how to', re.I)     # release sections the app leaves out (board settings-13 screen 3)


def _inline(text):
    """Markdown in a note line -> Kodi text: **lead** white and bold, links and code as plain words."""
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'[B][COLOR FFFFFFFF]\1[/COLOR][/B]', text)
    return re.sub(r'[`]|(?<!\w)[*_](?=\S)|(?<=\S)[*_](?!\w)', '', text).strip()


def release_notes(body):
    """The release text as the notes box shows it (board settings-13): every point and sub-point, the install steps and the file code left out."""
    out, skip = [], False
    for line in str(body or '').splitlines():
        heading = re.match(r'^\s{0,3}#{1,6}\s*(.*)', line)
        if heading:
            skip = bool(LEFT_OUT.search(heading.group(1)))
            continue
        point = re.match(r'^(\s*)[-*\u2022]\s+(\S.*)', line)
        if skip or not point or re.search(r'\b[0-9a-f]{64}\b', point.group(2), re.I) or LEFT_OUT.match(point.group(2)):
            continue
        words = _inline(point.group(2))
        if len(point.group(1).expandtabs(4)) >= 2:
            out.append('      \u2022 ' + words)
        else:
            if out:
                out.append('')
            out.append('\u2022 ' + words)
    return '\n'.join(out)


def short_name(name):
    """'Kodi Reimagined for Windows: Version 1.3' as the board has it: 'Version 1.3' (Sir, 2026-12-27: the title on the download card was cut off)."""
    found = re.search(r'\bVersion \d.*', str(name or ''))
    return found.group(0).strip() if found else str(name or '')


def stay_on(page, ident, sleep, tries=20):
    """Moves the choice to a button that has only just been asked to show itself. Kodi refuses one that is not drawn yet, and the choice then stayed on the button that went away:
    an empty blue pill over the download bar, and Cancel could not be pressed with a remote (2026-12-27). True once it is there."""
    for _ in range(tries):
        try:
            page.setFocusId(ident)
            if page.getFocusId() == ident:
                return True
        except Exception:
            pass
        sleep(50)
    return False


def version_name(releases, build):
    """The name of this install's own release (windows-<build>), e.g. 'Version 1.1 "Providers"', else 'Build N'."""
    for release in releases if isinstance(releases, list) else []:
        if build and build_number(release.get('tag_name')) == build and release.get('name'):
            return short_name(release['name'])
    return t('Build %d') % build if build else t('This version')


def megabytes(size):
    return '%.0f MB' % (size / 1e6) if size else ''


def show_page(xbmc, xbmcgui, root, work, current):
    """Check for updates as one page of our own (IOSUpdates.xml, migration/windows/ui/updatespage.py): it checks, shows the new version with its notes,
    downloads with a bar and Cancel, and says what went wrong, with Try again. Returns the installer it ran, or None. Raises if the page cannot open."""
    import threading
    monitor = xbmc.Monitor()
    CHECK_AGAIN, CLOSE, UPDATE_NOW, LATER, CANCEL, TRY_AGAIN, BAR = 9611, 9612, 9613, 9614, 9615, 9616, 9620
    BACK_KEYS = (9, 10, 92)

    class Page(xbmcgui.WindowXMLDialog):
        state, update, launch, found, stop = 'checking', None, None, [], False

        def show(self, state, title, sub='', focus=None, **more):
            for key, value in dict(more, title=title, sub=sub).items():
                self.setProperty('up.' + key, value)
            self.state = state
            self.setProperty('up.state', state)
            if focus:
                stay_on(self, focus, xbmc.sleep)

        def onInit(self):
            self.check()

        def check(self):
            self.show('checking', t('Checking\u2026'), '', 9001)
            threading.Thread(target=self._check, name='kodi-windows-update-check', daemon=True).start()

        def _check(self):
            try:
                self.found = releases()
            except Exception as error:
                xbmc.log('Kodi Windows update check failed: ' + type(error).__name__, xbmc.LOGWARNING)
                return self.show('nocheck', t('Could not check'), t('Check your internet connection.'), TRY_AGAIN)
            (work / 'update_checked').write_text(str(time.time()), encoding='utf-8')
            self.update = newest(self.found, current)
            mine = version_name(self.found, current)
            if self.update is None:
                return self.show('current', t('You are up to date'), t('%s \u00b7 checked just now') % mine, CHECK_AGAIN)
            body = next((r.get('body') for r in self.found if build_number(r.get('tag_name')) == self.update['number']), '')
            self.show('ready', '', '', UPDATE_NOW, name=short_name(self.update['name']), size=megabytes(self.update['size']),
                      keep=t('Your accounts, library and settings stay.'), heading=t('New since %s') % mine if mine.startswith('Version') else t('What is new'),
                      notes=release_notes(body) or t('The release has no notes.'))

        def fetch(self):
            self.stop = False
            name = short_name(self.update['name'])
            self.show('downloading', t('Downloading %s') % name, t('Kodi closes, updates and opens again by itself'), CANCEL, done='')
            try:
                self.getControl(BAR).setPercent(0)
            except Exception:
                pass
            threading.Thread(target=self._fetch, name='kodi-windows-update-download', daemon=True).start()

        def _fetch(self):
            for old in work.glob('Kodi-Reimagined-Setup*'):
                old.unlink()

            def report(done, total):
                try:
                    self.getControl(BAR).setPercent(done * 100.0 / (total or 1))
                except Exception:
                    pass
                self.setProperty('up.done', t('%.0f of %.0f MB') % (done / 1e6, (total or done) / 1e6))
                return self.stop or monitor.abortRequested()
            try:
                exe = download(self.update['url'], work / ASSET, self.update['size'], report)
            except Exception as error:
                xbmc.log('Kodi Windows update download failed: ' + type(error).__name__, xbmc.LOGWARNING)
                return self.show('failed', t('Update did not finish'), t('Nothing was changed.'), TRY_AGAIN)
            if exe is None:                               # Cancel or Back: nothing changed, the version card again
                return self.show('ready', '', '', UPDATE_NOW)
            if not verified(exe, self.update['size'], self.update['sha256']):
                exe.unlink()
                xbmc.log('Kodi Windows update: the file failed its checksum, not run', xbmc.LOGWARNING)
                return self.show('failed', t('Update did not finish'), t('Nothing was changed.'), TRY_AGAIN)
            if self.stop or monitor.abortRequested():     # Cancel or Back while the file was being checked: it was still on the screen
                return self.show('ready', '', '', UPDATE_NOW)
            self.restart(exe)

        def restart(self, exe):
            """The download is whole and checked (Sir, 2026-12-27): the card says so by itself, with no Cancel and no way out, then the installer runs and Kodi
            closes. The card stays up until then."""
            try:
                self.getControl(BAR).setPercent(100)
            except Exception:
                pass
            self.show('restarting', t('Restarting to update'), t('Kodi closes and opens again in a minute or two'), done='')
            if monitor.waitForAbort(RESTART_SHOWN):
                return self.close()                       # Kodi is closing for another reason: the installer would only open it again
            try:
                subprocess.Popen(command(exe), close_fds=True, creationflags=DETACHED)
            except OSError as error:
                xbmc.log('Kodi Windows update: the installer did not start: ' + type(error).__name__, xbmc.LOGWARNING)
                return self.show('failed', t('Update did not finish'), t('Nothing was changed.'), TRY_AGAIN)
            self.launch = exe
            xbmc.executebuiltin('Quit')
            monitor.waitForAbort(30)
            self.close()                                  # only reached with the card still up if Kodi did not close

        def onClick(self, ident):
            if ident == CHECK_AGAIN or (ident == TRY_AGAIN and self.state == 'nocheck'):
                self.check()
            elif ident == UPDATE_NOW or (ident == TRY_AGAIN and self.state == 'failed'):
                self.fetch()
            elif ident == CANCEL:
                self.stop = True
            elif ident in (CLOSE, LATER, 9001):
                if self.state == 'downloading':
                    self.stop = True
                elif self.state != 'restarting':
                    self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                if self.state == 'downloading':
                    self.stop = True                     # Back stops the download too and changes nothing
                elif self.state != 'restarting':
                    self.close()

    import xbmcaddon
    page = Page('IOSUpdates.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    page.doModal()
    exe, page.stop = page.launch, True
    del page
    return exe


def run(check_only=False):
    """The Check for updates button (check_only=False: the settings-13 page, or the plain boxes below on a skin without it) and the quiet startup check
    (True: a bell notice, nothing downloaded)."""
    import xbmc, xbmcgui, xbmcvfs
    if not check_only and xbmc.getCondVisibility('System.Platform.Windows'):
        root = Path(xbmcvfs.translatePath('special://xbmc/'))
        if SAFE:
            import safe_update_win
            master = Path(xbmcvfs.translatePath('special://masterprofile/'))
            if safe_update_win.possible(root, master):
                return safe_update_win.show(xbmc, root, master)
        work = Path(xbmcvfs.translatePath('special://profile/')) / 'addon_data' / ID
        work.mkdir(parents=True, exist_ok=True)
        skin = Path(xbmcvfs.translatePath('special://skin/')) / '1080i' / 'IOSUpdates.xml'
        if skin.is_file():
            return show_page(xbmc, xbmcgui, root, work, installed_build(root))
    root = Path(xbmcvfs.translatePath('special://xbmc/'))
    profile = Path(xbmcvfs.translatePath('special://profile/'))
    work = profile / 'addon_data' / ID
    work.mkdir(parents=True, exist_ok=True)
    current = installed_build(root)
    try:
        found = releases()
    except Exception as error:   # offline, rate limited, GitHub down: say so only when the person asked
        xbmc.log('Kodi Windows update check failed: ' + type(error).__name__, xbmc.LOGWARNING)
        if not check_only:
            xbmcgui.Dialog().ok(t('Check for updates'), t('Could not reach GitHub. Check the internet connection and try again.'))
        return None
    (work / 'update_checked').write_text(str(time.time()), encoding='utf-8')
    update = newest(found, current)
    if update is None:
        if not check_only:
            xbmcgui.Dialog().ok(t('Check for updates'), t('You have the newest build') + (t(' (build %d).') % current if current else '.'))
        return None
    if check_only:
        try:
            import sys
            sys.path.insert(0, str(root / 'addons/service.kodi.ios.bootstrap/resources/lib'))
            import notices
            notices.note('update', t('%s is available') % update['name'], t('Tap to update'), 'RunScript(%s,update)' % ID,
                         extra={'installed': current, 'notes': update['notes']})
        except Exception as error:
            xbmc.log('Kodi Windows update notice not shown: ' + type(error).__name__, xbmc.LOGWARNING)
        return update
    megabytes = '%.0f MB' % (update['size'] / 1e6) if update['size'] else t('the update')
    if not xbmcgui.Dialog().yesno(t('Update available'), t('%s\nDownloads %s, then Kodi closes, updates and opens again.\nYour accounts, library and settings stay.') % (update['name'], megabytes),
                                  nolabel=t('Later'), yeslabel=t('Update now')):
        return None
    for old in work.glob('Kodi-Reimagined-Setup*'):
        old.unlink()
    loading = __import__('shared').module('loading')   # the approved loading card (board popups-03, screen 3)
    progress = loading.progress(xbmcgui) if loading else xbmcgui.DialogProgress()
    progress.create(t('Downloading update'), update['name'])

    def report(done, total):
        progress.update(int(done * 100 / (total or 1)), t('%.0f of %.0f MB') % (done / 1e6, (total or done) / 1e6))
        return progress.iscanceled()
    try:
        exe = download(update['url'], work / ASSET, update['size'], report)
    except Exception as error:
        exe = None
        xbmc.log('Kodi Windows update download failed: ' + type(error).__name__, xbmc.LOGWARNING)
        progress.close()
        xbmcgui.Dialog().ok(t('Update not downloaded'), t('The download did not finish. Nothing was changed. Try again.'))
        return None
    progress.close()
    if exe is None:
        return None
    if not verified(exe, update['size'], update['sha256']):
        exe.unlink()
        xbmcgui.Dialog().ok(t('Update not installed'), t('The downloaded file did not match its checksum, so it was not run. Nothing was changed.'))
        return None
    subprocess.Popen(command(exe), close_fds=True, creationflags=DETACHED)
    xbmc.executebuiltin('Quit')
    return exe


def background(xbmc, monitor, wait=90):
    """Once shortly after start-up, then every CHECK_EVERY while Kodi is open: the quiet check."""
    import xbmcvfs
    stamp = Path(xbmcvfs.translatePath('special://profile/')) / 'addon_data' / ID / 'update_checked'
    if monitor.waitForAbort(wait):
        return
    while not monitor.abortRequested():
        if due(stamp):
            try:
                run(check_only=True)
            except Exception as error:
                xbmc.log('Kodi Windows background update check failed: ' + type(error).__name__, xbmc.LOGWARNING)
        if monitor.waitForAbort(3600):
            return

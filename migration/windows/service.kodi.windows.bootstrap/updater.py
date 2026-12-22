"""In-app updates for the Windows app: finds a newer build on GitHub, downloads it, checks it and runs the installer over the top.

The installer is the same one-file Setup.exe the app was installed with (same AppId), so it replaces the program files in place and leaves the
profile (accounts, library, settings) alone. No uninstall, no new download by hand. Builds are GitHub releases tagged windows-N (N = the build number
that the installer's build.json carries) with Kodi-Reimagined-Setup-x64.exe attached. The phone's updater (resources/lib/updates.py) is separate.
Plain Python 3.8 (what Kodi on Windows embeds); nothing here imports Kodi at module level.
"""
import hashlib, json, re, subprocess, time
from pathlib import Path

ID = 'service.kodi.windows.bootstrap'
REPO = 'onlykappa/Kodi-Ios'
API = 'https://api.github.com/repos/' + REPO + '/releases?per_page=30'
ASSET = 'Kodi-Reimagined-Setup-x64.exe'
CHECK_EVERY = 12 * 3600
DETACHED = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: the installer outlives Kodi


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


def run(check_only=False):
    """The Check for updates button (check_only=False) and the quiet startup check (True: a bell notice, nothing downloaded)."""
    import xbmc, xbmcgui, xbmcvfs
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
            xbmcgui.Dialog().ok('Check for updates', 'Could not reach GitHub. Check the internet connection and try again.')
        return None
    (work / 'update_checked').write_text(str(time.time()), encoding='utf-8')
    update = newest(found, current)
    if update is None:
        if not check_only:
            xbmcgui.Dialog().ok('Check for updates', 'You have the newest build' + (' (build %d).' % current if current else '.'))
        return None
    if check_only:
        try:
            import sys
            sys.path.insert(0, str(root / 'addons/service.kodi.ios.bootstrap/resources/lib'))
            import notices
            notices.note('update', update['name'] + ' is available', 'Tap to update', 'RunScript(%s,update)' % ID,
                         extra={'installed': current, 'notes': update['notes']})
        except Exception as error:
            xbmc.log('Kodi Windows update notice not shown: ' + type(error).__name__, xbmc.LOGWARNING)
        return update
    megabytes = '%.0f MB' % (update['size'] / 1e6) if update['size'] else 'the update'
    if not xbmcgui.Dialog().yesno('Update available', '%s\nDownloads %s, then Kodi closes, updates and opens again.\nYour accounts, library and settings stay.' % (update['name'], megabytes),
                                  nolabel='Later', yeslabel='Update now'):
        return None
    for old in work.glob('Kodi-Reimagined-Setup*'):
        old.unlink()
    progress = xbmcgui.DialogProgress()
    progress.create('Downloading update', update['name'])

    def report(done, total):
        progress.update(int(done * 100 / (total or 1)), '%.0f of %.0f MB' % (done / 1e6, (total or done) / 1e6))
        return progress.iscanceled()
    try:
        exe = download(update['url'], work / ASSET, update['size'], report)
    except Exception as error:
        exe = None
        xbmc.log('Kodi Windows update download failed: ' + type(error).__name__, xbmc.LOGWARNING)
        progress.close()
        xbmcgui.Dialog().ok('Update not downloaded', 'The download did not finish. Nothing was changed. Try again.')
        return None
    progress.close()
    if exe is None:
        return None
    if not verified(exe, update['size'], update['sha256']):
        exe.unlink()
        xbmcgui.Dialog().ok('Update not installed', 'The downloaded file did not match its checksum, so it was not run. Nothing was changed.')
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

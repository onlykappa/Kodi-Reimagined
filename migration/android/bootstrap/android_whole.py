"""Android only: are the app's unpacked files still all there?

Kodi unpacks the app once into the phone's cache folder (cache/apk/assets) and works from there. A phone that is nearly full throws files out of cache folders
(emulator round 53045720290, Android 14), and Kodi's start looks only at the folder's date (Splash.java), so a part that is gone stays gone until the next update.
Here the service compares the folder with the installed app, and when something is missing it makes the folder's date old: the next start unpacks everything anew, as
after an update. Settings, sign-ins and pages lie in another folder and are not touched. Nothing is done while the phone is still too full to unpack, and never twice for
the same files of the same app: unpacking did not bring them back then, and every start would unpack again.
"""
import hashlib
import os
import shutil
import zipfile

INSIDE = '/apk/assets'      # special://xbmc on Android
SPARE = 200 << 20           # free bytes wanted on top of the unpacked size
MARK = 'app-unpacked-again'   # beside cache/apk: for which files it was done last
AFTER = 180                 # seconds after the service's start, and then only while nothing plays


def missing(folder, apk):
    """(the app's files that are not in the folder, the bytes all of them need)."""
    gone, needed = [], 0
    with zipfile.ZipFile(apk) as archive:
        for entry in archive.infolist():
            if entry.filename.startswith('assets/') and not entry.is_dir():
                needed += entry.file_size
                if not os.path.exists(os.path.join(folder, entry.filename[7:])):
                    gone.append(entry.filename)
    return gone, needed


def look(folder, apk, free=lambda place: shutil.disk_usage(place).free):
    """'whole', 'again' (the next start unpacks the app anew), 'full' (missing, but no room yet), 'same' (unpacking did not help), or '' when this is not Android's unpacked app."""
    folder = str(folder).replace('\\', '/').rstrip('/')
    if not folder.endswith(INSIDE) or not apk or not os.path.isfile(apk):
        return ''
    gone, needed = missing(folder, apk)
    if not gone:
        return 'whole'
    if free(folder) < needed + SPARE:      # Kodi clears the folder first: without room there would be less than now
        return 'full'
    unpacked = os.path.dirname(folder)      # cache/apk, the folder whose date Kodi's start compares with the app's
    mark = os.path.join(os.path.dirname(unpacked), MARK)
    what = hashlib.sha256('\n'.join([str(os.stat(apk).st_mtime_ns)] + sorted(gone)).encode()).hexdigest()
    try:
        with open(mark, encoding='ascii') as file:
            if file.read() == what:
                return 'same'
    except (OSError, ValueError):
        pass
    with open(mark, 'w', encoding='ascii') as file:      # first the mark: without it nothing is unpacked
        file.write(what)
    os.utime(unpacked, (0, 0))
    return 'again'


def run(xbmc, folder, wait, log, apk=None):
    """The service's thread: one look per start; again every ten minutes only while a film plays or the phone is full."""
    seconds = AFTER
    while not wait(seconds):
        seconds = 600
        if xbmc.getCondVisibility('Player.HasMedia'):
            continue
        found = look(folder, os.environ.get('KODI_ANDROID_APK', '') if apk is None else apk)
        if found != 'full':
            if found == 'again':
                log('Android: files of the app are missing in its cache folder; the next start unpacks it anew')
            return found
    return None

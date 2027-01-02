"""Android only: the packaged skin is read from the installed APK, which nothing can change.

On the iPhone the app's own folder is read-only. On Android, Kodi unpacks the app into a folder it can also write to, and the skin wrote
its generated files there before first-run set-up copied it, so the copy no longer matched (rig run 51472991379, Android 14).
android_payload.py puts this file in the bootstrap's library folder and makes bootstrap.py use these two functions.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path, PurePosixPath
import threading
import time
import zipfile

INSIDE = '/apk/assets/addons/'          # where Kodi unpacks the APK's add-ons (Splash.java: cache/apk/assets)


def packaged(root):
    """[(path inside the add-on, name in the APK)] in the order the digest was made in, or None for a folder that is not the app's own."""
    place, _, addon = Path(root).resolve().as_posix().rpartition(INSIDE)
    apk = os.environ.get('KODI_ANDROID_APK', '')
    if not place or not addon or '/' in addon or not apk:
        return None
    prefix = 'assets/addons/%s/' % addon
    with zipfile.ZipFile(apk) as archive:
        names = [n for n in archive.namelist() if n.startswith(prefix) and not n.endswith('/')]
    if any('..' in n.split('/') for n in names):
        raise ValueError('Unsafe packaged path')
    return sorted(((n[len(prefix):], n) for n in names), key=lambda item: PurePosixPath(item[0]))


def digest(root, entries, destination=None, workers=4):
    """The add-on's tree digest from the APK's own bytes; with a destination, those same bytes are written there."""
    local, apk = threading.local(), os.environ['KODI_ANDROID_APK']
    if destination is not None:
        Path(destination).mkdir(parents=True)
        for folder in sorted({(Path(destination) / relative).parent for relative, _ in entries}):
            folder.mkdir(parents=True, exist_ok=True)

    def one(item):
        relative, name = item
        if not hasattr(local, 'archive'):
            local.archive = zipfile.ZipFile(apk)
        data = local.archive.read(name)
        if destination is not None:
            (Path(destination) / relative).write_bytes(data)
        return relative + ' ' + hashlib.sha256(data).hexdigest()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return hashlib.sha256('\n'.join(pool.map(one, entries)).encode()).hexdigest()


def reader(root, entries):
    """read(path) -> bytes, out of the APK: Kodi's unpacked copy can be changed, and a full phone throws parts of it away."""
    names, archive = dict(entries), zipfile.ZipFile(os.environ['KODI_ANDROID_APK'])         # open for as long as read() is used: opening it takes longer than a page
    return lambda name: archive.read(names[name])


def say(text):
    try:
        import xbmc
        xbmc.log('Kodi Android skin: ' + text, xbmc.LOGINFO)
    except ImportError:
        pass


def fit(source, copy):
    """Write the fresh copy's portrait pages for this screen before Kodi loads them: Kodi reads a skin's canvas size only when it loads it."""
    if Path(source).name != 'skin.arctic.fuse.3':
        return
    import portrait
    if portrait.HEIGHT == 2090 and not portrait.TABLET:
        return
    import xbmcvfs
    began = time.monotonic()
    portrait.build(copy, xbmcvfs.translatePath('special://profile/'))
    say('pages drawn %d x %d in %.1f s' % (portrait.WIDTH, portrait.HEIGHT, time.monotonic() - began))


def use(module):
    """Give bootstrap.py these versions; folders that are not inside the app keep its own."""
    tree_digest, copy_verified, packaged_reader = module['tree_digest'], module['copy_verified'], module['packaged_reader']

    def android_tree_digest(root):
        entries = packaged(root)
        return tree_digest(root) if entries is None else digest(root, entries)

    def android_copy_verified(source, destination, workers=4):
        entries = packaged(source)
        if entries is None:
            return copy_verified(source, destination, workers)
        result = digest(source, entries, destination, workers)
        try:
            fit(source, destination)
        except Exception as error:          # the pages still work, a little stretched; the next start writes them again
            say('pages not fitted to the screen: %r' % error)
        return result

    def android_reader(source):
        opened = []         # the APK is opened at the first file, not at a start that has nothing to do

        def read(name):
            if not opened:
                entries = packaged(source)
                opened.append(packaged_reader(source) if entries is None else reader(source, entries))
            return opened[0](name)
        return read
    module['tree_digest'], module['copy_verified'], module['packaged_reader'] = android_tree_digest, android_copy_verified, android_reader

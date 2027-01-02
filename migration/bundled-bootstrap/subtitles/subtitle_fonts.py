"""The five numbered subtitle fonts the app brings (migration/subtitle-fonts): Kodi only lists fonts it finds in special://home/media/Fonts
when it starts, never the app bundle's media/Fonts, so the service copies them there at launch. They show in Settings > Player >
Subtitles > Font from the next launch (desktop rig, 2026-11-30)."""
import os
import shutil


def install(source, target, listdir=os.listdir, makedirs=os.makedirs, size=os.path.getsize, exists=os.path.exists, copy=shutil.copyfile):
    """Copies the app's numbered fonts (1-Inter.ttf ...) that are missing or changed into target; returns the names copied."""
    try:
        names = sorted(n for n in listdir(source) if n.lower().endswith('.ttf') and n[:1].isdigit())
    except OSError:
        return []
    copied = []
    for name in names:
        src, dst = os.path.join(source, name), os.path.join(target, name)
        try:
            if exists(dst) and size(dst) == size(src):
                continue
            makedirs(target, exist_ok=True)
            copy(src, dst)
            copied.append(name)
        except OSError:
            continue
    return copied


def run(xbmc, xbmcvfs):
    copied = install(xbmcvfs.translatePath('special://xbmc/media/Fonts'), xbmcvfs.translatePath('special://home/media/Fonts'))
    if copied:
        xbmc.log('Kodi iOS subtitle fonts: copied %d to special://home/media/Fonts (listed from the next launch)' % len(copied), xbmc.LOGINFO)
    return copied

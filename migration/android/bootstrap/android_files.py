"""Android: files a person can find again. Other apps cannot open Kodi's own folder (Android/data) since Android 11, so the diagnostic log goes to
the phone's Download folder and add-on zips are looked for there. Added by scripts/android_payload.py; not in the iPhone app."""
import os
from pathlib import Path

DOWNLOADS = '/storage/emulated/0/Download'


def shared(name):
    """The folder of this name in Download, made if needed; None when Android does not let Kodi write there."""
    folder = Path(DOWNLOADS) / name
    try:
        folder.mkdir(parents=True, exist_ok=True)
        mark = folder / '.kodi'
        mark.write_text('')
        mark.unlink()
        return folder
    except OSError:
        return None


def where(path):
    folder = os.path.dirname(str(path))
    return 'It is in your Download folder, under %s.' % os.path.basename(folder) if folder.startswith(DOWNLOADS + '/') else 'It is in %s.' % folder

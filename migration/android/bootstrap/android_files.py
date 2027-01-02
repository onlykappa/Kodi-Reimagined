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


def pick(dialog, heading, mask):
    """The file a person chooses, starting in Download; '' when they go back. Kodi's own window then answers with the folder it began in."""
    chosen = dialog.browse(1, heading, 'files', mask, False, False, DOWNLOADS + '/')
    return '' if not chosen or chosen.rstrip('/') == DOWNLOADS else chosen


def export_folder(dialog, title):
    """Where an export goes: Download itself, so nobody has to find a folder. '' (and a card saying why) when Android does not let Kodi write there."""
    if shared(''):
        return DOWNLOADS
    dialog.ok(title, _say('Allow Kodi to use your files, then try again.'))
    return ''


def _say(text):
    try:
        from reimagined_words import t
    except ImportError:
        return text
    return t(text)


def where(path):
    folder = os.path.dirname(str(path))
    return _say('It is in your Download folder, under %s.') % os.path.basename(folder) if folder.startswith(DOWNLOADS + '/') else _say('It is in %s.') % folder


def report(path):
    """The end of the card that says where the log was saved."""
    return where(path) + ' ' + _say('Share this .log when reporting a problem.')

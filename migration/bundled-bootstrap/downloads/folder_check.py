"""Can something be saved in this folder? Answered by trying, because the system's word is not enough: Windows' Controlled folder access says "not found" (2) for a new file in a folder that is there
(HOME PC, 2026-12-30: Videos). One small file is made and taken away again. For every folder of downloads: this PC's or phone's own (pc_downloads, own_download) and the one for P2P. No Kodi
imports. Python 3.8."""
import errno
import json
import os
import uuid

from reimagined_words import t

FINE, MISSING, REFUSED = '', 'missing', 'refused'


def on_pc():
    return os.name == 'nt'


def _make(path):
    with open(path, 'wb') as handle:
        handle.write(b'x')


REMEMBERED = 'KodiIOS.Folders.Refused'      # Home window: the folders Windows refused in this run of Kodi. Each of our scripts is a Python of its own, so a variable would not do
_here = {}


def _home():
    try:
        import xbmcgui
        return xbmcgui.Window(10000)
    except Exception:      # noqa: BLE001 - outside Kodi
        return None


def _known():
    try:
        kept = json.loads(_home().getProperty(REMEMBERED) or '[]')
        return kept if isinstance(kept, list) else []
    except Exception:      # noqa: BLE001
        return _here.get('refused', [])


def refused_before(folder):
    """Did Windows refuse this folder in this run of Kodi? Nothing is tried."""
    return os.path.normcase(str(folder or '')) in _known()


def _note(folder, refused):
    name, known = os.path.normcase(str(folder)), _known()
    if refused != (name in known):
        known = known + [name] if refused else [other for other in known if other != name]
        _here['refused'] = known
        try:
            _home().setProperty(REMEMBERED, json.dumps(known))
        except Exception:      # noqa: BLE001
            pass


def forget():
    """Every folder is tried again (Try again on a download)."""
    _here.clear()
    try:
        _home().clearProperty(REMEMBERED)
    except Exception:      # noqa: BLE001
        pass


def once(folder, ask=False, leave=True):
    """look(), but a folder Windows refused before is not tried again: each try can put up Windows' own notice. `ask`: try it all the same (Download was pressed).
    `leave` False: a folder that was not there before is taken away again."""
    if not ask and refused_before(folder):
        return REFUSED
    there = os.path.isdir(str(folder or ''))
    state = look(folder)
    if state == FINE and not leave and not there:
        try:
            os.rmdir(folder)
        except OSError:
            pass
    _note(folder, state == REFUSED)
    return state


def look(folder, make=_make):
    """-> FINE, MISSING (its drive, or the folder it goes into, is not there) or REFUSED (it is there, and the device does not let Kodi save in it). Makes the folder when it can.
    A full disk is FINE: the download says that itself, with how much is missing."""
    folder = str(folder or '')
    if not folder:
        return MISSING
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, '.kodi-%s.tmp' % uuid.uuid4().hex[:8])
        try:
            make(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
    except (FileExistsError, NotADirectoryError):      # a file has its name
        return MISSING
    except OSError as error:
        if error.errno == errno.ENOSPC:
            return FINE
        above = os.path.dirname(folder.rstrip('\\/')) or folder
        return REFUSED if os.path.isdir(folder) or os.path.isdir(above) else MISSING
    return FINE


def words(state, folder):
    """What to say and what to do about it; '' when all is well. The folder is named by its last two parts only."""
    if state == FINE:
        return ''
    if not on_pc():      # the folder there is the app's own, nobody can choose another
        return t('This phone does not let Kodi save here. Restart Kodi, then try again.')
    if state == MISSING:
        return t('The folder for downloads cannot be used. Choose another one in Where downloads go.')
    import download_route
    return t('Windows does not let Kodi save in %s. Choose another folder in Where downloads go, or allow Kodi in Windows Security.') % download_route.short_path(folder)

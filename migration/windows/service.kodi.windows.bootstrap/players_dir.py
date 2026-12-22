"""TMDb Helper looks for player files in special://home/addons/plugin.video.themoviedb.helper/resources/players/ on every play. The portable home has no such folder (the add-on itself is in
the install's addons folder), so every play logged two "XFILE::CDirectory::GetDirectory - Error getting ...resources/players/" errors (PC 2026-12-14, item E; the iPhone build had the same
and ships an empty folder, roadmap 1C.3). This makes the folder with a README so the read finds a folder. It never adds an addon.xml, so Kodi does not see a second copy of the add-on.
Compatible with Kodi's embedded Python 3.8.
"""
import os

README = 'The player files of this app are bundled inside the add-on. This folder is empty on purpose, so TMDb Helper finds a folder to read.\n'


def ensure(home, log=None):
    """Creates <home>/addons/plugin.video.themoviedb.helper/resources/players/README.txt when it is missing. True when it made it, False when it was there or could not be made."""
    folder = os.path.join(home, 'addons', 'plugin.video.themoviedb.helper', 'resources', 'players')
    note = os.path.join(folder, 'README.txt')
    try:
        if os.path.isfile(note):
            return False
        os.makedirs(folder, exist_ok=True)
        with open(note, 'w') as handle:
            handle.write(README)
        if log:
            log('Kodi Windows players folder: made the empty TMDb Helper players folder')
        return True
    except OSError as error:
        if log:
            log('Kodi Windows players folder: ' + type(error).__name__)
        return False

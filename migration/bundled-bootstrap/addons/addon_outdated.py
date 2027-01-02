"""Add-on Updates, pure logic (no Kodi): the add-ons Kodi lists as outdated, the line that says when the check last ran,
and the stamp that remembers it. addon_updates.py (the page) reads Kodi through JSON-RPC and draws the result.

Kodi's list is its own directory addons://outdated/ (AddonsDirectory.cpp): one file per outdated add-on, plus the
entries "Update all" and "Allow updates" that are not add-ons."""
import json
import os
from reimagined_words import t

LISTING = 'addons://outdated/'
SPECIAL = ('update_all', 'update_allowed')
WAITING = 'KodiIOS.Addons.Waiting'      # on the Home window: how many of the person's own add-ons have an update; empty for none
ANY = '!String.IsEmpty(Window(Home).Property(%s))' % WAITING      # for the pages
NUMBER = '$INFO[Window(Home).Property(%s)]' % WAITING


def own(ids, folders):
    """Of these add-ons, in Kodi's order, the ones the person put in. What comes with the app updates with the app (Sir, 2026-12-31, build 1388: "it still says like i gotta update
    addons?"; Windows has the same rule in windows_updates.mine, and only YouTube is different there: the phones leave it out too). folders: where the app's own copies lie, the
    app's add-ons folder and the ones it copies into the person's folder (payload). A library an add-on of theirs brought along is theirs."""
    return [i for i in ids if not any(os.path.isfile(os.path.join(str(folder), i, 'addon.xml')) for folder in folders)]


def app_folders(xbmcvfs):
    return (xbmcvfs.translatePath('special://xbmc/addons/'), xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/payload/'))


def publish(home, count):
    text = str(count) if count else ''
    if home.getProperty(WAITING) != text:
        home.setProperty(WAITING, text)


class Watch:
    """Keeps WAITING right. step() is cheap: Kodi's list is asked only when Kodi's own number changed, or when `again` (an add-on came, went or was updated)."""
    def __init__(self, xbmc, home, xbmcvfs):
        self.xbmc, self.home, self.xbmcvfs, self.kodis = xbmc, home, xbmcvfs, None

    def step(self, again=False):
        number = self.xbmc.getInfoLabel('System.AddonUpdateCount') or ''
        if not number or (number == self.kodis and not again):
            return
        ids = []
        if number != '0':
            dirs, files = self.xbmcvfs.listdir(LISTING)
            ids = ids_from_listing(list(dirs) + list(files))
        mine = own(ids, app_folders(self.xbmcvfs))
        publish(self.home, len(mine))
        if number != self.kodis:
            self.xbmc.log('Kodi iOS add-ons: Kodi knows %d newer versions, %d of them for add-ons the person put in' % (len(ids), len(mine)), self.xbmc.LOGINFO)
        self.kodis = number


def updates(files):
    """[{'id', 'name', 'icon'}] for the add-ons in a Files.GetDirectory 'files' list, in Kodi's order."""
    out = []
    for item in files or []:
        path = str(item.get('file') or '')
        if not path.startswith(LISTING):
            continue
        add_on = path[len(LISTING):].strip('/')
        if not add_on or add_on in SPECIAL:
            continue
        out.append({'id': add_on, 'name': str(item.get('label') or add_on), 'icon': str(item.get('thumbnail') or '')})
    return out


def ids_from_listing(entries):
    """Add-on ids from the names Kodi's own listing gives back (xbmcvfs.listdir of addons://outdated/: bare ids, or whole paths), in Kodi's order, without the
    "Update all" / "Allow updates" entries. ISSUE-506 (owner screenshot IMG_0740, build 792): the page asked JSON-RPC Files.GetDirectory, which Kodi 21.3 refuses for
    addons://outdated/ (CFileUtils::RemoteAccessAllowed lists only a few paths, among the add-on ones only addons://sources), so the list was never readable."""
    out = []
    for entry in entries or []:
        text = str(entry or '').strip()
        if text.startswith(LISTING):
            text = text[len(LISTING):]
        add_on = text.strip('/').rsplit('/', 1)[-1]
        if add_on and add_on not in SPECIAL and add_on not in out:
            out.append(add_on)
    return out


# ISSUE-499: the app's own patched copies (pinned_addons.PATCHED). A repository update would replace them with copies without the fixes.
PINNED = ('plugin.googledrive', 'script.module.clouddrive.common', 'plugin.video.elementum', 'script.elementum.burst')


def rows(ids, details):
    """[{'id','name','icon','version'}] for the outdated ids; `details` is Addons.GetAddons' list ({'addonid','name','thumbnail','version'}). An id Kodi does not describe shows its id."""
    known = {str(d.get('addonid') or ''): d for d in details or []}
    out = []
    for add_on in ids:
        d = known.get(add_on) or {}
        pinned = add_on in PINNED
        out.append({'id': add_on, 'pinned': pinned, 'name': str(d.get('name') or add_on) + (' ' + t('(kept by the app)') if pinned else ''), 'icon': str(d.get('thumbnail') or ''), 'version': str(d.get('version') or '')})
    return out


def ago(seconds):
    """'just now', '1 minute ago', '3 hours ago', '2 days ago'."""
    seconds = max(0, int(seconds))
    for size, unit in ((86400, 'day'), (3600, 'hour'), (60, 'minute')):
        if seconds >= size:
            n = seconds // size
            return t('%%d %s%s ago' % (unit, '' if n == 1 else 's')) % n
    return t('just now')


def status(stamp, now, count, failed=False):
    """The line under the page title (board 12). stamp: when Check Now last ran (epoch seconds), or None if it never has.
    count: outdated add-ons shown; failed: Kodi's list could not be read."""
    if failed:
        return t("Could not read Kodi's add-on list. Tap Check Now to try again.")
    if stamp is None:
        when = t('Not checked from here yet') if count else t('Tap Check Now to look for updates')
    else:
        when = t('Checked %s') % ago(now - stamp)
    if count:
        return when + '. ' + t('Tap an add-on to update it.')
    return when + '. ' + t('Add-ons update on their own when a new version is out.')


def parse_stamp(text):
    """Epoch seconds from the stamp file, or None when it is missing or unreadable."""
    try:
        return float(json.loads(text)['checked'])
    except Exception:
        return None


def stamp_text(now):
    return json.dumps({'checked': int(now)})

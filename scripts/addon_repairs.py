"""Our repairs to other people's add-ons that every device needs, in one list (Version 1.5). Until then nine of them stood in the Windows packer and two were called only there,
so the phones never got them.

    run(addons, device)      puts them in, in the order of REPAIRS, and gives their names back
    check(addons, device)    asks the finished files for every one of them; one that is missing stops the build

A repair that a device does not need stands in NOT_ON with the reason. Used by windows_payload.py, build_customized_ipa.py and android_payload.py; what an add-on's new version
does to them is tried with addon_fixes.py.
"""
from pathlib import Path
from typing import NamedTuple, Callable, Tuple

import addon_own_paths

HELPER, LIBRARY, TRAKT = 'plugin.video.themoviedb.helper', 'script.module.jurialmunkey', 'script.trakt'
DRIVE, DRIVE_LIBRARY, YOUTUBE = 'plugin.googledrive', 'script.module.clouddrive.common', 'plugin.video.youtube'
DEVICES = ('windows', 'iphone', 'android')


def open_resources(addons):
    """An add-on a person installs keeps its own `resources` package. Kodi orders the Python paths by name, and ours (<app>\\addons) comes before theirs
    (portable_data\\addons), so the cloud drive library's empty resources/__init__.py hid theirs: OneDrive died with "No module named 'resources.lib'".
    Nothing imports it from the library; its files are read by path."""
    (addons/'script.module.clouddrive.common/resources/__init__.py').unlink(missing_ok=True)


LIVE_LANGUAGE = '''
    @property
    def language(self):      # KODI-WINDOWS 1.3: asked each time: the background service makes this object once and lives on through a language change
        return self._language or get_language()

    @property
    def mapper(self):
        if getattr(self, '_mapper_language', None) != self.language:
            self.__dict__.pop('genres', None)      # the genre names are kept in memory too
            self._mapper_language, self._mapper = self.language, ItemMapper(self.language, self.genres)
        return self._mapper
'''


READ_AGAIN = '''

_get_language = get_language


def get_language():      # KODI-WINDOWS 1.3: Kodi reads the settings once per Addon object and this one lives as long as the interpreter: a new one after each language change
    import xbmcaddon
    import xbmcgui
    stamp = xbmcgui.Window(10000).getProperty('KodiReimagined.HelperLanguage')
    if stamp != getattr(KODIPLUGIN, '_language_stamp', ''):
        KODIPLUGIN._addon = xbmcaddon.Addon('plugin.video.themoviedb.helper')
        KODIPLUGIN._language_stamp = stamp
    return _get_language()
'''


def follow_language(addons):
    """Version 1.3: TMDb Helper read its language once, when Python first loaded it; its interpreters live on (reuselanguageinvoker), so a change was only seen after a restart.
    Its background service also keeps one requester for the whole run: it went on asking in the old language and saved the answers as the new one."""
    api = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api'
    changes = {}
    for name, kept, becomes in (('tmdb/api.py', 'self.language = language\n', 'self.language = language or get_language()\n'),
                                ('fanarttv/api.py', "self.language = language[:2] if language else 'en'", "self.language = (language or get_language() or 'en')[:2]")):
        text = (api / name).read_bytes().decode('utf-8').replace('\r\n', '\n')
        if text.count('language=get_language()') != 1 or text.count(kept) != 1:
            raise ValueError('TMDb Helper %s changed: the language hook needs a new anchor' % name)
        text = text.replace('language=get_language()', 'language=None')
        if name == 'tmdb/api.py':
            old = ('    @property\n    def mapper(self):\n        try:\n            return self._mapper\n        except AttributeError:\n'
                   '            self._mapper = ItemMapper(self.language, self.genres)\n            return self._mapper\n')
            if text.count(old) != 1:
                raise ValueError('TMDb Helper %s changed: the language hook needs a new anchor' % name)
            text = text.replace(kept, 'self._language = language\n').replace(old, LIVE_LANGUAGE.lstrip('\n'))
        else:
            text = text.replace(kept, becomes)
        changes[api / name] = text
    plugin = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/addon/plugin.py'
    text = plugin.read_bytes().decode('utf-8').replace('\r\n', '\n')
    if text.count('def get_language():\n') != 1 or text.count("\nKODIPLUGIN = ") != 1 or "KODIPLUGIN.get_setting('language'" not in text:
        raise ValueError('TMDb Helper plugin.py changed: the language hook needs a new anchor')
    changes[plugin] = text.rstrip('\n') + '\n' + READ_AGAIN
    for path, text in changes.items():       # both checked before either is written
        path.write_bytes(text.encode('utf-8'))


NO_EMPTY_LISTS = '''
    # KODI-WINDOWS 1.3: when its requests fail, TMDb Helper gets an empty list and kept it for six hours: Home stayed blank long after the connection was back.
    # An empty list is neither saved nor read back.
    def get_cache(self, *args, **kwargs):
        found = super().get_cache(*args, **kwargs)
        return None if isinstance(found, dict) and found.get('items') == [] else found

    def _set_cache(self, my_object, *args, **kwargs):
        if not (isinstance(my_object, dict) and my_object.get('items') == []):
            super()._set_cache(my_object, *args, **kwargs)
'''


REPLACE_OLD_LANGUAGE = "        deletion = self.del_cached_data(item_id) if delete_cascade or self.get_cached('baseitem', item_id, 'language') not in (None, language) else None\n"


def one_language_per_answer(addons):
    """Version 1.3: details asked for before a language change and answered after it were saved as the new language's. They are dropped and asked again next time.
    A record is also only ever filled where empty, so a title with no text in the new language kept the old one: a record in another language is removed before the new one is written."""
    path = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/items/database/baseitem_factories/concrete_classes/baseclass.py'
    text = path.read_bytes().decode('utf-8').replace('\r\n', '\n')
    anchor = ('    def try_cached_data(self, return_data=False, return_queue=False):\n        online_data_mapped = self.online_data_mapped\n'
              '        if not online_data_mapped:\n')
    write = "        deletion = self.del_cached_data(item_id) if delete_cascade else None\n"
    if text.count(anchor) != 1 or text.count(write) != 1:
        raise ValueError('TMDb Helper baseclass.py changed: the one-language hook needs a new anchor')
    text = text.replace(write, REPLACE_OLD_LANGUAGE)
    path.write_bytes(text.replace(anchor, '    def try_cached_data(self, return_data=False, return_queue=False):\n'
                                  '        asked_in = self.language      # KODI-WINDOWS 1.3\n        online_data_mapped = self.online_data_mapped\n'
                                  '        if not online_data_mapped or self.language != asked_in:\n').encode('utf-8'))


LATIN_TITLES = '''    def get_response_json(self, *args, **kwargs):
        # KODI-WINDOWS 1.3: with no title in the chosen language TMDb sends the original one, which our font draws as boxes in another alphabet
        data = super().get_response_json(*args, **kwargs)
        if self.iso_language == 'en' or not isinstance(data, dict):
            return data
        items = data.get('results') if isinstance(data.get('results'), list) else [data]
        boxes = [(i, k) for i in items if isinstance(i, dict) for k in ('title', 'name') if isinstance(i.get(k), str) and _unreadable(i[k])]
        if boxes:
            asked = dict(self.configure_request_kwargs(dict(kwargs)), language='en-US')
            english = self.get_api_request_json(self.get_request_url(*args, **asked)) or {}
            english = english.get('results') if isinstance(english.get('results'), list) else [english]
            known = {i.get('id'): i for i in english if isinstance(i, dict)}
            for item, key in boxes:
                text = (known.get(item.get('id')) or {}).get(key)
                if isinstance(text, str) and text and not _unreadable(text):
                    item[key] = text
        return data

'''
UNREADABLE = '''def _unreadable(text):
    # letters, and none of them Latin, Greek or Cyrillic
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and not any(c < '\\u0530' or '\\u1e00' <= c < '\\u2000' for c in letters)


'''


def latin_titles(addons):
    path = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api/tmdb/api.py'
    text = path.read_bytes().decode('utf-8').replace('\r\n', '\n')
    anchor = "    def configure_request_kwargs(self, kwargs):\n        kwargs['region']"
    if text.count(anchor) != 1 or text.count('ATR_STANDARD = 0\n') != 1:
        raise ValueError('TMDb Helper api.py changed: the readable title hook needs a new anchor')
    path.write_bytes(text.replace(anchor, LATIN_TITLES + anchor).replace('ATR_STANDARD = 0\n', UNREADABLE + 'ATR_STANDARD = 0\n').encode('utf-8'))


def keep_empty_lists_out(addons):
    path = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/files/bcache.py'
    text = path.read_bytes().decode('utf-8').replace('\r\n', '\n')
    anchor = '        kodi_traceback(exc, log_msg)\n'
    if text.count(anchor) != 1:
        raise ValueError('TMDb Helper bcache.py changed: the empty list hook needs a new anchor')
    path.write_bytes(text.replace(anchor, anchor + NO_EMPTY_LISTS).encode('utf-8'))


HELPER_FOLDERS = (('movies_library', '32653', None, 'Movies folder'), ('tvshows_library', '32075', '#32991', 'TV shows folder'))      # None: its own words say it since 6.22
HELPER_KEYS = ('omdb_apikey', 'ratingposterdb_apikey', 'fanarttv_clientkey')


def plain_helper_settings(addons):
    """TMDb Helper's settings page (Sir, 2026-12-23: the Movies and TV rows "are a bit weird"): those rows say Movies folder and TV shows folder and hide the special:// path, and typed
    keys are shown as dots. Only names, <hidevalue> and <hidden> change. Everything is checked before a file is written; anything unexpected stops the build."""
    resources = addons / 'plugin.video.themoviedb.helper' / 'resources'
    page, words = resources / 'settings.xml', resources / 'language/resource.language.en_gb/strings.po'
    old, strings = page.read_bytes().decode('utf-8'), words.read_bytes().decode('utf-8')
    text = old

    def stop(what):
        raise ValueError('TMDb Helper settings changed: %s. Nothing was written; look at plain_helper_settings in addon_repairs.py' % what)

    def change(ident, pairs):
        nonlocal text
        start = text.find('<setting id="%s"' % ident)
        end = text.find('</setting>', start)
        if start < 0 or end < 0 or text.count('<setting id="%s"' % ident) != 1:
            stop('%s is not there once' % ident)
        body = text[start:end]
        for before, after in pairs:
            if body.count(before) != 1:
                stop('%s has no single %s' % (ident, before))
            body = body.replace(before, after)
        text = text[:start] + body + text[end:]

    for ident, label, number, name in HELPER_FOLDERS:
        change(ident, (('<control type="button" format="path">', '<control type="button" format="path"><hidevalue>true</hidevalue>'),))
        if number is None:
            if 'msgctxt "#%s"\nmsgid "%s"\n' % (label, name) not in strings.replace('\r\n', '\n'):
                stop('%s is no longer called %s' % (ident, name))
            continue
        change(ident, (('type="path" label="%s"' % label, 'type="path" label="%s"' % number[1:]), ('<heading>%s</heading>' % label, '<heading>%s</heading>' % number[1:])))
        if 'msgctxt "%s"' % number in strings:
            stop('the word number %s is taken' % number)
        strings = strings.rstrip() + '\n\nmsgctxt "%s"\nmsgid "%s"\nmsgstr ""\n' % (number, name)
    for ident in HELPER_KEYS:
        change(ident, (('<control type="edit" format="string">', '<control type="edit" format="string"><hidden>true</hidden>'),))
    if helper_settings(old) != helper_settings(text):
        stop('a setting would not stay the same')
    page.write_bytes(text.encode('utf-8'))
    words.write_bytes(strings.encode('utf-8'))


SCRIPT_PAGES = '''

def is_script_page(window_id):
    """KODI-WINDOWS: a page a script opened (13000-13099). Kodi frees it when it closes, and xbmcgui.Window(id) keeps a bare pointer to it: read from
    another thread at that moment, Kodi crashed (Sir's PC, 2026-12-23). Kodi's own windows are never freed."""
    try:
        return 13000 <= int(window_id) < 13100
    except (TypeError, ValueError):
        return False


def read_script_page(window_id, name):
    """Its property, asked from Kodi by number: no window is held. The question is asked under Kodi's screen lock; a page without it is never read."""
    path = f'Window({int(window_id)}).Property({name})'
    return xbmc.getInfoLabel(path) if xbmc.getCondVisibility(f'!String.IsEmpty({path})') else ''


class NoWindow():
    """Stands in for a page that is left alone."""
    def getProperty(self, name):
        return ''

    def setProperty(self, name, value):
        return

    def clearProperty(self, name):
        return
'''


TRAKT_IDLE = {
    'default.py': (
        ('from resources.lib.service import traktService\n', ''),
        ("    traktService().run()\n",
         "    if getSetting('authorization'):   # Kodi Reimagined: nobody signed in to Trakt, nothing runs; the sign-in starts it (script.py)\n"
         "        from resources.lib.service import traktService\n"
         "        traktService().run_signed_in()\n")),
    'resources/lib/service.py': (
        ('import xbmcgui\n', 'import xbmcaddon\nimport xbmcgui\n'),
        ('    def run(self) -> None:\n        startup_delay',
         '    # Kodi Reimagined: the service runs only while someone is signed in to Trakt. script.py starts it for a sign-in and hands it over as `first`.\n'
         '    def run_signed_in(self, first: Optional[Dict] = None) -> None:\n'
         '        home = xbmcgui.Window(10000)\n'
         '        if home.getProperty("KodiIOS.TraktService"):\n'
         '            if first:\n'
         '                self.dispatchQueue.append(first)\n'
         '            return\n'
         '        home.setProperty("KodiIOS.TraktService", "1")\n'
         '        try:\n'
         '            self.run(first)\n'
         '        except BaseException:   # ended by run() itself otherwise: a new sign-in may already have started the next one\n'
         '            home.clearProperty("KodiIOS.TraktService")\n'
         '            raise\n\n'
         '    def run(self, first: Optional[Dict] = None) -> None:\n        startup_delay'),
        ('        self.dispatchQueue.purge()\n', '        self.dispatchQueue.purge()\n        if first:\n            self.dispatchQueue.append(first)\n'),
        ('                globals.traktapi = traktAPI(True)\n',
         '                self.Monitor.sign_in_until = time.time() + 660   # a code stays good for ten minutes, also after its page was closed\n'
         '                globals.traktapi = traktAPI(True)\n'
         '                self.scrobbler.traktapi = globals.traktapi   # upstream keeps the signed-out one until the next start\n'
         '                if globals.traktapi.authorization:\n'
         '                    self.Monitor.sign_in_until = 0\n'),
        ('                # Abort was requested while waiting. We should exit\n                break\n',
         '                # Abort was requested while waiting. We should exit\n                break\n'
         '            if self.Monitor.signed_out():\n                break\n'),
        ('        logger.debug("Beginning shut down.")\n', '        logger.debug("Beginning shut down.")\n        xbmcgui.Window(10000).clearProperty("KodiIOS.TraktService")\n'),
        ('    scanning_video: bool = False\n\n    def __init__',
         '    scanning_video: bool = False\n    changed: bool = True\n    look_at: float = 0\n    sign_in_until: float = 0\n\n'
         '    def onSettingsChanged(self) -> None:\n        self.changed = True\n\n'
         '    def signed_out(self) -> bool:\n'
         '        now = time.time()\n'
         '        if now < self.sign_in_until or not (self.changed or now >= self.look_at):\n            return False\n'
         '        self.changed, self.look_at = False, now + 60\n'
         '        return not xbmcaddon.Addon("script.trakt").getSetting("authorization").strip()   # a new object: this one\'s copy can be old\n\n'
         '    def __init__')),
    'resources/lib/script.py': (
        ('import xbmc\n', 'import xbmc\nimport xbmcaddon\nimport xbmcgui\n'),
        ("    q = sqlitequeue.SqliteQueue()\n    if 'action' in data:\n",
         "    if 'action' in data and not xbmcgui.Window(10000).getProperty('KodiIOS.TraktService'):\n"
         "        # Kodi Reimagined: the service is not running (nobody is signed in). A sign-in starts it, right here; anything else has no one to do it for.\n"
         "        if data['action'] == 'auth_info' or xbmcaddon.Addon('script.trakt').getSetting('authorization'):\n"
         "            from resources.lib.service import traktService\n"
         "            traktService().run_signed_in(data)\n"
         "        return\n\n"
         "    q = sqlitequeue.SqliteQueue()\n    if 'action' in data:\n")),
}


def trakt_when_signed_in(addons):
    """Sir, 2026-12-26: Trakt "should only be checking when signed in". Its service looked at its list once a second on every PC, also without an account. It now ends at once when nobody is
    signed in, starts with the sign-in, without a restart, and ends within a minute of a sign-out. Marking while playing and Sync now go the same way as before."""
    for name, changes in TRAKT_IDLE.items():
        path = addons / 'script.trakt' / name
        text = path.read_text(encoding='utf-8')
        if 'run_signed_in' in text:
            continue
        for old, new in changes:
            if text.count(old) != 1:
                raise ValueError('Trakt differs from the pinned version: ' + name + ': ' + old.strip()[:60])
            text = text.replace(old, new)
        path.write_text(text, encoding='utf-8', newline='\n')


DRIVE_START = '''from clouddrive.common.service.download import DownloadService
from clouddrive.common.service.source import SourceService
from clouddrive.common.service.utils import ServiceUtil
from resources.lib.provider.googledrive import GoogleDrive
from clouddrive.common.service.export import ExportService
from clouddrive.common.service.player import PlayerService


if __name__ == '__main__':
    ServiceUtil.run([DownloadService(GoogleDrive), SourceService(GoogleDrive),
                     ExportService(GoogleDrive), PlayerService(GoogleDrive)])'''
DRIVE_WAIT = '''# Kodi Reimagined (Sir, 2026-12-26: "it can be off until someones signed in"): no account, no services. Nothing of the add-on is loaded and no port is
# opened until an account is saved; then they start by themselves, without a restart. The account file's date is all that is looked at.
import os
import sqlite3


def mark(folder):
    found = []
    for name in ('accounts.db', 'accounts.db-wal', 'accounts.cfg'):
        try:
            state = os.stat(os.path.join(folder, name))
            found.append((state.st_mtime, state.st_size))
        except OSError:
            found.append(None)
    return found


def signed_in(folder):
    if os.path.isfile(os.path.join(folder, 'accounts.cfg')):      # an old install: the add-on moves it into the database itself
        return True
    path = os.path.join(folder, 'accounts.db')
    if not os.path.isfile(path):
        return False
    try:
        con = sqlite3.connect(path, timeout=5)
        try:
            return con.execute('select 1 from store limit 1').fetchone() is not None
        finally:
            con.close()
    except sqlite3.Error as error:
        return 'no such table' not in str(error)      # unreadable just now: the services run, as they always did


def wait_for_account(folder, wait):
    """True once an account is saved, False when Kodi closes first."""
    seen = None
    while True:
        now = mark(folder)
        if now != seen:
            seen = now
            if signed_in(folder):
                return True
        if wait(3):
            return False


def main():
    import xbmc
    import xbmcaddon
    import xbmcvfs
    if not wait_for_account(xbmcvfs.translatePath(xbmcaddon.Addon().getAddonInfo('profile')), xbmc.Monitor().waitForAbort):
        return
    from clouddrive.common.service.download import DownloadService
    from clouddrive.common.service.source import SourceService
    from clouddrive.common.service.utils import ServiceUtil
    from resources.lib.provider.googledrive import GoogleDrive
    from clouddrive.common.service.export import ExportService
    from clouddrive.common.service.player import PlayerService
    ServiceUtil.run([DownloadService(GoogleDrive), SourceService(GoogleDrive),
                     ExportService(GoogleDrive), PlayerService(GoogleDrive)])


if __name__ == '__main__':
    main()'''


def drive_when_signed_in(addons):
    """Google Drive's service waits for an account. The shared part's own service (script.module.clouddrive.common) already ends at once unless a saved source needs it
    (build_customized_ipa.DRIVE_SERVICE_FILTER)."""
    path = addons / 'plugin.googledrive/service.py'
    text = path.read_text(encoding='utf-8')
    if DRIVE_WAIT in text:
        return
    if text.count(DRIVE_START) != 1:
        raise ValueError('Google Drive differs from the pinned version: service.py')
    path.write_text(text.replace(DRIVE_START, DRIVE_WAIT), encoding='utf-8', newline='\n')


def leave_script_pages(addons):
    """The crash of beta 3: TMDb Helper's two background threads (list items, pictures) ask five times a second for a property of the page on screen through
    xbmcgui.Window(id), with an id they read a moment earlier. No page of ours uses their data, so script pages are asked by number only, never opened."""
    words = addons / 'script.module.jurialmunkey/resources/modules/jurialmunkey/window.py'
    tools = addons / 'plugin.video.themoviedb.helper/resources/tmdbhelper/lib/monitor/listitemtools.py'
    poller = tools.with_name('pollerstate.py')
    changes = ((words, (
        ('DIALOG_ID_EXCLUDELIST = (9999, None, )\n', 'DIALOG_ID_EXCLUDELIST = (9999, None, )\n' + SCRIPT_PAGES),
        ("    def get_window_property(self, key, is_type=None, is_home=False, is_id=0):\n",
         "    def get_window_property(self, key, is_type=None, is_home=False, is_id=0):\n"
         "        page = 0 if is_home and not is_id else is_id or self.current_window\n"
         "        if is_script_page(page):\n"
         "            return try_type(read_script_page(page, f'TMDbHelper.{key}'), is_type or str)\n"),
        ("        window_id = get_current_window()\n    try:\n",
         "        window_id = get_current_window()\n        if is_script_page(window_id):\n            return\n    try:\n"),
        ("        try:\n            return xbmcgui.Window(get_current_window(get_dialog=get_dialog)) if use_current_window else self.property_window\n",
         "        window_id = get_current_window(get_dialog=get_dialog) if use_current_window else 0\n"
         "        if is_script_page(window_id):\n            return NoWindow()\n"
         "        try:\n            return xbmcgui.Window(window_id) if use_current_window else self.property_window\n"))),
        (poller, (
            ("from jurialmunkey.window import DIALOG_ID_EXCLUDELIST\n", "from jurialmunkey.window import DIALOG_ID_EXCLUDELIST, is_script_page, read_script_page\n"),
            ("    def get_widget_container(self):\n        try:\n",
             "    def get_widget_container(self):\n        if self.is_local_widget_container and is_script_page(self.current_window_id):\n"
             "            return try_int(read_script_page(self.current_window_id, 'TMDbHelper.WidgetContainer'))\n        try:\n"))),
        (tools, (("    def add_item_listcontainer(self, listitem, window_id=None, container_id=None):\n",
                  "    def add_item_listcontainer(self, listitem, window_id=None, container_id=None):\n"
                  "        if 13000 <= int(window_id or self.cur_window or 0) < 13100:\n            return  # KODI-WINDOWS: a script's page, freed when it closes\n"),)))
    done = []
    for path, pairs in changes:                         # everything is checked before a file is written
        text = path.read_bytes().decode('utf-8').replace('\r\n', '\n')
        for before, after in pairs:
            if text.count(before) != 1:
                raise ValueError('%s changed: look at leave_script_pages in addon_repairs.py (%s)' % (path.name, before.strip().splitlines()[0]))
            text = text.replace(before, after)
        compile(text, path.name, 'exec')
        done.append((path, text))
    for path, text in done:
        path.write_bytes(text.encode('utf-8'))


def helper_settings(text):
    """Every setting with all that decides what is saved: its place, id, type, default and rules; without its name, its heading and the two flags."""
    import xml.etree.ElementTree as ET
    found = []
    for setting in ET.fromstring(text).iter('setting'):
        for control in setting.iter('control'):
            for child in list(control):
                if child.tag in ('heading', 'hidden', 'hidevalue'):
                    control.remove(child)
            control.text = (control.text or '').strip()
        found.append((setting.get('id'), setting.get('type'), setting.get('parent'), [''.join(ET.tostring(child, encoding='unicode').split()) for child in setting]))
    return found


class Repair(NamedTuple):
    function: Callable
    addons: Tuple[str, ...]
    why: str
    proof: tuple      # (file, text that is in it afterwards), one for every file it changes; None: the file is gone

    @property
    def name(self):
        return self.function.__name__


INSIDE = HELPER + '/resources/tmdbhelper/lib/'
REPAIRS = (
    Repair(trakt_when_signed_in, (TRAKT,), 'runs only while someone is signed in',
           tuple((TRAKT + '/' + name, 'run_signed_in') for name in TRAKT_IDLE)),
    Repair(drive_when_signed_in, (DRIVE,), 'waits for an account', ((DRIVE + '/service.py', DRIVE_WAIT),)),
    Repair(plain_helper_settings, (HELPER,), 'plain names in its settings, keys as dots',
           ((HELPER + '/resources/settings.xml', '<control type="edit" format="string"><hidden>true</hidden>'),
            (HELPER + '/resources/language/resource.language.en_gb/strings.po', 'msgctxt "#32991"\nmsgid "TV shows folder"\n'))),
    Repair(follow_language, (HELPER,), 'a language change without a restart',
           ((INSIDE + 'api/tmdb/api.py', LIVE_LANGUAGE), (INSIDE + 'api/fanarttv/api.py', "(language or get_language() or 'en')[:2]"), (INSIDE + 'addon/plugin.py', READ_AGAIN))),
    Repair(keep_empty_lists_out, (HELPER,), 'a failed request is not kept as an empty row', ((INSIDE + 'files/bcache.py', NO_EMPTY_LISTS),)),
    Repair(one_language_per_answer, (HELPER,), 'no old language after a change',
           ((INSIDE + 'items/database/baseitem_factories/concrete_classes/baseclass.py', REPLACE_OLD_LANGUAGE),)),
    Repair(latin_titles, (HELPER,), 'readable titles instead of boxes', ((INSIDE + 'api/tmdb/api.py', LATIN_TITLES),)),
    Repair(open_resources, (DRIVE_LIBRARY,), 'installed add-ons find their own resources', ((DRIVE_LIBRARY + '/resources/__init__.py', None),)),
    Repair(leave_script_pages, (HELPER, LIBRARY), 'the crash of 2026-12-23',
           ((LIBRARY + '/resources/modules/jurialmunkey/window.py', SCRIPT_PAGES), (INSIDE + 'monitor/pollerstate.py', 'is_script_page(self.current_window_id)'),
            (INSIDE + 'monitor/listitemtools.py', '13000 <= int(window_id or self.cur_window or 0) < 13100'))),
) + tuple(Repair(function, (ident,), 'finds its own files as a built-in add-on', tuple((ident + '/' + name, new) for name, _, new in addon_own_paths.CHANGES[ident]))
          for function, ident in ((addon_own_paths.paths_helper, HELPER), (addon_own_paths.paths_youtube, YOUTUBE)))
OWN_PATHS = ('paths_helper', 'paths_youtube')      # Windows puts these in later: YouTube comes in after the other add-ons
FIRST = tuple(r.name for r in REPAIRS if r.name not in OWN_PATHS)

# (a change of ours to somebody else's add-on, a device): why it is not there. The changes are those of addon_fixes.FIXES.
SAVED, NO_P2P, NOT_PACKED = 'the phone keeps its own saved lists', 'the phones have no P2P', 'the add-on is no longer packed'
NOT_ON = {(name, device): reason for names, devices, reason in (
    (('add_showcache',), ('iphone', 'android'), SAVED),
    (('patch_burst', 'patch_file_pick', 'patch_engine_hold'), ('iphone', 'android'), NO_P2P),
    (('paths_prism', 'paths_pov'), DEVICES, NOT_PACKED)) for name in names for device in devices}


def _wanted(device, only=None):
    if device not in DEVICES:
        raise ValueError('No such device: %s' % device)
    unknown = set(only or ()) - {r.name for r in REPAIRS}
    if unknown:
        raise ValueError('No such repair: %s' % ', '.join(sorted(unknown)))
    return [r for r in REPAIRS if (only is None or r.name in only) and (r.name, device) not in NOT_ON]


def _there(addons, repair):
    for ident in repair.addons:
        if not (addons / ident / 'addon.xml').is_file():
            raise ValueError('%s: %s is not in the app' % (repair.name, ident))


def _proven(addons, name, text):
    path = addons / name
    if text is None:
        return not path.is_file()
    return path.is_file() and text in path.read_bytes().decode('utf-8', 'replace').replace('\r\n', '\n')


def run(addons, device, only=None):
    """Most of them would refuse or repeat themselves a second time, so one that is there already stops the build before anything is written."""
    addons, wanted = Path(addons), _wanted(device, only)
    for repair in wanted:
        _there(addons, repair)
        if any(text is not None and _proven(addons, name, text) for name, text in repair.proof):
            raise ValueError('%s is in the app already' % repair.name)
    for repair in wanted:
        repair.function(addons)
    return [repair.name for repair in wanted]


def check(addons, device):
    """addons: a folder, or the add-ons inside a finished archive (zipfile.Path)."""
    addons = Path(addons) if isinstance(addons, str) else addons
    missing = []
    for repair in _wanted(device):
        _there(addons, repair)
        missing += ['%s (%s)' % (repair.name, name) for name, text in repair.proof if not _proven(addons, name, text)]
    if missing:
        raise ValueError('Repairs that are not in the finished app: %s' % ', '.join(missing))

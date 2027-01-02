"""TMDb Helper in Kodi's language, on every device (Version 1.5). Python 3.8 compatible.

Steps 1 to 4 of a language change, moved unchanged from the Windows language page (reimagined_language.details):
  1. TMDb Helper's own language setting,  2. its English plot fallback,  3. the stamp that makes it read the setting again (addon_repairs.follow_language waits for it),
  4. what was saved in the old language is forgotten (library names and plots, genre names, the rows' saved copies).
Windows calls apply() from its page; the phones have no such page, so their service calls watch(): at each start and now and then, when Kodi's language is not the one TMDb Helper
was last given, apply() runs once.
"""
from file_lock import replace as atomic_replace
import glob
import json
import os
import sqlite3
import time

HELPER = 'plugin.video.themoviedb.helper'
STAMP = 'KodiReimagined.HelperLanguage'      # Window(Home): new at every change, so TMDb Helper reads its language setting again (addon_repairs.follow_language)
# TMDb Helper's own language setting is a place in its list (resources/tmdbhelper/lib/addon/consts.py LANGUAGES); 18 is its default, en-US
HELPER_LANGUAGE = {'resource.language.en_gb': 18, 'resource.language.es_es': 20, 'resource.language.fr_fr': 27,
                   'resource.language.de_de': 11, 'resource.language.it_it': 33, 'resource.language.pt_pt': 49}
ENGLISH = 'resource.language.en_gb'
ART = 'special://profile/addon_data/service.kodi.ios.bootstrap/drive-library-art.json'
# the rows' saved copies (ios_cache.FOLDER): each holds the names and plots of the language it was made in
ROWS = 'special://profile/addon_data/plugin.video.kodi.ios.watch/listings/'
# TMDb Helper asks for the genre names once and keeps them, whatever language they were asked in
HELPER_DATA = 'special://profile/addon_data/plugin.video.themoviedb.helper/'
SEEN = 'special://profile/addon_data/service.kodi.ios.bootstrap/helper-language.json'     # the language TMDb Helper was last given by watch()
EVERY = 30             # seconds between two looks at Kodi's language


def forget_texts(path):
    """The Library's saved names and plots are in the old language: keep only which TMDb title each download is, so the page asks again."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        kept = {}
        for slot, value in data.items():
            if slot.startswith('counts:'):
                kept[slot] = value
            elif slot.startswith('tv:') and isinstance(value, dict) and value.get('tmdb_id'):
                kept[slot] = {'tmdb_id': value['tmdb_id']}
        with open(path + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump(kept, handle)
        atomic_replace(path + '.tmp', path)
    except (OSError, ValueError, AttributeError):
        pass        # nothing saved yet


def forget_rows(folder):
    """Home, Movies and TV open from saved copies. Without this they keep the old language for hours; with no copy a row asks TMDb Helper again."""
    try:
        names = os.listdir(folder)
    except OSError:
        return          # no copies yet
    for name in names:
        if name.endswith('.json'):
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass


def forget_genres(folder):
    """Throws away TMDb Helper's saved genre names, so it asks again in the new language. Marking them old is not enough: it never overwrites a name."""
    for path in glob.glob(os.path.join(folder, 'database_*', 'ItemQueries.db')):
        try:
            connection = sqlite3.connect(path, timeout=5)
            try:
                with connection:
                    connection.execute("DELETE FROM expiry WHERE id='genres'")
                    connection.execute('DELETE FROM genres')
            finally:
                connection.close()
        except sqlite3.Error:
            pass        # nothing saved yet, or busy: the names change when they run out


def apply(xbmc, target):
    """Film and show details in the same language: TMDb Helper's setting (its cache is kept per language), English where a plot is missing."""
    try:
        import xbmcaddon
        import xbmcvfs
        helper = xbmcaddon.Addon(HELPER)
        helper.setSettingInt('language', HELPER_LANGUAGE.get(target, 18))
        helper.setSettingBool('force_english_plot_fallback', target != ENGLISH)
        # Kodi reads an add-on's settings once per Addon object, and TMDb Helper keeps one for as long as its interpreter lives: without this it goes on in the
        # old language, and it was the first to ask for the genre names again after forget_genres
        import xbmcgui
        xbmcgui.Window(10000).setProperty(STAMP, '%s %.3f' % (target, time.time()))
        forget_texts(xbmcvfs.translatePath(ART))
        forget_genres(xbmcvfs.translatePath(HELPER_DATA))
        forget_rows(xbmcvfs.translatePath(ROWS))
        return True
    except Exception as error:
        xbmc.log('Kodi language: film details not changed (%s)' % type(error).__name__, xbmc.LOGWARNING)
        return False


def _current(xbmc):
    """Kodi's language, or '' when Kodi gives no answer (an error or an empty value): that is no news, never English."""
    try:
        reply = xbmc.executeJSONRPC('{"jsonrpc":"2.0","id":1,"method":"Settings.GetSettingValue","params":{"setting":"locale.language"}}')
        return json.loads(reply)['result']['value'] or ''
    except Exception:
        return ''


def _read(path):
    try:
        with open(path, encoding='utf-8') as handle:
            return json.load(handle).get('language', '')
    except (OSError, ValueError, AttributeError):
        return ''


_KEPT = {}      # what was last given, by note path, for when the note cannot be written (read-only profile, full disk): without it every look applied again and emptied the rows


def _last(path):
    return _read(path) or _KEPT.get(path, '')


def _note(path, language):
    _KEPT[path] = language
    _write(path, language)


def _write(path, language):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump({'language': language}, handle)
        atomic_replace(path + '.tmp', path)
    except OSError:
        pass


def follow_once(xbmc, path, apply_it=apply):
    """One look. TMDb Helper gets Kodi's language when it is not the one it was last given. Nothing was given yet and Kodi is in English: that is TMDb Helper's own default,
    so it is only noted. Kodi giving no answer changes nothing. Returns True when something was changed."""
    target = _current(xbmc)
    if not target:
        return False         # no answer from Kodi: nothing changes and nothing is written (a failed question must not read as a switch to English)
    last = _last(path)
    if target == last:
        return False
    if not last and target == ENGLISH:
        _note(path, target)
        return False
    if apply_it(xbmc, target):
        _note(path, target)
        return True
    return False


def watch(xbmc, monitor, path=None, every=EVERY, apply_it=apply):
    """The phones' service: look at each start, then now and then, until Kodi closes."""
    if path is None:
        import xbmcvfs
        path = xbmcvfs.translatePath(SEEN)
    while not monitor.abortRequested():
        try:
            follow_once(xbmc, path, apply_it)
        except Exception as error:     # a language look must never stop the service
            xbmc.log('Kodi language: not looked at (%s)' % type(error).__name__, xbmc.LOGWARNING)
        if monitor.waitForAbort(every):
            return

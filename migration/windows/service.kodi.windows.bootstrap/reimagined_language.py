"""The one language choice (Version 1.3), used by the first-run page's row and Settings > Interface > Language.

ask() shows the list over the page that is open. apply() changes it, and must be called with our own page closed: Kodi loads its whole look again
on a language change, and doing that with an add-on's page open crashed Kodi 2 times out of 5. The caller opens its page again afterwards.
"""
import glob
import json
import os
import sqlite3
import time

import set_specs as specs
from shared import t, words as _words

RELOAD_MS = 2000       # Kodi queues the reload of its look; our page opens again after it
WAIT = 60              # seconds for a language pack to arrive
HELPER = 'plugin.video.themoviedb.helper'
REFUSED = 'refused'
STAMP = 'KodiReimagined.HelperLanguage'      # Window(Home): new at every change, so TMDb Helper reads its language setting again (windows_payload.follow_language)
# TMDb Helper's own language setting is a place in its list (resources/tmdbhelper/lib/addon/consts.py LANGUAGES); 18 is its default, en-US
HELPER_LANGUAGE = {'resource.language.en_gb': 18, 'resource.language.es_es': 20, 'resource.language.fr_fr': 27,
                   'resource.language.de_de': 11, 'resource.language.it_it': 33, 'resource.language.pt_pt': 49}
ART = 'special://profile/addon_data/service.kodi.ios.bootstrap/drive-library-art.json'
# the rows' saved copies (ios_cache.FOLDER): each holds the names and plots of the language it was made in
ROWS = 'special://profile/addon_data/plugin.video.kodi.ios.watch/listings/'
# TMDb Helper asks for the genre names once and keeps them, whatever language they were asked in
HELPER_DATA = 'special://profile/addon_data/plugin.video.themoviedb.helper/'
# what this change last set, and what was there before: so a choice made by hand is never overwritten, and English gives back what it had
RECORD = 'special://profile/addon_data/service.kodi.ios.bootstrap/language-set.json'
SUBTITLE_SEARCH = {'resource.language.es_es': 'Spanish', 'resource.language.fr_fr': 'French', 'resource.language.de_de': 'German',
                   'resource.language.it_it': 'Italian', 'resource.language.pt_pt': 'Portuguese'}
# per setting: the values that were nobody's choice (Kodi's own default, and "My language")
UNTOUCHED = {'locale.audiolanguage': ('mediadefault', 'default'), 'locale.subtitlelanguage': ('original', 'default'),
             'subtitles.languages': (['English'],)}


def current(xbmc):
    return _words().current(xbmc)


def ask(ui, xbmc):
    """The chosen language's id, or None for Close, Back or the language already in use."""
    ids = [ident for _, ident in specs.LANGUAGES]
    now = current(xbmc)
    pick = ui.choose(t('Language'), [(name, '') for name, _ in specs.LANGUAGES], ids.index(now) if now in ids else -1,
                     t('Audio, subtitles, details and Kodi menus'))
    if pick < 0 or ids[pick] == now:
        return None
    return ids[pick]


def _set(xbmc, setting, value):
    reply = xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue', 'params': {'setting': setting, 'value': value}}))
    return json.loads(reply).get('result') is True


BOX = 'Window.IsActive(yesnodialog)'
BUSY = 'busydialognocancel'
NO_BOX = 50            # tenths of a second: after this no "Add-on required" box is coming


def _installed(xbmc, target):
    """True once Kodi has the language pack, False when it could not be downloaded, None when the person said no.

    InstallAddon puts up Kodi's own "Add-on required, download it?" box. Picking the language was already the yes, so that box (the one that names this language,
    and no other) is answered for them, as install_help does for add-ons. Our busy sign is for the wait; a box that comes up after it (a first start, a slow line)
    takes it down first: under the sign the box cannot be read or answered safely."""
    have = 'System.HasAddon(%s)' % target
    if xbmc.getCondVisibility(have):
        return True
    name = SUBTITLE_SEARCH.get(target, '')
    xbmc.executebuiltin('InstallAddon(%s)' % target)      # Kodi may download a language pack the first time
    busy, answered, theirs, gone = False, False, False, 0
    try:
        tick = 0
        while tick < WAIT * 10:
            if xbmc.getCondVisibility(have):
                return True
            box = xbmc.getCondVisibility(BOX)
            if box and busy:
                xbmc.executebuiltin('Dialog.Close(%s,true)' % BUSY, True)      # read and answered on the next turn
                busy = False
            elif box and not answered and name and name in xbmc.getInfoLabel('Control.GetLabel(9)'):
                xbmc.executebuiltin('SendClick(10100,11)', True)
                answered = True
            elif box:
                theirs = theirs or not answered      # a question that is not ours: the person has it, so no time passes while it is up
                xbmc.sleep(100)
                continue
            elif theirs and not answered:
                gone += 1
                if gone > 30:       # they answered and nothing arrived
                    return None
            elif not busy and (answered or tick >= NO_BOX):
                xbmc.executebuiltin('ActivateWindow(%s)' % BUSY)
                busy = True
            tick += 1
            xbmc.sleep(100)
        return False
    finally:
        if busy:
            xbmc.executebuiltin('Dialog.Close(%s,true)' % BUSY, True)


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
        os.replace(path + '.tmp', path)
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


def details(xbmc, target):
    """Film and show details in the same language: TMDb Helper's setting (its cache is kept per language), English where a plot is missing."""
    try:
        import xbmcaddon
        import xbmcvfs
        helper = xbmcaddon.Addon(HELPER)
        helper.setSettingInt('language', HELPER_LANGUAGE.get(target, 18))
        helper.setSettingBool('force_english_plot_fallback', target != 'resource.language.en_gb')
        # Kodi reads an add-on's settings once per Addon object, and TMDb Helper keeps one for as long as its interpreter lives: without this it goes on in the
        # old language, and it was the first to ask for the genre names again after forget_genres
        import xbmcgui
        xbmcgui.Window(10000).setProperty(STAMP, '%s %.3f' % (target, time.time()))
        forget_texts(xbmcvfs.translatePath(ART))
        forget_genres(xbmcvfs.translatePath(HELPER_DATA))
        forget_rows(xbmcvfs.translatePath(ROWS))
    except Exception as error:
        xbmc.log('Kodi Windows language: film details not changed (%s)' % type(error).__name__, xbmc.LOGWARNING)


def _get(xbmc, setting):
    try:
        reply = xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue', 'params': {'setting': setting}}))
        return json.loads(reply)['result']['value']
    except (ValueError, KeyError, TypeError):
        return None


def follow(xbmc, target, path):
    """Audio, subtitles and the subtitle search follow `target`, except a setting someone chose by hand."""
    try:
        with open(path, encoding='utf-8') as handle:
            record = json.load(handle)
    except (OSError, ValueError, TypeError):
        record = {}
    english = target == 'resource.language.en_gb'
    for setting, untouched in UNTOUCHED.items():
        now, ours = _get(xbmc, setting), record.get(setting)
        if now is None or (now != ours['set'] if ours else now not in untouched):
            continue
        if english:
            if ours:
                _set(xbmc, setting, ours['before'])
                del record[setting]
            continue
        value = [SUBTITLE_SEARCH[target]] if setting == 'subtitles.languages' else 'default'
        if _set(xbmc, setting, value):
            record[setting] = {'set': value, 'before': ours['before'] if ours else now}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(record, handle)
    except (OSError, TypeError):
        xbmc.log('Kodi Windows language: what was set could not be saved', xbmc.LOGWARNING)


def apply(xbmc, target, record=None):
    """Change to `target`. Anything but True leaves the language in use as it was: nothing is half changed. False: the pack could not be downloaded.
    None: the person said no to it. REFUSED: Kodi has the pack and would not switch."""
    before = current(xbmc)
    have = _installed(xbmc, target)
    if have is None:
        return None
    if not have:
        xbmc.log('Kodi Windows language: %s could not be downloaded' % target, xbmc.LOGWARNING)
        return False
    # before the switch: Kodi redraws Home the moment the language changes, and what Home asks for then must already come in the new one
    details(xbmc, target)
    if not _set(xbmc, 'locale.language', target) or current(xbmc) != target:
        xbmc.log('Kodi Windows language: %s was not taken' % target, xbmc.LOGWARNING)
        _set(xbmc, 'locale.language', before)
        details(xbmc, before)
        return REFUSED
    if record is None:
        try:
            import xbmcvfs
            record = xbmcvfs.translatePath(RECORD)
        except ImportError:
            pass
    follow(xbmc, target, record)
    xbmc.sleep(RELOAD_MS)
    return True


def change(xbmc, ui, target):
    """apply(), and say in one line what went wrong. After a no, nothing is said. Call with our own page closed."""
    done = apply(xbmc, target)
    if done is True:
        return True
    if done is False:
        ui.message(t('Language'), t('That language could not be downloaded. Check your connection and try again.'), t('OK'))
    elif done == REFUSED:
        ui.message(t('Language'), t('Kodi did not switch to that language. Try again.'), t('OK'))
    return False

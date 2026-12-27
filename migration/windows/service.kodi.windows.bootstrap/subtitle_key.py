"""Add a subtitle key (IOSSubtitleKey.xml, drawn by ui/subtitlekey.py). Compatible with Kodi's embedded Python 3.8.

SubDL has no "sign in and link" step, so the key is copied once from the person's own SubDL page and pasted here. Open key page opens the browser, Paste key opens Kodi's
keyboard (Ctrl+V works), Not now (Back, Esc) closes the card with nothing changed. The key is saved in the app's key file (subtitle_sources) and is never written to the log.
"""
import os
import sys
from shared import t

KEY_PAGE = 'https://subdl.com/panel/api'
STATE = 'Windows.SubKey'            # Home window property: '' (no key), 'subdl', 'both'
ACTIONS = {9831: 'open', 9832: 'paste', 9833: 'later'}


def decide(action, typed, saved):
    """Pure table: (next state, note). typed is what the keyboard returned ('' = cancelled or empty)."""
    if action == 'later':
        return 'closing', ''
    if action == 'open':
        return 'ask', t('Copy your key on that page, then choose Paste key.')
    if action == 'paste':
        value = (typed or '').strip()
        if not value:
            return 'ask', t('No key entered.') if typed is not None else ''
        return 'saved', t('Saved. Download and apply in the player now works.')
    return 'ask', ''


def folder(xbmcvfs):
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')


def _sources(xbmcaddon):
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import subtitle_sources
    return subtitle_sources


def key_state(xbmcaddon, xbmcvfs):
    """'' when no key is saved, 'subdl', 'opensubtitles' or 'both' otherwise (names only, never a value)."""
    try:
        keys = _sources(xbmcaddon).load_keys(folder(xbmcvfs))
    except Exception:
        return ''
    have = [name for name in ('subdl', 'opensubtitles') if keys.get(name)]
    return 'both' if len(have) == 2 else (have[0] if have else '')


def publish(xbmc, xbmcgui, xbmcaddon, xbmcvfs):
    """Put the state on the Home window for the Accounts row and the first-run card (the pages read it with Window(Home).Property)."""
    xbmcgui.Window(10000).setProperty(STATE, key_state(xbmcaddon, xbmcvfs))


def open_page(url=KEY_PAGE):
    try:
        if os.name == 'nt':
            os.startfile(url)   # the default browser
        else:
            import webbrowser
            webbrowser.open(url)
        return True
    except Exception:
        return False


def show():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs

    class Card(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.setProperty('SubKey.note', '')
            self.setFocusId(9831)

        def onClick(self, control):
            action = ACTIONS.get(control)
            if not action:
                return
            typed = None
            if action == 'open':
                if not open_page():
                    self.setProperty('SubKey.note', t('The browser did not open. Go to subdl.com, then API.'))
                    return
            if action == 'paste':
                typed = xbmcgui.Dialog().input(t('Paste your SubDL key'), type=xbmcgui.INPUT_ALPHANUM)
            state, note = decide(action, typed, False)
            if state == 'saved':
                try:
                    sources = _sources(xbmcaddon)
                    keys = sources.load_keys(folder(xbmcvfs))
                    keys['subdl'] = typed.strip()
                    sources.save_keys(folder(xbmcvfs), keys)
                    xbmc.log('Kodi Windows subtitle key: saved (subdl)', xbmc.LOGINFO)
                    publish(xbmc, xbmcgui, xbmcaddon, xbmcvfs)
                except Exception as error:
                    state, note = 'ask', t('The key could not be saved (%s).') % type(error).__name__
            self.setProperty('SubKey.note', note)
            if state == 'saved':
                xbmc.sleep(900)
            if state in ('closing', 'saved'):
                self.close()

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.close()

    path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    card = Card('IOSSubtitleKey.xml', path, 'Default', '1080i')
    card.doModal()
    del card
    publish(xbmc, xbmcgui, xbmcaddon, xbmcvfs)

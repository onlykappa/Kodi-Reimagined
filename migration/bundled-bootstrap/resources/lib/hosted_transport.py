"""Account-driven Kodi HTTP mode. Kodi 21.3 reads disablehttp2 only at launch.

The owner requested HTTP/1.1 when signed out and HTTP/2 when any debrid account
is signed in, with a restart notice and no settings switch. Never pretend that
writing advancedsettings.xml changes the running player. The home-window
properties describe this Kodi process, not the desired mode for the next one.
No network requests, titles, credentials, or provider addresses are saved here.
"""
import json
import os
import threading
import time
import xml.etree.ElementTree as ET

ACTIVE = 'KodiReimagined.HTTP1.Active'
PENDING = 'KodiReimagined.HTTP1.Pending'
STARTED = 'KodiReimagined.HTTP1.Watcher'
INTERVAL = 5


def desired(signed):
    return {'signed_out': True, 'signed_in': False}.get(signed)


def _tree(path):
    try:
        with open(path, 'rb') as handle:
            data = handle.read(2 * 1024 * 1024 + 1)
    except FileNotFoundError:
        return ET.Element('advancedsettings')
    if len(data) > 2 * 1024 * 1024:
        raise ValueError('advanced settings too large')
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(data, parser=parser)
    if root.tag != 'advancedsettings':
        raise ValueError('unexpected settings root')
    return root


def _value(root):
    values = root.findall('./network/disablehttp2')
    if not values:
        return None
    text = (values[-1].text or '').strip().lower()
    if text not in ('true', 'false'):
        raise ValueError('invalid HTTP mode')
    return text == 'true'


def loaded_mode(paths):
    """Read in Kodi load order before changing anything; None means unknown."""
    mode = False       # upstream Kodi 21.3 default: HTTP/2 allowed
    try:
        for path in dict.fromkeys(str(p) for p in paths):
            value = _value(_tree(path))
            if value is not None:
                mode = value
        return mode
    except (OSError, ValueError, ET.ParseError):
        return None


def save_mode(path, disable_http2):
    """Preserve unrelated settings/comments; atomic, private write or no change."""
    import private_file
    root = _tree(path)
    networks = root.findall('network')
    if len(networks) > 1:
        raise ValueError('multiple network settings sections')
    network = networks[0] if networks else ET.SubElement(root, 'network')
    values = network.findall('disablehttp2')
    if len(values) > 1:
        raise ValueError('multiple HTTP mode settings')
    node = values[0] if values else ET.SubElement(network, 'disablehttp2')
    text = 'true' if disable_http2 else 'false'
    if (node.text or '').strip().lower() == text:
        return False
    node.text = text
    data = ET.tostring(root, encoding='unicode') + '\n'
    if not private_file.write(str(path), data):
        raise OSError('HTTP mode could not be saved')
    return True


class Controller(object):
    def __init__(self, settings, home, load_paths=None, log=None):
        self.settings, self.home = str(settings), home
        self.log = log or (lambda text: None)
        self.notified = None
        self.last_error = None
        active = home.getProperty(ACTIVE)
        if active not in ('true', 'false', 'unknown'):
            mode = loaded_mode(load_paths or [settings])
            active = 'unknown' if mode is None else ('true' if mode else 'false')
            home.setProperty(ACTIVE, active)
        self.active = {'true': True, 'false': False}.get(active)

    def step(self, signed, busy=False, prompt=None):
        mode = desired(signed)
        if mode is None:
            return 'unknown'       # unreadable account state never changes settings
        try:
            changed = save_mode(self.settings, mode)
        except (OSError, ValueError, ET.ParseError) as error:
            if self.last_error != type(error).__name__:
                self.log('HTTP mode not saved (%s)' % type(error).__name__)
            self.last_error = type(error).__name__
            return 'error'
        self.last_error = None
        pending = self.active is None or self.active != mode
        self.home.setProperty(PENDING, 'true' if pending else '')
        if changed:
            self.log('HTTP mode saved for next launch; restart %s' % ('required' if pending else 'not needed'))
        if not pending:
            self.notified = None
            return 'ready'
        if not busy and prompt is not None and self.notified != mode:
            prompt()
            self.notified = mode
        return 'restart_required'


def ready(home=None):
    """Only admit HTTP/1.1-required sources once that mode is actually loaded."""
    try:
        if home is None:
            import xbmcgui
            home = xbmcgui.Window(10000)
        return home.getProperty(ACTIVE) == 'true' and home.getProperty(PENDING) != 'true'
    except Exception:       # no service/Kodi evidence: never guess the active mode
        return False


def restart_box(xbmcgui):
    from reimagined_words import t
    xbmcgui.Dialog().ok(t('Restart Kodi'), t('Playback settings changed. Close and reopen Kodi to apply them.'))


def restart_card(xbmc, xbmcgui, xbmcvfs, home, log):
    """Windows (popups-07-restart-needed, Sir 2026-12-25): the notice card with Restart now and Later. Back is Later. Focus starts on Restart now, on Later while
    something plays or downloads. A card that cannot open: Kodi's box."""
    try:
        import exit_page
        import win_dialogs
        from reimagined_words import t
        busy = bool(xbmc.getCondVisibility('Player.HasMedia') or exit_page.transfers(home))
        body = t('Free films will play better after a restart.')
        if busy:
            body += ' ' + t('Restarting now stops what is playing or downloading.')
        answer = win_dialogs.card('Restart needed', body, 'Restart now', 'Later', start=None if busy else 0)
    except Exception as error:      # noqa: BLE001
        log('restart card not shown (%s)' % type(error).__name__)
        restart_box(xbmcgui)
        return
    if answer == 0:
        import quitter
        quitter.press(home, xbmcvfs.translatePath('special://xbmc/'), xbmcvfs.translatePath('special://profile/'), True, xbmc.Player().isPlayingVideo(), log)
        xbmc.executebuiltin('RestartApp')


def setting_up(home, profile):
    """True while the first-run sheet is still to come or is open. First start reloads the skin in that time, which takes an open card away, and the card's doModal
    then never returns, so nobody is ever asked (build 1308, 2026-12-26: card at 22:35:43, skin unloaded the same second)."""
    if home.getProperty('KodiIOS.OnboardingOpen'):
        return True
    try:
        with open(os.path.join(profile, 'addon_data', 'service.kodi.ios.bootstrap', 'welcome.json'), encoding='utf-8') as handle:
            return json.load(handle).get('state') == 'pending'
    except (OSError, ValueError, AttributeError):
        return False


def start(xbmc, xbmcgui, xbmcvfs, monitor):
    """Called by the existing platform service. No restart or player stop here."""
    home = xbmcgui.Window(10000)
    if home.getProperty(STARTED):
        return False
    profile = xbmcvfs.translatePath('special://profile/')
    settings = os.path.join(profile, 'advancedsettings.xml')
    paths = [xbmcvfs.translatePath('special://xbmc/system/advancedsettings.xml'),
             xbmcvfs.translatePath('special://masterprofile/advancedsettings.xml'), settings]
    log = lambda text: xbmc.log('Kodi hosted transport: ' + text, xbmc.LOGINFO)
    controller = Controller(settings, home, paths, log)
    home.setProperty(STARTED, 'true')

    def prompt():
        if xbmc.getCondVisibility('System.Platform.Windows'):
            restart_card(xbmc, xbmcgui, xbmcvfs, home, log)
        else:
            restart_box(xbmcgui)

    def run():
        import free_http
        notify_after = time.monotonic() + 20      # no modal over first-launch setup
        try:
            while not monitor.abortRequested():
                try:
                    busy = (time.monotonic() < notify_after or
                            bool(home.getProperty('KodiIOS.Activating')) or
                            setting_up(home, profile) or
                            xbmc.getCondVisibility('Player.HasMedia | System.HasModalDialog | Window.IsVisible(busydialognocancel)'))
                    controller.step(free_http.literal_sign_in(), busy=busy, prompt=prompt)
                except Exception as error:
                    log('mode check deferred (%s)' % type(error).__name__)
                if monitor.waitForAbort(INTERVAL):
                    break
        finally:
            home.clearProperty(STARTED)

    threading.Thread(target=run, name='kodi-hosted-http-mode', daemon=True).start()
    return True

"""The profile says nothing about Kodi's HTTP version. Windows has HTTP/2 off in the program's own settings file (scripts/windows_initialize.py, 2026-12-29); a phone uses HTTP/2.

Version 1.3 and earlier wrote network/disablehttp2 into the profile's advancedsettings.xml (1.1 when no debrid service was signed in) and asked for a restart.
That entry is taken out once; Kodi reads the file at start, so it counts from the next one, with nothing to ask. Anything else in the file stays."""
import json
import os
import xml.etree.ElementTree as ET

DONE = 'http-mode-removed'      # beside the app's other data: after it, an entry somebody writes by hand stays


def remove_our_mode(path):
    """-> True when the app's own entry was taken out. A file that is not the shape the app wrote is left as it is."""
    import private_file
    try:
        with open(path, 'rb') as handle:
            data = handle.read(2 * 1024 * 1024 + 1)
    except FileNotFoundError:
        return False
    if len(data) > 2 * 1024 * 1024:
        return False
    try:
        root = ET.fromstring(data, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    except ET.ParseError:
        return False
    networks = root.findall('network') if root.tag == 'advancedsettings' else []
    values = networks[0].findall('disablehttp2') if len(networks) == 1 else []
    if len(values) != 1 or (values[0].text or '').strip().lower() not in ('true', 'false'):
        return False
    networks[0].remove(values[0])
    if not len(networks[0]) and not networks[0].attrib:
        root.remove(networks[0])
    if not private_file.write(str(path), ET.tostring(root, encoding='unicode') + '\n'):
        raise OSError('advanced settings could not be saved')
    return True


def once(profile, log=lambda text: None):
    """The removal, done one time for this profile. A failed save is tried again at the next start."""
    folder = os.path.join(profile, 'addon_data', 'service.kodi.ios.bootstrap')
    marker = os.path.join(folder, DONE)
    if os.path.exists(marker):
        return False
    try:
        removed = remove_our_mode(os.path.join(profile, 'advancedsettings.xml'))
        os.makedirs(folder, exist_ok=True)
        with open(marker, 'w', encoding='utf-8') as handle:
            handle.write('1')
    except OSError as error:
        log('HTTP mode entry not removed (%s)' % type(error).__name__)
        return False
    if removed:
        log("the app's HTTP mode entry was removed; Kodi's own choice applies from the next start")
    return removed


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
    """Called by the existing platform service. No restart, no card, no player stop."""
    return once(xbmcvfs.translatePath('special://profile/'), lambda text: xbmc.log('Kodi hosted transport: ' + text, xbmc.LOGINFO))

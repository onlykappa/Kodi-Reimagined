"""The add-ons that come with the app stay as the app brought them (Sir, 2026-12-23). Compatible with Kodi's embedded Python 3.8.

put_back()  an online copy of one that an earlier version let Kodi install lies in Kodi's own add-ons folder, over ours: its program folder is moved, never deleted, to "Replaced add-ons"
            next to the profile. Settings and sign-ins (addon_data) are never touched, nor any add-on that is not on our list. A move that fails is tried again at the next start.
turn_on()   the ones on the Pre-integrated add-ons page are always on: there is no switch for them, so one that was off before is turned on. Elementum's engine is shut in its settings
            file first (engine_net.LOCK): Kodi starts its service the moment it is on.
"""
import glob
import os
import time
import xml.etree.ElementTree as ET

import addons_data as data

REPLACED = 'Replaced add-ons'
ENGINE = 'plugin.video.elementum'


def put_back(home, log, kept=None, bundled=(), stamp=lambda: time.strftime('%Y-%m-%d %H-%M-%S')):
    """home: Kodi's own folder (portable_data). bundled: ids the app itself keeps there. Returns the ids moved."""
    moved = []
    for ident in sorted(data.kept() if kept is None else kept):
        folder = os.path.join(home, 'addons', ident)
        # Only a whole add-on: TMDb Helper keeps a folder of that name there with the person's players and no addon.xml.
        if ident in bundled or not os.path.isfile(os.path.join(folder, 'addon.xml')) or os.path.islink(folder):
            continue
        try:
            target = os.path.join(home, REPLACED, '%s %s' % (ident, stamp()))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            os.rename(folder, target)                       # one step on the same disk: all of it or nothing
            moved.append(ident)
            log('Kodi Windows add-ons: an online copy of %s lay over ours; moved to %s' % (ident, REPLACED))
        except OSError as error:
            log('Kodi Windows add-ons: the online copy of %s could not be moved (%s); tried again next time' % (ident, type(error).__name__))
    return moved


def rescan(kodi, moved, root, log, wait, tries=40):
    """After put_back: Kodi reads its add-on folders again, and this waits until each moved add-on is known from the app's own folder."""
    kodi.executebuiltin('UpdateLocalAddons')
    own = os.path.normcase(os.path.join(os.path.abspath(root), 'addons', ''))      # portable_data/addons, where the online copy was, lies beside it
    left = list(moved)
    for _ in range(tries):
        left = [i for i in left if not os.path.normcase(os.path.abspath((data.rpc(kodi, 'Addons.GetAddonDetails', {'addonid': i, 'properties': ['path']}).get('addon') or {}).get('path') or '.')).startswith(own)]
        if not left or wait(.25):
            break
    if left:
        log('Kodi Windows add-ons: Kodi does not show our copy of %s yet' % ', '.join(left))
    return left


def open_resources(root, log):
    """An install over 1.1 keeps the old empty file that hid an installed add-on's own `resources` package (windows_payload.open_resources)."""
    folder = os.path.join(root, 'addons', 'script.module.clouddrive.common', 'resources')
    for path in [os.path.join(folder, '__init__.py')] + glob.glob(os.path.join(glob.escape(folder), '__pycache__', '__init__.*.pyc')):
        try:
            os.remove(path)
            log('Kodi Windows add-ons: an old file that hid other add-ons\' own folders is gone')
        except FileNotFoundError:
            pass
        except OSError as error:
            log('Kodi Windows add-ons: an old library file stays (%s)' % type(error).__name__)


def quiet_youtube(addon, log):
    """YouTube asks its set-up questions on the first video; the first video here is a trailer, so they are marked as asked. Only while it never ran them:
    someone who already uses YouTube keeps their settings."""
    try:
        yt = addon('plugin.video.youtube')
        if yt.getSettingInt('kodion.setup_wizard.forced_runs'):
            return
        yt.setSettingBool('kodion.setup_wizard', False)
        yt.setSettingInt('kodion.setup_wizard.forced_runs', 1767970800)      # YouTube's own "done" number (abstract_settings.setup_wizard_enabled)
        log('Kodi Windows add-ons: YouTube will not ask its set-up questions on the first trailer')
    except Exception as error:      # noqa: BLE001
        log('Kodi Windows add-ons: YouTube set-up not marked (%s)' % type(error).__name__)


def shut_file(path, lock):
    """Elementum's settings file with the engine shut, for when Kodi cannot do it because the add-on is off. True when every value is in it."""
    try:
        tree = ET.parse(path)
        root = tree.getroot()
    except FileNotFoundError:
        root = ET.Element('settings', version='2')
        tree = ET.ElementTree(root)
    except (OSError, ET.ParseError):
        return False
    if root.tag != 'settings':
        return False
    for key, want in lock:
        found = [n for n in root.iter('setting') if n.get('id') == key]
        for node in found or [ET.SubElement(root, 'setting', id=key)]:
            node.text = want
            node.attrib.pop('default', None)
            node.attrib.pop('value', None)
            if root.get('version') != '2':
                node.set('value', want)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        part = path + '.part'
        tree.write(part, encoding='utf-8')
        os.replace(part, path)
        again = {n.get('id'): n.text for n in ET.parse(path).getroot().iter('setting')}
        return all(again.get(key) == want for key, want in lock)
    except (OSError, ET.ParseError):
        return False


def turn_on(kodi, profile, lock, log, ids=data.INTEGRATED):
    """Returns the ids that were off and are on now. Elementum stays off when its engine cannot be shut first."""
    done = []
    for ident in ids:
        details = data.rpc(kodi, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': ['enabled']}).get('addon') or {}
        if details.get('enabled') is not False:
            continue
        if ident == ENGINE and not (lock and shut_file(os.path.join(profile, 'addon_data', ENGINE, 'settings.xml'), lock)):
            log('Kodi Windows add-ons: %s stays off, its engine could not be shut first' % ident)
            continue
        if data.rpc(kodi, 'Addons.SetAddonEnabled', {'addonid': ident, 'enabled': True}):
            done.append(ident)
            log('Kodi Windows add-ons: %s was off; it comes with the app and is on again' % ident)
    return done

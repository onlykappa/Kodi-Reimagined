"""The P2P switch (Sir, 2026-12-24; board v1.2/settings-14-p2p-mockups.html). Windows.

P2P is OFF until the person turns it on, and it only runs while no debrid service is in use. allowed() is asked at every door peers go through: the torrent question
(elementum_download._torrent_gate, so streams and downloads) and the tracker / DHT look (peer_permit.permit). The phone keeps its own behaviour: allowed() is always True there.
The choice is kept in a small file in the app's profile. No folder (a host test that names none) means no switch to read. Python 3.8, no Kodi needed."""
import json
import os

NAME = 'p2p_use.json'
ON, OFF, NOT_NEEDED = 'on', 'off', 'notneeded'
SERVICE_NAMES = {'debrid': 'AllDebrid', 'torbox': 'TorBox', 'realdebrid': 'Real-Debrid', 'premiumize': 'Premiumize'}


def windows():
    return os.name == 'nt'


def path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def on(profile=None):
    """What the person chose. Nothing saved, or a file that cannot be read, is off."""
    try:
        with open(path(profile), encoding='utf-8') as handle:
            return json.load(handle).get('on') is True
    except Exception:
        return False


PROPERTY = 'KodiIOS.NoDownload'      # set on Home while no new download could run; every Download button's <visible> reads it


def no_download(profile=None):
    """Windows: neither a debrid service nor P2P could carry a new download, so no Download button is shown (Sir, 2026-12-24). A check that fails shows them."""
    if not windows() or not path(profile):
        return False
    try:
        return not debrid_name(profile) and not on(profile)
    except Exception:
        return False


def show_download(profile=None, window=None):
    """Keep that Home property right. Called every few seconds by the service and at once by whatever flips the P2P or debrid switch. -> True when hidden."""
    hidden = no_download(profile)
    try:
        if window is None:
            import xbmcgui
            window = xbmcgui.Window(10000)
        if hidden:
            window.setProperty(PROPERTY, '1')
        else:
            window.clearProperty(PROPERTY)
    except Exception:
        pass
    return hidden


def write(value, profile=None):
    where = path(profile)
    if not where:
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        with open(where + '.part', 'w', encoding='utf-8', newline='\n') as handle:
            json.dump({'on': bool(value)}, handle)
        os.replace(where + '.part', where)
        if not value:
            __import__('engine_want').unask()      # an earlier debrid search does not keep the engine up either
        show_download(profile)      # the P2P page names its profile folder, and the buttons follow from there too
        return True
    except OSError:
        return False


def debrid_name(profile=None):
    """The name of the debrid service in use ('' when none is signed in and switched on). Raises when that cannot be told."""
    import debrid_pick
    for service in debrid_pick.services(profile, keys=False):
        return SERVICE_NAMES.get(service.name, 'A debrid service')
    return ''


def state(profile=None):
    """NOT_NEEDED while a debrid service is in use, else ON or OFF as chosen. A debrid service coming into use turns the switch off (Sir, 2026-12-24: on until the person
    turns it off or signs in to a debrid service), so signing out later does not bring P2P back by itself."""
    try:
        if debrid_name(profile):
            if on(profile):
                write(False, profile)
            return NOT_NEEDED
    except Exception:
        return OFF
    return ON if on(profile) else OFF


def peers(profile=None):
    """Windows: streams and downloads come from peers now (no debrid service in use and the switch is on): the person picks the quality, and the card says VPN protected."""
    return windows() and bool(path(profile)) and state(profile) == ON


def with_debrid(profile=None):
    """Windows: a debrid service is in use, so no seeder numbers are shown."""
    return windows() and bool(path(profile)) and state(profile) == NOT_NEEDED


def allowed(profile=None):
    """May anything go to or from peers? On Windows: the switch is on and no debrid service is in use."""
    if not windows() or not path(profile):
        return True
    return state(profile) == ON

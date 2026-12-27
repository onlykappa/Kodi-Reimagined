"""Settings > Live TV on Windows (Version 1.2 Set 2 board 3): the rows of set_specs.LIVETV, read and changed through the Live page's own data (live_tv.json in
service.kodi.ios.bootstrap's profile, through live_tv / live_view / live_providers), never Kodi's TV system, which our Live pages do not use.

Rows (kind 'lv_*'): Choose channels (our channel chooser), Hide channels that don't work and Show a picture from the channel (the chooser's own two settings),
Guide updated / Update the guide now, the person's playlists (Open Live, Change name or link, Remove playlist), Add a playlist (name, link, optional guide;
the link is checked before saving), a switch per free service, the area and Show local news and weather (the local station providers).
Left out (board allows): Check channels now; the Live page already hides a channel after it fails three times.
"""
import os
import sys
import threading
import time

from shared import t
from reimagined_words import thousands

FREE = (('pluto', 'Pluto TV'), ('plex', 'Plex'), ('samsung', 'Samsung TV Plus'), ('roku', 'The Roku Channel'), ('tubi', 'Tubi'))
LOCAL_IDS = ('local', 'stirr', 'stations')
BOOT = 'RunScript(service.kodi.ios.bootstrap,%s)'


def _libs():
    import xbmcaddon
    here = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    lib = os.path.join(here, 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import live_tv
    import live_view
    return live_tv, live_view


def profile():
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')


def guide_time(folder, now=None):
    """'Today 09:30', 'Yesterday' or a date for the newest saved guide; 'Not yet' when none."""
    try:
        times = [os.path.getmtime(os.path.join(folder, n)) for n in os.listdir(folder) if n.endswith('.xml')]
    except OSError:
        times = []
    if not times:
        return t('Not yet')
    newest = max(times)
    now = time.time() if now is None else now
    day, today = time.localtime(newest), time.localtime(now)
    if day[:3] == today[:3]:
        return t('Today %s') % time.strftime('%H:%M', day)
    if time.localtime(now - 86400)[:3] == day[:3]:
        return t('Yesterday')
    return '%d %s' % (day.tm_mday, t(time.strftime('%b', day), 'month'))


def expand(row):
    if row['kind'] != 'lv_playlists':
        return [row]
    lt, _ = _libs()
    return [{'kind': 'lv_playlist', 'index': n, 'label': pl.get('name') or 'My IPTV', 'level': 'basic',
             'help': 'Your own list of channels. Press to rename, change the link or remove it.', 'channels': pl.get('channels') or 0}
            for n, pl in enumerate(lt.playlists(profile()))]


def state(row):
    lt, lv = _libs()
    kind, where = row['kind'], profile()
    data = lt.load(where)
    if kind == 'lv_choose':                               # "34 of 512 shown" (board 3), from the saved lists
        import set_values
        return 'value', False, set_values.words('channels', where), False
    if kind == 'lv_set':
        return 'switch', bool(lv.settings(where).get(row['key'])), '', False
    if kind == 'lv_guide':
        return 'value', False, guide_time(os.path.join(where, lt.CACHE)), False
    if kind == 'lv_playlist':
        return 'value', False, t('{:,} channels').replace('{:,}', thousands(int(row['channels']))), False
    if kind == 'lv_free':
        return 'switch', row['id'] not in set(data.get('providers_off', [])) and not data.get('providers_all_off'), '', False
    if kind == 'lv_area':
        return 'value', False, lv.settings(where).get('area') or 'Not set', False
    if kind == 'lv_local':
        off = set(data.get('providers_off', []))
        return 'switch', not all(i in off for i in LOCAL_IDS), '', False
    return 'action', False, '', False


def _set_free(ids, on):
    lt, _ = _libs()
    where = profile()
    data = lt.load(where)
    off = set(data.get('providers_off', []))
    off = off - set(ids) if on else off | set(ids)
    data['providers_off'] = sorted(off)
    lt.save(where, data)


def press(row, current):
    import xbmc
    import set_controls as ui
    lt, lv = _libs()
    kind, where = row['kind'], profile()
    if kind == 'lv_choose':
        xbmc.executebuiltin(BOOT % 'live_edit')
    elif kind == 'lv_set':
        lv.set_setting(where, row['key'], not current[1])
    elif kind == 'lv_guide':
        update_guide()
    elif kind == 'lv_free':
        _set_free([row['id']], not current[1])
    elif kind == 'lv_local':
        _set_free(LOCAL_IDS, not current[1])
    elif kind == 'lv_area':
        area = ui.type_text('Your area', lv.settings(where).get('area') or '', 'City, town or state. Used to find local news, weather and community channels.')
        if area is not None:
            lv.set_setting(where, 'area', area.strip())
    elif kind == 'lv_add':
        add_playlist()
    elif kind == 'lv_playlist':
        manage(row['index'])


def update_guide():
    """Update the guide now: the Live page's own read, with the network, in the background; a notification when it is done."""
    import xbmcaddon
    import xbmcgui
    _, lv = _libs()
    icon = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('icon')

    def run():
        try:
            lv.build(profile(), network=True)
            words = t('The TV guide is up to date.')
        except Exception:
            words = t('The guide could not be read. Try again later.')
        xbmcgui.Dialog().notification(t('TV guide'), words, icon, 4000, False)
    xbmcgui.Dialog().notification(t('TV guide'), t('Updating…'), icon, 2000, False)
    threading.Thread(target=run, name='kodi-windows-live-guide', daemon=True).start()


def add_playlist(name='My IPTV', url='', guide='', replacing=''):
    """Board 3 screen 2B to 2E: three boxes on the one keyboard, the link checked before saving; a bad link says why and keeps what was typed."""
    import xbmc
    import xbmcgui
    import set_controls as ui
    lt, _ = _libs()
    where = profile()
    while True:
        name = ui.type_text('Name', name, 'Live TV from your own provider.') or name
        typed = ui.type_text('Playlist link', url, 'Type it, or paste what you copied.', hint='https://')
        if typed is None:
            return
        url = typed.strip()
        guide = (ui.type_text('Guide link (optional)', guide, 'Paste the TV guide link, or press Close to skip.') or guide or '').strip()
        loading = __import__('shared').module('loading')   # Windows: the corner note (board popups-03, screen 4)
        progress = loading.background(xbmcgui) if loading else xbmcgui.DialogProgressBG()
        progress.create(t('Add a playlist'), t('Checking the link…'))
        try:
            ok, *info = lt.add(where, name, url, guide)
        finally:
            progress.close()
        if ok:
            if replacing and replacing != url:
                lt.remove(where, replacing)
            channels, sports = info[0][0], info[0][1]
            if ui.ask('Playlist added', t('%s · {:,} channels, {:,} sports').replace('{:,}', thousands(channels), 1).replace('{:,}', thousands(sports), 1) % name, 'Done', 'Choose channels'):
                xbmc.executebuiltin(BOOT % 'live_edit')
            return
        if not ui.ask("That didn't work", t('%s Check the link, then try again.') % t(info[0]), 'Close', 'Try again'):
            return


def manage(n):
    import xbmc
    import set_controls as ui
    lt, _ = _libs()
    where = profile()
    lists = lt.playlists(where)
    if not 0 <= n < len(lists):
        return
    pl = lists[n]
    name = pl.get('name') or 'My IPTV'
    pick = ui.choose(name, [('Open Live', ''), ('Change name or link', ''), ('Remove playlist', 'Its channels and your favourites from it are forgotten.')], -1,
                     t('{:,} channels').replace('{:,}', thousands(int(pl.get('channels') or 0))))
    if pick == 0:
        xbmc.executebuiltin(BOOT % 'live')
    elif pick == 1:
        add_playlist(name, pl.get('url', ''), pl.get('guide', ''), replacing=pl.get('url', ''))
    elif pick == 2:
        if ui.ask(t('Remove %s?') % name, 'Its channels and your favourites from it are forgotten.', 'Cancel', 'Remove', risky=True):
            lt.remove(where, pl.get('url'))


def reset():
    """Reset to defaults on the Live TV page: the chosen channels and the two chooser settings; every free service back on. Playlists stay."""
    lt, lv = _libs()
    where = profile()
    lv.reset_choice(where)
    data = lt.load(where)
    for key in ('hide_dead', 'frames', 'providers_off', 'providers_all_off'):
        data.pop(key, None)
    lt.save(where, data)

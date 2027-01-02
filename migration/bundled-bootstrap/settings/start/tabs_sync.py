"""RunScript(service.kodi.ios.bootstrap,tabs_sync): brings the skin tab bar in line with Settings › Tabs and the Live playlist.

Reads which tabs are switched off (skin settings Portrait.TabOff.<tab>) and whether Live has anything to show (a playlist or the free channels), then writes the settings the skin bar draws from
(ios_tabs.sync: Portrait.HasLive, Portrait.TabCount) and the playlist name Settings › Tabs shows under Live. Runs after a Tabs switch, after a playlist is
added or removed, and when Accounts opens."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))


def live_off_once(profile):
    """True the first time only, once per phone."""
    marker = os.path.join(profile, 'live_off.done')
    if os.path.exists(marker):
        return False
    try:
        os.makedirs(profile, exist_ok=True)
        with open(marker, 'w', encoding='utf-8') as handle:
            handle.write('done\n')
    except OSError:
        return False
    return True


def run(argv=()):
    import xbmc
    import xbmcgui
    import xbmcvfs
    import ios_tabs
    import live_tv
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    lists = live_tv.playlists(profile)
    sources = live_tv.sources(profile)      # the person's playlists and the free channels (DEC-104): Live has something to show without a playlist (owner, 2026-12-09: no Live switch in Tabs)
    import p2p_switch
    phone = not p2p_switch.windows()
    off = {k for k in (ios_tabs.PHONE_SWITCHABLE if phone else ios_tabs.SWITCHABLE) if xbmc.getCondVisibility('Skin.HasSetting(%s%s)' % (ios_tabs.OFF, k))}
    if phone and live_off_once(profile):      # Live is off to start now (board mobile-07); a switch the person moves afterwards stays theirs
        off.add('live')
        xbmc.executebuiltin('Skin.SetBool(%slive)' % ios_tabs.OFF)
    ios_tabs.sync(bool(sources), off, xbmc.executebuiltin, ios_tabs.phone_shown if phone else ios_tabs.shown)
    xbmcgui.Window(10000).setProperty('KodiIOS.LiveName', (lists[0].get('name') or 'My IPTV') if lists else 'Free channels' if sources else '')


if __name__ == '__main__':
    run(sys.argv[1:])

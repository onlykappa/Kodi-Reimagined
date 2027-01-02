"""RunScript(service.kodi.ios.bootstrap,setup_banner_action,open|dismiss): the Home banner buttons (logic: resources/lib/setup_banner.py)."""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))


def run(argv=None, xbmc=None, xbmcgui=None, xbmcvfs=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
        import xbmcvfs
    import setup_banner
    args = list(argv if argv is not None else sys.argv[1:])
    home = xbmcgui.Window(10000)
    action = home.getProperty('KodiIOS.SetupBanner.action')
    for key, value in setup_banner.properties(None).items():
        home.setProperty(key, value)
    if args and args[0] == 'dismiss':
        profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        setup_banner.dismiss(profile, time.time())
        return 'dismissed'
    if action:
        xbmc.executebuiltin(action)
    return action


if __name__ == '__main__':
    run()

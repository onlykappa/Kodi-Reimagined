"""RunScript(service.kodi.ios.bootstrap,setup_open,<slot>): what tapping a row of the Settings setup card does (settings_page.setup_card). Opens that item's own sign-in page."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))


def run(argv=None, xbmc=None, xbmcgui=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
    args = list(argv if argv is not None else sys.argv[1:])
    if args and args[0] == 'loop':   # the rig has no service: this runs the same loop for it
        import setup_state
        import xbmcaddon
        import xbmcvfs
        setup_state.loop(xbmc, xbmcgui, xbmcaddon, xbmcvfs, xbmc.Monitor())
        return 'loop'
    slot = int(args[0]) if args and str(args[0]).isdigit() else 0
    action = xbmcgui.Window(10000).getProperty('KodiIOS.Setup.%d.action' % slot) if slot else ''
    if action:
        xbmc.executebuiltin(action)
    return action


if __name__ == '__main__':
    run()

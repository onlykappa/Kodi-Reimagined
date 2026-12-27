"""RunScript(service.kodi.ios.bootstrap,setup_home): the Home network row of the PC's Settings setup card. Opens the same card as the Set up Kodi sheet's row:
the learn card, or once the home network is saved the 'Your addresses' card (onboarding.py open_home)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))


def run():
    import xbmc
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/').rstrip('/\\')
    try:
        import peer_window, vpn_check, vpn_flow
        if vpn_check.load_home(profile)[0]:
            vpn_flow.addresses(profile, peer_window.info)
        else:
            vpn_flow.learn(profile, peer_window.info)
    except Exception as error:
        xbmc.log('Kodi Windows setup card: home network card: ' + type(error).__name__, xbmc.LOGWARNING)


if __name__ == '__main__':
    run()

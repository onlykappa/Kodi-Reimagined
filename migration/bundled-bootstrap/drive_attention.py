"""The Accounts page's Google Drive row says "Sign in required" (yellow) while Google refuses the saved sign-in; tapping it opens this sheet: what happened and what is needed, with one tap to sign in again.
RunScript(service.kodi.ios.bootstrap,drive_attention). Signing in again starts the Drive add-on's own add-account page, whose dialog has an "Open link" button (patched in at build time)."""
import os
import sys
from reimagined_words import t

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))

SIGN_IN = 'RunPlugin(plugin://plugin.googledrive/?action=_add_account&content_type=video)'


def spec():
    return {'heading': 'Google Drive', 'sub': t('Sign in required'), 'button': t('Close'),
            'rows': [{'label': t('Sign in again'), 'detail': t('Opens a code page with an Open link button. Sign in with Google, then come back.'), 'glyph': 'cloud.png', 'tint': 'FF1A9E5C'},
                     {'label': t('What happened'), 'inert': True, 'glyph': 'circle-info.png',
                      'detail': t('Google stopped accepting the saved sign-in. Drive videos and uploads wait until you sign in again.')}]}


def run(xbmc=None, xbmcgui=None):
    if xbmc is None:
        import xbmc
        import xbmcgui
    import choice_sheet
    choice = choice_sheet.choose(spec(), xbmcgui=xbmcgui)
    if choice == 0:
        xbmc.executebuiltin(SIGN_IN)
        return SIGN_IN
    return None


if __name__ == '__main__':
    run()

"""Exact pinned TMDb Helper presentation patch; OAuth stays in its own client. Since TMDb Helper 6.22 the Trakt sign-in is an add-on of its own."""
import hashlib
ADDON='script.module.tmdbhelper.sync.trakt'
REL='resources/lib/tmdbhelper_sync_trakt/api/authenticator.py'
SHA='0100f2b0c814cd58edf3cdb83f555739ef79443cde234a5d039fa20a32d3bd99'
OLD='''        auth_dialog = DialogProgress()
        auth_dialog.create(self.auth_dialog_head, self.auth_dialog_text)
        return auth_dialog'''
NEW='''        import os,sys,xbmcaddon
        lib=os.path.join(xbmcaddon.Addon("service.kodi.ios.bootstrap").getAddonInfo("path"),"resources","lib")
        if lib not in sys.path:sys.path.insert(0,lib)
        import tmdb_signin
        return tmdb_signin.progress(self.user_code,self.expires_in)'''

MARKER='''        # Called only by the owner of the shared authorization recovery lock.
        if self.attempted_login:'''

def apply(addonroot):
    """Patch the app's own copy. -> (file, before, after), or None where the app does not carry TMDb Helper (a test's stand-in). With TMDb Helper there, a missing file stops the build:
    the maker moved it once and the branded sign-in was left out without a word."""
    if not (addonroot/'plugin.video.themoviedb.helper').is_dir():return None
    path=addonroot/ADDON/REL
    if not path.is_file():raise ValueError('TMDb Helper Trakt sign-in not found: '+ADDON+'/'+REL)
    before=path.read_bytes();after=patch(before);path.write_bytes(after)
    return path,before,after

def patch(data):
    if hashlib.sha256(data).hexdigest()!=SHA:raise ValueError('Pinned TMDb Helper Trakt authenticator changed')
    crlf=b'\r\n' in data;text=data.decode().replace('\r\n','\n')      # the maker's file has Windows line ends; they are kept
    if text.count(OLD)!=1:raise ValueError('TMDb Helper sign-in contract changed')
    text=text.replace(OLD,NEW)
    if text.count(MARKER)!=1:raise ValueError('TMDb Helper automatic prompt contract changed')
    guard='        import xbmcgui\n        home=xbmcgui.Window(10000)\n        if home.getProperty("KodiIOS.Activating"):\n            return  # Do not place an optional sign-in dialog over initialization.\n'
    text=text.replace(MARKER,guard+MARKER)
    # The refusal above comes back as a failed sign-in, and the add-on then told a new person that their Trakt sign-in failed, over "Getting Kodi ready" (desktop rig, 2026-12-28).
    for number in ('32111','32112'):
        told='        Dialog().ok(get_localized(32103), get_localized(%s))'%number
        if text.count(told)!=1:raise ValueError('TMDb Helper sign-in message contract changed')
        text=text.replace(told,'        import xbmcgui\n        if xbmcgui.Window(10000).getProperty("KodiIOS.Activating"):return\n'+told)
    return (text.replace('\n','\r\n') if crlf else text).encode()

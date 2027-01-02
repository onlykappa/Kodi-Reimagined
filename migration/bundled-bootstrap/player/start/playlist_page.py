"""RunScript(service.kodi.ios.bootstrap,playlist_page[,manage,N]): add, open or remove a Live playlist (Accounts › Your sources; mockup board 4 of streaming-sections-mockups.html).
Add asks for a name, the playlist link and an optional guide link with the iPhone keyboard, checks the link, and saves it only when it is a channel list (live_tv.add).
Manage (a tap on a saved playlist) offers Open Live and Remove playlist. The links stay in the profile (live_tv.json, owner-only); they are never logged."""
import os
import sys
from reimagined_words import t, thousands

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'resources', 'lib'))


def run(argv=()):
    import xbmc
    import xbmcgui
    import xbmcvfs
    import choice_sheet
    import live_tv
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    here = os.path.dirname(os.path.abspath(__file__))
    dialog = xbmcgui.Dialog()
    if argv and argv[0] == 'manage':
        lists = live_tv.playlists(profile)
        n = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 0
        if n >= len(lists):
            return
        pl = lists[n]
        spec = {'heading': pl.get('name') or t('My IPTV'), 'sub': t('%s channels') % thousands(int(pl.get('channels') or 0)),
                'rows': [{'label': t('Open Live'), 'detail': ''}, {'label': t('Remove playlist'), 'detail': t('Your channels and favourites from it are forgotten.')}]}
        choice = choice_sheet.choose(spec, xbmcgui=xbmcgui, xbmc=xbmc, path=here)
        if choice == 0:
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,live)')
        elif choice == 1:
            live_tv.remove(profile, pl['url'])
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tabs_sync)')
        return
    # One sheet (mockup board 4): three fields, "Add playlist" checks the link first, then saves.
    import playlist_sheet
    fields = {'name': t('My IPTV'), 'url': '', 'guide': ''}
    saved = {}
    HINTS = ('', 'https://example.com/list.m3u', t('Paste the XMLTV link.'))
    FOOT = t('Paste the links your provider gave you. They stay on this phone. Kodi checks the playlist before saving it.')

    class Sheet(xbmcgui.WindowXMLDialog):
        def show(self, error=''):
            for n, key in enumerate(('name', 'url', 'guide'), 1):
                self.setProperty('f%d' % n, fields[key])
                self.setProperty('ph%d' % n, HINTS[n - 1] or t('My IPTV'))
            self.setProperty('foot', FOOT)
            self.setProperty('err', error)
            self.setProperty('addlabel', t('Add playlist'))

        def onInit(self):
            self.show()

        def onClick(self, control):
            if control in playlist_sheet.FIELDS:
                n = control - playlist_sheet.FIELDS[0]
                key = ('name', 'url', 'guide')[n]
                fields[key] = dialog.input((t('Name'), 'Playlist link (https://…)', t('Guide link (optional)'))[n], defaultt=fields[key],
                                           type=xbmcgui.INPUT_ALPHANUM if n else xbmcgui.INPUT_ALPHANUM).strip() or fields[key]
                self.show()
            elif control == playlist_sheet.ADD:
                if not fields['url']:
                    self.show(t('Add the playlist link first.'))
                    return
                self.setProperty('addlabel', t('Checking the link…'))
                ok, *info = live_tv.check(fields['url'])
                if not ok:
                    self.show('%s' % info[0])
                    return
                ok, info = live_tv.add(profile, fields['name'], fields['url'], fields['guide'])
                if not ok:
                    self.show(str(info))
                    return
                saved['channels'] = info[0]
                self.close()

    sheet = Sheet(playlist_sheet.WINDOW, here, 'Default', '1080i')
    sheet.doModal()
    del sheet
    if saved:
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tabs_sync)')
        dialog.notification(t('Live'), t('%s added · %s channels') % (fields['name'], thousands(saved['channels'])), xbmcgui.NOTIFICATION_INFO, 4000, False)

if __name__ == '__main__':
    run(sys.argv[1:])

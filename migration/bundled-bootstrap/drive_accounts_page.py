"""RunScript(service.kodi.ios.bootstrap,drive_accounts_page[,<account id>]): the Google Drive account list (no id) or one account's page (an id).

Owner-approved docs/design/drive-accounts-mockups.html (2026-11-30). The layouts are portrait/IOSDriveAccounts.xml and IOSDriveAccount.xml (settings_page.py);
drive_target.py has the words and the downloads account. Browsing (My Drive, Search, Exports) still goes through the Google Drive add-on's own pages.
"""
import os
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import device_words
import drive_target
import page_wait
from reimagined_words import t

BACK = (9, 10, 92, 110)
ADD = 'RunPlugin(plugin://plugin.googledrive/?action=_add_account&content_type=video)'
BROWSE = 'ActivateWindow(Videos,plugin://plugin.googledrive/?action=%s&content_type=video&driveid=%s%s,return)'


def store():
    import xbmcaddon
    import xbmcvfs
    import pinned_addons
    pinned_addons.use_clouddrive(xbmcaddon, xbmcvfs)   # ISSUE-270: the app's patched copy
    from clouddrive.common.account import AccountManager
    return AccountManager(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.googledrive').getAddonInfo('profile')))


def state_dir():
    import xbmcvfs
    return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')


SAMPLE = {'a1': {'id': 'a1', 'name': 'Alex Rivera', 'drives': [{'id': 'D1'}]}, 'b2': {'id': 'b2', 'name': "Sam's Movies", 'drives': [{'id': 'D2'}]},
          'c3': {'id': 'c3', 'name': 'Jordan Casey-Whitfield', 'drives': [{'id': 'D3'}]}}


def accounts_now(accounts_store=None):
    try:   # the desktop rig draws these pages with sample accounts (KodiIOS.DriveAccountsSample = how many); a phone never sets it
        import xbmcgui
        sample = xbmcgui.Window(10000).getProperty('KodiIOS.DriveAccountsSample')
        if sample.isdigit():
            return dict(list(SAMPLE.items())[:int(sample)])
    except Exception:
        pass
    try:
        return dict((accounts_store or store()).get_accounts() or {})
    except Exception:
        return {}


def run(account_id=''):
    import xbmc
    import xbmcgui
    if account_id:
        return account_page(xbmc, xbmcgui, account_id)
    return list_page(xbmc, xbmcgui)


def say(xbmcgui, text):
    xbmcgui.Dialog().notification('Google Drive', text, xbmcgui.NOTIFICATION_INFO, 4000)


def list_page(xbmc, xbmcgui):
    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stop = threading.Event()
            self.ids = []
            self.refresh()
            threading.Thread(target=self.loop, daemon=True).start()

        def refresh(self):
            props, self.ids = drive_target.list_properties(accounts_now())
            for key, value in props.items():
                self.setProperty(key, value)

        def loop(self):   # a sign-in finishes in another window: the new account shows up here by itself
            monitor = xbmc.Monitor()
            while not page_wait.idle(self.stop, monitor, 2):
                try:
                    self.refresh()
                except Exception:
                    pass

        def finish(self):
            self.stop.set()
            self.close()

        def onAction(self, action):
            if action.getId() in BACK:
                self.finish()

        def onClick(self, control):
            if control == 9001:
                self.finish()
            elif 9611 <= control <= 9610 + drive_target.SLOTS:
                n = control - 9611
                if n < len(self.ids):
                    account_page(xbmc, xbmcgui, self.ids[n])
                    self.refresh()
            elif control == 9620:
                xbmc.executebuiltin(ADD)
            elif control == 9630:
                self.pick_target()

        def pick_target(self):
            import choice_sheet
            found = accounts_now()
            ids = list(found)
            current = drive_target.target_id(found)
            spec = {'heading': t('Save downloads to'), 'sub': t("Finished downloads upload here, and the Library shows this account's files."), 'check': True,
                    'rows': [{'label': drive_target.name_of(found[i]), 'current': i == current} for i in ids]}
            pick = choice_sheet.choose(spec, xbmcgui=xbmcgui)
            if 0 <= pick < len(ids) and ids[pick] != current:
                drive_target.switch(ids[pick], state_dir(), was=current)
                self.refresh()
                say(xbmcgui, t('Downloads now go to %s') % drive_target.name_of(found[ids[pick]]))

    page = Page('IOSDriveAccounts.xml', HERE, 'Default', '1080i')
    page.doModal()
    if hasattr(page, 'stop'):
        page.stop.set()
    del page


def account_page(xbmc, xbmcgui, account_id):
    def browse(account, action, more, title, search=False):
        """My Drive, Search and Exports: the app's own folder page on Windows, Kodi's stock Videos window on the phone as before."""
        if os.name == 'nt':
            import files_browser_rules
            path = 'plugin://plugin.googledrive/?action=%s&content_type=video&driveid=%s%s' % (action, drive_target.drive_id(account), more)
            xbmc.executebuiltin(files_browser_rules.command('%s \u00b7 %s' % (drive_target.name_of(account), title) if not search else drive_target.name_of(account), path, search))
        else:
            xbmc.executebuiltin(BROWSE % (action, drive_target.drive_id(account), more))

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.refresh()

        def refresh(self):
            for key, value in drive_target.account_properties(accounts_now(), account_id).items():
                self.setProperty(key, value)
            try:                          # the place downloads go now, under "Where downloads go" (the full page, as on the Premiumize page)
                import download_route as dr
                self.setProperty('route', dr.LABEL.get(dr.current(state_dir(), True, dr.premiumize_signed(state_dir()), dr.pc_available()), ''))
            except Exception:
                self.setProperty('route', '')

        def onAction(self, action):
            if action.getId() in BACK:
                self.close()

        def onClick(self, control):
            found = accounts_now()
            account = found.get(account_id)
            if control == 9614:
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download_route_page)', True)
                self.refresh()
                return
            if control == 9001:
                self.close()
            elif account is None:
                self.close()
            elif control == 9611:
                was = drive_target.target_id(found)
                if was != account_id:
                    drive_target.switch(account_id, state_dir(), was=was)
                    self.refresh()
                    say(xbmcgui, t('Downloads now go to %s') % drive_target.name_of(account))
            elif control == 9612:
                browse(account, '_list_folder', '&path=%2F', t('My Drive'))
            elif control == 9613:
                browse(account, '_search', '', 'Google Drive', search=True)
            elif control == 9002:
                self.more(found, account)

        def more(self, found, account):
            import choice_sheet
            name = drive_target.name_of(account)
            spec = {'heading': name, 'sub': t('Remove takes the account off %s. Your videos in Google Drive stay where they are.') % device_words.this_device('phone'),
                    'rows': [{'label': t('Remove account'), 'detail': t('Signs %s out of %s.') % (device_words.this_device('phone'), name), 'tint': 'FFFF453A', 'glyph': 'trash.png'},
                             {'label': t('Exports'), 'detail': t('The add-on\'s export folders.'), 'tint': 'FF636366', 'glyph': 'folder.png'}],
                    'button': t('Cancel')}
            pick = choice_sheet.choose(spec, xbmcgui=xbmcgui)
            if pick == 0:
                self.remove(found, name)
            elif pick == 1:
                browse(account, '_list_exports', '', t('Exports'))

        def remove(self, found, name):
            try:
                accounts_store = store()
                accounts_store.remove_account(account_id)
                left = accounts_now(accounts_store)
                moved = drive_target.after_removal(left, account_id)
            except Exception as error:
                xbmc.log('Kodi iOS Drive accounts: removing an account failed (%s)' % type(error).__name__, xbmc.LOGWARNING)
                say(xbmcgui, t("Couldn't remove the account. Try again."))
                return
            xbmc.log('Kodi iOS Drive accounts: an account was removed from this device', xbmc.LOGINFO)
            say(xbmcgui, t('Removed. Downloads now go to %s') % moved if moved else t('Removed from ') + device_words.this_device('phone'))
            self.close()

    page = Page('IOSDriveAccount.xml', HERE, 'Default', '1080i')
    page.doModal()
    del page


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '')

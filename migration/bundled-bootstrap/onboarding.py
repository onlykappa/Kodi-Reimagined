"""First-launch checklist. Sign-in stays owned by each existing account flow."""
import os
import sys
import threading

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))


REOPEN_LIMIT = 8     # sign-ins started from the page that may close it and bring it back, in one visit


def action_for(key):
    import setup_items
    return next(item[-1] for item in setup_items.ITEMS if item[0] == key)


def run():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs
    import onboarding_state as state
    import onboarding_page as page
    import setup_state, tool_windows, page_wait
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    home = xbmcgui.Window(10000)
    KEYS = page.KEYS_WINDOWS if os.name == 'nt' else page.KEYS
    if home.getProperty('KodiIOS.OnboardingOpen'):return
    if 'auto' in sys.argv and not state.pending(folder):return
    home.setProperty('KodiIOS.OnboardingOpen', 'true')
    shown = {'chosen': False, 'clicked': False}    # chosen: the person left the page (Skip, Back, Start watching); clicked: a sign-in was started from it

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stop = threading.Event()
            self.states = {}
            self.refresh()
            state.record(folder, 'shown')
            try:threading.Thread(target=self.watch, daemon=True).start()
            except RuntimeError:xbmc.log('Kodi iOS welcome: refresh worker unavailable', xbmc.LOGWARNING)

        def refresh(self):
            if self.stop.is_set():return
            self.states = setup_state.gather(xbmc, xbmcgui, xbmcaddon, xbmcvfs,
                lambda:setup_state.drive_accounts(xbmcaddon, xbmcvfs), setup_state.own_signed)
            if self.stop.is_set():return
            if os.name == 'nt':
                self.states['subtitles'] = 'done' if self.subtitle_key() else 'todo'
                saved = self.home_saved()
                self.states['home'] = 'done' if saved else 'todo'
                self.setProperty('homesub', 'Saved on this PC \u00b7 %s. Peers see your VPN, not home.' % saved if saved else '')
            for n, key in enumerate(KEYS):
                self.setProperty('done.%d' % n, 'true' if self.states.get(key) == 'done' else '')
                self.setProperty('sub.%d' % n, 'true' if self.states.get(key) == 'subscribe' else '')   # signed in but AllDebrid has no subscription: the row says so and the button moves on
            self.next_key = next((key for key in (page.RECOMMENDED_WINDOWS if os.name == 'nt' else page.KEYS) if self.states.get(key) not in ('done', 'subscribe')), None)
            name = {'drive':'Google Drive', 'alldebrid':'Streaming', 'trakt':'Watch history', 'notify':'Notifications', 'subtitles':'Subtitles', 'home':'Home network'}
            self.setProperty('primary', 'Start with Google Drive' if self.next_key == 'drive' else
                             'Continue with ' + name[self.next_key] if self.next_key else ('Done' if os.name == 'nt' else 'Start watching'))

        def home_saved(self):
            """The date the home network was saved ('19 Dec'), or '' when it is not saved."""
            try:
                import datetime, vpn_check
                address, when = vpn_check.load_home(folder.rstrip('/\\'))
                if not address:return ''
                day = datetime.datetime.fromtimestamp(when) if when else None
                return '%d %s' % (day.day, day.strftime('%b')) if day else 'earlier'
            except Exception:return ''

        def open_home(self, saved):
            """The row opens the learn card, or once saved the 'Your addresses' card (Show addresses, Check again, Forget home network)."""
            try:
                import peer_window, vpn_flow
                profile = folder.rstrip('/\\')
                if saved:vpn_flow.addresses(profile, peer_window.info)
                else:vpn_flow.learn(profile, peer_window.info)
            except Exception as error:xbmc.log('Kodi Windows welcome: home network card: ' + type(error).__name__, xbmc.LOGWARNING)
            self.refresh()

        def subtitle_key(self):
            try:
                import subtitle_sources
                return any(subtitle_sources.load_keys(folder).values())
            except Exception:return False

        def watch(self):
            monitor = xbmc.Monitor()
            while not page_wait.idle(self.stop, monitor, 2):
                try:self.refresh()
                except Exception as error:xbmc.log('Kodi iOS welcome: %s' % type(error).__name__, xbmc.LOGWARNING)

        def finish(self):
            shown['chosen'] = True
            state.record(folder, 'complete' if self.next_key is None else 'deferred')
            self.stop.set()
            self.close()

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.finish()

        def onClick(self, ident):
            if ident == 9201:self.finish();return
            key = self.next_key if ident == 9200 else KEYS[ident - 9100] if 9100 <= ident < 9100 + len(KEYS) else None
            if key is None:
                if ident == 9200:self.finish()
                return
            if key == 'home':
                threading.Thread(target=self.open_home, args=(self.states.get(key) == 'done',), daemon=True).start();return
            if self.states.get(key) == 'done':return
            if self.states.get(key) == 'subscribe':
                import setup_items
                shown['clicked'] = True
                xbmc.executebuiltin(setup_items.SUBSCRIBE_ACTION);return
            shown['clicked'] = True
            if key == 'subtitles':
                xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,subtitlekey)')
            elif key == 'notify':
                import native_notify
                native_notify.ask()  # explanatory row precedes the real system permission prompt
            else:
                xbmc.executebuiltin(action_for(key))

    def settle():
        """A sign-in can close this page (PC 2026-12-12: after Google Drive the person landed on Home, not back on the checklist). Wait for the flow's own dialogs to finish,
        then say whether to show the checklist again: yes, unless a video plays or Kodi is closing."""
        try:
            monitor = xbmc.Monitor()
            if monitor.waitForAbort(1.5):return False
            waited = 0.0
            while xbmc.getCondVisibility('System.HasActiveModalDialog') and waited < 600:
                if monitor.waitForAbort(0.5):return False
                waited += 0.5
            return not xbmc.getCondVisibility('Player.HasVideo')
        except Exception:return False

    try:
        for _ in range(REOPEN_LIMIT + 1):
            shown['chosen'] = shown['clicked'] = False
            tool_windows.show(Page, page.WINDOW)
            # Back on this page after a sign-in until everything is done or the person says later (Skip, Back, Start watching).
            if shown['chosen'] or not shown['clicked'] or not settle():break
    finally:home.clearProperty('KodiIOS.OnboardingOpen')


if __name__ == '__main__':run()

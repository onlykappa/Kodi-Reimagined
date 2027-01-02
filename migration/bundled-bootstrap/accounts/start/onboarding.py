"""First-open sign-in flow: Welcome, "Set up Kodi", the Debrid picker and "You're all set" (owner-approved board docs/design/first-run-signin-mockups.html, 2026-12-22).
Sign-in stays owned by each existing account flow; the rows, counts and words are firstrun.py and the windows are drawn by onboarding_page.py (phone) and windows/ui/onboarding.py."""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))


REOPEN_LIMIT = 8     # sign-ins started from the page that may close it and bring it back, in one visit
DOWNLOAD_ACTION = 'RunScript(service.kodi.ios.bootstrap,download_route_page)'     # the PC; the phone opens its own picker, Store


def on_windows():
    return os.name == 'nt'


def action_for(key):
    import setup_items
    return next(item[-1] for item in setup_items.ITEMS if item[0] == key)


def run():
    import xbmc, xbmcgui, xbmcaddon, xbmcvfs
    import onboarding_state as state
    import onboarding_page as page
    import firstrun, debrid_services
    import setup_state, tool_windows, page_wait
    from reimagined_words import t
    folder = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    home = xbmcgui.Window(10000)
    windows = on_windows()
    KEYS = firstrun.keys(windows)
    if home.getProperty('KodiIOS.OnboardingOpen'):return
    if 'auto' in sys.argv and not state.pending(folder):return
    first = state.pending(folder)    # the Welcome page is for the very first open only; Settings can open the checklist again later without it
    home.setProperty('KodiIOS.OnboardingOpen', 'true')
    one = None
    if windows:      # one sign-in at a time: taps on a busy start each opened their own (Sir, 2026-12-23)
        import page_guard
        one = page_guard.OneAtATime(xbmc, xbmcgui)
    take = lambda: one is None or one.take()
    started = lambda: one.started() if one else None        # the step only handed a command to Kodi
    finished = lambda: one.finished() if one else None      # the step waited for its own window
    shown = {'chosen': False, 'clicked': False, 'outcome': '', 'summary': None}    # chosen: the person left the page (Skip, Back, Continue); clicked: a sign-in was started from it

    def debrid_state():
        """({service: signed in}, the saved choice): what the Debrid services page reads."""
        import debrid_choice
        return dict((key, bool(setup_state.own_signed(key))) for key in debrid_services.ORDER), debrid_choice.read(folder) or debrid_choice.DEFAULT

    def change_language():
        """The Welcome page's language row (PC): the list, then the change while no page of ours is open (reimagined_language.py in the Windows add-on)."""
        try:
            sys.path.append(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))
            import reimagined_language as language, set_controls
            target = language.ask(set_controls, xbmc)
            if target:language.change(xbmc, set_controls, target)
        except Exception as error:xbmc.log('Kodi Windows welcome: language: ' + type(error).__name__, xbmc.LOGWARNING)

    class Welcome(xbmcgui.WindowXMLDialog):
        def onInit(self):
            state.record(folder, 'shown')
            home.setProperty('KodiIOS.WelcomeShown', 'true')      # the Getting ready cover can come down now
            if windows:
                import reimagined_words as words
                for key, value in firstrun.welcome_words().items():self.setProperty(key, value)
                self.setProperty('language', words.language_line(xbmc))

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.close()

        def onClick(self, ident):
            if ident == 9200:shown['go'] = True;self.close()
            elif ident == 9201 and firstrun.RESTORE_ACTION:xbmc.executebuiltin(firstrun.RESTORE_ACTION)
            elif ident == 9202:shown['language'] = True;self.close()     # the language row: only the PC's page has it

    class Pick(xbmcgui.WindowXMLDialog):
        """Pick your debrid service: each row opens that service's own sign-in; the first one signed in becomes the one in use."""
        def onInit(self):
            from debrid_choose_page import Ops
            self.ops = Ops(xbmc, folder)
            self.again = 0.0
            self.fill()

        def fill(self):
            signed, saved = debrid_state()
            for n, row in enumerate(firstrun.picker_rows(signed, windows, saved)):
                self.setProperty('pick.%d.action' % n, row['action'])
                self.setProperty('pick.%d.done' % n, 'true' if row['done'] else '')

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.close()

        def onClick(self, ident):
            if ident in (9001, page.PICK_NONE):self.close();return    # "No service": nothing is changed, Kodi streams from peers
            n = ident - page.PICK_BASE
            if not 0 <= n < len(firstrun.PICK_SERVICES):return
            key = firstrun.PICK_SERVICES[n][0]
            before = self.ops.signed()
            if before.get(key) or time.monotonic() < self.again:return  # already signed in: the Debrid services page in Accounts manages it; or a second tap, kept by Kodi while the sign-in was open
            if not take():return
            shown['clicked'] = True
            began = one.clock() if one else 0
            try:self.ops.sign_in(key)                                   # waits until the service's code sheet is done
            finally:
                if one:one.handed(began)
                self.again = time.monotonic() + .3
            after = self.ops.signed()
            if after.get(key):
                debrid_services.after_sign_in(key, before, folder)
                self.close()
            else:
                try:self.fill()
                except Exception as error:xbmc.log('Kodi iOS Debrid picker: %s' % type(error).__name__, xbmc.LOGWARNING)

    class Store(xbmcgui.WindowXMLDialog):
        """Where downloads are stored (phone, sign-in board 2b/2c): a signed-in row is picked, one that is not opens its sign-in."""
        def onInit(self):
            self.stop = threading.Event()
            self.fill()
            try:threading.Thread(target=self.watch, daemon=True).start()
            except RuntimeError:pass

        def watch(self):
            monitor = xbmc.Monitor()
            while not page_wait.idle(self.stop, monitor, 2):self.fill()      # Google Drive is signed in from its own page, by another add-on: the row changes by itself

        def finish(self):
            self.stop.set()
            self.close()

        def fill(self):
            try:
                import download_route
                drive, premiumize = download_route.drive_signed(), download_route.premiumize_signed(folder)
                for key, value in firstrun.store_props(download_route.current(folder, drive, premiumize, True), drive, premiumize).items():self.setProperty(key, value)
            except Exception as error:xbmc.log('Kodi iOS download place: %s' % type(error).__name__, xbmc.LOGWARNING)

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.finish()

        def onClick(self, ident):
            if ident in (9001, page.STORE_DONE):self.finish();return
            n = ident - page.STORE_BASE
            if not 0 <= n < len(firstrun.STORE_ROWS):return
            import download_route
            import download_route_page
            word = firstrun.STORE_ROWS[n][0]
            signed = {'pc': True, 'drive': download_route.drive_signed(), 'premiumize': download_route.premiumize_signed(folder)}
            if signed[word]:
                download_route.write(word, folder)
            else:
                download_route_page.Ops(xbmc, xbmcgui, folder, os.path.dirname(os.path.abspath(__file__))).sign_in(word)      # waits for the sign-in
            self.fill()

    class AllSet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            for key, value in firstrun.summary_properties(shown['summary'] or []).items():self.setProperty(key, value)

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.close()

        def onClick(self, ident):
            if ident == 9200:self.close()

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stop = threading.Event()
            self.states = {}
            self.refresh()
            state.record(folder, 'shown')
            try:threading.Thread(target=self.watch, daemon=True).start()
            except RuntimeError:xbmc.log('Kodi iOS welcome: refresh worker unavailable', xbmc.LOGWARNING)

        def who(self):
            """What a finished row says and the summary lists: the debrid service in use, the watch history service, where downloads go."""
            out = {'debrid_key': '', 'debrid': '', 'watch_key': '', 'watch': '', 'place': ''}
            try:
                signed, saved = debrid_state()
                out['debrid_key'], out['debrid'] = firstrun.debrid_key(signed, saved), firstrun.debrid_name(signed, saved)
            except Exception:pass
            try:
                trakt = setup_state.trakt_state(xbmc, xbmcaddon)[0]
                simkl = bool(setup_state.own_signed('simkl'))
                out['watch'] = firstrun.watch_name(trakt, simkl)
                out['watch_key'] = 'trakt' if trakt else 'simkl' if simkl else ''
            except Exception:pass
            try:
                import download_route
                out['place'] = download_route.current(folder, self.states.get('drive') == 'done', bool(setup_state.own_signed('premiumize')), pc=download_route.pc_available())
            except Exception:pass
            return out

        def refresh(self):
            if self.stop.is_set():return
            self.states = setup_state.gather(xbmc, xbmcgui, xbmcaddon, xbmcvfs,
                lambda:setup_state.drive_accounts(xbmcaddon, xbmcvfs), setup_state.own_signed)
            if self.stop.is_set():return
            saved = ''
            if not windows:self.states['download'] = 'done'      # This iPhone is always there
            if windows:
                self.states['subtitles'] = 'done' if self.subtitle_key() else 'todo'
                saved = self.home_saved()
                self.states['home'] = 'done' if saved else 'todo'
            self.who_now = who = self.who()
            names = firstrun.names(self.states, windows, who['debrid'], who['watch'])
            if saved:names['home'] = t('Saved %s') % saved if saved != 'earlier' else t('Saved')
            for n, key in enumerate(KEYS):
                self.setProperty('done.%d' % n, 'true' if self.states.get(key) == 'done' else '')
                self.setProperty('sub.%d' % n, 'true' if self.states.get(key) == 'subscribe' else '')   # signed in but AllDebrid has no subscription: the row says so and the button moves on
                self.setProperty('name.%d' % n, names.get(key, ''))
                if key == 'download' and not windows:self.setProperty('name.%d' % n, firstrun.place_name(who['place']))
                if key == 'download':self.setProperty('act.%d' % n, (firstrun.place_name(who['place']) + ' \u203a') if firstrun.place_name(who['place']) else t('Choose \u203a'))
            self.setProperty('progress', firstrun.progress_line(self.states, windows))
            self.setProperty('count', str(firstrun.progress(self.states, windows)[0]))
            self.setProperty('primary', firstrun.primary(self.states, windows))
            self.setProperty('later', firstrun.later(self.states, windows))

        def home_saved(self):
            """The date the home network was saved ('19 Dec'), or '' when it is not saved."""
            try:
                import datetime, vpn_check
                address, when = vpn_check.load_home(folder.rstrip('/\\'))
                if not address:return ''
                day = datetime.datetime.fromtimestamp(when) if when else None
                return '%d %s' % (day.day, t(day.strftime('%b'), 'month')) if day else 'earlier'
            except Exception:return ''

        def open_home(self, saved):
            """The row opens the learn card, or once saved the 'Your addresses' card (Show addresses, Check again, Forget home network)."""
            try:
                import peer_window, vpn_flow
                profile = folder.rstrip('/\\')
                if saved:vpn_flow.addresses(profile, peer_window.info)
                else:vpn_flow.learn(profile, peer_window.info)
            except Exception as error:xbmc.log('Kodi Windows welcome: home network card: ' + type(error).__name__, xbmc.LOGWARNING)
            finally:finished()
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

        def finish(self, outcome):
            """outcome: 'continue' (the white button once something is set: the summary follows) or 'skip' (Skip for now, the small link, Back: straight to Home)."""
            shown['chosen'] = True
            shown['outcome'] = outcome
            who = getattr(self, 'who_now', None) or {}
            shown['summary'] = firstrun.summary_rows(self.states, windows, who.get('debrid_key', ''), who.get('debrid', ''), who.get('watch_key', ''), who.get('watch', ''), who.get('place', ''))
            done, total = firstrun.progress(self.states, windows)
            state.record(folder, 'complete' if done == total else 'deferred')
            self.stop.set()
            self.close()

        def onAction(self, action):
            if action.getId() in tool_windows.BACK:self.finish('skip')

        def onClick(self, ident):
            if ident == 9200:self.finish('continue' if firstrun.signed_up(self.states, windows) else 'skip');return
            if ident == 9201:self.finish('skip');return
            key = KEYS[ident - 9100] if 9100 <= ident < 9100 + len(KEYS) else None
            if key is None:return
            if key != 'home' and key != 'download' and self.states.get(key) == 'done':return
            if not take():return
            try:self.step(key)
            except Exception:
                finished();raise                     # whatever fails, the rows can be pressed again

        def step(self, key):
            if key == 'download' and not windows:
                try:
                    tool_windows.show(Store, page.STORE_WINDOW)
                finally:finished()
                self.refresh();return
            if key == 'download':
                shown['clicked'] = True
                xbmc.executebuiltin(DOWNLOAD_ACTION);started();return
            if key == 'home':
                threading.Thread(target=self.open_home, args=(self.states.get(key) == 'done',), daemon=True).start();return
            if self.states.get(key) == 'subscribe':
                import setup_items
                shown['clicked'] = True
                xbmc.executebuiltin(setup_items.SUBSCRIBE_ACTION);started();return
            shown['clicked'] = True
            if key == 'alldebrid':
                finished()                           # the picker's own rows ask again, one at a time
                tool_windows.show(Pick, page.PICK_WINDOW)
                try:self.refresh()
                except Exception as error:xbmc.log('Kodi iOS welcome: %s' % type(error).__name__, xbmc.LOGWARNING)
            elif key == 'subtitles':
                xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,subtitlekey)');started()
            elif key == 'notify':
                import native_notify
                try:native_notify.ask()  # explanatory row precedes the real system permission prompt
                finally:finished()
            else:
                xbmc.executebuiltin(action_for(key));started()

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
        if first:
            while True:
                shown['go'] = shown['language'] = False
                tool_windows.show(Welcome, page.WELCOME_WINDOW)
                if not shown['language']:break
                change_language()      # then the Welcome page again, in the new words
            if not shown['go']:    # Back on the Welcome page: Home now, the skipped steps wait in Settings > Finish setting up
                state.record(folder, 'deferred')
                return
        for _ in range(REOPEN_LIMIT + 1):
            shown['chosen'] = shown['clicked'] = False
            tool_windows.show(Page, page.WINDOW)
            # Back on this page after a sign-in until everything is done or the person says later (Skip for now, Back, Continue).
            if shown['chosen'] or not shown['clicked'] or not settle():break
        if shown['outcome'] == 'continue' and shown['chosen']:
            tool_windows.show(AllSet, page.ALLSET_WINDOW)
    finally:home.clearProperty('KodiIOS.OnboardingOpen')


if __name__ == '__main__':run()

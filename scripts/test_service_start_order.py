"""The background service must not wait for the first-run page before it starts its loops, and the skin lock must be set before anything can load Home.

iPhone 7 fresh install, build 925 (owner log, 2026-12-02): service.py showed the "Set up Kodi" page inside its own thread before starting the Sports loop, the Crew / DNS patch, the diagnostics
watcher and the set-up that gives TMDb Helper its source routes, so on a fresh install none of them ran (19 minutes, no start-up stage in the log): Sports found no sources, a searched show's
download opened only TMDb Helper. The same log showed 244 skin reloads: the patched Fuse Home schedules ReloadSkin() on every load while Home.FirstRun is unset unless KodiIOS.Activating is set,
and the lock was only set after the page. This test pins the order in the source."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SERVICE = (Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/service.py').read_text(encoding='utf-8')
RUN = SERVICE[SERVICE.index('def run():'):]


def at(text):
    found = RUN.find(text)
    if found < 0:
        raise AssertionError('not found in run(): %r' % text)
    return found


class Order(unittest.TestCase):
    def test_the_skin_lock_is_set_before_anything_starts_or_first_open_is_decided(self):
        lock = at("window.setProperty(LOCK,'true')")
        self.assertLess(lock, at('threading.Thread(target=sports_data_loop'))
        self.assertLess(lock, at('onboarding_state.pending'))

    def test_every_independent_loop_starts_before_the_first_open_screen(self):
        wait = at('onboarding_state.pending')
        for loop in ('threading.Thread(target=sports_data_loop', 'threading.Thread(target=continue_guard_loop',
                     'threading.Thread(target=housekeeping.run', "housekeeping.add('vpn look'", 'portrait_thread=threading.Thread(target=portrait.run_service'):
            self.assertLess(at(loop), wait, loop)

    def test_first_open_is_decided_and_recorded_before_set_up_runs(self):
        first = at('onboarding_state.pending')
        self.assertLess(first, at('def prepare_generated'))
        self.assertLess(first, at('generate(skin,'))
        self.assertLess(first, at('result=initialize('))
        self.assertLess(at('ready_screen.start('), at('result=initialize('))

    def test_the_checklist_page_comes_after_set_up_not_before(self):
        # Build 925/933: the page before set-up held the whole service up and the owner saw Home for 5 s first. Now the Getting ready screen covers set-up and the page follows it.
        self.assertGreater(at('first-run checklist page'), at("stage('complete')"))
        self.assertGreater(at('import onboarding;onboarding.run()'), at('ready_screen.finish()'))
        self.assertLess(at('ready_screen.finish()'), at('threading.Thread(target=welcome'))

    def test_the_lock_is_cleared_when_set_up_ends_or_after_the_checklist_page(self):
        self.assertRegex(RUN, r"if not welcome_next:window\.clearProperty\(LOCK\)")
        self.assertRegex(RUN, r"finally:uncover\(\);window\.clearProperty\(LOCK\)")   # the checklist page's own thread
        self.assertIn("welcome_next=bool(first_open and state['stage']=='complete')", RUN)

    def test_set_up_stages_feed_the_screen_and_a_failure_to_open_it_never_stops_set_up(self):
        self.assertLess(at('ready_screen=None'), at('def stage('))
        self.assertIn('if ready_screen:ready_screen.set_stage(value)', RUN)
        self.assertIn("diagnostics.log_exception(xbmc,'getting_ready',error)", RUN)

    def test_the_getting_ready_screen_starts_before_the_slow_file_copies_and_opens_over_any_window(self):
        # Build 971 (iPhone 7): the screen started 9.5 s after the service because the add-on payload was copied first, and opened 14 s later still because
        # someone who had opened Settings was not on Home. It now starts first and opens whenever a skin window is showing.
        self.assertLess(at("ready_screen.start(resumed)"), at('first-run checklist page'))
        self.assertIn('getting_ready.Screen(xbmc,xbmcgui,open_ready,screen_ready,', RUN)
        self.assertIn("Window.IsActive(fullscreenvideo)", RUN)

    def test_nothing_reloads_the_skin_while_the_checklist_is_open(self):
        loop = RUN[RUN.index('def trakt_rows_loop'):RUN.index('threading.Thread(target=trakt_rows_loop')]
        self.assertIn('if window.getProperty(LOCK):', loop)        # build 971: the rows refresh reloaded the skin 2 s after the checklist opened and closed it
        self.assertLess(at("trakt_rows.sync(profile,setup_state.trakt_state"), at('generate(skin,xbmc.getSkinDir'))

    def test_an_interrupted_set_up_is_retried_once_without_a_dialog(self):
        self.assertLess(at("result=='IN PROGRESS'"), at("choice_sheet.choose({'heading':t('Kodi iOS Reimagined')"))
        self.assertIn('retry_initialization(profile,api);continue', RUN)

    def test_the_log_says_what_the_first_open_is_doing(self):
        self.assertIn('first open, Getting ready screen', RUN)
        self.assertIn('first-run checklist page', RUN)


    def test_the_first_launch_cover_is_always_taken_off(self):
        # owner build 971: Home showed for ~16 s before the Getting ready dialog; Startup.xml now draws the screen itself (getting_ready.cover) until the service clears Portrait.FirstCover
        self.assertIn("Skin.Reset(Portrait.FirstCover)", RUN)
        self.assertIn("else:uncover()", RUN)   # a start that is not a first open never leaves it up
        self.assertIn("ready_screen=None;uncover()", RUN)   # nor does a screen that could not open
        self.assertIn("if not welcome_next:uncover()", RUN)
        self.assertIn("finally:uncover()", RUN)   # nor a checklist that ended

    def test_background_jobs_start_through_the_quiet_gate(self):
        # Owner, 2026-12-03 (logs b36e1e9e, 983388ce): a game opened at launch found sources 29-36 s later because everything started at once.
        for name in ('episode_watch_runtime.run', 'onepace_show.run', 'anticipated.bell_service', 'library_watch.run', 'transfer_history.watch'):
            self.assertIn('target=defer(', RUN[RUN.index(name) - 40:RUN.index(name)], name)
        for name in ('debrid_loop', 'library_lists'):
            self.assertRegex(RUN, r'threading\.Thread\(target=defer\(\d+,%s\)' % name)

    def test_running_loops_wait_while_a_sports_page_is_open(self):
        # Owner, 2026-12-03: pause the app's own work while someone is on a Sports page.
        self.assertIn('sports_focus,calm,defer=startup_gate.build(xbmc,monitor,window,', SERVICE)   # the main service
        self.assertIn('sports_focus,calm,defer=startup_gate.build(xbmc,monitor,gate_window,', SERVICE)   # drive_uploads builds its own: its names are not the service's (build 986 CI)
        for part in ('target=defer(30,episode_watch_runtime.run),args=(calm,', 'target=defer(60,onepace_show.run),args=(calm,', 'target=defer(45,anticipated.bell_service),args=(calm,',
                     'target=defer(20,library_watch.run),args=(xbmc,xbmcaddon,xbmcvfs,calm,', 'args=(profile,transfer_rates,calm.waitForAbort)',
                     'while not calm.waitForAbort(10):', 'idle=lambda:not monitor.abortRequested() and not sports_focus()'):
            self.assertIn(part, RUN)


    def test_the_loop_and_the_crew_are_retired_not_installed_or_handled(self):
        # Owner, 2026-12-06: the app installs, patches and hides nothing of theirs; a phone that has them gets them removed once (retired_addons.py).
        for gone in ('install_loop', 'loop_install', 'sports_loop', 'loop_quiet', 'jet_dialog_hider', 'loop_notice', 'crew_notice', 'sports_crew_patch', 'QuietBox', 'suppress_startup_ui'):
            self.assertNotIn(gone, SERVICE, gone)
        self.assertIn('retired_addons.remove_once(', SERVICE)
        self.assertLess(SERVICE.index('retired_addons.remove_once('), SERVICE.index("stage('prepare')") if "stage('prepare')" in SERVICE else len(SERVICE))
        self.assertLess(at("stage('sources')"), at("stage('complete')"))

    def test_fuse_first_run_flag_is_set_before_the_lock_clears_and_the_reload(self):
        # Owner log 62675475: Fuse's own first-run work (10.5 s update_xml + a reload) ran when the lock cleared, so Home showed nothing for 10 to 15 s.
        flag = SERVICE.index("invoke('Skin.SetBool(Home.FirstRun)')")
        self.assertLess(flag, SERVICE.index("invoke('ReloadSkin()')", flag))
        self.assertIn("state['stage']=='complete'", SERVICE[flag - 400:flag])

    def test_tmdb_helper_player_files_are_installed_on_every_start(self):
        # Owner log 65351c47: a fresh iPhone 7 profile had no ios.own.json / ios.elementum.json (commit dbb3e58 removed the calls), so Download said Elementum was not installed.
        self.assertIn('install_players(root,profile,', SERVICE)
        self.assertLess(SERVICE.index('install_players(root,profile,'), SERVICE.index("stage('prepare')") if "stage('prepare')" in SERVICE else len(SERVICE))


if __name__ == '__main__':
    unittest.main()

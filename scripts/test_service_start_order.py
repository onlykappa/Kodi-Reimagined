"""The background service must not wait for the first-run page before it starts its loops, and the skin lock must be set before anything can load Home.

iPhone 7 fresh install, build 925 (owner log, 2026-12-02): service.py showed the "Set up Kodi" page inside its own thread before starting the Sports loop, the Crew / DNS patch, the diagnostics
watcher and the set-up that gives TMDb Helper its source routes, so on a fresh install none of them ran (19 minutes, no start-up stage in the log): Sports found no sources, a searched show's
download opened only TMDb Helper. The same log showed 244 skin reloads: the patched Fuse Home schedules ReloadSkin() on every load while Home.FirstRun is unset unless KodiIOS.Activating is set,
and the lock was only set after the page. This test pins the order in the source."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
SERVICE = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
RUN = SERVICE[SERVICE.index('def run():'):]


def at(text):
    found = RUN.find(text)
    if found < 0:
        raise AssertionError('not found in run(): %r' % text)
    return found


class DeviceJobs(unittest.TestCase):
    """Beta, 2026-12-31: without the Google Drive add-on no download to the device ever began, its worker was started behind the look for that add-on."""
    PHONES = ['audio_language_loop', 'pc_downloads_loop', 'premiumize_lists', 'premiumize_transfers_loop', 'simkl_loops', 'trakt_sync_loop']

    def setUp(self):
        import ast
        from unittest import mock
        self.started, self.waits, self.there, self.broken, self.worker = [], [], [False], [], []
        me, tree = self, ast.parse(SERVICE)
        body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('drive_uploads', 'keep_copying')]

        class Thread(object):
            def __init__(self, target, args=(), daemon=None):
                self.target = target

            def start(self):
                me.started.append(self.target)

        def use_clouddrive(*args):      # the first step that needs Drive
            me.broken.append(1)
            raise RuntimeError('Drive broke')
        self.xbmc = types.SimpleNamespace(LOGINFO=1, LOGWARNING=2, log=lambda *a: None, getCondVisibility=lambda text: 'googledrive' in text and self.there[0], Player=None)
        window = types.SimpleNamespace(getProperty=lambda name: '', setProperty=lambda *a: None)
        fakes = {'xbmc': self.xbmc, 'xbmcaddon': mock.Mock(), 'xbmcgui': types.SimpleNamespace(Window=lambda number: window), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: path),
                 'startup_gate': types.SimpleNamespace(build=lambda xbmc, monitor, *a: (None, types.SimpleNamespace(waitForAbort=monitor.waitForAbort), lambda delay, target: target)), 'slowdown': mock.Mock(),
                 'pinned_addons': types.SimpleNamespace(use_clouddrive=use_clouddrive), 'netwatch': mock.Mock(),
                 'pc_downloads_worker': types.SimpleNamespace(run=lambda folder, wait, log, failed, aborted: (log('a line'), me.worker.append((folder, wait, aborted))))}
        patched = mock.patch.dict(sys.modules, fakes)
        patched.start()
        self.addCleanup(patched.stop)
        self.names = {'os': types.SimpleNamespace(name='posix', path=_os.path), 'sys': sys, 'time': __import__('time'), 'json': json, 'Path': Path, 'LOCK': 'lock', 't': str, 'airplay': mock.Mock(),
                      'diagnostics': types.SimpleNamespace(redact=str, log_exception=lambda *a: None), 'notices': mock.Mock(), 'threading': types.SimpleNamespace(Thread=Thread)}
        exec(compile(ast.Module(body=body, type_ignores=[]), 'service', 'exec'), self.names)

    def monitor(self, rounds=2, then=None):
        def wait(seconds):
            self.waits.append(seconds)
            if then:
                then()
            return len(self.waits) >= rounds
        return types.SimpleNamespace(waitForAbort=wait, abortRequested='aborted')

    def names_started(self):
        return sorted(target.__name__ for target in self.started)

    def test_without_the_drive_add_on_the_devices_downloads_begin_once(self):
        monitor = self.monitor()
        self.names['keep_copying'](monitor, Path('home'), Path('profile'))
        self.assertEqual(self.names_started(), self.PHONES)
        self.assertEqual(self.waits, [60, 60])      # it stays until Kodi closes: a PC takes a return for a fault
        self.assertFalse(self.broken)
        next(target for target in self.started if target.__name__ == 'pc_downloads_loop')()      # and nothing it uses is made only further down
        self.assertEqual([(Path(folder), wait, aborted) for folder, wait, aborted in self.worker], [(Path('profile/addon_data/service.kodi.ios.bootstrap'), monitor.waitForAbort, 'aborted')])

    def test_an_error_in_the_drive_part_starts_no_second_worker(self):
        self.there[0] = True
        self.names['keep_copying'](self.monitor(3), Path('home'), Path('profile'))
        self.assertEqual((len(self.broken), self.names_started()), (3, self.PHONES))

    def test_the_add_on_may_come_later(self):
        self.names['keep_copying'](self.monitor(3, lambda: self.there.__setitem__(0, True)), Path('home'), Path('profile'))
        self.assertTrue(self.broken)
        self.assertEqual(self.names_started(), self.PHONES)

    def test_a_broken_add_on_on_a_pc_does_not_end_the_downloads(self):
        self.names['os'].name, self.there[0] = 'nt', True
        kodi = types.SimpleNamespace(waitForAbort='kodi waits', abortRequested='kodi ends')

        def attempt(behind):      # runtime.py: WorkerMonitor, a new one for each attempt, cancelled after it
            monitor = self.monitor()
            monitor.kodi, monitor.abortRequested = behind, 'the attempt ends'
            with self.assertRaises(RuntimeError):
                self.names['drive_uploads'](monitor, Path('home'), Path('profile'))
        attempt(kodi)
        attempt(kodi)
        once = ['pc_downloads_loop', 'premiumize_lists', 'premiumize_transfers_loop']
        self.assertEqual(self.names_started(), once)
        next(target for target in self.started if target.__name__ == 'pc_downloads_loop')()
        self.assertEqual(self.worker[0][1:], ('kodi waits', 'kodi ends'))      # it goes on until Kodi closes
        attempt(types.SimpleNamespace(waitForAbort='w', abortRequested='a'))      # the service itself began anew: the old loops ended with it
        self.assertEqual(self.names_started(), sorted(2 * once))


class SecondStart(unittest.TestCase):
    """iPhone builds 1382 and 1384 (2026-12-31): the second start after a new installation did the whole set-up once more, because the first one left only one of its two marks."""
    PIECE = textwrap.dedent('\n'.join(('  ' + line) if not line.startswith('  ') else line for line in RUN[RUN.index("  if result=='IN PROGRESS':"):RUN.index('  if first_open and xbmc.getSkinDir()==FUSE:')].splitlines()))

    def start(self, profile, generated=False, result='COMPLETE', changed=0, revision='r1'):
        """The end of one start. `generated`: its set-up built the views. Returns how often this part built them again."""
        built = []
        names = {'result': result, 'generated': generated, 'profile': profile, 'json': json, 'REVISION': revision, 'FUSE': 'fuse', 'navigation': {'changed_files': changed}, 'api': None, 't': str,
                 'xbmc': types.SimpleNamespace(getSkinDir=lambda: 'fuse'), 'restore': lambda *a: None, 'xbmcgui': types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(ok=lambda *a: None))}

        def prepare_generated(sync=True):
            built.append(sync)
            names['generated'] = True
        names['prepare_generated'] = prepare_generated
        exec(self.PIECE, names)
        return len(built)

    def setUp(self):
        self.profile = Path(tempfile.mkdtemp())
        self.marks = self.profile / 'addon_data/service.kodi.ios.bootstrap'

    def test_a_finished_first_start_is_not_done_again(self):
        self.assertEqual(self.start(self.profile, generated=True), 0)
        self.assertEqual(sorted(p.name for p in self.marks.iterdir()), ['reimagined-skin-ready', 'startup-ready.json'])
        self.assertEqual(self.start(self.profile), 0)

    def test_an_older_phone_without_the_mark_gets_its_one_repair(self):
        self.start(self.profile, generated=True)
        (self.marks / 'reimagined-skin-ready').unlink()
        self.assertEqual([self.start(self.profile), self.start(self.profile)], [1, 0])

    def test_changed_files_or_a_new_revision_still_build_again(self):
        self.start(self.profile, generated=True)
        self.assertEqual([self.start(self.profile, changed=2), self.start(self.profile, revision='r2'), self.start(self.profile, revision='r2')], [1, 1, 0])

    def test_a_set_up_that_broke_off_is_repeated(self):
        self.start(self.profile, generated=True, result='IN PROGRESS')
        self.assertFalse((self.marks / 'reimagined-skin-ready').exists())
        self.assertEqual(self.start(self.profile), 1)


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
        self.assertRegex(RUN, r"finally:\s*uncover\(\);window\.clearProperty\(LOCK\)")   # the checklist page's own thread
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
        self.assertRegex(RUN, r"finally:\s*uncover\(\)")   # nor a checklist that ended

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

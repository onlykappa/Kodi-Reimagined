"""First boot, restart, interruption, failed dependencies and data preservation."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch
import windows_initialize as win
import shared_files

spec = importlib.util.spec_from_file_location('win_service', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py')
service = importlib.util.module_from_spec(spec);spec.loader.exec_module(service)


class AtomicWrite(unittest.TestCase):
    """WIN-151: os.replace raised PermissionError for a moment while another thread had startup.json open; set-up then showed "Setup could not finish"."""
    def test_a_brief_permission_error_is_retried(self):
        import os
        real, calls = os.replace, []

        def flaky(a, b):
            calls.append(1)
            if len(calls) < 3:raise PermissionError(13, 'in use')
            return real(a, b)
        with tempfile.TemporaryDirectory() as tmp, patch('os.replace', flaky), patch.object(service.time, 'sleep'):
            target = Path(tmp) / 'sub' / 'startup.json'
            service.atomic(target, {'a': 1})
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')), {'a': 1})
        self.assertEqual(len(calls), 3)

    def test_a_lasting_permission_error_still_raises(self):
        with tempfile.TemporaryDirectory() as tmp, patch('os.replace', side_effect=PermissionError(13, 'locked')) as rep, patch.object(service.time, 'sleep'):
            with self.assertRaises(PermissionError):
                service.atomic(Path(tmp) / 'startup.json', {})
        self.assertEqual(rep.call_count, 8)


class SharedSettings(unittest.TestCase):
    def test_the_pc_defines_drive_upload_delete_as_true(self):
        # PC 2026-12-20: getSettingBool('drive_upload_delete') raised TypeError "Invalid setting type" every 20 s once a finished torrent existed.
        import re
        source = (win.ROOT / 'scripts/windows_initialize.py').read_text(encoding='utf-8')
        written = re.search(r"settings\.write_text\('(<settings>.*?</settings>)'", source).group(1)
        node = ET.fromstring(written).find("setting[@id='drive_upload_delete']")
        self.assertIsNotNone(node)
        self.assertEqual(node.get('default'), 'true')


class ExitGuard(unittest.TestCase):
    def watch(self, abort_after=None, notice=None, film=False):
        """Runs the guard with a fake Kodi; returns the calls to quitter.finish as (restart, film)."""
        import threading, time
        calls, made, threads = [], [], []
        folder = str(win.ROOT / 'migration/windows/service.kodi.windows.bootstrap')
        if folder not in sys.path:sys.path.insert(0, folder)

        class Monitor:
            def __init__(self):
                made.append(self);threads.append(threading.current_thread().name);self.looks = 0
            def onNotification(self, sender, method, data):pass
            def waitForAbort(self, seconds):
                self.looks += 1;time.sleep(0.01)
                if notice and self.looks == 3:self.onNotification('xbmc', 'System.OnQuit', notice)
                return bool(abort_after and self.looks > abort_after)

        class Xbmc:
            LOGINFO = LOGWARNING = 0
            def log(self, *a):pass
            def Player(self):return type('P', (), {'isPlayingVideo': lambda s: film})()
        Xbmc.Monitor = Monitor
        home = type('Home', (), {'getProperty': lambda s, k: ''})()
        with patch('os.name', 'nt'):
            thread = service.exit_guard(Xbmc(), None, home, 'root', 'profile', finish=lambda h, r, p, restart, film, log: calls.append((restart, film)))
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(threads, ['kodi-windows-exit-guard'])      # Kodi calls onNotification only in the thread that made the Monitor (beta 3's log: the notice never came)
        return calls

    def test_it_ends_kodi_on_the_quit_notice_and_never_on_an_abort_alone(self):
        self.assertEqual(self.watch(notice='{"exitcode":0}'), [(False, False)])
        self.assertEqual(self.watch(notice='{"exitcode":0}', film=True), [(False, True)])
        self.assertEqual(self.watch(abort_after=2), [])      # Kodi stopping only this service sends no notice: Kodi stays open

    def test_a_restart_opens_kodi_again_and_a_power_off_is_left_to_windows(self):
        self.assertEqual(self.watch(notice='{"exitcode":65}'), [(True, False)])
        self.assertEqual(self.watch(notice='{"exitcode":64}'), [])
        self.assertEqual(self.watch(notice='{"exitcode":66}'), [])

    def test_it_does_nothing_off_windows(self):
        with patch('os.name', 'posix'):       # the guard only arms on Windows; this test used to be run on other systems only
            self.assertIsNone(service.exit_guard(None, None))


class Startup(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name);self.install = self.base / 'Kodi';self.source = self.base / 'input'
        self.install.mkdir();self.source.mkdir()
        (self.install / 'kodi.exe').write_bytes(b'native fixture')
        (self.install / 'system').mkdir()
        (self.install / 'system/addon-manifest.xml').write_text('<addons/>')
        def addon(base, name, requires=''):
            folder = base / name;folder.mkdir(parents=True)
            (folder / 'addon.xml').write_text('<addon id="%s" version="3.0.0"><requires>%s</requires></addon>' % (name, requires))
        addon(self.install / 'addons', 'xbmc.python')
        addon(self.source, win.SKIN, '<import addon="xbmc.python" version="3.0.0"/>')
        (self.source / win.SKIN / '1080i').mkdir()
        (self.source / win.SKIN / '1080i/Home.xml').write_text('<window/>')

    def test_a_fresh_start_shows_no_add_ons_and_no_updates(self):
        """Sir, 2026-12-23. The build saves the names of everything it brings; then one add-on of the person's own is the only one listed."""
        def addon(base, name):
            folder = base / name;folder.mkdir(parents=True)
            (folder / 'addon.xml').write_text('<addon id="%s" version="1.0.0"/>' % name)
        for name in ('metadata.local', 'skin.estuary', 'peripheral.joystick', 'service.xbmc.versioncheck'):addon(self.install / 'addons', name)
        for name in ('plugin.googledrive', 'plugin.video.pov', 'repository.elementumorg', 'script.module.requests', 'script.skinvariables'):addon(self.source, name)
        win.stage(self.install, self.source)
        import os
        import types
        names = os.listdir(self.install / 'addons')
        kodi = types.SimpleNamespace(executeJSONRPC=lambda text: json.dumps({'result': {'addons': [
            {'addonid': n, 'name': n, 'type': 'xbmc.python.pluginsource', 'enabled': True} for n in names]}}))
        spec = importlib.util.spec_from_file_location('win_data_built', self.install / 'addons' / win.ID / 'addons_data.py')
        page = importlib.util.module_from_spec(spec);spec.loader.exec_module(page)
        self.assertEqual(page.addons(kodi, page.shipped()), [])
        self.assertTrue(set(names) <= page.shipped() | {n for n in names if not (self.install / 'addons' / n / 'addon.xml').is_file()})
        names.append('plugin.video.mine')
        self.assertEqual([a['id'] for a in page.addons(kodi, page.shipped())], ['plugin.video.mine'])

    def test_the_add_ons_the_build_changed_keep_our_version(self):
        data = win.addons_data()
        self.source.parent.joinpath('payload-provenance.json').write_text(json.dumps({'changed': ['script.changed', 'plugin.video.youtube']}))
        self.addCleanup(self.source.parent.joinpath('payload-provenance.json').unlink)
        for name in ('script.changed', 'script.plain') + tuple(k for k in data.KEPT if k != win.SKIN) + data.UPDATABLE:
            folder = self.source / name;folder.mkdir(parents=True, exist_ok=True)
            (folder / 'addon.xml').write_text('<addon id="%s" version="1.2.3" name="x"/>' % name)
        win.stage(self.install, self.source)
        version = lambda n: ET.parse(self.install / 'addons' / n / 'addon.xml').getroot().get('version')
        kept = (self.install / 'addons' / win.ID / data.KEPT_FILE).read_text().split()
        self.assertEqual(set(kept), {'script.changed'} | set(data.KEPT))
        self.assertEqual(version('plugin.video.youtube'), '1.2.3')      # changed by us, and still updatable
        self.assertTrue(all(version(n).startswith('1:') for n in kept), {n: version(n) for n in kept})
        self.assertEqual(version('script.plain'), '1.2.3')

    def test_the_first_ps4_controller_gets_the_map_of_the_later_one(self):
        folder = self.base / 'add-ons' / win.PADS
        self.assertFalse(win.first_ps4_pad(self.base / 'add-ons'))
        folder.mkdir(parents=True)
        later = b'<buttonmap><device name="Wireless Controller" provider="directinput" vid="054C" pid="09CC" buttoncount="14" hatcount="1" axiscount="6"/></buttonmap>'
        (folder / win.PS4_NEW).write_bytes(later)
        self.assertTrue(win.first_ps4_pad(self.base / 'add-ons'))
        self.assertEqual((folder / win.PS4_FIRST).read_bytes(), later.replace(b'09CC', b'05C4'))
        self.assertEqual((folder / win.PS4_NEW).read_bytes(), later)
        (folder / win.PS4_FIRST).write_bytes(b'Kodi has one now')
        self.assertFalse(win.first_ps4_pad(self.base / 'add-ons'))
        (folder / win.PS4_FIRST).unlink();(folder / win.PS4_NEW).write_bytes(b'<other/>')
        with self.assertRaises(ValueError):win.first_ps4_pad(self.base / 'add-ons')

    def test_start_up_takes_the_first_open_cover_off(self):
        calls = []
        class Window:
            def getProperty(self, key):return 'cover'
        xbmc = type('X', (), {'executebuiltin': staticmethod(calls.append), 'log': staticmethod(lambda *a:None),
                              'getCondVisibility': staticmethod(lambda _:False), 'LOGWARNING': 2, 'LOGINFO': 1})
        xbmcgui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        service.finish_startup(xbmc, xbmcgui, self.install, self.install / 'portable_data/userdata')
        self.assertIn('Skin.Reset(Portrait.FirstCover)', calls)
        self.assertIn('ClearProperty(Portrait.Tab,home)', calls)
        self.assertFalse([c for c in calls if service.FILL in c])          # no cover: Home's rows have their source already
        calls.clear()
        xbmc.getCondVisibility = staticmethod(lambda c: c == 'Skin.HasSetting(Portrait.FirstCover)')
        service.finish_startup(xbmc, xbmcgui, self.install, self.install / 'portable_data/userdata')
        mark = calls.index('SetProperty(%s,1,home)' % service.FILL)
        self.assertLess(mark, calls.index('Skin.Reset(Portrait.FirstCover)'))      # the rows have to stand before their source comes
        self.assertTrue([c for c in calls if c.startswith('AlarmClock(') and 'ClearProperty(%s,home)' % service.FILL in c])      # and may not hold empty room for good

    def test_parent_rows_are_hidden_until_kodi_has_saved_it_then_never_again(self):
        """Build #197: the first run set ".." off and crashed before Kodi saved its settings; the old once-only marker meant it was never set again."""
        sent = []
        xbmc = type('X', (), {'executeJSONRPC': staticmethod(sent.append), 'log': staticmethod(lambda *a:None), 'LOGWARNING': 2})
        profile = self.base / 'profile'
        profile.mkdir(parents=True, exist_ok=True)
        saved = lambda value: (profile / 'guisettings.xml').write_text('<settings version="2"><setting id="filelists.showparentdiritems" default="%s">%s</setting></settings>'
                                                                      % ('true' if value == 'true' else 'false', value), encoding='utf-8')
        self.assertTrue(service.hide_parent_rows(xbmc, profile))
        saved('true')                                                       # Kodi crashed: the change was never written
        self.assertTrue(service.hide_parent_rows(xbmc, profile))            # so the next start sets it again
        saved('false')                                                      # a clean exit saved it
        self.assertFalse(service.hide_parent_rows(xbmc, profile))
        saved('true')                                                       # the owner turned ".." back on in Settings
        self.assertFalse(service.hide_parent_rows(xbmc, profile))           # and it is not forced again
        self.assertEqual(len(sent), 2)
        self.assertEqual(json.loads(sent[0])['params'], {'setting': 'filelists.showparentdiritems', 'value': False})

    def test_an_old_parent_rows_marker_is_rechecked_against_the_saved_setting(self):
        sent = []
        xbmc = type('X', (), {'executeJSONRPC': staticmethod(sent.append), 'log': staticmethod(lambda *a:None), 'LOGWARNING': 2})
        profile = self.base / 'profile2'
        marker = profile / 'addon_data' / service.ID / 'parent_rows.json'
        marker.parent.mkdir(parents=True)
        marker.write_text('{"schema": 1}', encoding='utf-8')                 # #197's first run wrote this, then crashed
        (profile / 'guisettings.xml').write_text('<settings><setting id="filelists.showparentdiritems" default="true">true</setting></settings>', encoding='utf-8')
        self.assertTrue(service.hide_parent_rows(xbmc, profile))
        self.assertEqual(len(sent), 1)

    def test_start_up_only_looks_that_files_are_there_and_the_bytes_are_read_later(self):
        """The first launch read every file in front of Home (25 s on the PC, 71 s before); the owner wants rows and hero at once."""
        win.stage(self.install, self.source)
        profile = self.install / 'portable_data/userdata'
        reads = []
        real = Path.read_bytes
        Path.read_bytes = lambda self_: reads.append(self_) or real(self_)
        try:
            state = service.initialize(self.install, profile, lambda _:True, hash_files=False)
            self.assertEqual(reads, [])
            self.assertEqual(state['initialization'], 'completed')
            service.initialize(self.install, profile, lambda _:True)
            self.assertTrue(reads)
        finally:
            Path.read_bytes = real

    def test_the_keymap_is_also_in_the_program_folder_so_an_upgrade_replaces_it(self):
        """portable_data is never overwritten; the PC kept a 110-byte keymap with no mouse wheel (PC test round 2)."""
        win.stage(self.install, self.source)
        want = (win.ROOT / 'migration/windows/keymaps/desktop.xml').read_bytes()
        self.assertEqual((self.install / 'system/keymaps/zz-windows-desktop.xml').read_bytes(), want)

    def test_kodi_own_splash_is_off(self):
        win.stage(self.install, self.source)
        root = ET.parse(self.install / 'system/advancedsettings.xml').getroot()
        self.assertEqual(root.findtext('splash'), 'false')

    def test_http2_is_off_and_what_kodi_ships_in_the_file_stays(self):
        """Kodi hung for 13 minutes in its old curl over HTTP/2 (2026-12-29). The program's own file says it once, also when the section is there already."""
        path = self.install / 'system/advancedsettings.xml';path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('<advancedsettings version="1.0"><network><curlclienttimeout>9</curlclienttimeout><disablehttp2>false</disablehttp2></network></advancedsettings>')
        win.stage(self.install, self.source)
        root = ET.parse(path).getroot()
        self.assertEqual([n.text for n in root.findall('network/disablehttp2')], ['true'])
        self.assertEqual(root.findtext('network/curlclienttimeout'), '9')
        self.assertEqual(root.findtext('splash'), 'false')

    def test_http2_is_off_when_kodi_ships_no_such_section(self):
        win.stage(self.install, self.source)
        self.assertEqual(ET.parse(self.install / 'system/advancedsettings.xml').getroot().findtext('network/disablehttp2'), 'true')

    def test_fresh_restart_and_upgrade_preserve_accounts(self):
        manifest = win.stage(self.install, self.source)
        profile = self.install / 'portable_data/userdata'
        token = profile / 'account-fixture';token.write_text('synthetic owner data')
        state = service.initialize(self.install, profile, lambda _:True)
        self.assertEqual(state['initialization'], 'completed')
        self.assertEqual(state['onboarding'], 'pending')
        receipt = profile / 'addon_data' / win.ID / 'startup.json'
        state['onboarding'] = 'completed';service.atomic(receipt, state)
        state = service.initialize(self.install, profile, lambda _:True)
        self.assertEqual(state['installation'], 'upgrade')
        self.assertEqual(state['onboarding'], 'completed')
        self.assertEqual(token.read_text(), 'synthetic owner data')
        self.assertIn('-p', (self.install / 'Start Reimagined.cmd').read_text())
        self.assertIn(win.ID, manifest['addons'])
        with self.assertRaises(ValueError):win.stage(self.install, self.source)

    def test_failure_and_interruption_retry(self):
        win.stage(self.install, self.source);profile=self.install / 'portable_data/userdata'
        with self.assertRaises(RuntimeError):service.initialize(self.install, profile, lambda _:False)
        receipt=profile / 'addon_data' / win.ID / 'startup.json'
        self.assertEqual(json.loads(receipt.read_text())['initialization'], 'failed')
        service.atomic(receipt, {'initialization':'in_progress','onboarding':'deferred'})
        state=service.initialize(self.install, profile, lambda _:True)
        self.assertEqual(state['initialization'], 'completed');self.assertEqual(state['onboarding'], 'deferred')
        (self.install / 'addons' / win.SKIN / '1080i/Home.xml').write_text('rewritten while the app ran')   # a data file: noted, start-up goes on (ISSUE-WIN-17)
        state = service.initialize(self.install, profile, lambda _:True)
        self.assertEqual((state['initialization'], state['data_files_changed']), ('completed', 1))
        (self.install / 'addons' / win.SKIN / 'tool.py').write_text('x = 1')
        manifest = json.loads((self.install / 'windows-manifest.json').read_text())
        manifest['files']['addons/%s/tool.py' % win.SKIN] = '0' * 64
        (self.install / 'windows-manifest.json').write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):service.initialize(self.install, profile, lambda _:True)   # program code must match

    def test_unchanged_files_are_not_read_again_on_the_next_launch(self):
        win.stage(self.install, self.source);profile=self.install / 'portable_data/userdata'
        service.initialize(self.install, profile, lambda _:True)
        reads = []
        real = service.hashlib.sha256
        with patch.object(service.hashlib, 'sha256', side_effect=lambda data=b'':reads.append(len(data)) or real(data)):
            state = service.initialize(self.install, profile, lambda _:True)
        self.assertEqual((state['initialization'], reads), ('completed', []))      # ISSUE-WIN-21: 2.5 minutes of hashing on the owner's PC
        manifest = json.loads((self.install / 'windows-manifest.json').read_text())
        code = next(name for name in manifest['files'] if name.endswith(service.CODE))
        (self.install / code).write_bytes(b'replaced after the last launch')       # a changed program file is read again, and rejected when it does not match
        with self.assertRaises(ValueError):service.initialize(self.install, profile, lambda _:True)

    def test_a_receipt_that_holds_no_object_is_read_as_an_empty_one(self):
        # startup.json with null or a list in it is valid JSON: every start then ended in "Setup could not finish".
        win.stage(self.install, self.source);profile=self.install / 'portable_data/userdata'
        receipt = profile / 'addon_data' / win.ID / 'startup.json'
        receipt.parent.mkdir(parents=True, exist_ok=True)
        for text in ('null', '[]', '["completed"]', '3'):
            receipt.write_text(text)
            self.assertTrue(service.needs_full_check(profile), text)
            self.assertEqual(service.initialize(self.install, profile, lambda _:True)['initialization'], 'completed', text)
            self.assertFalse(service.needs_full_check(profile), text)

    def test_a_launch_that_checks_the_whole_package_shows_the_getting_ready_screen(self):
        win.stage(self.install, self.source);profile=self.install / 'portable_data/userdata'
        self.assertTrue(service.needs_full_check(profile))                 # nothing recorded yet: a fresh install
        service.initialize(self.install, profile, lambda _:True)
        self.assertFalse(service.needs_full_check(profile))                # the next launches are quick and show nothing
        receipt = profile / 'addon_data' / win.ID / 'startup.json'
        service.atomic(receipt, {'initialization': 'failed'})
        self.assertTrue(service.needs_full_check(profile))

    def test_the_cover_setting_comes_off_before_the_wait_for_rows(self):
        order = []
        class Loader:
            @staticmethod
            def stage(*a):pass
            @staticmethod
            def load_rows(*a):order.append('wait for rows')
            @staticmethod
            def finish(*a):pass
            @staticmethod
            def observe_rows(*a):pass
        class Window:
            def getProperty(self, key):return ''
        xbmc = type('X', (), {'executebuiltin': staticmethod(lambda text:order.append(text)), 'log': staticmethod(lambda *a:None),
                              'getCondVisibility': staticmethod(lambda _:False), 'LOGWARNING': 2, 'LOGINFO': 1, 'executeJSONRPC': staticmethod(lambda _:'')})
        xbmcgui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        with patch.dict('sys.modules', {'startup_loader': Loader}), patch.object(service, 'welcome', lambda *a:None), \
             patch.object(service, 'add_players', lambda *a:None):
            service.settle(xbmc, xbmcgui, self.install, self.base / 'profile', None, object())
        self.assertLess(order.index('Skin.Reset(Portrait.FirstCover)'), order.index('wait for rows'))   # the rows' sources are empty while it is set

    def test_the_home_watch_starts_before_the_modal_first_run_page(self):
        order = []
        class Loader:
            @staticmethod
            def probe_rows(*a):order.append('probe')
            @staticmethod
            def watch_home(*a):order.append('watch')
        xbmc = type('X', (), {'log': staticmethod(lambda *a:None), 'LOGWARNING': 2, 'LOGINFO': 1})
        with patch.dict('sys.modules', {'startup_loader': Loader}):
            service.start_home_watch(xbmc, None).join(5)
        self.assertEqual(order, ['probe', 'watch'])
        started = []
        class Window:
            def getProperty(self, key):return ''
        class Quiet(Loader):
            stage = finish = load_rows = observe_rows = staticmethod(lambda *a:None)
        xbmc2 = type('X', (), {'executebuiltin': staticmethod(lambda *a:None), 'log': staticmethod(lambda *a:None), 'getCondVisibility': staticmethod(lambda _:False),
                               'LOGWARNING': 2, 'LOGINFO': 1, 'executeJSONRPC': staticmethod(lambda _:'')})
        xbmcgui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        with patch.dict('sys.modules', {'startup_loader': Quiet}), patch.object(service, 'add_players', lambda *a:None), \
             patch.object(service, 'start_home_watch', lambda *a:started.append('watch')), \
             patch.object(service, 'welcome', lambda *a:started.append('welcome')):
            service.settle(xbmc2, xbmcgui, self.install, self.base / 'profile', None, None)
        self.assertEqual(started, ['watch', 'welcome'])   # the page blocks (doModal), so the watch must already be running

    def test_the_tmdb_helper_folders_kodi_lists_are_created(self):
        profile = self.base / 'helper_profile'
        service.make_helper_folders(profile);service.make_helper_folders(profile)   # twice: never an error
        for name in ('log_tagger', 'log_library', 'timer_report', 'players', 'reconfigured_players'):
            self.assertTrue((profile / 'addon_data/plugin.video.themoviedb.helper' / name).is_dir(), name)

    def _skin_includes_rig(self, skin_dir='skin.arctic.fuse.3'):
        root = self.base / 'inc_root'
        (root / 'addons/skin.arctic.fuse.3').mkdir(parents=True, exist_ok=True)
        (root / 'addons/skin.arctic.fuse.3/addon.xml').write_text('<addon id="skin.arctic.fuse.3" version="3.4.8"/>')
        (root / 'addons' / service.ID).mkdir(parents=True, exist_ok=True)
        (root / 'addons' / service.ID / 'addon.xml').write_text('<addon id="%s" version="1.0.0"/>' % service.ID)
        calls = []
        class Startup:
            @staticmethod
            def generate(skin, current, invoke, wait, skinuser, stage, timeout, stamp):
                calls.append((str(skin).endswith('skin.arctic.fuse.3'), skinuser, timeout, stamp))
        class Monitor:
            def waitForAbort(self, seconds):return False
        built = []
        xbmc = type('X', (), {'getSkinDir': staticmethod(lambda:skin_dir), 'getInfoLabel': staticmethod(lambda label:'user1' if 'SkinUser' in label else '20261211'),
                              'executebuiltin': staticmethod(lambda command, wait=False:built.append(command)), 'log': staticmethod(lambda *a:None), 'LOGWARNING': 2,
                              'getCondVisibility': staticmethod(lambda condition:True)})
        return root, calls, built, xbmc, Monitor(), Startup

    def test_the_skin_includes_are_built_once_behind_the_screen_and_the_skin_reloaded_once(self):
        root, calls, built, xbmc, monitor, Startup = self._skin_includes_rig()
        logged = []
        with patch.dict('sys.modules', {'startup': Startup}):
            self.assertTrue(service.build_skin_includes(xbmc, root, self.base / 'inc_profile', monitor, logged.append))
            self.assertEqual(calls, [(True, 'user1', 60, '20261211')])
            self.assertEqual(built.count('ReloadSkin()'), 1)
            self.assertTrue(logged and 'skin includes' in logged[0])
            self.assertFalse(service.build_skin_includes(xbmc, root, self.base / 'inc_profile', monitor, logged.append))   # same skin and package: nothing again
            self.assertEqual(len(calls), 1)
            (root / 'addons/skin.arctic.fuse.3/addon.xml').write_text('<addon id="skin.arctic.fuse.3" version="3.5.0"/>')
            self.assertTrue(service.build_skin_includes(xbmc, root, self.base / 'inc_profile', monitor, logged.append))   # a new skin version builds them again
            self.assertEqual(len(calls), 2)
            (root / 'addons/skin.arctic.fuse.3' / service.INCLUDES_MARK).unlink()      # a fresh skin folder over a kept profile
            self.assertTrue(service.build_skin_includes(xbmc, root, self.base / 'inc_profile', monitor, logged.append))
            self.assertEqual(len(calls), 3)

    def test_ready_made_includes_skip_the_build_for_a_new_profile_but_not_for_an_old_one(self):
        """The package ships the generated files with a mark and, in a NEW profile, a stamp that both say 'baked'. A profile that already had its own stamp (an update from 1.4, or the
        same version put on again) has no such stamp: the skin folder was replaced with the ready-made files, but the person's own rows are not in them, so it builds once."""
        import json
        root, calls, built, xbmc, monitor, Startup = self._skin_includes_rig()
        versions = {'skin': '3.4.8', 'package': '1.0.0', 'nodes': service.NODES_REVISION}
        mark = root / 'addons/skin.arctic.fuse.3' / service.INCLUDES_MARK
        mark.write_text(json.dumps(dict(versions, baked=True)))
        fresh = self.base / 'baked_fresh'
        (fresh / 'addon_data' / service.ID).mkdir(parents=True)
        (fresh / 'addon_data' / service.ID / service.INCLUDES_STAMP).write_text(json.dumps(dict(versions, baked=True)))
        old = self.base / 'baked_old'
        (old / 'addon_data' / service.ID).mkdir(parents=True)
        (old / 'addon_data' / service.ID / service.INCLUDES_STAMP).write_text(json.dumps(versions))      # the 1.4 profile's own stamp, same versions
        with patch.dict('sys.modules', {'startup': Startup}):
            self.assertFalse(service.build_skin_includes(xbmc, root, fresh, monitor, lambda text:None))
            self.assertEqual(calls, [])
            self.assertNotIn('ReloadSkin()', built)
            mark.write_text(json.dumps(dict(versions, baked=True)))      # the old profile's own update: a freshly placed skin folder (the new person's start above took `baked` off)
            self.assertTrue(service.build_skin_includes(xbmc, root, old, monitor, lambda text:None))
            self.assertEqual(len(calls), 1)
            self.assertFalse(service.build_skin_includes(xbmc, root, old, monitor, lambda text:None))      # once: its own stamp and mark are written now, not baked ones
            self.assertEqual(len(calls), 1)
            self.assertNotIn('baked', json.loads(mark.read_text()))

    def test_the_same_package_put_on_again_does_not_bring_the_ready_made_rows_over_a_persons_own(self):
        import types
        from unittest import mock
        root, profile = self.base / 'again', self.base / 'again_profile'
        skin, own = root / 'addons' / service.SKIN, root / 'addons' / service.ID
        for folder, version in ((skin, '1:3.4.8'), (own, '1.5.0')):
            folder.mkdir(parents=True)
            (folder / 'addon.xml').write_text('<addon version="%s"/>' % version)
        ready = json.dumps(dict({'skin': '1:3.4.8', 'package': '1.5.0', 'nodes': service.NODES_REVISION}, baked=True))
        mark, stamp = skin / service.INCLUDES_MARK, profile / 'addon_data' / service.ID / service.INCLUDES_STAMP
        stamp.parent.mkdir(parents=True)
        mark.write_text(ready), stamp.write_text(ready)
        xbmc = types.SimpleNamespace(getSkinDir=lambda: service.SKIN, executebuiltin=lambda *a: None, getInfoLabel=lambda n: '', getCondVisibility=lambda n: True, log=lambda *a: None, LOGWARNING=2)
        built, monitor = [], types.SimpleNamespace(waitForAbort=lambda s: False)
        with mock.patch.dict(sys.modules, startup=types.SimpleNamespace(generate=lambda *a: built.append(1))):
            start = lambda: service.build_skin_includes(xbmc, root, profile, monitor, lambda text: None)
            self.assertFalse(start())       # a new person: the ready-made start is used
            self.assertEqual([json.loads(p.read_text()).get('baked') for p in (mark, stamp)], [None, None])
            self.assertFalse(start())       # and the next start too; from here on a row may be the person's own
            mark.write_text(ready)          # the same package is put on again: its skin folder comes with the ready-made files
            self.assertTrue(start())
            self.assertFalse(start())
        self.assertEqual(built, [1])        # built once, from the person's own rows

    def test_a_failed_include_build_never_stops_set_up_and_is_tried_again_next_start(self):
        root, calls, built, xbmc, monitor, Startup = self._skin_includes_rig()
        class Failing(Startup):
            @staticmethod
            def generate(*args):raise RuntimeError('Generated include verification timed out')
        with patch.dict('sys.modules', {'startup': Failing}):
            self.assertFalse(service.build_skin_includes(xbmc, root, self.base / 'inc_profile2', monitor, lambda text:None))
        self.assertNotIn('ReloadSkin()', built)
        self.assertFalse((self.base / 'inc_profile2/addon_data' / service.ID / 'skin_includes.json').exists())   # no stamp: the next start tries again
        other_skin = self._skin_includes_rig('skin.estuary')[3]
        self.assertFalse(service.build_skin_includes(other_skin, root, self.base / 'inc_profile3', monitor, lambda text:None))   # another skin: not ours to build

    def test_the_long_press_menu_loses_tmdb_helpers_extra_entries_once(self):
        stored = {}
        class Addon:
            def __init__(self, ident):self.ident = ident
            def getSetting(self, key):return stored.get(key, 'true')
            def setSetting(self, key, value):stored[key] = value
        kept, home = [], {}
        class Boot:
            TRAKT_LATER = 'later'
            @staticmethod
            def tmdbhelper_trakt(marker, get, put):
                kept.append(Path(marker).name)
                return []
            @staticmethod
            def tmdbhelper_context(marker, get, put):
                marker = Path(marker)
                if marker.exists():return []
                off = [k for k in ('contextmenu_related_lists', 'contextmenu_sync_trakt') if get(k) != 'false']
                for k in off:put(k, 'false')
                marker.parent.mkdir(parents=True, exist_ok=True);marker.write_text('1')
                return off
        xbmcaddon = type('M', (), {'Addon': Addon})
        xbmc = type('X', (), {'getCondVisibility': staticmethod(lambda cond:True), 'log': staticmethod(lambda *a:None), 'LOGWARNING': 2})
        logged = []
        root, profile = self.base / 'menu_root', self.base / 'menu_profile'
        xbmcgui = type('G', (), {'Window': staticmethod(lambda n: type('W', (), {'setProperty': staticmethod(home.__setitem__)}))})
        with patch.dict('sys.modules', {'xbmcaddon': xbmcaddon, 'bootstrap': Boot, 'xbmcgui': xbmcgui}):
            self.assertEqual(service.trim_helper_menu(xbmc, root, profile, logged.append), ['contextmenu_related_lists', 'contextmenu_sync_trakt'])
            self.assertEqual(stored, {'contextmenu_related_lists': 'false', 'contextmenu_sync_trakt': 'false'})
            self.assertTrue(logged and 'removed' in logged[0])
            stored['contextmenu_sync_trakt'] = 'true'                  # the owner turned one back on
            self.assertEqual(service.trim_helper_menu(xbmc, root, profile, logged.append), [])   # once per profile: it stays on
            self.assertEqual(stored['contextmenu_sync_trakt'], 'true')
            self.assertEqual((kept, home), (['tmdb-trakt-r1'] * 2, {'later': 'True'}))      # Trakt's place is looked at every start, and no row asks over Home
        noaddon = type('X', (), {'getCondVisibility': staticmethod(lambda cond:False), 'log': staticmethod(lambda *a:None), 'LOGWARNING': 2})
        self.assertEqual(service.trim_helper_menu(noaddon, root, profile, logged.append), [])      # no TMDb Helper: nothing to do, no error

    def test_the_package_check_reads_each_folder_once_not_each_file(self):
        """PC log 2026-12-11: the stamp check of 13,533 files took 22 s on every launch (three calls per file). One directory listing per folder gives size, time
        and link state; names are compared without regard to case, as Windows does."""
        import os
        win.stage(self.install, self.source);profile = self.install / 'portable_data/userdata'
        manifest = json.loads((self.install / 'windows-manifest.json').read_text())
        names = {Path(n).name for n in manifest['files']}
        stats = []
        real = os.stat
        def counting(path, *a, **k):
            stats.append(Path(str(path)).name);return real(path, *a, **k)
        with patch.object(service.os, 'stat', counting):
            state = service.initialize(self.install, profile, lambda _:True)
        self.assertEqual(state['initialization'], 'completed')
        self.assertEqual(len(state['verified']), len(manifest['files']))
        self.assertFalse(names & set(stats), 'a per-file stat call was made for a package file')

    def test_the_row_definitions_are_copied_into_the_profile_once_and_never_over_an_edit(self):
        root, profile = self.base / 'nodes_root', self.base / 'nodes_profile'
        seed = root / 'addons/service.kodi.ios.bootstrap/seed' / service.NODES
        seed.mkdir(parents=True)
        (seed / 'skinvariables-shortcut-homewidgets.json').write_text('[{"label":"seed"}]')
        (seed / 'skinvariables-shortcut-1101widgets.json').write_text('[]')
        (seed / 'notes.txt').write_text('not a node file')
        edited = profile / service.NODES / 'skinvariables-shortcut-homewidgets.json'
        edited.parent.mkdir(parents=True)
        edited.write_text('[{"label":"mine"}]')
        logged = []
        self.assertEqual(service.seed_nodes(root, profile, logged.append), ['skinvariables-shortcut-1101widgets.json'])
        self.assertEqual(edited.read_text(), '[{"label":"mine"}]')                       # the owner's own list stays
        self.assertTrue((profile / service.NODES / 'skinvariables-shortcut-1101widgets.json').is_file())
        self.assertFalse((profile / service.NODES / 'notes.txt').exists())
        self.assertEqual(service.seed_nodes(root, profile, logged.append), [])           # second run: nothing
        self.assertEqual(service.seed_nodes(self.base / 'nowhere', profile, logged.append), [])    # no seed in the package: nothing, no error

    def test_an_update_takes_the_two_rows_from_an_untouched_list_and_leaves_a_changed_one(self):
        """Live Sports and Elementum-SSD left Home (2026-12-31): the profile keeps its own copy of the list, so the update has to look through it. Local library gets its new address in both."""
        import shared_files
        name = 'skinvariables-shortcut-homewidgets.json'
        shipped = json.loads((win.ROOT / 'migration/ios/userdata' / service.NODES / name).read_text(encoding='utf-8'))
        at = [row['label'] for row in shipped].index('Local library')
        gone = lambda label, n, target: {'label': label, 'path': 'videodb://movies/titles/', 'icon': 'special://profile/media/local_media_root_0%d/' % n, 'target': target}
        old = shipped[:at] + [gone('Live Sports', 6, ''), gone('Local library', 7, 'videos'), gone('Elementum-SSD', 8, 'videos')] + shipped[at + 1:]
        for case, before, after in (('untouched', old, shipped), ('changed', old[1:], [shipped[at] if row['label'] == 'Local library' else row for row in old[1:]])):
            root, profile, logged = self.base / case / 'package', self.base / case / 'profile', []
            for folder, rows in ((root / 'addons/service.kodi.ios.bootstrap/seed', shipped), (profile, before)):
                (folder / service.NODES).mkdir(parents=True)
                (folder / service.NODES / name).write_text(json.dumps(rows), encoding='utf-8')
            __import__('shutil').copytree(shared_files.LIB, root / 'addons/service.kodi.ios.bootstrap/resources/lib', ignore=__import__('shutil').ignore_patterns('__pycache__'))
            self.assertEqual(service.seed_nodes(root, profile, logged.append), [])
            self.assertEqual(json.loads((profile / service.NODES / name).read_text(encoding='utf-8')), after, case)
            self.assertEqual(len(logged), 1, logged)

    def test_the_listing_cache_runs_the_phones_job_with_the_windows_profile(self):
        import sys
        root, profile = self.base / 'lc_root', self.base / 'lc_profile'
        lib = root / 'addons/plugin.video.kodi.ios.watch/resources/lib'
        lib.mkdir(parents=True)
        (lib / 'ios_cache.py').write_text(
            'PROPERTIES=["title"]\n'
            'class Store:\n def __init__(self,folder):self.folder=folder\n def keys(self):return []\n def load(self,key,now=None):return {"items":[key]}\n'
            'class Flags:\n def __init__(self,*a):self.a=a\n'
            'def targets(spots,rows):return list(spots.items())+[(r,r) for r in rows]\n'
            'def seed(current,store,flags,seeds):return ["seeded"]\n'
            'def load_seeds(path):return {"path":path}\n')
        seen = {}
        class Portrait:
            @staticmethod
            def listing_cache(**kw):seen.update(kw)
            @staticmethod
            def cache_lists(p, spotlight, page):return ({'home': 'S'}, ['row1'])
            @staticmethod
            def spotlight_path(s):return 'sp:' + str(s)
            @staticmethod
            def page_of(tab):return 'pg:' + str(tab)
            @staticmethod
            def bounded(fetch):return fetch
        props = {}
        class Window:
            def setProperty(self, key, value):props[key] = value
        xbmc = type('X', (), {'getCondVisibility': staticmethod(lambda c:False), 'getInfoLabel': staticmethod(lambda l:''), 'executebuiltin': staticmethod(lambda c:None),
                              'executeJSONRPC': staticmethod(lambda r:'{}'), 'getSkinDir': staticmethod(lambda:'skin.arctic.fuse.3'),
                              'ISO_639_1': 0, 'getLanguage': staticmethod(lambda _:'en')})
        gui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        class Monitor:
            def waitForAbort(self, seconds):return False
        spec = importlib.util.spec_from_file_location('win_loader_lc', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
        loader = importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)
        with patch.dict('sys.modules', {'portrait': Portrait}):
            loader.run_listing_cache(xbmc, gui, Monitor(), root, profile, lambda text:None)
        self.assertEqual(seen['store'].folder, str(profile / 'addon_data/plugin.video.kodi.ios.watch/listings'))
        self.assertEqual(seen['lists'](), [('home', 'S'), ('row1', 'row1')])              # the hubs' hero and rows, as the phone lists them
        self.assertEqual(seen['seed']([]), ['seeded'])                                    # the lists shipped in the app fill a first open
        self.assertTrue(seen['quick']())                                                  # an empty store is a first open: copies are made at once
        seen['first']()
        self.assertEqual(props['KodiIOS.RowsReady'], '1')
        self.assertFalse(seen['quick']())                                                 # after the first rows exist the normal pace returns
        self.assertFalse(seen['busy']())                                                  # Fuse is the skin and nothing is playing
        warmed = []
        class Warm:
            @staticmethod
            def collect(heroes, entries):return ('targets', heroes)
            @staticmethod
            def run(targets, prof, run_plugin, wait, busy, log=None):warmed.append((targets, prof))
        with patch.dict('sys.modules', {'details_warm': Warm}):
            seen['after']([('hero.home', 'u'), ('r1', 'u2')])                              # the hero titles' details are warmed after each refresh
        self.assertEqual(warmed[0][0][0], 'targets')

    def test_abrupt_exit_during_integrity_check_keeps_completed_onboarding(self):
        win.stage(self.install,self.source);profile=self.install/'portable_data/userdata'
        receipt=profile/'addon_data'/win.ID/'startup.json'
        service.atomic(receipt,{'initialization':'completed','onboarding':'completed'})
        with patch.object(service.hashlib,'sha256',side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
            service.initialize(self.install,profile,lambda _:True)
        self.assertEqual(json.loads(receipt.read_text())['onboarding'],'completed')
        self.assertEqual(service.initialize(self.install,profile,lambda _:True)['onboarding'],'completed')

    def test_missing_dependency_rolls_back_staging(self):
        (self.source / win.SKIN / 'addon.xml').write_text('<addon id="%s"><requires><import addon="missing"/></requires></addon>' % win.SKIN)
        with self.assertRaises(ValueError):win.stage(self.install, self.source)
        self.assertFalse((self.install / 'portable_data').exists())
        self.assertEqual((self.install / 'system/addon-manifest.xml').read_text(), '<addons/>')
        self.assertFalse((self.install / 'addons' / win.SKIN).exists())

    def test_foreign_native_library_rejected(self):
        (self.source / win.SKIN / 'foreign.dylib').touch()
        with self.assertRaises(ValueError):win.stage(self.install, self.source)
        self.assertFalse((self.install / 'windows-manifest.json').exists())




class Loader(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('win_loader', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
        self.loader = importlib.util.module_from_spec(spec);spec.loader.exec_module(self.loader)

    def test_the_home_watch_does_not_reload_when_a_later_row_has_items(self):
        counts = {'Container(4000).NumItems': '21', 'Container(5004).NumItems': '21'}   # the owner's PC: rows 5001-5003 empty, 5004 has items
        calls = []
        class Monitor:
            def abortRequested(self):return False
            def waitForAbort(self, seconds):return False
        xbmc = type('X', (), {'getInfoLabel': staticmethod(lambda label:counts.get(label, '0')), 'getCondVisibility': staticmethod(lambda cond:'HasModalDialog' not in cond),   # Home is active, no dialog
                              'executebuiltin': staticmethod(lambda text:calls.append(text))})
        logged = []
        self.loader.watch_home(xbmc, Monitor(), logged.append, wait=1)
        self.assertNotIn('ReloadSkin()', calls)
        counts.pop('Container(5004).NumItems')                      # nothing in any row: the one reload still happens
        self.loader.watch_home(xbmc, Monitor(), logged.append, wait=1)
        self.assertIn('ReloadSkin()', calls)

    def test_the_search_box_text_is_sent_after_a_pause_and_an_empty_box_clears_it(self):
        sent = []
        watch = self.loader.SearchWatch(sent.append, delay=0.45)
        for now, text in ((0.0, ''), (0.3, 'a'), (0.6, 'av'), (0.9, 'ava')):
            self.assertFalse(watch.tick(now, text))                 # still typing: nothing is searched
        self.assertFalse(watch.tick(1.2, 'ava'))                     # 0.3 s of quiet is not enough
        self.assertTrue(watch.tick(1.4, 'ava'))                      # 0.5 s of quiet: search once
        self.assertFalse(watch.tick(2.5, 'ava'))                     # the same text is not searched again
        self.assertFalse(watch.tick(3.0, ' '))                       # the owner deleted it all ...
        self.assertTrue(watch.tick(3.5, ''))                         # ... and the categories come back
        self.assertEqual(sent, ['ava', ''])
        self.assertTrue(self.loader.SearchWatch(sent.append).tick(5, 'x') is False)      # a first reading only starts the clock

    def test_the_typed_text_is_the_last_line_of_the_edit_label(self):
        label = lambda value:type('X', (), {'getInfoLabel': staticmethod(lambda _:value)})
        self.assertEqual(self.loader.typed_text(label('ava')), 'ava')
        self.assertEqual(self.loader.typed_text(label('Search\nava ')), 'ava')
        self.assertEqual(self.loader.typed_text(label('Search\n')), '')
        self.assertEqual(self.loader.typed_text(label('')), '')

    def test_the_extra_search_tiles_get_a_picture_each_and_it_is_kept(self):
        """Western, Romance and Thriller were colour only (owner, 2026-12-11)."""
        spec = importlib.util.spec_from_file_location('sl_extra', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
        loader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(loader)
        props, saved, asked = {}, [], []
        def rpc(method, params):
            asked.append(params['directory'])
            return {'files': [{'art': {'fanart': 'art://%d' % len(asked)}}]}
        pick = lambda files, used=(): next((f['art']['fanart'] for f in files if f['art']['fanart'] not in used), '')
        photos = loader.extra_genre_photos(rpc, lambda k, v: props.__setitem__(k, v), lambda: '', saved.append, pick)
        self.assertEqual(sorted(props), ['Portrait.GenrePhoto.10749', 'Portrait.GenrePhoto.37', 'Portrait.GenrePhoto.53'])
        self.assertIn('tmdb_type=movie', asked[1])
        self.assertEqual(len(saved), 1)
        asked.clear()
        loader.extra_genre_photos(rpc, lambda k, v: None, lambda: saved[0], saved.append, pick)
        self.assertEqual(asked, [])                                          # a kept picture is not asked for again

    def test_the_search_watch_feeds_typing_into_the_page_and_loads_the_genre_photos_once(self):
        import sys
        import threading
        props, builtins, photo_calls, done = {}, [], [], threading.Event()
        class Window:
            def getProperty(self, key):return props.get(key, '')
            def setProperty(self, key, value):props[key] = value
        class Searchbar:
            @staticmethod
            def results_path(query, kind):return 'PATH:%s:%s' % (query, kind)
        class Portrait:
            GENRE_PHOTOS = 'photos.json'
            pick_photo = staticmethod(lambda files, used=(): '')
            @staticmethod
            def genre_photos(*args):
                photo_calls.append(len(args));done.set()
        beats = {'n': 0}
        main = threading.current_thread()
        class Monitor:
            def waitForAbort(self, seconds):
                if threading.current_thread() is not main:return False      # the photo thread's own waits are not beats of the watch loop
                beats['n'] += 1;return beats['n'] > 6
        xbmc = type('X', (), {'getCondVisibility': staticmethod(lambda cond:'Window.IsActive(1105)' in cond or False),
                              'getInfoLabel': staticmethod(lambda label:'ava'), 'executebuiltin': staticmethod(lambda c, wait=False:builtins.append(c)),
                              'executeJSONRPC': staticmethod(lambda _:'{}')})
        gui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        clock = iter([i * 0.3 for i in range(40)])
        logged = []
        def fast(*args, **kwargs):
            photo_calls.append(len(args));done.set()
        with patch.dict('sys.modules', {'searchbar': Searchbar, 'portrait': Portrait}), patch.object(self.loader, 'fast_genre_photos', fast), tempfile.TemporaryDirectory() as folder:
            self.loader.watch_search(xbmc, gui, Monitor(), folder, folder, logged.append, clock=lambda:next(clock))
            # The worker must reach the fake before its patch/profile disappear.
            self.assertTrue(done.wait(3))
        self.assertEqual(photo_calls, [8])                                   # the parallel version of the phone's function, once (the module and its seven arguments)
        self.assertIn('Skin.SetString(Windows.Search.Text,"ava")', builtins)
        self.assertEqual((props['Portrait.Search.Query'], props['Portrait.Search.Path']), ('ava', 'PATH:ava:'))
        self.assertEqual([line for line in logged if 'genre pictures' not in line and 'search: results path set' not in line], [])     # the two timing lines (PC #102) are the only output

    def test_the_search_page_starts_empty_after_a_visit_to_another_tab(self):
        """PC 2026-12-12: the box kept its old text on reopening. Back from a title page keeps it; Home / Library in between clears it."""
        builtins, props, texts, seen = [], {}, [], iter([0, 1, 2, 3, 4])
        class Window:
            def setProperty(self, k, v):props[k] = v
            def getControl(self, ident):return type('C', (), {'setText': staticmethod(lambda t:texts.append((ident, t)))})
        class Searchbar:
            results_path = staticmethod(lambda t, k:'p:' + t)
        class Portrait:
            GENRE_PHOTOS = 'g.json'
            genre_photos = staticmethod(lambda *a:None)
            pick_photo = None
        beats = {'n': 0}
        class Monitor:
            def waitForAbort(self, seconds):
                beats['n'] += 1;return beats['n'] > 5
        # beat 1: Search open, 2: Home shown, 3: Search again (cleared), 4: Search open, 5: a title page and back (kept)
        steps = iter(['search', 'home', 'search', 'other', 'search'])
        state = {'now': 'search'}
        def cond(c):
            if c == self.loader.SEARCH_PAGE:return state['now'] == 'search'
            if c == self.loader.TAB_PAGES:return state['now'] == 'home'
            return False
        class Xbmc:
            getCondVisibility = staticmethod(lambda c:(state.__setitem__('now', next(steps, 'search')) if c == self.loader.SEARCH_PAGE else None) or cond(c))
            getInfoLabel = staticmethod(lambda l:'')
            executebuiltin = staticmethod(lambda c, wait=False:builtins.append(c))
            executeJSONRPC = staticmethod(lambda _:'{}')
        gui = type('G', (), {'Window': staticmethod(lambda _:Window()), 'getCurrentWindowId': staticmethod(lambda:1105)})
        with patch.dict('sys.modules', {'searchbar': Searchbar, 'portrait': Portrait}), tempfile.TemporaryDirectory() as folder:
            self.loader.watch_search(Xbmc, gui, Monitor(), folder, folder, [].append, clock=lambda:0.0)
        self.assertEqual(texts, [(5101, '')])                                # cleared once: the visit to Home, not the title page
        self.assertIn('Skin.SetString(Windows.Search.Text,"")', builtins)

    def test_the_search_page_also_starts_empty_after_settings_or_a_sign_in_page(self):
        """PC 2026-12-12 round 2: Search, the AllDebrid sheet, Settings, Home: the box still held the old text."""
        builtins, texts = [], []
        class Window:
            def setProperty(self, k, v):pass
            def getProperty(self, k):return ''
            def getControl(self, ident):return type('C', (), {'setText': staticmethod(lambda t:texts.append(t))})
        class Searchbar:
            results_path = staticmethod(lambda t, k:'p:' + t)
        class Portrait:
            GENRE_PHOTOS = 'g.json'
            genre_photos = staticmethod(lambda *a:None)
            pick_photo = staticmethod(lambda files, used=():'')
        beats = {'n': 0}
        class Monitor:
            def waitForAbort(self, seconds):
                beats['n'] += 1;return beats['n'] > 7
        steps = iter(['search', 'settings', 'settings', 'settings', 'search', 'search', 'search', 'search'])
        state = {'now': 'search'}
        class Xbmc:
            @staticmethod
            def getCondVisibility(c):
                if c == self.loader.SEARCH_PAGE:
                    state['now'] = next(steps, 'search');return state['now'] == 'search'
                return False
            getInfoLabel = staticmethod(lambda l:'')
            executebuiltin = staticmethod(lambda c, wait=False:builtins.append(c))
            executeJSONRPC = staticmethod(lambda _:'{}')
        gui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        with patch.dict('sys.modules', {'searchbar': Searchbar, 'portrait': Portrait}), tempfile.TemporaryDirectory() as folder:
            self.loader.watch_search(Xbmc, gui, Monitor(), folder, folder, [].append, clock=lambda:0.0)
        self.assertIn('', texts)

    def test_a_search_box_that_will_not_clear_gets_backspaces_and_the_log_says_so(self):
        """PC 2026-12-12 round 2: setText did nothing there, the box kept "simpsons" and nothing was logged."""
        builtins, logged = [], []
        class Window:
            def setProperty(self, k, v):pass
            def getProperty(self, k):return ''
            def getControl(self, ident):raise RuntimeError('no such control')
        class Searchbar:
            results_path = staticmethod(lambda t, k:'p:' + t)
        class Portrait:
            GENRE_PHOTOS = 'g.json'
            genre_photos = staticmethod(lambda *a:None)
            pick_photo = staticmethod(lambda files, used=():'')
        beats, now = {'n': 0}, {'t': 0.0}
        class Monitor:
            def waitForAbort(self, seconds):
                beats['n'] += 1;now['t'] += 0.5;return beats['n'] > 20
        order = iter(['search', 'home'] + ['search'] * 40)
        state = {'now': 'search'}
        class Xbmc:
            @staticmethod
            def getCondVisibility(c):
                if c == self.loader.SEARCH_PAGE:
                    state['now'] = next(order, 'search')
                    return state['now'] == 'search'
                return c == self.loader.TAB_PAGES and state['now'] == 'home'
            getInfoLabel = staticmethod(lambda l:'simpsons')
            executebuiltin = staticmethod(lambda c, wait=False:builtins.append(c))
            executeJSONRPC = staticmethod(lambda _:'{}')
        gui = type('G', (), {'Window': staticmethod(lambda _:Window())})
        with patch.dict('sys.modules', {'searchbar': Searchbar, 'portrait': Portrait}), tempfile.TemporaryDirectory() as folder:
            self.loader.watch_search(Xbmc, gui, Monitor(), folder, folder, logged.append, clock=lambda:now['t'])
        self.assertIn('Action(Backspace)', builtins)
        self.assertIn('SetFocus(5101)', builtins)
        self.assertTrue(any('still shows the old text' in t and 'RuntimeError' in t for t in logged), logged)

    def test_the_search_path_is_empty_for_an_empty_box(self):
        results = lambda text, kind:'path:' + text + ':' + kind
        self.assertEqual(self.loader.search_results_path('', '', results), '')
        self.assertEqual(self.loader.search_results_path('ava', 'tv', results), 'path:ava:tv')

    def test_waits_until_rows_have_items_and_gives_up_after_the_limit(self):
        class Monitor:
            def __init__(self):self.t = 0
            def abortRequested(self):return False
            def waitForAbort(self, seconds):self.t += seconds;return False
        monitor = Monitor()
        counts = iter([0, 0, 3])
        self.assertTrue(self.loader.wait_until(lambda: next(counts) > 0, monitor, 10, clock=lambda: monitor.t))
        self.assertFalse(self.loader.wait_until(lambda: False, monitor, 5, clock=lambda: monitor.t))
        self.assertFalse(self.loader.wait_until(lambda: 1 / 0, monitor, 2, clock=lambda: monitor.t))   # a failing check is "not yet", never a crash

    def test_stages_are_in_order_and_use_real_work_words(self):
        pct = [v for v, _ in self.loader.STAGES.values()]
        self.assertEqual(pct, sorted(pct))
        self.assertIn('Loading your first rows', [w for _, w in self.loader.STAGES.values()])

    def test_not_a_first_open_shows_nothing(self):
        xbmc = type('X', (), {'getCondVisibility': staticmethod(lambda _:False)})
        self.assertIsNone(self.loader.start(xbmc, None, Path('.'), 'skin', lambda t:None))

    def test_rows_stage_gives_the_rows_time_behind_the_screen_then_counts_them_with_it_closed(self):
        seen, waits = [], []
        class Monitor:
            def abortRequested(self):return False
            def waitForAbort(self, seconds):waits.append(seconds);return False
        screen = type('S', (), {'set_stage': staticmethod(seen.append)})
        self.loader.load_rows(None, Monitor(), screen, lambda t:None, grace=4)
        self.assertEqual((seen, waits), (['win_rows', 'win_art'], [2.0, 2.0]))     # nothing is counted here: with a dialog up Container() reads as empty
        xbmc = type('X', (), {'getInfoLabel': staticmethod(lambda label:'4' if '4000' in label else '0')})
        self.loader.ART_LIMIT = 0
        logged = []
        result = self.loader.observe_rows(xbmc, Monitor(), logged.append)
        self.assertTrue(result['hero']);self.assertFalse(result['row'])
        self.assertIn('startup rows', logged[0])


class GenrePhotos(unittest.TestCase):
    """Search's genre tiles point at files on disk (instant), not at TMDb addresses (owner 2026-12-12: "search photos should be instant")."""
    def loader(self):
        spec = importlib.util.spec_from_file_location('sl_photos', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module

    def test_an_original_size_address_is_asked_for_at_780_wide(self):
        loader = self.loader()
        self.assertEqual(loader.small_photo_url('https://image.tmdb.org/t/p/original/a.jpg'), 'https://image.tmdb.org/t/p/w780/a.jpg')
        self.assertEqual(loader.small_photo_url('https://x/y.jpg'), 'https://x/y.jpg')

    def test_a_saved_picture_is_used_at_once_and_a_missing_one_is_saved_then_switched(self):
        import tempfile, time
        from pathlib import Path
        loader = self.loader()
        with tempfile.TemporaryDirectory() as folder:
            seen, saved = {}, []
            def fetch(url, path):
                saved.append(url);path.write_bytes(b'x' * 2000)
            put = loader.localize_photos(folder, lambda name, value: seen.__setitem__(name, value), fetch=fetch)
            url = 'https://image.tmdb.org/t/p/original/a.jpg'
            put('P.1', url)
            self.assertEqual(seen['P.1'], url)                       # shown from its address while it is saved
            for _ in range(50):
                if seen['P.1'] != url:break
                time.sleep(0.05)
            self.assertEqual(Path(seen['P.1']), loader.photo_file(folder, url))   # then the file on disk
            put('P.2', url)                                          # the same picture again: the file, nothing fetched
            self.assertEqual(Path(seen['P.2']), loader.photo_file(folder, url))
            self.assertEqual(len(saved), 1)
            put('P.3', '')                                           # no address: passed through
            self.assertEqual(seen['P.3'], '')

    def test_a_failed_download_keeps_the_address(self):
        import tempfile
        loader = self.loader()
        with tempfile.TemporaryDirectory() as folder:
            seen = {}
            def broken(url, path):
                raise OSError('offline')
            put = loader.localize_photos(folder, lambda name, value: seen.__setitem__(name, value), fetch=broken)
            put('P.1', 'https://image.tmdb.org/t/p/original/a.jpg')
            import time;time.sleep(0.3)
            self.assertEqual(seen['P.1'], 'https://image.tmdb.org/t/p/original/a.jpg')


class FastGenrePhotos(unittest.TestCase):
    def test_same_result_as_the_shared_function_but_looked_up_in_parallel(self):
        import json, sys, threading
        sys.path.insert(0, str(shared_files.LIB))
        import portrait
        spec = importlib.util.spec_from_file_location('sl_fast', win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/startup_loader.py')
        loader = importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)
        def make():
            lock = threading.Lock();calls = []
            def rpc(method, params):
                with lock:calls.append(params['directory'])
                n = len(calls) % 3
                return {'files': [{'art': {'fanart': 'https://image.tmdb.org/t/p/original/%s.jpg' % params['directory'][-6:]}} for _ in range(3)]}
            return rpc, calls
        rpc1, _ = make();rpc2, calls2 = make()
        out1, out2, store1, store2 = {}, {}, {}, {}
        shared = portrait.genre_photos(rpc1, lambda k, v: out1.__setitem__(k, v), lambda: store1.get('t', ''), lambda t: store1.__setitem__('t', t), lambda: 1000.0)
        fast = loader.fast_genre_photos(portrait, rpc2, lambda k, v: out2.__setitem__(k, v), lambda: store2.get('t', ''), lambda t: store2.__setitem__('t', t), lambda: 1000.0)
        self.assertEqual(len(calls2), len(portrait.CATEGORIES))
        self.assertEqual(set(out2), set(out1))                       # the same properties are set
        self.assertEqual(json.loads(store2['t'])['time'], 1000.0)    # the same file is kept
        fresh = loader.fast_genre_photos(portrait, rpc2, lambda k, v: out2.__setitem__(k, v), lambda: store2['t'], lambda t: None, lambda: 1000.0)
        self.assertEqual(len(calls2), len(portrait.CATEGORIES))      # a fresh saved set: nothing is looked up again


class MenuSlot(unittest.TestCase):
    def test_the_focused_items_place_across_the_row_is_left_for_the_menu(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import startup_loader
        props = {}
        class Home:
            def setProperty(self, key, value):props[key] = value
        class Gui:
            def Window(self, ident):return Home()
        class Xbmc:
            def getCondVisibility(self, text):return True
            def getInfoLabel(self, text):return {'System.CurrentControlId': '5002', 'Container(5002).Position': '3'}.get(text, '')
        class Monitor:
            beats = 0
            def waitForAbort(self, pause):
                self.beats += 1
                return self.beats > 2
        startup_loader.watch_menu_slot(Xbmc(), Gui(), Monitor(), pause=0)
        self.assertEqual(props, {'Portrait.MenuSlot': '3'})


class SkinSeed(unittest.TestCase):
    def test_the_hero_gets_tmdb_under_the_skins_spelling_once_and_only_over_a_library_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root, profile = Path(folder) / 'root', Path(folder) / 'profile'
            seed = root / 'addons/service.kodi.ios.bootstrap/seed/addon_data/skin.arctic.fuse.3'
            seed.mkdir(parents=True);(seed / 'settings.xml').write_text('<settings/>')
            skin = {'HomeSwitcher.home.Spotlight.Path': 'special://skin/extras/playlists/RandomMovies.xsp',
                    'HomeSwitcher.1101.Spotlight.Path': 'plugin://own/choice', 'HomeSwitcher.1102.Spotlight.Path': ''}
            calls = []
            class Kodi:
                def getInfoLabel(self, label):return skin.get(label[len('Skin.String('):-1], '')
                def executebuiltin(self, command, wait=False):
                    calls.append(command)
                    if command.startswith('Skin.SetString('):
                        key, value = command[len('Skin.SetString('):-1].split(',', 1);skin[key] = value
            fake = type('Nav', (), {'sync_skin_preferences': staticmethod(lambda *args: 7)})
            with patch.dict('sys.modules', {'navigation': fake}):
                self.assertTrue(service.seed_skin(Kodi(), root, profile, lambda text: None))
                self.assertFalse(service.seed_skin(Kodi(), root, profile, lambda text: None))   # once per profile
            self.assertTrue(skin['HomeSwitcher.home.Spotlight.Path'].startswith('plugin://plugin.video.themoviedb.helper/'))
            self.assertEqual(skin['HomeSwitcher.1101.Spotlight.Path'], 'plugin://own/choice')    # what the owner chose stays
            self.assertTrue(skin['HomeSwitcher.1102.Spotlight.Path'].startswith('plugin://plugin.video.themoviedb.helper/'))


class IndentShim(unittest.TestCase):
    """Kodi on Windows has Python 3.8, which has no ElementTree.indent; the Windows service supplies the same one."""
    def test_the_shim_writes_what_python_3_9_writes(self):
        import xml.etree.ElementTree as ET
        text = '<a><b><c/><d x="1">t</d></b><e/><f><g><h/></g></f></a>'
        for level in (0, 2):
            real, mine = ET.fromstring(text), ET.fromstring(text)
            if hasattr(ET, 'indent'):
                ET.indent(real, level=level)
            else:
                self.skipTest('no ET.indent to compare with')
            service._indent(mine, level=level)
            self.assertEqual(ET.tostring(mine), ET.tostring(real))


class StartedWell(unittest.TestCase):
    """The note a safe update waits for (windows_installer_safe.py)."""
    def note(self, home=(True,), closes_at=None, build=300, sheet=False):
        import types
        from unittest import mock
        sys.path.insert(0, str(win.ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        self.addCleanup(sys.path.remove, sys.path[0])
        import safe_update
        seen, waited = list(home), []
        xbmc = types.SimpleNamespace(getCondVisibility=lambda cond: seen.pop(0) if len(seen) > 1 else seen[0], log=lambda *a: None, LOGINFO=1, LOGWARNING=2)
        monitor = types.SimpleNamespace(waitForAbort=lambda seconds: waited.append(seconds) or len(waited) == closes_at)
        ready = types.SimpleNamespace(is_set=lambda: sheet)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(sys.modules, {'updater': types.SimpleNamespace(installed_build=lambda root: build)}):
            data = Path(tmp) / 'data'
            service.started_well(xbmc, monitor, Path(tmp), data, ready)
            name = data / safe_update.STARTED
            return (name.read_text(encoding='utf-8') if name.is_file() else None), waited

    def test_only_when_home_stands_and_kodi_still_runs_a_little_later(self):
        self.assertEqual(self.note(home=(False, False, True)), ('300', [0.5, 0.5, 10]))
        self.assertEqual(self.note(home=(False,), sheet=True), ('300', [10]))      # a first-run sheet is a good start too: somebody may type there for long
        self.assertEqual(self.note(home=(False,), closes_at=4), (None, [0.5] * 4))
        self.assertEqual(self.note(closes_at=1), (None, [10]))
        self.assertEqual(self.note(build=0)[0], None)      # an install without a number

    def test_it_is_the_first_profile_s_folder_and_comes_after_set_up(self):
        text = (win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertRegex(text, r"target=started_well, args=\(xbmc, monitor, root, Path\(xbmcvfs\.translatePath\('special://masterprofile/'\)\) / 'addon_data' / ID, ready\)")
        self.assertLess(text.index('initialize(root, profile, lambda addon'), text.index('target=started_well'))


class LiveStart(unittest.TestCase):
    def test_the_pc_sets_live_up_like_the_phone_does(self):
        import types
        asked, said = [], []
        xbmc = types.SimpleNamespace(executebuiltin=asked.append)
        monitor = types.SimpleNamespace(waitForAbort=lambda seconds: False)
        with tempfile.TemporaryDirectory() as tmp:
            service.start_live(xbmc, monitor, Path(tmp), Path(tmp), said.append)
        self.assertEqual(asked, ['RunScript(service.kodi.ios.bootstrap,tabs_sync)'])   # the Live tab and Portrait.HasLive
        self.assertTrue(said and all(line.startswith('Kodi Windows live:') for line in said), said)   # whatever happens in a bare folder is said, never raised

    def test_it_stops_at_once_when_kodi_closes(self):
        import types
        asked = []
        service.start_live(types.SimpleNamespace(executebuiltin=asked.append), types.SimpleNamespace(waitForAbort=lambda seconds: True), Path('.'), Path('.'), lambda text: None)
        self.assertEqual(asked, [])

    def test_run_starts_it(self):
        text = (win.ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('target=start_live', text)


class SelfUpdatingAreKept(unittest.TestCase):
    def test_every_add_on_that_updates_itself_keeps_our_version(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
        import addon_selfupdate
        import addons_data
        self.assertEqual([i for i in addon_selfupdate.IDS if i not in addons_data.KEPT], [])


if __name__ == '__main__':unittest.main()

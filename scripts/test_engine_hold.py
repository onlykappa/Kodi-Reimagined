"""Elementum stays off until P2P is on (Sir, 2026-12-26): the waiting, the start, the stop, the waiting downloads and everything that must not ask an engine that is off on purpose.
No Kodi, no engine, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for part in ('migration/windows', 'migration/bundled-bootstrap', 'migration/bundled-bootstrap/resources/lib', 'scripts'):
    sys.path.insert(0, str(shared_files.path(part)))
import elementum_download  # noqa: E402
import elementum_engine  # noqa: E402
import engine_hold  # noqa: E402
import engine_want  # noqa: E402
import notices  # noqa: E402
import p2p_engine_rest  # noqa: E402
import p2p_held  # noqa: E402
import p2p_page  # noqa: E402
import p2p_switch  # noqa: E402
import p2p_view  # noqa: E402
import vpn_check as vc  # noqa: E402
import windows_payload  # noqa: E402

SERVICE_FILE = shared_files.BOOT / 'service.py'      # asked for here, before a test changes os.name

A, B, C = 'a' * 40, 'b' * 40, 'c' * 40


class Home:
    def __init__(self, **values):
        self.values, self.seen = dict(values), []

    def getProperty(self, key):
        return self.values.get(key, '')

    def setProperty(self, key, value):
        self.values[key] = value
        if key == engine_want.STATE:
            self.seen.append(value)

    def clearProperty(self, key):
        self.values.pop(key, None)


class Monitor:
    def __init__(self):
        self.closing, self.abort = threading.Event(), threading.Event()

    def abortRequested(self):
        return self.abort.is_set()

    def waitForAbort(self, seconds=0):
        return self.abort.wait(min(seconds, 0.01))


def until(what, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.005)
    return False


class Waiting(unittest.TestCase):
    def test_elementum_loads_only_when_wanted(self):
        home, monitor, want, got = Home(), Monitor(), [], []
        with patch.object(engine_hold, '_log', lambda *a: None):
            thread = threading.Thread(target=lambda: got.append(engine_hold.wait_first(monitor, lambda: bool(want), home)))
            thread.start()
            self.assertTrue(until(lambda: home.getProperty(engine_want.STATE) == 'off'))
            self.assertEqual(got, [])
            want.append(1)
            thread.join(5)
        self.assertEqual((got, home.getProperty(engine_want.STATE)), ([True], 'starting'))

    def test_kodi_closing_ends_the_wait_without_loading_it(self):
        monitor = Monitor()
        monitor.abort.set()
        with patch.object(engine_hold, '_log', lambda *a: None):
            self.assertFalse(engine_hold.wait_first(monitor, lambda: False, Home()))

    def test_the_repositorys_server_waits_too_and_comes_for_kodis_own_list(self):
        monitor = Monitor()
        with patch.dict(sys.modules, {'xbmc': types.SimpleNamespace()}):
            self.assertTrue(engine_hold.wait_repo(monitor, lambda: False, lambda: True))
            monitor.abort.set()
            self.assertFalse(engine_hold.wait_repo(monitor, lambda: False, lambda: False))

    def test_a_debrid_service_in_use_switches_p2p_off_while_it_waits(self):
        asked = []
        with patch.object(p2p_switch, 'on', lambda profile=None: True), patch.object(p2p_switch, 'state', lambda profile=None: asked.append(1)):
            wanted = engine_hold.Wanted(clock=lambda: 1.0)
            self.assertTrue(wanted() and wanted())
        self.assertEqual(len(asked), 1)


class Run(unittest.TestCase):
    """The runner with a made-up daemon."""
    def start(self, home=None, lock=lambda: True, **more):
        self.home, self.monitor, self.want, self.order = home or Home(**{engine_hold.LOCKED: '1'}), Monitor(), threading.Event(), []
        self.alive, self.up = threading.Event(), threading.Event()

        def daemon(monitor):
            self.order.append('start')
            self.alive.set()
            while self.alive.is_set() and not monitor.abortRequested():
                time.sleep(0.005)
            self.order.append('ended')

        def shutdown():
            self.order.append('shutdown')
            self.alive.clear()
        given = dict(wanted=self.want.is_set, lock=lambda: self.order.append('lock') or lock(), quiet=lambda: self.order.append('traffic stopped'), running=self.up.is_set,
                     clear=lambda: self.order.append('lockfile'), log=lambda text: None, retry=0.05, grace=0.2, folder=lambda: True)
        given.update(more)
        self.runner = engine_hold.Runner(self.monitor, daemon, shutdown, self.home, **given)
        for name, value in (('TICK', 0.01), ('LOCK_WAIT', 0.05)):
            patcher = patch.object(engine_hold, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.thread = threading.Thread(target=self.runner.run, daemon=True)
        self.thread.start()
        self.addCleanup(lambda: (self.monitor.abort.set(), self.thread.join(5)))

    def state(self):
        return self.home.getProperty(engine_want.STATE)

    def test_the_download_folder_comes_with_p2p_and_not_before(self):
        """2026-12-30: made at every start, also with P2P off, and refused by Windows each time."""
        on = []

        def folder():
            self.order.append('folder' if on else 'P2P is off')
            return bool(on)
        self.start(folder=folder)
        time.sleep(0.05)
        self.assertEqual(self.order, [])      # nothing is started: nothing is asked
        self.want.set()      # a debrid search wants the engine
        self.assertTrue(until(lambda: 'start' in self.order and self.order.count('P2P is off') > 2))
        self.assertEqual(self.order[:2], ['P2P is off', 'lock'])
        on.append(1)      # P2P is turned on while it runs
        self.assertTrue(until(lambda: 'folder' in self.order))
        time.sleep(0.05)
        self.assertEqual(self.order.count('folder'), 1)

    def test_a_refused_folder_does_not_stop_p2p_and_is_said_once(self):
        said, asked = [], []

        def peer(answer):
            def apply(get, put):
                asked.append(answer)
                if isinstance(answer, Exception):
                    raise answer
                return answer
            return types.SimpleNamespace(apply=apply)
        addon = types.SimpleNamespace(getSetting=lambda key: '', setSetting=lambda key, value: None)
        with patch.object(engine_hold, '_refused', threading.Event()):
            with patch.object(p2p_switch, 'on', lambda profile=None: False):
                self.assertFalse(engine_hold.save_folder(addon, peer((None, 'refused')), said.append))
            self.assertEqual((asked, said), ([], []))
            with patch.object(p2p_switch, 'on', lambda profile=None: True):
                for answer in ((None, 'refused'), (None, 'refused'), OSError('C:/Users/somebody')):
                    self.assertTrue(engine_hold.save_folder(addon, peer(answer), said.append))
                self.assertEqual(said, ['no folder for downloads from peers (refused): P2P goes on without it'])
                self.assertTrue(engine_hold.save_folder(addon, peer(('C:/Users/somebody/Videos/Kodi Downloads', '')), said.append))
        self.assertEqual(said[1:], ['downloads from peers are saved to Videos \u203a Kodi Downloads'])      # the log never has the person's own name
        self.assertNotIn('somebody', ' '.join(said))

    def test_the_start_of_kodi_makes_no_folder(self):
        source = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertNotIn('peer_folder', source)

    def test_off_starts_nothing(self):
        self.start()
        self.assertTrue(until(lambda: self.state() == 'off'))
        time.sleep(0.05)
        self.assertEqual(self.order, [])

    def test_on_locks_first_then_starts_and_says_when_it_answers(self):
        self.start()
        self.want.set()
        self.assertTrue(until(lambda: 'start' in self.order))
        self.assertEqual(self.order, ['lock', 'start'])
        self.assertEqual(self.state(), 'starting')
        self.up.set()
        self.assertTrue(until(lambda: self.state() == 'up'))

    def test_the_search_stays_with_the_provider_addons(self):
        values = {}
        addon = types.SimpleNamespace(getSetting=lambda key: values.get(key, ''), setSetting=lambda key, value: values.__setitem__(key, value))
        note = types.SimpleNamespace(note=lambda: values.setdefault('noted', dict(values)))
        with patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: addon), 'engine_reload': note}):
            self.assertTrue(engine_hold.lock_settings())
        self.assertEqual((values['providers_source'], values['noted']['providers_source']), ('2', '2'))      # also for a person who had an older Elementum

    def test_an_engine_that_cannot_be_locked_is_never_started(self):
        for lock in (lambda: False, lambda: 1 / 0):
            self.start(lock=lock)
            self.want.set()
            self.assertTrue(until(lambda: self.state() == 'failed'))
            self.assertNotIn('start', self.order)
            self.monitor.abort.set()

    def test_it_waits_for_our_own_service_to_lock_and_clean_up_first(self):
        self.start(home=Home())
        with patch.object(engine_hold, 'LOCK_WAIT', 30):
            self.want.set()
            time.sleep(0.1)
            self.assertEqual(self.order, [])
            self.home.setProperty(engine_hold.LOCKED, '1')
            self.assertTrue(until(lambda: 'start' in self.order))

    def test_off_again_stops_the_traffic_then_the_engine_and_on_starts_it_once_more(self):
        self.start()
        self.want.set()
        self.up.set()
        self.assertTrue(until(lambda: self.state() == 'up'))
        self.want.clear()
        self.assertTrue(until(lambda: self.state() == 'off'))
        self.assertEqual(self.order, ['lock', 'start', 'traffic stopped', 'shutdown', 'ended', 'lockfile'])
        self.want.set()
        self.assertTrue(until(lambda: self.order.count('start') == 2))
        self.assertFalse(engine_hold.stopping())

    def test_an_engine_that_ignores_the_request_is_ended(self):
        self.start(grace=0.02)
        self.runner.shutdown = lambda: self.order.append('shutdown')
        threading.Thread(target=lambda: (self.monitor.closing.wait(5), self.alive.clear()), daemon=True).start()
        self.want.set()
        self.assertTrue(until(lambda: 'start' in self.order))
        self.want.clear()
        self.assertTrue(until(lambda: 'ended' in self.order))

    def test_one_that_never_answers_is_called_broken_not_getting_ready(self):
        self.start()
        with patch.object(engine_hold, 'SLOW', 0.02):
            self.want.set()
            self.assertTrue(until(lambda: self.state() == 'failed'))


SERVICE = """import os
def cleanup_settings():
    ran.append('settings')


cleanup_settings()

from elementum import service, config  # noqa: E402

config.init()
service.run()
"""
INNER = """def run():
    threads = [
        threading.Thread(target=server_thread),
    ]
    threads.append(threading.Thread(target=elementumd_thread, args=[monitor]))  # Elementumd thread
"""
DAEMON = """def shutdown():
    asked.append('/shutdown')

def elementumd_thread(monitor):
    monitor_abort = monitor
    if True:
        while not monitor_abort.abortRequested():
            starts.append(1)
            if True:
                if True:
                    if monitor_abort.abortRequested():
                        break
                    if len(starts) > 3:
                        return
                    continue
"""
MONITOR = """class Monitor(object):
    pass


class ElementumMonitor(Monitor):
    batch = False

    def read_settings(self):
        return {'a': 1}

    def onSettingsChanged(self):
        if self.batch:
            return
        asked.append('/reload')

    def onNotification(self, sender, method, data):
        asked.append('/notification')
"""
SETTINGS_FILE = """def write_settings_file():
    \"\"\"Collect and write; returns the file path, or None on failure (value-free logging).\"\"\"
    return 'settings.json'
"""
NAVIGATION = """def run():
    try:
        data = _json(url)
    except Exception:
        failed.append(1)
"""
RPC = """class R:
    def GetAllSettings(self):
        settings = []
        for key, option in rows:
            settings.append({
                "option": option,
                "value": ADDON.getSetting(key)
            })
        return settings
"""
REPOSITORY = """import dependencies  # noqa, pylint: disable=unused-import
from lib.service import run

run()"""


class Patch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addons = Path(folder.name)
        site = self.addons / 'plugin.video.elementum/resources/site-packages/elementum'
        site.mkdir(parents=True)
        (self.addons / 'repository.elementumorg').mkdir()
        for path, text in ((self.addons / 'plugin.video.elementum/service.py', SERVICE), (site / 'service.py', INNER), (site / 'daemon.py', DAEMON), (site / 'monitor.py', MONITOR),
                           (site / 'navigation.py', NAVIGATION), (site / 'settings_file.py', SETTINGS_FILE), (site / 'rpc.py', RPC), (self.addons / 'repository.elementumorg/service.py', REPOSITORY)):
            path.write_bytes(text.encode())
        self.site = site
        self.done = windows_payload.patch_engine_hold(self.addons)

    def kodi(self, hold):
        addon = types.SimpleNamespace(getAddonInfo=lambda key: 'here')
        return {'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: addon), 'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGWARNING=2), 'engine_hold': hold}

    def test_a_second_run_changes_nothing_and_an_unknown_elementum_stops_the_build(self):
        self.assertEqual(len(self.done), 8)
        self.assertEqual(windows_payload.patch_engine_hold(self.addons), [])
        (self.site / 'daemon.py').write_text('def something(): pass\n')
        with self.assertRaises(AssertionError):
            windows_payload.patch_engine_hold(self.addons)

    def test_a_clean_build_without_elementums_own_repository_is_patched_all_the_same(self):
        import shutil
        for name in ('plugin.video.elementum',):
            self.assertTrue((self.addons / name).is_dir())
        shutil.rmtree(self.addons / 'repository.elementumorg')
        self.assertEqual(windows_payload.patch_engine_hold(self.addons), [])
        (self.site / 'daemon.py').unlink()
        with self.assertRaises(FileNotFoundError):      # anything of Elementum itself that is missing still stops the build
            windows_payload.patch_engine_hold(self.addons)

    def test_the_service_loads_nothing_of_elementum_until_the_wait_is_over(self):
        text, ran = (self.addons / 'plugin.video.elementum/service.py').read_text(), []
        elementum = types.SimpleNamespace(service=types.SimpleNamespace(run=lambda: ran.append('run')), config=types.SimpleNamespace(init=lambda: ran.append('init')))
        for wait, want in ((lambda: False, []), (lambda: 1 / 0, []), (lambda: True, ['settings', 'init', 'run'])):
            del ran[:]
            with patch.dict(sys.modules, dict(self.kodi(types.SimpleNamespace(wait_first=wait)), elementum=elementum)):
                exec(compile(text, 'service.py', 'exec'), {'ran': ran, '__name__': '__main__'})
            self.assertEqual(ran, want)

    def test_the_repository_serves_nothing_until_the_wait_is_over(self):
        text, ran = (self.addons / 'repository.elementumorg/service.py').read_text(), []
        lib = types.SimpleNamespace(run=lambda: ran.append('run'))
        for go in (False, True):
            with patch.dict(sys.modules, dict(self.kodi(types.SimpleNamespace(wait_repo=lambda: go)), dependencies=types.SimpleNamespace(), lib=types.SimpleNamespace(service=lib), **{'lib.service': lib})):
                exec(compile(text, 'service.py', 'exec'), {})
            self.assertEqual(ran, ['run'] if go else [])

    def test_a_wanted_stop_is_no_restart_and_an_engine_that_is_off_is_asked_nothing(self):
        flags = {'stopping': True, 'off': True}
        hold = types.SimpleNamespace(stopping=lambda: flags['stopping'], off=lambda: flags['off'], gone=lambda: flags['off'], settings_changed=lambda: flags.get('ours', False))
        with patch.dict(sys.modules, {'engine_hold': hold}):
            space = {'asked': [], 'starts': []}
            exec((self.site / 'daemon.py').read_text(), space)
            space['elementumd_thread'](Monitor())
            space['shutdown']()
            self.assertEqual((space['starts'], space['asked']), ([], []))
            flags.update(stopping=False, off=False)
            space['elementumd_thread'](Monitor())
            space['shutdown']()
            self.assertEqual((len(space['starts']), space['asked']), (4, ['/shutdown']))      # a crash is still followed by a new start
            for off, want in ((True, []), (False, ['/reload', '/notification'])):
                flags['off'], space = off, {'asked': []}
                exec((self.site / 'monitor.py').read_text(), space)
                monitor = space['ElementumMonitor']()
                monitor.onSettingsChanged()
                monitor.onNotification('', '', '')
                self.assertEqual(space['asked'], want)
            flags['ours'], space = True, {'asked': [], 'init': lambda: None}      # the hold saw to the changed setting: no second reload
            exec((self.site / 'monitor.py').read_text(), space)
            space['ElementumMonitor']().onSettingsChanged()
            self.assertEqual(space['asked'], [])

    def test_the_engine_is_asked_to_end_before_it_is_ended_by_force(self):
        """The real chain: look_after's state, engine_hold's own answers and the patched daemon.py."""
        home, monitor, wanted = Home(**{engine_hold.LOCKED: '1'}), Monitor(), threading.Event()
        self.addCleanup(engine_hold._stopping.clear)
        with patch.dict(sys.modules, {'engine_hold': engine_hold}), patch.object(engine_want, '_home', lambda: home), patch.object(engine_want.os, 'name', 'nt'), patch.object(engine_hold, 'TICK', 0.01):
            space = {'asked': [], 'starts': []}
            exec((self.site / 'daemon.py').read_text(), space)

            def process(_monitor):
                while '/shutdown' not in space['asked'] and not monitor.closing.is_set():
                    time.sleep(0.005)
                space['forced'] = '/shutdown' not in space['asked']
            forced = []
            monitor.closing = types.SimpleNamespace(is_set=lambda: bool(forced), set=lambda: forced.append(1), clear=lambda: None)
            runner = engine_hold.Runner(monitor, process, space['shutdown'], home, wanted=wanted.is_set, lock=lambda: True, quiet=lambda: None, running=lambda: True, clear=lambda: None,
                                        log=lambda text: None, grace=0.5)
            wanted.set()
            threading.Timer(0.1, wanted.clear).start()
            self.assertEqual(runner.once(), 'stopped')
            self.assertEqual((space['asked'], forced), (['/shutdown'], []))
            home.setProperty(engine_want.STATE, engine_want.OFF)
            space['shutdown']()
            self.assertEqual(space['asked'], ['/shutdown'])      # one that is gone is asked nothing: Windows would try for 2 s

    def test_elementums_own_thread_is_started_through_the_hold(self):
        text = (self.site / 'service.py').read_text()
        self.assertIn('engine_hold.run(monitor, elementumd_thread, shutdown)', text)
        self.assertNotIn('Thread(target=elementumd_thread', text)

    def test_a_plugin_call_ends_quietly_when_it_must_stay_off(self):
        text = (self.site / 'navigation.py').read_text()
        for go in (True, False):
            asked, failed = [], []
            space = {'_json': lambda url: asked.append(url), 'url': 'u', 'parsed_query': [], 'failed': failed, '_mark_resolution_failed': lambda *a: failed.append('ended'),
                     'sys': sys, 'log': types.SimpleNamespace(warning=lambda *a: self.fail(a))}
            with patch.dict(sys.modules, self.kodi(types.SimpleNamespace(plugin_may_run=lambda argv: go))):
                exec(text, space)
                space['run']()
            self.assertEqual((asked, failed), (['u'], []) if go else ([], ['ended']))

    def test_the_build_patches_and_brings_the_hold(self):
        text = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        self.assertLess(text.index('    extract(data,addons)'), text.index('\n    patch_engine_hold(addons)'))
        self.assertIn("boot/'resources/lib/engine_hold.py'", text)
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn(engine_hold.LOCKED, service)
        self.assertLess(service.index('shut = engine_net.lock('), service.index(engine_hold.LOCKED))
        self.assertLess(service.index('p2p_files.at_start('), service.index(engine_hold.LOCKED))


class PluginCall(unittest.TestCase):
    def call(self, path, state, ensure, after=None):
        shown, home = [], Home(**{engine_want.STATE: state})
        with patch.object(engine_want, '_home', lambda: home), patch.object(engine_want.os, 'name', 'nt'):
            got = engine_hold.plugin_may_run(['plugin://plugin.video.elementum' + path], ensure, shown.append)
        return got, shown

    def test_only_what_a_person_asked_for_shows_the_p2p_card(self):
        no = lambda: False
        self.assertEqual(self.call('/movie/1/play', 'off', no), (False, [True]))
        self.assertEqual(self.call('/movie/1/download', 'off', no), (False, [False]))
        self.assertEqual(self.call('/', 'off', no), (False, [True]))
        self.assertEqual(self.call('/movies/popular', 'off', no), (False, []))      # a row or a widget: silent
        self.assertEqual(self.call('/movie/1/play', 'starting', lambda: True), (True, []))
        self.assertEqual(self.call('/movie/1/play', 'up', lambda: self.fail('asked')), (True, []))


class Asking(unittest.TestCase):
    def setUp(self):
        self.home = Home(**{engine_want.STATE: 'off'})
        for patcher in (patch.object(engine_want, '_home', lambda: self.home), patch.object(engine_want.os, 'name', 'nt')):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_p2p_off_starts_nothing_and_a_debrid_search_may_ask_for_it(self):
        import torrent_gate
        with patch.object(p2p_switch, 'allowed', lambda profile=None: False), patch.object(p2p_switch, 'on', lambda profile=None: False):
            with patch.object(torrent_gate, 'debrid', lambda profile=None: False):
                self.assertFalse(engine_want.ask())
                self.assertFalse(engine_want.wanted())
            with patch.object(torrent_gate, 'debrid', lambda profile=None: True):
                self.assertTrue(engine_want.ask())
            self.assertTrue(engine_want.wanted())
            self.assertFalse(engine_want.asked(clock=lambda: time.time() + engine_want.KEEP + 1))
            engine_want.unask()      # P2P switched off
            self.assertFalse(engine_want.wanted())

    def test_ensure_here_answers_at_once_when_it_must_stay_off(self):
        kodi = {'xbmc': types.SimpleNamespace(), 'xbmcgui': types.SimpleNamespace()}
        with patch.dict(sys.modules, kodi), patch.object(engine_want, 'ask', lambda: False), patch.object(elementum_engine, 'ensure', lambda *a, **k: self.fail('waited')):
            self.assertFalse(elementum_engine.ensure_here())

    def test_nothing_is_asked_of_an_engine_that_is_off_on_purpose(self):
        def refused(*a, **k):
            self.fail('asked an engine that is off')
        with patch('urllib.request.urlopen', refused):
            self.assertEqual(notices.torrent_list(), [])
            self.assertEqual(elementum_download.torrents(), set())
            self.assertFalse(p2p_engine_rest.call('pause', refused))
            with patch.object(p2p_held, 'has', lambda ident: False):
                self.assertTrue(notices.engine_action('pause', A))

    def test_the_drive_worker_does_not_ask_either(self):
        text = SERVICE_FILE.read_text(encoding='utf-8')
        self.assertIn("torrents=[] if __import__('engine_want').off() else json.loads(", text)

    def test_the_phone_always_reads_it_as_off(self):
        with patch.object(engine_want.os, 'name', 'posix'):
            self.assertTrue(engine_want.off());self.assertFalse(engine_want.starting())
            self.assertFalse(engine_want.ask())      # and never has one: the phones have no P2P (Version 1.5)


class Gate(unittest.TestCase):
    def gate(self, state, halted=False):
        import p2p_stop
        order, home = [], Home(**{engine_want.STATE: state})
        p2p_stop.HALTED.clear()
        self.addCleanup(p2p_stop.HALTED.clear)

        def ensure(cancel=None):
            order.append('engine waited for')
            if halted:
                p2p_stop.HALTED.set()
            return True
        mods = {'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1), 'xbmcgui': types.SimpleNamespace(Dialog=lambda: None), 'cache_tune': types.SimpleNamespace(local_address=0, interfaces=0),
                'vpn_hint': types.SimpleNamespace(current=lambda *a: None), 'torrent_prompt': types.SimpleNamespace(ask=lambda *a: order.append('VPN looked at') or False, STREAM_DECLINED=('a', 'b'), DECLINED=('a', 'b'))}
        with patch.dict(sys.modules, mods), patch.object(engine_want, '_home', lambda: home), patch.object(engine_want.os, 'name', 'nt'), \
                patch.object(p2p_switch, 'allowed', lambda profile=None: True), patch.object(elementum_engine, 'ensure_here', ensure), \
                patch.object(elementum_download, '_open_engine', lambda: self.fail('opened')):
            with self.assertRaises(elementum_download.Canceled):
                elementum_download._torrent_gate(True)
        return order

    def test_a_starting_engine_is_waited_for_before_the_vpn_is_looked_at_and_never_instead(self):
        self.assertEqual(self.gate('starting'), ['engine waited for', 'VPN looked at'])
        self.assertEqual(self.gate('off'), ['engine waited for', 'VPN looked at'])
        self.assertEqual(self.gate('up'), ['VPN looked at'])

    def test_a_stop_while_it_starts_ends_the_try(self):
        self.assertEqual(self.gate('starting', halted=True), ['engine waited for'])


def row(ident, status='Downloading', progress=30, code=None):
    return {'id': ident, 'name': 'Film.2020.mkv', 'size_bytes': 1000, 'progress': progress, 'status': status, 'status_code': code}


class Engine:
    def __init__(self, shows=True):
        self.started, self.shows = [], shows

    def start(self, magnet):
        self.started.append(magnet.split('btih:')[1][:40])

    def torrents(self):
        return [{'id': i} for i in self.started] if self.shows else []


class Held(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.where = folder.name

    def test_unfinished_downloads_are_kept_and_streams_and_finished_ones_are_not(self):
        import p2p_streams
        import p2p_test
        p2p_streams.note(self.where, C)
        rows = [row(A), row(B, 'Paused', code=8), row(C), row('d' * 40, 'Seeding', 100), row('e' * 40, 'Finished', 100), row(p2p_test.TEST_HASH)]
        self.assertEqual(p2p_held.save(rows, self.where), 2)
        held = p2p_held.load(self.where)
        self.assertEqual((held[A]['paused'], held[B]['paused']), (False, True))
        p2p_held.save([row(A, 'Paused', code=8)], self.where)      # saved again after everything was paused to stop the traffic
        self.assertFalse(p2p_held.load(self.where)[A]['paused'])
        self.assertEqual([r['id'] for r in p2p_held.rows([row(A)], self.where)], [B])

    def test_they_go_on_only_what_the_person_had_not_paused(self):
        p2p_held.save([row(A), row(B, 'Paused')], self.where)
        engine = Engine()
        self.assertEqual(p2p_held.go_on(engine, where=self.where, wake=lambda: True), 1)
        self.assertEqual(engine.started, [A])
        self.assertEqual(set(p2p_held.load(self.where)), {B})
        self.assertEqual(p2p_held.go_on(engine, only=B, where=self.where, wake=lambda: True), 1)
        self.assertFalse(os.path.exists(os.path.join(self.where, p2p_held.NAME)))

    def test_one_the_engine_did_not_take_stays_listed_and_no_vpn_starts_none(self):
        p2p_held.save([row(A)], self.where)
        self.assertEqual(p2p_held.go_on(Engine(False), where=self.where, wake=lambda: True, sleep=lambda s: None), 0)
        engine = Engine()
        self.assertEqual(p2p_held.go_on(engine, where=self.where, wake=lambda: False), 0)
        self.assertEqual(engine.started, [])
        self.assertIn(A, p2p_held.load(self.where))

    def test_the_lists_show_them_paused_and_resume_passes_the_gate_first(self):
        p2p_held.save([row(A)], self.where)
        order, home = [], Home(**{engine_want.STATE: 'off'})
        kodi = {'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: self.where)}
        with patch.object(engine_want, '_home', lambda: home), patch.object(engine_want.os, 'name', 'nt'), patch.object(p2p_held, 'folder', lambda: self.where), patch.dict(sys.modules, kodi):
            shown = [d for d in notices.downloads() if d['id'] == A]
            self.assertEqual([d['paused'] for d in shown], [True])
            with patch.object(elementum_download, '_torrent_gate', lambda stream=False: order.append('gate')), patch.object(p2p_held, 'go_on', lambda only: order.append(only) or 1):
                self.assertTrue(notices.engine_action('resume', A))
            self.assertEqual(order, ['gate', A])
            with patch.object(elementum_download, '_torrent_gate', lambda stream=False: 1 / 0), patch.object(p2p_held, 'go_on', lambda only: self.fail('no gate')):
                self.assertFalse(notices.engine_action('resume', A))
            self.assertTrue(notices.engine_action('pause', A))
            self.assertTrue(p2p_held.load(self.where)[A]['paused'])
            with patch.object(p2p_held, 'cancel', lambda ident: order.append('cancel') or True):
                self.assertTrue(notices.engine_action('cancel', A))
            self.assertEqual(order[-1], 'cancel')

    def test_a_cancel_while_it_is_off_takes_the_row_and_only_its_own_files(self):
        import p2p_files
        import p2p_streams
        p2p_held.save([row(A)], self.where)
        mine, other = os.path.join(self.where, 'mine.mkv'), os.path.join(self.where, 'other.mkv')
        for path in (mine, other):
            Path(path).write_text('x')
        with patch.object(p2p_files, 'files_of', lambda torrents, ident, download: [mine] if ident == A else None):
            self.assertTrue(p2p_held.cancel(A, self.where, (self.where, self.where)))
        self.assertEqual((os.path.exists(mine), os.path.exists(other), p2p_held.load(self.where)), (False, True, {}))
        self.assertTrue(p2p_streams)


class Page(unittest.TestCase):
    class Ops:
        def __init__(self, passes=True, held=False):
            self.order, self.switch, self.passes, self.waits = [], False, passes, held
        debrid = lambda self: ''
        on = lambda self: self.switch
        saved = lambda self: 0
        waiting = lambda self: False
        read = lambda self: {'state': vc.ON, 'home': '1', 'now': '2', 'vpn': True, 'checks': []}
        engine = lambda self: p2p_view.STARTING
        held = lambda self: self.waits

        def turn(self, value):
            self.switch = value

        def test(self):
            self.order.append('gate and test')
            return self.passes

        def go_on(self):
            self.order.append('downloads go on')

    def test_getting_ready_until_it_answers(self):
        ops, drawn = self.Ops(), []
        page = p2p_page.Page(ops, lambda view: drawn.append(view['props']['p.headline']))
        page.draw()
        page.press('switch')
        self.assertIn('P2P is getting ready', drawn)
        self.assertNotIn('The download engine is not running', drawn)
        self.assertEqual(ops.order, ['gate and test', 'downloads go on'])

    def test_waiting_downloads_go_on_only_after_the_gate_and_the_test(self):
        ops = self.Ops(passes=False, held=True)
        page = p2p_page.Page(ops, lambda view: None)
        page.draw()
        page.press('switch')
        page.press('check')      # the VPN came later: Check now tries again
        self.assertEqual(ops.order, ['gate and test'] * 2)
        ops.passes = True
        page.press('check')
        self.assertEqual(ops.order[-1], 'downloads go on')

    def test_switched_on_from_a_card_they_go_on_without_a_press(self):
        ops = self.Ops(held=True)
        page = p2p_page.Page(ops, lambda view: None)
        page.check()
        page.go_on()
        self.assertEqual(ops.order, [])      # P2P is off
        ops.switch = True                    # the card's button, which then opens the page
        page.check()
        page.go_on()
        self.assertEqual(ops.order, ['gate and test', 'downloads go on'])
        ops.waits = False
        page.go_on()
        self.assertEqual(len(ops.order), 2)

    def test_they_go_on_when_the_vpn_comes_while_the_page_is_open(self):
        ops, there = self.Ops(held=True), []
        ops.switch = True
        ops.read = lambda: {'state': vc.ON if there else 'off', 'home': '1', 'now': '2', 'vpn': bool(there), 'checks': []}
        page = p2p_page.Page(ops, lambda view: None)
        page.check()
        page.go_on()
        self.assertEqual(ops.order, [])
        there.append(1)
        self.assertTrue(page.watch(True))
        self.assertEqual(ops.order, ['gate and test', 'downloads go on'])

    def test_the_page_starts_them_itself_when_it_opens(self):
        opened = (shared_files.BOOT / 'p2p_page.py').read_text(encoding='utf-8').split('def onInit(self):')[1].split('def paint(')[0]
        self.assertIn('target=self.go_on', opened)

    def test_switching_off_keeps_the_downloads_first_then_stops_the_traffic(self):
        order = []
        ops = p2p_page.Ops(types.SimpleNamespace(log=lambda *a: None, LOGINFO=1), 'x')
        with patch.object(p2p_page, 'keep_downloads', lambda: order.append('kept')), patch.object(p2p_switch, 'write', lambda *a: order.append('off')), \
                patch.object(p2p_engine_rest, 'rest', lambda: order.append('paused')), patch.object(p2p_page, 'lock_engine', lambda: order.append('locked')):
            ops.turn(False)
        self.assertEqual(order, ['kept', 'off', 'paused', 'locked'])


class QuietDown(unittest.TestCase):
    """Advisor 2026-12-26: a film that starts from its opening pieces plays from its own address on this PC; switching P2P off must stop that picture too."""
    def stopped(self, playing):
        import p2p_direct, p2p_engine_rest, p2p_held
        stops = []
        player = types.SimpleNamespace(isPlaying=lambda: True, getPlayingFile=lambda: playing, stop=lambda: stops.append(True))
        home = types.SimpleNamespace(getProperty=lambda name: 'http://127.0.0.1:50123/film' if name == p2p_direct.FILE else '')
        kodi = {'xbmc': types.SimpleNamespace(Player=lambda: player, log=lambda *a: None, LOGWARNING=2), 'xbmcgui': types.SimpleNamespace(Window=lambda ident: home)}
        with patch.dict(sys.modules, kodi), patch.object(p2p_engine_rest, 'rest', lambda: None), patch.object(p2p_held, 'save_now', lambda: None), patch.object(engine_hold, 'shut_running', lambda: None):
            engine_hold.quiet_down()
        return bool(stops)

    def test_both_kinds_of_torrent_picture_stop_and_no_other(self):
        self.assertTrue(self.stopped('http://127.0.0.1:18220/files/film.mkv'))
        self.assertTrue(self.stopped('http://127.0.0.1:50123/film/1'))
        self.assertFalse(self.stopped('https://example.org/hosted.mkv'))


if __name__ == '__main__':
    unittest.main()

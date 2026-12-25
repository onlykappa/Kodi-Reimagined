"""The Android rig's manifest change and its pinned inputs (host test, no emulator)."""
import base64
import json
import struct
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/android/kodi'))      # patch_source.py reads android_keyboard.py beside it
import android_payload as payload
import android_rig as rig


def manifest(values, attribute=rig.SCREEN_ORIENTATION):
    chunks = struct.pack('<HHI2I', 0x0180, 8, 16, 0x01010003, attribute)
    for value in values:
        body = struct.pack('<IIIIHHHHHH', 1, 0, 0xffffffff, 0, 20, 20, 1, 0, 0, 0)
        body += struct.pack('<IIIHBBI', 0, 1, 0xffffffff, 8, 0, 0x10, value)
        chunks += struct.pack('<HHI', 0x0102, 16, 8 + len(body)) + body
    return struct.pack('<HHI', 3, 8, 8 + len(chunks)) + chunks


class Upright(unittest.TestCase):
    def test_landscape_becomes_portrait_and_nothing_else_moves(self):
        self.assertEqual(rig.upright(manifest([6, 1, 6])), (manifest([7, 1, 7]), 2))

    def test_another_attribute_with_the_same_value_is_left_alone(self):
        data = manifest([6], attribute=0x0101001d)
        self.assertEqual(rig.upright(data), (data, 0))


class Launch(unittest.TestCase):
    def fake(self, pids):
        calls, pids = [], iter(pids)

        def adb(*args, **_):
            calls.append(args)
            return next(pids, b'') if args[1] == 'pidof' else b'reply'
        return calls, adb

    def test_a_lost_start_is_sent_again_and_counted(self):
        calls, adb = self.fake([b''] * 1 + [b'123'])
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig.time, 'sleep'), \
                mock.patch.object(rig.time, 'monotonic', side_effect=[0, 1, 99, 100, 101]):
            self.assertEqual(rig.launch(), (2, ['reply', 'reply']))
        self.assertEqual(sum('am start' in str(c) for c in calls), 2)

    def test_a_kodi_that_dies_is_a_failure_at_once(self):
        _, adb = self.fake([b'123', b''])
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig, 'rpc', side_effect=AssertionError):
            with self.assertRaises(rig.Died):
                rig.start({}, 'first')


class Probe(unittest.TestCase):
    def run_probe(self, answers):
        answers, clock = iter(answers), iter(range(0, 10000, 5))
        result = {}
        adb = lambda *args, **_: next(answers, b'') if args[1] == 'cat' else b''
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig, 'rpc') as rpc, mock.patch.object(rig.time, 'sleep'), \
                mock.patch.object(rig.time, 'monotonic', lambda: next(clock)):
            try:
                rig.probe(result)
            except RuntimeError as error:
                result['error'] = str(error)
        return result, rpc.call_count

    def test_finished(self):
        result, asked = self.run_probe([b'{"finished": false, "running": "https"}', b'{"finished": true}'])
        self.assertEqual((asked, result), (1, {'probe': {'finished': True}, 'probe_requests': 1}))

    def test_stuck_probe_names_the_step_and_is_not_asked_again(self):
        result, asked = self.run_probe([b'{"finished": false, "running": "https"}'] * 1000)
        self.assertEqual((asked, result['error']), (1, 'probe stopped at: https'))

    def test_dropped_request_is_asked_once_more_and_recorded(self):
        result, asked = self.run_probe([])
        self.assertEqual((asked, result['probe_requests'], result['error']), (2, 2, 'probe stopped at: never started'))


class Restarts(unittest.TestCase):
    def test_no_change_restarts_the_unpacking_screen(self):
        self.assertEqual(rig.upright(manifest([0x45f8], rig.CONFIG_CHANGES)), (manifest([0xffffffff], rig.CONFIG_CHANGES), 0))


class Pages(unittest.TestCase):
    def test_builtins_survive_kodis_comma_splitting(self):
        with mock.patch.object(rig, 'rpc') as rpc:
            rig.builtins('ActivateWindow(videos,a?b=1&c=2,return)', 'Dialog.Close(all,true)')
        kind, text = rpc.call_args[0][1]['params']
        self.assertRegex(text, r'^[A-Za-z0-9_-]+$')
        self.assertEqual(kind, 'builtins')
        self.assertEqual(json.loads(base64.urlsafe_b64decode(text + '=' * (-len(text) % 4)))[0], 'ActivateWindow(videos,a?b=1&c=2,return)')

    def test_payload_replaces_kodis_folders_and_registers_the_probe(self):
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            source, assets = home / 'official.apk', home / 'assets'
            with zipfile.ZipFile(source, 'w') as z:
                for name in ('AndroidManifest.xml', 'assets/addons/old/addon.xml', 'assets/system/addon-manifest.xml', 'assets/python3.11/os.py', 'assets/python3.11/shutil.py',
                             'lib/x86/libkodi.so', 'META-INF/CERT.RSA'):
                    z.writestr(name, 'old')
            for name, text in (('addons/new/addon.xml', 'new'), ('system/addon-manifest.xml', '<addons><addon>new</addon></addons>'),
                               ('python3.11/shutil.py', 'fixed')):
                (assets / name).parent.mkdir(parents=True, exist_ok=True)
                (assets / name).write_text(text)
            with mock.patch.object(rig, 'HOME', home), mock.patch.object(rig, 'fetch', lambda abi: source), \
                    mock.patch.object(rig, 'upright', lambda data: (data, 2)), mock.patch.object(rig.subprocess, 'run'), \
                    mock.patch.object(Path, 'unlink'):
                (home / 'own.so').write_text('own')
                rig.portrait('x86', assets, home / 'own.so')
            with zipfile.ZipFile(home / 'raw.apk') as z:
                self.assertEqual(sorted(z.namelist()), sorted([
                    'AndroidManifest.xml', 'assets/addons/new/addon.xml', 'assets/addons/script.kodi.android.probe/addon.xml',
                    'assets/addons/script.kodi.android.probe/probe.py', 'assets/python3.11/os.py', 'assets/python3.11/shutil.py',
                    'assets/system/addon-manifest.xml', 'lib/x86/libkodi.so']))
                self.assertEqual(z.read('assets/python3.11/shutil.py'), b'fixed')
                self.assertEqual(z.read('lib/x86/libkodi.so'), b'own')
                self.assertIn(b'<addon>script.kodi.android.probe</addon></addons>', z.read(rig.MANIFEST))
            with mock.patch.object(rig, 'HOME', home), mock.patch.object(rig, 'fetch', lambda abi: source), \
                    mock.patch.object(rig, 'upright', lambda data: (data, 2)), mock.patch.object(rig.subprocess, 'run') as tools, \
                    mock.patch.object(Path, 'unlink'):
                rig.portrait('x86', assets, home / 'own.so', (home / 'mine.p12', 'secret'))
            with zipfile.ZipFile(home / 'raw.apk') as z:       # the copy for a phone has no probe, and its password is not on a command line
                self.assertFalse([n for n in z.namelist() if 'probe' in n])
                self.assertNotIn(b'probe', z.read(rig.MANIFEST))
            self.assertNotIn('secret', str([call[0] for call in tools.call_args_list]))
            self.assertIn(home / 'mine.p12', tools.call_args[0][0])

    def test_log_problems_are_counted_without_changing_numbers(self):
        log = b'2026-12-24 10:00:00.1 T:11   error <general>: lost 1234\n2026-12-24 10:00:01.1 T:12   error <general>: lost 5678\n x info <general>: ok'
        self.assertEqual(rig.problems(log), [('lost N', 2)])


class Payload(unittest.TestCase):
    def test_only_the_copy_asks_for_android(self):
        with tempfile.TemporaryDirectory() as home:
            service = Path(home) / 'base/migration/bundled-bootstrap/service.py'
            service.parent.mkdir(parents=True)
            library = service.parent / 'resources/lib'
            library.mkdir(parents=True)
            (library / 'bootstrap.py').write_text('')
            for name in {name for name, _, _ in payload.BACK} - {'portrait.py'}:
                (library / name).write_text(''.join(old for n, old, _ in payload.BACK if n == name))
            (service.parent / 'live.py').write_text(''.join(old for old, _ in payload.CHANNEL))
            changes = payload.TV + payload.P2P + payload.LOCKS + payload.FIXES
            for name in {name for name, _, _ in changes}:
                (service.parent / name).write_text(''.join(old for n, old, _ in changes if n == name))
            (service.parent / 'resources/settings.xml').write_text(payload.CHECK)
            (library / 'words.py').write_text("'Plays on this iPhone', 'Opens TorBox in Safari.', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604.1'")
            (library / 'portrait.py').write_text(''.join([old for old, _ in payload.SCREEN] + [old for n, old, _ in payload.BACK if n == 'portrait.py']))
            service.write_text("if not System.Platform.IOS: '!System.Platform.IOS'")
            brand = Path(home) / 'base/scripts/build_customized_ipa.py'
            brand.parent.mkdir()
            brand.write_text("root.set('name','Kodi iOS Reimagined')")
            with mock.patch.object(payload, 'leftovers', return_value=[]):         # these are pieces of code, not files Python can read
                changed = payload.android_copy(Path(home) / 'base', Path(home) / 'copy')
            self.assertIn("'Kodi Reimagined'", (Path(home) / 'copy/scripts/build_customized_ipa.py').read_text())
            self.assertEqual(changed, {'migration/bundled-bootstrap/service.py': 2})
            self.assertIn('System.Platform.IOS', service.read_text())
            self.assertEqual((Path(home) / 'copy/migration/bundled-bootstrap/service.py').read_text(),
                             "if not System.Platform.Android: '!System.Platform.Android'")

            copied = Path(home) / 'copy/migration/bundled-bootstrap/resources/lib'
            self.assertNotIn('2090', (copied / 'portrait.py').read_text())
            self.assertEqual((copied / 'words.py').read_text(),
                             "'Plays on this phone', 'Opens TorBox in your browser.', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604.1'")
            self.assertIn('<default>false</default>', (copied.parent / 'settings.xml').read_text())
            self.assertEqual((copied.parents[1] / 'live.py').read_text(), ''.join(new for _, new in payload.CHANNEL))
            for name, _, new in changes:
                self.assertIn(new, (copied.parents[1] / name).read_text())
            for name, _, new in payload.BACK:
                self.assertIn(new, (copied / name).read_text())
            self.assertIn('StartAndroidActivity', (copied / 'native_open.py').read_text())
            self.assertTrue((copied / 'android_screen.py').is_file() and (copied / 'android_skin.py').is_file())

    def test_a_sentence_that_names_an_iphone_stops_the_build(self):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home) / payload.SHARED[0]
            folder.mkdir(parents=True)
            (folder / 'page.py').write_text('"""Notes may say iPhone."""\nlog = "Kodi iOS live: page built"\nagent = "Mozilla/5.0 (iPhone)"\n')
            self.assertEqual(payload.leftovers(home), [])
            (folder / 'page.py').write_text('title = "Kodi iOS"\nask = "Restart Kodi iOS to finish"\n')
            (folder / 'settings.xml').write_text('<label>Scan iPhone files</label>')
            self.assertEqual(len(payload.leftovers(home)), 3)

    def test_the_log_is_saved_where_a_person_finds_it(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_files
        with tempfile.TemporaryDirectory() as home, mock.patch.object(android_files, 'DOWNLOADS', home):
            folder = android_files.shared('Kodi Logs')
            self.assertEqual((folder, list(folder.iterdir())), (Path(home) / 'Kodi Logs', []))
            self.assertEqual(android_files.where(folder / 'a.log'), 'It is in your Download folder, under Kodi Logs.')
            (Path(home) / 'file').write_text('')
            self.assertIsNone(android_files.shared('file'))          # no way to write there: the app keeps its own folder
        self.assertIn('/own/Kodi Logs', android_files.where('/own/Kodi Logs/a.log'))

    def test_no_debrid_asks_for_a_sign_in_and_never_p2p(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_debrid
        gui, kodi = mock.MagicMock(), mock.MagicMock()
        with mock.patch.dict(sys.modules, {'xbmcgui': gui, 'xbmc': kodi}), mock.patch.object(android_debrid, 'missing', return_value=True):
            android_debrid.say('slow_fetch')
            self.assertIn('in development', gui.Dialog().yesno.call_args[0][1])
            kodi.executebuiltin.assert_called_once()
            android_debrid.missing.return_value = False
            android_debrid.say('slow_fetch')
            self.assertIn('still fetching', gui.Dialog().ok.call_args[0][1])
            android_debrid.say('service_refused')
            self.assertIn('in development', gui.Dialog().ok.call_args[0][1])

    def test_locks_leave_shared_storage(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_lock
        with tempfile.TemporaryDirectory() as home:
            here = home + '/cache/apk/assets/addons/service.kodi.ios.bootstrap/resources/lib/android_lock.py'
            one, same, other = (android_lock.place(p, here) for p in ('/storage/a.lock', '/storage/x/../a.lock', '/storage/b.lock'))
            self.assertEqual(one, same)
            self.assertNotEqual(one, other)
            self.assertTrue(one.startswith(home + '/cache/locks/'))
        self.assertEqual(android_lock.place('/storage/a.lock'), '/storage/a.lock')

    def test_a_tv_gets_an_address_it_can_open(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_tv
        copy, own = 'http://127.0.0.1:5000/a.m3u8', 'https://tv.example/live.m3u8'
        self.assertEqual(android_tv.address(copy, 'http://192.168.1.5:5000/a.m3u8', True, copy + '\n' + own), (own, False))
        self.assertEqual(android_tv.address('http://127.0.0.1:6000/drive', 'x', True, copy + '\n' + own), ('x', True))       # not the channel: the phone's own
        self.assertEqual(android_tv.address('https://debrid.example/film.mkv', 'https://debrid.example/film.mkv', False, ''), ('https://debrid.example/film.mkv', False))
        self.assertIn(android_tv.CHANNEL, ''.join(new for _, new in payload.CHANNEL))

    def test_play_on_tv_talks_only_to_addresses_that_answer(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_tv
        import http.server
        import threading
        import types
        tv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), rig.Roku)
        threading.Thread(target=tv.serve_forever, daemon=True).start()
        self.addCleanup(tv.server_close)
        self.addCleanup(tv.shutdown)
        self.assertEqual(android_tv.answering([('127.0.0.1', tv.server_port), ('127.0.0.2', tv.server_port)], 3), {('127.0.0.1', tv.server_port)})
        asked, said, answers = [], [], iter([[], [{'name': 'TV'}]])
        there = iter([set(), {('10.0.0.2', 8060)}])

        def find_tvs(phone, get, workers, locations):
            for host in ('10.0.0.2', '10.0.0.3'):
                try:
                    get('http://%s:8060/query/device-info' % host, 2)
                except OSError:
                    pass
            return next(answers)
        cast = types.SimpleNamespace(network_hosts=lambda phone: ['10.0.0.2', '10.0.0.3'], http_get=lambda url, timeout: asked.append(url), find_tvs=find_tvs,
                                     ssdp_locations=lambda hosts, wait: {})
        with mock.patch.object(android_tv, 'answering', lambda *_: next(there)):
            self.assertEqual(android_tv.find(cast, '10.0.0.9', said.append), [{'name': 'TV'}])
        self.assertEqual((asked, len(said)), (['http://10.0.0.2:8060/query/device-info'], 2))

    def test_a_channel_is_served_to_this_phone_only_and_not_for_ever(self):
        import urllib.error
        import urllib.request
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_channel
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with tempfile.TemporaryDirectory() as home, mock.patch.object(android_channel, 'LIFE', 1):
            (Path(home) / 'a.m3u8').write_text('#EXTM3U\n')
            url = android_channel.serve(Path(home) / 'a.m3u8')
            self.assertTrue(url.startswith('http://127.0.0.1:'))
            with opener.open(url) as reply:
                self.assertEqual((reply.read(), reply.headers['Content-Type']), (b'#EXTM3U\n', 'application/vnd.apple.mpegurl'))
            with self.assertRaises(urllib.error.HTTPError):
                opener.open(url.rsplit('/', 1)[0] + '/other.m3u8')
            time.sleep(2)
            with self.assertRaises(urllib.error.URLError):
                opener.open(url)

    def test_the_test_videos_can_be_seeked(self):
        import functools
        import http.server
        import threading
        import urllib.request
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'a.mp4').write_bytes(bytes(range(200)))
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(rig.Clips, directory=home))
            rig.threading.Thread(target=server.serve_forever, daemon=True).start()
            url = 'http://127.0.0.1:%d/a.mp4' % server.server_port
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(url) as whole, opener.open(urllib.request.Request(url, headers={'Range': 'bytes=190-'})) as part:
                self.assertEqual((whole.status, len(whole.read())), (200, 200))
                self.assertEqual((part.status, part.read(), part.headers['Content-Range']), (206, bytes(range(190, 200)), 'bytes 190-199/200'))
            server.shutdown()
            server.server_close()

    def test_a_frozen_picture_is_not_playback(self):
        for places, width, plays, black in (([1, 2, 12, 12], '1,280', True, False), ([1, 2, 2, 2], '1,280', False, False), ([1, 2, 12, 12], '0', False, False),
                                            ([1, 2, 12, 12], '1,280', False, True)):       # the third: sound only; the last: the clock runs, the screen is black
            looks = iter([(b'a', black), (b'b', black)])
            clock, left = iter(range(0, 1000, 10)), iter(places)
            with mock.patch.object(rig, 'alive', lambda: True), mock.patch.object(rig, 'video', lambda: 1), mock.patch.object(rig, 'shot', lambda *a: [2340, 1080]), \
                    mock.patch.object(rig, 'seconds_in', lambda player: next(left)), mock.patch.object(rig, 'rpc', lambda *a: {'Player.Process(videowidth)': width}), \
                    mock.patch.object(rig, 'look', lambda: next(looks)), mock.patch.object(rig.time, 'sleep'), mock.patch.object(rig.time, 'monotonic', lambda: next(clock)):
                if plays:
                    self.assertEqual(rig.played(Path('x'), 'x', 60)['speed'], 1)
                else:
                    with self.assertRaises(RuntimeError):
                        rig.played(Path('x'), 'x', 60)

    def test_look_reads_the_lower_half_and_knows_black(self):
        for colour, black in ((b'\0\0\0\xff', True), (b'\x10\x80\0\xff', False)):
            raw = struct.pack('<IIII', 40, 80, 1, 0) + b'\xff' * 40 * 40 * 4 + colour * 40 * 40      # the upper half is white: Kodi's debug lines stand there
            with mock.patch.object(rig, 'adb', lambda *a, **_: raw):
                self.assertEqual(rig.look()[1], black)

    def test_the_live_channel_stands_still_once(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'ad').mkdir()
            for number in range(20):
                (Path(folder) / 'ad' / ('feed%03d.ts' % number)).write_bytes(b'%d' % number)
            server = rig.http.server.ThreadingHTTPServer(("127.0.0.1", 0), rig.functools.partial(rig.Clips, directory=folder))
            rig.threading.Thread(target=server.serve_forever, daemon=True).start()
            get = lambda path: rig.urllib.request.urlopen('http://127.0.0.1:%d/live/%s' % (server.server_port, path), timeout=20).read()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            rig.LIVE.clear()
            pieces = [line for line in get('t-2-1.m3u8').decode().splitlines() if line.endswith('.ts')]
            self.assertEqual([p.split('/')[1] for p in pieces], ['%d.ts' % n for n in range(1, 7)])
            took = []
            for piece in pieces[-4:]:
                began = time.monotonic()
                self.assertEqual(get(piece), piece.split('/')[1][:-3].encode())
                took.append(time.monotonic() - began > .8)
            self.assertEqual(took, [False, False, True, False])

    def test_settings_pages_open_on_their_back_arrow(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_top
        text = b'<!-- marker -->\n<window type="dialog"><defaultcontrol always="true">9601</defaultcontrol><controls><control type="button" id="9001"/></controls></window>'
        opened = android_top.page(text)
        self.assertIn(b'<defaultcontrol always="true">9001<', opened)        # or Kodi scrolls the title away
        self.assertEqual(opened.replace(b'>9001<', b'>9601<').replace(android_top.DONE + b'\n', b''), text)      # nothing else on the page changes
        self.assertRaises(ValueError, android_top.page, text.replace(b'id="9001"', b'id="9002"'))
        with tempfile.TemporaryDirectory() as home:
            for name in android_top.AT_TOP:
                (Path(home) / (name + '.xml')).write_bytes(text if name == 'IOSProvider' else opened)
            self.assertEqual(android_top.missing(Path(home)), ['IOSProvider'])
        module = {'portrait_files': lambda skin, profile: {'portrait/IOSSection.xml': text, 'portrait/IOSFavPick.xml': text}, 'FOLDER': 'portrait', 'REVISION': 'r1'}
        android_top.use(module)
        self.assertEqual(module['portrait_files'](1, 2), {'portrait/IOSSection.xml': opened, 'portrait/IOSFavPick.xml': text})
        self.assertNotEqual(module['REVISION'], 'r1')

    def test_the_pages_keep_their_back_arrows(self):
        self.assertNotIn('chevron-left', (rig.ROOT / 'scripts/android_payload.py').read_text())
        self.assertEqual([name for name, _, _ in payload.BACK], ['navigation.py'])

    def test_only_a_tap_the_app_did_not_hear_is_repeated(self):
        for heard_at, count in ((1, 1), (2, 2), (9, 3)):
            taps, clock = [], iter(range(0, 1000, 3))
            with mock.patch.object(rig, 'tap'), mock.patch.object(rig, 'said', lambda words: int(len(taps) >= heard_at)), \
                    mock.patch.object(rig.time, 'sleep'), mock.patch.object(rig.time, 'monotonic', lambda: next(clock)):
                if heard_at == 9:
                    with self.assertRaises(RuntimeError):
                        rig.tap_channel((1080, 2204), (.5, .5), taps)
                else:
                    rig.tap_channel((1080, 2204), (.5, .5), taps)
            self.assertEqual(len(taps), count)

    def test_android_gets_the_iphones_shared_kodi_changes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('patch_source', rig.ROOT / 'migration/android/kodi/patch_source.py')
        source = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(source)
        for _, comment in source.SHARED:
            text = '#if defined(TARGET_DARWIN_EMBEDDED)\nother();\n#endif\n' + source.ONLY + comment + '\n#endif\n'
            changed = source.android(text, comment)
            self.assertEqual(changed.count('TARGET_ANDROID'), 1)           # only the named change
            self.assertTrue(changed.startswith('#if defined(TARGET_DARWIN_EMBEDDED)\nother'))
            with self.assertRaises(ValueError):
                source.android(changed, comment)

    def test_the_phones_own_keyboard_is_built_in(self):
        import android_keyboard
        import patch_source
        code = android_keyboard.FILES['AndroidKeyboard.cpp']
        self.assertNotIn('CJNIContext::getContext', code)                  # Kodi's Android library has no such call (build 51661825495)
        self.assertIn('app->CJNIContext::get_raw()', code)
        for name in android_keyboard.FILES:
            self.assertIn(name, Path(patch_source.__file__).read_text())

    def test_the_arrow_of_live_edit_goes_back_once(self):
        old, new = next((old, new) for name, old, new in payload.FIXES if name == 'live_edit.py')
        self.assertIn('self.back()', old)
        self.assertNotIn('self.back()', new)                               # its Close button already arrives as Back (AND-18)

    def test_faults_found_with_our_own_kodi_stay_fixed(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('patch_source', rig.ROOT / 'migration/android/kodi/patch_source.py')
        source = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(source)
        new = lambda name: ''.join(after for path, _, after in source.EDITS if path.endswith(name))
        self.assertIn('GetSDKVersion() == 30', new('activity/XBMCApp.cpp'))              # Android 11's buttons stay away from the tab bar
        self.assertIn('folder.st_mtime == file.st_mtime', new('activity/XBMCApp.cpp'))    # Kodi waits for its files
        self.assertIn('Dispose();\n        const bool opened = Open(again', new('DVDDemuxFFmpeg.cpp'))    # FFmpeg never checks one opened stream twice
        self.assertEqual(''.join(after for _, after in payload.CHANNEL).count('with self.lists:'), 4)      # a tap and a redraw never touch a list at once
        self.assertIn('setContentLookup(False)', ''.join(after for _, after in payload.CHANNEL))       # Kodi does not wait 8 s for a channel's type
        self.assertIn('GetWindow(id) != cguiwindow', new('legacy/Window.cpp'))            # a script cannot reach a closed window
        self.assertIn('&m_coordsRes, "", page)', new('GUIWindow.cpp'))                    # Home stays upright after a video
        self.assertIn('GetRows()) <= m_itemsPerPage', new('GUIBaseContainer.cpp'))        # Live scrolls from a channel card

    def test_the_version_check_is_left_out(self):
        with tempfile.TemporaryDirectory() as home:
            home = Path(home)
            with zipfile.ZipFile(home / 'k.apk', 'w') as z:
                for name in ('service.xbmc.versioncheck', 'metadata.x'):
                    z.writestr('assets/addons/%s/addon.xml' % name, '<addon id="%s" version="1"/>' % name)
                z.writestr('assets/other/x', '')
            self.assertEqual(payload.foundation(home / 'k.apk', home / 'app'), {'metadata.x': [{'version': '1'}]})

    def test_only_the_emulators_own_crash_is_started_again(self):
        ours = b'#00 pc 1 /data/app/x/lib/arm64/libkodi.so (CXBMCApp::onNewIntent)'
        loader = b'#01 pc 9 /system/bin/arm64/linker64 (__dl__ZN6soinfo17call_constructorsEv+432)\n#05 /system/lib64/arm64/libnative_bridge_vdso.so'
        self.assertFalse(rig.translator_crash(ours))
        self.assertTrue(rig.translator_crash(loader))
        self.assertFalse(rig.translator_crash(b''))

    def test_the_app_on_screen_is_read(self):
        self.assertEqual(rig.front('  topResumedActivity=ActivityRecord{5a u0 com.android.chrome/com.google.X t9}'), 'com.android.chrome')
        self.assertEqual(rig.front('    mResumedActivity: ActivityRecord{5a u0 org.xbmc.kodi/.Main t9}'), 'org.xbmc.kodi')
        self.assertEqual(rig.front(''), '')

    def test_only_web_addresses_reach_the_browser(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('android_native_open', rig.ROOT / 'migration/android/bootstrap/native_open.py')
        links = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(links)
        said = []
        with mock.patch.dict('sys.modules', {'xbmc': mock.Mock(executebuiltin=said.append)}):
            self.assertTrue(links.open_url('https://example.com/pin?code=AB,CD'))
            for bad in ('', None, 'file:///x', 'intent://x', 'https://', 'https://a.b/"),Quit(', 'https://a.b/ c'):
                self.assertFalse(links.open_url(bad))
        self.assertEqual(said, ['StartAndroidActivity("","android.intent.action.VIEW","","https://example.com/pin?code=AB,CD")'])

    def test_the_pages_follow_the_screen_shape(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('android_screen', rig.ROOT / 'migration/android/bootstrap/android_screen.py')
        screen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(screen)
        self.assertEqual(screen.canvas('1080', '2195'), 2195)
        self.assertEqual(screen.canvas(2400, 1080), 2400)      # held sideways
        self.assertEqual(screen.canvas(1440, 3120), 2340)
        for odd in (('', ''), (1200, 1920), (0, 0), (None, 5)):
            self.assertEqual(screen.canvas(*odd), 2090)
        self.assertEqual(screen.height(), 2090)                # in the build there is no Kodi

    def test_the_skin_is_copied_from_the_apk_not_from_the_changed_folder(self):
        import hashlib
        import importlib.util
        spec = importlib.util.spec_from_file_location('android_skin', rig.ROOT / 'migration/android/bootstrap/android_skin.py')
        skin = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(skin)
        files = {'addon.xml': b'1', 'a/b.xml': b'2', 'a-b/c.xml': b'3', 'a.xml': b'4'}
        with tempfile.TemporaryDirectory() as home:
            home = Path(home).resolve()
            unpacked = home / 'cache/apk/assets/addons/skin.x'
            for name, data in files.items():
                (unpacked / name).parent.mkdir(parents=True, exist_ok=True)
                (unpacked / name).write_bytes(data)
            parts = ['%s %s' % (p.relative_to(unpacked).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest())     # as bootstrap.tree_digest
                     for p in sorted(unpacked.rglob('*')) if p.is_file()]
            expected = hashlib.sha256('\n'.join(parts).encode()).hexdigest()
            with zipfile.ZipFile(home / 'base.apk', 'w') as z:
                for name, data in files.items():
                    z.writestr('assets/addons/skin.x/' + name, data)
                z.writestr('assets/addons/skin.x.other/no.xml', 'no')
            (unpacked / 'a/generated.xml').write_text('written by the skin')
            (unpacked / 'a.xml').write_text('changed')
            module = {'tree_digest': lambda root: 'own', 'copy_verified': lambda *a: 'own'}
            skin.use(module)
            with mock.patch.dict('os.environ', {'KODI_ANDROID_APK': str(home / 'base.apk')}):
                self.assertEqual(module['tree_digest'](unpacked), expected)
                self.assertEqual(module['copy_verified'](unpacked, home / 'copy'), expected)
                self.assertEqual(module['tree_digest'](home / 'copy'), 'own')
            self.assertEqual({p.relative_to(home / 'copy').as_posix(): p.read_bytes() for p in (home / 'copy').rglob('*') if p.is_file()}, files)

    def test_a_refused_label_does_not_stop_a_file_copy(self):
        import inspect
        import os
        import shutil
        text = inspect.getsource(shutil).encode().replace(b'errno.EACCES', b'errno.EPERM')       # newer Pythons already have it
        old = b'errno.EPERM, errno.ENOTSUP, errno.ENODATA,\n'
        if text.count(old) != 1:
            self.skipTest('this Python words the check differently')
        module = {'__name__': 'copy_fix'}
        exec(payload.forgiving_copies(text), module)
        with tempfile.TemporaryDirectory() as home, mock.patch.object(os, 'listxattr', lambda *a, **k: ['security.selinux']), \
                mock.patch.object(os, 'getxattr', lambda *a, **k: b'x'), mock.patch.object(os, 'setxattr', side_effect=PermissionError(13, 'refused')):
            (Path(home) / 'a').write_text('kept')
            module['copy2'](home + '/a', home + '/b')
            self.assertEqual((Path(home) / 'b').read_text(), 'kept')


class Foundation(unittest.TestCase):
    def test_pins_are_complete(self):
        self.assertRegex(rig.SPEC['base']['commit'], r'^[0-9a-f]{40}$')
        for apk in rig.SPEC['kodi']['apks'].values():
            self.assertRegex(apk['sha256'], r'^[0-9a-f]{64}$')
            self.assertIn('kodi-21.3-', apk['path'])

    def test_root_copy_targets_the_same_kodi_home(self):
        self.assertEqual(rig.LOWER.split('/Android/')[1], rig.DATA.split('/Android/')[1])
        self.assertTrue(rig.LOWER.startswith('/data/media/0/'))

    def test_the_lit_part_of_a_screen(self):
        black, white = bytes(4), b'\xff' * 4
        line = black * 40 + white * 160 + black * 40
        raw = struct.pack('<IIII', 240, 100, 1, 0) + black * 240 * 12 + line * 76 + black * 240 * 12
        self.assertEqual(rig.lit(raw), [.167, .12, .833, .88])
        self.assertIsNone(rig.lit(struct.pack('<IIII', 240, 100, 1, 0) + black * 24000))

    def test_the_rows_are_checked_against_the_new_file(self):
        new = payload.built_once('a\n' + payload.BUILT_ONCE[0] + "        xbmc.executebuiltin('ReloadSkin()')\n")
        self.assertLess(new.index('get_hashvalue()'), new.index('if no_reload'))
        with self.assertRaises(ValueError):
            payload.built_once('something else')

    def test_extra_taps_look_and_mark_under_one_lock(self):
        new = next(new for name, old, new in payload.FIXES if name == 'default.py' and 'file_lock' in new)
        self.assertLess(new.index('file_lock.exclusive'), new.index('getProperty(mark)'))
        self.assertIn('\n    else:home.setProperty(mark', new)            # still inside the lock

    def test_back_leaves_a_page_with_a_text_field(self):
        text = '<keymap><global><backspace>Back</backspace></global><VirtualKeyboard><keyboard>\n<backspace>Backspace</backspace>\n</keyboard></VirtualKeyboard></keymap>'
        self.assertNotIn('>Backspace<', payload.back_leaves(text))
        with self.assertRaises(ValueError):
            payload.back_leaves(payload.back_leaves(text))

    def test_two_fingers_on_the_first_screen(self):
        one = 'add device %d: /dev/input/event%d\n  name:     "%s"\n  events:\n    ABS (0003): ABS_MT_SLOT : value 0, min 0, max 10\n%s'
        sides = '      ABS_MT_POSITION_X     : value 0, min 0, max 32767, fuzz 0\n      ABS_MT_POSITION_Y     : value 0, min 0, max 32767, fuzz 0\n'
        listing = one % (1, 5, 'virtio_input_multi_touch_10', sides) + one % (2, 4, 'virtio_input_multi_touch_2', sides) + one % (3, 1, 'gpio-keys', '') + one % (4, 3, 'virtio_input_multi_touch_1', sides)
        self.assertEqual(rig.touch_screen(listing), ('/dev/input/event3', 32767, 32767))
        script = rig.pinch_script(('/dev/input/event3', 1000, 1000), (.3, .3), (.4, .8), steps=2)
        self.assertEqual([line.split()[-1] for line in script.split('; ') if ' 3 54 ' in line], ['300', '400', '600', '800'])       # the still finger is told once
        self.assertEqual(script.count(' 3 57 -1'), 2)                      # both are lifted

    def test_ffmpeg_change_is_built_and_kept(self):
        import patch_ffmpeg
        with self.assertRaises(SystemExit):
            patch_ffmpeg.patched('another FFmpeg')
        build = (rig.ROOT / 'migration/android/kodi/build-kodi-android.sh').read_text()
        self.assertIn('patch_ffmpeg.py $(PLATFORM)/libavformat/hls.c'.replace('$', '\\$'), build)
        self.assertIn('FFmpeg was built without our change', build)

    def test_no_seek_after_an_ad_with_its_own_clock(self):
        import patch_source
        new = [after for path, _, after in patch_source.EDITS if path.endswith('DVDDemuxFFmpeg.cpp')]
        seek = next(after for after in new if 'SeekTime' in after)
        self.assertLess(seek.index('if (m_clockJumped)'), seek.index('m_lastDts.clear()'))
        self.assertTrue(any('m_clockJumped = true;' in after for after in new))
        self.assertTrue(any('m_clockJumped = false;' in after for after in new))        # a new video may seek again

    def test_a_pinch_counts_for_every_video(self):
        import patch_source
        new = lambda name: ''.join(after for path, _, after in patch_source.EDITS if path.endswith(name))
        self.assertIn('WINDOW_DIALOG_VIDEO_OSD', new('InputManager.cpp'))
        self.assertIn('return pinched;', new('InputManager.cpp'))          # a pinch is never taken for a two-finger swipe, which means Back
        self.assertIn('vs.m_ViewMode = all.m_ViewMode;', new('ApplicationPlayerCallback.cpp'))
        self.assertIn('OnTouchUpdate', new('GenericTouchPinchDetector.h'))                  # the second finger counts too
        self.assertIn('pointer = 1;', new('GenericTouchInputHandler.cpp'))                  # also while the first one rests

    def test_workflow_checks_out_the_pinned_base(self):
        text = (rig.ROOT / '.github/workflows/android-rig.yml').read_text()
        self.assertIn(rig.SPEC['base']['commit'], text)


if __name__ == '__main__':
    unittest.main()

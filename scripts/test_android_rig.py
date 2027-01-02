"""The Android rig's manifest change and its pinned inputs (host test, no emulator)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
import json
import struct
import re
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
import host_limits
import shared_files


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
                    mock.patch.object(rig, 'allow_installs', lambda data: data + b'+installs'), mock.patch.object(rig, 'allow', lambda data, name: data + b'+' + name.encode()), \
                    mock.patch.object(Path, 'unlink'):
                (home / 'own.so').write_text('own')
                rig.portrait('x86', assets, home / 'own.so')
            with zipfile.ZipFile(home / 'raw.apk') as z:
                self.assertEqual(sorted(z.namelist()), sorted([
                    'AndroidManifest.xml', 'assets/addons/new/addon.xml', 'assets/addons/script.kodi.android.probe/addon.xml',
                    'assets/addons/script.kodi.android.probe/probe.py', 'assets/addons/script.kodi.android.probe/door.py',
                    'assets/addons/plugin.video.kodi.android.slow/addon.xml', 'assets/addons/plugin.video.kodi.android.slow/slow.py',
                    'assets/python3.11/os.py', 'assets/python3.11/shutil.py',
                    'assets/system/addon-manifest.xml', 'lib/x86/libkodi.so']))
                self.assertEqual(z.read('assets/python3.11/shutil.py'), b'fixed')
                self.assertEqual(z.read('lib/x86/libkodi.so'), b'own')
                self.assertEqual(z.read('AndroidManifest.xml'), b'old+installs+android.permission.POST_NOTIFICATIONS')
                self.assertIn(b'<addon>script.kodi.android.probe</addon></addons>', z.read(rig.MANIFEST))
            with mock.patch.object(rig, 'HOME', home), mock.patch.object(rig, 'fetch', lambda abi: source), \
                    mock.patch.object(rig, 'upright', lambda data: (data, 2)), mock.patch.object(rig.subprocess, 'run') as tools, \
                    mock.patch.object(rig, 'allow_installs', lambda data: data), mock.patch.object(rig, 'allow', lambda data, name: data), \
                    mock.patch.object(Path, 'unlink'):
                rig.portrait('x86', assets, home / 'own.so', (home / 'mine.p12', 'secret'))
            with zipfile.ZipFile(home / 'raw.apk') as z:       # the copy for a phone has no probe, and its password is not on a command line
                self.assertFalse([n for n in z.namelist() if 'probe' in n])
                self.assertNotIn(b'probe', z.read(rig.MANIFEST))
            self.assertNotIn('secret', str([call[0] for call in tools.call_args_list]))
            self.assertIn(home / 'mine.p12', tools.call_args[0][0])

    def test_the_rigs_copy_asks_no_real_site(self):
        with tempfile.TemporaryDirectory() as home:
            library = Path(home) / 'addons' / rig.BOOT / 'resources/lib'
            (library / '__pycache__').mkdir(parents=True)
            for name in ('independent_sites', 'hosted_sources', 'other'):
                (library / (name + '.py')).write_text('def search_all():\n    raise OSError\n\n\ndef enabled(profile=None):\n    return True\n\n\ndef start(request):\n    raise OSError\n')
                (library / '__pycache__' / (name + '.cpython-311.pyc')).write_text('x')
            files = {'assets/' + p.relative_to(home).as_posix(): p for p in Path(home).rglob('*') if p.is_file()}
            out = rig.quiet(files, home)
            self.assertEqual([name.split('/')[-1] for name in out if name.endswith('.pyc')], ['other.cpython-311.pyc'])
            sites, hosted = {}, {}
            for name, made in (('independent_sites.py', sites), ('hosted_sources.py', hosted)):
                exec(out['assets/addons/%s/resources/lib/%s' % (rig.BOOT, name)].decode(), made)
            self.assertEqual((sites['search_all']({}, cancel=None), hosted['enabled'](profile='x'), hosted['start']({}, log=None)), (('ok', [], {'fixture': 'ok'}), False, None))
            self.assertEqual(len(files), 6)      # the app's own files stay as they are
            (library / 'hosted_sources.py').unlink()
            with self.assertRaises(SystemExit):
                rig.quiet({name: path for name, path in files.items() if path.exists()}, home)

    def test_a_search_at_a_real_site_is_counted(self):
        result = {}
        for log, count in ((b'own: find site=fixture found=1\nown: hosted: asked in all: nothing\n', 0), (b'own: find site=knaben found=2\nown: find site=x outcome=timeout\n', 2),
                           (b'own: hosted: rows 8\nown: hosted: asked in all: 4khdhub 1, addon 1\n', 4)):
            with mock.patch.object(rig, 'adb', lambda *_, **__: log):
                rig.real_sites(result)
            self.assertEqual(result['searches at real sites'], count)

    def test_the_two_files_are_still_there(self):
        """What quiet() replaces must be what the app calls."""
        import re
        text = {path.name: path.read_text(encoding='utf-8') for path in (rig.ROOT / 'migration/bundled-bootstrap').glob('*/*.py') if path.name in rig.ASKS_NOBODY}
        self.assertEqual(set(text), set(rig.ASKS_NOBODY))
        for name, words in (('independent_sites.py', 'search_all'), ('hosted_sources.py', 'enabled'), ('hosted_sources.py', 'start')):
            self.assertEqual(len(re.findall(r'(?m)^def %s\(' % words, text[name])), 1)
            self.assertIn('def %s(*_, **__)' % words, rig.ASKS_NOBODY[name])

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
            changes = payload.TV + payload.LOCKS + payload.DOWNLOADS + payload.NOTICES + payload.FIXES + payload.PICKS
            for name in {name for name, _, _ in changes}:
                (service.parent / name).parent.mkdir(parents=True, exist_ok=True)
                (service.parent / name).write_text(''.join(old for n, old, _ in changes if n == name), encoding='utf-8')
            (service.parent / 'live.py').write_text(''.join(old for old, _ in payload.CHANNEL) + ''.join(old for n, old, _ in changes if n == 'live.py'))
            (service.parent / 'resources/settings.xml').write_text(''.join(old for n, old, _ in changes if n == 'resources/settings.xml'))
            (library / 'words.py').write_text("'Plays on this iPhone', 'Opens TorBox in Safari.', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604.1'")
            (library / 'portrait.py').write_text(''.join([old for old, _ in payload.SCREEN] + [old for n, old, _ in payload.BACK if n == 'portrait.py']))
            (library / 'tablet.py').write_text(''.join(old for old, _ in payload.TABLET))
            service.write_text("if not System.Platform.IOS: '!System.Platform.IOS'" + ''.join(old for n, old, _ in changes if n == 'service.py'))
            brand = Path(home) / 'base/scripts/build_customized_ipa.py'
            brand.parent.mkdir()
            brand.write_text("root.set('name','Kodi iOS Reimagined')")
            sys.path.insert(0, str(Path(payload.ROOT) / 'migration/android'))
            import words
            for code in ('en_gb',) + words.CODES:
                strings = Path(home) / 'base' / words.FOLDER / ('resource.language.' + code) / 'strings.po'
                strings.parent.mkdir(parents=True)
                strings.write_text('')
            table = Path(home) / 'base/scripts/phone_strings.json'
            table.parent.mkdir(parents=True, exist_ok=True)
            table.write_bytes((payload.ROOT / 'scripts/phone_strings.json').read_bytes())      # the real one: four of its rows must be there
            with mock.patch.object(payload, '_sentences', return_value=[]):         # these are pieces of code, not files Python can read
                changed = payload.android_copy(Path(home) / 'base', Path(home) / 'copy')
            self.assertIn("'Kodi Reimagined'", (Path(home) / 'copy/scripts/build_customized_ipa.py').read_text())
            self.assertEqual(changed, {'migration/bundled-bootstrap/service.py': 2})
            self.assertIn('System.Platform.IOS', service.read_text())
            self.assertEqual((Path(home) / 'copy/migration/bundled-bootstrap/service.py').read_text(),
                             "if not System.Platform.Android: '!System.Platform.Android'" + ''.join(new for n, _, new in changes if n == 'service.py'))

            copied = Path(home) / 'copy/migration/bundled-bootstrap/resources/lib'
            self.assertNotIn('2090', (copied / 'portrait.py').read_text())
            self.assertEqual((copied / 'words.py').read_text(),
                             "'Plays on this phone', 'Opens TorBox in your browser.', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Safari/604.1'")
            self.assertEqual((copied.parents[1] / 'live.py').read_text(), ''.join(new for _, new in payload.CHANNEL))
            for name, _, new in changes:
                self.assertIn(new, (copied.parents[1] / name).read_text(encoding='utf-8'))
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
        with tempfile.TemporaryDirectory() as home, mock.patch.object(android_files, 'DOWNLOADS', Path(home).as_posix()):      # a phone's paths use /
            folder = android_files.shared('Kodi Logs')
            self.assertEqual((folder, list(folder.iterdir())), (Path(home) / 'Kodi Logs', []))
            self.assertEqual(android_files.where((folder / 'a.log').as_posix()), 'It is in your Download folder, under Kodi Logs.')
            (Path(home) / 'file').write_text('')
            self.assertIsNone(android_files.shared('file'))          # no way to write there: the app keeps its own folder
        self.assertIn('/own/Kodi Logs', android_files.where('/own/Kodi Logs/a.log'))

    def test_import_and_export_use_the_download_folder(self):
        import android_files
        with tempfile.TemporaryDirectory() as home, mock.patch.object(android_files, 'DOWNLOADS', Path(home).as_posix()):
            home = Path(home).as_posix()
            dialog = mock.Mock()
            for answer, chosen in ((home + '/', ''), ('', ''), (home + '/list.json', home + '/list.json'), ('/storage/emulated/0/Documents/a.json', '/storage/emulated/0/Documents/a.json')):
                dialog.browse.return_value = answer
                self.assertEqual(android_files.pick(dialog, 'Import', '.json'), chosen)
            self.assertEqual(dialog.browse.call_args.args, (1, 'Import', 'files', '.json', False, False, home + '/'))
            self.assertEqual(android_files.export_folder(dialog, 'Export'), home)
            dialog.ok.assert_not_called()
            with mock.patch.object(android_files, 'shared', return_value=None):
                self.assertEqual(android_files.export_folder(dialog, 'Export'), '')
            dialog.ok.assert_called_once()

    @unittest.skipIf(host_limits.PC, 'Android paths (/ separators); runs on GitHub')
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

    def test_a_tv_is_told_when_a_site_wants_headers(self):
        sys.path.insert(0, str(rig.ROOT / 'migration/android/bootstrap'))
        import android_tv
        import http.server
        import threading
        import urllib.error
        import urllib.request
        asked = []

        class Site(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                asked.append((self.path, self.headers.get('Referer')))
                locked = self.path.startswith('/locked') and not self.headers.get('Referer')
                kind, body = {'/open.mkv': ('video/x-matroska', b'film'), '/list.m3u8': ('application/vnd.apple.mpegurl', b'#EXTM3U\nlocked/piece.ts\n'),
                              '/open.m3u8': ('application/vnd.apple.mpegurl', b'#EXTM3U\nq/one.m3u8\n'), '/q/one.m3u8': ('application/vnd.apple.mpegurl', b'#EXTM3U\nopen.mkv\n'),
                              '/q/open.mkv': ('video/mp2t', b'piece'), '/wall': ('text/html; charset=utf-8', b'<html>')}.get(self.path, ('video/mp4', b'x'))
                self.send_response(403 if locked else {'/gone': 404, '/busy': 503}.get(self.path, 200))
                self.send_header('Content-Type', kind)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        site = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        base = 'http://127.0.0.1:%d' % site.server_port
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        headers = '|Referer=https%3A%2F%2Fsite.example%2F&User-Agent=phone'

        def refused(path, tail=headers, channel='', through=opener):
            return android_tv.refused(base + path + tail, base + path, channel, through)

        def slow(request, timeout):
            raise TimeoutError('timed out')

        def offline(request, timeout):
            raise urllib.error.URLError('no connection')
        self.assertFalse(refused('/locked.mkv', ''))            # no headers: the TV gets what the phone gets, nothing is asked
        self.assertEqual(asked, [])
        for path in ('/locked.mkv', '/gone', '/wall', '/list.m3u8'):      # 403, 404, a web page, an open list with closed pieces
            self.assertEqual(refused(path), android_tv.SITE_ONLY, path)
        self.assertEqual(refused('/busy'), android_tv.NO_ANSWER)        # a server's bad moment is not a refusal
        for through in (slow, offline):
            self.assertEqual(refused('/open.mkv', through=through), android_tv.NO_ANSWER)
        self.assertFalse(refused('/open.mkv'))                  # headers Kodi sends that the site does not need
        self.assertFalse(refused('/open.m3u8'))
        self.assertEqual({referer for _, referer in asked}, {None})      # asked as a TV asks
        copy = base + '/copy.m3u8'
        self.assertTrue(android_tv.refused(copy, base + '/locked.mkv', copy + '\n' + base + '/locked.mkv' + headers, opener))     # a Live channel's own headers
        self.assertFalse(android_tv.refused(copy, base + '/open.mkv', copy + '\n' + base + '/open.mkv', opener))

    @unittest.skipIf(host_limits.PC, 'Linux connect codes and a second loopback address, as on Android; runs on GitHub')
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
            (Path(home) / 'a.m3u8').write_bytes(b'#EXTM3U\n')      # as written on a phone: Windows would add CR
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

    def test_androids_own_window_is_closed_but_not_one_about_kodi(self):
        tree = b'<node resource-id="android:id/aerr_close" bounds="[60,1100][1020,1240]" /><node resource-id="android:id/aerr_wait" bounds="[60,1240][1020,1380]" />'
        windows, taps = [b'Window{1 u0 Application Not Responding: com.android.systemui}', b'Window{2 u0 org.xbmc.kodi/.Main}'], []

        def adb(*args, **_):
            if args[1] == 'dumpsys':
                return windows[min(len(taps), 1)]
            if args[1] == 'input':
                taps.append(args[3:])
            return tree if args[1] == 'cat' else b''
        result = {}
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig.time, 'sleep'):
            self.assertTrue(rig.no_boxes(result))
            self.assertEqual((taps, result), ([(540, 1310)], {'boxes_closed': ['com.android.systemui']}))
            taps.clear()
            tree = b''                      # nothing readable: never a blind tap, and it says that the window is still there
            self.assertFalse(rig.no_boxes(result))
            self.assertEqual(taps, [])
            windows[0] = b'Window{1 u0 Application Not Responding: org.xbmc.kodi}'
            with self.assertRaises(RuntimeError):
                rig.no_boxes(result)

    def test_it_waits_until_android_is_calm_and_sees_our_own_app_hang(self):
        log, clock = b'E ActivityManager: ANR in com.android.phone\nE ActivityManager: ANR in org.xbmc.kodi (org.xbmc.kodi/.Main)\n', [0]

        def sleep(seconds):
            clock[0] += seconds
        def adb(*_, **__):
            return log * (1 + min(clock[0], 60) // 20)        # still hanging for the first minute
        result = {}
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig.time, 'sleep', sleep), mock.patch.object(rig.time, 'monotonic', lambda: clock[0]):
            rig.calm(result)
            self.assertEqual(result, {'calm_after_seconds': 105, 'calm': True})
            self.assertEqual(rig.not_answering()[:2], ['com.android.phone', 'org.xbmc.kodi'])

    def test_every_way_kodi_says_the_decoder_is_gone(self):
        log = b"""error <general>: CDVDVideoCodecAndroidMediaCodec::AddData: getInputBuffer failed
error <general>: CDVDVideoCodecAndroidMediaCodec:GetOutputPicture dequeueOutputBuffer failed
debug <general>: CDVDVideoCodecAndroidMediaCodec::AddData current state (2)
error <general>: CMediaCodecVideoBuffer::ReleaseOutputBuffer error in render(true)"""
        with mock.patch.object(rig, 'adb', lambda *_, **__: log):
            self.assertEqual(rig.said(rig.DECODER), 2)
            self.assertEqual(rig.said(b'current state'), 1)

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

    def test_androids_question_about_notices_is_built_in(self):
        """The library's ReimaginedNotices, laid over what the installer's lines made of Kodi's two files (a made-up piece of each: Kodi's source is only on the build machine)."""
        import android_ask
        import patch_source
        files = {'xbmc/platform/android/activity/CMakeLists.txt': '            AndroidKey.cpp\n\n            AndroidKey.h\n',
                 'xbmc/interfaces/builtins/AndroidBuiltins.cpp': '#include "messaging/ApplicationMessenger.h"\n// Note: For new Texts with comma add\n  return {{"startandroidactivity",\n'}
        for name, old, new in patch_source.EDITS:
            if name in files and ('Reimagined' in new or 'Keyboard' in new or 'AndroidInstall' in new or 'AndroidAsk' in new):
                self.assertEqual(files[name].count(old), 1, old)
                files[name] = files[name].replace(old, new)
        places, commands = files.values()
        for name in android_ask.FILES:
            self.assertEqual(places.count(' %s\n' % name), 1, name)
        for words in ('#include "platform/android/activity/AndroidAsk.h"', 'REIMAGINED::AskForNotices();', '{"reimaginednotices", {', '{"reimaginedinstall", {', '{"startandroidactivity",'):
            self.assertEqual(commands.count(words), 1, words)
        code = android_ask.FILES['AndroidAsk.cpp']
        self.assertEqual(code.count('android.permission.'), 1)      # this one and no other
        self.assertIn('"%s"' % rig.NOTICE_PERMISSION, code)
        self.assertIn('runNativeOnUiThread(OnAndroidsThread, nullptr)', code)
        self.assertEqual(code.count('{') - code.count('}'), 0)
        self.assertNotIn('CJNIContext::getContext', code)
        self.assertIn('**android_ask.FILES', Path(patch_source.__file__).read_text(encoding='utf-8'))

    def test_the_arrow_of_live_edit_goes_back_once(self):
        old, new = next((old, new) for name, old, new in payload.FIXES if name == 'live_edit.py')
        self.assertIn('self.back()', old)
        self.assertNotIn('self.back()', new)                               # its Close button already arrives as Back (AND-18)

    def test_the_rig_reads_the_apps_own_words_for_an_extra_tap(self):
        text = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        self.assertIn(rig.TAP_IGNORED.decode(), text)                       # the words changed, and the rig called three good taps a fault (run 52594877960)

    def test_home_between_two_pages_is_not_home_yet(self):
        with mock.patch.object(rig.time, 'sleep'), mock.patch.object(rig, 'home_within', return_value=True):
            for later in (True, False):
                with mock.patch.object(rig, 'on_home', return_value=later):
                    self.assertIs(rig.home_stays(8), later)

    def test_faults_found_with_our_own_kodi_stay_fixed(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('patch_source', rig.ROOT / 'migration/android/kodi/patch_source.py')
        source = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(source)
        new = lambda name: ''.join(after for path, _, after in source.EDITS if path.endswith(name))
        self.assertIn('GetSDKVersion() == 30', new('activity/XBMCApp.cpp'))              # Android 11's buttons stay away from the tab bar
        self.assertIn('folder.st_mtime == file.st_mtime', new('activity/XBMCApp.cpp'))    # Kodi waits for its files
        self.assertIn('Dispose();\n        const bool opened = Open(again', new('DVDDemuxFFmpeg.cpp'))    # FFmpeg never checks one opened stream twice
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
            module = {'tree_digest': lambda root: 'own', 'copy_verified': lambda *a: 'own', 'packaged_reader': None}
            skin.use(module)
            with mock.patch.dict('os.environ', {'KODI_ANDROID_APK': str(home / 'base.apk')}):
                self.assertEqual(module['tree_digest'](unpacked), expected)
                self.assertEqual(module['copy_verified'](unpacked, home / 'copy'), expected)
                self.assertEqual(module['tree_digest'](home / 'copy'), 'own')
            self.assertEqual({p.relative_to(home / 'copy').as_posix(): p.read_bytes() for p in (home / 'copy').rglob('*') if p.is_file()}, files)

    @unittest.skipIf(host_limits.PC, 'Windows has no extended file attributes; runs on GitHub')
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

    def test_a_tap_on_a_continue_watching_name(self):
        self.assertNotIn('Portrait.Tab,home,', (rig.ROOT / 'scripts/android_rig.py').read_text(encoding='utf-8'))     # Home is the empty value: 'home' hid every page (run 52634614674)
        text = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        for used in ('SIDE=54 ', 'CARD=(640,360);GAP=26', '\nHERO=1420', 'def row(index,widget,last'):       # the tap's place comes from these
            self.assertIn(used, text)
        for playing, home, items, said in ((None, False, '2', 'opened its page'), (None, True, '2', 'stayed on Home'), (1, False, '2', 'PLAYS instead'), (None, False, '0', 'not tried')):
            taps, labels = [], {'Container(5001).NumItems': items, 'System.CurrentControlID': '5001', 'System.CurrentWindow': 'Home', 'Container.FolderPath': 'x', 'System.ScreenHeight': '2204'}
            with tempfile.TemporaryDirectory() as temp, mock.patch.object(rig, 'HOME', Path(temp)), mock.patch.object(rig, 'adb'), mock.patch.object(rig, 'builtins'), \
                    mock.patch.object(rig, 'shot'), mock.patch.object(rig.time, 'sleep'), mock.patch.object(rig, 'on_home', lambda: True), \
                    mock.patch.object(rig, 'rpc', lambda *_: labels), mock.patch.object(rig, 'video', lambda: playing), \
                    mock.patch.object(rig, 'home_within', lambda *_: not home), mock.patch.object(rig, 'tap', lambda size, x, y: taps.append((round(x * size[0]), round(y * size[1])))):
                out = rig.names(None, (1080, 2340))
            self.assertEqual({value.split(':')[0] for value in out.values()}, {said})
            self.assertEqual(taps, [(254, 2090), (870, 2090)] if items == '2' else [])

    def test_dry_sound_in_a_playlist_reads_on_without_a_seek(self):
        import patch_source
        edits = [(before, after) for path, before, after in patch_source.EDITS if path.endswith('/VideoPlayer.cpp')]
        before, after = next(pair for pair in edits if 'PlayerSeek' in pair[0])
        self.assertIn('m_messenger.Put', before.split('FlushBuffers')[1])
        playlist, other = after.split('else\n')
        self.assertIn('reader->IsPlaylist()', playlist)
        self.assertNotIn('m_messenger.Put', playlist)          # with the seek the ad was thrown away to its end (run 52616318600)
        self.assertIn('m_messenger.Put', other)                 # a film in one file still seeks
        self.assertIn('FlushBuffers(DVD_NOPTS_VALUE, true, true);', playlist)
        self.assertIn(rig.READS_ON.decode(), playlist)          # the rig waits for this very line

    def late(self, ends=False, reads_on=True):
        state, signals = {'t': 1.0, 'dry': 0, 'on': 0, 'open': True}, []

        def adb(*args, **_):
            line = args[1] if len(args) > 1 else ''
            if 'pgrep' in line:
                return b'77\n'
            if line.startswith('kill'):
                signals.append(line)
                if 'STOP' in line:
                    state.update(dry=1, on=int(reads_on), open=not ends)
            return b''

        def sleep(seconds):
            state['t'] += seconds
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig, 'builtins'), mock.patch.object(rig, 'shot'), \
                mock.patch.object(rig, 'said', lambda words: state['on'] if words == rig.READS_ON else state['dry']), \
                mock.patch.object(rig, 'video', lambda: 1 if state['open'] else None), mock.patch.object(rig, 'seconds_in', lambda _: state['t']), \
                mock.patch.object(rig.time, 'sleep', sleep):
            answer = rig.late_picture(None, lambda: None)
        self.assertEqual(signals, ['kill -STOP 77', 'kill -CONT 77'])       # the decoder always goes on again
        return answer

    def test_a_late_picture_before_an_ad(self):
        self.assertIs(self.late(), True)
        self.assertEqual(self.late(ends=True), 'STILL ends the channel')
        self.assertIn('not tried', self.late(reads_on=False))      # a fast emulator that never came there proves nothing

    def test_the_timer_of_the_skin_settings_is_restarted_by_one_thread_at_a_time(self):
        """Kodi 21.3's own lines (xbmc/addons/Skin.cpp): two threads in TriggerSave closed the iPhone app in some first starts."""
        import patch_source
        text = """#include "threads/Timer.h"
#include <charconv>
#include <memory>
class CSkinSettingUpdateHandler : private ITimerCallback
{
private:
  CAddon &m_addon;
  CTimer m_timer;
};
void CSkinSettingUpdateHandler::OnTimeout()
{
  m_addon.SaveSettings();
}

void CSkinSettingUpdateHandler::TriggerSave()
{
  if (m_timer.IsRunning())
    m_timer.Restart();
  else
    m_timer.Start(DELAY);
}
"""
        used = 0
        for path, old, new in patch_source.EDITS:
            if path == 'xbmc/addons/Skin.cpp' and text.count(old) == 1:
                text, used = text.replace(old, new), used + 1
        self.assertEqual(used, 4)
        self.assertIn('TriggerSave()\n{\n  std::unique_lock<CCriticalSection> lock(m_triggerSection);\n  if (m_timer.IsRunning())', text)      # before the first look at the timer
        self.assertLess(text.index('CCriticalSection m_triggerSection;'), text.index('CTimer m_timer;'))      # so the timer ends before its lock does
        self.assertEqual(text.count('lock(m_triggerSection)'), 1)      # not in OnTimeout: the timer's own thread must never wait for it
        for name in ('"threads/CriticalSection.h"', '<mutex>'):
            self.assertEqual(text.count('#include ' + name), 1)

    def test_a_pinch_counts_for_every_video(self):
        import patch_source
        new = lambda name: ''.join(after for path, _, after in patch_source.EDITS if path.endswith(name))
        self.assertIn('WINDOW_DIALOG_VIDEO_OSD', new('InputManager.cpp'))
        self.assertIn('return pinched;', new('InputManager.cpp'))          # a pinch is never taken for a two-finger swipe, which means Back
        self.assertIn('vs.m_ViewMode = all.m_ViewMode;', new('ApplicationPlayerCallback.cpp'))
        self.assertIn('OnTouchUpdate', new('GenericTouchPinchDetector.h'))                  # the second finger counts too
        self.assertIn('pointer = 1;', new('GenericTouchInputHandler.cpp'))                  # also while the first one rests

    def test_only_the_emulators_asked_for_run(self):
        """A round costs hundreds of minutes in a private repository: a push alone starts no emulator (2026-12-28)."""
        import android_round
        jobs = [{'name': name} for name in ('a-pages', 'a-play', 'b-play')]
        for only, message, wanted in (('', 'A fix', []), ('', 'A fix\n\nEmulators: b-play, a-pages\n', ['a-pages', 'b-play']), ('a-play', 'Emulators: b-play', ['a-play']),
                                      ('all', '', ['a-pages', 'a-play', 'b-play']), ('', 'About Emulators: all of them', []), ('', None, [])):
            self.assertEqual([job['name'] for job in android_round.chosen(jobs, only, message)], wanted)
        with self.assertRaises(SystemExit):
            android_round.chosen(jobs, 'a-plya')
        text = (rig.ROOT / '.github/workflows/android-rig.yml').read_text(encoding='utf-8')
        self.assertIn('cancel-in-progress: false', text)
        self.assertIn("if: needs.jobs.outputs.list != '[]'", text)
        self.assertEqual(text.count('fail-on-cache-miss: true'), 2)

    def test_the_finished_app_is_used_again_only_while_it_is_the_same(self):
        import android_round
        line = '100644 blob %s\t%s'
        base = [line % ('1', name) for name in ('scripts/android_payload.py', 'migration/bundled-bootstrap/service.py', 'docs/iphone-import.md', 'migration/android/foundation.json')]
        first = android_round.key('\n'.join(base))
        for name in ('scripts/android_rig.py', 'scripts/test_android_tv.py', '.github/workflows/android-rig.yml', 'migration/android/probe/probe.py', 'docs/ISSUES.md'):
            self.assertEqual(android_round.key('\n'.join(base + [line % ('2', name)])), first, name)
        for at in range(len(base)):
            self.assertNotEqual(android_round.key('\n'.join(base[:at] + [base[at].replace('blob 1', 'blob 2')] + base[at + 1:])), first, base[at])

    def test_the_workflows_use_the_shared_app_of_their_own_branch(self):
        for name in ('android-rig.yml', 'android-kodi.yml'):
            text = (rig.ROOT / '.github/workflows' / name).read_text(encoding='utf-8')
            self.assertNotIn('path: base', text)
            self.assertNotIn('--source base', text)

    def test_the_library_build_hands_python_no_name_of_ours(self):
        """Python's configure takes LIBRARY from the environment as the name of its own file: the public run 53062565628 then had no rule for libpython3.11.a."""
        for name in ('migration/android/public-build/android-library-and-app.yml', '.github/workflows/android-kodi.yml'):
            self.assertNotRegex((rig.ROOT / name).read_text(encoding='utf-8'), r'(?m)^ *LIBRARY:', name)
        build = (rig.ROOT / 'migration/android/kodi/build-kodi-android.sh').read_text(encoding='utf-8')
        self.assertLess(build.index('\nunset LIBRARY'), build.index('./configure'))

    def test_the_private_test_app_is_made_from_the_chosen_branch_alone(self):
        """Prepared for the private repository. The version for 1.1 always laid the app over the old shared code 0f9c46fe."""
        text = (rig.ROOT / 'migration/android/private-build/android-test-build.yml').read_text(encoding='utf-8')
        steps = text[text.index('jobs:'):]
        self.assertEqual((steps.count('actions/checkout@'), 'base' in steps.replace('base64', ''), '0f9c46fe' in steps), (1, False, False))
        self.assertNotIn('  push:', text)          # by hand only
        self.assertIn('github.event.repository.private', steps)
        packing = steps[steps.index("The app's files"):steps.index('Which Kodi library')]
        self.assertIn('GH_TOKEN: ${{ github.token }}', packing)      # provider_addons.fetch takes two parts from our own release with gh
        # The app's own number is the release's: with the run's number it would offer its own version as an update for ever (android_updates.newest).
        self.assertIn('KODI_IOS_BUILD: ${{ inputs.number }}', packing)
        self.assertIn('/service.kodi.ios.bootstrap/build.json', packing)
        self.assertLess(steps.index('Has the app its number?'), steps.index('actions/checkout@'))
        rig_steps = (rig.ROOT / '.github/workflows/android-rig.yml').read_text(encoding='utf-8')
        self.assertIn('GH_TOKEN: ${{ github.token }}', rig_steps[rig_steps.index('  prepare:'):rig_steps.index('  emulator:')])
        names = steps[steps.index('for name in ') + 12:steps.index('; do python3 -B scripts/test_android_')].split()
        self.assertEqual(sorted(names), sorted(p.stem[len('test_android_'):] for p in (rig.ROOT / 'scripts').glob('test_android_*.py')))


class LastRound(unittest.TestCase):
    """What was open before the beta: each step with a made-up phone, and the real server of the rig behind it."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.now, self.does = Path(folder.name), 0.0, []
        self.labels, self.true, self.logged, self.playing, self.home = {}, set(), b'', False, True

    def patched(self, **more):
        clock = mock.Mock(monotonic=lambda: self.now, sleep=lambda seconds: setattr(self, 'now', self.now + seconds))
        kept = dict(time=clock, rpc=self.rpc, builtins=self.builtins, adb=self.adb, shot=lambda *_: None, video=lambda: 1 if self.playing else None, seconds_in=lambda _: 9.0,
                    said=self.logged_times, true_in_kodi=lambda what: what in self.true, home_within=lambda seconds, want=True: self.home == want, on_home=lambda: self.home,
                    to_front=lambda *_: True, on_screen=lambda: rig.PACKAGE, close_kodi=lambda *_: None, start=lambda *_, **__: None, add_text=lambda *_: None)
        return mock.patch.multiple(rig, **dict(kept, **more))

    def logged_times(self, words):
        return self.logged.count(words)

    def adb(self, *args, **_):
        return b''

    def builtins(self, *commands):
        self.does += commands

    def rpc(self, method, params=None):
        self.does.append(method)
        if method == 'XBMC.GetInfoLabels':
            return {label: self.labels.get(label, '') for label in params['labels']}
        return {}

    def test_a_film_goes_to_the_tv_without_its_subtitle(self):
        import urllib.request
        for fault in ('', 'nothing sent', 'nothing said'):
            self.playing, self.logged, self.labels = True, b'', {'Window.Property(tv.2.name)': 'Rig TV'}
            self.true.add('Control.HasFocus(9602)')

            def rpc(method, params=None):
                if method == 'Player.GetProperties':
                    return {'subtitleenabled': True, 'currentsubtitle': {'index': 0, 'language': 'eng'}}
                if method == 'Input.Select':
                    self.logged = b'' if fault == 'nothing said' else b'Play on TV: subtitle for roku: stays here (inside the film)'
                    if fault != 'nothing sent':
                        urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:%d/launch/782875?u=http%%3A%%2F%%2F10.0.2.2%%3A5%%2Fsubtitle.mp4' % self.port, data=b'', method='POST'), timeout=5).close()
                        self.playing = False
                return LastRound.rpc(self, method, params)
            real = rig.http.server.ThreadingHTTPServer

            def made(address, handler):      # the port of a real Roku may be taken here
                server = real(('127.0.0.1', 0), handler)
                self.port = server.server_port
                return server
            with self.patched(rpc=rpc), mock.patch.object(rig.http.server, 'ThreadingHTTPServer', made):
                out = rig.tv_without_the_subtitle(self.folder, {}, 5)
            red = {what for what, went in out.items() if went is not True}
            self.assertEqual(red, {'': set(), 'nothing sent': {'the film goes to the TV all the same', 'the phone stops'}, 'nothing said': {'the subtitle stays behind, and that is said'}}[fault])

    def test_a_tablet_s_pages(self):
        for drawn, turned, red in ((b'pages drawn 2150 x 3440 in 9.1 s', False, []), (b'pages drawn 1080 x 2090 in 9.1 s', False, ['the pages are as wide as the tablet: STILL not 2150']),
                                   (b'pages drawn 2150 x 3440 in 9.1 s', True, ['film is upright: STILL sideways'])):
            result, pictures, sides = {}, [], []
            self.labels = {'Container.FolderPath': 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_type=tv&tmdb_id=1396&then=info=search', 'Container.NumItems': '3'}

            def adb(*args, **_):
                if args[-1].startswith('ls '):      # the package has sideways pages, or not
                    return b'' if turned else b'Home.xml'
                return b'Physical density: 320\nOverride density: 240\n' if 'density' in args else drawn

            def builtins(*commands):
                self.does += commands
                self.home = commands[-1] == 'ActivateWindow(home)'

            def shot(_, name):
                pictures.append(name)
                return [1920, 1200] if turned and name == 'tablet-film.png' else [1200, 1920]
            with self.patched(adb=adb, builtins=builtins, shot=shot, debrid=lambda *_: None, series=lambda *_: {}, sideways=lambda *_: sides.append(1) or {}, turned_on_a_list=lambda *_: {}, serve=lambda _: mock.Mock(server_port=5)):
                rig.tablet(self.folder, result, (1200, 1920), 'clips')
            self.assertEqual(result['failed'], ['tablet, ' + what for what in red])
            self.assertEqual((result['tablet_say']['dp'], len(pictures)), (800, len(rig.TABLET_PAGES) + 3))
            self.assertEqual((result['tablet_say']['has sideways pages'], len(sides)), (not turned, int(not turned)))
            at = self.does.index(rig.found_films('Big Buck Bunny'))      # the film opens as its poster opens it, never by TMDb Helper's own page
            self.assertIn('Action(Info)', self.does[at:])
            self.assertFalse([one for one in self.does if 'call_auto' in one])

    def test_a_tablet_turned_on_its_side_and_back(self):
        for follows, fault, red in ((True, '', set()), (True, 'seasons', {'five seasons are counted'}), (True, 'sports', {'sports has no fault'}), (True, 'film', {'a film plays'}), (True, 'stop', {'Stop ends the film'}), (True, 'tabs', {'a tap opens movies', 'a tap opens tv'}), (True, 'list', {'the show is open'}), (True, 'empty', {'tv is really open', 'tv, tapped on Library'}), (False, '', {'the pages follow the turn', 'the pages follow it back'})):
            state, log = {'side': False, 'page': ''}, []

            def adb(*args, **_):
                if 'user_rotation' in args:
                    state['side'] = args[-1] == '1'
                    if follows:
                        log.append(rig.TURNED + (b'sideways' if state['side'] else b'upright'))
                return b''

            def builtins(*commands):
                if fault and any(c.endswith(',%s)' % fault) for c in commands):
                    log.append(rig.SCRIPT_FAULT)
                state['page'] = '' if 'ActivateWindow(home)' in commands else commands[-1]

            def tap(size, x, y):
                state['page'] = next((name for name, at in rig.SIDE_TABS.items() if at == (x, y) and fault != 'tabs'), state['page'])

            def rpc(_, params):
                name, = params['labels']
                if 'Absolute' in name:
                    season = int(re.search(r'e\((\d+)', name)[1]) + 1
                    return {name: str(season) if season <= (7 if fault == 'seasons' else 5) else ''}
                return {name: 'videodb://' if 'FolderPath' in name and fault == 'list' else state['page']}
            with self.patched(adb=adb, builtins=builtins, said=lambda words: sum(words in line for line in log), shot=lambda *_: [1920, 1200] if state['side'] and follows else [1200, 1920],
                              rpc=rpc, tap=tap, really_open=lambda name, *_: name != 'tv' or fault != 'empty' or 'STILL empty', video=lambda: None,
                              true_in_kodi=lambda asked: str(rig.FILM_ALONE) not in asked or fault == 'stop', played=mock.Mock(side_effect=RuntimeError('no video') if fault == 'film' else None)):
                found = rig.sideways(self.folder)
            self.assertEqual({what for what, went in found.items() if went is not True}, red)
        self.assertTrue({'settings-player', 'add-ons', 'home'} <= {page[0] for page in rig.SIDE_PAGES})

    def test_a_tablet_turned_while_a_list_is_open(self):
        for fault, red, again in (('', 0, None), ('loading', 1, 'it opens'), ('always', 2, 'STILL')):
            state, say = {'at': 0, 'page': '', 'bad': False, 'tries': 0}, {}

            def builtins(*commands):
                if 'info=popular' in commands[-1]:
                    state.update(page='movies', at=self.now, bad=False, tries=0)
                elif 'info=seasons' in commands[-1]:
                    state['tries'] += 1
                    state.update(page='movies' if state['bad'] and (fault == 'always' or state['tries'] == 1) else 'seasons')
                else:
                    state['page'] = ''

            def turn(to):
                state['bad'] = bool(to) and (fault == 'always' or fault == 'loading' and self.now - state['at'] < 3)
                return True

            def rpc(_, params):
                name, = params['labels']
                there = self.now - state['at'] >= 3
                return {name: {'Container.FolderPath': 'x?info=' + state['page'], 'Container.NumItems': '20' if there else '0', 'Container.Content': state['page'] if there else ''}[name]}
            with self.patched(builtins=builtins, turn_tablet=turn, rpc=rpc, part_lit=lambda *_: 9):
                found = rig.turned_on_a_list(self.folder, say)
            found = {what: went for what, went in found.items() if 'episodes' not in what}
            self.assertEqual((len(found), sum(went is not True for went in found.values())), (2, red), found)
            self.assertEqual(say['turned with the list still loading'].get('opened a second time', '').split(' not')[0] or None, again)
            self.assertEqual(say['turned with the list all there']['before the turn']['Content'], 'movies')

    def bar_picture(self, tab, sideways, colour=(79, 168, 255)):
        wide, high = (1920, 1200) if sideways else (1200, 1920)
        dots = bytearray(wide * high * 4)
        middle, tabs = rig.BAR['sideways' if sideways else 'upright']
        if tab:
            for y in range(round(middle * high) - 8, round(middle * high) + 8):
                for x in range(round(tabs[tab] * wide) - 20, round(tabs[tab] * wide) + 20):
                    dots[(y * wide + x) * 4:(y * wide + x) * 4 + 3] = bytes(colour)
        return struct.pack('<IIII', wide, high, 1, 0) + bytes(dots)

    def test_the_blue_tab(self):
        for sideways in (True, False):
            for tab in ('home', 'tv', 'search', None):
                self.assertEqual(rig.blue_tab(self.bar_picture(tab, sideways)), tab)
            self.assertIsNone(rig.blue_tab(self.bar_picture('home', sideways, (30, 90, 200))))        # a poster's blue

    def test_the_pretend_service_knows_the_film_and_the_episodes(self):
        import threading
        import urllib.parse
        import urllib.request
        made = {}
        exec(rig.SEARCH_ALL, made)
        server = rig.http.server.ThreadingHTTPServer(('127.0.0.1', 0), rig.AllDebrid)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def ask(path, **post):
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (server.server_port, path), urllib.parse.urlencode(post).encode() if post else None, timeout=5) as answer:
                return json.load(answer)['data']
        for request in ({'title': 'Big Buck Bunny'}, {'season': 1, 'episode': 1}, {'season': '1', 'episode': '6'}):
            _, (row,), _ = made['search_all'](request, cancel=None, timeout=0)
            self.assertEqual(len(row['torrent_hash']), 40)
            magnet, = ask('/v4/magnet/upload', **{'magnets[]': row['torrent_hash']})['magnets']
            self.assertEqual((magnet['hash'], str(ask('/v4.1/magnet/status?id=%s' % magnet['id'])['magnets']['id'])), (row['torrent_hash'], str(magnet['id'])))
            file, = ask('/v4/magnet/files', **{'id[]': magnet['id']})['magnets'][0]['files']
            self.assertEqual((file['n'], ask('/v4/link/unlock?' + urllib.parse.urlencode({'link': file['l']}))['filename']), (row['name'], row['name']))

    def test_the_page_is_back_after_stop(self):
        for fault, red in (('', set()), ('empty after', {'the same page is back, film'}), ('arrow', {'the arrow ends it, film', 'the arrow ends it, episode'}), ('another film', {'the same page is back, film'}),
                           ('no play', {'Play plays, film upright', 'Play plays, film', 'Play plays, episode'}), ('dead page', {'it answers a tap, film', 'it answers a tap, episode'}), ('real site', {'no real site is asked'}),
                           ('upright only', set())):
            state = {'page': '', 'plays': False, 'card': None, 'season': '1', 'films': 0, 'over': False, 'left': ''}

            def builtins(*asked):
                for one in asked:
                    if 'info=search' in one:
                        state.update(page='list', over=False)
                    elif one == 'Action(Info)' and state['page'] == 'list':
                        state['page'] = 'film'
                    elif 'info=seasons' in one:
                        state.update(page='show', season='1', over=False)
                    elif one == 'SetFocus(9821)':
                        state['next'] = 'IOSStreamQuality.xml'
                    elif one == 'SetFocus(9802)':
                        state['next'] = None

            def rpc(method, given=None):
                if method == 'Input.Select':
                    state['card'] = state['next']
                    state['plays'] = state['card'] is None
                elif method == 'Player.Stop':
                    state['plays'] = False
                elif method == 'XBMC.GetInfoLabels':
                    there = {'Container.FolderPath': {'show': 'x?tmdb_id=1396', 'list': 'x?info=search'}.get(state['page'], ''), 'Container.NumItems': '3', 'Container(60).NumItems': '7', 'Container(60).ListItemAbsolute(0).Season': state['season'],
                             'ListItem.Title': 'Another' if fault == 'another film' and state['over'] else 'Big Buck Bunny'}
                    return {name: there.get(name, '') for name in given['labels']}

            def tap(size, x, y):
                if (x, y) in ((.1, .5), rig.FIRST_EPISODE) and fault != 'no play' and not (fault == 'dead page' and state['over']):
                    state['card'] = 'IOSWatchGet.xml'
                    state['page'] = 'list' if state['page'] == 'film' else state['page']      # Kodi's own Play closes the film's page
                elif (x, y) == rig.FILM_BACK and fault != 'arrow':
                    state.update(plays=False, over=True)
                    if fault == 'empty after' and state['page'] == 'list':
                        state['page'] = ''
                elif (x, y) == rig.SEASON_TWO and fault != 'dead page':
                    state['season'] = '2'
            true = {'Window.IsActive(movieinformation)': lambda: state['page'] == 'film', 'Window.IsActive(%d)' % rig.CONTROLS: lambda: state['plays']}
            log = b'pages drawn 2150 x 3440 in 9 s\nown: find site=fixture found=1\n' + (b'own: find site=knaben found=2\n' if fault == 'real site' else b'')
            with self.patched(signed_in=lambda *_: mock.Mock(), add_text=lambda *_: None, favourites=lambda _, out, held, __: out.update({'Favourites ' + held: True}), builtins=builtins, rpc=rpc, tap=tap, video=lambda: 1 if state['plays'] else None, seconds_in=lambda _: 5, turn_tablet=lambda _: True, play_at=lambda: (.1, .5),
                              true_in_kodi=lambda asked: true[asked]() if asked in true else state["card"] is not None and state["card"] in asked, adb=lambda *args, **__: b'' if fault == 'upright only' and args[-1].startswith('ls ') else log, part_lit=lambda *_: 17,
                              below_the_bar=lambda: (20, 20, ''), shot=lambda *_: [1920, 1200]):
                result = {}
                out = rig.page_back(self.folder, result, 1)
            self.assertEqual({what for what, went in out.items() if went is not True}, red, (fault, out))
            if not fault:
                self.assertEqual((len(out), result['page_back_say']['film']['cards']), (16, ['IOSWatchGet.xml', 'IOSStreamQuality.xml']))
                self.assertEqual(result['page_back_say']['film']['on'], 'the list it was opened from')
                self.assertIs(result['page_back_say']['has sideways pages'], True)
            if fault == 'upright only':      # a package for phones: nothing is turned
                self.assertEqual(set(out), {'Play plays, film upright', 'Favourites upright', 'no real site is asked'})

    def test_play_is_found_in_the_picture(self):
        for wide, high, left, right, top, bottom, found in ((192, 120, 8, 31, 63, 69, 66 / 120), (192, 120, 8, 31, 70, 77, 73.5 / 120), (120, 192, 3, 44, 55, 62, 58.5 / 192), (120, 192, 3, 44, 55, 56, None)):
            dots = bytearray(bytes((30, 60, 90, 255)) * (wide * high))
            for y in range(top, bottom):
                dots[(y * wide + left) * 4:(y * wide + right) * 4] = b'\xff' * (right - left) * 4
            with self.patched(adb=lambda *_: struct.pack('<IIII', wide, high, 1, 0) + bytes(dots)):
                place = rig.play_at()
            if found is None:
                self.assertIsNone(place)
            else:
                self.assertAlmostEqual(place[1], found, delta=.01)

    def test_a_film_in_favourites(self):
        names = lambda way, *what: {'Favourites upright, %s: %s' % (way, one) for one in what}
        for fault, red in (('', set()), ('behind', names('tap', 'it is in front') | names('View Details', 'it is in front')), ('not back', names('tap', 'Favourites is back after Stop')),
                           ('no menu', names('View Details', 'holding it opens the menu')), ('no poster', names('tap', 'the film is on the page')),
                           ('no play', names('tap', 'the film plays', 'it is in front')), ('two menus', names('View Details', 'one Cancel closes the menu'))):
            state = {'top': '', 'plays': False, 'menus': 0, 'focus': ''}

            def builtins(*asked):
                if asked == ('RunScript(%s,favourites_page)' % rig.BOOT,):
                    state['top'] = rig.FAVOURITES_PAGE
                elif asked[0].startswith('SetFocus('):
                    state['focus'] = asked[0]

            def play(*_):
                if fault != 'no play':
                    state.update(plays=True, top=rig.FAVOURITES_PAGE if fault == 'behind' else 'fullscreenvideo')

            def adb(*args, **_):
                self.assertEqual(args[:3], ('shell', 'input', 'swipe'))
                self.assertEqual(args[3:5], args[5:7])      # held, not moved
                if fault != 'no menu':
                    state.update(top=rig.MENU, menus=2 if fault == 'two menus' else 1)

            def rpc(method, given=None):
                if method == 'Input.Select' and state['focus'] == 'SetFocus(%d)' % rig.MENU_CANCEL:
                    state['menus'] -= 1
                    state['top'] = rig.MENU if state['menus'] else rig.FAVOURITES_PAGE
                elif method == 'Input.Select':
                    state['top'] = 'movieinformation'
                elif method == 'Player.Stop':
                    state.update(plays=False, top='home' if fault == 'not back' else rig.FAVOURITES_PAGE)
            out = {}
            with self.patched(builtins=builtins, tap=play, press_play=play, adb=adb, rpc=rpc, video=lambda: 1, white_poster=lambda: None if fault == 'no poster' else (.2, .5), shot=lambda *_: [1200, 1920],
                              until_it_plays=lambda *_: (state['plays'], []), true_in_kodi=lambda asked: '(%s)' % state['top'] in asked):
                rig.favourites(self.folder, out, 'upright', lambda: state['top'] == 'movieinformation')
            self.assertEqual({what for what, went in out.items() if went is not True}, red, (fault, out))
            self.assertEqual(len(out), 8 if fault in ('', 'behind', 'two menus') else len(out))

    def test_the_white_poster_is_found(self):
        for top, bottom, found in ((60, 110, True), (60, 70, False)):
            dots = bytearray(bytes((28, 28, 30, 255)) * (120 * 192))
            for y in range(top, bottom):
                dots[(y * 120 + 5) * 4:(y * 120 + 40) * 4] = b'\xff' * 35 * 4
            with self.patched(adb=lambda *_: struct.pack('<IIII', 120, 192, 1, 0) + bytes(dots)):
                place = rig.white_poster()
            self.assertEqual(bool(place), found)
            if found:
                self.assertAlmostEqual(place[0], 22 / 120, delta=.04)
                self.assertAlmostEqual(place[1], 85 / 192, delta=.02)

    def test_the_favourites_file_and_the_menu_are_the_apps_own(self):
        pages = rig.ROOT / 'migration/bundled-bootstrap/pages'
        own = {}
        for file, names in (('favourites_import.py', ('FILE',)), ('choice_sheet.py', ('ROW0',))):
            text = (pages / file).read_text(encoding='utf-8')
            for name in names:
                own[name] = __import__('re').search(r"^(?:FILE = '([^']+)'|ROW0, [\w, ]+ = (\d+),)", text, __import__('re').M)
        self.assertTrue(rig.FAVOURITES_FILE.endswith('/' + own['FILE'][1]))
        self.assertEqual(rig.VIEW_DETAILS, int(own['ROW0'][2]) + 1)      # the second row, after Download
        self.assertIn('ROW0, LINK, CANCEL, DIM = 9811, 9830, %d,' % rig.MENU_CANCEL, (pages / 'choice_sheet.py').read_text(encoding='utf-8'))
        text = (pages / 'start/favourites_page.py').read_text(encoding='utf-8')
        self.assertLess(text.index("t('Download')"), text.index("t('View Details')"))

    def test_a_search_with_the_phones_keyboard(self):
        for fault, red in (('', set()), ('no keyboard', {'a tap on the box opens the keyboard', 'Android shows its keyboard'}), ('not read', {'its episodes are there within 10 s', 'the page has the words', 'shows are found', 'the first one is the show', 'what was found is still there'}),
                           ('wrong page', {'a tap opens the show'}), ('lost', {'what was found is still there'}),
                           ('no episodes', {'its episodes are there within 10 s'})):
            state = {'page': 'home', 'log': [], 'words': '', 'backs': 0}

            def tap(size, x, y):
                if y < .1:
                    state['page'] = 'search'
                elif (x, y) == rig.SEARCH_BOX and fault != 'no keyboard':
                    state['log'].append(b'Phone keyboard: open')
                elif (x, y) == rig.FIRST_SHOW:
                    state['page'] = 'show'

            def adb(*args, **_):
                if args[:3] == ('shell', 'input', 'text'):
                    state['words'] += args[3].replace('%s', ' ')
                elif args[-1] == 'KEYCODE_ENTER':
                    state['log'].append(b'Phone keyboard: confirmed')
                elif args[-1] == 'KEYCODE_BACK':
                    state.update(page='search', backs=1)
                return b'mInputShown=true' if state['log'] else b''

            def label(name):
                found = b'Phone keyboard: confirmed' in state['log'] and fault != 'not read'
                if 'NumItems' in name:
                    return '3' if found and not (fault == 'lost' and state['backs']) else '0'
                return {'Window(home).Property(Portrait.Search.Query)': state['words'] if found else '', 'Container.FolderPath': 'x?tmdb_id=%s' % ('7' if fault == 'wrong page' else '1396')}.get(
                    name, 'Breaking Bad' if found else '')
            with self.patched(tap=tap, adb=adb, rpc=lambda _, given: {name: label(name) for name in given['labels']}, said=lambda words: state['log'].count(words), turn_tablet=lambda _: True,
                              blue_tab=lambda _: state['page'] if state['page'] != 'show' else None, shot=lambda *_: [1920, 1200], part_lit=lambda *_: .3 if fault == 'no episodes' else 17, builtins=lambda *_: None, below_the_bar=lambda: (20, 20, '')):
                out = rig.typed_search(self.folder)
            self.assertEqual({what for what, went in out.items() if went is not True}, red, fault)

    def test_home_by_the_bar(self):
        """A press on Home that the screen does not follow is red, also when Kodi itself says Home."""
        for fault, red in (('', 0), ('stays', 1), ('late', 1)):
            state = {'wide': False, 'tab': 'home', 'since': 0, 'old': 'home', 'homes': 0}

            def tap(size, x, y):
                tab = 'tv' if x > .5 else 'home'
                state['homes'] += tab == 'home'
                bad = tab == 'home' and state['homes'] == 2
                state.update(old=state['tab'], tab=tab, since=self.now + (0 if not bad or not fault else 9 if fault == 'late' else 999))
            with self.patched(tap=tap, blue_tab=lambda _: state['tab'] if self.now >= state['since'] else state['old'], shot=lambda *_: [1200, 1920], turn_tablet=lambda _: True,
                              builtins=lambda *_: None):
                out = rig.home_by_bar(self.folder, 3)
            self.assertEqual(sum(went is not True for went in out.values()), red, (fault, out))
            say = json.loads((self.folder / 'bar.json').read_text())
            self.assertEqual(say['wrong ones came later'], {'': {}, 'stays': {'upright 1': 'for good'}, 'late': {'upright 1': True}}[fault])

    def test_a_page_counts_only_when_it_is_there_itself(self):
        """Run 53110472856 was green with Movies and TV empty, and with the film list in place of the show."""
        wide, high = 160, 100
        screen = lambda dot, extra=b'': struct.pack('<IIII', wide, high, 1, 0) + bytes(wide * 15 * 4) + extra + dot * (wide * 85 - len(extra) // 4)
        poster, text, black = bytes((200, 40, 40, 255)), bytes((200, 200, 200, 255)), bytes((0, 0, 0, 255))
        for name, file, picture, good in (('movies', 'Home.xml', screen(poster), True), ('movies', 'Home.xml', screen(black), False), ('movies', 'Home.xml', screen(text), False),
                                          ('settings', 'Settings.xml', screen(text), True), ('settings', 'Home.xml', screen(text), False), ('add-ons', 'Home.xml', screen(text), False),
                                          ('accounts', '/a/skin/tablet/IOSAccounts.xml', screen(text), True), ('add-ons', '/a/IOSWinAddons.xml', screen(text), True)):
            with self.patched(adb=lambda *_, **__: picture, blue_tab=lambda _: name if name == 'movies' else None):
                self.assertEqual(rig.really_open(name, lambda _: file, {}) is True, good, (name, file))
        for name, file, tab, says in (('home', 'Home.xml', 'tv', 'STILL tv on the screen'), ('home', 'Home.xml', None, 'STILL no tab on the screen'), ('show', 'MyVideoNav.xml', 'home', 'STILL home on the screen'),
                                      ('home', 'Home.xml', 'home', True), ('sports-leagues', 'IOSSportsL.xml', 'sports', True)):       # TV stood there under the name of Home, run 53125993406
            with self.patched(adb=lambda *_, **__: screen(poster), blue_tab=lambda _: tab):
                self.assertEqual(rig.really_open(name, lambda _: file, {}), says)
        with self.patched(adb=lambda *_, **__: screen(poster), blue_tab=lambda _: 'tv'):
            self.assertEqual(rig.really_open('tv', lambda name: '0' if name == 'Container(24000).NumItems' else 'Home.xml', {}), 'STILL no top picture')
        seen = {}
        with self.patched(adb=lambda *_, **__: screen(poster)):
            self.assertIs(rig.really_open('see-all', lambda _: 'MyVideoNav.xml', seen), True)
            self.assertIn('see-all', rig.really_open('show', lambda _: 'MyVideoNav.xml', seen))

    def test_a_turn_before_kodi_knows_the_folder(self):
        for turns, page, picture, good in ((True, True, [1920, 1200], True), (True, False, [1920, 1200], False), ('STILL not after 60 s', False, [1200, 1920], True),
                                           ('STILL not after 60 s', False, [1920, 1200], False)):
            say = {}
            with self.patched(turn_tablet=lambda to: turns, shot=lambda *_: picture, true_in_kodi=lambda _: page):
                self.assertEqual(rig.turned_at_once(self.folder, 'first', say) is True, good, (turns, page, picture))
            self.assertEqual(say['turned in the first start']["the tablet's Home"], page)

    def test_the_list_of_the_sideways_pages_is_the_apps_own(self):
        with mock.patch.object(sys, 'path', [str(shared_files.LIB)] + sys.path):
            if not (rig.ROOT / 'scripts/tablet_package.py').is_file():
                self.skipTest('this branch has no sideways pages')
            import skin_extras
        self.assertTrue(rig.OWN_LIST.endswith('skin.arctic.fuse.3/' + skin_extras.LIST))

    def test_the_update_page_with_a_made_up_newer_version(self):
        """The app's own checker reads the list, and the file has the checksum that the list names."""
        import urllib.request
        sys.path[:0] = [str(rig.ROOT / 'migration/android/bootstrap'), str(shared_files.LIB)]
        self.addCleanup(lambda: [sys.path.remove(str(path)) for path in (rig.ROOT / 'migration/android/bootstrap', shared_files.LIB)])
        import android_updates
        apk = self.folder / 'app.apk'
        with zipfile.ZipFile(apk, 'w') as made:
            made.writestr('AndroidManifest.xml', b'manifest')
        for ends, newer, closed in (('permission', True, False), ('permission', True, 'opens again'), ('permission', True, 'stays shut'), ('failed', True, False), ('done', True, False), ('failed', False, False)):
            self.home, self.does, self.labels, address, state, starts = True, [], {}, [], [], []
            say = lambda name, **more: state.__setitem__(slice(None), [name]) or self.labels.update({'Window.Property(up.%s)' % key: value for key, value in dict(more, state=name).items()})

            def builtins(*commands):
                self.does += commands
                if 'check_updates' in commands[0]:
                    self.home = False
                    found = android_updates.newest(json.load(urllib.request.urlopen(address[0], timeout=5)), 11 if newer else 10000)
                    if not found:
                        return say('current')
                    body = urllib.request.urlopen(found['asset']['browser_download_url'].replace('10.0.2.2', '127.0.0.1'), timeout=5).read()
                    self.assertEqual((len(body), rig.hashlib.sha256(body).hexdigest()), (found['size'], found['sha256']))
                    self.true.add('Control.HasFocus(9613)')
                    say('ready', title=found['name'] + ' is ready', notes=found['notes'])

            def rpc(method, params=None):
                if method == 'Input.Select':
                    say((ends if 'after' not in starts else 'failed') if state == ['ready'] else 'permission' if closed else 'failed')
                return LastRound.rpc(self, method, params)

            def adb(*args, **_):
                self.home = self.home or args[-1] == 'KEYCODE_BACK'
                return b'versionCode=1 lastUpdateTime=2' if 'dumpsys' in args else b''
            start = lambda *_: starts.append('after') or say('ready' if closed == 'opens again' else '')
            with self.patched(rpc=rpc, builtins=builtins, adb=adb, start=start, alive=lambda: not closed, add_text=lambda path, text: address.append(rig.re.search(r"'(.*?)'", text)[1].replace('10.0.2.2', '127.0.0.1'))):
                out = rig.update_page(self.folder, {}, apk)
            red = {what for what, went in out.items() if went is not True}
            self.assertEqual(red, {'the newer version is shown', 'with what is new'} if not newer else {'a file that is not ours is refused'} if ends == 'done' else
                             {'Android closed Kodi, and the page opens again by itself', 'a file that is not ours is refused'} if closed == 'stays shut' else set(), (ends, closed, out))

    def test_files_a_full_phone_threw_away(self):
        for fault in ('', 'not seen', 'not back'):
            gone, starts = set(), []
            self.logged = b''

            def adb(*args, **_):
                if args[1] == 'rm':
                    gone.add(args[-1])
                return b'' if args[-1].startswith('ls') and args[-1].split()[1] in gone else b'there'

            def start(result, name, *_):
                starts.append(name)
                if name == 'thrown-away' and fault != 'not seen':
                    self.logged = b'Android: files of the app are missing in its cache folder; the next start unpacks it anew'
                elif name == 'unpacked-again' and not fault:
                    gone.clear()
            with self.patched(adb=adb, start=start):
                out = rig.thrown_away(self.folder, {})
            self.assertEqual(starts, ['thrown-away', 'unpacked-again'])
            self.assertEqual({what for what, went in out.items() if went is not True},
                             {'': set(), 'not seen': {'the app sees it', 'the files are back'}, 'not back': {'the files are back'}}[fault])

    def test_words_of_apple_on_a_page(self):
        found = (b'/s/portrait/A.xml:<label>AirPlay to a TV\n/s/portrait/A.xml:<label>$INFO[Window(Home).Property(KodiIOS.AirPlay.On)]\n/s/portrait/B.xml:<label>Apple TV+ films\n'
                 b'/s/portrait/B.xml:<label2 fallback="1">This iPhone\n/s/portrait/IOSAirPlayCheck.xml:<label>AirPlay check\n')
        result = {}

        def builtins(*commands):
            self.home = len(commands) == 2
        with self.patched(adb=lambda *args, **_: found, builtins=builtins):
            out = rig.no_apple_words(self.folder, result)
        self.assertEqual(result['apple_words'], ['AirPlay to a TV', 'This iPhone'])
        self.assertEqual({went for went in out.values()}, {True})

    def test_a_film_of_a_series(self):
        with mock.patch.object(sys, 'path', [str(shared_files.LIB)] + sys.path):
            import portrait
        self.assertEqual(rig.COLLECTION, portrait.INFO_ID + [row[0] for row in portrait.INFO_ROWS].index('collection'))
        for films, red in (('4', {True}), ('', {'STILL 0'})):
            self.labels = {'Container(5104).NumItems': films}
            with self.patched():
                self.assertEqual(set(rig.series(self.folder, {}).values()), red)
        self.assertIn('SetFocus(5104)', self.does)

    def test_the_question_download_or_stream(self):
        for label, nothing, red in (("'Download'", '', set()), ("'Download \u2014 not available on Android yet'", '', {'Download is offered on Home', 'Download is offered over a film'}),
                                    ("'Download \u2014 not available on Android yet'", '1', {'Download is offered on Home', 'Download is offered over a film'})):
            self.logged, self.labels, self.playing = b'', {'Window(home).Property(KodiIOS.NoDownloadOne)': nothing}, True
            self.true |= {'Window.IsActive(IOSWatchGet.xml)', 'Window.IsActive(selectdialog)'}

            def rpc(method, params=None):
                if method == 'Input.Back':
                    self.logged += ("Kodi iOS watch: offered [%s, 'Stream']; picked -1\n" % label).encode()
                return LastRound.rpc(self, method, params)
            result = {}
            with self.patched(rpc=rpc):
                result['menu'] = rig.watch_menu(self.folder, result)
            self.assertEqual({what for what, went in result['menu'].items() if went is not True}, red)
            self.assertEqual(bool(rig.wrong(result, 'menu')), bool(red) and not nothing)
        # A first ask that gets lost stays red; the second one only tells what it was. The quiet Home is asked before any film.
        asked, result = [], {}
        with self.patched(builtins=lambda *commands: asked.extend(c for c in commands if 'ios_choose' in c), within=lambda _, check, *__: check(),
                          true_in_kodi=lambda what: 'IOSWatchGet' not in what or len(asked) > 1, adb=lambda *_, **__: b'log', shot=lambda *_: [1080, 2340]):
            self.assertEqual(rig.watch_calm(self.folder, {}), {'it opens on a quiet Home': 'STILL not'})
            del asked[:]
            menu = rig.watch_menu(self.folder, result)
        self.assertEqual((menu['it opens on Home'], menu['it opens on Home, asked again'], len(asked)), ('STILL not', True, 3))
        self.assertTrue((self.folder / 'kodi-watch-menu-calm.log').exists())
        self.assertTrue((self.folder / 'kodi-watch-menu-Home.log').exists())

    def test_the_picture_after_back(self):
        """A page that is gone and still seen counts; what the rig changes in the app is put back."""
        real = {path: (shared_files.LIB / path.rsplit('/', 1)[1]).read_bytes().replace(b'\r\n', b'\n') for path, _, _ in rig.LET_GO}
        self.assertIn(b'import xbmc\n', real[rig.LET_GO[1][0]])        # choice_sheet: the moment needs it
        dots = lambda dot: struct.pack('<IIII', 24, 24, 1, 0) + dot * 576
        for stays, red in (('never', 0), ('without', 3), ('always', 6)):
            files, open_pages, self.most = dict(real), [], 1

            def adb(*args, **_):
                if args[0] == 'exec-out':
                    kept = stays == 'always' or stays == 'without' and not any(b'sleep(300)' in files[path] for path in real)
                    return dots(b'page' if len(open_pages) == self.most or kept else b'base')
                return files.get(args[-1], b'')

            def builtins(*commands):
                for command in commands:
                    for page, opens in [rig.SHEET, *(pair for _, *pairs in rig.OVER for pair in pairs if pair)]:
                        if command == opens and page not in open_pages:
                            open_pages.append(page)
                            self.most = len(open_pages)
                    if command.startswith('Dialog.Close'):
                        del open_pages[:]

            def rpc(method, params=None):
                if method == 'Input.Back':
                    open_pages.pop()
                return {'Window.Property(xmlfile)': '/skin/portrait/' + (open_pages[-1] if open_pages else 'Home.xml')}
            with self.patched(adb=adb, builtins=builtins, rpc=rpc, on_home=lambda: not open_pages, put_file=files.__setitem__):
                found = rig.backs(self.folder, {}, 4)
            self.assertEqual((len(found), sum(went is not True for went in found.values())), (6, red), (stays, found))
            self.assertEqual({path: files[path] for path in real}, real)
        for after, old in ((b'welcome', ['welcome']), (b'home', [])):
            pictures, result = [b'welcome', after], {}
            with self.patched(adb=lambda *_, **__: pictures.pop(0), on_home=lambda: True):
                rig.leave(result, 'welcome', lambda: None)
            self.assertEqual(result.get('old_pictures', []), old)

    def test_an_old_page_with_a_new_bar_on_it_counts(self):
        """The iPad's picture: Home's bar over the closed page. Both pages are dark for a good part, and that alone must not count."""
        screen = lambda *rows: struct.pack('<IIII', 48, 120, 1, 0) + b''.join(dot * 48 * 12 for dot in rows)
        dark, home, page = b'\0\0\0\xff', b'home', b'page'
        before, left = screen(*[home] * 5, *[dark] * 5), screen(*[page] * 5, *[dark] * 5)
        self.assertEqual(rig.alike(before, left), .5)
        self.assertTrue(rig.still_there(left, before, left))
        self.assertTrue(rig.still_there(left, before, screen(*[page] * 5, *[dark] * 4, home)))
        self.assertFalse(rig.still_there(left, before, before))
        self.assertFalse(rig.still_there(left, before, screen(*[home] * 4, *[dark] * 6)))

    def test_the_welcome_page_by_hand_and_by_the_start(self):
        dots = lambda dot: struct.pack('<IIII', 24, 24, 1, 0) + dot * 576
        for fault, red in (('', set()), ('start', {'opened by the start'}), ('both', {'opened by hand', 'opened by the start'}), ('no page', {'opened by the start'})):
            state, result = {'open': False, 'starts': 0, 'left': 0}, {}

            def rpc(method, params=None):
                if method == 'Input.Back':
                    state.update(open=False, left=self.now)
                return {'Window.Property(xmlfile)': 'x/IOSWelcome.xml' if state['open'] else 'Home.xml'}

            def adb(*args, **_):
                old = (fault == 'both' or fault == 'start' and state['starts']) and state['left'] and self.now - state['left'] < 12
                return dots(b'page' if state['open'] or old else b'home')

            def start(*_, **__):
                state.update(starts=state['starts'] + 1, open=fault != 'no page')
            with self.patched(rpc=rpc, adb=adb, start=start, builtins=lambda *c: state.update(open='onboarding' in c[0]), put_file=lambda *_: None, on_home=lambda: not state['open']):
                found = rig.backs_welcome(self.folder, result, 4, 4)
            self.assertEqual({what for what, went in found.items() if went is not True}, red, (fault, found))
            self.assertEqual(any(result['backs_say']['opened by the start']), fault in ('start', 'both'))

    def test_the_middle_of_the_green_box(self):
        import struct
        width, height = 200, 400
        pixels = bytearray(b'\x00\x00\x00\xff' * (width * height))
        for x, y in [(x, y) for y in range(300, 341) for x in range(100, 181) if x in (100, 101, 180) or y in (300, 340)] + [(x, 20) for x in range(200)]:
            pixels[(y * width + x) * 4:(y * width + x) * 4 + 3] = bytes((47, 172, 78))
        self.assertEqual(rig.green_box(struct.pack('<IIII', width, height, 1, 0) + pixels), [140, 320])
        self.assertIsNone(rig.green_box(struct.pack('<IIII', width, height, 1, 0) + bytes(width * height * 4)))

    def test_the_pretend_service_knows_the_film_and_the_episodes(self):
        import threading
        import urllib.parse
        import urllib.request
        made = {}
        exec(rig.SEARCH_ALL, made)
        server = rig.http.server.ThreadingHTTPServer(('127.0.0.1', 0), rig.AllDebrid)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def ask(path, **post):
            with urllib.request.urlopen('http://127.0.0.1:%d%s' % (server.server_port, path), urllib.parse.urlencode(post).encode() if post else None, timeout=5) as answer:
                return json.load(answer)['data']
        for request in ({'title': 'Big Buck Bunny'}, {'season': 1, 'episode': 1}, {'season': '1', 'episode': '6'}):
            _, (row,), _ = made['search_all'](request, cancel=None, timeout=0)
            self.assertEqual(len(row['torrent_hash']), 40)
            magnet, = ask('/v4/magnet/upload', **{'magnets[]': row['torrent_hash']})['magnets']
            self.assertEqual((magnet['hash'], str(ask('/v4.1/magnet/status?id=%s' % magnet['id'])['magnets']['id'])), (row['torrent_hash'], str(magnet['id'])))
            file, = ask('/v4/magnet/files', **{'id[]': magnet['id']})['magnets'][0]['files']
            self.assertEqual((file['n'], ask('/v4/link/unlock?' + urllib.parse.urlencode({'link': file['l']}))['filename']), (row['name'], row['name']))

    def test_the_card_until_the_picture(self):
        """What the log must say of a card that leaves too early, as on the HOME PC (2027-01-01: 0.3 s without it, then Home for 1.3 s)."""
        def log(*lines):
            return ''.join('2027-01-01 %s T:5 %s\n' % line for line in lines).encode()
        card, film = '<general>: ------ Window %s (IOSStreamQuality.xml) ------', '<general>: ------ Window %s (VideoFullScreen.xml) ------'
        begin = (('08:00:00.000', card % 'Init'), ('08:00:09.000', 'Kodi iOS own: quality sheet answer=1080p [play +9 s]'))
        good = rig.card_moments(log(*begin, ('08:00:11.000', film % 'Init'), ('08:00:11.200', card % 'Deinit'), ('08:00:11.500', 'Kodi iOS open summary: 11.5 s to first frame')))
        self.assertEqual(good, {'film': 2.0, 'first picture said': 2.5, 'went away by itself': 0, 'bare': []})
        bad = rig.card_moments(log(*begin, ('08:00:10.000', card % 'Deinit'), ('08:00:10.300', card % 'Init'), ('08:00:10.700', card % 'Deinit'), ('08:00:12.000', film % 'Init')))
        self.assertEqual(bad['bare'], [[1.0, .3], [1.7, 1.3]])
        blink = rig.card_moments(log(*begin, ('08:00:10.950', card % 'Deinit'), ('08:00:11.000', film % 'Init')))
        self.assertEqual(blink['bare'], [])
        itself = rig.card_moments(log(*begin, ('08:00:10.000', 'Kodi iOS own: quality card: its window went away by itself (window Home)'), ('08:00:11.000', film % 'Init')))
        self.assertEqual(itself['went away by itself'], 1)
        midnight = rig.card_moments(log(('23:59:58.000', card % 'Init'), ('23:59:59.000', 'quality sheet answer=1080p'), ('00:00:01.000', film % 'Init')))
        self.assertEqual(midnight['film'], 2.0)
        self.assertEqual([rig.card_moments(log(*some)) for some in (begin, begin[:1], (begin[1], ('08:00:11.000', film % 'Init')))], [None] * 3)
        kept = (begin[0], ('08:00:01.000', 'Kodi iOS own: find: used the saved search (1 sources, 40 s old)'), ('08:00:01.100', 'Kodi iOS own: rank fit limit=10.0'),
                ('08:00:01.200', 'Kodi iOS own: quality kept for the season'))
        fine = (('08:00:05.000', film % 'Init'), ('08:00:05.100', card % 'Deinit'))
        for lines, tapped_lines, went in ((kept + fine, True, True), (kept + (('08:00:01.500', card % 'Deinit'), fine[0]), True, 'STILL no card for 3.50 s from 1.50 s on; it went away by itself 0 times'),
                                          (kept[:1] + kept[2:] + fine, True, 'the test: no kept quality or no saved search')):
            text = [b'']

            def asked_for(*lines_):
                if lines_[0] == 'ask':
                    text[0] += log(begin[0], kept[2])
                elif lines_[0].startswith('episode '):
                    text[0] += log(begin[0], kept[2]) if lines_[0] == 'episode 1' else log(*lines)

            def finger(*args, **_):
                if args[:3] == ('shell', 'input', 'tap'):
                    text[0] += log(begin[1], ('08:00:11.000', film % 'Init')) + b'continue: recorded resume=95s\n'
                return text[0]
            said = {}
            with self.patched(adb=finger, builtins=asked_for, detailed=lambda _: None, video=lambda: 1, seconds_in=lambda _: 99, rpc=lambda *_: {}, green_box=lambda _: [785, 1471], true_in_kodi=lambda _: False):
                out = rig.card_films(self.folder, said, 'ask', 2, 'episode {}'.format)
            self.assertEqual([out[rig.episode_name(number)] for number in range(1, 7)], [True] + [went] * 5)
            self.assertEqual([one['touched at'] for one in said['card_say']], [[785, 1471]] * 3 + [None] * 5)
        for ends, went in (((('08:00:11.000', film % 'Init'), ('08:00:11.200', card % 'Deinit')), True),
                           ((('08:00:10.000', card % 'Deinit'), ('08:00:11.300', film % 'Init')), 'STILL no card for 1.30 s from 1.00 s on; it went away by itself 0 times')):
            text, switched = [b''], []
            for box, place, last in (([785, 1471], b'95', True), ([785, 1471], b'0', False), (None, b'95', None)):
                text[0], sent, asked, result = b'', [], [], {}

                def adb(*args, **_):
                    sent.append(args)
                    if args[:3] == ('shell', 'input', 'tap'):
                        text[0] += log(begin[1], *ends) + b'continue: recorded resume=' + place + b's\n'
                    return text[0]

                def builtins(*lines):
                    if lines[0] == 'ask':
                        text[0] += log(begin[0], ('08:00:02.000', 'Kodi iOS own: rank fit limit=10.0'))
                with self.patched(adb=adb, builtins=builtins, detailed=switched.append, video=lambda: 1, seconds_in=lambda _: 99, rpc=lambda *args: asked.append(args) or {},
                                  green_box=lambda _: box, true_in_kodi=lambda _: False):
                    out = rig.card_films(self.folder, result, 'ask', 2)
                self.assertEqual([out['film 1'], out['film 2']], [went if box else 'the test: the finger did not reach the box'] * 2)
                if box:
                    self.assertIn(('shell', 'input', 'tap', 785, 1471), sent)
                    self.assertEqual(out['the last one begins at its saved place'] is True, last)
                self.assertEqual([one[0] for one in asked].count('Player.Seek'), 1)
            self.assertEqual(switched, [True, False] * 3)
        with self.patched(adb=lambda *_, **__: b'', builtins=lambda *_: None, detailed=lambda _: None, video=lambda: None, within=lambda *_: False):
            self.assertEqual(rig.card_films(self.folder, {}, 'ask', 1), {'film 1': 'the test: no card came', 'no real site is asked': True})
        with self.patched(adb=lambda *_, **__: b'Kodi iOS own: find site=fixture found=1\nKodi iOS own: find site=knaben found=2\n', builtins=lambda *_: None, detailed=lambda _: None, video=lambda: None,
                          within=lambda *_: False, shot=lambda *_: [1, 1]):
            self.assertEqual(rig.card_films(self.folder, {}, 'ask', 1)['no real site is asked'], 'the test: 1 were asked')

    def test_a_newer_package_over_an_older_one(self):
        phone = (('', set()), ('not drawn', {'the upright pages are drawn anew'}), ('every start', {'the next start draws nothing'}), ('stops', {'the set-up does not stop'}),
                 ('welcome', {'the welcome page does not come again'}), ('same', {'it is the newer app'}), ('film', {'a film plays'}))
        tablet = (('', set()), ('never', {'the sideways pages come with the update'}), ('there before', {'the older app has no sideways pages'}), ('brought again', {'the next start brings no sideways page again'}),
                  ('no turn', {'a turn in the first start', 'the same turn in the second start'}))
        for size, fault, red in [((1080, 2340), *one) for one in phone] + [((1200, 1920), *one) for one in tablet]:
            state = {'starts': 0, 'installed': []}

            def adb(*args, **_):
                path = str(args[-1])
                if args[0] == 'install':
                    state['installed'].append(path)
                if path == rig.PAGES_MADE:
                    return b'%d' % (0 if fault == 'not drawn' else state['starts'] if fault == 'every start' else min(state['starts'], 1)) + b' inputs\n'
                if path.endswith('build.json'):
                    return b'{"build": %d}' % (13 if state['installed'] and fault != 'same' else 12)
                if path == rig.OWN_LIST:
                    return b'[]' if fault == 'there before' or state['installed'] and fault != 'never' else b''
                if path == rig.WELCOME:
                    return b'{"state": "pending"}' if fault == 'welcome' else b'{"state": "deferred"}'
                return b'"event":"failure"' if fault == 'stops' else rig.CHECKED

            def played(*_):
                if fault == 'film':
                    raise RuntimeError('no video')
            result = {}
            with self.patched(adb=adb, start=lambda *_, **__: state.update(starts=state['starts'] + 1), said=lambda words: words != rig.BROUGHT or fault == 'brought again', on_home=lambda: True, serve=lambda _: None, portrait=lambda *given: 'new.apk',
                              sideways=lambda _: {'turns': True}, turned_at_once=lambda *_: 'STILL' if fault == 'no turn' else True,
                              played=played, builtins=lambda *_: None):
                rig.renewed('x86', 'new', 'lib')(self.folder, result, size, 'clips')
            self.assertEqual('sideways' in result, size[0] == 1200)
            self.assertEqual({what for what, went in result['renewed'].items() if went is not True}, red, fault)
            self.assertEqual((state['installed'], state['starts'], len(result['failed'])), (['new.apk'], 2, len(red)))

    def test_first_starts_are_counted(self):
        for fault, red in (('', 0), ('dies', 1), ('never answers', 1)):
            state = {'puts': 0}

            def adb(*args, **_):
                if args[0] == 'install':
                    state['puts'] += 1
                return b'41' if args[:2] == ('shell', 'pidof') else b'tombstone'

            def start(*_, **__):
                if fault == 'never answers' and state['puts'] == 2:
                    raise rig.Died('Kodi started and then died')
            result = {}
            with self.patched(adb=adb, start=start, portrait=lambda *_: 'app.apk', alive=lambda: not (fault == 'dies' and state['puts'] == 3), shot=lambda *_: None):
                rig.first_starts('x86', 'assets', 'lib')(self.folder, result, (1080, 2340), 'clips')
            self.assertEqual((state['puts'], len(result['first_starts']), len(result['failed'])), (5, 5, red), (fault, result))
            self.assertEqual(len(list(self.folder.glob('crash-*.txt'))), red)
            for file in self.folder.glob('crash-*.txt'):
                file.unlink()

    def test_the_workflow_asks_only_what_the_script_knows(self):
        """Run 53151650399: --before-library was in the workflow and not in the script, so neither update round began."""
        import argparse
        import re
        import shlex
        for file in ('android-rounds.yml', 'android-update.yml', 'android-favourites.yml'):
            text = (rig.ROOT / 'migration/android/public-build' / file).read_text(encoding='utf-8')
            line, = [line for line in text.splitlines() if 'scripts/android_rig.py ${{ matrix.step }}' in line]
            jobs = re.findall(r'^ +- \{name: ([\w-]+), step: (\w+), .*\}', text, re.M)
            self.assertTrue(jobs)
            for name, step in jobs:
                for before in (False, True):
                    def filled(found):
                        field = found[1].strip()
                        if field.startswith('matrix.before'):
                            self.assertIn('--before', field)
                            return ' '.join(re.findall(r"'([^']*)'", field)).replace('format(', '') if before else ''
                        return {'matrix.step': step, 'matrix.abi': 'x86'}[field]
                    words = shlex.split(re.sub(r'\$\{\{(.*?)\}\}', filled, line.split('android_rig.py', 1)[1]))
                    seen, real = [], argparse.ArgumentParser.parse_args

                    def parse(parser, *_):
                        seen.append(real(parser, words))
                        raise SystemExit(0)
                    with mock.patch.object(argparse.ArgumentParser, 'parse_args', parse), self.assertRaises(SystemExit) as end:
                        rig.main()
                    self.assertEqual(end.exception.code, 0, (name, words))      # 2: the script does not know an option
                    self.assertEqual(bool(seen[0].before), before)

    def test_the_round_itself(self):
        """Every step counts, the nearly dead server comes last, and one that holds Kodi for long is red."""
        order, ways = [], [way for way, _ in rig.android_slow.WAYS]
        step = lambda name, answer: lambda *_: order.append(name) or answer

        def slow(folder, result, clips, kinds):
            order.append(kinds)
            result['slow_stop'] = {ways[0]: {'dying': {'back_after': 3.0, 'says': 'closed'}}, ways[1]: {'dying': {'back_after': 26.0, 'says': 'closed after 26.0 s'}}}
        steps = dict(film_taps=step('taps', {'a tap': True}), tv_without_the_subtitle=step('tv', {'the phone stops': 'STILL plays'}), update_page=step('update', {}), thrown_away=step('away', {}),
                     no_apple_words=lambda folder, result: order.append('words') or result.update(apple_words=['AirPlay']) or {}, watch_menu=step('menu', {}), watch_calm=step('calm', {}), backs=step('backs', {}), backs_welcome=step('welcome', {}), series=step('series', {}))
        self.logged = b'Kodi iOS startup: complete'
        with self.patched(serve=lambda _: mock.Mock(server_port=5), slow_stop=slow, not_answering=lambda: [], alive=lambda: True, **steps):
            result = {}
            rig.last(self.folder, result, (1080, 2340), 'clips')
            self.assertEqual(order, ['calm', 'taps', 'tv', 'menu', 'series', 'update', 'words', 'away', ('fast', 'dying')])
            for chosen, ran in (('backs', ['backs']), ('tv watch_menu', ['tv', 'menu']), ('update stop', ['update', ('fast', 'dying')])):
                del order[:]
                with mock.patch.object(rig, 'STEPS', tuple(chosen.split())):
                    rig.last(self.folder, {}, (1080, 2340), 'clips')
                self.assertEqual(order, ran)
            with mock.patch.object(rig, 'STEPS', ('nonsense',)), self.assertRaises(RuntimeError):
                rig.last(self.folder, {}, (1080, 2340), 'clips')
        self.assertEqual(result['failed'], ['tv, the phone stops: STILL plays', 'words, no page names an Apple thing: STILL 1', 'stop, %s: STILL closed after 26.0 s' % ways[1]])


class Phone:
    """A made-up phone with a film on it: enough of Kodi, adb and the clock for the rig's own steps to run here."""
    LINE = b'<fullscreenvideo><touch><tap>Select</tap></touch></fullscreenvideo>'
    PAGE = b'<window><controls><control type="group" id="71660"><control type="button" id="7166"></control></control></controls></window>'

    def __init__(self, line=True, takes=True, two_taps_differ=False):
        self.now, self.at, self.window, self.playing, self.intro, self.takes, self.differ = 0.0, 0.0, 12005, True, False, takes, two_taps_differ
        self.files = {rig.TOUCH_MAP: b'<keymap>' + (self.LINE if line else b'') + b'</keymap>', rig.FILM_PAGE: self.PAGE, rig.PAGES_MADE: b'{}'}
        self.live, self.film_speed = self.LINE in self.files[rig.TOUCH_MAP], 1
        self.kodi, self.rows, self.disk, self.network, self.free = True, {}, {}, 2_000_000, 1 << 32
        self.starts, self.repairs, self.last = 0, True, []
        self.notices, self.home, self.told, self.shows = None, False, {}, True
        self.pressed, self.sticks, self.back = {'the film is there, whole': True}, False, 1.4      # sticks: the start screen does not go; back: seconds until Back has ended a film

    def sleep(self, seconds):
        self.now += seconds
        if self.playing and self.kodi:
            self.at += seconds
        for row in self.rows.values():
            if row['state'] == 'running':
                row['sent'] = min(row['size'], row['sent'] + int(seconds * self.network))
                self.disk[row['part']] = row['sent']
                if row['sent'] == row['size']:
                    row['state'] = 'done'

    def tap(self, x):
        on_button = self.intro is not False and self.now >= self.intro and self.window == 12005 and x > .85      # self.intro: when it is drawn
        if on_button and self.live and self.takes:
            self.at, self.intro = 90.0, False
        else:
            self.window = 12901 if self.window == 12005 else 12005

    def builtins(self, *commands):
        for command in commands:
            if command.startswith('Dialog.Close(all'):
                self.window = 12005
            elif command.startswith('SetProperty(KodiIOS.SkipIntro,'):
                self.intro = self.now + 4      # as late as on the slow Android 14 emulator
            elif command.startswith('ClearProperty(KodiIOS.SkipIntro,'):
                self.intro = False
            elif command == 'Action(reloadkeymaps)':
                self.live = self.LINE in self.files[rig.TOUCH_MAP]
            elif command.startswith('PlayMedia'):
                self.playing, self.at = True, 0.0
        self.sleep(.3)

    def rpc(self, method, params=None):
        if method == 'GUI.GetProperties':
            return {'currentwindow': {'id': self.window, 'label': 'Page'}}
        if method == 'Player.GetActivePlayers':
            return [{'playerid': 1, 'type': 'video'}] if self.playing else []
        if method == 'XBMC.GetInfoBooleans':
            return {what: what == 'Control.IsVisible(71620)' and self.intro is not False and self.now >= self.intro for what in params['booleans']}
        if method == 'Player.GetProperties':
            return {'speed': 1, 'time': {'hours': 0, 'minutes': 0, 'seconds': int(self.at), 'milliseconds': int(self.at % 1 * 1000)}}
        if method == 'Player.Seek':
            self.at = float(params['value']['time']['seconds'])
        if method == 'Player.Stop':
            self.playing = False
        if method == 'Addons.ExecuteAddon' and params['params'][0] == 'notices':
            self.notices, self.told = self.now, {'front': not self.home, 'allowed': True, 'log': [], 'opened': []}
        elif method == 'Addons.ExecuteAddon':
            asked = params['params'][1]
            what, *values = json.loads(base64.urlsafe_b64decode(asked + '=' * (-len(asked) % 4)))
            self.answer = json.dumps({'answer': getattr(self, 'door_' + what)(*values)}).encode()

    def door_start(self, url, headers, part, title, wifi):
        number = len(self.rows) + 1
        failed = 404 if url == rig.GONE else 1006 if self.free < rig.BIG_SIZE else 0
        self.rows[number] = {'state': 'failed' if failed else 'running', 'sent': 0, 'size': rig.BIG_SIZE, 'reason': failed, 'part': part}
        return number

    def standing(self):
        """The app's own notices about downloads, as android_notices has them."""
        if self.notices is None or not self.home or not self.shows:
            return {}
        gone = int(self.now - self.notices)
        return dict({'job:1': '%d%%' % gone}, **({'end:rig': 'Rig show: Choose another source.'} if gone > 20 else {}))

    def door_ask(self, number):
        row = self.rows.get(number)
        return row and {name: row[name] for name in ('state', 'sent', 'size', 'reason')}

    def door_find(self, part):
        return [number for number, row in self.rows.items() if row['part'] == part]

    def door_remove(self, number):
        self.disk.pop(self.rows.pop(number)['part'], None)
        return 1

    def door_rename(self, old, new):
        self.disk[new] = self.disk.pop(old)
        return self.disk[new]

    def adb(self, *args, check=True, timeout=180):
        self.sleep(.1)
        words = ' '.join(str(word) for word in args)
        if args[0] == 'push':
            self.pushed = Path(args[1]).read_bytes()
        elif words.startswith('shell cat /data/local/tmp/put.txt > '):
            self.files[words.rsplit(' > ', 1)[1]] = self.pushed
        elif words.startswith('shell cat ') and words.endswith('android-door.json'):
            return self.answer
        elif words.startswith('shell cat ') and words.endswith('rig-notices.json'):
            return json.dumps(self.told).encode() if self.told else b''
        elif words.startswith('shell cat ') and words.endswith('notices.xml'):
            return b'<node text="Rig show: Choose" bounds="[0,100][200,300]" />' if self.standing() else b''
        elif words == 'shell dumpsys notification --noredact':
            return ''.join('  NotificationRecord(0x1: pkg=%s user=UserHandle{0} id=1 tag=%s importance=2 key=0)\n    extras={\n android.text=String (%s)\n}\n' % (rig.PACKAGE, tag, text)
                           for tag, text in self.standing().items()).encode() + b'  NotificationRecord(0x2: pkg=com.android.x user=UserHandle{0} id=1 tag=job:9 importance=2)\n'
        elif words == 'shell input keyevent KEYCODE_HOME':
            self.home = True
        elif words == 'shell dumpsys activity activities':
            return b'  topResumedActivity=ActivityRecord{5a u0 %s/.X t9}' % (b'com.android.launcher' if self.home else rig.PACKAGE.encode())
        elif words.startswith('shell am start '):
            self.home = self.sticks
        elif words == 'shell input tap 100 200' and self.home:
            self.home, self.told['opened'] = False, ['history']
        elif words.startswith('shell cat '):
            return self.files.get(words[len('shell cat '):], b'')
        elif words == 'shell getevent -pl':
            return b'add device 1: /dev/input/event2\n name: "touch"\n ABS_MT_POSITION_X : value 0, min 0, max 32767\n ABS_MT_POSITION_Y : value 0, min 0, max 32767\n'
        elif words.startswith('shell input tap '):
            self.tap(int(args[3]) / 2340)
        elif words.startswith('shell input swipe '):
            start, end = int(args[3]), int(args[5])
            self.at += 10 * ((end > start) - (end < start))
        elif words.startswith('shell sendevent '):
            for _ in range(words.count(' 3 57 72')):
                self.tap(.12)
            if self.differ and self.live:
                self.window = 10000
        elif words.startswith('shell kill -9 '):
            self.kodi = False
        elif words.startswith('shell pidof '):
            return b'77' if self.kodi else b''
        elif words.startswith('shell content query '):
            row = self.rows[int(words.rsplit('=', 1)[1])]
            return b'Row: 0 _id=1, status=%d, current_bytes=%d' % ({'running': 192, 'done': 200}.get(row['state'], 404), row['sent'])
        elif words.startswith('shell stat '):
            size = self.disk.get(words.split("'")[1])
            return b'' if size is None else str(size).encode()
        elif words.startswith('shell df '):
            return b'Filesystem 1K-blocks Used Available Use% Mounted on\n/dev/x 9 9 ' + str(self.free // 1024).encode() + b' 1% /data\n'
        elif words.startswith('shell fallocate '):
            self.free -= int(args[1].split()[2])
        return b''

    def start(self, result, name, seconds=150, page=''):
        self.kodi, self.starts, self.home = True, self.starts + 1, False
        self.files[rig.LOWER + '/temp/kodi.log'] = b'Android notices: a tap opens history' if page == 'history' else b''
        if self.starts == 1:
            self.at_start = dict(self.files)
        if self.repairs:
            self.files[rig.FILM_PAGE], self.files[rig.TOUCH_MAP] = self.PAGE, b'<keymap>' + self.LINE + b'</keymap>'
        self.live = self.LINE in self.files[rig.TOUCH_MAP]

    def run(self, step):
        with tempfile.TemporaryDirectory() as home, mock.patch.multiple(
                rig, HOME=Path(home), adb=self.adb, rpc=self.rpc, builtins=self.builtins, alive=lambda: self.kodi, start=self.start, serve=lambda clips: None,
                shot=lambda folder, name: [2340, 1080], played=lambda *_: self.sleep(20), download_press=lambda *_: dict(self.pressed), trailer_back=lambda *_: {'Back closes the trailer page': True},
                slow_stop=lambda folder, result, clips: self.last.append(sorted(result)) or result.update(slow_stop={'the Back button': {'fast': {'back_after': self.back, 'says': 'open'}}})), \
                mock.patch.object(rig.time, 'sleep', self.sleep), mock.patch.object(rig.time, 'monotonic', lambda: self.now):
            return step()


class ShortRound(unittest.TestCase):
    """The round with a finger on a film and Android's own downloads (android_rig.film)."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def taps(self, phone):
        seen = {}
        return phone.run(lambda: rig.film_taps(self.folder, lambda: None, seen)), seen

    def test_a_finger_on_a_film(self):
        phone = Phone()
        before = dict(phone.files)
        out, seen = self.taps(phone)
        self.assertEqual({what: went for what, went in out.items() if went is not True}, {})
        self.assertEqual(sorted(seen), ['beside the button', 'the button', 'with', 'without'])
        self.assertEqual((len(seen['with']), len(seen['without'])), (6, 6))
        self.assertEqual([rig.says(seen['with'][name]) for name in ('a swipe to the left', 'a swipe to the right')], ['film, back', 'film, forward'])
        self.assertEqual((phone.files, phone.live), (before, True))       # the touch map is as it was, and Kodi has read it

    def test_a_swipe_the_emulator_lost_once(self):
        """Run 53086982317: the swipe to the left did nothing, but only with the line taken out of the map."""
        phone, lost, real = Phone(), [], Phone.adb

        def adb(*args, **more):
            if 'swipe' in args and not phone.live and float(args[3]) > float(args[5]) and not lost:
                lost.append(args)
                return b''
            return real(phone, *args, **more)
        phone.adb = adb
        out, seen = self.taps(phone)
        self.assertEqual((len(lost), {what: went for what, went in out.items() if went is not True}), (1, {}))
        self.assertEqual([rig.says(state) for state in seen['at first']['a swipe to the left']], ['film, back', 'film'])
        self.assertTrue(phone.live)

    def test_the_button_is_judged_by_the_place(self):
        """A film that stands for 3 s after the jump is at the right place (run 53132534570); another place is not."""
        for stands, place, good in ((0, 0, True), (3.5, 0, True), (0, -25, False), (0, 30, False)):
            phone = Phone()
            real = phone.tap

            def tap(along):
                before = phone.at
                real(along)
                if phone.at - before > 20:
                    phone.at += place - stands
            phone.tap = tap
            out, seen = self.taps(phone)
            self.assertEqual(out['the button jumps'] is True, good, (stands, place, seen['the button']))

    def test_a_finger_that_does_something_else_is_told(self):
        out, _ = self.taps(Phone(takes=False))
        self.assertIn('STILL', str(out['the button jumps']))
        self.assertIn('controls', out['the controls stay closed'])
        out, _ = self.taps(Phone(two_taps_differ=True))
        self.assertIn('STILL Page 10000; without the line: film', out['two quick taps, as before'])
        out, seen = self.taps(Phone(line=False))      # an app without the line: said, and nothing compared
        self.assertIn('STILL', out['the line is in the app'])
        self.assertNotIn('without', seen)

    def test_the_whole_short_round(self):
        phone, result = Phone(), {}
        phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertEqual(result['failed'], [])
        self.assertEqual((phone.starts, phone.LINE in phone.at_start[rig.TOUCH_MAP], b'71660' in phone.at_start[rig.FILM_PAGE]), (2, False, False))
        self.assertEqual([name for name in result if name in ('film_taps', 'after_an_update', 'downloads', 'notices')], ['film_taps', 'after_an_update', 'downloads', 'notices'])
        self.assertEqual((len(result['notices']), set(result['notices'].values())), (9, {True}))
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ['kodi-after-the-update.log', 'kodi-film.log'])
        self.assertEqual(sorted(phone.disk), [rig.SAVED + 'Rig film (2026).mp4'])
        self.assertFalse(phone.home)      # Back goes to Kodi, not to Android's start screen
        self.assertEqual(result['back'], {'Back ends a film': True})
        self.assertEqual(phone.last, [['after_an_update', 'before_the_last_step', 'download_press', 'downloads', 'downloads_say', 'failed', 'film_seen', 'film_taps', 'not_answering', 'notices', 'notices_say', 'trailer_back']])      # the slow server comes last, and a freeze there is no fault

    def test_kodi_behind_something_and_a_film_that_stays_are_told(self):
        phone, result = Phone(), {}
        phone.shows, phone.sticks, phone.back = False, True, None      # no notice to tap, so the start screen stays in front
        phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertIn('before_the_last_step, Kodi is in front: STILL behind com.android.launcher', result['failed'])
        self.assertIn('back, Back ends a film: STILL open', result['failed'])
        with mock.patch.multiple(rig, on_screen=lambda: 'com.android.launcher', adb=mock.Mock(side_effect=AssertionError), rpc=mock.Mock(side_effect=AssertionError)):
            with self.assertRaisesRegex(RuntimeError, 'not in front'):
                rig.SlowKodi(self.folder, {}).press('the Back button')

    def test_the_full_phone_is_asked_for_by_name_and_comes_last(self):
        phone, result = Phone(), {}
        with mock.patch.dict(rig.os.environ, {'RIG_FULL_PHONE': '1'}):
            phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertEqual((result['full_phone'], list(result)[-1], result['failed']), ({'a full phone': True}, 'full_phone', []))

    def test_a_download_that_stops_with_kodi_is_told(self):
        phone, result = Phone(), {}
        phone.network = 0
        phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertTrue([line for line in result['failed'] if line.startswith('downloads, goes on without Kodi: STILL not')], result['failed'])

    def test_notices_that_do_not_come_are_told_in_good_time(self):
        phone, result = Phone(), {}
        phone.shows = False
        before = phone.now
        out = phone.run(lambda: rig.notices_trial(self.folder, result))
        self.assertIn('STILL', out['a notice with progress'])
        self.assertIn('STILL', out['one that ended'])
        self.assertIn('not tested', out['a tap opens Transfers'])
        self.assertLess(phone.now - before, 200)      # a minute for the app's own page, then the trial

    def test_a_late_round_leaves_the_notices_out(self):
        phone, result = Phone(), {}
        with mock.patch.object(rig, 'LATE', 1):
            phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertEqual((result['notices_say'], result['failed'], 'notices' in result), ('not tested: the round was late', [], False))

    def test_a_start_as_by_a_tapped_notice(self):
        sent = []
        with mock.patch.object(rig, 'adb', lambda *args, **_: sent.append(args[1]) or b'7'):
            rig.launch(page='history')
            rig.launch()
        self.assertEqual([line for line in sent if line.startswith('am ')], ['am start -n org.xbmc.kodi/.Splash --es reimagined.notice history 2>&1', 'am start -n org.xbmc.kodi/.Splash 2>&1'])
        source = (rig.ROOT / 'migration/android/bootstrap/android_notices.py').read_text(encoding='utf-8')
        self.assertIn("EXTRA = 'reimagined.notice'", source)

    def test_a_crash_in_the_downloads_costs_nothing_that_came_before(self):
        phone, result = Phone(), {}

        def crash(*_):
            phone.kodi = False
            raise RuntimeError('no answer')
        phone.door_start = crash
        with self.assertRaises(rig.Died):
            phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        for step in ('film_taps', 'after_an_update'):
            self.assertEqual(set(result[step].values()), {True}, step)
        self.assertEqual(len(phone.last), 1)      # and the last step came all the same
        self.assertEqual(result['failed'], ['the round did not come to its end'])

    def test_an_app_that_does_not_bring_the_line_back_is_told(self):
        phone, result = Phone(), {}
        phone.repairs = False
        phone.run(lambda: rig.film(self.folder, result, (1080, 2340), 'clips'))
        self.assertIn('after_an_update, the line comes back: STILL not', result['failed'])

    def test_the_slow_server_is_a_result_whatever_happens(self):
        result = {'failed': []}
        rig.slow_stop(self.folder, result, self.folder)      # no film there
        self.assertIn('not shown', result['slow_stop']['says'])
        self.assertEqual(result['failed'], [])

    def test_the_two_stops_are_the_apps_own(self):
        """Back over a film is PlayerControl(Stop) on Android; a stream that is lost is stopped by a script. The probe does the same. The 45-second rule hands
        its stop to Kodi since 2026-12-31 (p2p_leave.stop), on every device. `own` counts on Windows only (p2p_leave.web_film)."""
        import android_payload
        self.assertIn('<backspace>PlayerControl(Stop)</backspace>', str(android_payload.BACK))
        rule = "__import__('p2p_leave').first(xbmc, own=True) or "
        for name, words in (('service.py', "__import__('p2p_leave').stop(xbmc,player)"), ('resources/lib/stream_recovery.py', rule + 'player.stop()')):
            self.assertIn(words, (shared_files.BOOT / name).read_text(encoding='utf-8'), name)
        probe = (rig.ROOT / 'migration/android/probe/probe.py').read_text(encoding='utf-8')
        self.assertIn("leave = __import__('p2p_leave')", probe)
        self.assertIn('handed = leave.first(xbmc)', probe)
        self.assertIn('handed or xbmc.Player().stop()', probe)
        with mock.patch.object(rig, 'adb', lambda *_, **__: b'1.00 stop\n1.02 Player.stop()\n60.00 done\n'):
            self.assertEqual([rig.SlowKodi(self.folder, {}).ran(way) for way, _ in rig.android_slow.WAYS], ['PlayerControl(Stop), by Back', 'Player.stop()'])
        sent = []
        with mock.patch.multiple(rig, on_screen=lambda: rig.PACKAGE, rpc=lambda method, params=None: sent.append(params['params']), adb=lambda *args, **_: sent.append(args)):
            for way, _ in rig.android_slow.WAYS:
                rig.SlowKodi(self.folder, {}).press(way)
        self.assertEqual(sent, [['stopfilm', 'stop', '0'], ('shell', 'input', 'keyevent', 'BACK'), ['stopfilm', 'stop', '1']])

    def test_the_places_are_those_of_the_app(self):
        sys.path.append(str(shared_files.LIB))
        import player_osd
        import skip_intro_phone as phone
        x, y = rig.button_at(2340, 1080)
        self.assertEqual((round(x * 2340), round(y * 1080)), (2340 - player_osd.EDGE - 100, phone.TOP + phone.HEIGHT // 2))
        self.assertEqual(rig.button_at(1170, 540), (x, y))
        self.assertEqual(phone.PLACE, 'KodiIOS.SkipIntro')
        if hasattr(phone, 'BEHIND'):      # came with the line itself
            self.assertIn(str(phone.BEHIND).encode() + b'0', rig.CLEAR_BUTTON.pattern)
        import portrait
        self.assertTrue(rig.PAGES_MADE.endswith(portrait.INPUTS))
        import navigation
        self.assertIn('zz-kodi-ios-navigation.xml', Path(navigation.__file__).read_text(encoding='utf-8'))

    def test_the_short_round_is_asked_for_by_name(self):
        import android_round
        jobs = [{'name': 'a-play', 'command': 'play'}, {'name': 'a-film', 'command': 'film'}]
        self.assertEqual([job['name'] for job in android_round.chosen(jobs, 'all')], ['a-play'])
        self.assertEqual([job['name'] for job in android_round.chosen(jobs, 'a-film')], ['a-film'])
        text = (rig.ROOT / '.github/workflows/android-rig.yml').read_text(encoding='utf-8')
        self.assertIn('"command": "film", "flags": "--assets payload/assets --clips clips"', text)
        self.assertIn("matrix.command == 'film'", text)


class Pressed:
    """A phone on which Download is pressed (android_rig.download_press): the app's list, the film on its way, and Android's question."""

    def __init__(self, folder, page=True, asks=True, again=False, stubborn=False):
        drive, self.stubborn = True, stubborn      # stubborn: the add-on does not let itself be switched off
        self.opened, self.stands = False, False      # the film's page is open; stands: a script waits for it, so no script runs
        self.page, self.asks, self.again, self.drive, self.now, self.jobs, self.window, self.may = page, asks, again, drive, 0.0, [], rig.PACKAGE, True
        self.folder, self.focus, self.sheet, self.marked, self.calls, self.added = folder, 0, False, False, [], {}

    def sleep(self, seconds):
        self.now += seconds
        for job in self.jobs:
            job['percent'] = min(100, job['percent'] + seconds * 2)
            job['status'] = 'done' if job['percent'] == 100 else 'working'

    def question(self):
        if self.asks and not self.may and (self.again or not self.marked):
            self.window = 'com.google.android.permissioncontroller'
        self.marked = True

    def builtins(self, *commands):
        for command in commands:
            if self.stands:
                return
            self.calls.append(command)
            self.stands = command == 'Action(Info)'
            if command.startswith('SetFocus('):
                wanted = int(command[9:-1])
                self.focus = wanted if wanted == 9011 and self.page or wanted == 9802 and self.sheet else 0
            elif command.startswith('SetProperty(Reimagined.NoticesWanted'):
                self.question()

    def rpc(self, method, params=None):
        if method == 'Addons.SetAddonEnabled' and self.now >= 100:      # the app's start, over at 100, switches its add-ons on again
            self.drive = self.stubborn
        if method == 'Input.Info':
            self.opened = self.page
        if method == 'Input.Select':
            if self.focus == 9802:
                self.jobs, self.sheet = [{'status': 'queued', 'percent': 0, 'path': '/film.mp4'}], False
                self.question()
            self.sheet = self.sheet or self.focus == 9011
        if method == 'XBMC.GetInfoBooleans':
            what = params['booleans'][0]
            return {what: {'Control.HasFocus(%d)' % self.focus: True, 'Window.IsActive(movieinformation)': self.opened, 'Integer.IsGreater(Container.NumItems,0)': True,
                           'System.AddonIsEnabled(plugin.googledrive)': self.drive, 'System.HasAddon(plugin.googledrive)': True}.get(what, False)}
        return {}

    def adb(self, *args, check=True, timeout=180):
        words = ' '.join(str(word) for word in args)
        if 'pc-downloads.json' in words:
            return json.dumps({'jobs': self.jobs}).encode()
        if words.startswith('shell pm revoke '):
            self.may = False
        elif words.startswith('shell dumpsys package '):
            return b'  android.permission.POST_NOTIFICATIONS: granted=%s, flags=[]' % (b'true' if self.may else b'false')
        elif words == 'shell dumpsys activity activities':
            return b'  topResumedActivity=ActivityRecord{5a u0 %s/.X t9}' % self.window.encode()
        elif words.endswith('question.xml') and ' cat ' in words:
            return b'<node resource-id="com.android.permissioncontroller:id/permission_allow_button" bounds="[0,100][200,300]" />'
        elif words == 'shell input tap 100 200':
            self.may, self.window = True, rig.PACKAGE
        elif words.endswith('KEYCODE_HOME'):
            self.window = 'com.android.launcher'
        elif words.startswith('shell am start '):
            self.window = rig.PACKAGE
        elif words.startswith('shell cat ') and words.endswith('alldebrid.py'):
            return self.added.get('alldebrid.py', '').encode()
        return b''

    def run(self, api):
        result = {'android': api}
        with mock.patch.multiple(rig, adb=self.adb, rpc=self.rpc, builtins=self.builtins, start=lambda *_, **__: None, close_kodi=lambda *_: None, shot=lambda *_: None,
                                 said=lambda words: self.now >= 100, on_home=lambda: True, add_text=lambda path, text: self.added.update({path.rsplit('/', 1)[1]: text}),
                                 our_notices=lambda: {'job:1': '20%'} if self.may and self.window != rig.PACKAGE else {}, file_size=lambda path: 9 if path == '/film.mp4' else -1), \
                mock.patch.object(rig.time, 'sleep', self.sleep), mock.patch.object(rig.time, 'monotonic', lambda: self.now):
            return rig.download_press(self.folder, result, self.folder), result['download_press_say']


class Whole(unittest.TestCase):
    """android_whole: a phone that was nearly full has thrown away a part of what Kodi had unpacked."""

    def setUp(self):
        import android_whole
        self.whole, place = android_whole, tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.apk, self.folder = Path(place.name) / 'base.apk', Path(place.name) / 'cache/apk/assets'
        with zipfile.ZipFile(self.apk, 'w') as z:
            for name in ('assets/addons/a/addon.xml', 'assets/addons/a/lib/b.py', 'assets/system/c.xml', 'lib/x86/libkodi.so', 'classes.dex'):
                z.writestr(name, name)
                if name.startswith('assets/'):
                    path = self.folder.parent / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(name)
        self.now = self.date()

    def date(self):
        return int((self.folder.parent).stat().st_mtime)

    def test_whole_stays_as_it_is(self):
        self.assertEqual((self.whole.look(self.folder, str(self.apk)), self.date()), ('whole', self.now))

    def test_a_missing_file_makes_the_next_start_unpack(self):
        (self.folder / 'addons/a/lib/b.py').unlink()
        self.assertEqual(self.whole.look(str(self.folder) + '/', str(self.apk), free=lambda place: 1 << 40), 'again')
        self.assertLess(self.date(), 86401)      # older than any app file, which is all Kodi's start looks at
        import os
        os.utime(self.folder.parent)             # unpacked anew, and the same file is gone again: not at every start
        now = self.date()
        self.assertEqual((self.whole.look(self.folder, str(self.apk), free=lambda place: 1 << 40), self.date()), ('same', now))
        (self.folder / 'system/c.xml').unlink()  # another one is a new case
        self.assertEqual(self.whole.look(self.folder, str(self.apk), free=lambda place: 1 << 40), 'again')

    def test_a_full_phone_is_left_alone_and_looked_at_again(self):
        (self.folder / 'system/c.xml').unlink()
        self.assertEqual((self.whole.look(self.folder, str(self.apk), free=lambda place: 1000), self.date()), ('full', self.now))
        waits, said = [], []
        kodi = mock.Mock(getCondVisibility=lambda what: len(waits) == 1)      # a film plays at the first look
        answers = ['full', 'again']
        with mock.patch.object(self.whole, 'look', lambda *a: answers.pop(0)):
            self.assertEqual(self.whole.run(kodi, self.folder, lambda s: waits.append(s), said.append, apk='x'), 'again')
        self.assertEqual((waits, len(said)), ([self.whole.AFTER, 600, 600], 1))

    def test_nothing_outside_android(self):
        self.assertEqual([self.whole.look(self.folder, ''), self.whole.look(self.folder.parent, str(self.apk))], ['', ''])


class TrailerBack(unittest.TestCase):
    """android_rig.trailer_back with a made-up phone: Back during a look-up of 25 s."""

    def run_it(self, back):
        phone = mock.Mock(now=0.0, page=False, began=None, killed=False)

        def adb(*args, check=True, timeout=180):
            words = ' '.join(args)
            if words.endswith('KEYCODE_BACK'):
                phone.page, phone.killed = back == 'nothing', back == 'cancels'
            if words.startswith('shell cat '):
                return b'' if phone.began is None else b'began\n' + (b'ended\n' if not phone.killed and phone.now - phone.began > 25 else b'')
            return b''

        def asks(what):
            going = phone.began is not None and not phone.killed and phone.now - phone.began <= 25
            return {'Window.IsActive(busydialog)': going, 'Window.IsVisible(IOSTrailer.xml)': phone.page, 'Player.HasMedia': False}.get(what, True)

        def rpc(method, params=None):
            phone.page, phone.began = True, phone.now
        with mock.patch.multiple(rig, adb=adb, rpc=rpc, builtins=mock.Mock(), true_in_kodi=asks, to_front=lambda: True, on_home=lambda: True, shot=mock.Mock()), \
                mock.patch.object(rig.time, 'sleep', lambda s: setattr(phone, 'now', phone.now + s)), mock.patch.object(rig.time, 'monotonic', lambda: phone.now):
            return {what for what, went in rig.trailer_back(None).items() if went is not True}

    def test_it(self):
        self.assertEqual(self.run_it('closes'), set())
        self.assertEqual(self.run_it('cancels'), {'the look-up is not cancelled', 'the look-up ends by itself'})
        self.assertEqual(self.run_it('nothing'), {'Back closes the trailer page'})


class DownloadPress(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / 'h264.mp4').write_bytes(b'123456789')

    def red(self, api, **how):
        out, say = Pressed(self.folder, **how).run(api)
        return {what for what, went in out.items() if went is not True}, out, say

    def test_android_13_and_newer(self):
        red, out, say = self.red('34')
        self.assertEqual(red, set(), out)
        for what in ('Android asks "Allow notifications?"', 'a yes is taken', 'it asks only once', 'the film is there, whole', "Download on the film's page is pressed"):
            self.assertIn(what, out)

    def test_older(self):
        red, out, _ = self.red('30')
        self.assertEqual(red, set(), out)
        self.assertIn('older Androids ask nothing', out)
        self.assertNotIn('it asks only once', out)

    def test_what_goes_wrong_is_told(self):
        self.assertEqual(self.red('34', asks=False)[0], {'Android asks "Allow notifications?"', 'its notice while Kodi is not in front'})
        self.assertEqual(self.red('34', again=True)[0], {'it asks only once'})
        self.assertEqual(self.red('30', page=False)[0], {"Download on the film's page is pressed", 'the film is in the list'})

    def test_without_the_drive_add_on(self):
        with mock.patch.object(rig, 'WITHOUT', ('plugin.googledrive',)):
            red, out, _ = self.red('30')
            self.assertEqual((red, out['the Drive add-on is off']), (set(), True))
            self.assertEqual(self.red('30', stubborn=True)[0], {'the Drive add-on is off'})

    def test_the_slow_file_can_be_asked_from_the_middle(self):
        import threading
        import urllib.request
        with mock.patch.multiple(rig.SlowFile, path_on_disk=self.folder / 'h264.mp4', seconds=1):
            server = rig.http.server.ThreadingHTTPServer(('127.0.0.1', 0), rig.SlowFile)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                url = 'http://127.0.0.1:%d/film.mp4' % server.server_port
                self.assertEqual(urllib.request.urlopen(url, timeout=9).read(), b'123456789')
                answer = urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=6-'}), timeout=9)
                self.assertEqual((answer.status, answer.headers['Content-Range'], answer.read()), (206, 'bytes 6-8/9', b'789'))
            finally:
                server.shutdown()
                server.server_close()

    def test_the_numbers_are_the_apps(self):
        sheet = Path(shared_files.find('stream_quality.py') if hasattr(shared_files, 'find') else shared_files.LIB / 'stream_quality.py').read_text(encoding='utf-8')
        self.assertIn('ROW0, CANCEL, BACK, CANCEL_BUSY = 9801,', sheet)
        button = Path(shared_files.find('skip_intro_phone.py') if hasattr(shared_files, 'find') else shared_files.LIB / 'skip_intro_phone.py').read_text(encoding='utf-8')
        self.assertIn('BUTTON, ALONE = 7161, 7162 ', button)      # its group is 71620
        self.assertIn('<control type="group" id="%d0">', button)
        page = (shared_files.LIB / 'portrait.py').read_text(encoding='utf-8')
        self.assertIn("pill_button(9011,SIDE+half+24,990,half,124,'Download',[('',download)]", page)


class FakeJava:
    """Java's table of functions with a made-up DownloadManager behind it. Things are numbers; a method is found by its name and signature, so a wrong one is an error."""
    STATIC = {('android/app/ActivityThread', 'currentApplication', '()Landroid/app/Application;'), ('android/net/Uri', 'parse', '(Ljava/lang/String;)Landroid/net/Uri;'),
              ('android/net/Uri', 'fromFile', '(Ljava/io/File;)Landroid/net/Uri;')}

    def __init__(self, refuse=''):
        import ctypes as c
        self.c, self.things, self.calls, self.refuse, self.error, self.depth, self.kept = c, [None], [], refuse, 0, 0, []
        self.table = (c.c_void_p * 233)()
        P, I, J, Z, S = c.c_void_p, c.c_int32, c.c_int64, c.c_uint8, c.c_char_p
        for number, gives, takes, does in (
                (6, P, (S,), lambda name: self.give(name.decode())), (15, P, (), lambda: self.error), (17, None, (), self.clear), (19, I, (I,), self.push), (20, P, (P,), self.pop),
                (30, P, (P, P, P), lambda kind, method, values: self.does(kind, method, values)), (31, P, (P,), lambda thing: thing),
                (33, P, (P, S, S), lambda owner, name, signature: self.give((name.decode(), signature.decode()))),
                (113, P, (P, S, S), lambda owner, name, signature: self.give((name.decode(), signature.decode())) if (self.things[owner], name.decode(), signature.decode()) in self.STATIC else 0),
                (36, P, (P, P, P), self.does), (39, Z, (P, P, P), self.does), (51, I, (P, P, P), self.does), (54, J, (P, P, P), self.does), (63, None, (P, P, P), self.does),
                (116, P, (P, P, P), self.does), (167, P, (S,), lambda text: self.give(text.decode())), (169, P, (P, P), self.letters), (170, None, (P, P), lambda *_: None),
                (180, P, (I,), lambda size: self.give([0] * size)), (212, None, (P, I, I, P), self.fill), (228, Z, (), lambda: bool(self.error))):
            function = c.CFUNCTYPE(gives, P, *takes)(lambda env, *args, does=does: does(*args))
            self.kept.append(function)
            self.table[number] = c.cast(function, P).value
        self.pointer = c.pointer(self.table)
        self.env = c.addressof(self.pointer)
        self.rows, self.row = [], -1

    def give(self, thing):
        self.things.append(thing)
        return len(self.things) - 1

    def clear(self):
        self.error = 0

    def push(self, _):
        self.depth += 1
        return 0

    def pop(self, _):
        self.depth -= 1
        return 0

    def letters(self, thing, _):
        self.kept.append(self.c.create_string_buffer(self.things[thing].encode()))
        return self.c.addressof(self.kept[-1])

    def fill(self, array, start, count, values):
        self.things[array][start:start + count] = (self.c.c_int64 * count).from_address(values)

    def does(self, thing, method, values):
        name, signature = self.things[method]
        kinds = __import__('re').findall(r'\[J|L[^;]+;|[IJZ]', signature[1:signature.index(')')])
        raw = (self.c.c_int64 * max(1, len(kinds))).from_address(values)
        args = [raw[at] if kind in ('I', 'J', 'Z') else self.things[raw[at]] for at, kind in enumerate(kinds)]
        if name == self.refuse:
            self.error, self.refuse = self.give('java.lang.SecurityException: no'), ''
            return 0
        self.calls.append((name, args))
        columns = ['_id', 'status', 'bytes_so_far', 'total_size', 'reason', 'local_uri']
        if name == 'moveToNext':
            self.row += 1
            return self.row < len(self.rows)
        if name == 'query':
            self.row = -1
        simple = {'toString': lambda: self.give(self.things[thing]), 'enqueue': lambda: 1 << 33, 'remove': lambda: 1, 'getColumnIndexOrThrow': lambda: columns.index(args[0]),
                  'getLong': lambda: self.rows[self.row][args[0]], 'getString': lambda: self.give(self.rows[self.row][args[0]]) if self.rows[self.row][args[0]] else 0, 'close': lambda: None}
        return simple[name]() if name in simple else self.give(name)


class Door(unittest.TestCase):
    """The rig's way from Kodi's Python to Android's download service, against a made-up Java."""

    def setUp(self):
        sys.path[:0] = [str(rig.ROOT / 'migration/android/probe'), str(rig.ROOT / 'migration/android/bootstrap')]
        import door
        self.door = door

    def test_a_download_is_handed_over(self):
        java = FakeJava()
        number = self.door.Door(lambda: java.env).start('https://film.invalid/a', {'User-Agent': 'Kodi'}, '/storage/x/F\u00fcnf.mp4.part', 'F\u00fcnf', True)
        self.assertEqual((number, java.depth), (1 << 33, 0))      # a number longer than 32 bits
        calls = dict(java.calls)
        self.assertEqual([calls[name] for name in ('getSystemService', 'parse', 'setTitle', 'setNotificationVisibility', 'addRequestHeader', 'setAllowedNetworkTypes')],
                         [['download'], ['https://film.invalid/a'], ['F\u00fcnf'], [1], ['User-Agent', 'Kodi'], [2]])
        self.assertIn(('<init>', ['/storage/x/F\u00fcnf.mp4.part']), java.calls)
        java = FakeJava()
        self.door.Door(lambda: java.env).start('https://film.invalid/a', {}, '/x', 'x', False)
        self.assertNotIn('setAllowedNetworkTypes', dict(java.calls))

    def test_what_android_says(self):
        java = FakeJava()
        java.rows = [[1 << 33, 2, 5 << 30, 6 << 30, 0, 'file:///storage/x/A%20film.part'], [8, 16, 0, -1, 404, '']]
        door = self.door.Door(lambda: java.env)
        self.assertEqual({name: value for name, value in door.ask(1 << 33).items() if name != 'file'}, {'id': 1 << 33, 'state': 'running', 'sent': 5 << 30, 'size': 6 << 30, 'reason': 0})
        self.assertIn(('setFilterById', [[1 << 33]]), java.calls)
        self.assertEqual(door.find('/storage/x/A film.part'), [1 << 33])
        self.assertEqual(door.remove(7), 1)
        self.assertIn(('remove', [[7]]), java.calls)
        java.rows = []
        self.assertIsNone(door.ask(3))
        self.assertEqual(java.depth, 0)

    def test_an_error_of_java_is_said_and_kodi_lives(self):
        java = FakeJava(refuse='enqueue')
        with tempfile.TemporaryDirectory() as folder:
            path = folder + '/answer.json'
            self.door.answer(['start', 'https://film.invalid/a', {}, '/x', 'x', False], path, self.door.Door(lambda: java.env))
            self.assertIn('SecurityException', json.loads(Path(path).read_text())['error'])
            self.assertEqual((java.error, java.depth), (0, 0))
            (Path(folder) / 'a.part').write_bytes(b'12345')
            self.door.answer(['rename', folder + '/a.part', folder + '/a'], path)
            self.assertEqual(json.loads(Path(path).read_text()), {'answer': 5})
            self.door.answer(['nonsense'], path)
            self.assertIn('error', json.loads(Path(path).read_text()))


if __name__ == '__main__':
    unittest.main()

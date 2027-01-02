"""The build stop for P2P (scripts/android_no_p2p.py) refuses what it must and nothing else. Small made-up apps; the real code's own run is in test_android_copy.py."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import android_no_p2p as stop  # noqa: E402

ELF = b'\x7fELF\x02\x01\x01'
SCAN, DHT = stop.ALLOWED
APP = {SCAN: b"TRACKERS = ('udp://tracker.example.org:1337/announce',)", DHT: b"ROUTERS = (('router.bittorrent.com', 6881),)",
       stop.BOOTSTRAP + 'resources/lib/elementum_download.py': b'"""Shared code that names Elementum."""',
       stop.BOOTSTRAP + 'resources/players/ios.elementum.json': b'{}',
       'lib/arm64-v8a/libkodi.so': ELF + b'output_metadata get_peers'}


def packed(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for name, body in files.items():
            archive.writestr(name if name.startswith('lib/') else 'assets/' + name, body)
    return data.getvalue()


class Files(unittest.TestCase):
    def look(self, **more):
        """The same app as an APK and as a folder: both must say the same."""
        files = {**APP, **{name.replace('|', '/'): body for name, body in more.items()}}
        with tempfile.TemporaryDirectory() as tmp:
            apk, folder = Path(tmp) / 'app.apk', Path(tmp) / 'assets'
            apk.write_bytes(packed(files))
            for name, body in files.items():
                (folder / name).parent.mkdir(parents=True, exist_ok=True)
                (folder / name).write_bytes(body)
            found = stop.files(apk)
            self.assertEqual(found, stop.files(folder))
            return found

    def test_the_app_as_it_is_passes(self):
        self.assertEqual(self.look(), [])

    def test_engine_files_and_add_ons(self):
        for name in ('addons/plugin.video.elementum/addon.xml', 'addons/script.elementum.burst/burst.py', 'addons/service.torrest/addon.xml', 'lib/arm64-v8a/libtorrest.so',
                     'lib/arm64-v8a/libtorrent.so.2.0', 'media/elementum', 'media/bin/elementumd', 'system/Elementum.framework/Info.plist'):
            self.assertTrue(self.look(**{name: b'x'}), name)

    def test_an_engine_under_another_name(self):
        for word in stop.MARKERS:
            self.assertTrue(self.look(**{'lib/arm64-v8a/libhelper.so': ELF + b'..' + word.upper() + b'..'}), word)
        self.assertTrue(self.look(**{'addons/x.y/helper.dat': ELF}))                              # any program outside the lib folder
        inner = packed({'data/helper': ELF + b'libtorrent'})
        self.assertTrue(self.look(**{'addons/x.y/pictures.zip': inner}))
        self.assertTrue(self.look(**{'addons/x.y/pictures.zip': packed({'more.zip': inner})}))
        self.assertTrue(self.look(**{'addons/x.y/pictures.zip': b'PK\x03\x04broken'}))
        self.assertEqual(self.look(**{'python3.11/w64.exe': b'MZ' + bytes(60) + b'PE\0\0'}), [])      # Kodi's own Python has those
        self.assertTrue(self.look(**{'python3.11/w64.exe': b'MZ' + bytes(60) + b'PE\0\0 libtorrent'}))

    def test_tracker_and_dht_addresses_only_in_two_files(self):
        other = stop.BOOTSTRAP + 'resources/lib/other.py'
        for text in ('udp://tracker.example.org:80', 'UDP://[2001:db8::1]:80/announce', 'https://sub.example.org:443/announce', 'http://tracker.example.org:6969/x', 'wss://tracker.example.org:443',
                     'router.bittorrent.com', 'router.utorrent.com', 'dht.transmissionbt.com', 'dht.libtorrent.org'):
            self.assertEqual(len(self.look(**{other: b"A = '" + text.encode() + b"'"})), 1, text)
            self.assertEqual(self.look(**{SCAN: b"A = '" + text.encode() + b"'"}), [], text)
        for text in ("url.startswith('udp://')", 'https://example.org/announcements', "re.findall('/announce')", 'the router. It'):
            self.assertEqual(self.look(**{other: text.encode()}), [], text)
        self.assertTrue(self.look(**{'addons/another.addon/resources/lib/swarm_scan.py': APP[SCAN]}))      # the name alone does not allow it

    def test_an_app_without_the_code_to_test_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'a.txt').write_text('')
            self.assertEqual(len(stop.files(tmp)), 2)

    def test_a_large_app_is_shared_out_and_nothing_is_lost(self):
        files = {**APP, **{'media/%d.bin' % n: bytes(9 << 20) for n in range(7)}, 'media/9.txt': b'udp://tracker.example.org:80', 'media/8': ELF}
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / 'app.apk'
            apk.write_bytes(packed(files))
            self.assertEqual([line.split(':')[0] for line in stop.files(apk)], ['media/8', 'media/9.txt'])


GOOD = {'tried': [], 'control': 1, 'cards': False, **{who: {'switch': [False] * 4, 'permit': [False, ''], 'engine': False, 'peers': [False, False], 'trackers': 0, 'dht': 0,
                                                          'torrent_search': who != 'signed out', 'card': None} for who in ('signed out', 'AllDebrid')}}


class Sends(unittest.TestCase):
    def test_each_way_to_send_is_refused(self):
        self.assertEqual(stop.sends(GOOD), [])
        for change in ({'tried': ['socket']}, {'control': 0}, {'cards': True}, *({who: {**GOOD[who], **one}} for who in ('signed out', 'AllDebrid')
                       for one in ({'switch': [False, True, False, False]}, {'permit': [True, '']}, {'engine': True}, {'peers': [False, True]}, {'trackers': 1}, {'dht': 1})),
                       {'signed out': {**GOOD['signed out'], 'torrent_search': True}}):
            self.assertEqual(len(stop.sends({**GOOD, **change})), 1, change)

    def test_the_finished_apps_own_code_is_what_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / 'app.apk'
            apk.write_bytes(packed(APP))
            seen = []

            def run(folder):
                seen.append((Path(folder) / 'resources/lib/swarm_scan.py').read_bytes())
                return GOOD
            with mock.patch.object(stop, 'run', run):
                self.assertEqual(stop.check(apk), len(APP))
            self.assertEqual(seen, [APP[SCAN]])
            with mock.patch.object(stop, 'run', lambda folder: {**GOOD, 'tried': ['socket']}), self.assertRaises(stop.P2PFound):
                stop.check(apk)
            with self.assertRaises(stop.P2PFound):      # code that does not run proves nothing
                stop.check(apk)

    def test_both_builds_ask_it(self):
        payload = (ROOT / 'scripts/android_payload.py').read_text(encoding='utf-8')
        package = (ROOT / 'scripts/android_package.py').read_text(encoding='utf-8')
        self.assertIn('android_no_p2p.check(assets)', payload)
        self.assertLess(package.index('android_no_p2p.check(app)'), package.index('shutil.move(app, args.output)'))


if __name__ == '__main__':
    unittest.main()

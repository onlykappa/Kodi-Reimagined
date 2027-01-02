"""The Windows build's downloads: pinned address first, then the kept copy, never without the pinned checksum. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io, json, re, sys, tempfile, unittest, urllib.parse, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import source_mirror as mirror
import windows_airplay_libs as libs
import windows_ffmpeg
import windows_payload
import windows_runtime_probe as probe
import windows_sources as sources


def read(name):
    return json.loads((ROOT / 'migration/windows' / name).read_text(encoding='utf-8'))


def everything():
    lock = sources.lock()
    burst = json.loads((ROOT / 'migration/elementum-ios/source-lock.json').read_text(encoding='utf-8'))['burst']
    return [lock['python'], lock['ffmpeg'], read('elementum.json'), read('foundation.json'), burst] + lock['airplay'] + read('youtube.json')


def pinned(spec, data):
    return dict(spec, sha256=mirror.digest(data))


class Down:
    """The internet of a test: addresses in `answers` answer, every other one refuses."""
    def __init__(self, **answers):
        self.answers, self.asked = answers, []

    def __call__(self, url):
        self.asked.append(url)
        side = 'kept' if url.startswith(mirror.BASE + '/') else 'own'
        if side not in self.answers:
            raise OSError('429 ' + side)
        return self.answers[side]


class Take(unittest.TestCase):
    def test_its_own_address_comes_first_and_the_file_is_kept(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ', {mirror.ENV: folder}):
            net = Down(own=b'good', kept=b'good')
            self.assertEqual(sources.take(pinned(read('elementum.json'), b'good'), net), b'good')
            self.assertEqual(len(net.asked), 1)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ['plugin.video.elementum-0.1.123.windows_x64.zip'])

    def test_every_part_comes_from_its_kept_copy_when_its_own_address_fails(self):
        for spec in everything():
            net = Down(kept=b'good')
            self.assertEqual(sources.take(pinned(spec, b'good'), net), b'good')
            self.assertEqual(urllib.parse.unquote(net.asked[-1]), mirror.BASE + '/' + sources.kept_name(spec))

    def test_a_changed_file_at_its_own_address_gives_way_to_the_kept_copy(self):
        self.assertEqual(sources.take(pinned(read('elementum.json'), b'good'), Down(own=b'changed', kept=b'good')), b'good')

    def test_nothing_with_another_checksum_is_used_and_both_reasons_are_named(self):
        for net in (Down(own=b'changed', kept=b'changed'), Down(kept=b'changed'), Down(own=b'changed'), Down()):
            with self.assertRaises(ValueError) as caught:
                sources.take(pinned(read('elementum.json'), b'good'), net)
            self.assertIn('own address failed', str(caught.exception))
            self.assertIn('kept copy', str(caught.exception))


class Lock(unittest.TestCase):
    def test_every_part_has_a_checksum_a_safe_address_and_a_name_of_its_own(self):
        names = [sources.kept_name(spec) for spec in everything()]
        self.assertEqual(len(names), len(set(names)))
        for spec in everything():
            self.assertRegex(spec['sha256'], '^[0-9a-f]{64}$')
            self.assertTrue(spec['url'].startswith('https://'))

    def test_windows_and_android_do_not_overwrite_each_others_player_part(self):
        android = json.loads((ROOT / 'migration/android/youtube.json').read_text(encoding='utf-8'))
        for theirs in re.findall(r'"url": "([^"]+\.zip)"', json.dumps(android)):
            for ours in read('youtube.json'):
                if mirror.asset_name(theirs) == sources.kept_name(ours):
                    self.assertEqual(theirs, ours['url'])

    def test_the_airplay_libraries_have_fixed_versions(self):
        wheels = {x['id']: x for x in sources.lock()['airplay']}
        self.assertEqual((wheels['pyatv']['version'], wheels['srptools']['version']), ('0.18.0', '1.0.1'))
        for wheel in wheels.values():
            self.assertRegex(mirror.asset_name(wheel['url']), r'-(any|win_amd64)\.whl$')


class Builders(unittest.TestCase):
    """Each builder takes its files through take(), and unpacks them where the app looks for them."""
    @staticmethod
    def archive(names):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as z:
            for name in names:
                z.writestr(name, 'x')
        return data.getvalue()

    def test_airplay_libraries(self):
        with tempfile.TemporaryDirectory() as folder:
            target, taken = Path(folder) / 'lib', []

            def take(spec):
                taken.append(spec['id'])
                return self.archive(['python.exe', 'python311._pth'] if spec['id'] == 'python' else [spec['id'] + '/__init__.py'])
            with patch.object(sources, 'take', take), patch.object(sys, 'argv', ['x', '--target', str(target)]), patch('builtins.print'):
                libs.main()
            self.assertEqual(taken, ['python'] + [x['id'] for x in sources.lock()['airplay']])
            self.assertTrue((target / 'py311/pyatv/__init__.py').is_file())
            self.assertEqual((target / 'python311/python311._pth').read_text(), libs.PTH)

    def test_ffmpeg(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'bin'
            with patch.object(sources, 'take', lambda spec: self.archive(['imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe'])), \
                    patch.object(windows_ffmpeg, 'make_test_pattern'), patch.object(sys, 'argv', ['x', '--target', str(target)]), patch('builtins.print'):
                windows_ffmpeg.main()
            self.assertEqual((target / 'ffmpeg.exe').read_bytes(), b'x')
            self.assertIn('Version 3, 29 June 2007', (target / 'LICENSE-ffmpeg-GPL-3.0.txt').read_text(encoding='utf-8'))      # its licence goes with it

    def test_kodis_installer(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(sources, 'take', lambda spec: b'installer'):
            probe.download(read('foundation.json'), Path(folder) / 'kodi.exe')
            self.assertEqual((Path(folder) / 'kodi.exe').read_bytes(), b'installer')

    def test_no_windows_builder_downloads_past_it(self):
        for name in ('windows_payload', 'windows_airplay_libs', 'windows_ffmpeg'):
            text = (ROOT / 'scripts' / (name + '.py')).read_text(encoding='utf-8')
            self.assertNotIn('review.fetch(', text, name)
            self.assertNotIn("'pip'", text, name)
            self.assertNotIn('urlopen', text, name)


if __name__ == '__main__':
    unittest.main()

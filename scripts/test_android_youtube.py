"""YouTube for the trailers in the Android app (Sir, 2026-12-28). No network: small made-up archives stand in for Kodi's."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'migration/android/bootstrap')]
import android_payload  # noqa: E402
import android_rig  # noqa: E402
import android_youtube as yt  # noqa: E402


def made(spec, extra=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr(spec['id'] + '/addon.xml', '<addon id="%s" version="%s"/>' % (spec['id'], spec['version']))
        z.writestr(spec['id'] + '/resources/a.txt', 'a')
        if spec.get('library'):
            z.writestr('%s/%s' % (spec['id'], spec['library']), b'\x7fELFplayer')
        for name in extra or ():
            z.writestr(name, 'x')
    return out.getvalue()


class Packing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.assets = Path(tmp.name) / 'assets'
        (self.assets / 'system').mkdir(parents=True)
        (self.assets / 'addons').mkdir()
        self.manifest = self.assets / 'system/addon-manifest.xml'
        self.manifest.write_text('<addons><addon>xbmc.python</addon><addon optional="true">%s</addon></addons>' % yt.YOUTUBE)
        (self.assets / 'addons' / yt.YOUTUBE).mkdir()
        (self.assets / 'addons' / yt.YOUTUBE / 'addon.xml').write_text('<addon id="%s"/>' % yt.YOUTUBE)      # as the shared assembly leaves it
        self.got = {yt.PLAYER['id']: made(yt.PLAYER)}
        change = mock.patch.object(yt, '_got', self.got)
        change.start()
        self.addCleanup(change.stop)

    def test_the_player_part_joins_youtube_and_kodi_switches_it_on(self):
        yt.add(self.assets)
        listed = {n.text: n.get('optional') for n in ET.parse(self.assets / 'system/addon-manifest.xml').getroot()}
        self.assertEqual(listed, {'xbmc.python': None, 'inputstream.adaptive': 'true', 'plugin.video.youtube': 'true'})
        self.assertTrue((self.assets / 'addons/inputstream.adaptive/resources/a.txt').is_file())
        self.assertEqual(list(self.assets.rglob('*.so')), [], 'a native file belongs in the lib folder of the APK')
        with self.assertRaises(ValueError):
            yt.add(self.assets)

    def test_kodis_own_list_may_name_the_player_part_already(self):
        self.manifest.write_text('<addons><addon optional="true">inputstream.adaptive</addon><addon optional="true">%s</addon></addons>' % yt.YOUTUBE)
        yt.add(self.assets)
        self.assertEqual([n.text for n in ET.parse(self.manifest).getroot()], ['inputstream.adaptive', yt.YOUTUBE])

    def test_without_youtube_the_build_stops(self):
        self.manifest.write_text('<addons/>')
        with self.assertRaises(ValueError):
            yt.add(self.assets)

    def test_a_file_outside_the_add_on_is_refused(self):
        self.got[yt.PLAYER['id']] = made(yt.PLAYER, ['inputstream.adaptive/../../x'])
        with self.assertRaises(ValueError):
            yt.add(self.assets)

    def test_a_short_dropout_is_tried_again(self):
        data, answers, waits = b'part', [OSError('busy'), OSError('busy')], []
        spec = {'id': 'made.up', 'url': 'https://example.invalid/part.zip', 'sha256': hashlib.sha256(b'part').hexdigest()}

        def answer(*_a, **_k):
            if answers:
                raise answers.pop()
            return io.BytesIO(data)
        with mock.patch.object(yt.urllib.request, 'urlopen', answer), mock.patch.object(yt.time, 'sleep', waits.append):
            self.assertEqual((yt.fetch(spec), waits), (data, [5, 10]))
            answers[:] = [OSError('gone')] * 4
            with self.assertRaises(OSError):
                yt.fetch(dict(spec, id='made.up.too'))

    def test_the_kept_copy_when_the_mirror_fails(self):
        kept = yt.source_mirror.BASE + '/made.up-1.android-aarch64.zip'
        spec = {'id': 'made.up', 'url': 'https://example.invalid/made.up-1.zip', 'kept': 'made.up-1.android-aarch64.zip', 'sha256': hashlib.sha256(b'part').hexdigest()}

        def ask(mirror, copy):
            """-> what fetch gives, and the addresses it asked."""
            asked = []

            def answer(url, **_k):
                asked.append(url)
                given = copy if url == kept else mirror
                if isinstance(given, Exception):
                    raise given
                return io.BytesIO(given)
            self.got.pop('made.up', None)
            with mock.patch.object(yt.urllib.request, 'urlopen', answer), mock.patch.object(yt.time, 'sleep'), mock.patch('builtins.print'):
                try:
                    return yt.fetch(spec), asked
                except (OSError, ValueError) as error:
                    self.assertNotIn('made.up', self.got)
                    return error, asked
        self.assertEqual(ask(b'part', b'part'), (b'part', [spec['url']]))      # the mirror is right: the copy is not asked
        self.assertEqual(ask(OSError('gone'), b'part'), (b'part', [spec['url']] * 4 + [kept]))
        self.assertEqual(ask(b'a web page', b'part'), (b'part', [spec['url'], kept]))
        self.assertEqual(str(ask(OSError('gone'), b'Windows file')[0]), 'gone')      # the checksum decides for the copy too
        self.assertEqual(str(ask(OSError('gone'), OSError('no copy'))[0]), 'gone')

    def test_the_kept_copy_has_a_name_of_its_own(self):
        self.assertEqual(yt.PLAYER['kept'], '%s-%s.android-aarch64.zip' % (yt.PLAYER['id'], yt.PLAYER['version']))
        self.assertNotEqual(yt.PLAYER['kept'], yt.source_mirror.asset_name(yt.PLAYER['url']))      # the name Windows' archive has at Kodi as well

    def test_another_file_than_the_pinned_one_is_refused(self):
        self.got.clear()
        with mock.patch.object(yt.urllib.request, 'urlopen', lambda *_a, **_k: io.BytesIO(b'other')):
            with self.assertRaises(ValueError):
                yt.fetch(yt.PLAYER)
            self.assertEqual(self.got, {})
            with self.assertRaises(ValueError):
                yt.library('arm64-v8a')

    def test_the_native_file_is_for_the_phone_only(self):
        self.assertEqual(yt.library('arm64-v8a'), ('lib/arm64-v8a/libinputstream.adaptive.so', b'\x7fELFplayer'))
        self.assertIsNone(yt.library('x86'))

    def test_the_apk_holds_the_native_file_once_the_player_part_is_packed(self):
        home = self.assets.parent
        with zipfile.ZipFile(home / 'official.apk', 'w') as z:
            z.writestr('AndroidManifest.xml', 'old')
        for packed in (False, True):
            if packed:
                yt.add(self.assets)
            with mock.patch.object(android_rig, 'HOME', home), mock.patch.object(android_rig, 'fetch', lambda abi: home / 'official.apk'), \
                    mock.patch.object(android_rig, 'upright', lambda data: (data, 2)), mock.patch.object(android_rig.subprocess, 'run'), \
                    mock.patch.object(android_rig, 'allow_installs', lambda data: data), mock.patch.object(android_rig, 'allow', lambda data, name: data), mock.patch.object(Path, 'unlink'):
                android_rig.portrait('arm64-v8a', self.assets, None, (home / 'key', 'x'))
            with zipfile.ZipFile(home / 'raw.apk') as z:
                self.assertEqual('lib/arm64-v8a/libinputstream.adaptive.so' in z.namelist(), packed)

    def test_windows_and_android_carry_the_same_player_part(self):
        windows = {s['id']: s for s in json.loads((ROOT / 'migration/windows/youtube.json').read_text())}
        self.assertEqual(windows[yt.PLAYER['id']]['version'], yt.PLAYER['version'])


class Start(unittest.TestCase):
    """What the shared service does for the packed YouTube is tested in test_phone_youtube.py; here only that Android adds no second one."""
    def test_android_changes_nothing_of_its_own_there(self):
        self.assertEqual([n for n, old, new in android_payload.FIXES if 'youtube' in (old + new).lower()], [])


class Inputs(unittest.TestCase):
    def test_android_gets_the_iphones_parts_without_airplay(self):
        import fetch_elementum_inputs as shared
        import fetch_subtitle_fonts
        import provider_addons
        asked = []

        def get(url):
            asked.append(url)
            return b'part'
        real = shared.run
        lock = {'modules': [], 'extras': {yt.YOUTUBE: {'version': '1', 'install': 'app', 'url': 'https://x/y.zip', 'sha256': hashlib.sha256(b'part').hexdigest()}}}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(shared, 'run', lambda out, airplay: real(Path(out), lock=lock, get=get, modules=lambda specs, dest: dest.mkdir(parents=True), airplay=airplay)), \
                mock.patch.object(provider_addons, 'run', lambda out: asked.append('providers')), mock.patch.object(fetch_subtitle_fonts, 'run', lambda out: asked.append('fonts')):
            parts = android_payload.inputs(tmp)
            self.assertEqual(asked, ['https://x/y.zip', 'providers', 'fonts'])
            self.assertTrue((parts['elementum'] / 'extras-app' / (yt.YOUTUBE + '.zip')).is_file())
            self.assertFalse((parts['elementum'] / 'frameworks').exists())

    def test_the_one_part_of_our_own_comes_from_the_repository_that_builds(self):
        """The Kodi library: a release of the private repository, asked with the build's own token. Nothing of ours is asked at a public address."""
        own = json.loads((ROOT / 'migration/android/foundation.json').read_text(encoding='utf-8'))['kodi']['library']
        self.assertTrue(own['release'])
        for path in ('.github/workflows/android-rig.yml', 'migration/android/private-build/android-test-build.yml'):
            text = (ROOT / path).read_text(encoding='utf-8')
            self.assertIn('gh release download "${{ steps.own.outputs.release }}" --repo "$GITHUB_REPOSITORY"', text)
            self.assertNotIn('kodi-reimagined-components', text)

    def test_the_assembly_is_given_all_of_them(self):
        """They were missing until 2026-12-29: no "Choose a version" page, ResolveURL, sports add-ons or subtitle fonts on Android."""
        import inspect
        import build_customized_ipa
        with mock.patch('fetch_elementum_inputs.run', lambda *a, **k: None), mock.patch('provider_addons.run', lambda *a: None), mock.patch('fetch_subtitle_fonts.run', lambda *a: None):
            names = set(android_payload.inputs('x'))
        self.assertEqual(names, {'elementum', 'providers', 'fonts'})
        self.assertLessEqual(names, set(inspect.signature(build_customized_ipa.prepare).parameters))
        self.assertIn("**inputs(output / 'inputs')", inspect.getsource(android_payload.build))


class Finished(unittest.TestCase):
    """The build stops when a pinned part is missing or a dropped one is there (parts_there)."""
    def app(self, tmp):
        import build_customized_ipa as ipa
        import provider_addons
        assets = Path(tmp) / 'assets'
        lock = json.loads((ROOT / 'migration/elementum-ios/source-lock.json').read_text(encoding='utf-8'))
        names = {n for spec in lock['modules'] for n in spec['trees']} | {n for n in lock['extras'] if n not in ipa.PHONE_LEFT_OUT}
        names |= {spec['id'] for spec in provider_addons.phone_lock()['packages']} | {'inputstream.adaptive'}
        for name in names:
            (assets / 'addons' / name).mkdir(parents=True)
            (assets / 'addons' / name / 'addon.xml').write_text('<addon/>')
        boot = assets / 'addons' / ipa.BOOT / 'resources'
        fonts = json.loads((ROOT / 'migration/subtitle-fonts/source-lock.json').read_text(encoding='utf-8'))['fonts']
        self.assertEqual(len(fonts), 5)
        for path in [boot / 'lib/deck_picker.py', *(boot / 'lib' / name for name in android_payload.OWN), *(boot / 'skins/Default' / rel for rel in ipa.deck_page_files()), *(assets / 'media/Fonts' / f['file'] for f in fonts)]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('x')
        (assets / 'system').mkdir()
        self.listed(assets, names)
        return assets, names

    def listed(self, assets, names):
        (assets / 'system/addon-manifest.xml').write_text('<addons>%s</addons>' % ''.join('<addon>%s</addon>' % n for n in sorted(names)))

    def test_each_missing_part_stops_the_build_by_name(self):
        for gone in ('addons/plugin.video.youtube', 'addons/inputstream.adaptive', 'addons/script.module.resolveurl', 'addons/script.module.jetextractors', 'media/Fonts',
                     'addons/service.kodi.ios.bootstrap/resources/lib/deck_picker.py', 'addons/service.kodi.ios.bootstrap/resources/lib/android_first.py', 'addons/service.kodi.ios.bootstrap/resources/skins'):
            with self.subTest(gone), tempfile.TemporaryDirectory() as tmp:
                assets, _names = self.app(tmp)
                android_payload.parts_there(assets)
                (assets / gone).rename(Path(tmp) / 'away')
                with self.assertRaisesRegex(ValueError, 'Not in the Android app'):
                    android_payload.parts_there(assets)

    def test_a_part_kodi_does_not_switch_on_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            assets, names = self.app(tmp)
            self.listed(assets, names - {yt.YOUTUBE})
            with self.assertRaisesRegex(ValueError, 'plugin.video.youtube .not switched on'):
                android_payload.parts_there(assets)

    def test_a_dropped_part_stops_the_build(self):
        for extra in ('addons/plugin.video.elementum', 'addons/script.elementum.burst', 'addons/plugin.video.jacktook', 'addons/repository.loop', 'system/KodiAirPlay.framework'):
            with self.subTest(extra), tempfile.TemporaryDirectory() as tmp:
                assets, _names = self.app(tmp)
                (assets / extra).mkdir(parents=True)
                with self.assertRaisesRegex(ValueError, 'Still in the Android app'):
                    android_payload.parts_there(assets)

    def test_the_list_names_every_module_of_androids_own(self):
        # A new file belongs in one of the two lists, never in both: packed, or written and not packed yet.
        self.assertEqual(sorted(android_payload.OWN + android_payload.NOT_PACKED_YET), sorted(p.name for p in (ROOT / 'migration/android/bootstrap').glob('*.py')))

    def test_the_build_asks(self):
        import inspect
        text = inspect.getsource(android_payload.build)
        self.assertLess(text.index('android_youtube.add(assets)'), text.index('parts_there(assets)'))


if __name__ == '__main__':
    unittest.main()

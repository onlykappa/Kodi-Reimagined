"""Portable test package: contents, audit, repeatability. Fixture installation, not real Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import zipfile
from unittest import mock
import windows_initialize as win
import windows_package as pack


class Package(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name);self.install = base / 'Kodi';self.source = base / 'input';self.out = base / 'out'
        self.install.mkdir();self.source.mkdir()
        (self.install / 'kodi.exe').write_bytes(b'native fixture')
        (self.install / 'system').mkdir()
        (self.install / 'system/addon-manifest.xml').write_text('<addons/>')
        def addon(root, name, requires=''):
            folder = root / name;folder.mkdir(parents=True)
            (folder / 'addon.xml').write_text('<addon id="%s" version="3.0.0"><requires>%s</requires></addon>' % (name, requires))
        addon(self.install / 'addons', 'xbmc.python')
        addon(self.source, win.SKIN, '<import addon="xbmc.python" version="3.0.0"/>')
        (self.source / win.SKIN / '1080i').mkdir()
        (self.source / win.SKIN / '1080i/Home.xml').write_text('<window/>')
        # The ready-made skin files can never fit this made-up skin. Their warning, printed by every test here, was read as a fault of the real package (2026-12-31); the real
        # build prints it, and test_windows_bake tests it.
        quiet = mock.patch.object(win, 'print', lambda *words, **how: None, create=True);quiet.start();self.addCleanup(quiet.stop)

    @unittest.skipUnless(os.name == 'nt', 'Windows resource API')
    def test_the_peer_engine_is_named_and_keeps_the_checksum_the_plugin_reads(self):
        """PC 2026-12-20, build b82471e9: naming the engine dropped its trailing checksum and the engine never started."""
        trailer = b'27742375be570eb2dc5417e988d64f38fd4821c0\n'
        engine = self.source / 'elementum.exe'
        shutil.copy(sys.executable, engine)
        with open(engine, 'ab') as handle:
            handle.write(b'\0' * (1 << 20))   # the package only names engines over 1 MB
            handle.write(trailer)
        folder = self.install / 'addons' / 'plugin.video.elementum' / 'resources' / 'bin' / 'windows_x64'
        folder.mkdir(parents=True)
        shutil.copy(engine, folder / 'elementum.exe')
        target, digest, count = pack.build(self.install, self.source, self.out)
        with zipfile.ZipFile(target) as z:
            name = [n for n in z.namelist() if n.endswith('windows_x64/elementum.exe')]
            self.assertTrue(name)
            data = z.read(name[0])
        self.assertTrue(data.endswith(trailer))
        self.assertIn('Kodi Reimagined (peer engine)'.encode('utf-16-le'), data)

    def test_a_file_changed_after_staging_is_resealed_in_the_startup_manifest(self):
        """PC 2026-12-20: the named engine no longer matched windows-manifest.json, so the app's own package check failed on every launch."""
        import hashlib
        work = Path(self.temp.name) / 'work'
        exe = work / 'addons/plugin.video.elementum/resources/bin/windows_x64/elementum.exe'
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b'before')
        files = {'addons/plugin.video.elementum/resources/bin/windows_x64/elementum.exe': hashlib.sha256(b'before').hexdigest(), 'other.py': 'x'}
        (work / 'windows-manifest.json').write_text(json.dumps({'files': files, 'revision': 'old', 'addons': []}))
        exe.write_bytes(b'after, with a name')
        self.assertEqual(pack.reseal(work, [exe]), 1)
        manifest = json.loads((work / 'windows-manifest.json').read_text())
        self.assertEqual(manifest['files']['addons/plugin.video.elementum/resources/bin/windows_x64/elementum.exe'], hashlib.sha256(b'after, with a name').hexdigest())
        self.assertEqual(manifest['files']['other.py'], 'x')
        self.assertEqual(manifest['revision'], hashlib.sha256(json.dumps(manifest['files'], sort_keys=True).encode()).hexdigest())
        self.assertEqual(pack.reseal(work, [work / 'not-listed.exe']), 0)

    def test_zip_has_launcher_profile_manifest_and_no_private_files(self):
        target, digest, count = pack.build(self.install, self.source, self.out)
        with zipfile.ZipFile(target) as z:
            names = z.namelist()
            prefix = pack.NAME + '/'
            for need in ('Start Reimagined.cmd', 'README-TEST.txt', 'PACKAGE-MANIFEST.json', 'kodi.exe', 'portable_data/userdata/guisettings.xml'):
                self.assertIn(prefix + need, names)
            for need in ('THIRD-PARTY-NOTICES.txt', 'LICENSES/README.md', 'LICENSES/GPL-2.0-or-later'):      # LICENSE.md of Kodi points at the last two; its own package has none
                self.assertEqual(z.read(prefix + need), (pack.LICENCES / need).read_bytes())
            manifest = json.loads(z.read(prefix + 'PACKAGE-MANIFEST.json'))
        self.assertFalse(manifest['accounts_included'])
        self.assertTrue(manifest['test_package'])
        self.assertTrue((self.out / (pack.NAME + '.zip.sha256')).read_text().startswith(digest))
        self.assertEqual(pack.audit(self.install), [])

    def test_the_prebaked_rows_are_allowed_and_other_account_data_is_not(self):
        """windows_prebake.py writes public lists and skin flags into the profile; any other addon_data file stays refused."""
        data = self.install / 'portable_data/userdata/addon_data'
        (data / 'plugin.video.kodi.ios.watch/listings').mkdir(parents=True)
        (data / 'plugin.video.kodi.ios.watch/listings/r1.json').write_text('{}')
        (data / 'skin.arctic.fuse.3').mkdir()
        (data / 'skin.arctic.fuse.3/settings.xml').write_text('<settings/>')
        self.assertEqual(pack.audit(self.install), [])
        (data / 'plugin.googledrive').mkdir()
        (data / 'plugin.googledrive/accounts.json').write_text('{}')
        self.assertEqual(len(pack.audit(self.install)), 1)

    def test_same_input_gives_same_bytes(self):
        a = pack.build(self.install, self.source, self.out / 'a')[1]
        b = pack.build(self.install, self.source, self.out / 'b')[1]
        self.assertEqual(a, b)

    def test_given_install_is_left_alone_and_logs_or_tokens_are_refused(self):
        pack.build(self.install, self.source, self.out)
        self.assertFalse((self.install / 'portable_data').exists())
        (self.install / 'kodi.log').write_text('private')
        with self.assertRaises(ValueError):
            pack.build(self.install, self.source, self.out / 'again')

    def test_public_seed_databases_in_addons_are_allowed_but_not_in_the_profile(self):
        base = Path(self.temp.name) / 'db'
        (base / 'addons/context.x').mkdir(parents=True);(base / 'addons/context.x/info.db').write_bytes(b'seed')
        self.assertEqual(pack.audit(base), [])
        (base / 'portable_data/userdata').mkdir(parents=True);(base / 'portable_data/userdata/watched.db').write_bytes(b'x')
        self.assertEqual(pack.audit(base), ['portable_data/userdata/watched.db'])

    def test_profile_account_data_is_refused(self):
        profile = Path(self.temp.name) / 'p'
        (profile / 'portable_data/userdata/addon_data/x').mkdir(parents=True)
        (profile / 'portable_data/userdata/addon_data/x/a.txt').write_text('t')
        self.assertTrue(pack.audit(profile))


class ProbeNavigation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        log = self.home / 'portable_data/kodi.log'
        log.parent.mkdir(parents=True)
        log.write_text('Native fixture start\n')

    def test_real_root_log_is_required_instead_of_silently_reading_missing_temp_log(self):
        import windows_package_probe as probe
        self.assertEqual(probe.log_lines(self.home), ['Native fixture start'])
        (self.home / 'portable_data/kodi.log').unlink()
        with self.assertRaises(RuntimeError):
            probe.log_lines(self.home)

    def test_close_waits_for_slow_modal_to_return_home(self):
        import windows_package_probe as probe
        windows = [{'id': 13003}] * 11 + [{'id': 10000}]
        with mock.patch.object(probe, 'current_window', side_effect=windows), \
                mock.patch.object(probe, 'rpc') as rpc, mock.patch.object(probe.time, 'sleep'):
            self.assertTrue(probe.close_pages())
        self.assertEqual(rpc.call_count, 11)

    def test_failed_close_does_not_open_another_page(self):
        import windows_package_probe as probe
        with mock.patch.object(probe, 'PAGES', ('notifications', 'sports')), \
                mock.patch.object(probe, 'rpc') as rpc, mock.patch.object(probe.time, 'sleep'), \
                mock.patch.object(probe, 'close_pages', return_value=False), \
                mock.patch.object(probe, 'current_window', return_value={'id': 13003}):
            with self.assertRaisesRegex(RuntimeError, 'did not close'):
                probe.open_pages(self.home)
        self.assertEqual(rpc.call_count, 1)
        self.assertEqual(rpc.call_args[0][1]['params'], ['notifications'])

    def test_menus_allow_cold_start_but_still_require_actual_selection_window(self):
        import windows_package_probe as probe
        state = {'menu': False, 'polls': 0}
        waits = []
        def rpc(*args):
            state.update(menu=True, polls=0)
        def window():
            state['polls'] += 1
            waits.append(state['polls'])
            return {'id': 12000 if state['menu'] and state['polls'] >= 12 else 13003}
        with mock.patch.object(probe, 'PAGES', ()), mock.patch.object(probe, 'rpc', side_effect=rpc), \
                mock.patch.object(probe.time, 'sleep'), mock.patch.object(probe, 'close_pages', return_value=True), \
                mock.patch.object(probe, 'current_window', side_effect=window):
            result = probe.open_pages(self.home)
        self.assertEqual(set(result), {'uindex_browse', 'saved_sources'})
        self.assertGreaterEqual(max(waits), 12)

    def test_busy_window_for_thirty_seconds_never_counts_as_a_menu(self):
        import windows_package_probe as probe
        with mock.patch.object(probe, 'PAGES', ()), mock.patch.object(probe, 'rpc'), \
                mock.patch.object(probe.time, 'sleep') as sleep, \
                mock.patch.object(probe, 'current_window', return_value={'id': 13003}):
            with self.assertRaisesRegex(RuntimeError, 'menu did not open'):
                probe.open_pages(self.home)
        self.assertEqual(sleep.call_count, 30)


class LogTail(unittest.TestCase):
    def test_a_build_that_stops_early_says_so_and_a_log_gives_its_lines(self):
        """The build stopped in the pages step (2026-12-31) and the result said only 'unreadable: UnboundLocalError'."""
        import windows_package_probe as probe
        self.assertIn('before Kodi was unpacked', probe.log_tail(None))
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(probe.log_tail(Path(folder)), [])
            (Path(folder) / 'portable_data').mkdir()
            (Path(folder) / 'portable_data/kodi.log').write_text('one\nApplication stopped\n', encoding='utf-8')
            self.assertEqual(probe.log_tail(Path(folder)), ['Application stopped'])


class Google(unittest.TestCase):
    """A final without Google's values looks whole, and nobody can sign in to Drive."""
    BOTH = {'GOOGLE_DESKTOP_CLIENT_ID': 'made-up-id', 'GOOGLE_DESKTOP_CLIENT_SECRET': 'made-up'}

    def test_without_the_values_only_a_named_test_package_is_built(self):
        import windows_package_probe as probe
        self.assertTrue(probe.google_wanted(dict(self.BOTH)))
        self.assertTrue(probe.google_wanted(dict(self.BOTH, PACKAGE_KIND=probe.TEST_PACKAGE)))
        for env in ({}, dict(self.BOTH, GOOGLE_DESKTOP_CLIENT_ID=''), dict(self.BOTH, GOOGLE_DESKTOP_CLIENT_SECRET=' ')):
            for kind in ('', 'test', 'release'):
                with self.assertRaises(RuntimeError) as caught:
                    probe.google_wanted(dict(env, PACKAGE_KIND=kind))
                self.assertNotIn('made-up', str(caught.exception))
            self.assertFalse(probe.google_wanted(dict(env, PACKAGE_KIND=probe.TEST_PACKAGE)))

    @unittest.skipUnless(os.name == 'nt', 'the build itself runs on Windows only')
    def test_the_build_stops_before_anything_is_downloaded(self):
        import windows_package_probe as probe
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(probe, 'ROOT', Path(folder)), mock.patch.object(probe, 'download') as download, \
                mock.patch('builtins.print'), \
                mock.patch.dict(os.environ, {'RUNNER_TEMP': folder, 'GOOGLE_DESKTOP_CLIENT_ID': '', 'GOOGLE_DESKTOP_CLIENT_SECRET': '', 'PACKAGE_KIND': ''}):
            self.assertEqual(probe.main(), 1)
            result = json.loads((Path(folder) / 'windows-package-evidence/result.json').read_text(encoding='utf-8'))
        download.assert_not_called()
        self.assertIn('Google Drive', result['error'])

    def test_the_finished_package_is_looked_at_too(self):
        import windows_package_probe as probe
        name = 'Kodi/addons/script.module.clouddrive.common/clouddrive/common/remote/google_direct.json'
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'p.zip'
            for held in (None, {'client_id': 'made-up-id', 'client_secret': ''}, {'client_id': 'made-up-id', 'client_secret': 'made-up'}):
                with zipfile.ZipFile(package, 'w') as archive:
                    archive.writestr(name if held else 'Kodi/kodi.exe', json.dumps(held))
                if held and held['client_secret']:
                    self.assertEqual(probe.check_google(package), 'in the package')
                else:
                    self.assertRaises(RuntimeError, probe.check_google, package)


class Release(unittest.TestCase):
    """The real one is built where the runs are counted from 1: its number comes from the code, and nothing in it says test."""
    KIND = {'PACKAGE_KIND': pack.RELEASE, 'GITHUB_RUN_NUMBER': '24'}

    def test_a_release_has_its_own_number_above_every_package_that_is_out(self):
        for number in (None, 0, 239, pack.LAST_OUT, '241', True):
            with self.subTest(number=number), mock.patch.object(pack, 'BUILD', number):
                self.assertRaises(RuntimeError, pack.build_number, self.KIND)
        with mock.patch.object(pack, 'BUILD', 9999):
            self.assertEqual(pack.build_number(self.KIND), 9999)
            self.assertEqual(pack.build_number({'GITHUB_RUN_NUMBER': '240'}), 240)      # a test package keeps the one of its workflow
        self.assertEqual(pack.build_number({}), 0)

    def test_the_release_on_its_way_has_the_safe_update(self):
        since = json.loads((pack.ROOT / 'migration/windows/safe-update-since.json').read_text(encoding='utf-8'))['first_build_with_safe_update']
        self.assertTrue(type(since) is int and since <= pack.build_number(self.KIND), since)

    def test_the_package_names_itself_by_what_it_is(self):
        import windows_installer
        for env, publisher in (({}, 'AppPublisher=Kodi Reimagined test build\n'), (self.KIND, 'AppPublisher=Kodi Reimagined\n')):
            with mock.patch.dict(os.environ, dict({'PACKAGE_KIND': ''}, **env)):
                self.assertIn(publisher, windows_installer.script('C:/pkg', 'C:/out', '1.5', 241))
        self.assertNotIn('test', (pack.RELEASE_README % '1.5').lower())

    def test_provenance_must_say_that_google_is_in(self):
        import windows_package_probe as probe
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'p.zip'
            for text, good in ((None, False), ('{}', False), ('{"google_client_configured": false}', False), ('{"google_client_configured": true}', True)):
                with zipfile.ZipFile(package, 'w') as archive:
                    archive.writestr(pack.NAME + '/kodi.exe', 'x')
                    if text:
                        archive.writestr(pack.NAME + '/windows-provenance.json', text)
                with self.subTest(text=text):
                    if good:
                        self.assertIs(probe.check_provenance(package), True)
                    else:
                        self.assertRaises(RuntimeError, probe.check_provenance, package)


class ReadyMade(unittest.TestCase):
    """Skin files that no longer fit are left out by the packer with a warning nobody reads: a release must be red then."""
    def test_a_release_needs_them_and_a_test_package_only_says_so(self):
        import windows_package_probe as probe
        skin = 'Kodi/addons/skin.arctic.fuse.3/'
        good = {skin + 'kodi-includes-built.json': '{"baked": true}', 'Kodi/portable_data/userdata/addon_data/service.kodi.windows.bootstrap/skin_includes.json': '{"baked": true}',
                skin + '1080i/script-skinviewtypes-includes.xml': '<includes><expression name="a">true</expression></includes>',
                skin + '1080i/script-skinvariables-generator-includes-.xml': '<includes><include name="a"/></includes>'}
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'p.zip'
            def pack(files):
                with zipfile.ZipFile(package, 'w') as archive:
                    archive.writestr('Kodi/kodi.exe', 'x')
                    for name, text in files.items():
                        archive.writestr(name, text)
            pack(good)
            self.assertEqual(probe.check_ready_made(package, {}), 'ready-made')
            for name in good:
                for text in (None, '{"baked": false}' if name.endswith('.json') else '<includes/>'):
                    files = dict(good, **{name: text})
                    pack({key: value for key, value in files.items() if value is not None})
                    with self.subTest(name=name, text=text):
                        for kind in ('', 'test', 'release'):
                            with self.assertRaises(RuntimeError) as caught:
                                probe.check_ready_made(package, {'PACKAGE_KIND': kind})
                            self.assertIn(name.rsplit('/', 1)[1], str(caught.exception))
                        self.assertIn('windows_bake.py capture', probe.check_ready_made(package, {'PACKAGE_KIND': probe.TEST_PACKAGE}))


class Converter(unittest.TestCase):
    def test_a_package_without_ffmpeg_stops_the_build(self):
        import windows_package_probe as probe
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'p.zip'
            name = 'Kodi/addons/service.kodi.windows.bootstrap/bin/ffmpeg.exe'
            for held, data in ((False, b''), (True, b''), (True, b'MZ')):
                with zipfile.ZipFile(package, 'w') as archive:
                    archive.writestr(name if held else 'Kodi/kodi.exe', data)
                if data:
                    self.assertEqual(probe.check_converter(package), 2)
                else:
                    self.assertRaises(RuntimeError, probe.check_converter, package)


class Licences(unittest.TestCase):
    """The converter is GPL: the package says so, holds its licence and says where its source is (2026-12-31: none of it was there)."""

    def test_the_notices_are_about_the_converter_that_is_pinned(self):
        text = (pack.LICENCES / 'THIRD-PARTY-NOTICES.txt').read_text(encoding='utf-8')
        pinned = json.loads((pack.ROOT / 'migration/windows/build-sources.json').read_text(encoding='utf-8'))['ffmpeg']
        for need in (pinned['id'] + ' ' + pinned['version'], pinned['sha256'], 'GNU General Public License, version 3 or later', 'https://github.com/FFmpeg/FFmpeg/commit/', 'x264', '--enable-gpl'):
            self.assertIn(need, text)      # another converter: write its notices first

    def test_every_text_kodis_overview_names_is_there(self):
        import re
        names = re.findall(r'^\* \*\*\[[^]]+\]\(([^)]+)\)', (pack.LICENCES / 'LICENSES/README.md').read_text(encoding='utf-8'), re.M)
        self.assertIn('GPL-2.0-or-later', names)
        for name in names:
            self.assertGreater((pack.LICENCES / 'LICENSES' / name).stat().st_size, 1000, name)

    def test_a_package_without_them_stops_the_build(self):
        import windows_package_probe as probe
        exe = b'MZ'
        whole = {'THIRD-PARTY-NOTICES.txt': hashlib.sha256(exe).hexdigest(), 'LICENSES/README.md': 'x', 'LICENSES/GPL-2.0-or-later': 'x',
                 probe.CONVERTER: exe, probe.CONVERTER.replace('ffmpeg.exe', 'LICENSE-ffmpeg-GPL-3.0.txt'): 'x'}
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'p.zip'

            def check(files):
                with zipfile.ZipFile(package, 'w') as archive:
                    for name, data in files.items():
                        archive.writestr(pack.NAME + '/' + name, data)
                return probe.check_licences(package)
            self.assertEqual(check(whole), 'in the package')
            for name in whole:
                self.assertRaises(RuntimeError, check, {k: v for k, v in whole.items() if k != name})
            self.assertRaises(RuntimeError, check, dict(whole, **{probe.CONVERTER: b'another one'}))      # the notices are about a different program


if __name__ == '__main__':
    unittest.main()

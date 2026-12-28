"""Portable test package: contents, audit, repeatability. Fixture installation, not real Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import zipfile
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


if __name__ == '__main__':
    unittest.main()

"""An app that updates gets the files of ours that only the package has (skin_extras.py), through the real start (bootstrap.stage_skins) as an iPhone and as an Android device."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import shared_files
sys.path.insert(1, str(shared_files.LIB))
sys.path.insert(1, str(shared_files.ROOT / 'migration/android/bootstrap'))
import android_skin
import skin_extras

SKIN = 'skin.arctic.fuse.3'
ADDON = '<addon id="%s" version="3.4.8"/>' % SKIN
HOME, PAGE, PICTURE = skin_extras.HOME, 'tablet/IOSWinSettings.xml', 'extras/icons/win.png'


def fresh(android):
    """bootstrap.py as the device has it."""
    spec = importlib.util.spec_from_file_location('extras_bootstrap', shared_files.LIB / 'bootstrap.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if android:
        android_skin.use(vars(module))
    return module


class Update(unittest.TestCase):
    android = False

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.folder, self.count, self.log = Path(holder.name).resolve(), 0, []
        self.skin = self.folder / 'home/addons' / SKIN
        self.boot = fresh(self.android)
        fit = mock.patch.object(android_skin, 'fit')      # the phone's own pages are not the matter here
        fit.start()
        self.addCleanup(fit.stop)

    def package(self, files):
        """A package with these files of ours (None: made without --sideways) -> the start's own list entry for it."""
        self.count += 1
        root = self.folder / ('app%d/apk/assets/addons' % self.count)
        skin = root / SKIN
        for name, text in {'addon.xml': ADDON, '1080i/Home.xml': 'Fuse %d' % self.count, **(files or {})}.items():
            (skin / name).parent.mkdir(parents=True, exist_ok=True)
            (skin / name).write_text(text, encoding='utf-8')
        item = {'id': SKIN, 'version': '3.4.8'}
        if files is not None:
            item['own_files'] = skin_extras.write_list(skin, files)
        self.seed = root / 'service.kodi.ios.bootstrap/seed'
        self.seed.mkdir(parents=True)
        if self.android:
            self.apk = self.folder / ('app%d.apk' % self.count)
            with zipfile.ZipFile(self.apk, 'w') as archive:
                for path in skin.rglob('*'):
                    if path.is_file():
                        archive.write(path, 'assets/addons/%s/%s' % (SKIN, path.relative_to(skin).as_posix()))
            (skin / 'addon.xml').write_text('<changed/>')        # Kodi's unpacked copy is not to be trusted
            for name in files or ():
                (skin / name).unlink()
        item['tree_sha256'] = self.digest(skin)
        return item

    def digest(self, skin):
        with self.device():
            return self.boot.tree_digest(skin)

    def device(self):
        return mock.patch.dict(os.environ, {'KODI_ANDROID_APK': str(self.apk)} if self.android else {})

    def start(self, item):
        told, self.log = [], []
        with self.device():
            self.boot.stage_skins(self.seed, self.folder / 'home', [item], told.append, log=self.log.append)
        self.assertEqual(told, [[self.skin]])             # Kodi looks at its add-ons again, before the pages are drawn and the skin is loaded once
        self.assertFalse(list(self.skin.rglob('*.own-tmp')))

    def files(self):
        skip = {'addon.xml', '1080i/Home.xml', skin_extras.LIST}
        return {p.relative_to(self.skin).as_posix(): p.read_text(encoding='utf-8') for p in self.skin.rglob('*') if p.is_file() and p.relative_to(self.skin).as_posix() not in skip}

    def test_a_new_install_has_them_and_looks_no_further(self):
        item = self.package({HOME: 'h1', PAGE: 'p1'})
        self.start(item)
        self.assertEqual(self.files(), {HOME: 'h1', PAGE: 'p1'})
        with mock.patch.object(self.boot, 'packaged_reader', lambda _: self.fail):
            self.start(item)
        self.assertIn('skin files: %s reused' % SKIN, self.log[0])
        self.assertNotIn('own files', self.log[0])

    def test_a_skin_from_before_them_gets_them_once(self):
        self.start(self.package(None))
        item = self.package({HOME: 'h1', PAGE: 'p1', PICTURE: 'c1'})
        self.start(item)
        self.assertEqual(self.files(), {HOME: 'h1', PAGE: 'p1', PICTURE: 'c1'})
        self.assertEqual((self.skin / '1080i/Home.xml').read_text(), 'Fuse 1')      # everything else stays as it is
        self.assertIn('3 written', self.log[0])
        with mock.patch.object(self.boot, 'packaged_reader', lambda _: self.fail):
            self.start(item)
        self.assertNotIn('own files', self.log[0])

    def test_a_newer_package_and_what_the_person_changed(self):
        self.start(self.package({HOME: 'h1', PAGE: 'p1', PICTURE: 'c1', 'tablet/Old.xml': 'o1', 'tablet/Mine.xml': 'm1'}))
        for name, text in ((PAGE, 'the person\'s'), ('tablet/Mine.xml', 'the person\'s too'), ('tablet/Added.xml', 'new from the person')):
            (self.skin / name).write_text(text)
        self.start(self.package({HOME: 'h2', PAGE: 'p2', PICTURE: 'c1', 'tablet/New.xml': 'n2'}))
        self.assertEqual(self.files(), {HOME: 'h2', PAGE: 'the person\'s', PICTURE: 'c1', 'tablet/New.xml': 'n2', 'tablet/Mine.xml': 'the person\'s too',
                                        'tablet/Added.xml': 'new from the person'})
        for words in ('2 written', '1 taken away', '2 left as the person has it'):
            self.assertIn(words, self.log[0])

    def test_switched_off_again(self):
        self.start(self.package({HOME: 'h1', PAGE: 'p1', PICTURE: 'c1'}))
        (self.skin / PICTURE).write_text('the person\'s')
        kept = self.files()
        self.start(self.package(None))          # no list: nothing is taken away
        self.assertEqual(self.files(), kept)
        self.assertNotIn('own files', self.log[0])
        item = self.package({})                 # an empty one: everything of ours is
        self.start(item)
        self.assertEqual(self.files(), {PICTURE: 'the person\'s'})
        self.start(item)
        self.assertNotIn('own files', self.log[0])

    def test_cut_off_at_every_step_the_next_start_finishes(self):
        """Also when the next package is there before the work of this one was finished."""
        old, newer = {HOME: 'h1', PAGE: 'p1', 'tablet/Old.xml': 'o1'}, {HOME: 'h2', PAGE: 'p2', PICTURE: 'c2'}
        for before in (None, old):
            for then in (newer, {HOME: 'h3', PAGE: 'p3'}, {}):
                for step in range(12):
                    with self.subTest(before=before, then=then, step=step):
                        self.skin = self.folder / 'home/addons' / SKIN
                        if self.skin.exists():
                            __import__('shutil').rmtree(self.skin)
                        self.start(self.package(before))
                        left, real = [step], (os.replace, Path.unlink)

                        def gone(at, *args, **more):
                            left[0] -= 1
                            if left[0] < 0:
                                raise OSError('the app was closed')
                            return real[at](*args, **more)
                        item = self.package(newer)
                        with mock.patch.object(os, 'replace', lambda *a: gone(0, *a)), mock.patch.object(Path, 'unlink', lambda *a, **k: gone(1, *a, **k)):
                            told = []
                            with self.device():
                                self.boot.stage_skins(self.seed, self.folder / 'home', [item], told.append, log=self.log.append)
                        self.assertEqual(len(told), 1)               # the start itself goes on
                        found = self.files()
                        if HOME in found and found[HOME] == 'h2':    # it may turn: then every page is there
                            self.assertEqual((found[PAGE], found[PICTURE]), ('p2', 'c2'))
                        for path in self.skin.rglob('*.own-tmp'):
                            path.unlink()
                        self.start(item if then is newer else self.package(then))
                        found = self.files()
                        found.pop(skin_extras.UNDER_WAY, None)
                        self.assertEqual(found, then)

    def test_a_wrong_package_never_stops_the_start(self):
        self.start(self.package(None))
        item = self.package({HOME: 'h1'})
        item['own_files'] = 'another'
        self.start(item)
        self.assertEqual(self.files(), {})
        self.assertIn('NOT brought up to date', self.log[0])


class Android(Update):
    android = True


class Names(unittest.TestCase):
    def test_only_files_of_ours(self):
        for name in ('addon.xml', '1080i/Home.xml', 'portrait/Home.xml', '../x/y', 'tablet/../../y', '/etc/x', 'tablet\\x/y', 'C:/x', 'tablet//x', skin_extras.LIST):
            with self.assertRaises(ValueError, msg=name):
                skin_extras.checked({name: 'a'})
        skin_extras.checked({HOME: 'a', PICTURE: 'b'})


if __name__ == '__main__':
    unittest.main()

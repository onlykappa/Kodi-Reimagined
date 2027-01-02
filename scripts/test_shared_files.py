"""The shared files, sorted in the source and flat in the app (shared_files.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_files as s


def checkout(folder, files):
    root = Path(folder).resolve()
    for name, text in files.items():
        path = root / s.OLD / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    return root


SORTED = {'tv/cast.py': 'rules = 1\n', 'tv/start/cast.py': 'page = 1\n', 'live/live_hls.py': 'x = 1\n', 'providers/provider_adapters/otaku.py': 'y = 1\n', 'addon.xml': '<addon/>',
          'resources/logos/a.png': 'a'}
IN_THE_APP = {'resources/lib/cast.py', 'cast.py', 'resources/lib/live_hls.py', 'resources/lib/provider_adapters/otaku.py', 'addon.xml', 'resources/logos/a.png'}
OWN_COPY = {      # they work on a copy that lies flat, or write a file that is not sorted
    'scripts/shared_files.py', 'scripts/test_shared_files.py', 'scripts/android_payload.py', 'scripts/test_android_copy.py', 'scripts/test_android_rig.py', 'scripts/test_addon_folder_page.py',
    'scripts/make_provider_starter.py', 'scripts/chrome_metadata_host.py', 'scripts/install_chrome_metadata_host.py', 'scripts/windows_initialize.py'}
RACE = "import sys;sys.path.insert(0,sys.argv[2]);import shared_files as s,pathlib;b=s.boot(pathlib.Path(sys.argv[1]));print(b.name,sum(1 for p in b.rglob('*') if p.is_file()))"


class Places(unittest.TestCase):
    def test_where_a_file_goes(self):
        self.assertEqual({s.place(name) for name in SORTED}, IN_THE_APP)

    def test_a_flat_source_stays_as_it_is(self):      # the Android packer's changed copy is flat, and so are files that have not moved yet
        for name in IN_THE_APP:
            self.assertEqual(s.place(name), name)

    def test_two_files_for_one_place_stop_everything(self):
        for other in ('sports/live_hls.py', 'resources/lib/live_hls.py', 'sports/Live_HLS.py'):
            with tempfile.TemporaryDirectory() as folder:
                root = checkout(folder, dict(SORTED, **{other: 'z = 1\n'}))
                for ask in (lambda: s.boot(root), lambda: s.lay(root, root / 'out')):
                    with self.assertRaisesRegex(ValueError, 'live_hls.*(live|sports|resources)/'):
                        ask()

    def test_the_repository_itself(self):
        files = s._files(s.ROOT / s.OLD)
        plan = s._plan(None, files)
        self.assertEqual(len(plan), len(files))
        self.assertEqual(s._changed(s.BOOT, files, plan), [])
        self.assertEqual({p.name for p in (s.ROOT / s.OLD).iterdir() if p.is_dir()} - set(s.SUBJECTS) - {'resources', '__pycache__'}, set())


class Copy(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = checkout(self.folder.name, SORTED)
        self.addCleanup(s._ready.clear)

    def boot(self):
        s._ready.clear()
        return s.boot(self.root)

    def names(self, copy):
        return {p.relative_to(copy).as_posix() for p in Path(copy).rglob('*') if p.is_file()}

    def test_it_is_laid_out_like_the_app_at_the_old_depth(self):
        copy = self.boot()
        self.assertEqual(self.names(copy), IN_THE_APP)
        self.assertEqual(copy.parent, self.root / 'migration')      # source_fence.py climbs from its folder to scripts
        self.assertEqual((copy / 'cast.py').read_text(), 'page = 1\n')
        self.assertEqual((copy / 'resources/lib/cast.py').read_text(), 'rules = 1\n')

    def test_a_change_and_a_file_that_went_are_seen(self):
        first = self.boot()
        self.assertEqual(self.boot(), first)
        (self.root / s.OLD / 'live/live_hls.py').write_text('x = 22\n')
        second = self.boot()
        self.assertEqual((second / 'resources/lib/live_hls.py').read_text(), 'x = 22\n')
        self.assertEqual((first / 'resources/lib/live_hls.py').read_text(), 'x = 1\n')      # a test that still runs keeps its own
        (self.root / s.OLD / 'live/live_hls.py').unlink()
        self.assertEqual(self.names(self.boot()), IN_THE_APP - {'resources/lib/live_hls.py'})

    def test_a_move_makes_the_same_copy(self):
        before = self.boot()
        said = {n: (before / n).read_bytes() for n in self.names(before)}
        os.makedirs(self.root / s.OLD / 'player')
        os.rename(self.root / s.OLD / 'live/live_hls.py', self.root / s.OLD / 'player/live_hls.py')
        after = self.boot()
        self.assertEqual({n: (after / n).read_bytes() for n in self.names(after)}, said)

    def test_a_changed_copy_is_never_used(self):
        copy = self.boot()
        (copy / 'resources/lib/live_hls.py').write_text('x = 3\n')
        with self.assertRaisesRegex(RuntimeError, r'live[\\/]live_hls.py'):
            self.boot()
        s.lay(self.root, self.root / 'out')      # the packers do not look at it
        self.assertEqual((self.root / 'out/resources/lib/live_hls.py').read_text(), 'x = 1\n')

    def test_a_file_too_many_in_the_copy_is_seen(self):
        (self.boot() / 'resources/lib/gone.py').write_text('')
        with self.assertRaisesRegex(RuntimeError, 'gone.py'):
            self.boot()

    def test_the_packers_write_the_same_with_and_without_a_copy(self):
        s.lay(self.root, self.root / 'without')
        self.boot()
        s.lay(self.root, self.root / 'with')
        said = [{n: (self.root / f / n).read_bytes() for n in self.names(self.root / f)} for f in ('without', 'with')]
        self.assertEqual(said[0], said[1])
        self.assertEqual(set(said[0]), IN_THE_APP)

    def test_an_old_copy_is_cleared_and_a_young_one_kept(self):
        old, young = self.boot(), None
        (self.root / s.OLD / 'live/live_hls.py').write_text('x = 22\n')
        young = self.boot()
        os.utime(old, (time.time() - s.KEEP_SECONDS - 60,) * 2)
        (self.root / s.OLD / 'live/live_hls.py').write_text('x = 333\n')
        self.boot()
        self.assertFalse(old.exists())
        self.assertTrue(young.exists())

    def test_many_at_the_same_time_all_see_a_whole_copy(self):
        for number in range(300):
            (self.root / s.OLD / 'sports' / ('sports_%d.py' % number)).parent.mkdir(exist_ok=True)
            (self.root / s.OLD / 'sports' / ('sports_%d.py' % number)).write_text('n = %d\n' % number)
        for _ in range(2):
            runs = [subprocess.Popen([sys.executable, '-c', RACE, str(self.root), str(Path(s.__file__).parent)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(12)]
            said = [run.communicate(timeout=120) for run in runs]
            self.assertEqual([run.returncode for run in runs], [0] * 12, [e for _, e in said if e][:1])
            self.assertEqual(len({out for out, _ in said}), 1)
            self.assertTrue(said[0][0].split()[1] == str(len(IN_THE_APP) + 300), said[0])
            self.assertEqual([p.name for p in (self.root / 'migration').iterdir() if 'making' in p.name], [])
            (self.root / s.OLD / 'sports/sports_1.py').write_text('n = "new"\n')


class Names(unittest.TestCase):
    def test_find_gives_the_file_to_change(self):
        with tempfile.TemporaryDirectory() as folder:
            root = checkout(folder, SORTED)
            for asked, name in (('cast', 'tv/cast.py'), ('./cast.py', 'tv/start/cast.py'), ('live_hls.py', 'live/live_hls.py'), ('resources/lib/cast.py', 'tv/cast.py'),
                                (r'C:\x\migration\shared-flat-0123456789ab\cast.py', 'tv/start/cast.py')):
                self.assertEqual(s.find(asked, root), root / s.OLD / name)
            with self.assertRaises(FileNotFoundError):
                s.find('nothing', root)

    def test_old_names_still_say_where(self):
        self.assertEqual(s.path('migration/bundled-bootstrap/live.py'), s.BOOT / 'live.py')
        self.assertEqual(s.path('bundled-bootstrap/resources/lib'), s.LIB)
        self.assertEqual(s.path('migration/bundled-bootstrap'), s.BOOT)
        self.assertEqual(s.path('windows/ui'), s.ROOT / 'migration/windows/ui')
        self.assertEqual(s.path('migration/windows/ui'), s.ROOT / 'migration/windows/ui')
        for name in ('migration/bundled-bootstrap/live.py', 'migration/bundled-bootstrap/resources/lib/pages.py', 'migration/windows/ui/home.py'):
            self.assertEqual(s.name_of(s.path(name)), name)
        self.assertEqual(s.name_of(s.find('pages')), 'migration/bundled-bootstrap/resources/lib/pages.py')

    def test_a_walk_meets_every_file_once(self):
        s.BOOT
        names = [name for name, _ in s.walk()]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn('migration/bundled-bootstrap/resources/lib/cast.py', names)
        self.assertFalse([path for _, path in s.walk() if s.FLAT in str(path)])

    def test_nobody_reaches_into_the_source_by_the_old_path(self):
        """ROOT / 'migration/bundled-bootstrap/resources/lib' finds nothing once a file is sorted."""
        old = re.compile(r"""/ ?['"](?:migration/)?bundled-bootstrap(?!/resources/(?!lib))|['"]bundled-bootstrap['"] ?, ?['"](?!resources['"] ?, ?['"](?!lib))""")
        found = [name for folder in ('scripts', 'migration/windows/ui', 'migration/airplay-ios') for name, file in s.walk(folder)
                 if name not in OWN_COPY and old.search(file.read_text(encoding='utf-8', errors='replace'))]
        self.assertEqual(found, [], "use shared_files.LIB, shared_files.BOOT or shared_files.path('migration/bundled-bootstrap/...')")

    def test_a_failed_test_names_the_real_file(self):
        with tempfile.TemporaryDirectory() as folder:
            for run in ('import unittest\nclass T(unittest.TestCase):\n def test(self):score_font.no()\nunittest.main()\n', 'score_font.no()\n'):
                test = Path(folder) / 'broken.py'
                test.write_text("import sys;sys.path.insert(0,%r);import shared_files as s\nspace={}\nclass score_font:\n def no():exec(compile('1/0',str(s.LIB/'score_font.py'),'exec'))\n%s"
                                % (str(Path(s.__file__).parent), run))
                said = subprocess.run([sys.executable, str(test)], capture_output=True, text=True).stderr
                self.assertIn(str(s.find('score_font')), said)
                self.assertNotIn(s.FLAT, said)


if __name__ == '__main__':
    unittest.main()

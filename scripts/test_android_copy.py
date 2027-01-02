"""The real Android copy of this checkout (scripts/android_payload.py): every text swap still fits, no sentence names an iPhone, and the phone has no P2P.

The copy's code runs as a phone would, with every way out to the network a trap (android_no_p2p.PHONE). Not a phone test."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import android_no_p2p
import android_payload as payload
import shared_files

class Copy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.temp = Path(temp.name)
        cls.copy = cls.temp / 'copy'
        cls.changed = payload.android_copy(payload.ROOT, cls.copy)      # raises when a swap no longer fits or a sentence names an iPhone

    def test_a_flat_copy_in_the_source_changes_nothing(self):
        """Any test leaves one there (shared_files.py); it was packed along, without Android's changes (HOME PC, 2026-12-30)."""
        def files(copy):
            return {p.relative_to(copy).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in (copy / 'migration').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        self.assertTrue(shared_files.BOOT.is_dir())
        with tempfile.TemporaryDirectory() as temp:
            clean = Path(temp) / 'clean'
            for folder in ('migration', 'scripts'):
                shutil.copytree(payload.ROOT / folder, clean / folder, ignore=shutil.ignore_patterns('shared-flat-*', '__pycache__'))
            payload.android_copy(clean, Path(temp) / 'without')
            shutil.copytree(shared_files.BOOT, clean / 'migration/shared-flat-0123456789ab')
            payload.android_copy(clean, Path(temp) / 'with')
            self.assertEqual(files(Path(temp) / 'with'), files(Path(temp) / 'without'))
            self.assertFalse([name for name in files(Path(temp) / 'with') if 'shared-flat' in name])

    def test_the_look_for_updates_at_the_start_is_on_and_android_s_own(self):
        """The iPhone's checker takes only iPhone files: on Android it would offer one."""
        boot = self.copy / 'migration/bundled-bootstrap'
        self.assertRegex((boot / 'resources/settings.xml').read_text(encoding='utf-8'), r'<setting id="check_on_start"[^>]*><level>0</level><default>true</default>')
        for name in ('service.py', 'check_updates.py'):
            text = (boot / name).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'(?<![\w.])updates\.run\(', text), name)
            self.assertEqual(len(re.findall(r'android_updates\W+(?:\w+\W+)?run\(', text)), 1, name)

    def test_every_skin_setting_is_named_before_a_script_asks(self):
        """A name that cannot be read would stop the package on GitHub; a name that came after the list stops it at the end."""
        import skin_setting_names as names
        found = names.Names()
        names.Scripts(self.copy / 'migration/bundled-bootstrap').read(found)
        self.assertEqual(found.unread, [])
        addons = self.temp / 'named/addons'
        page = '<?xml version="1.0" encoding="UTF-8"?>\n<window><controls /></window>\n'
        for file, text in ((names.LIB + '/app.py', "see('Skin.HasSetting(App.One)')\n"), (names.SKIN + '/portrait/Startup.xml', page)):
            (addons / file).parent.mkdir(parents=True, exist_ok=True)
            (addons / file).write_text(text, encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'setting_names.json'):
            payload.settings_named(addons, False)
        names.prepare(addons)
        self.assertEqual(payload.settings_named(addons, False), {'bools': 1, 'texts': 0})
        with self.assertRaisesRegex(ValueError, 'tablet/Startup.xml'):
            payload.settings_named(addons, True)
        side = addons / names.SKIN / 'tablet/Startup.xml'
        side.parent.mkdir()
        side.write_text(page, encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'tablet does not name these skin settings: App.One'):
            payload.settings_named(addons, True)
        names.again(addons)
        self.assertEqual(payload.settings_named(addons, True), {'bools': 1, 'texts': 0})
        (addons / 'inputstream.adaptive').mkdir()
        (addons / 'inputstream.adaptive/late.py').write_text("see('Skin.HasSetting(Came.Later)')\n", encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Came.Later'):
            payload.settings_named(addons, True)
        made = Path(payload.__file__).read_text(encoding='utf-8')
        made = made[made.index('\ndef build('):]
        for before in ('sideways_pages(assets', 'android_youtube.add(assets)', 'rows.write_text('):
            self.assertLess(made.index(before), made.index('settings_named(assets'))

    def test_imports_start_in_download_and_exports_go_there(self):
        text = (self.copy / 'migration/bundled-bootstrap/favourites_import_page.py').read_text(encoding='utf-8')
        self.assertIn("__import__('android_files').pick(dialog, t('Choose a text file')", text)
        for name in ('saved_sources.py', 'saved_links_page.py'):
            text = (self.copy / 'migration/bundled-bootstrap' / name).read_text(encoding='utf-8')
            self.assertEqual((text.count("__import__('android_files').pick("), text.count("__import__('android_files').export_folder("), text.count('.browse(')), (1, 1, 0), name)
        with tempfile.TemporaryDirectory() as temp:           # a page that is not joined yet: passed over, and taken once they are
            boot = Path(temp) / 'migration/bundled-bootstrap'
            boot.mkdir(parents=True)
            self.assertEqual(payload.coming(temp), ())
            (boot / 'saved_sources.py').write_text('')
            self.assertEqual({swap[0] for swap in payload.coming(temp)}, {'saved_sources.py'})

    def test_downloads_go_to_the_download_folder_and_are_found_there(self):
        boot = self.copy / 'migration/bundled-bootstrap/resources/lib'
        saving = (boot / 'pc_downloads.py').read_text(encoding='utf-8')
        found = (self.copy / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py').read_text(encoding='utf-8')
        waiting = 'Keep Kodi open. If it closes, it carries on next time'
        self.assertIn('found = None if videos else android_files.shared(TOP)', saving)
        self.assertIn("'/storage/emulated/0/Download/Kodi Downloads/'", found)
        self.assertIn(waiting, (boot / 'own_download.py').read_text(encoding='utf-8'))
        self.assertIn(waiting, (boot / 'notices.py').read_text(encoding='utf-8'))

    def test_help_has_no_iphone_recovery_row(self):
        """Board v1.5/mobile-11: "No iPhone recovery row" on Android."""
        tree = ast.parse((self.copy / 'migration/bundled-bootstrap/resources/lib/reimagined_settings.py').read_text(encoding='utf-8'))
        groups = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'GROUPS')
        self.assertEqual(dict(groups)['Help'], ('report', 'export', 'files', 'events', 'info', 'activity'))

    def test_starring_crew_and_trailers_are_on_until_turned_off(self):
        """Owner, 2026-12-28. The trailers play with the packed YouTube add-on (test_android_youtube.py)."""
        text = (self.copy / 'migration/bundled-bootstrap/resources/lib/portrait.py').read_text(encoding='utf-8')
        off = next(ast.literal_eval(n.value) for n in ast.parse(text).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'INFO_OPT_OUT')
        self.assertEqual(off, {'cast': 'KodiIOS.Info.NoStarring', 'crew': 'KodiIOS.Info.NoCrew', 'videos': 'KodiIOS.Info.NoVideos'})
        self.assertIn("if key in INFO_OPT_OUT:return '!Skin.HasSetting(%s)'%INFO_OPT_OUT[key]", text)

    def test_the_copy_asks_for_android(self):
        self.assertIn('migration/bundled-bootstrap/service.py', self.changed)
        for name in ('android_skin.py', 'android_tv.py', 'android_lock.py'):
            self.assertTrue((self.copy / 'migration/bundled-bootstrap/resources/lib' / name).is_file())

    def test_the_first_setup_is_never_stopped_by_tmdb_helpers_question(self):
        """Emulator round 52436008984: "TMDbHelper Sync Provider" opened under Getting ready and the set-up gave up. The start of the copied service is run here:
        "ask me later" is set before anything is read from Kodi or loaded, and again, on Android, before the page of the app opens."""
        boot = self.copy / 'migration/bundled-bootstrap'
        text = (boot / 'service.py').read_text(encoding='utf-8')
        head = text[:text.index('_PARTS=[')]
        code = """
import sys, types, threading
said = []
class Window:
    def __init__(self, ident): self.ident = ident
    def setProperty(self, key, value): said.append((self.ident, key, value))
def ask(text):
    said.append(text)
    return text == 'System.Platform.Android'
sys.modules['xbmcgui'] = types.SimpleNamespace(Window=Window)
sys.modules['xbmc'] = types.SimpleNamespace(getCondVisibility=ask, log=lambda *a: None, LOGINFO=1, Monitor=lambda: None)
sys.modules['xbmcvfs'] = types.SimpleNamespace(translatePath=lambda path: '')
sys.modules['pinned_addons'] = types.SimpleNamespace(addons_database=lambda f: f, block_updates=lambda *a, **k: said.append('pinned'))
sys.modules['native_ui'] = types.SimpleNamespace(run=lambda *a: None)
name, sys.argv = sys.argv[1], ['service.py']
exec(compile(open(name, encoding='utf-8').read(), sys.argv[0], 'exec'), {'__name__': '__main__', '__file__': name})
print(said)
"""
        start = boot / 'start_only.py'
        start.write_text(head, encoding='utf-8')
        self.addCleanup(start.unlink)
        ran = subprocess.run([sys.executable, '-B', '-c', code, str(start)], capture_output=True, text=True)
        self.assertEqual(ran.returncode, 0, ran.stderr[-800:])
        said = ast.literal_eval(ran.stdout.strip().splitlines()[-1])
        later = (10000, 'TMDbHelper.SyncProviderSetup.Later', 'True')
        self.assertEqual(said[0], later)
        self.assertGreater(said.index('pinned'), 1 + said[1:].index(later))
        self.assertIn('System.Platform.Android', said)

    def test_the_old_add_on_sources_are_not_packed(self):
        """The phone's own list reaches the copy, a build that holds one of them stops, and an older phone drops them. The full app is not assembled here."""
        phones = (self.copy / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8')
        names = ('repository.cocoscrapers', 'repository.jurialmunkey', 'repository.loop')
        self.assertIn("PHONE_LEFT_OUT=('%s')" % "','".join(names), phones)
        self.assertIn('remove_repos_once(', (self.copy / 'migration/bundled-bootstrap/service.py').read_text(encoding='utf-8'))
        addons = self.temp / 'addons'
        (addons / 'script.module.jurialmunkey').mkdir(parents=True)
        payload.old_sources(addons, names)
        for name in names:
            (addons / name).mkdir()
            with self.assertRaises(ValueError):
                payload.old_sources(addons, names)
            (addons / name).rmdir()

    def test_no_page_asks_kodi_for_what_a_phone_never_has(self):
        """Kodi writes an error line each time (round 52594877960)."""
        lists = (self.copy / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py').read_text(encoding='utf-8')
        self.assertEqual(lists.count("xbmcaddon.Addon('plugin.video.elementum')"), 1)
        self.assertLess(lists.index("raise LookupError"), lists.index("xbmcaddon.Addon('plugin.video.elementum')"))
        self.assertNotIn('self.fill(QUICK', (self.copy / 'migration/bundled-bootstrap/live.py').read_text(encoding='utf-8'))

    def test_no_sign_in_sheet_names_safari(self):
        """Seen on Android 11 (run 52594877960): "Opens premiumize.me/account in Safari", the name put in from a word of its own."""
        for name in ('more_signin_ui.py', 'simkl_signin_ui.py'):
            text = (self.copy / 'migration/bundled-bootstrap/resources/lib' / name).read_text(encoding='utf-8')
            self.assertNotIn('Safari', text)
            self.assertIn("t('your browser')", text)

    def test_nothing_a_person_reaches_says_airplay(self):
        """A new sentence about AirPlay or Apple TV stops the build, in every file: the ones left are listed one by one (android_payload.AIRPLAY_ONLY)."""
        self.assertEqual(payload.airplay_left(self.copy), [])
        left = [(path.name, text.strip()) for path, text in payload._sentences(self.copy) if payload.AIRPLAY.search(text) and not payload.AIRPLAY_LOG.search(text)]
        for name, starts in payload.AIRPLAY_ONLY.items():      # nothing in the list that is gone from the app
            for start in starts:
                self.assertTrue(any(name == file and text.startswith(start.strip()) for file, text in left), (name, start))
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / payload.SHARED[0] / 'cast.py'
            page.parent.mkdir(parents=True)
            page.write_text("SAID = ('Slow on AirPlay', 'Send it to your Apple TV', 'Kodi iOS AirPlay: a log line', 'Apple TV+ Originals')\n", encoding='utf-8')
            self.assertEqual(payload.airplay_left(tmp), ['cast.py: Send it to your Apple TV'])
        boot = self.copy / 'migration/bundled-bootstrap'
        self.assertNotIn("Bluetooth devices','airplay'", (boot / 'navigation_menu.py').read_text(encoding='utf-8'))
        settings = (boot / 'resources/settings.xml').read_text(encoding='utf-8')
        self.assertEqual(len(re.findall(r'id="airplay_\w+"[^>]*><level>4<', settings)), 2)
        self.assertIn('if library and ident and cast_ready.not_ready(', (boot / 'cast.py').read_text(encoding='utf-8'))

    def test_no_engine_no_trackers_no_dht(self):
        out = android_no_p2p.run(self.copy / 'migration/bundled-bootstrap')
        self.assertEqual(android_no_p2p.sends(out), [])
        self.assertEqual(out['tried'], [])
        self.assertGreater(out['control'], 0)
        self.assertTrue(out['AllDebrid']['torrent_search'])      # a debrid service still searches
        self.assertTrue(out['AllDebrid']['film_page'], out['AllDebrid']['lines'])      # the film page's search ran to its end, seeder look included



def android_live():
    """live.py as Android gets it."""
    import types
    import shared_files
    import test_live_back
    source = Path(test_live_back.live.__file__)
    text = source.read_text(encoding='utf-8')
    for old, new in payload.CHANNEL:
        text = text.replace(old, new)
    module = types.ModuleType('android_live')
    module.__file__ = str(source)
    exec(compile(text, 'android live.py', 'exec'), module.__dict__)
    return test_live_back, module


class LiveLists(unittest.TestCase):
    def test_android_s_live_page_passes_the_page_s_own_list_tests(self):
        back, live = android_live()
        with mock.patch.object(back, 'live', live):
            result = unittest.TestResult()
            unittest.defaultTestLoader.loadTestsFromTestCase(back.Lists).run(result)
        self.assertGreater(result.testsRun, 7)
        self.assertTrue(hasattr(back.Lists, 'test_a_list_is_changed_and_a_tapped_row_read_only_under_the_list_lock'))      # run 51508788945: Android's copy keeps that lock
        self.assertEqual([text for _, text in result.errors + result.failures], [])


if __name__ == '__main__':
    unittest.main()

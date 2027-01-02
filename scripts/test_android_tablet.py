"""Android tablets: Android's own word for the density, and the turning (android_screen.py, android_turn.py, migration/android/kodi/patch_source.py). No Android, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(ROOT / 'migration/android/bootstrap'), str(ROOT / 'migration/android/kodi')]
import android_java  # noqa: E402
import android_payload as payload  # noqa: E402
import android_screen  # noqa: E402
import android_turn  # noqa: E402
import patch_source  # noqa: E402
import tablet  # noqa: E402
from test_android_notices import Java  # noqa: E402


class Density(unittest.TestCase):
    def test_android_says_it(self):
        java = Java()
        java.importance = 240                # what the made-up Java gives for any number
        self.assertEqual(android_screen.density(android_java.Java(java.env)), 240)
        self.assertEqual([name for name, _ in java.calls][-2:], ['getResources', 'getConfiguration'])
        self.assertEqual((java.depth, java.error), (0, 0))

    def test_an_error_of_java_is_no_answer(self):
        java = Java(refuse='getConfiguration')
        self.assertIsNone(android_screen.density(android_java.Java(java.env)))
        self.assertEqual((java.depth, java.error), (0, 0))
        self.assertIsNone(android_screen.density())      # no Kodi here at all

    def test_the_apps_copy_asks_java_first(self):
        text = (shared_files.LIB / 'tablet.py').read_text(encoding='utf-8')
        for old, new in payload.TABLET:
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        module = types.ModuleType('tablet')
        exec(compile(text, 'tablet.py', 'exec'), module.__dict__)
        with mock.patch('subprocess.run', return_value=types.SimpleNamespace(stdout=b'Physical density: 160')) as asked:
            with mock.patch.object(android_screen, 'density', lambda: 240):
                self.assertEqual(module._android_density(), 240)
            self.assertFalse(asked.called)
            with mock.patch.object(android_screen, 'density', lambda: None):
                self.assertEqual(module._android_density(), 160)


class Turning(unittest.TestCase):
    """One string per look: u upright, s sideways; a capital letter: a film plays or a sheet is open."""

    def turned(self, looks, size=(2150, 3440), pages=True):
        said, looks = [], iter(looks)
        now = ['u']

        def wait(_):
            now[0] = next(looks, None)
            return now[0] is None
        labels = lambda name: {'u': {'System.ScreenWidth': '1200', 'System.ScreenHeight': '1920'}, 's': {'System.ScreenWidth': '1920', 'System.ScreenHeight': '1200'}}.get(now[0].lower(), {}).get(name, '')
        xbmc = types.SimpleNamespace(getInfoLabel=labels, getCondVisibility=lambda _: now[0].isupper(), executebuiltin=lambda text, *_: said.append(text))
        with tempfile.TemporaryDirectory() as skin:
            if pages:
                (Path(skin) / android_turn.FOLDER).mkdir()
                (Path(skin) / android_turn.FOLDER / 'Home.xml').write_text('<window/>')
            android_turn.run(xbmc, skin, wait, lambda: True, lambda text: None, size or False)
        return [text for text in said if text != 'ReloadSkin()'], said.count('ReloadSkin()')

    def test_phones_and_a_package_without_sideways_pages_change_nothing(self):
        self.assertEqual(self.turned('ssssss', size=None), ([], 0))
        self.assertEqual(self.turned('ssssss', pages=False), ([], 0))

    def test_the_pages_follow_after_the_tablet_has_settled(self):
        self.assertEqual(self.turned('uuuu'), (['ReimaginedTurn(free)'], 0))
        self.assertEqual(self.turned('uussu-ssu'), (['ReimaginedTurn(free)'], 0))         # only for a moment, or Kodi says nothing
        self.assertEqual(self.turned('usssss'), (['ReimaginedTurn(free)', 'ReimaginedTurn(sideways)'], 1))
        self.assertEqual(self.turned('ssssuuuu'), (['ReimaginedTurn(free)', 'ReimaginedTurn(sideways)', 'ReimaginedTurn(upright)'], 2))

    def test_a_film_or_an_open_sheet_is_left_alone(self):
        self.assertEqual(self.turned('uSSSSSSuuuu'), (['ReimaginedTurn(free)'], 0))
        self.assertEqual(self.turned('SSSSSsss'), (['ReimaginedTurn(free)', 'ReimaginedTurn(sideways)'], 1))       # held sideways when the film ends

    def test_the_library_knows_these_words(self):
        """Every change that names the turn, on made-up pieces of Kodi 21.3's files."""
        made = {'xbmc/platform/android/activity/XBMCApp.h': '  static int android_printf(const char *format, ...);\n',
                'xbmc/interfaces/builtins/AndroidBuiltins.cpp': '#include "messaging/ApplicationMessenger.h"\n// Note: For new Texts with comma add\n  return {{"startandroidactivity",\n'}
        for name, old, new in patch_source.EDITS:
            if name in made and ('Builtins' in name or 'LetTabletTurn' in new):
                self.assertEqual(made[name].count(old), 1, old)
                made[name] = made[name].replace(old, new)
        header, commands = made.values()
        self.assertIn('static void LetTabletTurn();', header)
        for words in ('{"reimaginedturn", {', 'CXBMCApp::LetTabletTurn();', '{"reimaginednotices", {', '{"startandroidactivity",', '#include "addons/Skin.h"'):
            self.assertEqual(commands.count(words), 1, words)
        self.assertEqual(commands.count('{') - commands.count('}'), 2)       # the piece ends inside the list
        new = ''.join(after for _, _, after in patch_source.EDITS)
        for word in ('free', 'sideways', 'upright'):
            self.assertIn('params[0] == "%s"' % word, commands)
        for words in ('void CXBMCApp::LetTabletTurn()\n', 'static void SetPagesSideways(bool sideways);', 'void CSkinInfo::SetPagesSideways(bool sideways)'):
            self.assertEqual(new.count(words), 1, words)
        self.assertIn('(one.strMode == "%s") == tablet' % android_turn.FOLDER, new)      # the folder android_turn.py waits for is the one Kodi keeps for sideways pages
        self.assertIn('sideways ? 6 : s_tabletTurns ? 13 : 7', new)          # a phone: 6 and 7, as before


class Switch(unittest.TestCase):
    def test_a_package_has_sideways_pages_only_when_asked(self):
        """Whether they come with 1.5 is not decided: without --sideways the package has nothing of them."""
        text = Path(payload.__file__).read_text(encoding='utf-8')
        self.assertEqual(text.count('sideways_pages('), 2)       # its own line, and the one call
        self.assertIn("    if sideways:\n        sideways_pages(", text)
        self.assertEqual((text.count('tablet_package'), payload.build.__defaults__), (1, (False,)))
        for more, wanted in (([], False), (['--sideways'], True)):
            seen = []
            code = compile(text[text.index("if __name__ == '__main__':"):], 'main', 'exec')
            with mock.patch.object(sys, 'argv', ['android_payload.py', '--apk', 'a', '--output', 'b', *more]):
                exec(code, dict(vars(payload), __name__='__main__', build=lambda *args: seen.append(args[3])))
            self.assertEqual(seen, [wanted])

    def test_only_the_round_s_tablets_ask(self):
        private = (ROOT / 'migration/android/private-build/android-test-build.yml').read_text(encoding='utf-8')
        self.assertEqual(private.count('--sideways'), 1)      # the app for people
        for name in ('.github/workflows/android-rig.yml', 'migration/android/public-build/android-library-and-app.yml'):
            self.assertNotIn('--sideways', (ROOT / name).read_text(encoding='utf-8'), name)
        rounds = (ROOT / 'migration/android/public-build/android-rounds.yml').read_text(encoding='utf-8')
        package, emulators = rounds.split('\n  round:\n')
        self.assertEqual(package.count('--sideways'), 1)      # the package for people has them from this commit on; its rounds on a phone's screen then have them too
        for line in emulators.splitlines():      # a job asks by its own field `sideways`, never in another way
            if '--sideways' in line and not line.lstrip().startswith('#'):
                self.assertRegex(line, r'^ +- \{name: [\w-]+, .*\bsideways: --sideways\b')
        self.assertIn('bash scripts/android_ready.sh ${{ matrix.abi }} ${{ matrix.sideways }} &&', emulators)
        self.assertIn('${2:+"$2"}', (ROOT / 'scripts/android_ready.sh').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()

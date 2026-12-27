"""Files the build copies into another add-on must import there with only that add-on's folder on the path: google_direct (the Drive add-on) and source_match (Elementum)
imported the app's word list, which only the bootstrap add-on has, and the Drive service ended at start (2026-12-25, build 1302). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

LIB = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'
COPIED = ('google_direct', 'source_match')

# Runs in a clean Python: only the copy's own folder, plus a stand-in xbmcaddon that says where the bootstrap add-on is (or that there is none).
RUN = '''
import sys, types
folder, name, shared, kodi = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, folder)
if kodi == 'yes':
    def addon(ident):
        if ident == 'service.kodi.ios.bootstrap' and shared:
            return types.SimpleNamespace(getAddonInfo=lambda key: shared)
        raise RuntimeError('no such add-on')
    sys.modules['xbmcaddon'] = types.SimpleNamespace(Addon=addon)
module = __import__(name)
print(module.t('Go back to Kodi.'))
print('words' if 'reimagined_words' in sys.modules else 'english only')
'''


class Copies(unittest.TestCase):
    def run_copy(self, name, shared, kodi):
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(LIB / (name + '.py'), folder)
            done = subprocess.run([sys.executable, '-I', '-B', '-c', RUN, folder, name, shared, kodi], capture_output=True, text=True, encoding='utf-8', cwd=folder, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        return done.stdout.split('\n')

    def test_each_copy_imports_without_the_word_list_and_answers_in_english(self):
        for name in COPIED:
            for kodi in ('yes', 'no'):
                with self.subTest(name=name, kodi=kodi):
                    self.assertEqual(self.run_copy(name, '', kodi)[:2], ['Go back to Kodi.', 'english only'])

    def test_each_copy_finds_the_word_list_in_the_bootstrap_add_on(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / 'resources/lib').mkdir(parents=True)
            shutil.copy(LIB / 'reimagined_words.py', Path(home) / 'resources/lib')
            for name in COPIED:
                with self.subTest(name=name):
                    self.assertEqual(self.run_copy(name, home, 'yes')[1], 'words')

    def test_nothing_else_copied_imports_the_word_list_unguarded(self):
        text = (LIB.parents[2] / 'deck-picker/deck_picker.py').read_text(encoding='utf-8')
        self.assertNotIn('\nimport reimagined_words', text)
        self.assertNotIn('\nfrom reimagined_words', text)


if __name__ == '__main__':
    unittest.main()

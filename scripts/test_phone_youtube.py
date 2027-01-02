import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
"""YouTube in the iPhone app, for the trailers (Sir, 2026-12-28): Kodi's own archive, pinned, packed as it is, and quiet on its first video."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(shared_files.LIB)]
import build_customized_ipa as ipa  # noqa: E402
import youtube_quiet  # noqa: E402

YOUTUBE = 'plugin.video.youtube'


class Packed(unittest.TestCase):
    def test_it_is_the_archive_windows_pins(self):
        pin = json.loads((ROOT / 'migration/elementum-ios/source-lock.json').read_text(encoding='utf-8'))['extras'][YOUTUBE]
        windows = next(s for s in json.loads((ROOT / 'migration/windows/youtube.json').read_text(encoding='utf-8')) if s['id'] == YOUTUBE)
        self.assertEqual({k: pin[k] for k in ('version', 'url', 'sha256')}, {k: windows[k] for k in ('version', 'url', 'sha256')})
        self.assertEqual(pin['install'], 'app')
        self.assertNotIn(YOUTUBE, ipa.PHONE_LEFT_OUT)

    def test_what_it_needs_is_in_the_iphone_app(self):
        have = json.loads((ROOT / 'migration/ipa-addons/build-679.json').read_text(encoding='utf-8'))['addons']
        number = lambda text: tuple(int(n) for n in text.split('.')[:3])
        self.assertGreaterEqual(number(have['script.module.requests']['version']), (2, 27, 1))
        self.assertGreaterEqual(number(have['inputstream.adaptive']['version']), (19, 0, 0))      # Kodi's own iOS app brings it
        self.assertFalse('inputstream.adaptive'.startswith(ipa.PRUNE_PREFIXES))

    def test_the_app_takes_it_unaltered(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / 'in/modules').mkdir(parents=True)
            (t / 'in/extras-app').mkdir()
            files = {YOUTUBE + '/addon.xml': b'<addon id="plugin.video.youtube" version="7.4.4"/>', YOUTUBE + '/resources/lib/plugin.py': b'pass\n'}
            with zipfile.ZipFile(t / 'in/extras-app' / (YOUTUBE + '.zip'), 'w') as z:
                for name, data in files.items():
                    z.writestr(name, data)
            (t / 'app/addons').mkdir(parents=True)
            self.assertEqual(ipa.add_phone_inputs(t / 'in', t / 'app', t / 'app/addons')['addons'], [YOUTUBE])
            for name, data in files.items():
                self.assertEqual((t / 'app/addons' / name).read_bytes(), data)


class YouTube:
    def __init__(self, runs=0):
        self.values = {'kodion.setup_wizard': True, 'kodion.setup_wizard.forced_runs': runs}

    def getSettingInt(self, key):
        return self.values[key]

    def setSettingInt(self, key, value):
        self.values[key] = value

    setSettingBool = setSettingInt


class Quiet(unittest.TestCase):
    def test_a_new_one_is_marked_once_as_windows_does_it(self):
        addon, said = YouTube(), []
        self.assertTrue(youtube_quiet.quiet(lambda ident: addon, said.append))
        self.assertEqual(addon.values, {'kodion.setup_wizard': False, 'kodion.setup_wizard.forced_runs': youtube_quiet.ASKED})
        self.assertFalse(youtube_quiet.quiet(lambda ident: addon, said.append))
        self.assertEqual(len(said), 1)
        self.assertIn("'kodion.setup_wizard.forced_runs', %d)" % youtube_quiet.ASKED,
                      (ROOT / 'migration/windows/service.kodi.windows.bootstrap/kept_addons.py').read_text(encoding='utf-8'))

    def test_someone_who_uses_it_keeps_their_settings(self):
        addon = YouTube(runs=5)
        self.assertFalse(youtube_quiet.quiet(lambda ident: addon, lambda text: None))
        self.assertEqual(addon.values, {'kodion.setup_wizard': True, 'kodion.setup_wizard.forced_runs': 5})

    def test_without_the_add_on_the_start_goes_on(self):
        def absent(ident):
            raise RuntimeError('Unknown addon id')
        said = []
        self.assertFalse(youtube_quiet.quiet(absent, said.append))
        self.assertIn('RuntimeError', said[0])

    def test_the_service_does_it_before_the_clean_up(self):
        text = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertLess(text.index('youtube_quiet.quiet('), text.index('import retired_addons,'))


if __name__ == '__main__':
    unittest.main()

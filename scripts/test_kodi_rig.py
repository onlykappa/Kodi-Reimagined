"""The desktop Kodi rig (scripts/kodi_rig.py) stays usable: its scenarios build the states the approved boards
show, the add-on entry it patches still exists, and every board has a recipe. No Kodi needed."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import os
import sys
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Rig(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ['KODI_RIG_HOME'] = self.tmp.name
        self.rig = load('kodi_rig')
        self.scenarios = load('kodi_rig_scenarios')

    def tearDown(self):
        os.environ.pop('KODI_RIG_HOME', None)
        self.tmp.cleanup()

    def test_rig_files_live_outside_the_repository(self):
        self.assertEqual(self.rig.RIG, Path(self.tmp.name))
        self.assertFalse(str(self.rig.SHOTS).startswith(str(ROOT)))

    def test_local_ipa_must_contain_product_skin_and_is_extracted(self):
        ipa = Path(self.tmp.name) / 'candidate.ipa'
        base = 'Payload/Kodi.app/AppData/AppHome/addons/'
        with zipfile.ZipFile(ipa, 'w') as z:
            z.writestr(base + 'skin.fixture/addon.xml', '<addon/>')
        with self.assertRaisesRegex(ValueError, 'current Kodi iOS Reimagined skin'):
            self.rig.fetch_addons('unused', ipa)
        with zipfile.ZipFile(ipa, 'w') as z:
            z.writestr(base + 'skin.arctic.fuse.3/addon.xml', '<addon id="skin.arctic.fuse.3"/>')
            z.writestr(base + 'script.fixture/addon.xml', '<addon id="script.fixture"/>')
            z.writestr(base + 'service.kodi.ios.bootstrap/seed/addon_data/test/settings.xml', '<settings/>')
        self.rig.fetch_addons('unused', ipa)
        self.assertTrue((self.rig.FUSE / 'addon.xml').is_file())
        self.assertTrue((self.rig.ADDONS / 'script.fixture/addon.xml').is_file())
        self.assertTrue((self.rig.RIG / 'packaged-seed/addon_data/test/settings.xml').is_file())
        with zipfile.ZipFile(ipa, 'a') as z:
            z.writestr(base + '../escape', 'bad')
        with self.assertRaisesRegex(ValueError, 'Unsafe path'):
            self.rig.fetch_addons('unused', ipa)

    def test_portrait_profile_uses_product_skin_and_current_seed(self):
        portrait = load('portrait_rig')
        portrait.module = lambda name: SimpleNamespace(update_nodes=lambda profile: None, patch_skin=lambda skin: None) if name == 'navigation' else SimpleNamespace(build=lambda skin, profile: None)
        root = Path(self.tmp.name); addons = root / 'input-addons'; addons.mkdir()
        skin = root / 'input-skin'; skin.mkdir()
        (skin / 'addon.xml').write_text('<addon id="skin.arctic.fuse.3"/>')
        home = root / 'home'; portrait.prepare(addons, skin, home)
        profile = home / '.kodi/userdata'
        self.assertIn('skin.arctic.fuse.3', (profile / 'guisettings.xml').read_text())
        self.assertTrue((profile / 'addon_data/skin.arctic.fuse.3/settings.xml').is_file())
        self.assertTrue((profile / 'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3').is_dir())

    def test_generate_command_dispatches(self):
        from unittest.mock import patch
        with patch.object(self.rig, 'generate') as generate, patch.object(sys, 'argv', ['kodi_rig.py', 'generate']):
            self.rig.main()
        generate.assert_called_once()

    def test_every_board_has_a_recipe(self):
        self.assertEqual(sorted(self.rig.BOARDS), list(range(1, 10)))
        for name, page, click in self.rig.BOARDS.values():
            self.assertIn(name, self.scenarios.SCENARIOS)

    def test_scenarios_give_the_boards_states(self):
        with tempfile.TemporaryDirectory() as profile:
            modes = {name: self.scenarios.run(profile, name)['mode'] for name in ('running', 'airplay', 'idle', 'stale')}
        self.assertEqual(modes['running'], 'running')
        self.assertEqual(modes['airplay'], 'needs_you')
        self.assertNotEqual(modes['idle'], 'running')
        self.assertNotEqual(modes['stale'], 'running')

    def test_bootstrap_copy_turns_the_service_off_and_adds_the_rig_entry(self):
        dest = Path(self.tmp.name) / 'boot'
        self.rig.bootstrap_copy(dest)
        self.assertNotIn('xbmc.service', (dest / 'addon.xml').read_text())
        self.assertIn("'rig_builtin','rig_generate','rig_live','rig_watch','transfers','recover')", (dest / 'default.py').read_text())
        self.assertIn(repr(str(self.rig.BUILTINS)), (dest / 'rig_builtin.py').read_text())      # written as a Python string (a Windows path has its backslashes doubled)
        self.assertIn('from startup import generate', (dest / 'rig_generate.py').read_text())
        self.assertFalse(list(dest.rglob('__pycache__')))

    def test_side_by_side_is_labelled(self):
        from PIL import Image
        a, b, out = (Path(self.tmp.name) / n for n in ('a.png', 'b.png', 'out.png'))
        Image.new('RGB', (603, 1300), 'black').save(a)
        Image.new('RGB', (603, 1167), 'black').save(b)
        self.rig.side(a, b, out)
        with Image.open(out) as image:
            self.assertEqual(image.size, (1216, 1207))


if __name__ == '__main__':
    unittest.main()

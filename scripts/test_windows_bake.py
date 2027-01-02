import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bake = load('windows_bake')
package = load('windows_package')
GENERATED = '<includes><include name="skinvariables-homewidgets-standard"/></includes>'
VIEWS = '<includes><expression name="Exp_X">true</expression></includes>'


def make_install(root, rebuild='ios-touch-navigation-r11', shortcut='[]'):
    """A staged install in miniature: the skin (addon.xml, shortcuts, an empty stub include), the PC add-on's addon.xml and the prebaked skin settings."""
    skin = root / 'addons/skin.arctic.fuse.3'
    (skin / '1080i').mkdir(parents=True)
    (skin / 'shortcuts').mkdir()
    (skin / 'addon.xml').write_text('<addon id="skin.arctic.fuse.3" version="1:3.4.8"/>', encoding='utf-8')
    (skin / 'shortcuts/skinvariables-generator.json').write_text('{"output": "x-{skinuser}.xml"}', encoding='utf-8')
    (skin / 'shortcuts/skinvariables-shortcut-homewidgets.json').write_text(shortcut, encoding='utf-8')
    for name in bake.INCLUDES:
        (skin / '1080i' / name).write_text('<includes>\n</includes>\n', encoding='utf-8')
    add_on = root / 'addons/service.kodi.windows.bootstrap'
    add_on.mkdir(parents=True)
    (add_on / 'addon.xml').write_text('<addon id="service.kodi.windows.bootstrap" version="1.0.0"/>', encoding='utf-8')
    settings = root / 'portable_data/userdata/addon_data/skin.arctic.fuse.3'
    settings.mkdir(parents=True)
    (settings / 'settings.xml').write_text('<settings><setting id="Shortcuts.RebuildDateTime" type="string">%s</setting></settings>' % rebuild, encoding='utf-8')
    return root


def make_built(root):
    """What a finished first start leaves in a copy: the two generated files, the mark, the stamp and script.skinvariables' data."""
    skin = root / 'addons/skin.arctic.fuse.3'
    (skin / '1080i' / bake.INCLUDES[0]).write_text(VIEWS, encoding='utf-8')
    (skin / '1080i' / bake.INCLUDES[1]).write_text(GENERATED, encoding='utf-8')
    value = json.dumps(bake.versions(root), sort_keys=True)
    (skin / bake.MARK).write_text(value, encoding='utf-8')
    data = root / 'portable_data/userdata/addon_data'
    (data / bake.ID).mkdir(parents=True)
    (data / bake.ID / bake.STAMP).write_text(value, encoding='utf-8')
    nodes = data / 'script.skinvariables/nodes/skin.arctic.fuse.3'
    nodes.mkdir(parents=True)
    (nodes / 'skinvariables-shortcut-homewidgets.json').write_text('[]', encoding='utf-8')
    (data / 'script.skinvariables/skin.arctic.fuse.3-viewtypes.json').write_text('{"library": {}}', encoding='utf-8')


class ReadyMade(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.baked = self.tmp / 'baked'
        built = make_install(self.tmp / 'built')
        make_built(built)
        bake.capture(built, baked=self.baked)

    def test_the_service_stamp_and_the_ones_written_here_are_the_same_three_values(self):
        install = make_install(self.tmp / 'new')
        bake.seed(install, baked=self.baked)
        stamp = json.loads((install / 'portable_data/userdata/addon_data/service.kodi.windows.bootstrap/skin_includes.json').read_text(encoding='utf-8'))
        self.assertEqual(stamp, {'skin': '1:3.4.8', 'package': '1.0.0', 'nodes': bake.nodes_revision(), 'baked': True})
        self.assertEqual(json.loads((install / 'addons/skin.arctic.fuse.3/kodi-includes-built.json').read_text(encoding='utf-8')), stamp)
        source = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn("INCLUDES_STAMP = 'skin_includes.json'", source)
        self.assertIn("INCLUDES_MARK = 'kodi-includes-built.json'", source)

    def test_a_matching_skin_gets_the_two_generated_files_and_script_skinvariables_data(self):
        install = make_install(self.tmp / 'new')
        placed = bake.seed(install, baked=self.baked)
        self.assertIn('script.skinvariables', placed)
        skin = install / 'addons/skin.arctic.fuse.3/1080i'
        self.assertEqual((skin / bake.INCLUDES[0]).read_text(encoding='utf-8'), VIEWS)
        self.assertEqual((skin / bake.INCLUDES[1]).read_text(encoding='utf-8'), GENERATED)
        data = install / 'portable_data/userdata/addon_data/script.skinvariables'
        self.assertTrue((data / 'nodes/skin.arctic.fuse.3/skinvariables-shortcut-homewidgets.json').is_file())
        self.assertTrue((data / 'skin.arctic.fuse.3-viewtypes.json').is_file())

    def test_a_skin_that_changed_gets_nothing_and_is_told_why(self):
        install = make_install(self.tmp / 'new', shortcut='[{"a": 1}]')
        answer = bake.seed(install, baked=self.baked)
        self.assertTrue(isinstance(answer, str) and answer.startswith('stale'))
        self.assertEqual((install / 'addons/skin.arctic.fuse.3/1080i' / bake.INCLUDES[1]).read_text(encoding='utf-8'), '<includes>\n</includes>\n')
        self.assertFalse((install / 'addons/skin.arctic.fuse.3/kodi-includes-built.json').exists())
        self.assertFalse((install / 'portable_data/userdata/addon_data/service.kodi.windows.bootstrap').exists())

    def test_a_set_that_does_not_fit_is_shouted_in_the_package_log(self):
        install = make_install(self.tmp / 'new', shortcut='[{"a": 1}]')
        text = bake.report(bake.seed(install, baked=self.baked))
        self.assertIn('NOT READY-MADE', text)
        self.assertIn('::warning', text)
        self.assertNotIn('NOT READY-MADE', bake.report(['a', 'b']))
        self.assertIn('none kept', bake.report(None))

    def test_another_rebuild_string_or_skin_version_is_a_different_skin(self):
        with patch.object(bake, 'rebuild_string', return_value='ios-touch-navigation-r12'):
            self.assertTrue(bake.seed(make_install(self.tmp / 'a'), baked=self.baked).startswith('stale'))

    def test_other_row_definitions_in_the_package_are_a_different_skin(self):
        install = make_install(self.tmp / 'a')
        seed = install / bake.SEED_NODES
        seed.mkdir(parents=True)
        (seed / 'skinvariables-shortcut-homewidgets.json').write_text('[{"label": "x"}]', encoding='utf-8')
        self.assertTrue(bake.seed(install, baked=self.baked).startswith('stale'))

    def test_the_string_is_the_one_the_first_start_sets_not_the_one_in_the_packages_settings_file(self):
        source = shared_files.find('navigation').read_text(encoding='utf-8')
        self.assertIn("REVISION='%s'" % bake.rebuild_string(), source)

    def test_line_endings_do_not_change_the_key(self):
        a = make_install(self.tmp / 'a')
        b = make_install(self.tmp / 'b')
        (a / 'addons/skin.arctic.fuse.3/shortcuts/skinvariables-shortcut-homewidgets.json').write_bytes(b'[\n]')
        (b / 'addons/skin.arctic.fuse.3/shortcuts/skinvariables-shortcut-homewidgets.json').write_bytes(b'[\r\n]')
        self.assertEqual(bake.inputs_key(a), bake.inputs_key(b))

    def test_no_baked_set_leaves_the_old_first_start_alone(self):
        self.assertIsNone(bake.seed(make_install(self.tmp / 'new'), baked=self.tmp / 'nothing'))

    def test_a_copy_that_has_not_built_them_is_refused(self):
        install = make_install(self.tmp / 'raw')
        with self.assertRaises(ValueError):
            bake.capture(install, baked=self.tmp / 'x')
        make_built(install)
        (install / 'addons/skin.arctic.fuse.3/1080i' / bake.INCLUDES[1]).write_text('<includes>\n</includes>\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            bake.capture(install, baked=self.tmp / 'x')

    def test_the_package_accepts_these_profile_files_and_nothing_else_of_the_add_on(self):
        install = make_install(self.tmp / 'new')
        bake.seed(install, baked=self.baked)
        self.assertEqual(package.audit(install), [])
        other = install / 'portable_data/userdata/addon_data/script.skinvariables/tokens.json'
        other.write_text('{}', encoding='utf-8')
        self.assertEqual(package.audit(install), ['portable_data/userdata/addon_data/script.skinvariables/tokens.json'])


class Committed(unittest.TestCase):
    def test_the_kept_set_is_complete_and_for_the_nodes_revision_the_service_has(self):
        meta = json.loads((bake.BAKED / 'bake.json').read_text(encoding='utf-8'))
        self.assertEqual(meta['versions']['nodes'], bake.nodes_revision())
        for name in bake.INCLUDES:
            self.assertIn('<include', (bake.BAKED / name).read_text(encoding='utf-8'))
        self.assertTrue(list((bake.BAKED / 'profile/script.skinvariables/nodes').rglob('*.json')))

    def test_nothing_personal_is_in_the_kept_set(self):
        for path in bake.BAKED.rglob('*'):
            if path.is_file():
                text = path.read_text(encoding='utf-8', errors='replace').lower()
                for word in ('api_key', 'token', 'password', 'c:\\users'):
                    self.assertNotIn(word, text, '%s in %s' % (word, path.name))

    def test_the_staging_step_places_them(self):
        source = (ROOT / 'scripts/windows_initialize.py').read_text(encoding='utf-8')
        self.assertIn('windows_bake', source)
        self.assertLess(source.index('windows_bake'), source.index("(install / 'windows-manifest.json').write_text"))


if __name__ == '__main__':
    unittest.main()

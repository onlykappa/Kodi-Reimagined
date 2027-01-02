import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import importlib.util
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_prebake', ROOT / 'scripts/windows_prebake.py')
prebake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prebake)
NODES = 'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3'


class Prebake(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        shared = self.tmp / 'addons/service.kodi.ios.bootstrap'
        shutil.copytree(shared_files.BOOT, shared, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch', self.tmp / 'addons/plugin.video.kodi.ios.watch',
                        ignore=shutil.ignore_patterns('__pycache__'))
        seed = shared / 'seed'
        (seed / 'addon_data/skin.arctic.fuse.3').mkdir(parents=True)
        (seed / 'addon_data/skin.arctic.fuse.3/settings.xml').write_text(
            '<settings><setting id="HomeSwitcher.Home.Spotlight.Path" type="string">special://skin/extras/playlists/RandomMovies.xsp</setting>'
            '<setting id="keep.me" type="bool">true</setting></settings>', encoding='utf-8')
        shutil.copytree(ROOT / 'snapshot/userdata' / NODES, seed / NODES)
        self.profile = self.tmp / 'portable_data/userdata'
        self.profile.mkdir(parents=True)

    def test_rows_and_heroes_are_written_with_their_flags(self):
        done = prebake.prebake(self.tmp, self.profile)
        self.assertEqual(done['heroes'], 3)
        self.assertGreater(done['rows'], 10)                              # the shipped lists match the rows once `hide_unaired=true` is allowed for
        files = list((self.profile / 'addon_data/plugin.video.kodi.ios.watch/listings').glob('*.json'))
        self.assertEqual(len(files), done['rows'] + done['heroes'])
        copy = json.loads(files[0].read_text(encoding='utf-8'))
        self.assertTrue(copy['items'])
        root = ET.parse(str(self.profile / 'addon_data/skin.arctic.fuse.3/settings.xml')).getroot()
        settings = {n.get('id').lower(): (n.get('type'), n.text) for n in root.findall('setting')}     # Kodi compares setting names without case
        self.assertEqual(settings['portrait.fusestartupdone'], ('bool', 'false'))   # the skin's cover stays over Home until the first-run sheet is open (owner, 2026-12-12)
        self.assertEqual(settings['portrait.firstcover'], ('bool', 'false'))
        self.assertEqual(settings['keep.me'], ('bool', 'true'))
        self.assertIn('themoviedb.helper', settings['homeswitcher.home.spotlight.path'][1])
        self.assertEqual(sum(1 for k, v in settings.items() if k.startswith('portraitcache.') and v[1] != 'false'), done['rows'] + done['heroes'])

    def test_a_package_without_row_definitions_or_lists_is_left_alone(self):
        shutil.rmtree(str(self.tmp / 'addons/plugin.video.kodi.ios.watch/resources/seeds'))
        self.assertIsNone(prebake.prebake(self.tmp, self.profile))

    def test_a_list_made_without_hide_unaired_matches_the_row_that_asks_for_it(self):
        out = prebake.with_unaired({'plugin://x/?info=a': [1]})
        self.assertEqual(out['plugin://x/?info=a&hide_unaired=true'], [1])

    def finished(self):
        root = ET.parse(str(self.profile / 'addon_data/skin.arctic.fuse.3/settings.xml')).getroot()
        return {n.get('id').lower(): (n.get('type'), n.text) for n in root.findall('setting')}

    def test_every_on_off_name_our_python_asks_for_is_in_the_finished_file(self):
        """Kodi 21.3 makes an on/off name it does not know the moment it is asked for, and starts its save timer from the asking thread; when the main thread sets a skin setting at the
        same time Kodi can close itself (CSkinInfo::TranslateBool, CSkinSettingUpdateHandler::TriggerSave; 12 of 171 first starts on iPhone simulators). A new name goes into ASKED."""
        shutil.copy(str(ROOT / 'migration/ios/userdata/addon_data/skin.arctic.fuse.3/settings.xml'),
                    str(self.tmp / 'addons/service.kodi.ios.bootstrap/seed/addon_data/skin.arctic.fuse.3/settings.xml'))
        prebake.prebake(self.tmp, self.profile)
        have = {name for name, (kind, _) in self.finished().items() if kind == 'bool'}
        names, unknown = asked_names()
        self.assertGreater(len(names), 30)
        self.assertEqual({n: where for n, where in sorted(names.items()) if n.lower() not in have and n not in ON_PAGES_ONLY}, {})
        self.assertEqual(unknown, COMPUTED)       # a new place that works its name out: look which names it can ask for, then add the place here

    def test_a_row_without_a_copy_has_its_mark_too_switched_off(self):
        """The copies' thread (ios_cache.Flags) asks for the mark of every row, made or not."""
        seeds = self.tmp / 'addons/plugin.video.kodi.ios.watch/resources/seeds/listings.json'
        prebake.prebake(self.tmp, self.profile)
        marks = {k for k in self.finished() if k.startswith('portraitcache.r')}
        seeds.write_text('{}', encoding='utf-8')
        prebake.prebake(self.tmp, self.profile)
        self.assertEqual({k: v for k, v in self.finished().items() if k.startswith('portraitcache.r')}, {k: ('bool', 'false') for k in marks})

    def test_what_the_package_already_says_is_not_switched_off(self):
        seed = self.tmp / 'addons/service.kodi.ios.bootstrap/seed/addon_data/skin.arctic.fuse.3/settings.xml'
        seed.write_text('<settings><setting id="stream.owndownloads" type="bool">true</setting></settings>', encoding='utf-8')
        prebake.prebake(self.tmp, self.profile)
        self.assertEqual(self.finished()['stream.owndownloads'], ('bool', 'true'))
        ids = [n.get('id').lower() for n in ET.parse(str(self.profile / 'addon_data/skin.arctic.fuse.3/settings.xml')).getroot()]
        self.assertEqual(len(ids), len(set(ids)))


# In our Python only as text for the skin's pages, which Kodi reads on its main thread, or for the iPhone's own tab bar.
ON_PAGES_ONLY = {'Portrait.NativeTabBar', 'ios_osd_ends', 'ios_osd_info_default', 'ios_osd_timeout_3', 'ios_osd_timeout_default'}
# Places that work the name out, with the names they can come to.
COMPUTED = {
    'ios_cache.py: key', 'portrait.py: key',                                                            # the rows' marks, the tabs
    'native_ui.py: k', 'tabs_sync.py: k',                                                               # the tabs: Portrait.TabOff.*
    'service.py: id', 'service.py: ident',                                                              # the seed's own names
    'set_page.py: name', "settings_page.py: sw['setting']", 'switch_pages.py: setting',                 # the tables of the settings pages (S and SK, read below)
    'portrait.py: INFO_OPT_IN[key]', 'portrait.py: INFO_OPT_OUT[key]', 'portrait.py: m.group(1)',       # text for the skin's pages
    'settings_page.py: badge',                                                                          # text for the skin's pages
    'portrait.py: setting',                                                                             # Startup.EnableHubPreloading, Startup.DisableWaitForLoad: in the seed
    'setting_names.py: name',                                                                           # the start page's own list, only in packages that bring one
    'stream_quality.py: setting',                                                                       # the quality question (skin_on, read below)
}


def asked_names():
    """({name: where}, {places whose name cannot be read}) of every Skin.HasSetting in our Python, the page makers of migration/windows/ui left out."""
    trees, fixed = {}, {}
    for folder in ('migration/bundled-bootstrap', 'migration/windows', 'migration/import-overlays'):
        for path in sorted((ROOT / folder).rglob('*.py')):
            if 'ui' in path.relative_to(ROOT).parts:
                continue
            tree = trees[path] = ast.parse(path.read_text(encoding='utf-8'))
            for node in tree.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            fixed[path.stem, target.id] = node.value.value

    def value(path, node):
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else None
        if isinstance(node, ast.Name):
            return fixed.get((path.stem, node.id))
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            return fixed.get((node.value.id, node.attr))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            left, right = value(path, node.left), value(path, node.right)
            return left + right if left is not None and right is not None else None
        return None

    names, unknown = {}, set()
    for path, tree in trees.items():
        inside = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) and 'Skin.HasSetting(%' in str(node.left.value):
                inside.add(id(node.left))
                given = node.right.elts if isinstance(node.right, ast.Tuple) else [node.right]
                text, parts = node.left.value, [value(path, item) for item in given]
                at = 0
                for hit in re.finditer(r'%[sd]', text):
                    opened = text.rfind('Skin.HasSetting(', 0, hit.start())
                    if opened >= 0 and ')' not in text[opened:hit.start()] and text[opened:hit.start()].endswith('('):
                        rest = text[hit.start():text.index(')', hit.start())]
                        mine = parts[at:at + rest.count('%')]
                        if None in mine:
                            unknown.add('%s: %s' % (path.name, ast.unparse(given[at + mine.index(None)])))
                        else:
                            names.setdefault(rest.replace('%s', '{}').format(*mine), path.name)
                    at += 1
            elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and isinstance(node.left, ast.Constant) and str(node.left.value).endswith('Skin.HasSetting('):
                found = value(path, node.right)
                unknown.add('%s: %s' % (path.name, ast.unparse(node.right))) if found is None else names.setdefault(found, path.name)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ('S', 'SK', 'skin_on'):      # the settings pages' tables, and the quality question
                place = {'S': 2, 'SK': 0, 'skin_on': 0}[node.func.id]
                found = value(path, node.args[place]) if len(node.args) > place else None
                if found:
                    names.setdefault(found, path.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in inside:
                for name in re.findall(r'Skin\.HasSetting\(([^()%{$]+)\)', node.value):
                    names.setdefault(name, path.name)
    return names, unknown


if __name__ == '__main__':
    unittest.main()

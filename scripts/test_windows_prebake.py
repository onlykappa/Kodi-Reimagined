import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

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
        shutil.copytree(ROOT / 'migration/bundled-bootstrap', shared, ignore=shutil.ignore_patterns('__pycache__'))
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
        self.assertNotIn('portrait.fusestartupdone', settings)   # the skin's cover stays over Home until the first-run sheet is open (owner, 2026-12-12)
        self.assertNotIn('portrait.firstcover', settings)
        self.assertEqual(settings['keep.me'], ('bool', 'true'))
        self.assertIn('themoviedb.helper', settings['homeswitcher.home.spotlight.path'][1])
        self.assertEqual(sum(1 for k in settings if k.startswith('portraitcache.')), done['rows'] + done['heroes'])

    def test_a_package_without_row_definitions_or_lists_is_left_alone(self):
        shutil.rmtree(str(self.tmp / 'addons/plugin.video.kodi.ios.watch/resources/seeds'))
        self.assertIsNone(prebake.prebake(self.tmp, self.profile))

    def test_a_list_made_without_hide_unaired_matches_the_row_that_asks_for_it(self):
        out = prebake.with_unaired({'plugin://x/?info=a': [1]})
        self.assertEqual(out['plugin://x/?info=a&hide_unaired=true'], [1])


if __name__ == '__main__':
    unittest.main()

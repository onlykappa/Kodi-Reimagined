"""ISSUE-701: the packaged skin is hashed once per install, not on every start (iPhone 7: about 5 s of each start)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import bootstrap  # noqa: E402

ADDON = '<addon id="skin.arctic.fuse.3" name="Arctic Fuse 3" version="1.0"/>'


def layout(root):
    skin = root / 'bundle/skin.arctic.fuse.3'
    skin.mkdir(parents=True)
    (skin / 'addon.xml').write_text(ADDON)
    (skin / 'a.txt').write_text('a')
    seed = root / 'bundle/service.kodi.ios.bootstrap/seed'
    seed.mkdir(parents=True)
    home = root / 'home'
    (home / 'addons').mkdir(parents=True)
    item = {'id': 'skin.arctic.fuse.3', 'version': '1.0', 'tree_sha256': bootstrap.tree_digest(skin)}
    return seed, home, item


class Stamp(unittest.TestCase):
    def test_second_start_does_not_hash_the_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed, home, item = layout(Path(tmp))
            bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)   # copies, verifies and stamps
            with mock.patch.object(bootstrap, 'tree_digest', side_effect=AssertionError('hashed again')):
                bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)

    def test_a_different_install_folder_is_hashed_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed, home, item = layout(Path(tmp))
            bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)
            (home / 'addons/.ios-verified-skin.arctic.fuse.3').write_text('/elsewhere|' + item['tree_sha256'])
            with mock.patch.object(bootstrap, 'tree_digest', wraps=bootstrap.tree_digest) as spy:
                bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)
            self.assertTrue(spy.called)

    def test_a_changed_source_is_still_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            seed, home, item = layout(Path(tmp))
            bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)
            (home / 'addons/.ios-verified-skin.arctic.fuse.3').unlink()
            (Path(tmp) / 'bundle/skin.arctic.fuse.3/a.txt').write_text('changed')
            with self.assertRaises(ValueError):
                bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda text: None)


if __name__ == '__main__':
    unittest.main()

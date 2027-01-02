"""Another number on the skin stops the build: a phone that updates would stop in its set-up (skin_number.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest

import shared_files
sys.path.insert(0, str(shared_files.LIB))
import bootstrap
import skin_number

ROOT = Path(__file__).resolve().parents[1]


def skin(folder, number):
    folder.mkdir(parents=True)
    (folder / 'addon.xml').write_text('<addon id="skin.arctic.fuse.3" version="%s"/>' % number, encoding='utf-8')
    return folder


class Number(unittest.TestCase):
    def test_only_the_number_on_the_phones_is_built(self):
        with tempfile.TemporaryDirectory() as folder:
            skin_number.check(skin(Path(folder) / 'same', '3.4.8'))
            for other in ('3.4.9', '3.4.7', '4.0.0'):
                with self.assertRaisesRegex(ValueError, other):
                    skin_number.check(skin(Path(folder) / other, other))

    def test_why_an_update_with_another_number_stops_on_the_phone(self):
        """When this goes red, stage_skins has learned it, and skin_number.py may go."""
        for number, stops in ((skin_number.NUMBER, False), ('3.4.9', True)):
            with tempfile.TemporaryDirectory() as folder:
                seed, home = Path(folder) / 'app/addons/service.kodi.ios.bootstrap/seed', Path(folder) / 'home'
                seed.mkdir(parents=True)
                new = skin(Path(folder) / 'app/addons/skin.arctic.fuse.3', number)
                skin(home / 'addons/skin.arctic.fuse.3', skin_number.NUMBER)
                item = {'id': new.name, 'version': number, 'tree_sha256': bootstrap.tree_digest(new)}
                run = lambda: bootstrap.stage_skins(seed, home, [item], lambda paths: None, log=lambda *_: None)
                if stops:
                    self.assertRaisesRegex(ValueError, 'version conflicts', run)
                else:
                    run()

    def test_both_builders_look_and_the_source_has_it(self):
        for name in ('build_customized_ipa.py', 'windows_payload.py'):      # Android's package is made by the first
            self.assertEqual((ROOT / 'scripts' / name).read_text(encoding='utf-8').count('skin_number.check('), 1, name)
        own, = [row for row in json.loads((ROOT / 'migration/import-inputs/jurial-sources.json').read_text(encoding='utf-8')) if row['id'] == 'skin.arctic.fuse.3']
        self.assertEqual(own['version'], skin_number.NUMBER)


if __name__ == '__main__':
    unittest.main()

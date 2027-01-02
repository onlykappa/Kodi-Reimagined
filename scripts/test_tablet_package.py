"""What a tablet held sideways needs, put into a phone package: Kodi finds the pages, turns the add-on on, and the first start still accepts the skin."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import portrait
sys.path.insert(1, str(shared_files.ROOT / 'migration/android/bootstrap'))
import android_turn
import skin_extras
import tablet_package

ADDON = ('<addon id="skin.arctic.fuse.3" version="3.4.8">\n    <extension point="xbmc.gui.skin">\n        <res aspect="9:19" default="false" folder="portrait" width="1080" height="2090" />\n'
         '        <res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" />\n    </extension>\n</addon>\n')


class Package(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = Path(holder.name)
        self.skin = self.base / 'addons' / tablet_package.SKIN
        for path, text in ((self.skin / 'addon.xml', ADDON), (self.base / 'system/addon-manifest.xml', '<addons><addon>xbmc.python</addon></addons>'),
                           (self.base / tablet_package.SEED, json.dumps({'addons': ['a'], 'mutable_skins': [{'id': tablet_package.SKIN, 'version': '3.4.8', 'tree_sha256': 'old'}]}))):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')

    def pages(self, skin):
        (skin / 'tablet').mkdir()
        (skin / 'tablet/Home.xml').write_text('<window/>', encoding='utf-8')
        (skin / 'extras/icons').mkdir(parents=True)
        (skin / 'extras/icons/win.png').write_bytes(b'picture')
        return ['Home.xml', 'IOSWinP2P.xml'], ['extras/icons/win.png'], []

    def test_all_of_it(self):
        said = tablet_package.add(self.base, self.pages)
        self.assertEqual(said['pages'], 2)          # as they were made; one is taken out again below
        # the first start copies the skin only when the number in its list is the skin's own
        seed = json.loads((self.base / tablet_package.SEED).read_text(encoding='utf-8'))
        self.assertEqual(seed['mutable_skins'][0]['tree_sha256'], tablet_package.digest(self.skin))
        self.assertEqual(seed['addons'], ['a'])
        # and the list for an app that updates: a page that was taken out again is not in it
        listing = (self.skin / skin_extras.LIST).read_bytes()
        self.assertEqual(seed['mutable_skins'][0]['own_files'], skin_extras.sha(listing))
        self.assertEqual(set(json.loads(listing)), {'tablet/Home.xml', 'extras/icons/win.png'})
        new = [node for node in ET.parse(self.base / 'system/addon-manifest.xml').getroot() if node.text == tablet_package.tablet_addon.NAME]
        self.assertEqual([node.attrib for node in new], [{}])
        self.assertTrue((self.base / 'addons' / tablet_package.tablet_addon.NAME / 'commands.py').is_file())
        self.assertEqual((self.skin / 'addon.xml').read_text(encoding='utf-8'), ADDON)       # no shape from the package

    def test_each_tablet_writes_its_own_shape_and_a_phone_none(self):
        tablet_package.add(self.base, self.pages)
        addon = self.skin / 'addon.xml'
        for turned, wanted in ((None, []), ((1920, 1200), ['1920 x 1200']), ((1920, 1234), ['1920 x 1234']), (None, [])):
            with mock.patch.object(portrait, 'TURNED', turned):
                portrait.add_resolutions(addon)
                self.assertFalse(portrait.add_resolutions(addon))
            rows = [node.attrib for node in ET.parse(addon).getroot().iter('res')]
            self.assertEqual(['%(width)s x %(height)s' % row for row in rows if row['folder'] == android_turn.FOLDER], wanted)


if __name__ == '__main__':
    unittest.main()

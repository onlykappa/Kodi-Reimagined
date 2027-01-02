import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import person_phone_page as page  # noqa: E402
import portrait  # noqa: E402
import settings_page  # noqa: E402


class PhonePersonPage(unittest.TestCase):
    def test_the_page_has_the_windows_controls_and_is_a_phone_page(self):
        root = ET.fromstring(page.page(portrait).split('\n', 1)[1])
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in ('9001', '9101', '9111', '9098', '9201', '9202', '9203', '9204'):
            self.assertIn(ident, ids)
        files = settings_page.files(portrait, lambda n: b'<window><controls /></window>')
        self.assertIn(portrait.FOLDER + '/IOSPerson.xml', files)

    def test_a_tap_on_starring_or_crew_opens_it_and_other_rows_do_not(self):
        def clicks(n, key):
            return portrait.info_row(n, key, 'x', False)
        self.assertIn('RunScript(service.kodi.ios.bootstrap,person)', clicks(0, 'cast'))
        self.assertIn('RunScript(service.kodi.ios.bootstrap,person)', clicks(1, 'crew'))
        self.assertNotIn('person', clicks(4, 'similar'))
        import default
        self.assertIn('person', default.PAGES)

    def test_the_starring_photos_are_round(self):
        """The circle goes on after the 2:3 photo is cut square; without scalediffuse its top and bottom come out flat (1.4, 0396ff67)."""
        row = ET.fromstring('<a>%s</a>' % portrait.info_row(0, 'cast', 'Starring', False))
        photos = [c for c in row.iter('control') if c.findtext('texture') == '$INFO[ListItem.Icon]']
        self.assertEqual(len(photos), 2)      # the row's plain and focused card
        for photo in photos:
            self.assertTrue(photo.find('texture').get('diffuse').endswith('avatar.png'))
            self.assertEqual((photo.findtext('width'), photo.findtext('aspectratio')), (photo.findtext('height'), 'scale'))
            self.assertEqual(photo.find('aspectratio').get('scalediffuse'), 'false')

    def test_every_picture_the_phone_pages_need_is_part_of_the_code(self):
        import providers_phone_page as providers
        pictures = providers.textures()                 # a missing icon stops here
        self.assertEqual(len(pictures), 11)          # ten, and the Debrid bolt of board mobile-01
        for data in pictures.values():
            self.assertTrue(data.startswith(b'\x89PNG'))

    def test_the_build_puts_the_shared_page_in_the_phone_add_on(self):
        build = (ROOT / 'scripts/build_customized_ipa.py').read_text(encoding='utf-8')
        self.assertIn("for shared_page in ('person_page.py','person_data.py','trailer_page.py')", build)


if __name__ == '__main__':
    sys.path.insert(0, str(shared_files.BOOT))
    unittest.main()

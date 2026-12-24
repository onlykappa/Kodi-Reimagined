"""No name or grey line of the Reimagined settings page is cut with dots, measured with the skin's own font. The font comes with a built copy, not with the
source: set KODI_FONTS to its skin fonts folder (or keep a test copy in the home folder), else the measuring test is skipped."""
import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/ui'))
import settings

LONGEST = ('\u25cf Real-Debrid in use', '\u25cf Premiumize in use', '\u25cf AllDebrid in use', '1023.9 GB used', 'Not signed in', '10 accounts', 'Google Drive', 'Not in this build')


def fonts():
    found = [os.environ.get('KODI_FONTS', '')]
    found += glob.glob(os.path.expanduser('~/Kodi-*/*/addons/skin.arctic.fuse.3/fonts'))
    return next((f for f in found if f and os.path.isfile(os.path.join(f, 'Inter-Bold.ttf'))), None)


class Fit(unittest.TestCase):
    def test_no_new_tag_takes_room_from_a_name(self):
        for _, items in settings.reimagined_rows():
            for _, spec, _ in items:
                self.assertNotIn('NEW', spec)

    @unittest.skipUnless(fonts(), 'no built copy with the skin fonts')
    def test_every_row_shows_all_of_its_words(self):
        from PIL import ImageFont
        bold = ImageFont.truetype(os.path.join(fonts(), 'Inter-Bold.ttf'), 30)
        regular = ImageFont.truetype(os.path.join(fonts(), 'Inter-Regular.ttf'), 24)
        for value in LONGEST:
            self.assertLessEqual(regular.getlength(value), settings.VALUE_W, value)
        for _, items in settings.reimagined_rows():
            for _, spec, value in items:
                room = settings.COL_W - settings.RTEXT - 64 - (settings.VALUE_W if value else 0)
                self.assertLessEqual(bold.getlength(spec[0]), room, spec[0])
                self.assertLessEqual(regular.getlength(spec[1]), room, spec[1])


if __name__ == '__main__':
    unittest.main()

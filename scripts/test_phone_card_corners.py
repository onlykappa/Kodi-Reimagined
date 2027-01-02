"""No picture on the phone's Providers, person and trailer pages is stretched with a border smaller than its own rounded corner (the desktop rig showed bent card edges),
and no dividing line is drawn under a card's last row."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB)]
import portrait
import settings_page
import providers_phone_page
import person_phone_page
import trailer_phone_page

P = types.SimpleNamespace(**vars(portrait))
RADIUS = {'group.png': settings_page.RADIUS, 'card43.png': 43, 'card23.png': 23, 'hl.png': 44}


def radius(name):
    if name.startswith('pill_'):
        return int(name[5:-4]) // 2
    return RADIUS.get(name, 0)


class Corners(unittest.TestCase):
    def test_every_border_holds_its_corner(self):
        for page in (providers_phone_page, person_phone_page, trailer_phone_page):
            seen = 0
            for element in ET.fromstring(page.page(P).split('?>', 1)[1]).iter():
                border, name = element.get('border'), (element.text or '').strip().split('/')[-1]
                if border and name.endswith('.png'):
                    seen += 1
                    self.assertGreaterEqual(int(border), radius(name), (page.__name__, name))
            self.assertTrue(seen, page.__name__)

    def test_the_new_corner_pictures_are_in_the_skin(self):
        made = settings_page.textures(P)
        self.assertIn('card43.png', made)
        self.assertIn('card23.png', made)

    def test_no_line_under_the_last_row(self):
        xml = providers_phone_page.page(P)
        lines = [c for c in ET.fromstring(xml.split('?>', 1)[1]).iter('control') if (c.findtext('height') == '2' and 'white.png' in (c.findtext('texture') or ''))]
        lines = [c for c in lines if c.findtext('width') != str(portrait.WIDTH - 2 * portrait.SIDE) or c.find('visible') is not None]     # the strip under a list is a cover, not a line
        self.assertTrue(lines)
        for line in lines:
            self.assertIn('ListItem.Property(last)', line.findtext('visible') or '')

    def test_the_lowest_row_in_view_shows_no_line_at_the_card_edge(self):
        controls = list(ET.fromstring(providers_phone_page.page(P).split('?>', 1)[1]).iter('control'))
        for at, control in enumerate(controls):
            if control.get('type') == 'list' and control.get('id') != '50':
                bottom = int(control.findtext('top')) + int(control.findtext('height'))
                self.assertTrue(any(c.findtext('height') == '2' and c.findtext('top') == str(bottom - 2) for c in controls[at + 1:]), control.get('id'))


if __name__ == '__main__':
    unittest.main()

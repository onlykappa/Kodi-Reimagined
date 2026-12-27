"""Windows Settings home, Settings search and Reimagined settings (migration/windows/ui/settings.py): the rules of the Version 1.2 boards. Host check, not device proof."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import settings  # noqa: E402
import setpage as sp  # noqa: E402


def num(control, tag):
    return int(float(control.findtext(tag) or 0))


def lines(root):
    return [c for c in root.iter('control') if c.get('type') == 'image' and c.findtext('texture') and c.find('texture').get('colordiffuse') == sp.SEP_W]


class Lines(unittest.TestCase):
    def test_no_line_touches_a_card_edge(self):
        for text, widths in ((settings.xml(), (settings.LEFT_W, settings.RIGHT_W)), (settings.reimagined_xml(), (settings.COL_W,)), (settings.search_xml(), (settings.RIGHT_W,))):
            found = lines(ET.fromstring(text))
            self.assertTrue(found)
            for c in found:
                self.assertEqual((num(c, 'left'), num(c, 'height')), (settings.LINE_IN, sp.HAIR))
                self.assertIn(num(c, 'width') + 2 * settings.LINE_IN, widths)
            self.assertNotIn('24EBEBF5', text)

    def test_no_line_above_a_first_row(self):
        for c in lines(ET.fromstring(settings.reimagined_xml())):
            self.assertGreater(num(c, 'top'), 0)
        self.assertNotIn(settings.line(0, settings.LEFT_W, settings.TOOLS_ID), settings.xml())      # a card of one row


class Reimagined(unittest.TestCase):
    def test_the_ring_is_blue_and_follows_the_card(self):
        text = settings.reimagined_xml()
        self.assertNotIn('round_s.png', text)
        ring = settings.blue_ring(9700, 0, settings.COL_W, settings.RROW, 'first')
        self.assertIn('sp_top.png', ring)
        self.assertIn(sp.BLUE, ring)
        self.assertIn(ring, text)
        self.assertEqual([settings.place(i, n) for i, n in ((0, 1), (0, 3), (1, 3), (2, 3))], ['only', 'first', 'mid', 'last'])

    def test_every_button_can_be_reached_and_back_works(self):
        root = ET.fromstring(settings.reimagined_xml())
        buttons = {int(c.get('id')): c for c in root.iter('control') if c.get('type') == 'button'}
        seen, todo = set(), [int(root.findtext('defaultcontrol'))]
        while todo:
            ident = todo.pop()
            if ident not in seen:
                seen.add(ident)
                todo += [int(m.text) for tag in ('onup', 'ondown', 'onleft', 'onright') for m in buttons[ident].findall(tag)]
        self.assertEqual(seen, set(buttons))
        self.assertEqual([c.text for c in buttons[settings.BACK].findall('onclick')][-1], 'Action(Back)')

    def test_board_tiles(self):
        tint = {key: spec[4] for _, items in settings.reimagined_rows() for key, spec, _ in items}
        self.assertEqual((tint['debrid'], tint['drive']), (settings.BLUE, settings.GREEN))


class Home(unittest.TestCase):
    def test_rows_say_what_their_pages_hold(self):
        text = {r[0]: r[1] for r in settings.right_rows()}
        self.assertEqual((text['Profiles'], text['Games']), ('Coming soon', 'Coming soon'))      # boards 5 and 8
        self.assertNotIn('weather', text['Services'].lower())                                    # board 4 leaves weather out



class SkinPage(unittest.TestCase):
    """Settings > Skin (board settings-16-skin): only settings our own pages read."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        import set_specs
        import set_extra
        cls.specs, cls.extra = set_specs, set_extra

    def test_the_tile_opens_our_page(self):
        self.assertIn(('Skin', 'RunScript(service.kodi.windows.bootstrap,setpage,skin)'), [(r[0], r[2]) for r in settings.right_rows()])
        self.assertEqual([name for name, _ in self.specs.PAGES['skin']['sections']], ['Home screen', 'Film and show pages', 'Playing'])

    def test_every_switch_is_one_the_app_reads(self):
        import settings_page
        known = {row['setting'] for page in (settings_page.INFO_PC, settings_page.OSD) for _, rows, _ in page for row in rows if isinstance(row, dict)}
        rows = [row for _, body in self.specs.PAGES['skin']['sections'] for row in body if row['kind'] == 'skin']
        self.assertEqual({row['setting'] for row in rows}, known)

    def test_hide_words(self):
        self.assertEqual([self.extra.hide_words(v) for v in ('3', '0', '')], ['3 seconds', 'Never', 'Never'])


if __name__ == '__main__':
    unittest.main()

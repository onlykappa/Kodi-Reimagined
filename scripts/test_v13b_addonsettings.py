"""Windows 1.2 add-on settings (board addons-04): separate cards built from templates that do not know their place in a group."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import struct
import sys
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
spec = importlib.util.spec_from_file_location('v13b_addonsettings_page', ROOT / 'migration/windows/ui/addonsettings.py')
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


def pixels(data):
    """Rows of RGBA from a PNG written by portrait.png (8 bit, no filters)."""
    w, h = struct.unpack('>II', data[16:24])
    at, body = 8, b''
    while at < len(data):
        size, tag = struct.unpack('>I4s', data[at:at + 8])
        if tag == b'IDAT':
            body += data[at + 8:at + 8 + size]
        at += 12 + size
    raw = zlib.decompress(body)
    return w, h, lambda x, y: tuple(raw[y * (w * 4 + 1) + 1 + x * 4:][:4])


def over(top, under):
    a = top[3] / 255.0
    return tuple(int(round(t * a + u * (1 - a))) for t, u in zip(top[:3], under))


class AddonSettingsCards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ET.fromstring(ui.page().split('?>', 1)[1])
        cls.tex = {name: pixels(draw()) for name, draw in ui.TEXTURES.items()}

    def by_id(self, ident):
        return next(c for c in self.root.iter('control') if c.get('id') == str(ident))

    def test_kodis_ids_stay(self):
        ids = {c.get('id') for c in self.root.iter('control')}
        self.assertTrue({str(i) for i in (2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 20, 28, 29, 30)} <= ids)

    def test_typed_text_never_sits_in_a_box(self):
        """Sir, 2026-12-23: "all the grey boxes ensure those are gone forever for all addon pages"."""
        edit, button = self.by_id(12), self.by_id(7)
        for tag in ('texturefocus', 'texturenofocus'):
            self.assertEqual(edit.findtext(tag), button.findtext(tag))            # the same row as every row that opens something
        self.assertIsNone(edit.find('hinttext'))
        self.assertEqual([n for n in ui.TEXTURES if 'field' in n], [])
        self.assertNotIn('field', ui.page())
        width, high, at = self.tex['as_open.png']
        middle = [at(x, ui.R + ui.ROW_H // 2)[:3] for x in range(ui.LEAD + ui.R, ui.EDGE_L + 4)]
        self.assertEqual(set(middle), {ui.RGB_S})                                  # plain card where the words stand

    def test_the_ring_is_only_drawn_with_real_focus(self):
        section = self.by_id(10)
        self.assertIn('as_cat_f.png', section.findtext('texturefocus'))
        for tag in ('texturenofocus', 'alttexturefocus', 'alttexturenofocus'):          # Kodi draws alttexturefocus on the open section all the time
            self.assertTrue(section.findtext(tag).endswith('as_cat.png'), tag)

    def test_rows_sit_one_row_apart_and_the_mouse_gets_the_drawn_row(self):
        for listed, ident, high in ((5, 7, ui.ROW_H), (5, 8, ui.ROW_H), (5, 9, ui.ROW_H), (5, 12, ui.ROW_H), (5, 13, ui.ROW_H), (5, 15, ui.ROW_H), (3, 10, ui.CAT_H)):
            control, gap = self.by_id(ident), int(self.by_id(listed).findtext('itemgap'))
            self.assertEqual(int(control.findtext('height')) + gap, high)
            hit = control.find('hitrect')
            self.assertEqual((int(hit.get('y')), int(hit.get('h'))), (ui.R, high))
            for tag in ('texturefocus', 'texturenofocus'):
                texture = control.find(tag)
                width, tall, _ = self.tex[texture.text.rsplit('/', 1)[1]]
                self.assertEqual(tall, int(control.findtext('height')))                 # top and bottom borders are 0: any other height would stretch it
                left, _t, right, _b = map(int, texture.get('border').split(','))
                self.assertLess(left + right, width)

    def test_every_height_matches_its_picture(self):
        for control in self.root.iter('control'):
            texture = control.find('texture')
            name = (texture.text or '').rsplit('/', 1)[-1] if texture is not None else ''
            if name in self.tex:
                self.assertEqual(int(control.findtext('height')), self.tex[name][1], name)

    def test_the_line_shows_between_rows_and_not_above_the_first(self):
        for name, high in (('as_row.png', ui.ROW_H), ('as_cat.png', ui.CAT_H)):
            width, _, at = self.tex[name]
            x = width // 2 + 10
            below, strip = at(x, ui.R + high + 1), at(x, ui.R + 1)
            line = over(strip, below[:3])
            self.assertTrue(all(abs(a - b) <= 1 for a, b in zip(line, (0x3D, 0x3D, 0x40))), line)
            first = over(strip, (0, 0, 0))
            self.assertTrue(all(abs(a - b) <= 5 for a, b in zip(first, ui.RGB_S)), first)

    def test_corners(self):
        width, _, at = self.tex['as_row.png']
        self.assertEqual(at(ui.LEAD, ui.R)[3], 0)                                       # rounded top
        self.assertEqual(at(ui.LEAD, ui.R + ui.ROW_H), ui.RGB_S + (255,))               # fills the next row's corner
        for name in ('as_gap.png', 'as_cap.png'):
            width, tall, at = self.tex[name]
            self.assertEqual(at(ui.LEAD, ui.R - 1), (0, 0, 0, 255), name)               # cuts the last row's corner
            self.assertEqual(at(width // 2, ui.R - 1)[3], 0, name)                      # but never its middle (the ring stays whole)
            self.assertTrue(all(at(x, y) == (0, 0, 0, 255) for x in range(ui.LEAD, width) for y in range(ui.R, 2 * ui.R)), name)

    def test_the_end_piece_follows_the_list(self):
        frame, inner = self.by_id(ui.LIST_FRAME), self.by_id(5)
        kids = frame.findall('control')
        self.assertIs(kids[0], inner)
        self.assertIn('as_cap.png', kids[1].findtext('texture'))
        self.assertEqual(kids[1].findtext('visible'), '!Container(5).HasNext')
        self.assertEqual(frame.find('height').attrib, {'min': '100%', 'max': '100%'})
        self.assertEqual(inner.find('height').attrib, {'min': '1', 'max': '100%'})
        self.assertEqual((frame.findtext('height'), inner.findtext('height')), ('auto', 'auto'))
        self.assertEqual(int(kids[1].findtext('height')) + int(frame.findtext('itemgap')), 0)     # adds nothing: the list always fits its frame
        self.assertEqual((frame.findtext('onup'), inner.findtext('onup')), (str(ui.BACK), str(ui.BACK)))

    def test_no_double_not(self):
        self.assertIsNone(re.search(r'!!', ui.page()))


if __name__ == '__main__':
    unittest.main()

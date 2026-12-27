"""ISSUE-514: the live map of the F1 cars: a PNG drawn on the phone from OpenF1's positions (real Lusail data, trimmed)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import sports_f1_map as fm

load = lambda name: json.loads((ROOT / 'scripts/fixtures' / name).read_text(encoding='utf-8'))
POINTS = fm.thin([(r['x'], r['y']) for r in load('openf1_outline_rows.json')])


def get(url):
    return load('openf1_drivers.json' if 'drivers?' in url else 'openf1_laps.json' if 'laps?' in url else 'openf1_outline_rows.json' if 'driver_number' in url else 'openf1_cars.json')


class Map(unittest.TestCase):
    def test_the_track_fills_the_picture_with_a_margin_and_north_is_up(self):
        fitting = fm.fit(POINTS); px = [fm.to_px(p, fitting) for p in POINTS]
        self.assertGreaterEqual(min(x for x, y in px), fm.PAD - 1); self.assertLessEqual(max(x for x, y in px), fm.W - fm.PAD + 1)
        self.assertGreaterEqual(min(y for x, y in px), fm.PAD - 1); self.assertLessEqual(max(y for x, y in px), fm.H - fm.PAD + 1)
        top = max(POINTS, key=lambda p: p[1]); self.assertEqual(min(px, key=lambda p: p[1]), fm.to_px(top, fitting))

    def test_the_track_is_a_valid_png_and_a_car_has_its_place_in_skin_units(self):
        fitting = fm.fit(POINTS); bg = fm.track(POINTS, fitting); cars = fm.cars(get, 11424, '2026-11-28T18:09:00')
        self.assertEqual(len(cars), 22); self.assertTrue(all(len(c[0]) == 3 and c[1] for c in cars))
        data = fm.png(bg); self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
        w, h = struct.unpack('>II', data[16:24]); self.assertEqual((w, h), (fm.W, fm.H)); self.assertEqual((fm.W, fm.H), (1320, 990))
        idat = data[data.index(b'IDAT') + 4:data.index(b'IEND') - 8]; self.assertEqual(len(zlib.decompress(idat)), h * (w * 4 + 1))
        for code, colour, xy in cars:
            x, y = fm.spot(xy, fitting); self.assertTrue(0 <= x <= fm.SHOW_W and 0 <= y <= fm.SHOW_H)
        x, y = [round(v * fm.SCALE) for v in fm.spot(max(POINTS, key=lambda p: p[1]), fitting)]; i = (y * fm.W + x) * 4; self.assertEqual(bg[i + 3], 255)   # the track is under its own points

    def test_the_outline_comes_from_the_fastest_clean_lap_and_is_kept_per_circuit(self):
        with tempfile.TemporaryDirectory() as tmp:
            pts = fm.outline(get, [11424], 150, tmp); self.assertTrue(40 < len(pts) <= fm.MAX_POINTS)
            self.assertTrue(os.path.exists(fm.outline_file(tmp, 150)))
            def boom(url): raise OSError('x')
            self.assertEqual(fm.outline(boom, [11424], 150, tmp), pts)          # kept: no request needed
            self.assertIsNone(fm.outline(boom, [11424], 999, tmp))              # nothing known, nothing answered: no map

    def test_no_answer_gives_no_cars_and_never_raises(self):
        def boom(url): raise OSError('x')
        self.assertEqual(fm.cars(boom, 1, 'x'), [])
        self.assertEqual(fm.cars(lambda url: [] , 1, 'x'), [])


if __name__ == '__main__':
    unittest.main()

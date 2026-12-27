import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('windows_saturation', ROOT / 'migration/windows/service.kodi.windows.bootstrap/saturation.py')
sat = importlib.util.module_from_spec(spec);spec.loader.exec_module(sat)
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import picture


def entry(data, r, g, b, size=32):
    i = 96 + ((r * size + g) * size + b) * 6
    return struct.unpack('<3H', data[i:i + 6])     # stored blue, green, red


class Saturation(unittest.TestCase):
    def test_file_has_kodis_madvr_header(self):
        data = sat.lut_bytes(10)
        self.assertEqual(data[:4], b'3DLT')
        fields = struct.unpack('<4sI32sQ3IIIIIIIIII', data[:96])
        self.assertEqual((fields[1], fields[4:7], fields[7], fields[8], fields[9]), (1, (5, 5, 5), 0, 16, 0))
        self.assertEqual((fields[12], fields[13], fields[14]), (96, 0, 196608))      # lut offset 96, method 0, size
        self.assertEqual(len(data), 96 + 32 ** 3 * 6)

    def test_level_zero_leaves_every_colour_alone(self):
        data = sat.lut_bytes(0)
        for r, g, b in ((10, 20, 5), (0, 0, 0), (31, 31, 31), (31, 0, 17)):
            self.assertEqual(entry(data, r, g, b), tuple(round(v / 31 * 65535) for v in (b, g, r)))

    def test_minus_fifty_is_grey_and_plus_fifty_is_stronger(self):
        grey = entry(sat.lut_bytes(-50), 31, 0, 0)
        self.assertEqual(len(set(grey)), 1)
        base = entry(sat.lut_bytes(0), 20, 10, 5)
        more = entry(sat.lut_bytes(25), 20, 10, 5)
        self.assertGreater(more[2] - more[0], base[2] - base[0])         # red minus blue grows

    def test_level_is_clamped(self):
        self.assertEqual((sat.clamp(500), sat.clamp(-500), sat.clamp('x'), sat.clamp(12.6)), (50, -50, 0, 13))

    def test_settings_go_in_the_order_kodi_accepts(self):
        self.assertEqual([k for k, v in sat.settings_for(20, 'p')], ['videoscreen.cmsenabled', 'videoscreen.cmsmode', 'videoscreen.cms3dlut'])
        self.assertEqual(sat.settings_for(0, 'p'), [('videoscreen.cmsenabled', False)])

    def test_apply_writes_the_file_once_and_stops_if_kodi_refuses(self):
        with tempfile.TemporaryDirectory() as profile:
            seen = []
            sent = sat.apply(-20, profile, lambda m, p: seen.append(p) or True)
            self.assertEqual(len(sent), 3)
            self.assertTrue(os.path.isfile(sent[2][1]))
            self.assertEqual(sat.apply(-20, profile, lambda m, p: None), [])
            self.assertEqual(sat.apply(0, profile, lambda m, p: True), [('videoscreen.cmsenabled', False)])

    def test_the_shared_picture_page_sends_this_on_windows_only(self):
        with mock.patch.object(picture.os, 'name', 'nt'):
            self.assertEqual(picture.builtin(15), 'RunScript(service.kodi.windows.bootstrap,saturation,15)')
        with mock.patch.object(picture.os, 'name', 'posix'):
            self.assertEqual(picture.builtin(15), 'SetVideoSaturation(15)')


if __name__ == '__main__':
    unittest.main()

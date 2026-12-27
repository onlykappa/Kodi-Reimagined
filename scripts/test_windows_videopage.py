"""The Windows Video settings sheet: its pure rules and its drawing."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import video_page as vp  # noqa: E402
import videosettings as ui  # noqa: E402


class VideoPage(unittest.TestCase):
    def test_modes_cycle_and_custom_goes_back_to_normal(self):
        self.assertEqual(vp.next_mode('normal'), 'zoom')
        self.assertEqual(vp.next_mode('original'), 'normal')
        self.assertEqual(vp.next_mode('custom'), 'normal')

    def test_level_is_read_from_the_saved_file_name(self):
        self.assertEqual(vp.level_from_setting('C:/x/saturation/saturation_-20.3dlut'), -20)
        self.assertEqual(vp.level_from_setting('C:/x/saturation_+15.3dlut'), 15)
        self.assertEqual(vp.level_from_setting(''), 0)

    def test_a_click_on_a_stepper_row_resets_it(self):
        self.assertEqual(vp.RESET[ui.ZOOM], ('zoom', 1.0))
        self.assertEqual(vp.RESET[ui.SHIFT], ('verticalshift', 0.0))
        self.assertEqual(vp.RESET[ui.PAR], ('pixelratio', 1.0))

    def test_stream_text(self):
        self.assertEqual(vp.stream_text({'codec': 'h264', 'width': 1920, 'height': 1080}), 'h264, 1920×1080')
        self.assertEqual(vp.stream_text(None), '')

    def test_window_is_valid_xml_and_every_control_id_is_unique(self):
        text = ui.window()
        dom = xml.dom.minidom.parseString(text)
        ids = [c.getAttribute('id') for c in dom.getElementsByTagName('control') if c.getAttribute('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in (ui.CLOSE, ui.SAT, ui.STREAM, ui.MODE, ui.ZOOM, ui.SHIFT, ui.PAR):
            self.assertIn(str(ident), ids)
        self.assertEqual(vp.ROWS, {ui.ZOOM: ('zoom', 'zoom'), ui.SHIFT: ('verticalshift', 'shift'), ui.PAR: ('pixelratio', 'par')})


if __name__ == '__main__':
    unittest.main()

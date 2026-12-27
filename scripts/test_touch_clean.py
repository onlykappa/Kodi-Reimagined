"""Portrait windows are written without the resting focus highlight (owner, 2026-11-30: the grey box that stays after a tap). No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import portrait  # noqa: E402


class TouchClean(unittest.TestCase):
    def test_a_row_highlight_with_no_normal_picture_goes(self):
        out = portrait.touch_clean('<control type="button"><texturefocus border="44" colordiffuse="1FFFFFFF">hl.png</texturefocus><texturenofocus /></control>')
        self.assertEqual(out, '<control type="button"><texturefocus /><texturenofocus /></control>')

    def test_a_button_shows_its_normal_picture_when_focused(self):
        out = portrait.touch_clean('<texturefocus colordiffuse="FF3A3A3C">p.png</texturefocus><texturenofocus border="48" colordiffuse="FF1C1C1E">p.png</texturenofocus>')
        self.assertNotIn('FF3A3A3C', out)
        self.assertEqual(out.count('colordiffuse="FF1C1C1E"'), 2)

    def test_a_list_loses_only_the_faint_slab_its_focused_layout_adds(self):
        base = '<control type="image"><texture colordiffuse="FF1C1C1E">w.png</texture></control>'
        track = '<control type="image"><texture colordiffuse="33FFFFFF">w.png</texture></control>'
        slab = '<control type="image"><texture colordiffuse="1AFFFFFF">w.png</texture></control>'
        out = portrait.touch_clean('<itemlayout h="1">%s%s</itemlayout><focusedlayout h="1">%s%s%s</focusedlayout>' % (base, track, base, track, slab))
        self.assertNotIn('1AFFFFFF', out)
        self.assertEqual(out.count('33FFFFFF'), 2)   # a bar both layouts draw stays

    def test_a_focus_picture_never_swallows_the_controls_after_it(self):
        xml = ('<control type="button"><texturenofocus>a.png</texturenofocus><texturefocus>b.png</texturefocus></control>'
               '<control type="button"><texturefocus /></control><control type="button"><texturenofocus>c.png</texturenofocus></control>')
        out = portrait.touch_clean(xml)
        ET.fromstring('<w>' + out + '</w>')
        self.assertEqual(out.count('<control type="button">'), 3)

    def test_phone_files_only_touches_portrait_windows(self):
        raw = b'<texturefocus>x</texturefocus><texturenofocus />'
        files = portrait.phone_files({portrait.FOLDER + '/A.xml': raw, '1080i/A.xml': raw})
        self.assertEqual(files['1080i/A.xml'], raw)
        self.assertNotEqual(files[portrait.FOLDER + '/A.xml'], raw)
        ET.fromstring('<w>' + files[portrait.FOLDER + '/A.xml'].decode() + '</w>')


if __name__ == '__main__':
    unittest.main()

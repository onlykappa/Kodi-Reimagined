"""The black cover over a show page left scrolled down is never up after a video: coming back from the player lifts it as the page loads."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'windows'))
from ui import show


class Cover(unittest.TestCase):
    def test_coming_back_from_the_player_lifts_it_as_the_page_loads(self):
        root = ET.fromstring('<window><controls><control type="group" id="9900"><left>0</left></control></controls></window>')
        show.add_cover(root, root.find('controls/control'))
        loads = [(n.get('condition'), n.text) for n in root.findall('onload')]
        cleared = loads.index((None, 'ClearProperty(KodiWinSettled,videos)'))
        lifted = loads.index(('Window.Previous(fullscreenvideo) | Window.Previous(videoosd)', 'SetProperty(KodiWinSettled,1,videos)'))
        self.assertGreater(lifted, cleared)          # set after it is cleared, or it would be cleared again


if __name__ == '__main__':
    unittest.main()

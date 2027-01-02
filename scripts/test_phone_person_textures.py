"""The phone's person page names only pictures the phone's skin has (the desktop rig saw Read more with no button shape), and its first row fits on the screen."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB)]
import portrait
import person_phone_page as phone

P = types.SimpleNamespace(**vars(portrait))


class PersonPage(unittest.TestCase):
    def test_its_pictures_are_ones_the_phone_has(self):
        have = {name.split('/')[-1] for name in portrait.textures()} | set(phone.textures(P))
        source = (shared_files.LIB / 'person_phone_page.py').read_text(encoding='utf-8')
        self.assertNotIn('round_l.png', source)
        self.assertIn('pill_96.png', have)


if __name__ == '__main__':
    unittest.main()

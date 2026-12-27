"""Fuse's start-up rule rebuilds Home's rows in the foreground, drawing "Skin Variables / Generating content... / Cancel" over every screen (owner photo IMG_1023, 2026-12-03).
The portrait build rewrites that rule to run quietly (background=true), once, and leaves an already quiet copy alone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0, str(LIB))
import portrait  # noqa: E402

RULE = '{"infolabels": {}, "actions": ["route=action=buildtemplate&background=false&lastbuildtime={skinstring_lastbuildtime}"]}'
KEY = 'shortcuts/skinvariables-build-templates.json'


class Quiet(unittest.TestCase):
    def skin(self, text=RULE):
        root = Path(tempfile.mkdtemp()) / 'skin.arctic.fuse.3'
        (root / '1080i').mkdir(parents=True)
        (root / 'shortcuts').mkdir()
        (root / 'addon.xml').write_text('<addon id="skin.arctic.fuse.3"><extension point="xbmc.gui.skin"><res aspect="16:9" default="true" folder="1080i" width="1920" height="1080" /></extension></addon>')
        (root / '1080i/Font.xml').write_text('<fonts><fontset id="Default" /></fonts>')
        (root / '1080i/Includes.xml').write_text('<includes />')
        if text is not None:
            (root / KEY).write_text(text)
        return root

    def test_the_foreground_rebuild_becomes_a_quiet_one(self):
        files = portrait.portrait_files(self.skin(), Path(tempfile.mkdtemp()))
        text = files[KEY].decode()
        self.assertIn('background=true', text)
        self.assertNotIn('background=false', text)
        self.assertIn('buildtemplate', text)

    def test_an_already_quiet_copy_is_not_rewritten_and_a_missing_one_is_skipped(self):
        profile = Path(tempfile.mkdtemp())
        self.assertNotIn(KEY, portrait.portrait_files(self.skin(RULE.replace('false', 'true')), profile))
        self.assertNotIn(KEY, portrait.portrait_files(self.skin(None), profile))

    def test_no_other_code_asks_for_a_foreground_rebuild(self):
        for name in ('startup.py', 'navigation.py', 'portrait.py'):
            for line in (LIB / name).read_text().splitlines():
                if 'buildtemplate' in line and not line.lstrip().startswith('#'):
                    self.assertNotIn('background=false', line)


if __name__ == '__main__':
    unittest.main()

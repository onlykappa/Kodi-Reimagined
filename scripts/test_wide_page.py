"""The shared question "wide page?": yes on a PC and on a tablet held sideways that has the pages for it, no everywhere else."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import tablet_pages
import wide_page


class Wide(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bare, self.full = Path(folder.name) / 'bare', Path(folder.name) / 'full'
        (self.bare / '1080i').mkdir(parents=True)
        (self.full / 'tablet').mkdir(parents=True)
        (self.full / 'tablet/Home.xml').write_text('<window/>')

    def ask(self, system, *args):
        with mock.patch.object(wide_page.os, 'name', system):
            return wide_page.wide(*args)

    def test_a_pc_always(self):
        self.assertTrue(self.ask('nt'))

    def test_a_tablet_only_sideways_and_only_with_its_pages(self):
        for screen, skin, tablet, answer in (((2360, 1640), self.full, (2204, 3172), True), ((1640, 2360), self.full, (2204, 3172), False),
                                             ((2360, 1640), self.bare, (2204, 3172), False), ((2532, 1170), self.full, False, False)):
            with self.subTest(screen=screen, tablet=tablet):
                wide_page._has.clear()
                self.assertIs(self.ask('posix', screen, str(skin), tablet), answer)

    def test_not_known_is_the_phones_way(self):
        self.assertFalse(self.ask('posix'))

    def test_one_name_for_the_folder(self):
        self.assertEqual(wide_page.FOLDER, tablet_pages.FOLDER)


if __name__ == '__main__':
    unittest.main()

"""The loading card's lines (bootstrap resources/lib/loading.py): a download's unit stays with its count."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import loading  # noqa: E402


class Lines(unittest.TestCase):
    def test_the_unit_stays_with_the_count(self):
        # the updater's text ('%.0f of %.0f MB'): the card showed a stray "MB" line
        self.assertEqual(loading.lines('40 of 95 MB'), ('', '40 of 95 MB'))
        self.assertEqual(loading.lines('Film name (1 of 3 GB)'), ('Film name', '1 of 3 GB'))
        self.assertEqual(loading.lines('300 of 900 kB \u00b7 Film name'), ('Film name', '300 of 900 kB'))

    def test_every_other_caller_reads_as_before(self):
        for text, want in (('Finding Show \u00b7 S01E02 (3 of 9)', ('Finding Show \u00b7 S01E02', '3 of 9')),      # download.py
                           ('22 of 40 \u00b7 Movie name', ('Movie name', '22 of 40')),                              # favourites_import_page.py
                           ('22 of 40 \u00b7 MB', ('MB', '22 of 40')),                                              # a title that looks like a unit
                           ('Episode 4 \u00b7 2 of 7', ('Episode 4', '2 of 7')),                                    # season_sources.py
                           ('Movie name', ('Movie name', '')), ('', ('', '')), (None, ('', ''))):                   # favourites_manager.py
            self.assertEqual(loading.lines(text), want)


class PlainRing(unittest.TestCase):
    """An episode press shows only the loading circle (Sir, 2026-12-26); Back still cancels."""

    def test_the_circle_has_no_words_and_back_cancels(self):
        made = []

        class Base:
            def __init__(self, *args):
                made.append(args[0])

            def show(self):
                pass

            def close(self):
                made.append('closed')

        class Act:
            def getId(self):
                return 92

        class Gui:
            WindowXMLDialog = Base

        ring = loading.Ring(Gui, 'somewhere')
        ring.create('Preparing', 'Getting this ready')
        self.assertEqual((made, ring.iscanceled()), (['IOSRing.xml'], False))
        ring.update(50, 'anything')
        ring.win.onAction(Act())
        self.assertTrue(ring.iscanceled())
        ring.close()
        self.assertEqual(made[-1], 'closed')


if __name__ == '__main__':
    unittest.main()

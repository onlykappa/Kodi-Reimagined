"""The loading card's lines (bootstrap resources/lib/loading.py): a download's unit stays with its count."""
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


if __name__ == '__main__':
    unittest.main()

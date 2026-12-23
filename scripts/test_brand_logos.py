"""The five service logos (AllDebrid, TorBox, Real-Debrid, Premiumize, Simkl) must ship: *.png is git-ignored, and beta 4 went out without them (blank tiles) because the files were never added.
brand_icons.files() reads migration/bundled-bootstrap/resources/logos at build time; this fails when a logo is missing or not tracked by git."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import brand_icons
import portrait

KEYS = ('alldebrid', 'torbox', 'realdebrid', 'premiumize', 'simkl')


class Logos(unittest.TestCase):
    def test_every_logo_is_in_the_media_the_build_writes(self):
        media = brand_icons.files(portrait.png)
        for key in KEYS:
            self.assertIn('extras/portrait/brand_%s.png' % key, media, key)
            self.assertGreater(len(media['extras/portrait/brand_%s.png' % key]), 2000, key)

    def test_every_logo_is_tracked_by_git(self):
        if not (ROOT / '.git').exists():
            self.skipTest('not a git checkout')
        listed = subprocess.run(['git', 'ls-files', 'migration/bundled-bootstrap/resources/logos'], cwd=str(ROOT), capture_output=True, text=True).stdout.split()
        for key in KEYS:
            self.assertIn('migration/bundled-bootstrap/resources/logos/brand_%s.png' % key, listed, key + ' is ignored or not added')


if __name__ == '__main__':
    unittest.main()

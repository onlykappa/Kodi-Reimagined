"""The list of our changes to other people's add-ons, and the try-on of a new version."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import addon_fixes

ROOT = Path(__file__).resolve().parents[1]


def shout(root):
    path = root / 'plugin.one/main.py'
    text = path.read_text()
    if text.count('quiet') != 1:
        raise ValueError('main.py changed')
    path.write_text(text.replace('quiet', 'LOUD'))


class TryOn(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def zip(self, name, files):
        path = self.folder / name
        with zipfile.ZipFile(path, 'w') as z:
            for inside, text in files.items():
                z.writestr(inside, text)
        return path

    def test_a_fix_fits_or_says_why_not(self):
        fixes = ((shout, ('plugin.one',), ''),)
        self.assertEqual(addon_fixes.try_on([self.zip('a.zip', {'plugin.one/main.py': 'quiet'})], fixes), [('shout', 'fits')])
        self.assertEqual(addon_fixes.try_on([self.zip('b.zip', {'plugin.one/main.py': 'new'})], fixes), [('shout', 'DOES NOT FIT: main.py changed')])
        self.assertEqual(addon_fixes.try_on([self.zip('c.zip', {'plugin.two/main.py': 'quiet'})], fixes), [])

    def test_a_fix_for_two_add_ons_asks_for_the_other_one(self):
        answer = addon_fixes.try_on([self.zip('a.zip', {'plugin.one/main.py': 'quiet'})], ((shout, ('plugin.one', 'module.two'), ''),))
        self.assertEqual(answer, [('shout', 'needs module.two')])

    def test_an_archive_that_would_write_elsewhere_is_refused(self):
        for files in ({'plugin.one/../../x.py': ''}, {'plugin.one/a.py': '', 'other/b.py': ''}):
            with self.assertRaises(ValueError):
                addon_fixes.try_on([self.zip('bad.zip', files)], ())

    def test_every_change_the_build_makes_is_in_the_list(self):
        """A fix added to the build and forgotten here would not be tried on a new version."""
        source = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        calls = set(re.findall(r'^    (\w+)\(addons\)$', source[source.index('def build(output)'):], re.M)) | {'patch_burst'}
        listed = [fix.__name__ for fix, _, _ in addon_fixes.FIXES]
        self.assertEqual(calls - set(listed) - {'open_resources'}, set())      # open_resources only removes one empty file, there or not
        self.assertEqual(len(listed), len(set(listed)))


if __name__ == '__main__':
    unittest.main()

"""The iPhone's final: the private workflow asks for everything 1.5 promises, and the finished package is looked at before it is published. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

import ios_final_check as check

TEXT = (check.ROOT / '.github/workflows/import-review.yml').read_text(encoding='utf-8')
PINS = {'airplay': 'a1', 'glassbar': 'g1', 'ios-portrait': 'p1'}


class Package(unittest.TestCase):
    def faults(self, leave=(), number=1404, **change):
        built = dict({'build': 1404, 'frameworks': {name: {'tag': tag} for name, tag in PINS.items()}}, **change)
        files = {check.DRIVE: json.dumps({'client_id': '1-a.apps.googleusercontent.com', 'client_secret': 'made-up'}), check.BUILD: json.dumps(built),
                 check.ADDONS + 'skin.arctic.fuse.3/tablet/Home.xml': '<window/>', check.ADDONS + 'service.kodi.ios.bootstrap/resources/lib/setting_names.json': '{}'}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.ipa'
            with zipfile.ZipFile(path, 'w') as package:
                for name, data in files.items():
                    if not any(part in name for part in leave):
                        package.writestr(name, data)
            return check.faults(path, number, PINS)

    def test_a_whole_package_has_no_fault(self):
        self.assertEqual(self.faults(), [])

    def test_each_missing_piece_is_named(self):
        for piece, word in (('google_direct.json', 'Google Drive'), ('/tablet/', 'sideways'), ('setting_names.json', 'list of skin settings'), ('build.json', 'number')):
            with self.subTest(piece):
                self.assertIn(word, ' '.join(self.faults([piece])))

    def test_another_number_or_an_older_part_is_named(self):
        self.assertIn('not 1405', ' '.join(self.faults(number=1405)))
        self.assertIn('airplay is a0', ' '.join(self.faults(frameworks=dict({name: {'tag': tag} for name, tag in PINS.items()}, airplay={'tag': 'a0'}))))


class Workflow(unittest.TestCase):
    def test_the_sideways_pages_are_asked_for(self):
        self.assertRegex(TEXT, r"(?m)^env:\n  KODI_IPAD_SIDEWAYS: '1'")

    def test_a_package_has_the_number_it_was_started_with(self):
        self.assertRegex(TEXT, r'(?s)workflow_dispatch:\n    inputs:\n      number:.*?required: true')
        step = TEXT[TEXT.index("- name: The build's number"):TEXT.index('- name: Python 3.11 for the bundle bytecode')]
        self.assertIn('NUMBER: ${{ inputs.number }}', step)
        self.assertEqual(step.count('inputs.number'), 1)      # never pasted into the script itself
        self.assertIn('-gt 1403', step)

    def test_without_the_google_values_it_stops_before_anything_else(self):
        first = TEXT.index('- name: The Google Drive values are there')
        self.assertLess(first, TEXT.index('uses: actions/checkout'))
        self.assertIn('exit 1', TEXT[first:TEXT.index('uses: actions/checkout')])

    def test_the_finished_package_is_looked_at_before_it_is_published(self):
        self.assertLess(TEXT.index('scripts/build_customized_ipa.py --app'), TEXT.index('scripts/ios_final_check.py'))
        self.assertLess(TEXT.index('scripts/ios_final_check.py'), TEXT.index('- name: Publish raw IPA'))

    def test_every_test_in_the_list_is_there(self):
        named = re.findall(r'python3 -B (scripts/test_\w+\.py)', TEXT)
        self.assertEqual([name for name in named if not (check.ROOT / name).is_file()], [])
        self.assertEqual(len(named), len(set(named)))

    def test_airplay_r85_is_the_pinned_one(self):
        self.assertEqual(check.pins()['airplay'], 'kodi-airplay-r85')


if __name__ == '__main__':
    unittest.main()

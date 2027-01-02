"""The join of main into 1.3: on Windows the rows under a title are on until switched off (Settings > Customisation). The phone has its own switches: Starring, Crew and
Videos & Trailers are on until switched off, More Like This is off until switched on (owner, 2026-12-28)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import portrait as p
import title


def conditions(text):
    return dict(re.findall(r'<variable name="Portrait_Info_(?!Query)(\w+)"><value condition="([^"]*)">', text))


class Rows(unittest.TestCase):
    def test_windows_rows_are_on_unless_switched_off(self):
        found = conditions(title.variables_include())
        for key, _, _, setting, _, _ in p.INFO_ROWS:
            self.assertIn('!Skin.HasSetting(%s)' % setting, found[key], key)
            self.assertNotIn('KodiIOS.Info', found[key], key)

    def test_the_pc_settings_switch_what_the_pc_page_reads(self):
        import settings_page
        import switch_pages
        pc = {row['setting'] for row in switch_pages.flat('info')}
        self.assertEqual(pc, {row[3] for row in p.INFO_ROWS})
        self.assertEqual({row['setting'] for row in switch_pages.flat('info')}, {row['setting'] for _, rows, _ in settings_page.INFO_PC for row in rows})

    def test_the_phone_follows_its_own_switches(self):
        found = conditions(p.info_variables())
        for key, setting in p.INFO_OPT_IN.items():
            self.assertTrue(found[key].startswith('Skin.HasSetting(%s)' % setting), key)
        for key, setting in p.INFO_OPT_OUT.items():
            self.assertTrue(found[key].startswith('!Skin.HasSetting(%s)' % setting), key)

    def test_the_quality_tags_start_at_the_page_margin(self):
        import xml.etree.ElementTree as ET
        lefts = [int(g.findtext('left')) for g in ET.fromstring(title.chips()).findall('control')]
        self.assertEqual(lefts, [title.LEFT, title.LEFT + 122])   # "4K" sat off the left edge of the film page (2026-12-28)


if __name__ == '__main__':
    unittest.main()

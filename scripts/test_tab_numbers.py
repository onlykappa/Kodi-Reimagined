import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import ios_tabs  # noqa: E402
import notifications_skin as notices  # noqa: E402
import portrait  # noqa: E402


class TabNumbers(unittest.TestCase):
    def test_no_button_number_is_used_twice_across_the_bars_and_the_three_hubs(self):
        seen = []
        for tab, offset in portrait.HUB_OFFSET.items():
            xml = portrait.shift('<controls>%s</controls>' % portrait.tabbar(tab), offset)
            seen += [int(c.get('id')) for c in ET.fromstring(xml).iter('control') if c.get('type') == 'button']
        self.assertEqual(len(seen), len(set(seen)))
        self.assertIn(9410, seen)                     # the seven-tab bar is there

    def test_live_switched_off_leaves_the_bar_though_it_has_channels(self):
        # board mobile-07, seen on the desktop rig: Live stayed on the bar and pushed Search off its end
        rules = [rule.text for rule in ET.fromstring('<controls>%s</controls>' % portrait.tabbar('home')).iter('visible') if 'Portrait.HasLive' in rule.text]
        self.assertTrue(rules)
        for rule in rules:
            self.assertIn('!Skin.HasSetting(Portrait.TabOff.live)', rule)

    def test_the_bar_never_meets_the_download_bars_or_copy_cards(self):
        bar = {portrait.tab_id(n, i) + off for n in range(3, len(ios_tabs.PHONE_ALL) + 1) for i in range(n) for off in portrait.HUB_OFFSET.values()}
        theirs = set(range(notices.BARS, notices.BARS + 11)) | set(range(notices.COPY_IDS, notices.COPY_IDS + 5))
        self.assertEqual({n for n in bar if notices.BARS <= n < notices.BARS + 11}, set())
        self.assertTrue(all(portrait.tab_id(7, i) not in theirs for i in range(7)))


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Continue Watching on a phone (board mobile-08): the picture plays, the name opens the show or film page, and the arrow by the name is always there."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import portrait      # noqa: E402

CONTINUE = {'label': 'Continue Watching', 'path': portrait.CONTINUE + 'all', 'target': 'videos', 'style': 'continue'}
OTHER = {'label': 'Popular', 'path': 'plugin://plugin.video.themoviedb.helper/?info=popular&tmdb_type=movie', 'target': 'videos'}


def xml(widget):
    return ET.fromstring('<r>%s</r>' % portrait.row(0, widget, False))


class Names(unittest.TestCase):
    def test_two_buttons_over_the_names_open_the_page_and_never_play(self):
        root = xml(CONTINUE)
        buttons = [b for b in root.iter('control') if b.get('type') == 'button' and b.get('id') in ('5801', '5901')]
        self.assertEqual(len(buttons), 2)
        for slot, button in enumerate(buttons):
            clicks = [(c.get('condition'), c.text) for c in button.findall('onclick')]
            self.assertFalse(any('PlayMedia' in a for _, a in clicks))
            path = 'Container(5001).ListItemPosition(%d).Property(KodiIOS.ShowPath)' % slot
            self.assertEqual(clicks, [('!String.IsEmpty(%s)' % path, 'ActivateWindow(Videos,$ESCINFO[%s],return)' % path),
                                      ('String.IsEmpty(%s)' % path, 'SetFocus(5001,%d)' % slot), ('String.IsEmpty(%s)' % path, 'Action(Info)')])
            left, width = int(button.findtext('left')), int(button.findtext('width'))
            self.assertLessEqual(left + width, portrait.WIDTH)
            top = int(button.findtext('top')) - (2 - slot)      # from the list's own top: each group before it is one unit high
            self.assertEqual(top, 14 + portrait.CARD[1])                    # it starts under the picture

    def test_the_buttons_come_before_the_list_so_they_get_the_tap(self):
        # Sir, build 1384: the name played the video. Kodi's page list (CGUIControlGroupList::SendMouseEvent) gives a tap to the first of its parts that takes it.
        ids = [c.get('id') for c in xml(CONTINUE).iter('control') if c.get('id') in ('5001', '5801', '5901')]
        self.assertEqual(ids, ['5801', '5901', '5001'])

    def test_the_arrow_is_on_continue_cards_only(self):
        self.assertIn('chevron-right.png', ET.tostring(xml(CONTINUE).find(".//control[@id='5001']/itemlayout"), encoding='unicode'))
        other = xml(OTHER)
        self.assertNotIn('chevron-right.png', ET.tostring(other, encoding='unicode'))
        self.assertIsNone(other.find(".//control[@id='5801']"))


if __name__ == '__main__':
    unittest.main()

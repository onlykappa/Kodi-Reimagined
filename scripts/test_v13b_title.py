#!/usr/bin/env python3
"""The page about a title for an outside add-on's item (migration/windows/ui/title.py): our page, its own working buttons, and our own titles untouched."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(shared_files.LIB)]
import title


class Outside(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(title.info_xml().split('\n', 1)[1])
        self.parents = {c: parent for parent in self.root.iter() for c in parent}

    def control(self, ident):
        found = [c for c in self.root.iter('control') if c.get('id') == str(ident)]
        self.assertEqual(len(found), 1, ident)
        return found[0]

    def conditions(self, node):
        out = []
        while node is not None:
            out += [v.text or '' for v in node.findall('visible')]
            node = self.parents.get(node)
        return ' + '.join(out)

    def test_its_buttons_show_only_for_it_and_ours_only_for_ours(self):
        for ident in title.OUT_BUTTONS + (title.CAST_OUT,):
            self.assertIn(title.OUT, self.conditions(self.control(ident)))
            self.assertNotIn('!' + title.OUT, self.conditions(self.control(ident)))
        for ident in (8, 8101, 8102, 8103, 9010):
            self.assertIn('!' + title.OUT, self.conditions(self.control(ident)), ident)

    def test_play_episodes_and_open_use_the_add_ons_own_item(self):
        text = lambda ident: ' '.join(c.text for c in self.control(ident).findall('onclick'))
        self.assertIn('PlayMedia($ESCINFO[ListItem.FileNameAndPath])', text(title.PLAY_OUT))
        for ident in (title.EPISODES_OUT, title.OPEN_OUT):
            self.assertIn('Container.Update($ESCINFO[ListItem.FolderPath])', text(ident))      # keeps the list we came from, so Back finds the same row
        for ident in (title.PLAY_OUT, title.EPISODES_OUT, title.OPEN_OUT):
            self.assertTrue(text(ident).endswith(title.CLOSE_PAGE))
            for ours in ('kodi.ios.watch', 'elementum', 'themoviedb'):
                self.assertNotIn(ours, text(ident).lower())

    def test_our_play_button_starts_the_film_once(self):
        """Kodi 21.3 (CGUIDialogVideoInfo::OnMessage, CONTROL_BTN_PLAY): a press on control 8 closes this page and plays. An order of ours as well started a kept link twice (laptop, 2026-12-31)."""
        self.assertEqual([c.text for c in self.control(8).findall('onclick')], ['noop'])
        self.assertNotIn(title.PLAY_OUT, range(5, 16))      # the numbers Kodi has a use for: this one gives its order itself

    def test_one_main_button_for_each_kind(self):
        self.assertEqual(title.SHOWN[title.PLAY_OUT], '!ListItem.IsFolder')
        self.assertEqual(title.SHOWN[title.EPISODES_OUT], 'ListItem.IsFolder + ' + title.SEASONED)
        self.assertEqual(title.SHOWN[title.OPEN_OUT], 'ListItem.IsFolder + !' + title.SEASONED)

    def test_our_own_titles_page_is_the_one_it_was(self):
        """Taking out what shows only for an outside item and the "not outside" gates leaves the page built without any of it."""
        def drop(node):
            for child in list(node):
                shown = [v.text or '' for v in child.findall('visible')]
                if any(re.search(r'(?<![!\[])' + re.escape(title.OUT), text) for text in shown):
                    node.remove(child)
                else:
                    drop(child)
        page = self.root
        drop(page)
        ids = lambda root: sorted(int(c.get('id')) for c in root.iter('control') if c.get('id'))
        before = ET.fromstring(title.info_xml(outside=False).split('\n', 1)[1])
        self.assertEqual(ids(page), ids(before))
        clicks = lambda root: [(c.get('id'), [o.text for o in c.findall('onclick')]) for c in root.iter('control') if c.find('onclick') is not None]
        self.assertEqual(clicks(page), clicks(before))
        self.assertNotIn(title.EXPRESSION, title.info_xml(outside=False))

    def test_every_add_on_the_app_ships_and_every_library_title_is_ours(self):
        words = title.outside_expression()
        self.assertTrue(words.startswith('String.IsEmpty(ListItem.DBID) + '))
        for name in title.OWN:
            self.assertIn('plugin://%s/' % name, words)
        ET.fromstring(title.variables_include().split('\n', 1)[1])

    def test_nothing_missing_leaves_an_empty_box(self):
        art = ET.fromstring('<g>%s</g>' % title.outside_art())
        pictures = [c for c in art.iter('control') if 'ListItem.Art' in ''.join(c.itertext())]
        self.assertEqual(len(pictures), 3)
        for picture in pictures:
            source = picture.findtext('texture')[len('$INFO['):-1]
            self.assertIn('!String.IsEmpty(%s)' % source, ''.join(v.text for v in picture.findall('visible')))

    def test_tmdb_fills_only_what_the_add_on_left_out(self):
        """Sir, 2026-12-23: "we need meta data from tmdb at all times"."""
        for own, name in (('ListItem.Art(poster)', 'Poster'), ('ListItem.Art(fanart)', 'Fanart'), ('ListItem.Plot', 'Plot')):
            nodes = [c for c in self.root.iter('control') if '$INFO[%s]' % title.T(name) in (c.findtext('texture'), c.findtext('label'))]
            self.assertEqual(len(nodes), 1, name)
            for part in (title.OUT, 'String.IsEmpty(%s)' % own, '!String.IsEmpty(%s)' % title.T(name)):
                self.assertIn(part, nodes[0].findtext('visible'))
        words = ET.fromstring(title.variables_include().split('\n', 1)[1])
        for name, info in (('Year', 'ListItem.Year'), ('Rating', 'ListItem.Rating'), ('Genre', 'ListItem.Genre'), ('Length', 'ListItem.Duration(mins)')):
            values = [v.text or '' for v in next(v for v in words.iter('variable') if v.get('name') == 'Windows_Outside_' + name)]
            self.assertLess(max(n for n, v in enumerate(values) if info in v), min(n for n, v in enumerate(values) if 'AB.T.' + name in v))     # the add-on's own first


if __name__ == '__main__':
    unittest.main()

"""The small page finds of the HOME PC, 31 December 2026: what is chosen is seen, rings fit their cards, and a remote's Back is answered. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
for folder in (shared_files.BOOT, shared_files.LIB, ROOT / 'migration/windows/ui'):
    sys.path.insert(0, str(folder))
import grid  # noqa: E402
import home  # noqa: E402
import library_files as lf  # noqa: E402
import library_manager as lm  # noqa: E402
import library_page as lp  # noqa: E402
import librarymanager  # noqa: E402
import linkhistorypage  # noqa: E402
import link_history_view as view  # noqa: E402
import noticepage  # noqa: E402
import reportpage  # noqa: E402
import status  # noqa: E402


def tree(text):
    return ET.fromstring(re.sub(r'^<\?xml[^>]*\?>', '', text).strip())


def rings(root, ident):
    return [c for c in root.iter('control') if c.get('type') == 'image' and any('Control.HasFocus(%s)' % ident in (v.text or '') for v in c.findall('visible'))]


class Chosen(unittest.TestCase):
    def test_check_now_has_the_white_ring_round_it(self):
        found = rings(tree(status.xml()), lp.CHECK)
        self.assertEqual(len(found), 1)
        self.assertIn('focusout_', found[0].findtext('texture'))
        self.assertEqual([int(found[0].findtext(k)) for k in ('left', 'top', 'width', 'height')], [status.W - status.M - 246, 28, 252, 84])

    def test_the_chosen_film_of_the_grid_has_a_ring_and_the_others_none(self):
        cell = '<control type="group"><left>0</left><top>0</top>%s<control type="image"><left>0</left><top>0</top><width>308</width><height>461</height></control></control>'
        page = ('<window><controls><control type="group"><control type="panel" id="53"><left>0</left><top>320</top><width>1000</width>'
                '<itemlayout width="332" height="485">%s</itemlayout><focusedlayout width="332" height="485">%s</focusedlayout></control></control></controls></window>'
                % (cell % '', cell % '<animation effect="zoom" start="100" end="104" time="160">Focus</animation>'))
        panel = next(c for c in tree(grid.place(page)).iter('control') if c.get('id') == '53')
        self.assertEqual(rings(panel.find('itemlayout'), 53), [])
        found = rings(panel.find('focusedlayout'), 53)
        self.assertEqual(len(found), 1)
        self.assertEqual([int(found[0].findtext(k)) for k in ('left', 'top', 'width', 'height')], [0, 0, *grid.POSTER])      # inside: the grid cuts what stands out of it
        grows = next(c for c in panel.find('focusedlayout').iter('control') if c.find('animation') is not None)
        self.assertIn(found[0], list(grows))      # it grows with the poster


class Fits(unittest.TestCase):
    def test_the_ring_in_the_file_is_as_wide_as_the_card(self):
        page = next(c for c in tree(reportpage.xml()).iter('control') if c.get('id') == str(reportpage.LIST))
        self.assertEqual(rings(page.find('itemlayout'), reportpage.LIST), [])
        found = rings(page.find('focusedlayout'), reportpage.LIST)
        self.assertEqual([(int(c.findtext('left')), int(c.findtext('width'))) for c in found], [(reportpage.X, reportpage.W)])

    def test_a_messages_ring_is_round_where_its_card_is(self):
        back = '<control type="image"><left>54</left><top>0</top><width>1236</width><height>%d</height><texture>x/%s</texture>%s</control>'
        part = ('<control type="group"><height>%d</height><visible>!String.IsEmpty(Window().Property(msg.1.title))</visible>%s'
                '<control type="button" id="%d"><left>54</left><top>0</top><width>1236</width><height>%d</height></control></control>')
        groups = ''.join(part % (h, back % (h, name, when), ident, h) for h, name, when, ident in (
            (76, 'row_first.png', '<visible>AT_THE_TOP</visible>', 9501), (118, 'white.png', '', 9701), (43, 'row_last.png', '<visible>AT_THE_END</visible>', 9801)))
        root = tree('<window><controls><control type="grouplist" id="9300">%s</control></controls></window>' % groups)
        noticepage.keys(root, root.find('controls/control'))
        head, text, end = root.findall('controls/control/control')
        for part, name, when in ((head, 'notice_ring_first.png', 'AT_THE_TOP'), (end, 'notice_ring_last.png', 'AT_THE_END')):
            found = rings(part, 9501)
            self.assertEqual(len(found), 4)
            for ring in found:
                wanted = when if name in ring.findtext('texture') else '![%s]' % when
                self.assertEqual([v.text for v in ring.findall('visible')][1:], [wanted])
            self.assertEqual(sum(name in c.findtext('texture') for c in found), 1)
        self.assertEqual([len(c.findall('visible')) for c in rings(text, 9501)], [1, 1])      # between them the sides only, always

    def test_the_round_pieces_are_drawn_and_written(self):
        self.assertEqual({n for n in re.findall(r'notice_ring_\w+\.png', ' '.join(noticepage.PICTURES))}, {'notice_ring_first.png', 'notice_ring_last.png'})
        for draw in noticepage.PICTURES.values():
            self.assertTrue(draw().startswith(b'\x89PNG'))


class Words(unittest.TestCase):
    def test_view_all_only_when_there_are_more_than_stand_here(self):
        row = {'title': 'movie:tmdb:1', 'link': 'x', 'name': 'A.mkv', 'state': 'working', 'providers': []}
        one, _ = view.home({'g': 1, 'r': 0, 'y': 0}, 31, 0, [row], {}, {})
        self.assertEqual((one['lh.head'], one['lh.sub'], one['lh.view']), ('31 links', '1 can be opened', ''))
        six, _ = view.home({'g': 6, 'r': 0, 'y': 0}, 31, 0, [row] * 5, {}, {})
        self.assertEqual(six['lh.view'], 'View all 6 links')

    def test_right_from_check_links_has_somewhere_to_go_without_that_button(self):
        main = next(c for c in tree(linkhistorypage.home_xml()).iter('control') if c.get('id') == str(linkhistorypage.MAIN))
        self.assertEqual([(m.get('condition') is not None, m.text) for m in main.findall('onright')], [(True, str(linkhistorypage.FIVE)), (False, str(linkhistorypage.VIEW))])

    def card(self, rows=(), no_drive=True):
        return lm.fill({'shows': [], 'movies': list(rows), 'storage': lf.storage([], list(rows)), 'no_drive': no_drive}, 'tv', slots=5)[0]

    def test_without_google_drive_the_card_says_so(self):
        got = self.card()
        self.assertEqual((got['store.line'], got['store.free'], got['store.legend']), ('Google Drive', 'Not signed in', ''))
        self.assertEqual(self.card(no_drive=False)['store.line'], '0 MB on Google Drive')
        film = {'id': 'a', 'title': 'A', 'size': 5 * 1024 ** 3, 'year': 2000, 'badge': '', 'quality': ''}
        self.assertIn('on Google Drive', self.card([film])['store.line'])      # a list is there: its size is shown

    def test_only_a_certain_no_counts(self):
        with tempfile.TemporaryDirectory() as profile:
            self.assertTrue(lm._no_drive(profile))
            held = Path(profile) / 'addon_data/plugin.googledrive'
            held.mkdir(parents=True)
            (held / 'accounts.cfg').write_text('x')
            self.assertFalse(lm._no_drive(profile))

    def test_the_line_about_the_room_may_take_two_lines(self):
        root = tree(librarymanager.xml())
        said = [c for c in root.iter('control') if 'Property(store.free)' in (c.findtext('label') or '')]
        self.assertEqual(sorted(c.get('type') for c in said), ['label', 'label', 'textbox'])


class Back(unittest.TestCase):
    def test_every_control_of_movies_and_tv_answers_back_and_home_does_not(self):
        column = '<control type="button" id="14001"><left>1</left></control><control type="list" id="15001"></control><control type="label" id="3"></control>'
        self.assertEqual(home.to_home_tab('home', column), column)
        for key in ('movies', 'tv'):
            root = tree('<x>%s</x>' % home.to_home_tab(key, column))
            self.assertEqual([[b.text for b in c.findall('onback')] for c in root], [['ClearProperty(Portrait.Tab,home)', '101']] * 2 + [[]])
        keys = (ROOT / 'migration/windows/keymaps/desktop.xml').read_text(encoding='utf-8')
        self.assertIn('<backspace>ClearProperty(Portrait.Tab,home)</backspace>', keys)      # the same answer as the keyboard's

    def test_back_from_any_row_lands_on_something_that_is_shown(self):
        root = ET.fromstring(home.home_xml())
        above = {c: q for q in root.iter() for c in q}
        by = {c.get('id'): c for c in root.iter('control') if c.get('id')}

        def conditions(node):
            out = []
            while node is not None:
                out += [v.text for v in node.findall('visible')]
                node = above.get(node)
            return out
        for column, rows in (('9010', '15001'), ('9020', '25001')):
            found = [c for c in by[column].iter('control') if c.get('type') in ('button', 'list', 'fixedlist', 'wraplist', 'panel') and c.get('id')]
            self.assertIn(rows, [c.get('id') for c in found])
            self.assertGreater(len(found), 8)
            for control in found:
                acts = [b.text for b in control.findall('onback') if not b.get('condition')]
                self.assertEqual([a for a in acts if not a.isdigit()], ['ClearProperty(Portrait.Tab,home)'], control.get('id'))
                places = [a for a in acts if a.isdigit()]
                self.assertEqual(len(places), 1, control.get('id'))
                self.assertEqual((by[places[0]].get('type'), conditions(by[places[0]])), ('button', []))      # nothing ever hides it


class Header(unittest.TestCase):
    def test_play_and_info_have_the_ring_of_the_other_buttons(self):
        root = ET.fromstring(home.home_xml())
        above = {c: q for q in root.iter() for c in q}
        for base in (4000, 14000, 24000):
            for ident in (str(base + 1), str(base + 2)):
                rings = [c for c in root.iter('control') if c.get('type') == 'image' and c.findtext('visible') == 'Control.HasFocus(%s)' % ident]
                self.assertEqual([r.findtext('texture').rsplit('/', 1)[-1] for r in rings], ['focusout_42.png'], ident)
                group = above[next(c for c in root.iter('control') if c.get('id') == ident)]
                place = lambda c: [int(c.findtext(k)) for k in ('left', 'top', 'width', 'height')]
                x, y, w, h = place(group)
                self.assertEqual(place(rings[0]), [x - 6, y - 6, w + 12, h + 12])      # round the button, the black gap between
                self.assertIs(above[rings[0]], above[group])


class Fonts(unittest.TestCase):
    def test_home_written_again_leaves_the_fonts_of_other_pages(self):
        source = Path(home.__file__).read_text(encoding='utf-8')
        self.assertNotIn("startswith('wd_')", source)


if __name__ == '__main__':
    unittest.main()

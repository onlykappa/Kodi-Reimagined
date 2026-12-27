import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import column  # noqa: E402
import portrait  # noqa: E402
import show  # noqa: E402
import libraryshow  # noqa: E402


def bound(root):
    bars = {n.get('id') for n in root.iter('control') if n.get('type') == 'scrollbar'}
    return {n.get('id'): n.findtext('pagecontrol') for n in root.iter('control') if n.findtext('pagecontrol') in bars}


class Scrollbars(unittest.TestCase):
    def test_show_page_results_list_and_grid_have_a_bar(self):
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        root = ET.fromstring(show.place(page))
        self.assertEqual([n.get('type') for n in root.iter('control') if n.get('id') == '9990'], ['image'])     # show page (Sir 2026-12-26): one page moved by the service; its bar is a picture it sizes
        self.assertEqual(bound(root).get('51'), '9991')       # search results and Library lists
        self.assertEqual(bound(root).get('53'), '9992')       # poster and genre grid
        for ident in ('9991', '9992'):
            bar = next(n for n in root.iter('control') if n.get('id') == ident)
            self.assertEqual(bar.findtext('orientation'), 'vertical')
            self.assertTrue(bar.findtext('visible'))
        self.assertEqual(show.add_bars(root), 0)               # a second run adds nothing

    def test_one_page_bar_only(self):
        """Owner 2026-12-20 (#194): "it like has 2 of them", "we need one main bar"; it should be short on a long page and long on a short one."""
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        root = ET.fromstring(show.place(page))
        bars = bound(root)
        self.assertNotIn('9900', bars)                            # the page itself no longer scrolls
        self.assertFalse([n for n in root.iter('control') if n.get('id') in ('9993', '9994')])
        page_bar = next(n for n in root.iter('control') if n.get('id') == '9990').findtext('visible')
        self.assertNotIn('HasFocus', page_bar)                    # never swapped by focus
        self.assertIn('!Container.IsUpdating', page_bar)          # not drawn while a show loads, so it does not jump
        self.assertIn('Window(videos).Property(KodiWinFitted)', page_bar)   # nor before the episode block has its final height
        self.assertNotIn('Container(9531)', page_bar)                # not held back by the rows below (owner: "drag bar missing at start")

    def test_rows_below_keep_their_place_so_the_bar_keeps_its_length(self):
        """Owner 2026-12-20 (#194): "the drag bar changes size". The rows keep their height once loaded; only their pictures are left out near the top."""
        rows = show.below()
        for n, row in enumerate(rows):
            ident = show.SHOW_ID + n
            text = ET.tostring(row, encoding='unicode')
            self.assertNotIn('Control.HasFocus(5301) | Control.HasFocus(5302)', row.findtext('visible') or '')
            inner = next(c for c in row.iter('control') if c.get('id') == str(ident))
            self.assertIn(show.AWAY_FROM_TOP, inner.findtext('visible'))
            self.assertIn('Integer.IsEqual(Container(%d).NumItems,0)' % ident, inner.findtext('visible'))   # still fetched while empty
            self.assertIn('Container(%d).IsUpdating' % (show.FETCH_ID + n), row.findtext('visible'))   # its place is held while its fetcher loads

    def test_down_from_the_title_block_reaches_a_season_page_episodes(self):
        """Owner 2026-12-20 (#193): on a season opened as the page, the episodes are in list 52 and Down from Play went nowhere."""
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        root = ET.fromstring(show.place(page))
        for ident in ('9002', '9003'):
            button = next(n for n in root.iter('control') if n.get('id') == ident)
            downs = [(d.get('condition'), d.text) for d in button.findall('ondown')]
            self.assertEqual(downs, [('Control.IsVisible(61)', '61'), ('Control.IsVisible(52)', '52'), (None, '60')], ident)

    def test_season_chips_of_the_show_before_are_not_drawn(self):
        """Owner 2026-12-20 (#194): Breaking Bad's page showed Game of Thrones' season chips for 5 s."""
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        root = ET.fromstring(show.place(page))
        chips = next(n for n in root.iter('control') if n.get('id') == '61')
        for tag in ('itemlayout', 'focusedlayout'):
            visible = chips.find(tag).find('control').findtext('visible')
            self.assertIn('String.IsEqual(Container(50).ListItem.TVShowTitle,Container(61).ListItem.TVShowTitle)', visible)
            self.assertIn('String.IsEqual(ListItem.DBType,season)', visible)
        self.assertEqual(chips.findtext('visible'), 'Container.Content(seasons) + Integer.IsGreater(Container(50).NumItems,1)')   # the list itself stays processed

    def test_library_show_page_has_a_bar(self):
        root = ET.fromstring(libraryshow.xml().split('?>', 1)[1])
        self.assertEqual(list(bound(root).values()), [str(libraryshow.BAR)])

    def test_a_show_page_left_scrolled_down_is_covered_until_it_is_back_on_its_title(self):
        """Owner 2026-12-17: the show page opened showing episodes 16-20 and slid up to the title ("bounces down then up")."""
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        root = ET.fromstring(show.place(page))
        unload = {n.get('condition').startswith('!['): n.text for n in root.findall('onunload')}
        self.assertEqual(unload[True], 'SetProperty(KodiWinStale,1,videos)')
        self.assertEqual(unload[False], 'ClearProperty(KodiWinStale,videos)')
        loads = [n.text for n in root.findall('onload')]
        self.assertIn('ClearProperty(KodiWinSettled,videos)', loads)
        self.assertTrue(any('KodiWinSettle,SetProperty(KodiWinSettled,1,videos),00:05' in t for t in loads))      # lifts the cover even if the script never runs
        scroller = next(n for n in root.iter('control') if n.get('id') == '9900')
        parent = next(n for n in root.iter() if scroller in list(n))
        cover = list(parent)[list(parent).index(scroller) + 1]
        self.assertEqual((cover.get('type'), cover.findtext('texture')), ('image', 'special://skin/extras/portrait/white.png'))
        self.assertEqual((cover.findtext('width'), cover.findtext('bottom'), cover.find('height')), (scroller.findtext('width'), '0', None))   # ends at the canvas bottom, as the page does (3:2)
        self.assertEqual((scroller.findtext('bottom'), parent.findtext('bottom'), parent.find('height')), ('0', '0', None))
        for part in ('KodiWinStale', 'KodiWinSettled', 'Previous(fullscreenvideo)'):
            self.assertIn(part, cover.findtext('visible'))                  # never covers a fresh open, or a page coming back from the player

    def test_focus_alarms_do_not_run_again_when_a_video_stops(self):
        page = column.wrap(portrait.video_nav('<window><defaultcontrol>50</defaultcontrol><controls/></window>'), heights={9900: 1080, 60: 1080, 52: 1080}, top=9002)
        loads = [n for n in ET.fromstring(show.place(page)).findall('onload') if 'KodiWinTop' in (n.text or '') or 'showtop' in (n.text or '')]
        self.assertEqual(len(loads), 3)
        for n in loads:
            self.assertIn('Window.Previous(fullscreenvideo)', n.get('condition'))


if __name__ == '__main__':
    unittest.main()

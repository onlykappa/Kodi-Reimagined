"""The trailer window (board addon-windows-09): its states, the other trailers beside it, and the arrow keys."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.path(d)) for d in ('migration/windows/service.kodi.windows.bootstrap', 'migration/windows/ui', 'migration/bundled-bootstrap/resources/lib')]
import show
import title
import trailer as ui
import trailer_page as tp

ROWS = [{'name': 'T%d' % n, 'path': 'p%d' % n, 'thumb': '', 'length': ''} for n in range(3)]


class States(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.show = tp.Show(ROWS, 0, lambda: self.now)

    def test_loading_playing_ended_and_the_next_one(self):
        s = self.show
        self.assertEqual(s.state, 'loading')
        s.played()
        self.assertEqual(s.state, 'playing')
        self.assertEqual([(n, up) for n, _, up in s.others()], [(1, False), (2, False)])       # "Up next" only once it has ended
        s.over()
        self.assertEqual((s.state, [(n, up) for n, _, up in s.others()]), ('ended', [(1, True), (2, False)]))
        s.start(2)
        s.played()
        s.over()
        self.assertEqual((s.following, [n for n, _, up in s.others() if up]), (None, []))      # the last one: no "Play next"

    def test_it_could_not_be_played(self):
        for how in ('broken', 'over'):
            s = tp.Show(ROWS, 0, lambda: 0)
            getattr(s, how)()
            self.assertEqual(s.state, 'failed')
        self.now = tp.PATIENCE - 1
        self.assertFalse(self.show.waited())
        self.now = tp.PATIENCE + 1
        self.assertTrue(self.show.waited())
        self.assertEqual(self.show.state, 'failed')
        self.show.played()
        self.assertEqual(self.show.state, 'failed')

    def test_reading_the_row_and_the_length(self):
        said = {'Container(5304).NumItems': '2', 'Container(5304).ListItemAbsolute(1).Label': 'Teaser', 'Container(5304).ListItemAbsolute(1).FileNameAndPath': 'plugin://x'}
        rows = tp.videos(lambda text: said.get(text, ''), '5304')
        self.assertEqual((len(rows), rows[1]['name'], rows[1]['path'], rows[1]['length']), (2, 'Teaser', 'plugin://x', ''))
        self.assertEqual((tp.clock(134.6), tp.clock(58), tp.clock(0)), ('2:14', '0:58', ''))


class Spinner(unittest.TestCase):
    def test_back_on_it_is_ours_until_it_has_come_and_gone(self):
        g = tp.Guard(0.0)
        self.assertFalse(g.over(False, 1.0))           # not up yet
        self.assertFalse(g.over(True, 2.0))
        self.assertFalse(g.over(True, 60.0))           # however long the add-on takes
        self.assertTrue(g.over(False, 61.0))
        self.assertTrue(tp.Guard(0.0).over(False, tp.NEVER_BUSY))

    def test_on_a_phone_the_spinners_own_buttons_get_the_keys(self):
        did = []
        tp.keep_back(lambda what: '!Control.HasFocus(9852)' in what and 'Window.IsActive(busydialog)' in what and '+ Control.IsVisible(9852)' in what, did.append)
        tp.keep_back(lambda what: False, did.append)      # they have them, no spinner, or a PC
        self.assertEqual(did, ['SetFocus(9852)'])

    def test_a_dead_trailer_ends_the_wait_soon_after_the_spinner(self):
        g = tp.Guard(0.0)
        self.assertFalse(g.silent(False, False, 60.0))      # no spinner was seen: a slow PC may still be starting, PATIENCE decides
        g.over(True, 1.0)
        self.assertFalse(g.silent(True, False, 1.0))
        self.assertFalse(g.silent(False, False, 2.0))
        self.assertFalse(g.silent(False, False, 1.0 + tp.QUIET))
        self.assertTrue(g.silent(False, False, 2.0 + tp.QUIET))
        self.assertFalse(g.silent(False, True, 30.0))      # the player has it after all: counted anew
        self.assertFalse(g.silent(False, False, 31.0))
        s = tp.Show(ROWS, 0, lambda: 0)
        self.assertFalse(s.waited(False))
        self.assertTrue(s.waited(True))
        self.assertEqual(s.state, 'failed')
        s.start(1)
        s.played()
        self.assertFalse(s.waited(True))      # one that plays is never called dead

    def test_both_sides_use_the_same_names_and_the_window_clears_them(self):
        import held_back
        self.assertEqual((held_back.TRAILER, held_back.TRAILER_LEAVE), (tp.RESOLVING, tp.LEAVE))
        source = Path(tp.__file__).read_text(encoding='utf-8')
        self.assertIn('home.clearProperty(RESOLVING)', source.split('finally:')[1])
        self.assertIn('home.getProperty(RUN) != token', source.split('finally:')[1])


class Page(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(ui.page())
        self.by = {c.get('id'): c for c in self.root.iter('control') if c.get('id')}

    def moves(self, ident, state):
        """Where the four arrows go from a control in this state, with other trailers and a next one there."""
        out = []
        for tag in ('onup', 'ondown', 'onleft', 'onright'):
            for move in self.by[str(ident)].findall(tag):
                condition = move.get('condition') or ''
                named = [s for s in tp.FIRST if 'tr.state),%s)' % s in condition]
                if not named or (named[0] == state) != condition.startswith('!'):
                    out.append(move.text)
                    break
        return out

    def test_the_arrows_reach_everything_shown_in_each_state(self):
        shown = {'loading': {ui.BACK, ui.MORE}, 'playing': {ui.BACK, ui.PICTURE, ui.PAUSE, ui.SEEK, ui.MORE}, 'ended': {ui.BACK, ui.REPLAY, ui.NEXT, ui.MORE},
                 'failed': {ui.AGAIN, ui.CLOSE, ui.MORE}}
        for state, want in shown.items():
            reach, todo = set(), [str(tp.FIRST[state])]
            while todo:
                at = todo.pop()
                if at.isdigit() and at not in reach:
                    reach.add(at)
                    todo += self.moves(at, state)
            self.assertEqual({int(i) for i in reach}, want, state)

    def test_the_numbers_are_the_same_on_both_sides(self):
        for name in ('BACK', 'PICTURE', 'PAUSE', 'SEEK', 'REPLAY', 'NEXT', 'AGAIN', 'CLOSE', 'MORE'):
            self.assertEqual(getattr(ui, name), getattr(tp, name))
            self.assertIn(str(getattr(ui, name)), self.by)

    def test_both_title_pages_open_it(self):
        for xml, ident in ((show.show_row(3, 'videos', 'Videos', '', ''), 5304), (title.row(4, 'videos', 'Videos', True, movie=True), 5205)):
            clicks = [c.text for c in ET.fromstring(xml).iter('onclick')]
            self.assertIn('RunScript(service.kodi.windows.bootstrap,trailer)', clicks)
            self.assertIn('SetProperty(KodiIOS.Trailer.Row,%d,Home)' % ident, clicks)
            self.assertFalse(any('1123' in c for c in clicks))


if __name__ == '__main__':
    unittest.main()

"""Elementum's buffering box as the app card (owner photo, 2026-12-03). Mockup docs/design/torrent-opening-mockups.html."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import torrent_card as tc  # noqa: E402

PHOTO = ('Buffering (0.00%) | (0 B / 42 MB) - 256 MB[CR]D:0kB/s U:0kB/s S:0/6 P:8/10[CR]Looney.Tunes.Cartoons.S01E02.1080p.x265-ZMNT.mkv')


class Parse(unittest.TestCase):
    def test_the_photo_text(self):
        info = tc.parse(PHOTO)
        self.assertEqual((info['pct'], info['peers'], info['seeds'], info['speed']), (0.0, (8, 10), (0, 6), 0.0))
        self.assertEqual(info['name'], 'Looney.Tunes.Cartoons.S01E02.1080p.x265-ZMNT.mkv')

    def test_kicker_for_episodes_and_films(self):
        self.assertEqual(tc.kicker('Looney.Tunes.Cartoons.S01E02.1080p.x265-ZMNT.mkv'), 'Looney Tunes Cartoons · S1 E2')
        self.assertEqual(tc.kicker('Fall.2022.1080p.WEB.mkv'), 'Fall (2022)')
        self.assertEqual(tc.kicker('xyz'), '')


class Lines(unittest.TestCase):
    def test_connecting_then_filling_then_slow(self):
        a = tc.props(tc.parse(PHOTO), 3)
        self.assertEqual((a['Title'], a['Line.1.Count'], a['Line.2.Text'], a['Line.2.State'], a['Line.2.Count'], a['Line.3.State']),
                         ('Starting your stream', '1080p', 'Connecting to peers', 'wait', '8 of 10', 'none'))
        b = tc.props(tc.parse(PHOTO.replace('(0.00%)', '(45.20%)').replace('D:0kB', 'D:900kB')), 20)
        self.assertEqual((b['Line.2.State'], b['Line.3.Count'], b['Line.3.State'], b['Pct']), ('ok', '45%', 'wait', '45'))
        c = tc.props(tc.parse(PHOTO.replace('P:8/10', 'P:0/10')), 61)
        self.assertEqual((c['Title'], c['Line.2.Text'], c['Line.2.Count'], c['Hint'], c['Line.3.Text']), ('Taking longer than usual', 'No peers answering', '0 of 6', tc.NO_PEERS_HINT, ''))

    def test_no_raw_numbers_leak_to_the_card(self):
        values = ' '.join(tc.props(tc.parse(PHOTO), 3).values())
        for raw in ('kB/s', 'ZMNT', '42 MB', '.mkv'):
            self.assertNotIn(raw, values)


class Watching(unittest.TestCase):
    def rig(self, heading='Elementum', text=PHOTO):
        self.state = {'visible': True, 'heading': heading, 'text': text, 'now': 0.0}
        self.props, self.log = {}, []
        return tc.Watcher(lambda: self.state['visible'], lambda: self.state['heading'], lambda: self.state['text'],
                          self.props.__setitem__, lambda key: self.props.pop(key, None), lambda: self.state['now'], self.log.append)

    def test_sets_then_clears_when_the_box_goes(self):
        w = self.rig()
        self.assertTrue(w.tick())
        self.assertEqual(self.props['IOSTorrent.Active'], '1')
        self.state['visible'] = False
        self.assertFalse(w.tick())
        self.assertEqual(self.props, {})

    def test_other_boxes_are_left_alone(self):
        w = self.rig(heading='Copying files')
        self.assertFalse(w.tick())
        self.assertEqual(self.props, {})

    def test_slow_after_a_minute(self):
        w = self.rig()
        w.tick()
        self.state['now'] = 61.0
        w.tick()
        self.assertEqual(self.props['IOSTorrent.Title'], 'Taking longer than usual')


class Skin(unittest.TestCase):
    def test_the_dialog_reads_every_property_the_watcher_sets_and_hides_the_raw_card(self):
        import portrait, pages
        xml = pages.confirm_dialog(portrait, '<window><controls></controls></window>')
        for key in ('Active', 'Kicker', 'Title', 'Hint', 'Pct', 'Line.1.Text', 'Line.2.State', 'Line.3.Count'):
            self.assertIn('IOSTorrent.' + key, xml)
        self.assertIn('<onclick>SendClick(10)</onclick>', xml)   # Cancel is the box's own Cancel
        self.assertIn('String.IsEmpty(Window(home).Property(IOSTorrent.Active))', xml)   # the raw card is hidden while the app card is up


if __name__ == '__main__':
    unittest.main()

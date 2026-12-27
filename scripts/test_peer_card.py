"""The P2P "Finding peers" card (ISSUE-699; mockup docs/design/torrent-peers-mockups.html): what it publishes, what it says when a version is dropped, the Details page and the skin."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
import peer_card as pc  # noqa: E402


def make(box=None, facts=None):
    props = {}
    card = pc.Card(props.__setitem__, props.pop if False else (lambda k: props.pop(k, None)), read_box=lambda: box, facts=lambda: facts or {'vpn': 'tunnel', 'network': 'wifi'}, kicker='Road to Ninja (2012)')
    return card, props


class Card(unittest.TestCase):
    def test_first_try_shows_found_and_picked(self):
        card, p = make()
        card.open(5, 5)
        card.start_try(1, {'quality': '1080p', 'size': 5.1e9, 'seeders': 10})
        self.assertEqual(p['IOSTorrent.Line.1.Text'], 'Found 5 versions')
        self.assertEqual(p['IOSTorrent.Line.2.Sub'], '1080p · 5.1 GB · 10 sharing')
        self.assertEqual(p['IOSTorrent.Chip'], 'VPN looks active')

    def test_dropped_versions_stay_with_a_reason(self):
        card, p = make()
        card.open(5, 5)
        card.start_try(1, {'quality': '1080p', 'size': 5.1e9})
        card.end_try('nopeers', 30)
        card.start_try(2, {'quality': '1080p', 'size': 2.2e9})
        self.assertEqual(p['IOSTorrent.Line.1.State'], 'er')
        self.assertEqual(p['IOSTorrent.Line.1.Sub'], 'No peers answered in 30 s')
        self.assertEqual(p['IOSTorrent.Line.2.State'], 'wait')
        self.assertEqual(p['IOSTorrent.Line.2.Count'], 'try 2 of 5')

    def test_failed_state_and_cleanup(self):
        card, p = make()
        card.open(2, 2)
        card.start_try(1, {'quality': '1080p'})
        card.end_try('silent', 30)
        card.fail()
        self.assertEqual(p['IOSTorrent.Mode'], 'failed')
        self.assertEqual(p['IOSTorrent.Bar.Mode'], 'none')
        card.close()
        self.assertFalse([k for k in p if p[k]])

    def test_detail_rows_are_pairs_of_words(self):
        card, p = make()
        card.open(1, 1)
        card.start_try(1, {'quality': '1080p'})
        rows = json.loads(p['IOSTorrent.DetailRows'])
        self.assertTrue(all(len(r) == 2 and all(isinstance(x, str) for x in r) for r in rows))
        self.assertIn('VPN', [r[0] for r in rows])

    def test_connected_means_peers_really_answered(self):
        card, p = make(box=None)
        card.open(5, 5)
        card.start_try(1, {'quality': '1080p'})
        self.assertEqual(p['IOSTorrent.Connected'], '')
        card.s['engine'] = {'seeds': (2, 6), 'peers': (3, 9), 'speed': 0, 'pct': 0}
        card._publish()
        self.assertEqual(p['IOSTorrent.Connected'], '1')

    def test_classify_words(self):
        self.assertEqual(pc.why_words('nopeers', 30), 'No peers answered in 30 s')
        self.assertEqual(pc.version_label({'quality': '2160p', 'size': 14.2e9}), '2160p · 14.2 GB')


class Details(unittest.TestCase):
    def test_rows_from_json(self):
        import peer_details
        rows = peer_details.rows_from(json.dumps([['Name', 'x'], ['Try', '1 of 2']]))
        self.assertEqual([r['label'] for r in rows], ['Name', 'Try'])
        self.assertTrue(all(r['inert'] for r in rows))
        self.assertEqual(peer_details.rows_from('not json'), [])
        self.assertIn('peer_details', (ROOT / 'migration/bundled-bootstrap/default.py').read_text())


class Skin(unittest.TestCase):
    def test_card_has_details_always_and_the_buttons(self):
        import pages
        import portrait as p
        xml = pages.torrent_card(p, 140, 300)
        self.assertIn('peer_details', xml)
        self.assertIn('Try another', xml)
        self.assertIn('SendClick(11)', xml)
        details = xml.split('<label>Details</label>')[0].rsplit('<control', 1)[1]
        self.assertNotIn('<visible>', details, 'Details must always be shown (owner, 2026-12-07)')


if __name__ == '__main__':
    unittest.main()

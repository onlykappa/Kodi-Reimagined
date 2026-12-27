"""The P2P card's "of N MB" (1.3 P2P review) is the engine's real buffer, not a fixed number. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import peer_card                          # noqa: E402


class Buffer(unittest.TestCase):
    def read(self, **settings):
        return peer_card.engine_buffer_mb(lambda key: settings.get(key, ''))

    def test_it_is_the_start_and_end_buffer_together(self):
        self.assertEqual(self.read(buffer_size='20', end_buffer_size='4'), 24)
        self.assertEqual(self.read(buffer_size='12', end_buffer_size='4'), 16)
        self.assertEqual(self.read(), 0)

    def test_every_number_on_the_card_uses_it(self):
        shown = {}
        card = peer_card.Card(shown.__setitem__, shown.pop, buffer_mb=40)
        card.open(3, 3)
        card.start_try(1, {'quality': '1080p', 'size': 2e9, 'seeders': 5})
        card.s['engine'] = {'pct': 50, 'speed': 1024.0, 'peers': (3, 9), 'seeds': (1, 4)}
        card._publish()
        text = ' | '.join(str(v) for v in shown.values())
        self.assertIn('20.0 of 40 MB', text)
        self.assertNotIn('of 12 MB', text)
        self.assertEqual(shown['IOSTorrent.Tile.3.Value'], '20 of 40 MB')
        self.assertEqual(shown['IOSTorrent.Bar.Right'], peer_card.time_left(50, 1024.0, 40))

    def test_an_unreadable_setting_falls_back_to_the_engines_own_defaults(self):
        shown = {}
        card = peer_card.Card(shown.__setitem__, shown.pop)
        card.open(1, 1)
        card.start_try(1, {})
        card.s['engine'] = {'pct': 50}
        card._publish()
        self.assertIn('12 of 24 MB', shown['IOSTorrent.Tile.3.Value'])


if __name__ == '__main__':
    unittest.main()

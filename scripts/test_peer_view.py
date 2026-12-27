"""Windows P2P page (owner approved 2026-12-19, 40 Design/windows-p2p-board/p2p-downloads.png): the row line, the finding line, the sheet's tiles and steps,
from the engine's real /torrents/list fields (read on the PC 2026-12-19)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
import peer_view as pv  # noqa: E402

LIVE = {'id': 'a' * 40, 'name': 'Naruto S01E01 1080p', 'status': 'Downloading', 'progress': 24.0, 'size_bytes': 1.4 * 1024 ** 3, 'download_rate': 4.2 * 1024,
        'upload_rate': 0.3 * 1024, 'seeders': 9, 'seeders_total': 21, 'peers': 14, 'peers_total': 38, 'total_download': 340 * 1024 ** 2, 'added_time': 1797693104}


class Words(unittest.TestCase):
    def test_a_moving_row_says_down_up_peers_and_time_left(self):
        d = {'rate': 4.2 * 1024 ** 2, 'up_rate': 0.3 * 1024 ** 2, 'peers': 14, 'eta_s': 360, 'progress': 24, 'total': 1.4 * 1024 ** 3}
        self.assertEqual(pv.row_line(d), '4.2 MB/s down · 0.3 up · 14 peers · about 6 min left')

    def test_paused_and_waiting_rows(self):
        self.assertEqual(pv.row_line({'paused': True, 'progress': 61, 'total': 3.9 * 1024 ** 3}), 'Paused · 61% · 2.4 GB of 3.9 GB')
        self.assertEqual(pv.row_line({'rate': 0, 'peers': 0, 'peers_total': 24}), 'Waiting for peers · 0 of 24 connected')

    def test_the_finding_row_counts_what_it_found(self):
        self.assertEqual(pv.finding_line({'number': 2, 'of': 5, 'peers': 6}), 'Finding peers · version 2 of 5 · 6 found so far')
        self.assertEqual(pv.finding_line({'number': 1, 'of': 5}), 'Finding peers · version 1 of 5')

    def test_time_left(self):
        self.assertEqual([pv.left_text(s) for s in (0, 30, 360, 4800, 7200)], ['', 'under a minute', 'about 6 min', 'about 1 h 20 min', 'about 2 h'])


class Sheet(unittest.TestCase):
    def test_eight_tiles_in_the_boards_order_from_the_engine_row(self):
        import notices
        with mock.patch.object(pv, 'windows', return_value=True), mock.patch.dict(sys.modules, {'peer_download': None}):
            rows = notices.downloads(get=lambda url: __import__('json').dumps([LIVE]).encode())
        row = rows[0]
        self.assertEqual((row['peers'], row['peers_total'], row['seeders']), (14, 38, 9))
        self.assertTrue(row['peer_line'].startswith('4.2 MB/s down · 0.3 up · 14 peers'))
        live = dict(row, pct=row['progress'], state='running')
        tiles = pv.tiles(live)
        self.assertEqual([t[0] for t in tiles], ['Down', 'Up', 'Peers', 'Seeds', 'Done', 'Time left', 'Started', 'Saved to'])
        self.assertEqual(dict(tiles)['Peers'], '14 of 38')
        self.assertEqual(dict(tiles)['Down'], '4.2 MB/s')
        self.assertEqual(dict(tiles)['Done'], '344 MB')        # 24 % of 1.4 GB, as the engine's progress says
        self.assertRegex(dict(tiles)['Started'], r'^\d{1,2}:\d\d (AM|PM)$')
        self.assertEqual([s[0] for s in pv.steps(live)], ['Found peers', 'Downloading · 24%', 'Ready for Kodi'])

    def test_the_iphone_rows_are_unchanged(self):
        import notices
        with mock.patch.object(pv, 'windows', return_value=False), mock.patch.dict(sys.modules, {'peer_download': None}):
            rows = notices.downloads(get=lambda url: __import__('json').dumps([LIVE]).encode())
        self.assertNotIn('peer_line', rows[0])

    def test_the_windows_sheet_has_the_tile_group_and_hides_the_speed_card_for_peers(self):
        import libraryitem
        import xml.etree.ElementTree as ET
        text = libraryitem.xml()
        for n in range(8):
            self.assertIn('Window().Property(peer%d.label)' % n, text)
        self.assertIn('Window().Property(peer.hint)', text)
        ET.fromstring(text.split('?>', 1)[1])

    def test_tile_time_is_short_and_the_hint_only_shows_when_it_stalls(self):
        self.assertEqual([pv.short_left(x) for x in (0, 30, 360, 4800, 7200)], ['', '<1 min', '6 min', '1 h 20 min', '2 h'])
        self.assertEqual(dict(pv.tiles({'rate': 1e6, 'peers': 3, 'eta_s': 360}))['Time left'], '6 min')
        self.assertEqual(pv.hint_for({'rate': 4e6, 'peers': 14}), '')
        self.assertEqual(pv.hint_for({'rate': 0, 'peers': 14}), pv.HINT)
        self.assertEqual(pv.hint_for({'rate': 4e6, 'peers': 0}), pv.HINT)
        self.assertEqual(pv.hint_for({'rate': 0, 'peers': 0, 'paused': True}), '')

    def test_the_sheet_draws_a_dark_hint_card_shown_only_with_a_hint_and_a_poster_fallback(self):
        import libraryitem
        text = libraryitem.xml()
        self.assertNotIn('33FF9F0A', text)
        self.assertIn('FF3A2A0A', text)
        self.assertIn('film.png', text)

    def test_a_peer_download_card_never_says_drive(self):
        import stream_quality as sq
        words = sq.props([], 'x', '', tapped='720p', verb='peers')
        self.assertEqual(words['hint'], 'Starting 720p from peers\u2026')
        self.assertEqual(sq.props([], 'x', '', tapped='720p', verb='download')['hint'], 'Adding 720p to Drive\u2026')


if __name__ == '__main__':
    unittest.main()

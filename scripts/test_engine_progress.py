"""engine_progress: the buffer line of Elementum's log (owner iPhone 7 log 18efd33f: the buffering box was empty while the engine's log said 28 %)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import engine_progress as ep

LINE = '2026-12-07 13:52:46.168 T:346748 warning <general>: [plugin.video.elementum] INFO  bittorrent   ▶ bufferTickerEvent  \x1b[0mBuffer. Pr: %d%%, Sp: 758 kB / 0 B, Con: %d/8 + 0/25, Pi: [59:100]\n'


class Reading(unittest.TestCase):
    def test_other_peers_connected_count_as_connected(self):
        """Owner log 9d43f6bd: "Con: 0/6 + 7/9" is no seed connected of 6 known and seven other peers connected of 9 known: people are there, the card must say so."""
        with tempfile.TemporaryDirectory() as t:
            log = Path(t) / 'elementum.log'
            log.write_text('')
            r = ep.Reader(lambda: [str(log)]); r.mark()
            log.write_text(LINE.replace('Con: %d/8 + 0/25', 'Con: %d/6 + 7/9') % (0, 0))
            got = r.read()
            self.assertEqual((got['peers'], got['seeds'], got['connected']), ((7, 15), (0, 6), 7))

    def test_a_line_without_the_second_group_still_reads(self):
        with tempfile.TemporaryDirectory() as t:
            log = Path(t) / 'elementum.log'
            log.write_text('')
            r = ep.Reader(lambda: [str(log)]); r.mark()
            log.write_text(LINE.replace(' + 0/25', '') % (5, 2))
            self.assertEqual(r.read()['peers'], (2, 8))

    def test_the_newest_line_written_since_the_mark_is_read(self):
        with tempfile.TemporaryDirectory() as t:
            log = Path(t) / 'elementum.log'
            log.write_text(LINE % (90, 5))                 # an earlier swarm's line: not this try's
            r = ep.Reader(lambda: [str(log)]); r.mark()
            self.assertIsNone(r.read())
            with open(log, 'a') as f:
                f.write(LINE % (3, 1)); f.write(LINE % (28, 1))
            self.assertEqual(r.read(), {'pct': 28, 'peers': (1, 33), 'seeds': (1, 8), 'speed': 758.0 if os.name == 'nt' else 0.0, 'connected': 1})

    @unittest.skipUnless(os.name == 'nt', 'the live speed is read on the PC only')
    def test_the_pc_card_reads_the_download_speed_from_the_buffer_line(self):
        """Owner 2026-12-20: the Speed tile said "Working it out" while the log line said "Sp: 2.1 MB / 0 B"."""
        self.assertAlmostEqual(ep.kb_per_second('2.1 MB / 0 B'), 2.1 * 1024)
        self.assertEqual(ep.kb_per_second('758 kB / 0 B'), 758.0)
        self.assertEqual(ep.kb_per_second('0 B / 0 B'), 0.0)
        self.assertEqual(ep.kb_per_second('nonsense'), 0.0)
        self.assertEqual(ep.kb_per_second(''), 0.0)

    def test_the_phone_keeps_its_zero_speed(self):
        from unittest.mock import patch
        with patch.object(ep.os, 'name', 'posix'):
            self.assertEqual(ep.kb_per_second('2.1 MB / 0 B'), 0.0)

    def test_a_truncated_log_and_a_missing_one_are_not_errors(self):
        with tempfile.TemporaryDirectory() as t:
            log = Path(t) / 'elementum.log'
            log.write_text('x' * 5000)
            r = ep.Reader(lambda: [str(Path(t) / 'none.log'), str(log)]); r.mark()
            log.write_text(LINE % (7, 2))                  # the engine started again: shorter than the mark
            self.assertEqual(r.read()['pct'], 7)
            self.assertIsNone(ep.Reader(lambda: []).read())

    def test_the_card_uses_it_when_the_box_says_nothing(self):
        import peer_card
        with tempfile.TemporaryDirectory() as t:
            log = Path(t) / 'e.log'; log.write_text('')
            r = ep.Reader(lambda: [str(log)])
            props = {}
            card = peer_card.Card(props.__setitem__, props.pop, lambda: ('Elementum', ''), lambda: {}, engine_read=r)
            card.open(1, 1); card.start_try(1, {'name': 'x', 'seeders': 3, 'quality': '1080p'})
            log.write_text(LINE % (28, 1))
            card.tick(10, 30)
            self.assertEqual(props.get('IOSTorrent.Pct'), '28')


if __name__ == '__main__':
    unittest.main()

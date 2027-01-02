"""The start-time reader on made-up log lines: what it counts, and that it prints no title and no address."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest

sys.dont_write_bytecode = True
import read_start_times as r  # noqa: E402


def line(at, text):
    return '2026-12-30 10:00:%06.3f T:100    info <general>: %s\n' % (at, text)


DEBRID = [
    line(0.0, 'Starting Kodi (21.3). Platform: Windows NT x86 64-bit'),
    line(4.0, 'Loading skin file: C:\\x\\1080i\\Home.xml, load type: LOAD_ON_GUI_INIT'),
    line(10.0, 'HandleKey: return (0xf00d) pressed, window 10025, action is Select'),
    line(10.5, 'Kodi iOS trace open +3 ms (+4) begin | action=own_play type=movie tmdb=1 season=- episode=-'),
    line(12.0, 'Kodi iOS own: find total=82 outcome=ok took=2.0s healthy=38 (5+ peers)'),
    line(12.4, 'Kodi iOS own: check services=1 asked=yes cached=40 uncached=5'),
    line(13.0, 'Kodi iOS own: rank top=cached 4k 10.1GB | cached 4k 8.8GB'),
    line(20.0, 'Kodi iOS own: quality sheet answer=4k [play +0.0 s]'),
    line(20.8, 'Kodi iOS own: route=own provider=x quality=4k size=10.10GB debrid=premiumize state=cached outcome=resolved'),
    line(20.9, 'Kodi iOS own: play result=play took=8.9s quality=4k'),
    line(21.0, 'VideoPlayer::OpenFile: plugin://plugin.video.kodi.ios.watch/?action=own_play&tmdb=1'),
    line(23.5, 'CRendererDXVA::Configure: chosen conversion: P010'),
]
HOSTED = [
    line(30.0, 'Kodi iOS trace open +0 ms (+0) begin | action=own_play type=movie tmdb=2 season=- episode=-'),
    line(30.2, 'Kodi iOS own: free route: hosted files only, no torrent search'),
    line(33.0, 'Kodi iOS own: hosted: found a playable file'),
    line(33.1, 'Kodi iOS own: hosted: playing a hosted file (1080p, 10.7 GB)'),
    line(35.0, 'CRendererDXVA::Configure: chosen conversion: NV12'),
]


class Read(unittest.TestCase):
    def test_a_debrid_play_without_the_persons_choosing(self):
        plays, home = r.read(DEBRID)
        self.assertAlmostEqual(home, 4.0, 2)
        card, picture, waited = r.times(plays[0])
        self.assertEqual((plays[0]['kind'], plays[0]['quality'], plays[0]['result']), ('debrid', '4k', 'play'))
        self.assertAlmostEqual(card, 3.0, 2)
        self.assertAlmostEqual(picture, 3.5, 2)
        self.assertAlmostEqual(waited, 6.5, 2)

    def test_a_hosted_play_with_no_tap_line_says_so(self):
        plays, _ = r.read(HOSTED)
        card, picture, waited = r.times(plays[0])
        self.assertEqual((plays[0]['kind'], plays[0]['tap_known']), ('hosted', False))
        self.assertAlmostEqual(card, 3.0, 2)
        self.assertAlmostEqual(waited, 5.0, 2)
        self.assertIn("from the add-on's start", r.report('x.log', HOSTED))

    def test_a_tap_sent_by_the_test_over_jsonrpc_counts_too(self):
        sent = [line(9.0, 'JSONRPC: Incoming request: {"jsonrpc":"2.0","method":"Input.Select","id":1}')] + HOSTED[:]
        sent = sent[:1] + [sent[1].replace('10:00:30.000', '10:00:10.000')]
        plays, _ = r.read(sent)
        self.assertTrue(plays[0]['tap_known'])
        self.assertAlmostEqual(plays[0]['begin'] - plays[0]['tap'], 1.0, 2)

    def test_the_report_has_the_middle_values_and_no_title_or_address(self):
        text = r.report('x.log', DEBRID + HOSTED)
        self.assertIn('middle of 1 debrid: card 3.0 s, picture 3.5 s, waited 6.5 s', text)
        self.assertIn('middle of 1 hosted', text)
        for secret in ('tmdb', 'plugin://', 'http'):
            self.assertNotIn(secret, text)

    def test_a_tap_that_came_before_the_card_was_filled_still_counts_the_whole_wait(self):
        early = [line(1.0, 'HandleKey: return (0xf00d) pressed, window 10025, action is Select'),
                 line(1.2, 'Kodi iOS trace open +3 ms (+4) begin | action=own_play type=movie tmdb=1'),
                 line(2.0, 'Kodi iOS own: quality sheet answer=4k'),
                 line(9.0, 'Kodi iOS own: rank top=cached 4k 1.0GB'),
                 line(11.0, 'CRendererDXVA::Configure: x')]
        card, picture, waited = r.times(r.read(early)[0][0])
        self.assertAlmostEqual(card, 8.0, 2)
        self.assertAlmostEqual(picture, 9.0, 2)
        self.assertAlmostEqual(waited, 10.0, 2)


if __name__ == '__main__':
    unittest.main()

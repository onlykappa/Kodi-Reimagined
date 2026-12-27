"""cdnlivetv.tv: events from its public API and the playlist address spelled out in a player page (owner's link list, 2026-12-05)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64, json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import own_sources as o  # noqa: E402

def b(text):
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip('=')

ADDRESS = 'https://cdnlivetv.tv/secure/api/v1/abc123/playlist.m3u8?token=xyz'
PAGE = '<script>function Q(s){return atob(s)};var A=\'%s\';var B=\'%s\';var C=\'%s\';var D=Q(A)+Q(B)+Q(C);var _p2p=1;</script>' % (b(ADDRESS[:12]), b(ADDRESS[12:30]), b(ADDRESS[30:]))
API = {'cdn-live-tv': {'Motorsport': [
    {'event': 'Abu Dhabi Grand Prix', 'tournament': 'Formula 1', 'start': '2026-12-06 13:00', 'status': 'NS',
     'channels': [{'channel_name': 'Sky Sports F1 HD', 'viewers': 4, 'url': 'https://cdnlivetv.tv/api/v1/channels/player/?name=a'},
                  {'channel_name': 'Evil', 'url': 'https://evil.example/player'}]},
    {'event': 'Cancelled Thing', 'tournament': 'X', 'start': '2026-12-06 13:00', 'status': 'CANC', 'channels': [{'url': 'https://cdnlivetv.tv/p'}]},
    {'event': 'No Channels', 'tournament': 'X', 'start': '2026-12-06 13:00', 'status': 'NS', 'channels': []}],
    'total_events_motorsport': 3}}

def fetch(url, headers=None, timeout=None):
    if url.startswith('https://api.cdnlivetv.tv/'):
        return url, json.dumps(API)
    if url == 'https://cdnlivetv.tv/api/v1/channels/player/?name=a':
        return url, PAGE
    if url == ADDRESS:
        return url, '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nlow.m3u8\n'
    raise OSError(url)

class Cdn(unittest.TestCase):
    def test_address_is_decoded_from_the_pieces(self):
        self.assertEqual(o.CdnLive.address_in(PAGE), ADDRESS)
        self.assertEqual(o.CdnLive.address_in('<html>nothing</html>'), '')

    def test_events_skip_cancelled_and_channel_less_ones_and_read_utc_start(self):
        ev = o.CdnLive().events(fetch)
        self.assertEqual([e['title'] for e in ev], ['Abu Dhabi Grand Prix'])
        self.assertEqual(ev[0]['start'], 1796562000)
        self.assertIn('Motorsport', ev[0]['league'])

    def test_a_stream_is_a_verified_playlist_from_our_own_host_only(self):
        e = o.CdnLive()
        out = e.streams(e.events(fetch)[0], fetch)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['address'], ADDRESS)
        self.assertEqual(out[0]['viewers'], 4)
        self.assertEqual(out[0]['quality'], '720p')   # the project's reading of an HD channel name

    def test_it_matches_the_espn_race(self):
        game = {'id': 'espn:F1:1', 'league': 'F1', 'sport': 'Motorsport', 'state': 'live', 'title': 'Etihad Airways Abu Dhabi Grand Prix',
                'away': {'name': 'Etihad Airways Abu Dhabi Grand Prix'}, 'home': {'name': ''}, 'start': 1796562000, 'clock': 'Race'}
        out = o.find(game, fetch, extractors=[o.CdnLive], now=1796562100)
        self.assertEqual(len(out), 1)

if __name__ == '__main__':
    unittest.main()

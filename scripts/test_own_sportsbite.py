"""sportsbite.org: events from its JSON list, the playlist path from the embed page's atob (owner's link list, 2026-12-05)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64, json, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import own_sources as o  # noqa: E402

API = {'days': [{'date': '2026-12-05', 'events': [
    {'title': 'Manchester United vs. Coventry City', 'start': '2026-12-05T16:30:00.000Z', 'category': 'Football', 'is_live': True,
     'streams': [{'manifest_url': 'https://sportsbite.org/selfhost/embed/s-1', 'quality': 'HD', 'language': 'English', 'status': 'online'},
                 {'manifest_url': 'https://evil.example/embed/x', 'status': 'online'},
                 {'manifest_url': 'https://sportsbite.org/selfhost/embed/s-off', 'status': 'offline'}]},
    {'title': 'Later FC vs Soon FC', 'start': '2026-12-05T20:00:00.000Z', 'category': 'Football', 'is_live': False,
     'streams': [{'manifest_url': 'https://sportsbite.org/selfhost/embed/s-2', 'status': 'online'}]},
    {'title': 'No Streams', 'start': '2026-12-05T20:00:00.000Z', 'streams': []}]}]}
PAGE = '<script> var source = window.atob("%s"); </script>' % base64.b64encode(b'/k/abcdef').decode()
MASTER = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=1920x1080\n/v/x\n'


def fetch(url, headers=None, timeout=None):
    pages = {'https://sportsbite.org/api/forestgump/matches': json.dumps(API), 'https://sportsbite.org/selfhost/embed/s-1': PAGE, 'https://sportsbite.org/k/abcdef': MASTER}
    if url in pages:
        return url, pages[url]
    raise OSError(url)


class Bite(unittest.TestCase):
    def game(self, state='live', start=1796488500):
        return {'id': 'espn:EPL:1', 'league': 'EPL', 'sport': 'Soccer', 'state': state, 'away': {'name': 'Coventry City'}, 'home': {'name': 'Manchester United'}, 'start': start}

    def test_listing(self):
        ev = o.SportsBite().events(fetch)
        self.assertEqual([e['title'] for e in ev], ['Manchester United vs. Coventry City', 'Later FC vs Soon FC'])
        self.assertEqual(len(ev[0]['ref']), 2)        # the offline stream is not listed

    def test_a_live_game_resolves_to_a_playlist_on_the_site_only(self):
        out = o.find(self.game(), fetch, extractors=[o.SportsBite], now=1796489000)
        self.assertEqual(len(out), 1)

    def test_a_game_not_yet_live_is_not_resolved(self):
        later = [e for e in o.SportsBite().events(fetch) if e['title'].startswith('Later')][0]
        self.assertEqual(o.SportsBite().streams(later, fetch), [])

    def test_a_page_without_the_source_gives_nothing(self):
        def bare(url, headers=None, timeout=None):
            return (url, API and json.dumps(API)) if url.endswith('matches') else (url, '<html></html>')
        ev = o.SportsBite().events(bare)
        self.assertEqual(o.SportsBite().streams(ev[0], bare), [])


if __name__ == '__main__':
    unittest.main()

"""StreamsEast extractor (streamseast.fans): listing with start times and teams, packed player script, direct HLS; plus the ESPN-id match in pick()."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import calendar
import sys
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_sources as o  # noqa: E402

NOW = 1_800_000_000
PL = '#EXTM3U\n#EXT-X-VERSION:3\n#EXTINF:2,\ns.ts\n'
ALPHABET, BASE, OFFSET = 'xyzabcdefg', 9, 7


def pack(text):
    """The inverse of own_sources.unpack: what the site's eval(function(h,u,n,t,e,r)...) carries."""
    groups = []
    for ch in text:
        value, digits = ord(ch) + OFFSET, ''
        while value:
            digits = ALPHABET[value % BASE] + digits
            value //= BASE
        groups.append(digits or ALPHABET[0])
    cipher = ALPHABET[BASE].join(groups) + ALPHABET[BASE]
    return 'eval(function(h,u,n,t,e,r){r="";return r}("%s",1,"%s",%d,%d,1))' % (cipher, ALPHABET, OFFSET, BASE)


def card(ident, slug, home, away, start, league='English Premier League', api='up'):
    return ('<a id="m%s" class="gm " href="/match/%s-%s" title="x" data-ts="%d" data-id="%s" data-api="%s" data-dur="9900" data-spn="soccer"> <span class="lb">%s</span><span class="bar"></span>'
            '<span class="teams"><span class="tm h"><img class="b tl" src="https://img.example/a.png"><b>%s</b></span><span class="vs">VS</span><span class="tm a"><b>%s</b><img class="b tl"></span></span></a>'
            % (ident, ident, slug, start, ident, api, league, home, away))


def listing(start):
    return ('<div id="sched"><section class="lgs">' + card('2475612', 'chelsea-vs-liverpool', 'Chelsea', 'Liverpool', start) +
            card('2475613', 'a-vs-b', 'Brighton &amp; Hove', 'Everton', start + 7200) + card('2475614', 'old', 'Ended', 'Game', start - 9999, api='ft') + '</section></div>')


def site(playlist=PL, stream='https://cdn.example/x/live.m3u8', script='player.src({ src: "%s", type: "x" });'):
    def fetch(url, headers=None, timeout=None):
        if url.endswith('/soccer'):
            return 'https://streamseast.fans/soccer', listing(NOW - 1800)
        if '/match/2475612' in url:
            return url, '<iframe id="player" src="https://sportsembed.example/soccer/chelsea.html"></iframe><iframe id="yc" data-vid="x"></iframe><iframe src="/ads.html"></iframe>'
        if url.startswith('https://sportsembed.example/'):
            return url, '<html>%s</html>' % pack(script % stream if '%s' in script else script)
        if url == stream:
            return url, playlist
        raise OSError('unexpected ' + url)
    return fetch


GAME = {'id': 'espn:EPL:401879213', 'league': 'EPL', 'sport': 'Soccer', 'state': 'live', 'start': NOW - 1800, 'away': {'name': 'Liverpool'}, 'home': {'name': 'Chelsea'}}


class StreamsEast(unittest.TestCase):
    def setUp(self):
        o.BREAKER.state.clear()

    def test_unpack_roundtrip_and_garbage(self):
        self.assertEqual(o.unpack(pack('hello "world" ü')), 'hello "world" ü')
        self.assertEqual(o.unpack('<html>no packer</html>'), '')
        self.assertEqual(o.unpack('eval(function(h,u,n,t,e,r){}("zzz",1,"ab",0,5,1))'), '')

    def test_listing_has_start_teams_and_league_and_leaves_ended_games_out(self):
        events = o.StreamsEast().events(site(), ['soccer'])
        self.assertEqual([e['title'] for e in events], ['Chelsea vs Liverpool', 'Brighton & Hove vs Everton'])
        self.assertEqual(events[0]['start'], NOW - 1800)
        self.assertEqual(events[0]['league'], 'English Premier League')
        self.assertEqual(events[0]['ref'], 'https://streamseast.fans/match/2475612-chelsea-vs-liverpool')

    def test_live_game_gives_a_direct_verified_stream(self):
        notes = []
        found = o.find(GAME, site(), [o.StreamsEast], now=NOW, note=notes.append)
        self.assertEqual(len(found), 1)
        self.assertIn('cdn.example', found[0]['play'])
        self.assertIn('"embed":""', found[0]['play'])       # plain HLS: no proxy
        self.assertEqual(found[0]['addon'], 'Own')

    def test_not_live_yet_and_not_a_playlist_give_nothing(self):
        self.assertEqual(o.find(GAME, site(script='console.log("No stream available, player ready without source.");'), [o.StreamsEast], now=NOW), [])
        self.assertEqual(o.find(GAME, site(playlist='<html>no</html>'), [o.StreamsEast], now=NOW), [])

    def test_espn_id_matches_even_when_names_and_league_differ(self):
        odd = dict(GAME, away={'name': 'Zzz'}, home={'name': 'Qqq'}, league='OTHER')
        events = [{'title': 'Chelsea vs Liverpool', 'league': 'x', 'start': None, 'espn': '401879213', 'ref': 'r'}]
        self.assertEqual(len(o.pick(odd, events, NOW)), 1)
        self.assertEqual(o.pick(dict(odd, id='espn:EPL:1'), events, NOW), [])

    def test_a_game_asks_only_its_own_sport_page(self):
        asked = []

        def fetch(url, headers=None, timeout=None):
            asked.append(url)
            return url, ''
        o.StreamsEast().events_for(dict(GAME, league='NBA'), fetch)
        self.assertEqual(asked, ['https://streamseast.fans/nba'])
        asked.clear()
        o.StreamsEast().events_for(dict(GAME, league='XYZ', sport='Tennis'), fetch)
        self.assertEqual(asked, [])

    def test_is_in_the_default_set_and_on_by_default(self):
        self.assertIn(o.StreamsEast, o.EXTRACTORS)
        self.assertTrue(o.enabled({}))


class MoreSites(unittest.TestCase):
    def setUp(self):
        o.BREAKER.state.clear()
        o._DOMAINS[0] = None

    def test_streameast_cool_live_pill_embed_and_base64_playlist(self):
        import base64
        playlist = base64.b64encode(b'https://cdn.example/p/index.m3u8').decode()
        home = ('<li class="f1-podium--item match-card"><a href="https://streameast.cool/nba/a-b/1" class="f1-podium--link"><span class="f1-podium--rank">NBA </span>'
                '<span class="f1-podium--driver f1--xs"><span>Boston Celtics vs Miami Heat</span></span><span class="card-live-pill">LIVE</span></a></li>'
                '<li class="f1-podium--item"><a href="https://streameast.cool/nba/c-d/2"><span class="f1-podium--driver"><span>C vs D</span></span><span>4 hours from now</span></a></li>')

        def fetch(url, headers=None, timeout=None):
            if url == 'https://streameast.cool/':
                return url, home
            if url.endswith('/nba/a-b/1'):
                return url, '<iframe src="https://gooz.example/embed/9"></iframe>'
            if 'gooz.example' in url:
                return url, "var player = new Clappr.Player({ source: window.atob('%s') })" % playlist
            if url.endswith('index.m3u8'):
                return url, PL
            raise OSError(url)
        events = o.StreamEastCool().events(fetch)
        self.assertEqual([e['title'] for e in events], ['Boston Celtics vs Miami Heat'])      # only the one with the LIVE pill
        game = {'id': 'espn:NBA:1', 'league': 'NBA', 'state': 'live', 'start': NOW - 600, 'away': {'name': 'Miami Heat'}, 'home': {'name': 'Boston Celtics'}}
        found = o.find(game, fetch, [o.StreamEastCool], now=NOW)
        self.assertEqual(len(found), 1)
        self.assertIn('cdn.example', found[0]['play'])

    def test_ondemand_json_listing_signed_playlist_and_viewers(self):
        import json
        api = {'success': True, 'streams': [{'category': 'football', 'streams': [
            {'id': 'tsdb-1', 'name': 'x', 'league': 'EPL', 'starts_at': NOW - 600, 'status': 'live', 'viewers': 345,
             'teams': {'home': {'name': 'Chelsea'}, 'away': {'name': 'Liverpool'}}},
            {'id': 'ch-24', 'name': 'A 24/7 channel', 'always_live': 1, 'starts_at': 0, 'teams': {}}]}]}

        def fetch(url, headers=None, timeout=None):
            if url.endswith('/papi/api/streams'):
                return url, json.dumps(api)
            if url.endswith('/papi/extract-url/tsdb-1'):
                return url, json.dumps({'success': True, 'hlsUrl': 'https://cdn.example/live/playlist.m3u8?tk=abc&e=1'})
            if 'playlist.m3u8' in url:
                return url, PL
            raise OSError(url)
        events = o.OnDemand().events(fetch)
        self.assertEqual([e['ref'] for e in events], ['tsdb-1'])                 # the 24/7 channel is not an event
        found = o.find(GAME, fetch, [o.OnDemand], now=NOW)
        self.assertEqual(len(found), 1)
        self.assertEqual(events[0]['viewers'], 345)                              # the game's total stays on the event
        self.assertEqual(found[0]['viewers'], 0)                                 # but is not claimed as this one stream's (ISSUE-632)
        self.assertIn('tk%3Dabc', found[0]['play'].replace('=', '%3D') if 'tk=abc' in found[0]['play'] else found[0]['play'])

    def test_a_failed_site_says_which_http_answer_it_gave(self):
        import urllib.error
        notes = []

        def fetch(url, headers=None, timeout=None):
            raise urllib.error.HTTPError(url, 403, 'no', {}, None)
        self.assertEqual(o.one_extractor(o.OnDemand(), GAME, fetch, NOW, notes.append, breaker=o.Breaker()), [])
        self.assertEqual(notes, ['h: failed (HTTPError 403)'])     # the number, never the address

    def test_extractors_follow_the_resolved_address(self):
        import own_domains
        pages = {'streamseast.dad': ('streamseast.dad', listing(NOW) + 'x' * 2500)}

        def fetch(url, headers=None, timeout=None):
            host = own_domains.host_of(url)
            if host in pages:
                return 'https://%s/' % host, pages[host][1]
            raise OSError('down')
        o._DOMAINS[0] = own_domains.Domains(fetch)
        try:
            ext = o.StreamsEast()
            ext.events(fetch, ['soccer'])
            self.assertEqual(ext.BASE, 'https://streamseast.dad')                  # the known one is gone; the resolver found the new ending
        finally:
            o._DOMAINS[0] = None

    def test_streameast_ga_live_card_embed_chain_and_signed_list(self):
        home = ('<a class="m-card m-card--live m-card--hot" href="/nba/a-b/" data-mac-id="1" data-time="%d"><span class="m-card__title">Boston Celtics vs Miami Heat</span></a>'
                '<a class="m-card" href="/nba/c-d/" data-time="5"><span class="m-card__title">C vs D</span></a>') % (NOW - 600)

        def fetch(url, headers=None, timeout=None):
            if url == 'https://v2.streameast.ga/':
                return url, home
            if url.endswith('/nba/a-b/'):
                return url, '<iframe src="https://auth.example/sso-frame.php?x=1"></iframe><iframe src="https://wiki.example/strm/13.php"></iframe>'
            if url.endswith('/strm/13.php'):
                return url, '<iframe src="https://x.example/live.php?stream=F1"></iframe>'
            if 'live.php' in url:
                return url, 'const streamUrls=["https://edge.example/live3/F1/index.m3u8?st=abc\\u0026e=9"];'
            if 'index.m3u8' in url:
                return url, PL
            raise OSError(url)
        events = o.StreamEastGa().events(fetch)
        self.assertEqual([e['title'] for e in events], ['Boston Celtics vs Miami Heat'])      # only the card with the LIVE modifier
        game = {'id': 'espn:NBA:1', 'league': 'NBA', 'state': 'live', 'start': NOW - 600, 'away': {'name': 'Miami Heat'}, 'home': {'name': 'Boston Celtics'}}
        found = o.find(game, fetch, [o.StreamEastGa], now=NOW)
        self.assertEqual(len(found), 1)
        self.assertIn('st%3Dabc' if 'st%3Dabc' in found[0]['play'] else 'st=abc', found[0]['play'])

    def test_fetch_keeps_cookies_in_memory(self):
        self.assertTrue(any(h.__class__.__name__ == 'HTTPCookieProcessor' for h in o._OPENER.handlers))

    def test_kingdome_api_embed_script_playlist_goes_through_the_proxy(self):
        import json
        kick = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(NOW - 600))
        api = [{'category': 'NBA', 'matches': [{'kick': kick, 'match': 'Boston Celtics vs Miami Heat', 'url': 'https://kingdome.li/new-stream-embed/web200'}]},
               {'category': 'F1', 'matches': [{'kick': 'not a time', 'match': 'x', 'url': 'https://kingdome.li/new-stream-embed/web1'}]}]

        def fetch(url, headers=None, timeout=None):
            if url.endswith('/api/matches'):
                return url, json.dumps(api)
            if url.endswith('/new-stream-embed/web200'):
                return url, "var src=q.get('src'); if(!src){var ch=(q.get('ch')||'web200');src='https://media.example/'+ch+'?x=.m3u8';live=true}"
            if url == 'https://media.example/web200?x=.m3u8':
                return url, PL
            raise OSError(url)
        events = o.Kingdome().events(fetch)
        self.assertEqual([e['title'] for e in events], ['Boston Celtics vs Miami Heat'])
        game = {'id': 'espn:NBA:1', 'league': 'NBA', 'state': 'live', 'start': NOW - 600, 'away': {'name': 'Miami Heat'}, 'home': {'name': 'Boston Celtics'}}
        stream = o.Kingdome().streams(events[0], fetch)[0]
        self.assertEqual(stream['embed'], 'https://media.example/web200?x=.m3u8')    # the proxy re-reads this address
        self.assertTrue(o.walk(fetch, stream['embed'], stream['embed_referer'])[2].startswith('#EXTM3U'))   # and own_proxy's walk accepts a playlist address as it is
        found = o.find(game, fetch, [o.Kingdome], now=NOW)
        self.assertIn('"embed":"https://media.example/web200?x=.m3u8"', found[0]['play'])

    def test_streamfree_api_page_json_server_name_and_expiry(self):
        import json
        table = {'game1080p': {'_t': 'T1', '_ta': 'TA', '_e': NOW + 20000, '_s': 'S1', '_sa': 'SA'}}
        page = 'x\nconst _0x = %s;\nawait sfFetch("/get-stream-key/game").then(r=>r.json())' % json.dumps(table)
        api = {'count': 2, 'streams': [{'name': 'Boston Celtics vs Miami Heat', 'league': 'NBA', 'match_timestamp': NOW - 600, 'iframe': 'https://player.example/embed/nba/game1080p'},
                                       {'name': 'no time', 'iframe': 'https://player.example/embed/x/y'}]}
        keyed = {'is_external': False, 'server_name': 'externalcdn'}
        want = 'https://player.example/live-externalcdn/game1080p/index.m3u8?_t=T1&_ta=TA&_e=%d&_s=S1&_sa=SA' % (NOW + 20000)

        def fetch(url, headers=None, timeout=None):
            if url.endswith('/api/v1/streams'):
                return url, json.dumps(api)
            if url.endswith('/embed/nba/game1080p'):
                return url, page
            if url.endswith('/get-stream-key/game'):
                return url, json.dumps(keyed)
            if url == want:
                return url, PL
            raise OSError(url)
        events = o.StreamFree().events(fetch)
        self.assertEqual([e['title'] for e in events], ['Boston Celtics vs Miami Heat'])
        real_time = o.time.time
        o.time.time = lambda: NOW
        try:
            stream = o.StreamFree().streams(events[0], fetch)[0]
            self.assertEqual(stream['embed'], want)
            keyed['server_name'] = 'origin'
            with self.assertRaises(OSError) as asked:      # the page's own rule for server "origin": /live/<variant>/...
                o.StreamFree().streams(events[0], fetch)
            self.assertIn('/live/game1080p/index.m3u8?_t=T1', str(asked.exception))
            table['game1080p']['_e'] = NOW - 5
            page2 = page.replace(str(NOW + 20000), str(NOW - 5))
            self.assertEqual(o.StreamFree().streams(events[0], lambda u, h=None, t=None: (u, page2) if u.endswith('game1080p') else fetch(u, h, t)), [])    # expired parameters: not offered
        finally:
            o.time.time = real_time

    def test_livetv_live_list_webplayer_p2p_page_json_and_plain_playlist(self):
        front = ('<a class="live" href="/enx/eventinfo/1_union_berlin_hamburg/">Union Berlin &ndash; Hamburg</a>'
                 '<a class="live" href="/enx/eventinfo/1_union_berlin_hamburg/"><img></a><a href="/enx/eventinfo/2_x_y/">Not &ndash; Live</a>')
        event = '<a href="/webplayer2.php?t=tvope&amp;c=268960&amp;eid=1">play</a><a href="/webplayer2.php?t=alieztv&c=9">other</a>'
        player = '<iframe src="//emb.example/p2p/?id=268960"></iframe>'
        p2p = 'x<script>window.__p2pPlayer = {"stream":"//cdn.example/hls/streama268960/index.m3u8?cst=abc","tracker":"wss://t.example"};</script>'

        def fetch(url, headers=None, timeout=None):
            if url.endswith('/enx/'):
                return url, front
            if url.endswith('/enx/eventinfo/1_union_berlin_hamburg/'):
                return url, event
            if 'webplayer2.php?t=tvope&c=268960' in url:
                return url, player
            if url == 'https://emb.example/p2p/?id=268960':
                return url, p2p
            if url == 'https://cdn.example/hls/streama268960/index.m3u8?cst=abc':
                return url, PL
            raise OSError(url)
        events = o.LiveTV().events(fetch)
        self.assertEqual([(e['title'], e['live_only']) for e in events], [('Union Berlin vs Hamburg', True)])
        stream = o.LiveTV().streams(events[0], fetch)
        self.assertEqual(len(stream), 1)
        self.assertEqual(stream[0]['address'], 'https://cdn.example/hls/streama268960/index.m3u8?cst=abc')
        self.assertEqual(stream[0]['embed'], '')
        live = {'id': 'espn:GER.1:9', 'league': 'Bundesliga', 'state': 'live', 'start': NOW - 3000, 'away': {'name': 'Hamburg'}, 'home': {'name': 'Union Berlin'}}
        self.assertEqual(len(o.pick(live, events, now=NOW)), 1)
        self.assertEqual(o.pick(dict(live, state='pre'), events, now=NOW), [])      # a timeless listing never matches a game that is not live

    def test_png_wrapped_segment_is_recovered_by_the_existing_strip(self):
        import struct
        import zlib
        import own_segment
        ts = (b'\x47' + bytes(187)) * 20

        def chunk(kind, data):
            return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
        png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 0, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00\x00')) + chunk(b'IEND', b'') + ts
        out = own_segment._strip_png(png)
        self.assertTrue(out.endswith(ts) and out[0] == 0x47)

    def test_all_ported_sites_are_in_the_default_set(self):
        for cls in (o.StreamsCenter, o.FawaNews, o.TopSurge, o.StreamsEast, o.StreamEastCool, o.OnDemand, o.StreamEastGa, o.Kingdome, o.StreamFree, o.LiveTV):
            self.assertIn(cls, o.EXTRACTORS)


class Checker(unittest.TestCase):
    def test_table_and_live_window(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import own_sources_check as c
        self.assertTrue(c.looks_live({'start': NOW - 600}, NOW))
        self.assertFalse(c.looks_live({'start': NOW - 4 * 3600}, NOW))
        self.assertFalse(c.looks_live({'start': NOW + 3600}, NOW))
        self.assertTrue(c.looks_live({'start': None, 'live_only': True}, NOW))
        site = {'site': 'X', 'key': 'x', 'listed': 5, 'live_looking': 2, 'resolved': 1, 'playable': 1, 'note': '',
                'channels': [{'resolved': True, 'playlist_ok': True, 'bytes': 9, 'kbps': 800, 'height': 720, 'first': 1.5, 'proxy': False, 'host': 'h', 'why': '', 'ok': True}]}
        text = c.table([site], [{'name': 'dead.example', 'result': 'HTTP 302'}], 'sandbox network', '2026-12-05')
        self.assertIn('| X | 5 | 2 | 1 | 1 | 800 | 1.5 | no | - |', text)
        self.assertIn('dead.example', text)
        self.assertTrue(text.startswith(c.BEGIN) and text.endswith(c.END))
        self.assertEqual(c.median([0, 10, 30]), 20)


if __name__ == '__main__':
    unittest.main()

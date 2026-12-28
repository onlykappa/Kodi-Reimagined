"""The issuer's answer (pure-Python ChaCha20-Poly1305, protobuf, shifted ASCII) and the CrackStreams extractor built on it (owner's link list, 2026-12-05)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap', 'resources', 'lib'))
import own_sources as o  # noqa: E402
import own_taifood as t  # noqa: E402

# RFC 8439 section 2.8.2
KEY = bytes(range(0x80, 0xA0))
NONCE = bytes.fromhex('070000004041424344454647')
AAD = bytes.fromhex('50515253c0c1c2c3c4c5c6c7')
PLAIN = b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it."
CIPHER_TAG = bytes.fromhex(
    'd31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b3692ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc3ff4def08e4b7a9de576d26586cec64b6116'
    '1ae10b594f09e26a7e902ecbd0600691')


def shift(data):    # the issuer's printable-ASCII shift, the inverse of _unshift
    return bytes(((b - 0x21 - 71) % 94) + 0x21 for b in data)


def answer(plain, key='K' * 32, nonce=b'N' * 12):
    import struct
    # seal with the same primitives (decrypt of a self-made tag is not possible, so build the tag with the module's own poly1305)
    block0 = t._block(key.encode(), nonce, 0)[:32]
    body = bytearray(len(plain))
    for off in range(0, len(plain), 64):
        mask = t._block(key.encode(), nonce, off // 64 + 1)
        for i, v in enumerate(plain[off:off + 64]):
            body[off + i] = v ^ mask[i]
    mac = t._poly1305(bytes(body) + t._pad(bytes(body)) + struct.pack('<QQ', 0, len(body)), block0)
    raw = nonce + bytes(body) + mac
    payload = base64.b64encode(raw).rstrip(b'=')
    return t.field(1, shift(payload))


class Crypto(unittest.TestCase):
    def test_rfc8439_vector(self):
        self.assertEqual(t.decrypt(KEY, NONCE, CIPHER_TAG, AAD), PLAIN)

    def test_a_changed_byte_is_refused(self):
        bad = bytearray(CIPHER_TAG); bad[5] ^= 1
        with self.assertRaises(ValueError):
            t.decrypt(KEY, NONCE, bytes(bad), AAD)

    def test_the_answer_round_trips(self):
        url = 'https://bharat.indianservers.st/secure/abc/1/2/pl_x/index.m3u8'
        self.assertEqual(t.open_answer(answer(url.encode()), 'K' * 32), url)

    def test_mint_reads_the_key_from_the_header_the_answer_names(self):
        url = 'https://vishnu.indianservers.st/secure/q/index.m3u8'
        sent = []
        def post(address, data, headers):
            sent.append((address, data, headers))
            return 200, {'access-control-expose-headers': 'x-k', 'x-k': 'K' * 32}, answer(url.encode())
        self.assertEqual(t.mint('pl/2026-12-05/mun-cov', post=post), url)
        self.assertEqual(sent[0][0], t.HOST + '/fetch')
        self.assertEqual(sent[0][1], t.field(1, b'pl/2026-12-05/mun-cov'))
        self.assertIn('indians', sent[0][2])

    def test_mint_never_raises(self):
        def boom(*a): raise OSError('down')
        self.assertEqual(t.mint('x', post=boom), '')
        self.assertEqual(t.mint('x', post=lambda *a: (403, {}, b'')), '')
        self.assertEqual(t.mint('x', post=lambda *a: (200, {'access-control-expose-headers': 'k', 'k': 'K' * 32}, b'garbage')), '')
        self.assertEqual(t.mint('x', post=lambda *a: (200, {'access-control-expose-headers': 'k', 'k': 'K' * 32}, answer(b'https://a.example/x.txt'))), '')

    def test_matches_the_cryptography_library_when_present(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
        except Exception:
            self.skipTest('no cryptography here')
        sealed = ChaCha20Poly1305(KEY).encrypt(NONCE, b'a playlist address ' * 9, None)
        self.assertEqual(t.decrypt(KEY, NONCE, sealed), b'a playlist address ' * 9)


HOME = '<a class="ev ev-match is-live" href="/event/m-manchester-united-vs-coventry-city-1205" title="Manchester United vs Coventry City" data-start="1796482800"></a>' \
       '<a class="ev ev-match" href="/event/m-villarreal-vs-real-sociedad-1205" title="Villarreal vs Real Sociedad" data-start="1796500000"></a>'
EVENT = '<a class="sl-row" href="https://ftrend.st/event/m-manchester-united-vs-coventry-city-1205/main/1">Main 1</a><a href="https://evil.example/event/x/main/2">no</a>'
FEED = '<iframe src="https://trendy48.site/tai/pl/2026-12-05/mun-cov"></iframe>'
RELAY = '<script>f.src = "https://taifood-blog.asia/embed-noads/pl/2026-12-05/mun-cov";</script>'
MASTER = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=1920x1080\nv.m3u8\n'


def fetch(url, headers=None, timeout=None):
    pages = {'https://crackstreams.st/home': HOME, 'https://crackstreams.st/Soccer': HOME,
             'https://crackstreams.st/event/m-manchester-united-vs-coventry-city-1205': EVENT,
             'https://ftrend.st/event/m-manchester-united-vs-coventry-city-1205/main/1': FEED, 'https://trendy48.site/tai/pl/2026-12-05/mun-cov': RELAY,
             'https://x.indianservers.st/secure/q/index.m3u8': MASTER}
    if url in pages:
        return url, pages[url]
    raise OSError(url)


class Crack(unittest.TestCase):
    def setUp(self):
        self.real = t.mint
        t.mint = lambda ref, **k: 'https://x.indianservers.st/secure/q/index.m3u8' if ref == 'pl/2026-12-05/mun-cov' else ''

    def tearDown(self):
        t.mint = self.real

    def game(self, start=1796488500):
        return {'id': 'espn:EPL:1', 'league': 'EPL', 'sport': 'Soccer', 'state': 'live', 'away': {'name': 'Coventry City'}, 'home': {'name': 'Manchester United'}, 'start': start}

    def test_a_live_game_is_found_by_its_teams_even_when_the_site_start_is_off(self):
        out = o.find(self.game(), fetch, extractors=[o.CrackStreams], now=1796489000)
        self.assertEqual(len(out), 1)

    def test_a_game_not_on_yet_is_not_asked_for_streams(self):
        events = o.CrackStreams().events_for(self.game(), fetch)
        later = [e for e in events if 'Villarreal' in e['title']][0]
        self.assertFalse(later['live'])
        self.assertEqual(o.CrackStreams().streams(later, fetch), [])

    def test_the_source_is_an_issuer_reference_that_the_proxy_walk_re_mints(self):
        s = o.CrackStreams().streams([e for e in o.CrackStreams().events(fetch, ['home']) if e['live']][0], fetch)
        self.assertEqual(s[0]['embed'], o.TAIFOOD + 'pl/2026-12-05/mun-cov')
        self.assertEqual(s[0]['quality'], '1080p')
        found = o.walk(fetch, s[0]['embed'], s[0]['embed_referer'])
        self.assertEqual(found[0], 'https://x.indianservers.st/secure/q/index.m3u8')
        self.assertIsNone(o.walk(fetch, o.TAIFOOD + 'unknown', ''))


def rocky_card(ident, title, league, start):
    return ('<a class="event-card premium-card rv-premium-event "\n  style="--rv-home:#111;"\n  data-fav-id="%s"\n data-fav-title="%s"\n data-fav-league="%s"\n data-fav-start="%s"\n'
            ' data-sport="soccer" href="/watch/%s/x-vs-y/">card</a>' % (ident, title, league, start, ident))


FRONT = ('<body class="rv-index">' + rocky_card('4320', 'Manchester United - Coventry City', 'PREMIER LEAGUE', 1796488200) + rocky_card('4320', 'Manchester United - Coventry City', 'PREMIER LEAGUE', 1796488200) +
         rocky_card('5', 'No Time FC - Nobody', 'X', ''))
WATCH = ('<button class="rocky-source-tab active" data-source-url="/embed/alpha.php?id=4320">Alpha</button><button class="rocky-source-tab" data-source-url="/fetch/rocky.php?hd=233">Delta</button>')


class Rocky(unittest.TestCase):
    def setUp(self):
        self.issuing = True
        self.real = t.mint
        t.mint = lambda ref, **k: 'https://x.indianservers.st/secure/q/index.m3u8' if ref == 'pl/2026-12-05/mun-cov' and self.issuing else ''

    def tearDown(self):
        t.mint = self.real

    def fetch(self, url, headers=None, timeout=None):
        pages = {'https://rockyvideo.st/': FRONT, 'https://rockyvideo.st/watch/4320/x-vs-y/': WATCH,
                 'https://rockyvideo.st/embed/alpha.php?id=4320': '<iframe\n src="https://streamer.st/embed/pl/2026-12-05/mun-cov" allowfullscreen></iframe>',
                 'https://rockyvideo.st/fetch/rocky.php?hd=233': '<iframe src="https://relay.example/p.php?stream=x"></iframe>', 'https://relay.example/p.php?stream=x': '<b>nothing here</b>'}
        if url in pages:
            return url, pages[url]
        if url == 'https://x.indianservers.st/secure/q/index.m3u8':
            return url, MASTER
        raise OSError(url)

    def test_only_timed_games_are_listed(self):
        self.assertEqual([(e['title'], e['ref']) for e in o.RockyLive().events(self.fetch)],
                         [('Manchester United vs Coventry City', 'https://rockyvideo.st/watch/4320/x-vs-y/')])

    def test_a_live_game_gets_a_minted_source_the_proxy_can_re_mint(self):
        game = {'id': 'espn:EPL:1', 'league': 'EPL', 'sport': 'Soccer', 'state': 'live', 'away': {'name': 'Coventry City'}, 'home': {'name': 'Manchester United'}, 'start': 1796488500}
        out = o.find(game, self.fetch, extractors=[o.RockyLive], now=1796489000)
        self.assertEqual(len(out), 1)

    def test_a_refusal_from_the_issuer_means_no_source(self):
        self.issuing = False
        self.assertEqual(o.RockyLive().streams({'ref': 'https://rockyvideo.st/watch/4320/x-vs-y/'}, self.fetch), [])

    def test_the_source_is_minted_again_by_the_proxy(self):
        stream = o.RockyLive().streams({'ref': 'https://rockyvideo.st/watch/4320/x-vs-y/'}, self.fetch)
        self.assertEqual([x['embed'] for x in stream], [o.TAIFOOD + 'pl/2026-12-05/mun-cov'])
        self.assertEqual(stream[0]['quality'], '1080p')


class Issuer(unittest.TestCase):
    def test_a_reference_is_read_from_the_present_and_the_old_host_only(self):
        for host in ('streamer.st', 'taifood-blog.asia'):
            self.assertEqual(t.ref_of('https://%s/embed/nhl/2026-12-28/a-b' % host), 'nhl/2026-12-28/a-b')
            self.assertEqual(t.ref_of('https://%s/embed-noads/nhl/2026-12-28/a-b/' % host), 'nhl/2026-12-28/a-b')
        self.assertEqual(t.ref_of('https://streamer.st.evil.example/embed/x'), '')
        self.assertEqual(t.ref_of('https://streamer.st/about'), '')


REED = [{'title': 'Manchester United vs. Coventry City', 'date': 1796488200000, 'league_name': 'English Premier League', 'category': 'football',
         'sources': [{'embedUrl': 'https://taifood-blog.asia/embed/pl/2026-12-05/mun-cov', 'name': 'HD | Stan Sport'},
                     {'embedUrl': 'https://watchthematch.online/embed/abc', 'name': 'Alpha'}]},
        {'title': 'No Issuer FC vs Other FC', 'date': 1796488200000, 'sources': [{'embedUrl': 'https://watchthematch.online/embed/x'}]}]


class Reed(unittest.TestCase):
    def setUp(self):
        self.real = t.mint
        t.mint = lambda ref, **k: 'https://x.indianservers.st/secure/q/index.m3u8' if ref == 'pl/2026-12-05/mun-cov' else ''

    def tearDown(self):
        t.mint = self.real

    def fetch(self, url, headers=None, timeout=None):
        import json
        if url.endswith('/api/matches/live'):
            return url, json.dumps(REED)
        if url == 'https://x.indianservers.st/secure/q/index.m3u8':
            return url, MASTER
        raise OSError(url)

    def test_only_issuer_sources_are_kept(self):
        ev = o.ReedStreams().events(self.fetch)
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]['ref'], [('pl/2026-12-05/mun-cov', 'HD | Stan Sport')])
        self.assertEqual(ev[0]['start'], 1796488200)

    def test_a_live_game_gets_a_re_mintable_source(self):
        game = {'id': 'espn:EPL:1', 'league': 'EPL', 'sport': 'Soccer', 'state': 'live', 'away': {'name': 'Coventry City'}, 'home': {'name': 'Manchester United'}, 'start': 1796488500}
        out = o.find(game, self.fetch, extractors=[o.ReedStreams], now=1796489000)
        self.assertEqual(len(out), 1)


if __name__ == '__main__':
    unittest.main()

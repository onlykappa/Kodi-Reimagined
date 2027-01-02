"""Settings > Providers data (own_providers): the list is the real scraper list, a check stores what really came back, the switch changes what a search asks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, unittest, urllib.error
import shared_files
sys.path.insert(0, str(shared_files.LIB))
import own_providers as p
import own_sources as o

NOW = 1_800_000_000


class Fake:
    def __init__(self, key, events=None, streams=None, error=None, stream_error=None):
        self.key, self._e, self._s, self._err, self._serr = key, events, streams, error, stream_error

    def events(self, fetch):
        if self._err:
            raise self._err
        return self._e

    def streams(self, event, fetch):
        if self._serr:
            raise self._serr
        return self._s


def live(n=1):
    return [{'title': 'A v B', 'league': 'NBA', 'start': NOW - 600, 'ref': str(i)} for i in range(n)]


class Providers(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_the_list_is_the_real_scraper_list(self):
        listed = p.rows([e() for e in o.EXTRACTORS], self.dir)
        self.assertEqual([r['key'] for r in listed], [e.key for e in o.EXTRACTORS])
        self.assertTrue(all(r['state'] == 'unchecked' and not r['record'].get('at') for r in listed))
        self.assertEqual(p.totals(listed)['unchecked'], len(o.EXTRACTORS))
        self.assertTrue(all(e.key in p.NAMES for e in o.EXTRACTORS), 'a scraper has no display name')

    def test_a_check_that_found_streams_is_working(self):
        r = p.check(Fake('x', live(3), [{'address': 'a'}]), None, now=NOW)
        self.assertEqual((r['state'], r['listed'], r['on'], r['tried'], r['playable']), ('working', 3, 3, 1, 1))     # stops at the first that works
        self.assertEqual(r['leagues'], ['NBA'])

    def test_nothing_on_now_is_not_called_working(self):
        r = p.check(Fake('x', [{'title': 't', 'league': 'NFL', 'start': NOW + 7200}], [{'address': 'a'}]), None, now=NOW)
        self.assertEqual((r['state'], r['tried'], r['playable']), ('listing', 0, 0))
        listed = [{'key': 'x', 'name': 'X', 'off': False, 'state': 'listing', 'check': 'listing', 'record': r}]
        self.assertEqual((p.totals(listed)['working'], p.totals(listed)['listing']), (0, 1))

    def test_a_listing_with_no_start_times_is_tried_not_guessed(self):
        r = p.check(Fake('x', [{'title': 't', 'league': 'NFL', 'start': None}, {'title': 'u', 'league': 'NBA', 'start': None}], [{'address': 'a'}]), None, now=NOW)
        self.assertEqual((r['state'], r['tried'], r['playable'], r['dated']), ('working', 1, 1, False))

    def test_games_on_but_no_stream_needs_a_look(self):
        r = p.check(Fake('x', live(2), []), None, now=NOW)
        self.assertEqual((r['state'], r['tried'], r['playable']), ('broken', 2, 0))

    def test_a_game_that_may_not_be_on_proves_nothing_against_the_site(self):
        for name, event in (('starts in ten minutes', {'start': NOW + 600}), ('has just begun', {'start': NOW - 60}), ('began over three hours ago', {'start': NOW - 3 * 3600}),
                            ('no start time', {'start': None})):
            r = p.check(Fake('x', [dict(event, title='A v B', league='NBA')], []), None, now=NOW)
            self.assertEqual((r['state'], r.get('verdict') or '', r['tried']), ('listing', '', 1), name)      # "No games", not a red "Failed"
        r = p.check(Fake('x', [{'title': 'A v B', 'start': None, 'live_only': True}], []), None, now=NOW)
        self.assertEqual(r['state'], 'broken')      # a site that lists only what is on

    def test_the_games_surely_on_are_tried_first(self):
        asked = []
        class Spy(Fake):
            def streams(self, event, fetch):
                asked.append(event['ref'])
                return []
        soon = [{'title': 'A v B', 'start': NOW + 600, 'ref': 'soon%d' % n} for n in range(3)]
        r = p.check(Spy('x', soon + [{'title': 'C v D', 'start': NOW - 1800, 'ref': 'on'}], []), None, now=NOW)
        self.assertEqual((asked[0], len(asked), r['state']), ('on', 3, 'broken'))

    def test_nothing_found_takes_three_tries_and_the_page_says_how_many(self):
        for listed, tried, said in ((5, 3, 'any of the 3 tried'), (3, 3, 'any of the 3 tried'), (2, 2, 'Only 2 games'), (1, 1, 'Only one game')):
            r = p.check(Fake('x', live(listed), []), None, now=NOW)
            self.assertEqual((r['state'], r['tried']), ('broken', tried))
            self.assertIn(said, r['reason'])

    def test_a_refusal_or_no_connection_ends_the_check_at_once(self):
        refusal = urllib.error.HTTPError('https://x', 429, 'slow down', {}, None)
        for error, state in ((refusal, 'blocked'), (urllib.error.URLError('down'), 'failed'), (TimeoutError(), 'failed')):
            r = p.check(Fake('x', live(5), stream_error=error), None, now=NOW)
            self.assertEqual((r['state'], r['tried']), (state, 1))

        class Swallows(Fake):                             # the real sites catch errors on the way to a stream
            def streams(self, event, fetch):
                try:
                    fetch('https://x')
                except Exception:
                    pass
                return []
        def fail(error):
            def fetch(url, headers=None):
                raise error
            return fetch
        r = p.check(Swallows('x', live(5)), fail(refusal), now=NOW)
        self.assertEqual((r['state'], r['tried'], r['http']), ('blocked', 1, 429))
        r = p.check(Swallows('x', live(5)), fail(urllib.error.URLError('down')), now=NOW)
        self.assertEqual((r['state'], r['tried']), ('failed', 1))

    def test_stop_and_the_time_limit_start_no_further_try(self):
        r = p.check(Fake('x', live(5), []), None, now=NOW, stop=iter([False, True]).__next__)
        self.assertEqual((r['kind'], r['tried']), ('canceled', 1))
        ticks = iter(range(0, 1000, p.LIMIT))
        r = p.check(Fake('x', live(5), []), None, now=NOW, clock=lambda: next(ticks))
        self.assertEqual((r['state'], r['kind'], r['tried']), ('failed', 'time-limit', 1))

    def test_a_refused_listing_is_blocked_with_the_http_number(self):
        err = urllib.error.HTTPError('https://x', 403, 'no', {}, None)
        r = p.check(Fake('x', error=err), None, now=NOW)
        self.assertEqual((r['state'], r['http']), ('blocked', 403))
        self.assertIn('HTTP 403', r['reason'])

    def test_a_listing_that_cannot_be_read_is_failed_not_blocked(self):
        r = p.check(Fake('x', error=ValueError('bad')), None, now=NOW)
        self.assertEqual(r['state'], 'failed')
        self.assertNotIn('ValueError', r['reason'])

    def test_a_check_never_raises(self):
        self.assertEqual(p.check(Fake('x', events=None, error=RuntimeError('x')), None, now=NOW)['state'], 'failed')

    def test_a_stored_check_and_the_switch_persist(self):
        r = p.check(Fake('x', live(1), [{'address': 'a'}]), None, now=NOW)
        data = p.load(self.dir); data['x'] = r; p.save(self.dir, data)
        p.set_off(self.dir, 'x', True)
        again = p.load(self.dir)['x']
        self.assertTrue(again['off'] and again['state'] == 'working')
        listed = p.rows([Fake('x')], self.dir)
        self.assertEqual((listed[0]['state'], listed[0]['check']), ('off', 'working'))
        self.assertEqual(p.totals(listed), {'all': 1, 'working': 0, 'listing': 0, 'attention': 0, 'unchecked': 0, 'off': 1})
        self.assertEqual(p.off_keys(self.dir), {'x'})
        p.set_off(self.dir, 'x', False)
        self.assertEqual(p.off_keys(self.dir), set())

    def test_search_does_not_ask_a_scraper_that_is_off(self):
        asked = []

        class Spy(Fake):
            def events(self, fetch):
                asked.append(self.key); return []

        keys = p.off_keys
        try:
            p.off_keys = lambda profile=None: {'off'}
            o.find({'id': 1, 'state': 'live', 'start': NOW, 'league': 'NBA', 'home': 'A', 'away': 'B'}, lambda *a: ('', ''), extractors=[Spy('on'), Spy('off')], now=NOW)
            self.assertEqual(sorted(asked), ['off', 'on'], 'an explicit extractor list is the caller\'s choice')
            asked.clear()
            saved = o.EXTRACTORS
            o.EXTRACTORS = (type('On', (Spy,), {'key': 'on', '__init__': lambda self: Spy.__init__(self, 'on')}),
                            type('Off', (Spy,), {'key': 'off', '__init__': lambda self: Spy.__init__(self, 'off')}))
            try:
                o.find({'id': 1, 'state': 'live', 'start': NOW, 'league': 'NBA', 'home': 'A', 'away': 'B'}, lambda *a: ('', ''), now=NOW)
            finally:
                o.EXTRACTORS = saved
            self.assertEqual(asked, ['on'])
        finally:
            p.off_keys = keys

    def test_a_broken_store_means_nothing_is_off(self):
        os.makedirs(os.path.dirname(p.path(self.dir)))
        open(p.path(self.dir), 'w').write('{not json')
        self.assertEqual(p.off_keys(self.dir), set())


if __name__ == '__main__':
    unittest.main()

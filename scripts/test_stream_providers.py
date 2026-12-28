"""Settings > Providers > Streaming & downloads (stream_providers.py and its page rows): the list is the real adapter list, the switch changes what a search asks,
a check stores only what came back."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, time, unittest
ROOT = os.path.join(os.path.dirname(__file__), '..', 'migration', 'bundled-bootstrap')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
import independent_sites as s
import providers_page as pp
import stream_providers as sp
import torrent_gate  # noqa: E402
torrent_gate.needed = lambda profile=None: False      # these tests are about the records, on fake pages; the torrent gate has its own tests (test_torrent_gate.py)

NOW = time.time()


class Fake:
    name = 'fake'
    def __init__(self, text='', error=None):
        self.text, self.error = text, error
    def applies(self, request):
        return True
    def plan(self, request):
        return ['http://x/1']
    def parse(self, text, request):
        return [{'name': 'Heat 1995 1080p', 'torrent_hash': 'a' * 40, 'seeders': 9, 'size': 2 * 1024 ** 3, 'title': 'Heat 1995 1080p'}] if text else []


class Listing(unittest.TestCase):
    def test_every_real_provider_is_listed_once_under_one_group(self):
        keys = [k for _, g in sp.groups() for k in g]
        self.assertEqual(sorted(keys), sorted(s.SITES))
        self.assertEqual(len(keys), 22)
        self.assertEqual([h for h, _ in sp.groups()], ['Search services', 'Sites', 'Only some titles'])

    def test_nothing_checked_claims_nothing(self):
        rows = sp.rows(tempfile.mkdtemp())
        self.assertEqual(sp.totals(rows), {'all': 22, 'working': 0, 'attention': 0, 'unchecked': 20, 'off': 2, 'listing': 0})
        self.assertTrue(all(r['state'] == 'unchecked' for r in rows if not r['off']))

    def test_off_is_stored_and_the_search_skips_it(self):
        folder = tempfile.mkdtemp()
        sp.set_off(folder, 'yts', True)
        self.assertEqual(sp.off_keys(folder), {'yts', 'kick4ss', 'torrentdownload'})
        self.assertEqual(sp.totals(sp.rows(folder))['off'], 3)
        sp.set_off(folder, 'yts', False)
        self.assertEqual(sp.off_keys(folder), {'kick4ss', 'torrentdownload'})   # refused or slow on the phone: off until switched on
        sp.set_off(folder, 'kick4ss', False)
        self.assertEqual(sp.off_keys(folder), {'torrentdownload'})            # the owner's own switch wins
        self.assertEqual(sp.off_keys(''), set())

    def test_search_all_leaves_a_switched_off_provider_alone(self):
        asked = []
        orig = sp.off_keys
        sp.off_keys = lambda profile=None: {'apibay'}
        try:
            fetch = lambda url, timeout: asked.append(url) or ''
            s.search_all({'type': 'movie', 'title': 'Heat', 'year': '1995', 'imdb': 'tt0113277', 'tmdb': '949'}, fetch=fetch, timeout=2)
        finally:
            sp.off_keys = orig
        self.assertFalse([u for u in asked if 'apibay' in u])


class Checking(unittest.TestCase):
    def test_a_check_that_found_sources_is_working(self):
        record = sp.check(Fake('x'), lambda url, timeout: 'x', now=NOW)
        self.assertEqual((record['state'], record['found']), ('working', 1))

    def test_a_check_that_found_nothing_is_broken_not_working(self):
        record = sp.check(Fake(''), lambda url, timeout: '', now=NOW)
        self.assertEqual((record['state'], record['found']), ('broken', 0))

    def test_a_refusal_is_blocked_and_never_raises(self):
        class Refused(Exception):
            code = 403
        def fetch(url, timeout):
            raise Refused()
        record = sp.check(Fake('x'), fetch, now=NOW)
        self.assertEqual((record['state'], record['http']), ('blocked', 403))


class Rows(unittest.TestCase):
    def test_headings_and_rounded_ends_per_group(self):
        folder = tempfile.mkdtemp()
        props = pp.list_properties(sp.rows(folder), NOW, {'running': '', 'doing': {}}, 'streaming')
        self.assertEqual(props['tab'], 'streaming')
        self.assertEqual(props['prov.1.head'], 'SEARCH SERVICES \u00b7 9')
        self.assertEqual(props['prov.2.pos'], 'first')
        self.assertEqual(props['prov.10.pos'], 'last')
        self.assertEqual(props['prov.11.head'], 'SITES \u00b7 10')
        self.assertEqual(props['prov.22.head'], 'ONLY SOME TITLES \u00b7 3')
        self.assertEqual(props['prov.23.name'], 'YTS')
        self.assertEqual(props['prov.25.pos'], 'last')
        self.assertEqual(props['prov.26.name'], '')
        self.assertEqual(props['n.total'], '22')
        self.assertEqual(props['prov.2.sub'], 'Not checked yet')

    def test_sports_tab_still_lists_the_sports_providers(self):
        import own_providers as op, own_sources as o
        props = pp.list_properties(op.rows([e() for e in o.EXTRACTORS], tempfile.mkdtemp()), NOW, {'running': '', 'doing': {}}, 'sports')
        self.assertEqual(props['tab'], 'sports')
        self.assertEqual(props['prov.1.head'], '')
        self.assertEqual(props['n.total'], str(len(o.EXTRACTORS)))

    def test_detail_says_only_what_was_found(self):
        folder = tempfile.mkdtemp()
        row = sp.rows(folder)[0]
        props = pp.stream_detail_properties(row, NOW, {'running': ''}, row['key'])
        self.assertEqual(props['switch.label'], 'Use for streaming')
        self.assertEqual(props['facts'], '')
        self.assertIn('Not checked yet', props['note'])


class Xml(unittest.TestCase):
    def test_the_window_has_both_tabs_and_headings(self):
        import settings_page
        text = open(os.path.join(ROOT, 'resources', 'lib', 'settings_page.py')).read()
        for needle in ("'Streaming & downloads'", "base=9101", 'prov.%d.head', 'P(\'switch.label\')', "P('list.title')"):
            self.assertIn(needle, text)


if __name__ == '__main__':
    unittest.main()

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
        self.assertEqual(len(keys), 33)
        self.assertEqual([h for h, _ in sp.groups()], ['Search services', 'Sites', 'Only some titles'])

    def test_nothing_checked_claims_nothing(self):
        folder = tempfile.mkdtemp()
        rows = sp.rows(folder)
        self.assertEqual(sp.totals(rows), {'all': 33, 'working': 0, 'attention': 1, 'unchecked': 32, 'off': 0, 'listing': 0})
        self.assertEqual([(r['key'], r['state']) for r in rows if r['state'] != 'unchecked'], [('mediafusion', 'setup')])

    def test_every_provider_starts_on_and_the_owners_switch_stays(self):
        folder = tempfile.mkdtemp()
        self.assertEqual((sp.DEFAULT_OFF, sp.off_keys(folder), sp.off_keys('')), ((), set(), set()))
        sp.set_off(folder, 'yts', True)
        sp.set_off(folder, 'kick4ss', False)
        self.assertEqual((sp.off_keys(folder), sp.totals(sp.rows(folder))['off']), ({'yts'}, 1))
        sp.set_off(folder, 'yts', False)
        self.assertEqual(sp.off_keys(folder), set())

    def test_mediafusion_without_setup_says_so_and_sends_nothing(self):
        import provider_addresses, provider_pack14
        adapter = next(a for a in s.SIMPLE if a.name == 'mediafusion')
        record = sp.check(adapter, lambda url, timeout: self.fail('sent %s' % url), now=NOW)
        self.assertEqual(record['kind'], 'account-required')
        folder = tempfile.mkdtemp()
        row = next(r for r in sp.rows(folder) if r['key'] == 'mediafusion')
        self.assertEqual((pp.stream_line(row, NOW), pp.LABELS[row['state']]), ('Needs setup', 'Needs setup'))
        provider_addresses.configure(folder, 'abc123')
        self.assertEqual(next(r for r in sp.rows(folder) if r['key'] == 'mediafusion')['state'], 'unchecked')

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

    def test_an_empty_valid_answer_is_coverage_not_a_broken_reader(self):
        record = sp.check(Fake(''), lambda url, timeout: '', now=NOW)
        self.assertEqual((record['state'], record['found']), ('unmatched', 0))
        self.assertEqual(record['result'], 'Works but had no test title')

    def test_a_refusal_is_blocked_and_never_raises(self):
        class Refused(Exception):
            code = 403
        def fetch(url, timeout):
            raise Refused()
        record = sp.check(Fake('x'), fetch, now=NOW)
        self.assertEqual((record['state'], record['http']), ('blocked', 403))


class AnimeSample(unittest.TestCase):
    def test_a_provider_of_anime_only_is_tried_with_the_anime_sample(self):
        anime = [a for a in s.SIMPLE if sp.COVERS.get(a.name) == 'Anime only']
        self.assertEqual(sorted(a.name for a in anime), sorted(k for k, v in sp.COVERS.items() if v == 'Anime only'))
        for adapter in anime:                               # all of them search by title, so all can use it (Nyaa was given Breaking Bad and looked broken)
            label, request = sp.sample_for(adapter)
            self.assertEqual((label, request['title']), ('anime', 'Solo Leveling'), adapter.name)

    def test_one_that_cannot_use_it_is_not_handed_another_title(self):
        class NeedsAnId(Fake):
            name = 'nyaa'
            def applies(self, request):
                return bool(request.get('imdb'))            # the anime sample has none
        record = sp.check(NeedsAnId(), lambda url, timeout: self.fail('nothing to ask'), now=NOW)
        self.assertEqual((record['sample'], record['reason'], record['found']), ('', 'Nothing to try it with.', 0))
        self.assertNotEqual(record['state'], 'broken')


class ThreeTries(unittest.TestCase):
    def run_check(self, answers, **more):
        titles = []
        class Site(Fake):
            def plan(self, request):
                titles.append(request['title'])
                return ['http://x/1']
            def parse(self, text, request):
                answer = answers[len(titles) - 1]
                if isinstance(answer, Exception):
                    raise answer
                return Fake.parse(self, answer, request) if answer else []
        return sp.check(Site('x'), lambda url, timeout: 'x', now=NOW, **more), titles

    def test_the_first_title_that_matches_ends_it(self):
        record, titles = self.run_check(['x'])
        self.assertEqual((record['state'], titles, record['tried']), ('working', ['Heat'], 1))

    def test_three_empty_valid_answers_do_not_establish_a_failure(self):
        record, titles = self.run_check(['', '', ''])
        self.assertEqual((record['state'], record['tried'], titles), ('unmatched', 3, ['Heat', 'The Matrix', 'Inception']))
        self.assertEqual(record['result'], 'Works but had no test title')

    def test_a_later_title_that_matches_names_that_title(self):
        other = [{'name': 'The Matrix 1999 1080p', 'torrent_hash': 'b' * 40, 'seeders': 9, 'size': 2 * 1024 ** 3, 'title': 'The Matrix 1999 1080p'}]
        class Site(Fake):
            def parse(self, text, request):
                return other if request['title'] == 'The Matrix' else []
        record = sp.check(Site('x'), lambda url, timeout: 'x', now=NOW)
        self.assertEqual((record['state'], record['test_title'], record['tried']), ('working', 'The Matrix', 2))

    def test_refused_is_one_try_and_stop_ends_it(self):
        class Refused(Exception):
            code = 403
        def fetch(url, timeout):
            raise Refused()
        record = sp.check(Fake('x'), fetch, now=NOW)
        self.assertEqual((record['state'], record['tried']), ('blocked', 1))
        stopped = []
        record, titles = self.run_check(['', '', ''], cancel=lambda: bool(stopped) or stopped.append(1))
        self.assertEqual(len(titles), 0)  # Stop is checked before the first request as well

    def test_the_time_limit_is_for_the_whole_check(self):
        import independent_search
        ticks = iter([0, 0, 0, 0] + [independent_search.TOTAL_SECONDS + 1] * 50)
        record, titles = self.run_check(['', '', ''], clock=lambda: next(ticks))
        self.assertNotEqual(record['state'], 'broken')
        self.assertLess(len(titles), 3)


class Rows(unittest.TestCase):
    def test_headings_and_rounded_ends_per_group(self):
        folder = tempfile.mkdtemp()
        props = pp.list_properties(sp.rows(folder), NOW, {'running': '', 'doing': {}}, 'streaming')
        self.assertEqual(props['tab'], 'streaming')
        self.assertEqual(props['prov.1.head'], 'SEARCH SERVICES \u00b7 10')
        self.assertEqual(props['prov.2.pos'], 'first')
        self.assertEqual(props['prov.11.pos'], 'last')
        self.assertEqual(props['prov.12.head'], 'SITES \u00b7 14')
        self.assertEqual(props['prov.27.head'], 'ONLY SOME TITLES \u00b7 9')
        self.assertEqual(props['prov.28.name'], 'YTS')
        self.assertEqual(props['prov.36.pos'], 'last')
        self.assertEqual(props['n.total'], '33')
        self.assertEqual((props['prov.2.sub'], props['prov.3.sub']), ('Needs setup', 'Not checked yet'))     # the one that needs a look comes first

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

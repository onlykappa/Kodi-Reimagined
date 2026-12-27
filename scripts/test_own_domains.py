"""own_domains: the live address of a sports site, found by content, with moves, parked pages, other endings, caching and a polite cap."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import own_domains as d  # noqa: E402

PAGE = '<html>' + 'x' * 3000 + '<a class="event-card" href="/event/1-a-vs-b">a</a></html>'
TINY = '<html>parked</html>'


def world(pages, calls=None):
    """pages: host -> (final host, body); a host not listed raises like an unreachable site."""
    def fetch(url, headers=None, timeout=None):
        host = d.host_of(url)
        if calls is not None:
            calls.append(host)
        if host not in pages:
            raise OSError('unreachable')
        final, body = pages[host]
        return 'https://%s/' % final, body
    return fetch


def sites(**kw):
    base = {'known': ['old.st', 'alt.to'], 'brands': ['brand'], 'check': d.has('event-card'), 'classes': ['BrandExt']}
    base.update(kw)
    return {'brand': base}


class Domains(unittest.TestCase):
    def test_owner_address_first_and_cached_for_a_day(self):
        calls, now = [], [1000.0]
        r = d.Domains(world({'old.st': ('old.st', PAGE)}, calls), clock=lambda: now[0], sites=sites())
        self.assertEqual(r.resolve('brand'), 'old.st')
        n = len(calls)
        self.assertEqual(r.resolve('brand'), 'old.st')
        self.assertEqual(len(calls), n)                 # cache hit: nothing contacted
        now[0] += d.DAY + 1
        r.resolve('brand')
        self.assertGreater(len(calls), n)

    def test_redirect_to_a_new_address_is_followed_remembered_and_logged(self):
        r = d.Domains(world({'old.st': ('new.dad', PAGE)}), clock=lambda: 1_800_000_000.0, sites=sites())
        self.assertEqual(r.resolve('brand'), 'new.dad')
        self.assertEqual(r.state['changes'], [['brand', 'old.st', 'new.dad', '2027-01-15']])
        self.assertEqual(r.export_domains_json()['BrandExt'][0], 'new.dad')

    def test_parked_and_tiny_pages_are_not_the_site(self):
        pages = {'old.st': ('ww17.old.st', PAGE), 'alt.to': ('alt.to', TINY), 'brand.ws': ('brand.ws', PAGE)}
        r = d.Domains(world(pages), sites=sites())
        self.assertEqual(r.resolve('brand'), 'brand.ws')    # the same brand on another ending

    def test_a_200_without_the_markers_is_not_accepted(self):
        r = d.Domains(world({'old.st': ('old.st', '<html>' + 'y' * 5000 + '</html>')}), sites=sites())
        self.assertEqual(r.resolve('brand'), '')

    def test_polite_cap_and_failures_are_remembered(self):
        calls = []
        r = d.Domains(world({}, calls), sites=sites(), max_try=5, clock=lambda: 50.0)
        self.assertEqual(r.resolve('brand'), '')
        self.assertLessEqual(len(calls), 5)
        first, n = set(calls), len(calls)
        r.resolve('brand')                              # same hours: the failed ones are skipped, the next few are tried
        self.assertFalse(first & set(calls[n:]))
        self.assertLessEqual(len(calls) - n, 5)

    def test_state_is_persisted_through_the_injected_store(self):
        store = {}
        r = d.Domains(world({'old.st': ('old.st', PAGE)}), state=(lambda: dict(store), lambda s: store.update(s)), sites=sites())
        r.resolve('brand')
        self.assertIn('brand', store['good'])
        again = d.Domains(world({}), state=(lambda: dict(store), lambda s: store.update(s)), sites=sites(), clock=lambda: r.clock())
        self.assertEqual(again.resolve('brand'), 'old.st')

    def test_forget_and_discover_hook(self):
        r = d.Domains(world({'found.net': ('found.net', PAGE)}), sites=sites(), discover=lambda brand: ['found.net'])
        self.assertEqual(r.resolve('brand'), 'found.net')
        r.forget('brand')
        self.assertNotIn('brand', r.state['good'])

    def test_real_site_table_is_well_formed(self):
        for name, spec in d.SITES.items():
            self.assertTrue(spec['known'] and spec['brands'] and callable(spec['check']), name)
            self.assertFalse(spec['check']('<html></html>'), name)


    def test_status_page_gives_the_current_address(self):
        status = '<p>Current: <a href="https://roxiestreams.new">roxiestreams.new</a> and roxiestreams.su</p>'
        pages = {'roxiestreams.cc': ('roxiestreams.cc', status), 'roxiestreams.new': ('roxiestreams.new', '<html>' + 'x' * 3000 + ' roxie </html>')}
        spec = {'roxie': {'known': ['gone.example'], 'brands': ['roxiestreams'], 'check': d.has('roxie'), 'classes': [], 'status_page': 'https://roxiestreams.cc/'}}
        r = d.Domains(world(pages), sites=spec)
        self.assertEqual(d.addresses_on(status, 'roxiestreams'), ['roxiestreams.new', 'roxiestreams.su'])
        self.assertEqual(r.resolve('roxie'), 'roxiestreams.new')


if __name__ == '__main__':
    unittest.main()

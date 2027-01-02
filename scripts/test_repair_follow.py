"""Repair system part 1 (1.4): a site that moves is followed, by all three kinds of provider, and a new address is used only after a real check through our own reader."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, time, unittest
from unittest import mock
import shared_files
ROOT = str(shared_files.BOOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
import check_verdict as v
import hosted_providers as hp
import hosted_sources as hs
import independent_sites
import own_domains
import own_providers as op
import own_sources
import provider_address_search as search
import provider_addresses
import provider_checks
import provider_repair
import source_contract as contract
import stream_providers as sp
import torrent_gate

HASH = 'a' * 40


class Folders(unittest.TestCase):
    """The profile root and the app's data folder inside it, apart."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)      # a page's own thread may still write its note
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        self.data = os.path.join(self.root, 'addon_data', 'service.kodi.ios.bootstrap')
        os.makedirs(self.data)
        gate = mock.patch.object(torrent_gate, 'needed', return_value=False)
        gate.start()
        self.addCleanup(gate.stop)


class Follow(Folders):
    def adapter(self, name='limetorrents'):
        real = next(a for a in independent_sites.SIMPLE + (independent_sites.Leet(),) if a.name == name)

        class Reader:
            # This fixture exercises repair from the historical origin, even
            # when production already contains its newly proven replacement.
            host = 'https://www.limetorrents.lol' if name == 'limetorrents' else real.host

            def applies(self, request):
                return True

            def plan(self, request):
                return [self.host + '/search/x/']

            def parse(self, text, request):
                if text != 'list':
                    raise ValueError('layout changed')
                return [{'name': 'Heat 1995 1080p BluRay', 'torrent_hash': HASH, 'seeders': 9, 'size': 2 * 1024 ** 3}]
        Reader.name = name
        return Reader()

    def repair(self, answers, name='limetorrents', known=('https://www.limetorrents.lol',)):
        """answers: host -> (host it lands on, text) or an exception."""
        self.asked = []

        def public(url, timeout):
            host = url.split('/')[2]
            self.asked.append(host)
            if url == search.PUBLISHER:
                return url, '{"trackers": {}}'
            answer = answers.get(host, OSError('no such site'))
            if isinstance(answer, Exception):
                raise answer
            return url.replace(host, answer[0], 1), answer[1]
        import provider_upstreams
        inventory = provider_upstreams.inventory()
        if name == 'limetorrents':
            inventory[name] = dict(inventory[name], origins=known)
        with mock.patch.object(provider_addresses, 'public_fetch', side_effect=public), \
                mock.patch.object(provider_upstreams, 'inventory', return_value=inventory):
            return provider_addresses.repair(self.root, name, self.adapter(name))

    def test_where_the_old_address_sends_us_on_is_tried_and_kept(self):
        result = self.repair({'www.limetorrents.lol': ('www.limetorrents.one', 'list'), 'www.limetorrents.one': ('www.limetorrents.one', 'list')})
        self.assertEqual((result['status'], result['origin'], result['evidence']), ('new-address-found', 'https://www.limetorrents.one', 'redirect'))
        self.assertTrue(result['applied'])
        self.assertEqual(provider_addresses.origins('limetorrents', self.root, ('https://www.limetorrents.lol',))[0], 'https://www.limetorrents.one')
        self.assertNotIn(search.PUBLISHER.split('/')[2], self.asked)      # found without the list
        self.assertTrue(os.path.isfile(os.path.join(self.data, provider_addresses.FILE)))

    def test_an_address_already_in_the_app_needs_no_repair(self):
        result = self.repair({'www.limetorrents.lol': ('www.limetorrents.fun', 'list'), 'www.limetorrents.fun': ('www.limetorrents.fun', 'list')},
                             known=('https://www.limetorrents.lol', 'https://www.limetorrents.fun'))
        self.assertEqual((result['status'], result['origin'], result['evidence']), ('known-working', 'https://www.limetorrents.fun', 'code'))
        self.assertFalse(os.path.isfile(os.path.join(self.data, provider_addresses.FILE)))      # nothing to remember: the app tries it by itself
        self.assertNotIn(search.PUBLISHER.split('/')[2], self.asked)

    def test_it_may_be_sent_on_twice(self):
        result = self.repair({'www.limetorrents.lol': ('limetorrents.one', 'x'), 'limetorrents.one': ('limetorrents.two', 'x'), 'limetorrents.two': ('limetorrents.two', 'list')})
        self.assertEqual(result['origin'], 'https://limetorrents.two')

    def test_another_brand_or_a_page_our_reader_cannot_read_is_never_used(self):
        for answers in ({'www.limetorrents.lol': ('casino.example', 'list'), 'casino.example': ('casino.example', 'list')},
                        {'www.limetorrents.lol': ('limetorrents.fun', 'x'), 'limetorrents.fun': ('limetorrents.fun', 'a parked page')}):
            result = self.repair(answers)
            self.assertEqual(result['status'], 'not-found')
            self.assertFalse(os.path.isfile(os.path.join(self.data, provider_addresses.FILE)))
            self.assertNotIn('casino.example', self.asked)

    def test_a_ring_of_redirects_ends(self):
        result = self.repair({'www.limetorrents.lol': ('limetorrents.one', 'x'), 'limetorrents.one': ('www.limetorrents.lol', 'x')})
        self.assertEqual(result['status'], 'not-found')
        self.assertLessEqual(len(self.asked), search.MAX_TRY + 1)

    def test_a_refusal_stops_it(self):
        class Refused(Exception):
            code = 403
        with self.assertRaises(Refused):
            self.repair({'www.limetorrents.lol': ('limetorrents.one', 'x'), 'limetorrents.one': Refused()})

    def test_1337x_can_be_tried_at_another_address(self):
        import independent_search
        row = {'name': 'Heat 1995 1080p', 'seeders': 9, 'size': 2 * 1024 ** 3}
        with mock.patch.object(independent_search, 'parse_list', lambda text, base: [dict(row, detail=base + '/torrent/1')] if text == 'list' else []), \
                mock.patch.object(independent_search, 'parse_detail', lambda text: {'torrent_hash': HASH, 'magnet': 'magnet:?xt=urn:btih:' + HASH}):
            result = self.repair({'1337x.to': ('1337x.st', 'list'), '1337x.st': ('1337x.st', 'list')}, '1337x')
            self.assertEqual(result['origin'], 'https://1337x.st')
            used = []

            def public(url, seconds):
                used.append(url.split('/')[2])
                return url, 'list'
            with mock.patch.object(provider_addresses, 'public_fetch', side_effect=public), mock.patch.object(op, 'profile_dir', return_value=self.root):
                outcome, _found = independent_search.search(sp.sample_for(self.adapter('1337x'))[1], fetch=lambda *a: self.fail('the old address was asked'))
        self.assertEqual((outcome, set(used)), (contract.OK, {'1337x.st'}))

    def test_a_site_that_still_works_through_a_redirect_is_followed_while_that_lasts(self):
        record = {'state': 'working', 'evidence': {'moved': True}}
        for result, runs in (({'status': 'new-address-found', 'applied': True}, 2), ({'status': 'not-found'}, 1)):
            with mock.patch.object(sp, 'run_check', return_value=record) as check, mock.patch.object(provider_addresses, 'repair', return_value=result) as finder:
                _record, note = provider_checks.check(self.root, 'torlock', mock.Mock(), mock.Mock(), say=lambda *a: None)
            self.assertEqual((finder.call_count, check.call_count), (1, runs))
            self.assertEqual(bool(note), runs == 2)         # it works: nothing to say when no other address proved itself


class Clock:
    now = 1_800_000_000

    def __call__(self):
        return self.now


class Sports(Folders):
    PAGE = '<div class="f1-podium">' + 'x' * 2100
    CARD = '<li class="f1-podium--item"><a href="https://%s/nba/c-d/2"><span class="f1-podium--driver"><span>C vs D</span></span></a></li>'

    def setUp(self):
        super().setUp()
        self.addCleanup(own_sources._DOMAINS.__setitem__, 0, own_sources._DOMAINS[0])
        self.pages = {}

        def fetch(url, headers=None, timeout=None):
            host = url.split('/')[2]
            if host not in self.pages:
                raise OSError('down')
            answer = self.pages[host]
            if isinstance(answer, Exception):
                raise answer
            return ('https://%s/' % answer[0], answer[1]) if isinstance(answer, tuple) else (url, answer)
        self.fetch = fetch
        self.domains = own_sources._DOMAINS[0] = own_domains.Domains(fetch, clock=Clock())
        self.domains.state['good']['streameast_cool'] = ['streameast.cool', Clock.now]

    def repair(self, **options):
        return provider_repair.sports(self.root, 'g', own_sources.StreamEastCool(), self.fetch, **options)

    def test_a_silent_site_is_found_at_its_new_address_after_a_real_check(self):
        self.pages['streameast.net'] = self.PAGE + self.CARD % 'streameast.net'
        op.save(self.root, {'g': {'off': True, 'state': 'failed', 'at': 1}})
        record = self.repair()
        self.assertEqual((record['state'], record['listed'], record['repair'], record['off']), ('listing', 1, 'moved', True))
        self.assertEqual(self.domains.resolve('streameast_cool'), 'streameast.net')
        self.assertEqual(op.load(self.root)['g']['repair'], 'moved')

    def test_an_address_our_reader_gets_nothing_from_is_not_kept(self):
        self.pages['streameast.net'] = self.PAGE                # it looks like the site, and lists nothing
        record = self.repair()
        self.assertEqual((record['verdict'], record['repair']), (v.NO_ANSWER, 'none'))
        self.assertEqual(self.domains.state['good']['streameast_cool'][0], 'streameast.cool')

    def test_no_search_after_a_refusal_a_stop_or_when_it_answers(self):
        import urllib.error
        self.pages['streameast.net'] = self.PAGE + self.CARD % 'streameast.net'
        with mock.patch.object(self.domains, 'resolve', wraps=self.domains.resolve) as resolve:
            for page, how in ((urllib.error.HTTPError('https://x', 403, 'no', {}, None), 'again'), (self.PAGE + self.CARD % 'streameast.cool', 'again')):
                self.pages['streameast.cool'] = page
                self.assertEqual(self.repair()['repair'], how)
            del self.pages['streameast.cool']
            self.repair(stop=lambda: True)
            self.assertFalse([c for c in resolve.call_args_list if c[1].get('force')])

    def test_a_redirect_to_another_name_is_not_taken_by_a_repair(self):
        self.pages['streameast.cool'] = ('casino.example', self.PAGE)
        self.pages['casino.example'] = self.PAGE
        self.domains.state['good'].clear()
        self.assertEqual(self.domains.resolve('streameast_cool', force=True), '')

    def test_every_site_that_can_move_is_known_by_its_reader(self):
        import re
        source = open(own_sources.__file__, encoding='utf-8').read()
        used = set(re.findall(r"= base_of\('([a-z_]+)'", source))
        self.assertEqual(used, set(own_sources.SITE_OF.values()))
        self.assertTrue(set(own_sources.SITE_OF) <= {e.key for e in own_sources.EXTRACTORS})


class FreeFiles(Folders):
    def run_repair(self, second):
        hs._domains.clear()
        self.addCleanup(hs._domains.clear)
        domains = hs._domains['d'] = own_domains.Domains(lambda *a, **k: ('', ''), clock=Clock())
        domains.state['good']['4khdhub'] = ['4khdhub.lol', Clock.now]
        first = {'at': 5, 'state': 'failed', 'verdict': v.NO_ANSWER}
        hp.save(self.data, {'4khdhub': dict(first)})

        def check(folder, key, **k):
            hp.save(folder, {key: dict(second)})
            return '', dict(second)

        def resolve(site, force=False):
            if force:
                domains.state['good'][site] = ['4khdhub.fun', Clock.now]
            return domains.state['good'][site][0]
        with mock.patch.object(hp, 'repair', return_value=('', dict(first))), mock.patch.object(hp, 'check', side_effect=check), mock.patch.object(domains, 'resolve', side_effect=resolve):
            _why, record = provider_repair.free_files(self.data, '4khdhub', fetch=lambda *a, **k: {})
        return record, hp.load(self.data)['4khdhub'], domains.state['good']['4khdhub'][0]

    def test_4khdhub_moves_only_when_the_new_address_gives_the_file(self):
        record, saved, host = self.run_repair({'at': 6, 'state': 'working', 'found': 1})
        self.assertEqual((record['repair'], saved['repair'], host), ('moved', 'moved', '4khdhub.fun'))
        record, saved, host = self.run_repair({'at': 6, 'state': 'broken', 'verdict': v.NO_MATCH})
        self.assertEqual((record['repair'], saved['at'], host), ('none', 5, '4khdhub.lol'))


if __name__ == '__main__':
    unittest.main()

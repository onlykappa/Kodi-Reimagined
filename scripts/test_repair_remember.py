"""Repair system part 2 (1.4): proven addresses are kept with their dates, a limit per provider, and the last good one is tried again when a new one fails."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, sys, tempfile, time, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_repair_follow as follow
import hosted_sources as hs
import own_domains
import own_sources
import proven_addresses as proven
import provider_address_search as search
import provider_addresses
import provider_checks
import provider_repair
import stream_providers as sp


class Store(follow.Folders):
    def test_newest_first_with_dates_and_a_limit_each(self):
        for n in range(8):
            self.assertTrue(proven.note(self.data, 'p2p:eztv', 'https://eztv%d.to' % n, now=100 + n))
        proven.note(self.data, 'p2p:eztv', 'eztv4.to', now=200)
        proven.note(self.data, 'sports:livetv', 'livetv.sx', now=5)
        self.assertEqual(proven.known(self.data, 'p2p:eztv'), [('eztv4.to', 200), ('eztv7.to', 107), ('eztv6.to', 106), ('eztv5.to', 105), ('eztv3.to', 103)])
        self.assertEqual(proven.known(self.data, 'sports:livetv'), [('livetv.sx', 5)])

    def test_only_a_host_name_is_ever_written_and_a_bad_file_is_nothing(self):
        for bad in ('', None, 'https://a.to/path?q=film', '127.0.0.1', 'user:pw@a.to', 'localhost'):
            self.assertFalse(proven.note(self.data, 'p2p:eztv', bad))
        self.assertFalse(proven.note('', 'p2p:eztv', 'eztv.to'))
        for text in ('{', '[]', '{"p2p:eztv": 5}', '{"p2p:eztv": [["x y", 1], ["a.to"], ["b.to", "x"]]}'):
            with open(proven.path(self.data), 'w') as handle:
                handle.write(text)
            self.assertEqual(proven.known(self.data, 'p2p:eztv'), [])


class P2P(follow.Follow):
    """All of part 1's tests run again here with a history present, and these."""
    def test_the_last_good_one_is_tried_when_the_new_one_is_gone(self):
        proven.note(self.data, 'p2p:limetorrents', 'limetorrents.old')
        proven.note(self.data, 'p2p:limetorrents', 'casino.example')
        result = self.repair({'limetorrents.old': ('limetorrents.old', 'list'), 'casino.example': ('casino.example', 'list')})
        self.assertEqual((result['origin'], result['evidence'], result['applied']), ('https://limetorrents.old', 'proven', True))
        self.assertNotIn('casino.example', self.asked)
        self.assertEqual(proven.known(self.data, 'p2p:limetorrents')[0][0], 'limetorrents.old')

    def test_the_sites_own_address_back_means_the_new_one_goes(self):
        self.test_the_last_good_one_is_tried_when_the_new_one_is_gone()
        self.assertEqual(provider_addresses.current('limetorrents', self.root), 'https://limetorrents.old')
        result = self.repair({'www.limetorrents.lol': ('www.limetorrents.lol', 'list')})
        self.assertEqual((result['status'], result['applied'], provider_addresses.current('limetorrents', self.root)), ('known-working', True, ''))
        self.assertTrue(proven.known(self.data, 'p2p:limetorrents'))          # still remembered

    def test_a_check_that_works_keeps_the_new_address_in_use(self):
        self.test_the_last_good_one_is_tried_when_the_new_one_is_gone()
        target = provider_addresses.path(self.root)
        with open(target) as handle:
            data = json.load(handle)
        data['limetorrents']['at'] = time.time() - 20 * 86400
        with open(target, 'w') as handle:
            json.dump(data, handle)
        with mock.patch.object(sp, 'run_check', return_value={'state': 'working', 'evidence': {}}):
            provider_checks.check(self.root, 'limetorrents', mock.Mock(), mock.Mock(), say=lambda *a: None)
        with open(target) as handle:
            self.assertLess(time.time() - json.load(handle)['limetorrents']['at'], 60)
        with mock.patch.object(provider_addresses.time, 'time', return_value=time.time() + 40 * 86400):
            self.assertEqual(provider_addresses.current('limetorrents', self.root), '')      # nobody confirmed it for a month


class Sports(follow.Sports):
    def setUp(self):
        super().setUp()
        self.domains.proven = lambda site: proven.known(self.data, 'sports:' + site)

    def test_it_goes_back_to_the_last_good_one(self):
        proven.note(self.data, 'sports:streameast_cool', 'streameast.odd', now=self.domains.clock() - 50)       # an ending the finder would not guess
        self.pages['streameast.odd'] = self.PAGE + self.CARD % 'streameast.odd'
        record = self.repair()
        self.assertEqual((record['repair'], record['listed']), ('back', 1))
        self.assertEqual(proven.known(self.data, 'sports:streameast_cool')[0][0], 'streameast.odd')

    def test_a_check_that_names_games_keeps_the_address_and_one_that_does_not_keeps_nothing(self):
        self.pages['streameast.cool'] = self.PAGE
        provider_repair.check_sports(self.root, 'g', own_sources.StreamEastCool(), self.fetch)
        self.assertEqual(proven.known(self.data, 'sports:streameast_cool'), [])
        self.pages['streameast.cool'] = self.PAGE + self.CARD % 'streameast.cool'
        provider_repair.check_sports(self.root, 'g', own_sources.StreamEastCool(), self.fetch)
        self.assertEqual(proven.known(self.data, 'sports:streameast_cool')[0][0], 'streameast.cool')

    def test_a_search_in_another_part_of_the_app_learns_the_newer_address(self):
        self.pages['streameast.net'] = self.PAGE + self.CARD % 'streameast.net'
        self.assertEqual(self.domains.resolve('streameast_cool'), 'streameast.cool')             # cached this session
        proven.note(self.data, 'sports:streameast_cool', 'streameast.net', now=self.domains.clock() + 5)
        self.assertEqual(self.domains.resolve('streameast_cool'), 'streameast.net')

    def test_outside_kodi_nothing_is_read_or_kept(self):
        self.assertEqual(proven.folder(), '')
        own_sources._DOMAINS[0] = None
        self.assertEqual(own_sources.resolver().proven('livetv'), [])


if __name__ == '__main__':
    unittest.main()

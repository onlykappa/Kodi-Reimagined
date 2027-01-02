"""Repair system part 10 (1.4): a remembered link is working, broken or left as it was. Only the link's own sites are asked, through the normal search."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import backup_links
import independent_sites
import link_check
import source_contract as contract
import test_titles

NOW = 1_800_000_000
A, B, C = ('%040x' % n for n in (1, 2, 3))


class Check(follow.Folders):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(test_titles, 'with_imdb', side_effect=lambda v: v)
        patch.start()
        self.addCleanup(patch.stop)
        rows = [{'torrent_hash': A, 'name': 'Heat A', 'sites': ['eztv', 'rutor']}, {'torrent_hash': B, 'name': 'Heat B', 'site': 'eztv'},
                {'torrent_hash': C, 'name': 'Heat C', 'site': 'kick4ss'}]
        backup_links.add(self.data, 'movie:949', rows, NOW - 200000, ('Heat', '1995'))

    def states(self):
        return {r['link']: r['state'] for r in backup_links.of_title(self.data, 'movie:949')}

    def check(self, answers, **more):
        asked = []

        def ask(provider, request, cancel=None):
            asked.append((provider, request.get('title'), request.get('tmdb')))
            return answers.get(provider)
        out = link_check.check_title(self.data, 'movie:949', ask=ask, now=NOW, pause=lambda s: None, **more)
        return asked, out

    def test_working_broken_and_left_as_it_was(self):
        asked, out = self.check({'eztv': {A}, 'rutor': set(), 'kick4ss': None})
        self.assertEqual([a[0] for a in asked], ['eztv', 'kick4ss', 'rutor'])
        self.assertEqual(asked[0][1:], ('Heat', '949'))
        self.assertEqual(out, {A: 'working', B: 'broken'})
        self.assertEqual(self.states(), {A: 'working', B: 'broken', C: 'working'})          # the silent site's link is untouched

    def times(self, link):
        kept = backup_links.one(self.data, 'movie:949', link)
        return kept and {p['name']: p['times'] for p in kept['providers']}

    def many(self, first, count=60):
        return [{'torrent_hash': '%040x' % (1000 + first + n), 'name': 'Heat %d' % n, 'site': 'eztv', 'seeders': 500} for n in range(count)]

    def test_a_check_of_one_site_does_not_push_out_what_is_remembered(self):
        """One site's 40 other files took the places of the title's links; the next search put the checked one back with "Times seen" 1."""
        backup_links.add(self.data, 'movie:949', [{'torrent_hash': A, 'name': 'Heat A', 'site': 'eztv'}], NOW - 100000, ('Heat', '1995'))
        self.assertEqual(self.times(A), {'eztv': 2, 'rutor': 1})
        found = self.many(0) + [{'torrent_hash': A, 'name': 'Heat A', 'site': 'eztv', 'seeders': 3}]
        def search(request, disabled=(), cancel=None):
            thread = backup_links.note(request, found, self.data)      # as the real search does with what it found
            if thread:
                thread.join(20)
            return contract.OK, found, {'eztv': contract.OK}
        with mock.patch.object(independent_sites, 'search_all', search), mock.patch.object(backup_links.time, 'time', return_value=NOW):
            out = link_check.check_title(self.data, 'movie:949', now=NOW, pause=lambda s: None, off={'kick4ss', 'rutor'})
        self.assertEqual(out[A], 'working')
        self.assertEqual(self.times(A), {'eztv': 2, 'rutor': 1})
        self.assertEqual(self.times(C), {'kick4ss': 1})      # another site's link stays too

    def test_a_search_with_many_results_still_counts_the_link_it_knew(self):
        backup_links.add(self.data, 'movie:949', self.many(0) + [{'torrent_hash': A, 'name': 'Heat A', 'site': 'eztv'}], NOW, ('Heat', '1995'))
        self.assertEqual(self.times(A), {'eztv': 2, 'rutor': 1})

    def test_off_sites_and_a_stop_ask_nothing(self):
        asked, out = self.check({'eztv': set()}, off={'kick4ss', 'rutor'})
        self.assertEqual([a[0] for a in asked], ['eztv'])
        self.assertEqual(self.check({}, stop=lambda: True), ([], {}))

    def test_a_run_takes_the_longest_waiting_a_few_at_a_time_and_drops_a_refusing_site(self):
        for n in range(4):
            backup_links.add(self.data, 'movie:%d' % n, [{'torrent_hash': '%040x' % (10 + n), 'name': 'F', 'site': 'eztv'}], NOW - 300000 + n, ('F', '2000'))
        asked = []

        def ask(provider, request, cancel=None):
            asked.append(provider)
            return None if provider == 'eztv' else set()
        result = link_check.run(self.data, limit=3, now=NOW, ask=ask, pause=lambda s: None)
        self.assertEqual((asked, result['titles'], result['left']), (['eztv', 'kick4ss', 'rutor'], 2, 5))          # the silent site's other titles take no place
        result = link_check.run(self.data, now=NOW, ask=lambda p, r, cancel=None: set(), pause=lambda s: None)
        self.assertEqual((result['titles'], result['left']), (5, 0))

    def test_a_dead_site_does_not_hold_the_front(self):
        backup_links.remove(self.data, A), backup_links.remove(self.data, B), backup_links.remove(self.data, C)
        for n in range(30):
            backup_links.add(self.data, 'movie:%d' % n, [{'torrent_hash': '%040x' % (100 + n), 'name': 'F', 'site': 'eztv'}], NOW - 900000 + n, ('F', '2000'))
        backup_links.add(self.data, 'movie:good', [{'torrent_hash': '%040x' % 500, 'name': 'G', 'site': 'rutor'}], NOW - 200000, ('G', '2000'))
        asked = []

        def ask(provider, request, cancel=None):
            asked.append(provider)
            return None if provider == 'eztv' else {'%040x' % 500}
        first = link_check.run(self.data, now=NOW, ask=ask, pause=lambda s: None)
        self.assertEqual((asked, first['titles'], first['working']), (['eztv', 'rutor'], 2, 1))
        with mock.patch.object(link_check, 'request_for', return_value={}):
            self.assertEqual(link_check.run(self.data, off={'eztv'}, now=NOW + 90000, ask=ask, pause=lambda s: None)['titles'], 1)

    def test_one_providers_links_ask_that_provider_only(self):
        asked = []

        def ask(provider, request, cancel=None):
            asked.append(provider)
            return set()
        result = link_check.run(self.data, only='eztv', now=NOW, ask=ask, pause=lambda s: None)
        self.assertEqual((asked, result['broken']), (['eztv'], 1))                  # A is also rutor's, which was not asked: left alone
        self.assertEqual(self.states(), {A: 'working', B: 'broken', C: 'working'})

    def test_a_site_is_asked_alone_and_a_backup_or_a_silence_is_no_answer(self):
        def search(outcome, rows, report):
            def fake(request, disabled=(), cancel=None):
                self.assertNotIn('eztv', disabled)
                self.assertIn('1337x', disabled)
                self.assertIn('rutor', disabled)
                return outcome, rows, report
            with mock.patch.object(independent_sites, 'search_all', fake):
                return link_check.ask_site('eztv', {})
        self.assertEqual(search(contract.OK, [{'torrent_hash': A}], {'eztv': contract.OK}), {A})
        self.assertEqual(search(contract.OK, [{'torrent_hash': A, 'backup': True}], {'eztv': contract.EMPTY}), set())
        self.assertIsNone(search(contract.OFFLINE, [], {'eztv': contract.OK}))
        self.assertIsNone(search(contract.REFUSED, [], {'eztv': contract.REFUSED}))
        self.assertIsNone(link_check.ask_site('archive', {}))

    def test_a_free_file_is_gone_only_when_its_page_says_so(self):
        for status, want in ((206, True), (404, False), (410, False), (403, None), (429, None), (503, None)):
            self.assertIs(link_check.ask_file('u', fetch=lambda url, **kw: {'status': status}), want, status)

        def down(url, **kw):
            raise OSError('down')
        self.assertIsNone(link_check.ask_file('u', fetch=down))


if __name__ == '__main__':
    unittest.main()

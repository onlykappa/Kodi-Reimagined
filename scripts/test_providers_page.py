"""Settings > Providers page (providers_page.py): the words on its rows and the totals line come from stored results only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, tempfile, time, unittest
ROOT = os.path.join(os.path.dirname(__file__), '..', 'migration', 'bundled-bootstrap')
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
import providers_page as pp
import own_providers as op
import own_sources as o

NOW = time.time()


def row(state, **rec):
    return {'key': 'x', 'name': 'X', 'off': state == 'off', 'state': state, 'check': state, 'record': dict(rec, at=int(NOW) - 30)}


class Page(unittest.TestCase):
    def test_nothing_checked_claims_nothing(self):
        listed = op.rows([e() for e in o.EXTRACTORS], tempfile.mkdtemp())
        text = pp.summary(listed, NOW)
        self.assertIn('0 working', text)
        self.assertIn('%d not checked' % len(o.EXTRACTORS), text)
        self.assertIn('Nothing has been checked yet', text)
        self.assertEqual(pp.line_of(listed[0], NOW), 'Not checked yet')

    def test_a_row_line_says_what_the_check_found(self):
        self.assertEqual(pp.line_of(row('working', playable=2, tried=2), NOW), '2 of 2 gave a stream')
        self.assertEqual(pp.line_of(row('listing', listed=40), NOW), '40 listed, none on now')
        self.assertEqual(pp.line_of(row('broken', on=3), NOW), '3 on now, no stream')

    def test_a_file_count_names_its_title_and_says_when_there_may_be_more(self):
        heat = dict(found=26, sample='movie', test_title='Heat')
        self.assertEqual(pp.files(heat), '26 files for Heat')
        self.assertEqual(pp.files(dict(heat, limited=True)), '26+ files for Heat')
        self.assertEqual(pp.files(dict(heat, found=1)), '1 file for Heat')
        self.assertEqual(pp.files({'found': 3, 'sample': 'anime'}), '3 files for Solo Leveling')   # an older record without the title
        self.assertEqual(pp.files({'found': 3}), '3 results')                                      # nothing to name
        r = row('working', **dict(heat, limited=True, first=2.0)); r['key'], r['name'] = 'torrentio', 'Torrentio'
        self.assertIn('26+ files for Heat', pp.stream_line(r, NOW))
        props = pp.stream_detail_properties(r, NOW, {'running': '', 'doing': {}}, 'torrentio')
        self.assertIn(('Results', '26+ files for Heat'), [(props['fact.%d.label' % n], props['fact.%d.value' % n]) for n in range(1, int(props['facts']) + 1)])

    def test_the_line_under_a_search_service_counts_the_site_names_seen(self):
        self.assertEqual(pp.sites_seen(1), '1 site seen so far · open to browse')
        self.assertEqual(pp.sites_seen(7), '7 sites seen so far · open to browse')

    def test_the_new_words_are_in_all_six_languages(self):
        import glob, re
        folder = os.path.join(ROOT, '..', 'windows', 'service.kodi.windows.bootstrap', 'resources', 'language')
        files = sorted(glob.glob(os.path.join(folder, '*', 'strings.po')))
        self.assertEqual(len(files), 6)
        for english in ('%d+ files for %s', '1 file for %s', '%d files for %s', '1 site seen so far · open to browse', '%d sites seen so far · open to browse'):
            for path in files:
                with open(path, encoding='utf-8') as handle:
                    found = re.search(r'msgid "%s"\nmsgstr "(.*)"' % re.escape(english), handle.read())
                self.assertTrue(found, (path, english))
                if 'en_gb' not in path:
                    self.assertEqual(re.findall(r'%[ds]', found.group(1)), re.findall(r'%[ds]', english), (path, english))

    def test_totals_line_counts_the_rows(self):
        text = pp.summary([row('working'), row('working'), row('blocked'), row('listing'), row('unchecked'), row('off')], NOW)
        self.assertTrue(text.startswith('6 providers: 2 working, 1 listed only, 1 need a look, 1 not checked, 1 off.'), text)

    def test_one_provider_is_singular(self):
        self.assertTrue(pp.summary([row('working')], NOW).startswith('1 provider: 1 working'))

    def test_row_positions_round_the_ends_only(self):
        self.assertEqual(pp.positions(1), ['only'])
        self.assertEqual(pp.positions(4), ['first', 'mid', 'mid', 'last'])

    def test_every_status_has_plain_words(self):
        for state in ('working', 'listing', 'broken', 'blocked', 'failed', 'unchecked', 'off'):
            self.assertIn(state, pp.LABELS)

    def test_list_properties_are_real_counts(self):
        rows = [row('working'), row('working'), row('blocked'), row('listing'), row('unchecked'), row('off')]
        for i, r in enumerate(rows):
            r['key'], r['name'] = 'k%d' % i, 'Site%s' % chr(65 + i)
        props = pp.list_properties(rows, NOW, {'running': '', 'doing': {}})
        self.assertEqual((props['n.total'], props['n.working'], props['n.attention'], props['n.unchecked']), ('6', '2', '1', '2'))   # listing-only counts as not tested, off is in none
        self.assertEqual((props['prov.3.status'], props['prov.3.tone']), ('Blocked', 'warn'))
        self.assertEqual((props['prov.6.status'], props['prov.6.sub']), ('Off', 'Kodi does not ask it'))
        self.assertEqual((props['prov.1.pos'], props['prov.3.pos'], props['prov.6.pos']), ('first', 'mid', 'last'))
        self.assertEqual(props['prov.7.name'], '')       # slots past the list draw nothing
        self.assertEqual(props['running'], '')

    def test_a_running_check_shows_its_progress_and_marks_the_row(self):
        rows = [row('unchecked'), row('unchecked')]
        rows[0]['key'], rows[1]['key'] = 'a', 'b'
        rows[0]['name'], rows[1]['name'] = 'One', 'Two'
        props = pp.list_properties(rows, NOW, {'running': 'all', 'doing': {'key': 'a', 'n': 1, 'of': 2}})
        self.assertEqual((props['running'], props['run.title'], props['run.bar'], props['prov.1.status']), ('1', 'Checking 1 of 2', '5', 'Checking'))

    def test_detail_says_only_what_was_found(self):
        r = row('working', listed=163, on=4, tried=2, playable=1, first=2.7, leagues=['NHL', 'NBA'], dated=True)
        r['key'], r['name'] = 'd', 'TopSurge'
        props = pp.detail_properties(r, NOW, {'running': '', 'doing': {}}, 'd')
        self.assertEqual((props['name'], props['initial'], props['head.status'], props['covers'], props['on']), ('TopSurge', 'TS', 'Working', 'NHL, NBA', '1'))
        self.assertEqual((props['fact.1.value'], props['fact.2.value'], props['fact.3.value'], props['facts']), ('163 listed, 4 on now', '1 of 2 tried', '2.7 s', '3'))
        never = row('unchecked'); never['record'] = {}
        never['key'], never['name'] = 'n', 'NewSite'
        props = pp.detail_properties(never, NOW, {'running': '', 'doing': {}}, 'n')
        self.assertEqual((props['facts'], props['fact.1.label'], props['covers']), ('', '', ''))
        self.assertIn('Not checked yet', props['note'])

    def test_covers_keep_to_one_line_and_skip_junk(self):
        self.assertEqual(pp.covers_of({'leagues': ['Boxing --:--', 'NHL', 'A very long league name', 'NBA', 'UFC', 'MLB']}), 'NHL, NBA, UFC, MLB')

    def test_the_two_windows_exist(self):
        self.assertIn('IOSProviders.xml', open(os.path.join(ROOT, 'resources', 'lib', 'settings_page.py')).read())
        self.assertIn('IOSProvider.xml', open(os.path.join(ROOT, 'resources', 'lib', 'settings_page.py')).read())

    def test_the_page_is_reachable(self):
        self.assertIn("'providers_page'", open(os.path.join(ROOT, 'default.py')).read())
        self.assertIn('providers_page', open(os.path.join(ROOT, 'resources', 'lib', 'settings_page.py')).read())


if __name__ == '__main__':
    unittest.main()

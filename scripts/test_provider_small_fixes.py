"""Small fixes before the repair system (1.4, part 0): what a check says about a changed site, all listed games counted, the torrent readers that threw their rows away,
numbers that count along during Check all, and the background check judged by the other sites."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, sys, tempfile, time, types, unittest
from unittest import mock
import shared_files
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = str(shared_files.BOOT)
for folder in (ROOT, os.path.join(ROOT, 'resources', 'lib'), os.path.join(HERE, '..', 'migration', 'windows', 'service.kodi.windows.bootstrap')):
    sys.path.insert(0, folder)
import check_verdict as v
import own_providers as op
import own_sources as o
import own_strm
import provider_native
import provider_pack14 as pack
import provider_results
import providers_board as board
import stream_providers as sp
import torrent_gate
torrent_gate.needed = lambda profile=None: False

NOW = 1_800_000_000


def answering(text):
    return lambda url, headers=None, timeout=None: (url, text)


class Listings(unittest.TestCase):
    def setUp(self):
        o._DOMAINS[0] = None

    def test_a_page_in_another_form_says_changed_for_every_sports_reader(self):
        for reader in o.EXTRACTORS:
            for answer in ('<html><body>Welcome to our new site</body></html>', '{"hello": []}'):
                extractor = reader()
                with mock.patch.object(own_strm, 'decode', lambda text: {}):
                    record = op.check(extractor, answering(answer), now=NOW)
                self.assertEqual((record['state'], record.get('verdict')), ('failed', v.CHANGED), (reader.__name__, answer, record))
                self.assertNotIn('no games', record['reason'])

    def test_an_empty_day_in_the_right_form_is_not_a_changed_site(self):
        for reader, page in ((o.StreamsEast, '<div id="sched"></div>'), (o.RockyLive, '<body class="rv-index">'), (o.OnDemand, '{"streams": []}'), (o.SportsBite, '{"days": []}'),
                             (o.ReedStreams, '[]'), (o.CdnLive, '{"cdn-live-tv": {}}'), (o.Kingdome, '[]')):
            record = op.check(reader(), answering(page), now=NOW)
            self.assertEqual((record['state'], record['listed']), ('listing', 0), reader.__name__)

    def test_games_that_are_not_on_yet_are_counted(self):
        soon = '<li class="f1-podium--item"><a href="https://streameast.cool/nba/c-d/2"><span class="f1-podium--driver"><span>C vs D</span></span></a></li>'
        record = op.check(o.StreamEastCool(), answering(soon * 3), now=NOW)
        self.assertEqual((record['state'], record['listed'], record['on'], record['evidence']['listed']), ('listing', 3, 0, 3))
        self.assertIn('No game was on', record['reason'])
        ga = '<a class="m-card" href="/nba/c-d/" data-time="5"><span class="m-card__title">C vs D</span></a>'
        self.assertEqual(op.check(o.StreamEastGa(), answering(ga * 2), now=NOW)['listed'], 2)
        with mock.patch.object(own_strm, 'decode', lambda text: {'matches': [{'live': False}, {'finished': True}, {'live': False}]}):
            self.assertEqual(op.check(o.GolyGoals(), answering('x'), now=NOW)['listed'], 2)

    def test_a_search_gets_the_same_games_as_before(self):
        soon = '<li class="f1-podium--item"><a href="https://streameast.cool/nba/c-d/2"><span class="f1-podium--driver"><span>C vs D</span></span></a></li>'
        self.assertEqual(o.StreamEastCool().events(answering(soon)), [])


def request(title, season=0, episode=0, year='2020', anime=''):
    import own_pipeline
    values = {'type': 'episode' if season else 'movie', 'title': title, 'year': year, 'tmdb': '1', 'imdb': 'tt0000001'}
    if season:
        values.update(season=str(season), episode=str(episode))
    if anime:
        values['anime'] = '1'
    return own_pipeline.request_from_params(values)


def magnet(n):
    return 'magnet:?xt=urn:btih:%040x' % (n + 1)


class Readers(unittest.TestCase):
    def context(self, name, pages, req):
        def fetch(url, seconds):
            path = url.split('/', 3)[3]
            self.asked.append(path)
            return pages[next(k for k in pages if path.startswith(k))]
        self.asked = []
        return pack.Context(name, fetch, req, time.monotonic() + 20)

    def test_magnetdl_takes_the_named_link_not_the_picture(self):
        def line(ident, name, seeds):
            return ('<tr><td class="m"><a href="https://magnetdl.app/single/%d" title="Direct Download"><img src="m.gif"></a></td><td><a href="/single/%d" class="csprite"></a><a href="/single/%d">%s</a></td>'
                    '<td>2 Years</td><td>movies</td><td>2.1 GB</td><td>%d</td><td>1</td></tr>' % (ident, ident, ident, name, seeds))
        listing = ('<table><tr><th>x</th></tr><tr><td><a href="magnet:?xt=urn:btih:%040d">ad</a></td></tr>' % 1 + ''.join(line(n, 'Other Film 2001 1080p', 900 + n) for n in range(20, 30)) +
                   line(1, 'Some Film (2020) (1080p)', 55) + '</table>')
        req = request('Some Film')
        with mock.patch('provider_recovery.default', lambda *a: types.SimpleNamespace(outcome=lambda *b: None)):
            rows = pack.MagnetDL().search(self.context('magnetdl', {'search': listing, 'single/': '<dt>Info Hash:</dt> <dd>%s</dd>' % ('A' * 40)}, req))
        self.assertEqual(self.asked[1], 'single/1')              # the one that fits is read first, whatever the others' seeders are
        self.assertEqual((rows[0]['name'], rows[0]['seeders']), ('Some Film (2020) (1080p)', 55))

    def test_an_early_episode_of_a_long_show_is_not_cut_off(self):
        data = {'Show Name - %02d' % n: {'show': 'Show Name', 'episode': '%02d' % n, 'downloads': [{'res': r, 'magnet': magnet(n * 10 + i)} for i, r in enumerate(('480', '720', '1080'))]}
                for n in range(30, 0, -1)}
        rows = pack.SubsPlease().parse(json.dumps(data), request('Show Name', 1, 1, anime='1'))
        self.assertEqual(len(rows), pack.MAX_ROWS)
        self.assertTrue(all(' - 01 ' in r['name'] for r in rows[:3]), rows[:3])
        feed = '<rss><channel>%s</channel></rss>' % ''.join('<item><title>Show Name S01E%02d 1080p WEB</title><link>%s</link></item>' % (n, magnet(n).replace('&', '&amp;')) for n in range(60, 0, -1))
        self.assertIn('S01E01', pack.ShowRSS().parse(feed, request('Show Name', 1, 1))[0]['name'])

    def test_a_site_that_names_no_seeders_works_and_says_what_that_means(self):
        class Quiet:
            name, pack14 = 'subsplease', True
            applies = staticmethod(lambda req: True)
            check_recent = staticmethod(lambda get, request: None)
            client = lambda self: self

            def search(self, context):
                title = context.request['title']
                names = ['[SubsPlease] %s - 01 (%dp)' % (title, height) for height in (480, 720, 1080)] + ['[SubsPlease] Another Show - %02d (720p)' % n for n in range(1, 7)]
                return [pack._row('subsplease', name, magnet(n)) for n, name in enumerate(names, 1)]
        record = sp.check(Quiet(), lambda url, seconds: '', now=NOW)
        self.assertEqual((record['state'], record['verdict'], record['found'], record['tried']), ('working', v.UNCOUNTED, 0, 1))      # found: what can be used without a debrid service
        self.assertEqual((record['evidence']['entries'], record['evidence']['matched'], record['evidence']['seeded']), (9, 3, 0))
        self.assertEqual(v.of_reading(9, 3, 0), v.NO_SEEDERS)           # a site that does count them, and says none


class CountingAlong(unittest.TestCase):
    def rows(self, *states):
        return [{'key': str(n), 'name': str(n), 'off': s == 'off', 'state': s, 'check': s, 'record': {}} for n, s in enumerate(states)]

    def test_what_is_still_to_ask_counts_as_not_checked(self):
        data = {'debrid': [], 'hosted': self.rows('working', 'working', 'off'), 'sports': self.rows('broken', 'listing', 'working'), 'live': []}
        items = [('hosted', '0'), ('hosted', '1'), ('sports', '0'), ('sports', '1'), ('sports', '2')]
        state = {'running': 'all', 'doing': {'n': 1, 'of': 5}, 'run': frozenset(items), 'left': frozenset(items)}
        ctx = {'service': '', 'p2p': 'off', 'folder': tempfile.mkdtemp()}
        self.addCleanup(os.rmdir, ctx['folder'])
        seen = []
        for item in [None] + items:
            state['left'] = state['left'] - {item}
            props = board.home_properties(data, ctx, NOW, state)
            cards = {props['card.%d.name' % n]: props['card.%d.count' % n] for n in range(1, 5)}
            seen.append((props['n.working'], props['n.attention'], props['n.unchecked'], cards['Sports providers'].split(' \u00b7 ')[0]))
        self.assertEqual(seen, [('0', '0', '5', '0 of 3 checked'), ('1', '0', '4', '0 of 3 checked'), ('2', '0', '3', '0 of 3 checked'), ('2', '1', '2', '1 of 3 checked'),
                                ('2', '1', '2', '2 of 3 checked'), ('3', '1', '1', '3 of 3 checked')])

    def test_outside_a_run_the_card_says_what_it_always_did(self):
        rows = self.rows('working', 'broken', 'off')
        self.assertEqual(board.count_line('sports', rows, NOW, {'running': '', 'run': (), 'left': ()}), board.count_line('sports', rows, NOW))
        self.assertTrue(board.count_line('sports', rows, NOW).startswith('3 providers'))
        self.assertTrue(board.count_line('sports', rows, NOW, {'running': '0', 'run': frozenset({('sports', '0')}), 'left': frozenset({('sports', '0')})}).startswith('3 providers'))


class Background(unittest.TestCase):
    def test_a_silent_site_is_judged_by_what_the_others_answered(self):
        import hosted_providers as hp
        import provider_autocheck as pa
        with tempfile.TemporaryDirectory() as profile:
            data = provider_results.folder_of(profile)
            os.makedirs(data)
            now, lines = int(time.time()), []
            silent = {'at': now, 'state': 'failed', 'verdict': v.NO_ANSWER, 'evidence': {}}

            def check(folder, key, **k):
                self.assertEqual(folder, data)
                hp.save(folder, {key: dict(silent)})
                return '', dict(silent)
            window = types.SimpleNamespace(Window=lambda n: None)
            with mock.patch.object(hp, 'check', check):
                ops = pa.Ops(None, window, data, lines.append)
                self.assertTrue(ops.check('archive'))
                self.assertTrue(hp.load(data)['archive']['alone'])                 # nobody else was heard: maybe our own internet
                op.save(profile, {'e': {'at': now, 'state': 'listing'}})
                self.assertTrue(ops.check('archive'))
                self.assertTrue(hp.load(data)['archive']['alone'])                 # one other is not enough: it may be the one that is wrong
                op.save(profile, {'e': {'at': now, 'state': 'listing'}, 'f': {'at': now, 'state': 'working'}})
                self.assertTrue(ops.check('archive'))
                self.assertFalse(hp.load(data)['archive']['alone'])                # two others answered: this one is silent
            self.assertTrue(any('site=archive verdict=no-answer' in line for line in lines))

    def test_own_checks_leave_requests_for_the_person(self):
        """Seen 2026-12-31: the round of own checks after an install took all ten requests of the shared address, and the next Play said that there was no hosted file."""
        import hosted_providers as hp
        import provider_autocheck as pa
        import stremio_source as ss
        ops = pa.Ops(None, types.SimpleNamespace(Window=lambda n: None), '', lambda text: None)
        with tempfile.TemporaryDirectory() as profile, mock.patch.dict(ss._budgets, {}, clear=True):
            ops.profile = profile
            site = hp.EXTRA_HTTP[0]
            base = hp._endpoint(site, profile)[0]
            store, budget = ss.state_path(profile), ss.Budget()
            sent = 0
            while not ops.resting(site) and sent < 30:
                for _ in hp.titles_of(site):      # the worst check: nothing found, every title asked
                    self.assertTrue(ss.saved_take(store, base, budget))
                    sent += 1
            self.assertGreater(sent, 0)
            self.assertGreaterEqual(ss.requests_left(store, base, budget), hp.KEPT_FREE)
            self.assertTrue(ss.has_budget(store, base, budget))                    # a play still gets its answer
            with mock.patch.object(ss, 'wall', lambda now=time.time(): now + budget.window + 1):
                self.assertFalse(ops.resting(site))                                # ten minutes later the round goes on


if __name__ == '__main__':
    unittest.main()

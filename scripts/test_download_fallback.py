"""Downloads use the source fallback streams have (owner, 2026-12-22): a source that fails, or stands still for 120 s, is replaced by the next-best one (same quality first, then the next
quality down), up to three in all; each dead torrent is taken off the account; only when all three fail does the job fail with "Couldn't download this. Choose another source.".
Covers every route: This PC, Premiumize cloud and Google Drive (AllDebrid, TorBox, Real-Debrid and Premiumize go through the same code). Doubles only: no network, no account."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import alldebrid
import debrid_drive
import download_fallback as fb
import integrated_stream
import own_download as d
import own_pipeline as p
import pc_downloads as pc
import premiumize_transfers as pt
import transfer_rows
import work_state

GB = 1 << 30
H = {c: c * 40 for c in 'abcdef'}
WORDS = "Couldn't download this. Choose another source."


def row(h, quality, gb=3, seeders=9, name='Release.%s'):
    return {'provider': 'local', 'site': 'a', 'torrent_hash': h * 40, 'quality': quality, 'size': int(gb * GB), 'seeders': seeders, 'name': name % (quality + h)}


def movie():
    return {'media_type': 'movie', 'title': 'Dune', 'year': '2021', 'tmdb': '438631'}


class Clock(object):
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


class Service(object):
    """A debrid service double: `plans` {hash: [(until_seconds, (code, fraction, words)), ...]}; a hash not in it is ready at once."""
    def __init__(self, clock, plans):
        self.clock, self.plans, self.deleted, self.added = clock, plans, [], []

    def add(self, digest):
        self.added.append(digest)
        return digest, digest not in self.plans

    def status(self, ident):
        for until, answer in self.plans[ident]:
            if self.clock.t < until:
                return answer
        return self.plans[ident][-1][1]

    def files(self, ident):
        return [(1, 'movie.mkv', 'link', 5000)]

    def unlock(self, link):
        return 'http://file', 'movie.mkv', 5000

    def discard(self, ident):
        self.deleted.append(ident)


DEAD = [(10 ** 9, (2, 0.0, 'queued'))]                     # never moves
FAILED = [(10 ** 9, (alldebrid.FAILED, 0.0, 'failed'))]     # the service says it failed
CREEPING = [(t, (2, t / 600.0, 'downloading')) for t in range(5, 600, 5)] + [(10 ** 9, (alldebrid.READY, 1.0, 'ready'))]     # ten minutes, never still for long


class Response(object):
    def __init__(self, data):
        self.data, self.status, self.pos = data, 200, 0
        self.headers = {'Content-Length': str(len(data))}

    def read(self, n):
        out = self.data[self.pos:self.pos + n]
        self.pos += len(out)
        return out


class PcCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name + '/profile/'
        self.base = os.path.join(tmp.name, 'Videos', 'Kodi Downloads')
        self.told = []

    def job(self, first='a', alternates=('b', 'c')):
        item = row(first, '1080p')
        item['alternates'] = [fb.small(row(h, '1080p')) for h in alternates]
        return pc.add(self.p, item, movie(), 'movie', 'Dune')

    def run_job(self, job, plans, **kw):
        clock = Clock()
        service = Service(clock, plans)
        digest = lambda item, *a: item['torrent_hash']
        with patch('provider_fallback.verified', return_value=[1]), patch('backup_playback.verify_torrent', side_effect=digest), \
                patch.object(alldebrid, 'pick', return_value=[(0, 'movie.mkv', 'link', 5000)]):
            def resolve(item, request):
                return integrated_stream.resolve(item, request, '', api=service, clock=clock, sleep=clock.sleep, timeout=3600, stall=120)
            status = pc.run_one(self.p, job, resolve, open_url=lambda u, h, s: Response(b'x' * 10), base=self.base,
                                notify=lambda head, text: self.told.append((head, text)), **kw)
        return status, service, clock


class ThisPc(PcCase):
    def test_a_first_source_that_never_moves_is_given_up_for_the_second_after_two_minutes(self):
        job = self.job()
        status, service, clock = self.run_job(job, {H['a']: DEAD})
        self.assertEqual(status, 'done')
        saved = pc.get(self.p, job['id'])
        self.assertEqual((saved['source'], saved['status'], len(saved['alternates'])), (2, 'done', 1))
        self.assertEqual(service.added, [H['a'], H['b']])
        self.assertEqual(service.deleted, [H['a']])
        self.assertLess(clock.t, 130)                         # two minutes, not ten
        self.assertIn(('Trying another source (2 of 3)', 'Dune'), self.told)

    def test_a_source_the_service_says_failed_is_replaced_at_once(self):
        job = self.job()
        status, service, clock = self.run_job(job, {H['a']: FAILED})
        self.assertEqual(status, 'done')
        self.assertEqual(service.deleted, [H['a']])
        self.assertLess(clock.t, 5)

    def test_all_three_failing_ends_with_the_exact_words_and_each_torrent_is_removed(self):
        job = self.job()
        status, service, clock = self.run_job(job, {H['a']: DEAD, H['b']: FAILED, H['c']: DEAD})
        self.assertEqual(status, 'failed')
        saved = pc.get(self.p, job['id'])
        self.assertEqual((saved['status'], saved['error']), ('failed', WORDS))
        self.assertEqual(service.deleted, [H['a'], H['b'], H['c']])
        self.assertEqual(self.told[-1][0], "Couldn't download this")
        self.assertIn('Choose another source.', self.told[-1][1])
        self.assertEqual([t[0] for t in self.told[:-1]], ['Trying another source (2 of 3)', 'Trying another source (3 of 3)'])

    def test_a_fetch_that_keeps_moving_is_waited_for_not_abandoned(self):
        job = self.job()
        status, service, clock = self.run_job(job, {H['a']: CREEPING})
        self.assertEqual(status, 'done')
        self.assertEqual(pc.get(self.p, job['id'])['source'], 1)
        self.assertEqual((service.added, service.deleted), ([H['a']], []))
        self.assertGreater(clock.t, 500)

    def test_closing_the_app_is_not_a_dead_source(self):
        job = self.job()

        def resolve(item, request):
            raise RuntimeError('closing')
        status = pc.run_one(self.p, job, resolve, base=self.base, cancel=lambda: True)
        self.assertEqual(pc.get(self.p, job['id'])['source'], 1)

    def test_a_job_without_alternates_keeps_the_old_words(self):
        job = pc.add(self.p, row('a', '1080p'), movie(), 'movie', 'Dune')
        status = pc.run_one(self.p, job, lambda i, r: (_ for _ in ()).throw(RuntimeError('x')), base=self.base, notify=lambda h, t: self.told.append((h, t)))
        self.assertEqual((status, self.told[0][0]), ('failed', "Couldn't save to this %s" % ('PC' if os.name == 'nt' else 'iPhone')))


class Rows(PcCase):
    def test_the_row_says_which_source_is_being_tried(self):
        job = self.job()
        pc.update(self.p, job['id'], status='working', source=2, fetch=37, fetch_service='Real-Debrid')
        rows = pc.active_rows(self.p)
        self.assertEqual(rows[0]['trying'], 'Trying another source (2 of 3)')
        self.assertIn('Trying another source (2 of 3)', rows[0]['peer_line'] if rows[0]['total'] else rows[0]['line'])
        self.assertIn('Real-Debrid is fetching it', rows[0]['speed'])
        pc.update(self.p, job['id'], source=1)
        self.assertEqual(pc.active_rows(self.p)[0]['trying'], '')

    def test_the_transfers_row_for_a_premiumize_job_says_it(self):
        words = transfer_rows.describe({'id': 'pm:1', 'title': 'Dune', 'state': 'running', 'cloud': True, 'dest': 'premiumize', 'trying': 'Trying another source (2 of 3)'})['words']
        self.assertEqual(words, 'Trying another source (2 of 3)')
        self.assertEqual(transfer_rows.describe({'id': 'pm:1', 'title': 'Dune', 'state': 'running', 'cloud': True, 'dest': 'premiumize'})['words'], 'Premiumize is fetching it')

    def test_the_drive_card_says_it(self):
        card = work_state._copy({'jobs': [{'hash': 'a', 'name': 'x', 'status': 'fetching', 'source': 2}], 'current': {'stage': 'fetching', 'name': 'Dune', 'sent': 10, 'total': 100, 'source': 2}}, 1000)
        self.assertEqual(card['step'], 'Trying another source (2 of 3)')
        card = work_state._copy({'jobs': [{'hash': 'a', 'name': 'x', 'status': 'fetching'}], 'current': {'stage': 'fetching', 'name': 'Dune', 'sent': 10, 'total': 100}}, 1000)
        self.assertEqual(card['step'], 'AllDebrid is fetching it')


class Premiumize(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        self.deleted, self.sent, self.listing = [], [], {}

    def call(self, method, path, data=None):
        if path.endswith('/list'):
            return {'transfers': [dict(v, id=k) for k, v in self.listing.items()]}
        if path.endswith('/delete'):
            self.deleted.append(data['id'])
        return {'status': 'success'}

    def send(self, digest, kind, title):
        self.sent.append(digest)
        return {'transfer': 't%d' % (len(self.sent) + 1)}

    def start(self):
        alts = [fb.small(row(h, '1080p')) for h in 'bc']
        pt.add(self.p, 't1', 'movie', 'Dune', digest=H['a'], alternates=alts, name='first', now=1000)

    def test_a_transfer_that_errors_is_deleted_and_the_next_source_sent(self):
        self.start()
        self.listing = {'t1': {'status': 'error', 'progress': 0}}
        ended = pt.poll(self.p, self.call, send=self.send, now=1010)
        self.assertEqual([(j['id'], how) for j, how in ended], [('t2', 'switched')])
        self.assertEqual((self.deleted, self.sent), (['t1'], [H['b']]))
        row_ = pt.active_rows(self.p)[0]
        self.assertEqual(row_['trying'], 'Trying another source (2 of 3)')
        self.assertEqual(row_['line'], 'Trying another source (2 of 3)')

    def test_a_transfer_that_stands_still_for_two_minutes_is_replaced_but_one_that_moves_is_kept(self):
        self.start()
        self.listing = {'t1': {'status': 'running', 'progress': 0.1}}
        self.assertEqual(pt.poll(self.p, self.call, send=self.send, now=1010), [])
        self.listing = {'t1': {'status': 'running', 'progress': 0.2}}
        self.assertEqual(pt.poll(self.p, self.call, send=self.send, now=1100), [])
        self.assertEqual(pt.poll(self.p, self.call, send=self.send, now=1200), [])      # 100 s since it last moved
        ended = pt.poll(self.p, self.call, send=self.send, now=1230)
        self.assertEqual([how for _, how in ended], ['switched'])
        self.assertEqual(self.deleted, ['t1'])

    def test_all_three_failing_ends_with_the_exact_words(self):
        self.start()
        for number, now in ((1, 1010), (2, 1020)):
            self.listing = {'t%d' % number: {'status': 'error'}}
            self.assertEqual([how for _, how in pt.poll(self.p, self.call, send=self.send, now=now)], ['switched'])
        self.listing = {'t3': {'status': 'timeout'}}
        ended = pt.poll(self.p, self.call, send=self.send, now=1030)
        self.assertEqual([how for _, how in ended], ['failed'])
        self.assertEqual(ended[0][0]['error'], WORDS)
        self.assertEqual(self.deleted, ['t1', 't2', 't3'])
        self.assertEqual(self.sent, [H['b'], H['c']])
        self.assertEqual(pt.active_rows(self.p), [])

    def test_a_transfer_without_alternates_behaves_as_before(self):
        pt.add(self.p, 'x', 'movie', 'Dune')
        self.listing = {'x': {'status': 'error'}}
        self.assertEqual([how for _, how in pt.poll(self.p, self.call, send=self.send)], ['failed'])
        self.assertEqual(self.deleted, [])

    def test_a_download_to_premiumize_cloud_keeps_its_alternates(self):
        import premiumize_cloud
        queue = d.make_queue(self.p, route=lambda kind: 'premiumize')
        item = dict(row('a', '1080p'), alternates=[fb.small(row('b', '1080p'))])
        with patch.object(premiumize_cloud, 'send', return_value={'status': 'sent', 'transfer': 't9', 'destination': 'premiumize'}):
            queue(item, movie(), '')
        saved = pt.load(self.p)['jobs'][0]
        self.assertEqual((saved['alternates'][0]['torrent_hash'], saved['source']), (H['b'], 1))


class DriveRoute(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = tmp.name
        self.deleted = []

    def api(self, answer):
        outer = self

        class Api(object):
            def status(self, ident):
                return answer

            def created(self, ident):
                return 2000

            def delete(self, ident):
                outer.deleted.append(ident)
        return Api()

    def job(self, quality='1080p'):
        alts = [fb.small(row('b', '1080p')), fb.small(row('c', '720p'))]
        job = debrid_drive.queue(self.p, {'id': H['a'], 'name': 'first'}, 'movie', 'Dune', quality=quality, cleanup=True, alternates=alts)
        job.update(status='fetching', magnet='tb:11', polled=0, added=1000)
        return job

    def test_the_job_keeps_its_alternates_small(self):
        job = self.job()
        self.assertEqual((job['source'], [a['torrent_hash'][0] for a in job['alternates']]), (1, ['b', 'c']))
        self.assertTrue(all(set(a) <= set(fb.KEYS) for a in job['alternates']))

    def test_a_failed_fetch_moves_to_the_next_source_and_removes_the_dead_magnet(self):
        job = self.job()
        changed, ended = debrid_drive.poll_fetching([job], self.api((alldebrid.FAILED, 0.0, 'failed')), clock=lambda: 3000)
        self.assertEqual(ended, [])
        self.assertEqual((job['status'], job['hash'], job['source']), ('new', H['b'], 2))
        self.assertNotIn('magnet', job)
        self.assertEqual(self.deleted, ['tb:11'])
        self.assertEqual(download_fallback_words(job), 'Trying another source (2 of 3)')

    def test_a_fetch_standing_still_for_two_minutes_moves_on_and_a_lower_quality_follows_the_same_quality(self):
        job = self.job()
        api = self.api((2, 0.2, 'downloading'))
        debrid_drive.poll_fetching([job], api, clock=lambda: 3000)
        self.assertEqual(job['status'], 'fetching')
        debrid_drive.poll_fetching([job], api, clock=lambda: 3100)      # 100 s: still waiting
        self.assertEqual(job['status'], 'fetching')
        debrid_drive.poll_fetching([job], api, clock=lambda: 3125)
        self.assertEqual((job['status'], job['hash'], job['source']), ('new', H['b'], 2))
        job.update(status='fetching', magnet='tb:12', polled=0)
        debrid_drive.poll_fetching([job], api, clock=lambda: 4000)
        debrid_drive.poll_fetching([job], api, clock=lambda: 4125)
        self.assertEqual((job['status'], job['hash'], job['source'], job['quality']), ('new', H['c'], 3, '720p'))

    def test_all_three_failing_ends_with_the_exact_words(self):
        job = self.job()
        api = self.api((alldebrid.FAILED, 0.0, 'failed'))
        for n in range(2):
            debrid_drive.poll_fetching([job], api, clock=lambda: 3000)
            job.update(status='fetching', magnet='tb:2%d' % n, polled=0)
        changed, ended = debrid_drive.poll_fetching([job], api, clock=lambda: 3000)
        self.assertEqual(ended, [job])
        self.assertEqual((job['status'], job['error']), ('failed', WORDS))
        self.assertEqual(len(self.deleted), 2)       # the first two; the last one stays on the failed job's record

    def test_a_job_without_alternates_keeps_its_long_wait(self):
        job = debrid_drive.queue(self.p, {'id': H['a'], 'name': 'x'}, 'movie', 'Dune')
        job.update(status='fetching', magnet='tb:1', polled=0)
        api = self.api((2, 0.2, 'downloading'))
        debrid_drive.poll_fetching([job], api, clock=lambda: 3000)
        debrid_drive.poll_fetching([job], api, clock=lambda: 3200)
        self.assertEqual(job['status'], 'fetching')

    def test_the_own_download_route_queues_with_the_alternates(self):
        queue = d.make_queue(self.p, route=lambda kind: 'drive')
        item = dict(row('a', '1080p'), alternates=[fb.small(row('b', '1080p'))])
        queue(item, movie(), '1080p')
        saved = debrid_drive.load(self.p)['jobs'][0]
        self.assertEqual((saved['source'], saved['alternates'][0]['torrent_hash']), (1, H['b']))


def download_fallback_words(job):
    return fb.words(job, 'Waiting for AllDebrid')


class Alternates(unittest.TestCase):
    def test_same_quality_first_then_the_next_quality_down_up_to_two_and_never_up(self):
        ranked = [row('d', '4k'), row('a', '1080p'), row('c', '720p'), row('b', '1080p'), row('e', 'sd'), dict(row('f', '1080p'), torrent_hash='')]
        chosen = ranked[1]
        self.assertEqual([a['torrent_hash'][0] for a in fb.alternates(ranked, chosen)], ['b', 'c'])
        self.assertEqual([a['torrent_hash'][0] for a in fb.alternates(ranked, ranked[2])], ['e'])

    def test_download_hands_the_alternates_to_the_queue(self):
        seen = []
        ranked_rows = [row('a', '1080p', seeders=50), row('b', '1080p'), row('c', '720p'), row('d', '4k')]
        pool = [type('S', (), {'name': 'debrid', 'label': 'AllDebrid', 'make': lambda self: type('A', (), {'client': type('C', (), {'cached': lambda s, h: {x: True for x in h}})()})()})()]
        out = d.run(movie(), lambda r, cancel=None, timeout=0: ('ok', list(ranked_rows), {'a': 'ok'}), pool,
                    lambda item, request, quality: seen.append(item) or {'hash': item['torrent_hash']}, choose=lambda ranked: '1080p')
        self.assertEqual(out.kind, d.QUEUED)
        self.assertEqual(len(seen[0]['alternates']), 2)
        self.assertEqual(seen[0]['alternates'][0]['quality'], '1080p')
        self.assertEqual(seen[0]['alternates'][1]['quality'], '720p')


class NoSources(unittest.TestCase):
    """Nothing found while a service is signed in: the card shows every quality as Not found and waits for Close; the sign-in dialog is only for no service."""
    def deps(self, **more):
        self.log = []

        class Sheet(object):
            def end(inner, kind):
                self.log.append(('end', kind))

            def wait_closed(inner):
                self.log.append(('wait',))

            def cancelled(inner):
                return False
        self.sheet = Sheet()
        state = {'sheet': self.sheet}
        return dict({'pool': [object()], 'search': lambda request, cancel=None, timeout=0: ('empty', [], {'a': 'empty'}), 'profile': tempfile.gettempdir(), 'request': movie(),
                     'notice': lambda a, b: self.log.append(('notice', a)), 'chooser': (lambda ranked: '', lambda: self.log.append(('closed',)), state)}, **more)

    def test_no_sources_with_a_service_ends_the_card_and_is_handled(self):
        self.assertTrue(d.start_one({'type': 'movie', 'title': 'Dune'}, self.deps()))
        self.assertEqual(self.log, [('end', 'none'), ('wait',), ('closed',)])

    def test_stream_card_text_is_not_found_for_every_quality(self):
        import stream_quality
        cards = stream_quality.model([])
        self.assertEqual([c['found'] for c in cards], [False] * 4)

    def test_no_service_still_hands_back_for_the_sign_in_message(self):
        self.assertFalse(d.start_one({'type': 'movie', 'title': 'Dune'}, self.deps(pool=[])))
        self.assertNotIn(('end', 'none'), self.log)

    def test_a_season_with_no_sources_is_handled_the_same_way(self):
        deps = self.deps(request_for=lambda n: dict(movie(), media_type='episode', season='1', episode=str(n), show_title='Show'))
        self.assertTrue(d.start_season({'title': 'Show', 'season': '1', 'tmdb': '1'}, [1, 2], deps=deps))
        self.assertIn(('end', 'none'), self.log)

    def test_with_no_card_a_notice_says_so(self):
        deps = self.deps()
        deps['chooser'] = (None, lambda: None, {'sheet': None})
        self.assertTrue(d.start_one({'type': 'movie', 'title': 'Dune'}, deps))
        self.assertEqual(self.log, [('notice', 'No sources found')])


class Routing(PcCase):
    def test_the_pc_queue_keeps_the_alternates_on_the_job_not_in_the_item(self):
        queue = d.make_queue(self.p, route=lambda kind: 'pc')
        item = dict(row('a', '1080p'), alternates=[fb.small(row('b', '1080p')), fb.small(row('c', '720p'))])
        job = queue(item, movie(), '')
        saved = pc.get(d.state_dir(self.p), job['id'])
        self.assertEqual((saved['source'], len(saved['alternates'])), (1, 2))
        self.assertNotIn('alternates', saved['item'])


if __name__ == '__main__':
    unittest.main()

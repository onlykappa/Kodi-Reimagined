"""Why a check found nothing (check_verdict.py): each verdict from what a check saw, the words for it, and the one log line."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, socket, sys, tempfile, unittest, urllib.error
import shared_files
ROOT = str(shared_files.BOOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'resources', 'lib'))
import check_verdict as v
import own_providers as op
import providers_board as board
import providers_page as pp
import stream_providers as sp
import hosted_providers as hp
import torrent_gate  # noqa: E402
torrent_gate.needed = lambda profile=None: False

NOW = 1_800_000_000
TITLE = 'Heat 1995 1080p'


class Site:
    name = 'fake'
    def __init__(self, rows=(), bad=False):
        self.rows, self.bad = list(rows), bad
    def applies(self, request):
        return True
    def plan(self, request):
        return ['http://x/1']
    def parse(self, text, request):
        if self.bad:
            raise ValueError('layout changed')
        return self.rows


def row(name=TITLE, seeders=5):
    return {'name': name, 'title': name, 'torrent_hash': 'a' * 40, 'seeders': seeders, 'size': 2 * 1024 ** 3}


def refused(code):
    return urllib.error.HTTPError('https://x', code, 'no', {}, None)


def check(site, answer='page'):
    def fetch(url, timeout):
        if isinstance(answer, Exception):
            raise answer
        return answer
    return sp.check(site, fetch, now=NOW)


class Verdicts(unittest.TestCase):
    def test_each_thing_a_check_can_see_has_its_own_verdict(self):
        for record, want in ((check(Site(), urllib.error.URLError('down')), v.NO_ANSWER), (check(Site(), socket.timeout()), v.NO_ANSWER),
                             (check(Site(), refused(503)), v.NO_ANSWER), (check(Site(), refused(403)), v.REFUSES), (check(Site(), refused(451)), v.REFUSES),
                             (check(Site(), '<title>Just a moment...</title>'), v.REFUSES), (check(Site(bad=True)), v.CHANGED), (check(Site(), refused(404)), v.CHANGED),
                             (check(Site()), v.EMPTY), (check(Site([row('Another Film 2001 1080p')])), v.NO_MATCH), (check(Site([row(seeders=0)])), v.NO_SEEDERS),
                             (check(Site([row()])), '')):
            self.assertEqual(record['verdict'], want, record)

    def test_the_evidence_counts_what_was_read(self):
        record = check(Site([row(seeders=0), row('Another Film 2001 1080p')]))
        proof = record['evidence']
        self.assertEqual((proof['http'], proof['mark'], proof['moved'], proof['entries'], proof['matched'], proof['seeded'], proof['tried']), (200, True, False, 2, 1, 0, 1))
        said = v.line('fake', record)
        self.assertIn('verdict=no-seeders', said)
        self.assertIn('entries=2 matched=1 seeded=0', said)
        for private in ('Heat', 'http://', 'aaaa'):
            self.assertNotIn(private, said)

    def test_a_silent_site_is_compared_with_two_working_providers(self):
        records = {'a': {'verdict': v.NO_ANSWER, 'state': 'failed'}, 'b': {'state': 'working', 'verdict': ''}, 'd': {'state': 'working'}}
        self.assertEqual(v.settle(records), [])
        self.assertEqual((pp.verdict_line(records['a']), records['a']['alone']), ('Site did not answer', False))
        self.assertIn('It may be down', pp.verdict_text('A', records['a']))
        records = {'a': {'verdict': v.NO_ANSWER, 'state': 'failed'}, 'c': {'verdict': v.NO_ANSWER, 'state': 'failed'}}
        self.assertEqual(v.settle(records), ['a', 'c'])
        self.assertEqual(pp.verdict_line(records['a']), 'No answer: internet or VPN?')
        self.assertIn('uncertain', pp.verdict_text('A', records['a']))
        self.assertNotIn('down', pp.verdict_text('A', records['a']))

    def test_the_end_of_a_run_is_saved(self):
        profile = tempfile.mkdtemp()
        sp.save(profile, {'yts': {'at': NOW, 'state': 'failed', 'verdict': v.NO_ANSWER}, 'rutor': {'at': NOW, 'state': 'working', 'verdict': ''}, 'apibay': {'at': NOW, 'state': 'working'}})
        board.conclude(profile, [('debrid', 'yts'), ('debrid', 'rutor'), ('debrid', 'apibay')])
        self.assertIs(sp.load(profile)['yts']['alone'], False)

    def test_live_sites_get_the_same_verdicts(self):
        class Live:
            key = 'x'
            def __init__(self, events=None, error=None):
                self._events, self._error = events, error
            def events(self, fetch):
                if self._error:
                    raise self._error
                return self._events
            def streams(self, event, fetch):
                fetch('https://x')
                return []
        games = [{'title': 'A v B', 'start': NOW - 3600, 'league': 'NBA'}]      # surely on: only then does "no stream" say something about the site
        for site, want in ((Live(error=urllib.error.URLError('x')), v.NO_ANSWER), (Live(error=refused(429)), v.REFUSES), (Live(error=ValueError()), v.CHANGED),
                           (Live(games), v.NO_STREAM)):
            self.assertEqual(op.check(site, lambda url, headers=None: ('', ''), now=NOW)['verdict'], want)
        record = op.check(Live(games), lambda url, headers=None: ('', ''), now=NOW)
        self.assertEqual((record['evidence']['listed'], record['evidence']['tried'], record['evidence']['stage']), (1, 1, 'page'))

    def test_free_files_get_the_same_verdicts(self):
        for state, kind, seen, want in (('blocked', '', [403], v.REFUSES), ('vpn', '', [200], v.REFUSES), ('failed', '', [0], v.NO_ANSWER), ('broken', '', [200], v.NO_MATCH),
                                        ('broken', '', [404], v.CHANGED), ('failed', '', [200], v.CHANGED), ('working', '', [200], ''), ('failed', 'time-limit', [200], '')):
            self.assertEqual(hp.verdict_of('archive', state, kind, seen), want, (state, seen))

    def test_one_silent_site_is_judged_by_what_answered_lately(self):
        import time
        silent = {'state': 'failed', 'verdict': v.NO_ANSWER}
        for age, want in ((60, False), (3600, True), (None, True)):      # another answered a minute ago, an hour ago, never
            with tempfile.TemporaryDirectory() as profile:
                data = {'limetorrents': dict(silent, at=int(time.time()))}
                if age is not None:
                    data['kick4ss'] = {'state': 'working', 'at': int(time.time()) - age}
                    data['apibay'] = {'state': 'working', 'at': int(time.time()) - age}
                sp.save(profile, data)
                board.conclude(profile, [('debrid', 'limetorrents')])
                saved = sp.load(profile)
                self.assertIs(saved['limetorrents']['alone'], want, age)
                self.assertNotIn('alone', saved.get('kick4ss', {}))


if __name__ == '__main__':
    unittest.main()

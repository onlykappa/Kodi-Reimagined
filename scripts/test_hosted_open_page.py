"""The hosted files of a film are looked for while its page is open, and its Play takes them over (hosted_open_page.py; Sir, 2026-12-31). The sites are made up. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import json
import sys
import threading
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
if str(shared_files.LIB) not in sys.path:
    sys.path.insert(0, str(shared_files.LIB))
import hosted_open_page as hp  # noqa: E402
import hosted_shelf  # noqa: E402
import hosted_sources as hs  # noqa: E402
import own_pipeline  # noqa: E402
import stremio_source  # noqa: E402

KEY = 'movie:603::'
RANK = lambda items: own_pipeline.rank(items)


def file(quality, name='a', gb=2.0):
    return {'url': 'https://%s.example/%s.mkv' % (name, quality), 'quality': quality, 'size': int(gb * (1 << 30)), 'name': name, 'headers': {}, 'site': 'made up'}


class Home(object):
    def __init__(self):
        self.values, self.lock = {}, threading.Lock()

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value

    def clearProperty(self, name):
        self.values.pop(name, None)


class Scan(object):
    """A made-up hosted_sources.Scan: `finds` is a list of (seconds, file)."""
    def __init__(self, finds=(), clean=False):
        self.shelf, self.outcome, self.stopped, self.vpn_refused = hosted_shelf.Shelf(30), {}, False, False
        self.shelf.lanes, self.clean = 1, clean
        threading.Thread(target=self._run, args=(list(finds),), daemon=True).start()

    def _run(self, finds):
        for seconds, item in finds:
            end = time.monotonic() + seconds
            while time.monotonic() < end and not self.stopped:
                time.sleep(.01)
            if self.stopped:
                break
            self.shelf.add(item)
        self.outcome['clean_none'] = self.clean and not self.shelf.files
        self.shelf.lanes = 0

    def busy(self):
        return self.shelf.looking()

    def stop(self):
        self.stopped = True
        self.shelf.closed.set()


class Case(unittest.TestCase):
    def setUp(self):
        self.home, self.now, self.asked, self.lines = Home(), [time.time()], [], []
        self.clock = lambda: self.now[0]

    def look(self, scan, cancel=lambda: False, **more):
        return hp.look(KEY, {'title': 'x'}, cancel, self.home, lambda request, stop: scan, log=self.lines.append, clock=self.clock, **more)

    def take(self, part=None, begin=None, opens=lambda item, timeout: True):
        def parts(name):
            self.asked.append(name)
            return part(name) if part else Scan()

        def whole():
            self.asked.append('all')
            return begin() if begin else Scan()
        with mock.patch.object(hp.Taken, '__init__', _with(opens)):
            taken = hp.take(KEY, self.home, whole, parts, clock=self.clock)
        if taken is not None:
            self.addCleanup(taken.stop)
        return taken


def _with(opens, real=hp.Taken.__init__):
    return lambda self, *a, **k: real(self, *a, **dict(k, opens=opens))


class Page(Case):
    def test_every_quality_is_kept_and_no_address_goes_into_the_log(self):
        self.assertEqual(self.look(Scan([(0, file('1080p')), (.05, file('2160p')), (.05, file('1080p', 'b'))])), 3)
        self.assertNotIn('example', ''.join(self.lines))
        taken = self.take()
        self.assertEqual({q: f['name'] for q, f in taken.shelf.boxes().items()}, {'1080p': 'a', '4k': 'a'})
        self.assertEqual(self.asked, ['111477'])      # only the one the page left out

    def test_once_per_film_in_ten_minutes(self):
        self.assertTrue(hp.due(self.home, KEY, self.clock))
        self.look(Scan())
        self.assertEqual([hp.due(self.home, KEY, self.clock), hp.due(self.home, 'movie:1::', self.clock), hp.due(self.home, '', self.clock)], [False, True, False])
        self.now[0] += hp.FRESH + 1
        self.assertTrue(hp.due(self.home, KEY, self.clock))
        hp.seen(self.home, KEY, self.clock)      # a play that asked the sites itself counts too
        self.assertFalse(hp.due(self.home, KEY, self.clock))

    def test_leaving_the_page_ends_it_at_once_and_what_was_found_stays(self):
        scan, gone = Scan([(0, file('1080p')), (20, file('720p'))]), threading.Event()
        threading.Timer(.4, gone.set).start()
        began = time.monotonic()
        self.assertEqual(self.look(scan, gone.is_set), 1)
        self.assertLess(time.monotonic() - began, 3)
        self.assertTrue(scan.stopped)
        taken = self.take()
        self.assertIn('1080p', taken.shelf.boxes())
        self.assertEqual(self.asked, ['all'])      # it was not finished: the play looks for the rest as it always did

    def test_one_file_is_enough_for_best_match_and_for_a_kept_quality(self):
        for more, count in (({'auto': True}, 1), ({'kept': '720p'}, 2)):
            self.assertEqual(self.look(Scan([(0, file('1080p')), (.3, file('720p')), (9, file('2160p'))]), **more), count)

    def test_nothing_found(self):
        self.look(Scan(clean=True))
        self.assertIsNone(self.take().wait(3))
        self.assertEqual(self.asked, ['111477'])      # the others have just said that they have nothing
        self.asked[:] = []
        self.look(Scan())      # no clean answer: the play searches by itself
        self.assertIsNone(self.take())

    def test_only_a_few_films_are_kept_and_not_for_long(self):
        for n in range(hp.FILMS + 3):
            hp._put(self.home, str(n), {'at': 1})
        self.assertEqual(len(json.loads(self.home.getProperty(hp.PROPERTY))), hp.FILMS)
        self.look(Scan([(0, file('1080p'))]))
        self.now[0] += hp.FRESH + 1
        self.assertIsNone(self.take())

    def test_the_count_is_of_the_last_hour(self):
        count = hp.Count(self.clock)
        self.assertEqual([count.one(), count.one()], [1, 2])
        self.now[0] += 3601
        self.assertEqual(count.one(), 1)


class Play(Case):
    def test_play_in_the_middle_of_the_search_has_its_box_at_once_and_the_rest_later(self):
        page = threading.Thread(target=self.look, args=(Scan([(0, file('1080p')), (1.2, file('720p'))]),), daemon=True)
        page.start()
        time.sleep(.5)
        began = time.monotonic()
        taken = self.take()
        self.assertEqual(taken.wait(5, offers=True)['quality'], '1080p')
        self.assertLess(time.monotonic() - began, .5)
        self.assertEqual(self.asked, ['111477'])
        page.join(5)
        time.sleep(.4)
        self.assertEqual(sorted(taken.shelf.boxes(checked=True)), ['1080p', '720p'])
        self.assertFalse(taken.busy())

    def test_files_checked_a_while_ago_have_their_box_at_once_and_are_looked_at_again(self):
        self.look(Scan([(0, file('1080p')), (0, file('1080p', 'b')), (0, file('720p'))]))
        self.now[0] += 60
        go = threading.Event()

        def opens(item, timeout):
            go.wait(5)
            return item['name'] == 'b'      # the first one is gone, and so is the only one in 720p
        taken = self.take(opens=opens)
        rows = hosted_shelf.Rows(taken.shelf, RANK)
        self.assertEqual({row['quality']: (row['size'], rows.unmarked(row)) for row in rows}, {'1080p': (2.0, True), '720p': (2.0, True)})
        go.set()
        self.assertTrue(taken.shelf.settle('1080p', lambda: False))
        self.assertEqual(taken.shelf.boxes()['1080p']['name'], 'b')
        self.assertFalse(taken.shelf.settle('720p', lambda: False))

    def test_when_none_opens_any_more_the_sites_are_asked_again(self):
        self.look(Scan([(0, file('1080p'))]))
        self.now[0] += 60
        taken = self.take(part=lambda name: Scan([(0, file('1080p', 'new'))]) if name == 'rest' else Scan(), opens=lambda item, timeout: False)
        self.assertEqual(taken.wait(5)['name'], 'new')
        self.assertEqual(self.asked, ['111477', 'rest'])

    def test_the_file_of_111477_comes_beside_them(self):
        self.look(Scan([(0, file('1080p'))]))
        taken = self.take(part=lambda name: Scan([(.2, file('2160p', 'eleven'))]))
        taken.shelf.asked.set()
        time.sleep(.7)
        self.assertEqual(sorted(taken.shelf.boxes(checked=True)), ['1080p', '4k'])
        self.assertTrue(taken.scans[0].shelf.asked.is_set())

    def test_a_tap_is_passed_on_and_waits_only_for_who_may_have_that_quality(self):
        self.look(Scan([(0, file('1080p'))]))
        own = Scan([(1.0, file('2160p', 'eleven')), (9, file('480p'))])
        taken = self.take(part=lambda name: own)
        self.assertTrue(taken.shelf.settle('4k', lambda: False))      # not checked yet, and no box: that site still looks
        seen = []
        threading.Timer(.4, lambda: (seen.append(own.shelf.tapped), hosted_shelf.Lane(own.shelf, 0).left({'sd'}))).start()
        began = time.monotonic()
        self.assertFalse(taken.shelf.settle('720p', lambda: False))
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(seen, ['720p'])
        taken.stop()

    def test_back_on_the_card_ends_everything(self):
        self.look(Scan([(0, file('1080p'))]))
        taken = self.take(part=lambda name: Scan([(9, file('2160p'))]))
        self.assertIsNone(taken.wait(5, check=lambda: True))
        self.assertTrue(taken.scans[0].stopped)

    def test_the_card_and_the_play_work_with_it(self):
        self.look(Scan([(0, file('1080p')), (0, file('720p'))]))
        self.now[0] += 60
        result = hs.play_result(self.take(), own_pipeline.Result(own_pipeline.NONE), ask=lambda rows: '720p', rank=RANK, hold=5)
        self.assertEqual((result.kind, result.quality, result.url), (own_pipeline.PLAY, '720p', file('720p')['url']))


class Parts(unittest.TestCase):
    """Which sites one search may ask."""
    def lanes(self, **more):
        asked = []

        def outside(request, endpoints=None, **k):
            asked.extend((e[2] if len(e) > 2 else {}).get('site') or 'sootio' for e in endpoints or stremio_source.ENDPOINTS)
            return []
        kept = []
        with mock.patch.object(hs, 'scan_4khdhub', lambda *a, **k: asked.append('4khdhub')), mock.patch('archive_sources.scan', lambda *a, **k: asked.append('archive')), \
                mock.patch.object(stremio_source, 'scan', outside), mock.patch.object(hs, 'remember', lambda *a: kept.append(1)), mock.patch('hosted_providers.is_on', lambda *a: True), \
                mock.patch('free_http.check', lambda *a: ('ok', '')), mock.patch('free_http.OK', 'ok'), mock.patch('free_http.p2p_state', lambda *a: 'off'):
            hs.scan({'media_type': 'movie', 'title': 'x', 'year': 2000, 'imdb': 'tt1'}, fetch=lambda *a, **k: {}, has_debrid=False, seconds=5, **more)
        return sorted(asked)

    def test_the_page_never_asks_111477_and_play_asks_it_alone(self):
        self.assertEqual(self.lanes(), ['111477', '4khdhub', 'archive', 'sootio'])
        self.assertEqual(self.lanes(part='rest'), ['4khdhub', 'archive', 'sootio'])
        self.assertEqual(self.lanes(part='111477'), ['111477'])


if __name__ == '__main__':
    unittest.main()

"""Hosted files by quality (Sir 2026-12-29): the card debrid and P2P use takes hosted files too. The first file comes as fast as before and nothing more is asked
until the card waits for a tap; then the other qualities fill in, and the tapped one is what plays. Made-up pages from test_hosted_sources; no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import test_hosted_sources as base  # noqa: E402  (puts the app's lib folder on the path)
import hosted_shelf  # noqa: E402
import hosted_sources as h  # noqa: E402
import own_pipeline  # noqa: E402
import stream_quality  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402

GB = base.GB
PAGE = '<html>' + ''.join([
    base.movie_row('Big Film (2023) 2160p BluRay HEVC', '30.5', 'uhd'),
    base.movie_row('Big Film (2023) 1080p WEB-DL x265', '6.0', 'good'),
    base.movie_row('Big Film (2023) 1080p WEBRip x265', '2.5', 'small'),
    base.movie_row('Big Film (2023) 720p WEB-DL x264', '2.0', 'seven'),
]) + '</html>'
RANK = lambda items: own_pipeline.rank(items)


def world(dead=()):
    """Big Film with a 4K, two 1080p and a 720p row; every file opens except those in `dead`."""
    made = base.full_world()
    made.routes[base.BASE + '/big-film-movie-1/'] = base.reply(200, PAGE)
    for name, size in (('uhd', 30.5), ('good', 6.0), ('small', 2.5), ('seven', 2.0)):
        made.routes[base.GATE % name] = base.reply(200, base.gate_page(base.HUB % name))
        made.routes[base.HUB % name] = base.reply(200, '<a href="%s">Generate Direct Download Link</a>' % (base.BUTTONS % name))
        made.routes[base.BUTTONS % name] = base.reply(200, base.BUTTON_PAGE % (name, name))
        for file in (name, name + '-fsl'):
            made.routes[base.FILE % file] = base.reply(404) if name in dead else base.file_ok(size)
    return made


def gates(made):
    return [url.rsplit('=', 1)[1] for url, _ in made.calls if url.startswith(base.GATE.split('%')[0])]


def until(true, seconds=10):
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end:
        time.sleep(0.05)
    return true()


class Base(unittest.TestCase):
    def setUp(self):
        h._rest.clear()
        h._host_rest.clear()
        h._file_waits.clear()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.scans = []
        self.addCleanup(lambda: [scan.stop() for scan in self.scans])

    def scan(self, made, **kw):
        scan = h.Scan(base.request(**kw), fetch=made, has_debrid=False, profile=self.folder, last_resort=False)
        self.scans.append(scan)
        return scan


class Collecting(Base):
    def test_with_no_card_waiting_only_the_first_file_is_asked_for(self):
        made = world()
        scan = self.scan(made)
        found = scan.wait(10)
        self.assertEqual(found['quality'], '1080p')
        time.sleep(0.5)
        self.assertEqual(gates(made), ['good'])
        scan.stop()
        time.sleep(0.3)
        self.assertEqual(gates(made), ['good'])

    def test_a_waiting_card_gets_every_quality_and_no_row_is_asked_twice(self):
        made = world()
        scan = self.scan(made)
        scan.wait(10)
        rows = hosted_shelf.Rows(scan.shelf, RANK)
        self.assertEqual([row['quality'] for row in rows], ['1080p'])
        self.assertEqual(rows.pending(), {'4k', '720p', 'sd'})      # still looking: not "Not found" yet
        drawn = []
        rows.later(lambda now: drawn.append(sorted(row['quality'] for row in now)), pause=0.02)
        self.assertTrue(until(lambda: not scan.shelf.looking() and drawn and len(drawn[-1]) == 3), drawn)      # the last redraw comes just after the looking ends
        self.assertEqual(drawn[-1], ['1080p', '4k', '720p'])
        self.assertEqual(rows.pending(), set())
        self.assertEqual(sorted(gates(made)), ['good', 'seven', 'uhd'])      # 'small' is a second 1080p: not asked

    def test_a_dead_quality_gets_no_box(self):
        made = world(dead=('uhd',))
        scan = self.scan(made)
        scan.wait(10)
        rows = hosted_shelf.Rows(scan.shelf, RANK)
        rows.later(lambda now: None, pause=0.02)
        self.assertTrue(until(lambda: not scan.shelf.looking()))
        rows.fill()
        self.assertEqual(sorted(row['quality'] for row in rows), ['1080p', '720p'])

    def test_the_quality_kept_for_the_season_is_looked_at_first(self):
        rows = [{'quality': q, 'gb': 2.0} for q in ('2160p', '720p', '1080p')]
        self.assertEqual([r['quality'] for r in h.order_rows(rows, True)], ['1080p', '720p', '2160p'])
        self.assertEqual([r['quality'] for r in h.order_rows(rows, True, '4k')], ['2160p', '1080p', '720p'])


class Picking(Base):
    def play(self, made, ask, previous=own_pipeline.NONE):
        scan = self.scan(made)
        return h.play_result(scan, own_pipeline.Result(previous), ask=ask, rank=RANK), scan

    def every_box(self, pick):
        """A card that waits until the looking is over, then taps `pick`."""
        def ask(rows):
            rows.later(lambda now: None, pause=0.02)
            self.assertTrue(until(lambda: not rows.shelf.looking()))
            rows.fill()
            return pick
        return ask

    def test_the_tapped_quality_is_what_plays(self):
        for pick, file in (('720p', 'seven'), ('4k', 'uhd'), ('1080p', 'good')):
            h._host_rest.clear()
            result, scan = self.play(world(), self.every_box(pick))
            self.assertEqual(result.kind, own_pipeline.PLAY, pick)
            self.assertIn('/%s' % file, result.url)
            self.assertEqual((result.quality, result.wanted, result.item['quality']), (pick, pick, pick))
            self.assertTrue(scan._stop.is_set())      # nothing more is asked once it is settled

    def test_a_file_that_will_not_open_is_never_swapped_for_another_quality(self):
        result, _ = self.play(world(), self.every_box('720p'))
        self.assertIsNone(result.item['next_file']())

    def test_best_match_is_the_ranked_best(self):
        result, _ = self.play(world(), self.every_box(None))
        self.assertIn('/uhd', result.url)      # with nothing known about the connection the sharpest picture is the best, as with a debrid service
        self.assertEqual((result.quality, result.wanted), ('4k', ''))

    def test_cancel_on_the_card_plays_nothing(self):
        result, scan = self.play(world(), lambda rows: own_pipeline.CANCEL)
        self.assertEqual(result.kind, own_pipeline.CANCELED)
        self.assertTrue(scan._stop.is_set())

    def test_a_broken_card_still_plays_the_file_in_hand(self):
        def ask(rows):
            raise RuntimeError('no window')
        result, _ = self.play(world(), ask)
        self.assertEqual(result.kind, own_pipeline.PLAY)
        self.assertIn('/good', result.url)

    def test_a_play_that_needs_no_file_asks_nobody(self):
        result, scan = self.play(world(), lambda rows: self.fail('asked'), previous=own_pipeline.PLAY)
        self.assertEqual(result.kind, own_pipeline.PLAY)
        self.assertEqual(result.url, '')


class Checking(Base):
    """Laptop, 2026-12-30: the list was there after 3 s, the check of its first file took 2 to 7 s more and only then the card opened. Its box opens at once; a tap waits for the check."""
    FIRST = {'url': 'https://a.example/1.mkv', 'quality': '1080p', 'size': 6.0, 'name': 'Big Film 1080p'}
    SECOND = {'url': 'https://a.example/2.mkv', 'quality': '720p', 'size': 2.0, 'name': 'Big Film 720p'}

    def play(self, good, ask, check=None, again=None):
        """`good`: the listed files that are files. Each check waits for `go`. -> (result, what was asked of whom)."""
        import threading
        import stremio_source
        self.go = threading.Event()

        def outside(request, notes=None, cancel=None, **more):
            for item in (self.FIRST, self.SECOND):
                notes['checking'](item)
                while not self.go.wait(0.02):
                    if cancel():
                        return []
                if item in good:
                    return [dict(item, url=item['url'] + '?real', size=int(item['size'] * GB), site='111477')]
                notes['checking'](item, True)
            return []
        with mock.patch.object(stremio_source, 'scan', outside), mock.patch.object(h, 'scan_4khdhub', lambda *a: None):
            scan = h.Scan(base.request(), fetch=base.World({}), has_debrid=False, profile=self.folder)
            self.scans.append(scan)
            return h.play_result(scan, own_pipeline.Result(own_pipeline.NONE), ask=ask, rank=RANK, check=check, again=again), scan

    def test_the_card_opens_before_the_check_is_over_and_the_tap_waits_for_it(self):
        for tap in ('1080p', None):
            seen = []

            def ask(rows):
                seen.append((self.go.is_set(), [(row['quality'], round(row['size'], 1), bool(row['file'].get('checking'))) for row in rows], rows.pending() >= {'1080p', '4k'}))
                self.go.set()
                return tap
            result, scan = self.play([self.FIRST], ask)
            self.assertEqual(seen, [(False, [('1080p', 6.0, True)], True)])
            self.assertEqual((result.kind, result.url.split('|')[0], result.quality), (own_pipeline.PLAY, self.FIRST['url'] + '?real', '1080p'))
            self.assertEqual(scan.found['url'], self.FIRST['url'] + '?real')      # the scan ended by itself: its link is noted

    def test_a_tapped_file_that_is_none_is_asked_again_never_swapped(self):
        asked = []

        def ask(rows):
            self.go.set()
            return '1080p'

        def again(rows, lost):
            until(lambda: not any(row['file'].get('checking') for row in rows) or rows.fill())
            asked.append((lost, [row['quality'] for row in rows]))
            return '720p'
        result, _ = self.play([self.SECOND], ask, again=again)
        self.assertEqual(asked, [('1080p', ['720p'])])
        self.assertEqual((result.kind, result.quality), (own_pipeline.PLAY, '720p'))
        result, _ = self.play([self.SECOND], ask, again=lambda rows, lost: own_pipeline.CANCEL)
        self.assertEqual(result.kind, own_pipeline.CANCELED)

    def test_a_row_that_is_still_checked_keeps_its_box_when_another_one_is_handed_over(self):
        """Reviewer, 2026-12-31: the tapped box said "did not start" while its check still ran."""
        import threading
        import hosted_shelf
        shelf, slow = hosted_shelf.Shelf(20), threading.Event()
        shelf.lanes = 1
        rows = [{'gate': 'g%d' % n, 'gb': 2.0, 'quality': quality, 'label': 'row'} for n, quality in enumerate(('1080p', '720p'))]

        def walk(row, *a, **k):
            if row['gate'] == 'g0':
                slow.wait(5)
            return {'url': 'https://files.example/' + row['gate'], 'size': 2 * GB}

        def work(own):
            return h._open_rows(rows, '', None, None, time.monotonic() + 20, time.monotonic, lambda text: None, own['tell'], checking=lambda row, over=False: own['checking'](row, over))
        with mock.patch.object(h, '_walk', walk), mock.patch.object(h, 'ROW_WAIT', .05):
            worker = threading.Thread(target=h._side_by_side, args=([('4khdhub', work, 0.0)], lambda: False, time.monotonic() + 20, time.monotonic, lambda text: None, {}), kwargs={'shelf': shelf}, daemon=True)
            worker.start()
            self.assertTrue(until(lambda: '720p' in shelf.boxes(checked=True)))
            self.assertIn('1080p', shelf.boxes())
            threading.Timer(.3, slow.set).start()
            self.assertTrue(shelf.settle('1080p', lambda: False))
            shelf.closed.set()
            worker.join(5)

    def opened_on_a_checked_file(self, tap, ends=None, check=None, again=None, failed=()):
        """The card opens on a checked 720p while another source still checks a 1080p. `ends`: after .3 s that is a file (True) or none (False); None: the check never ends."""
        import threading
        import hosted_shelf
        shelf = hosted_shelf.Shelf(30)
        shelf.lanes = 1
        shelf.offer('other', dict(self.FIRST))
        good = dict(self.SECOND, size=int(2 * GB))
        scan = types.SimpleNamespace(shelf=shelf, wait=lambda hold, **k: good, stop=shelf.closed.set)

        def end():
            if ends:
                shelf.add(dict(self.FIRST, url='https://a.example/real', size=int(6 * GB)))
            shelf.offer('other')
            shelf.lanes = 0
        if ends is not None:
            threading.Timer(.3, end).start()
        came, began, busy = [], time.monotonic(), time.process_time()
        worker = threading.Thread(target=lambda: came.append(h.play_result(scan, own_pipeline.Result(own_pipeline.NONE), ask=lambda rows: tap, rank=RANK, check=check, again=again)), daemon=True)
        worker.start()
        worker.join(6)
        shelf.closed.set()      # ends the bare loop of before too
        self.assertTrue(came, 'the play never went on')
        self.assertLess(time.process_time() - busy, 1.5, 'it waited with the processor')
        return came[0], time.monotonic() - began

    def test_a_card_that_opened_on_a_checked_file_waits_for_another_sources_check(self):
        """Reviewer, 2026-12-31: "Opening" stayed for good with Best match, a core at 100 %, and Back did nothing."""
        for tap in ('1080p', None):
            result, took = self.opened_on_a_checked_file(tap, ends=True)
            self.assertEqual((result.kind, result.quality), (own_pipeline.PLAY, '1080p'), tap)

    def test_best_match_does_not_wait_long_for_a_better_file(self):
        result, took = self.opened_on_a_checked_file(None)
        self.assertEqual((result.kind, result.quality), (own_pipeline.PLAY, '720p'))
        self.assertGreaterEqual(took, h.BETTER_SECONDS - .1)

    def test_back_ends_that_wait(self):
        for tap in ('1080p', None):
            began = time.monotonic()
            result, took = self.opened_on_a_checked_file(tap, check=lambda: time.monotonic() - began > .5)
            self.assertEqual(result.kind, own_pipeline.CANCELED, tap)
            self.assertLess(took, 2)

    def test_the_tapped_file_that_is_none_is_not_swapped_for_the_checked_one(self):
        asked = []
        result, _ = self.opened_on_a_checked_file('1080p', ends=False, again=lambda rows, lost: asked.append((lost, [row['quality'] for row in rows])) or own_pipeline.CANCEL)
        self.assertEqual((asked, result.kind), ([('1080p', ['720p'])], own_pipeline.CANCELED))

    def test_a_file_that_goes_in_the_moment_of_the_tap_is_not_swapped_either(self):
        def ask(rows):
            self.go.set()
            self.assertTrue(until(lambda: '720p' in rows.shelf.boxes(checked=True)))
            rows.fill()      # the redraw came first: only 720p is left
            return '1080p'
        lost = []
        result, _ = self.play([self.SECOND], ask, again=lambda rows, quality: lost.append(quality) or own_pipeline.CANCEL)
        self.assertEqual((result.kind, lost), (own_pipeline.CANCELED, ['1080p']))

    def test_another_file_of_the_same_quality_plays_whatever_its_size(self):
        """Laptop, 2026-12-30: the box said 2.0 GB, a file of 29.4 GB played. Sir, 2026-12-31: the next version plays by itself; the log says its size."""
        small = dict(self.FIRST, size=2.0)
        for size in (29.4, 1.2, 2.2):
            self.FIRST, self.SECOND = small, dict(self.__class__.SECOND, quality='1080p', size=size)
            result, _ = self.play([self.SECOND], lambda rows: self.go.set() or '1080p', again=lambda *a: self.fail('asked again'))
            self.assertEqual(result.kind, own_pipeline.PLAY, size)
            self.assertIn('/2.mkv', result.url)

    def taps(self, own, outside, look=None, tap='1080p'):
        """One tap; `own(tell, lane)` is our own site, `outside(lane)` the outside servers. -> (result, what the card asked again, seconds)"""
        import stremio_source
        asked = []
        with mock.patch.object(stremio_source, 'scan', lambda request, notes=None, **more: outside(notes['checking'])), \
                mock.patch.object(h, 'scan_4khdhub', lambda want, fetch, stopped, deadline, clock, say, tell=None, checking=None: own(tell, checking)), \
                mock.patch.object(h, 'LAST_START_SECONDS', 0.0):
            scan = h.Scan(base.request(), fetch=base.World({}), has_debrid=False, profile=self.folder)
            scan.look = look
            self.scans.append(scan)
            began = time.monotonic()
            result = h.play_result(scan, own_pipeline.Result(own_pipeline.NONE), ask=lambda rows: tap, rank=RANK, again=lambda rows, lost: asked.append(lost) or own_pipeline.CANCEL)
        return result, asked, time.monotonic() - began

    def refused(self, tell, lane):
        """Our own site lists a 1080p and a 4K; the 1080p's host says quota."""
        lane(self.FIRST)
        lane(dict(self.FIRST, url='https://a.example/4.mkv', quality='2160p', size=14.0))
        time.sleep(.2)
        lane(self.FIRST, True)
        lane.left({'4k'})
        return None

    def test_one_tap_goes_on_to_the_next_site_by_itself(self):
        """Sir's iPhone, 2026-12-31: three taps and 12.6 s. The first 1080p had no file, and another site found one a moment later."""
        def outside(lane):
            time.sleep(.8)
            return [{'url': 'https://b.example/real.mkv', 'quality': '1080p', 'size': int(7.5 * GB), 'site': '111477'}]
        result, asked, took = self.taps(self.refused, outside, look=lambda quality: self.fail('not needed'))
        self.assertEqual((result.kind, result.quality, result.url, asked), (own_pipeline.PLAY, '1080p', 'https://b.example/real.mkv', []))
        self.assertLess(took, 5)

    def test_then_every_site_is_asked_once_more_for_that_quality_alone(self):
        looks, other = [], types.SimpleNamespace(shelf=hosted_shelf.Shelf(20), found=None, busy=lambda: len(other.shelf.files) == 0, stop=lambda: looks.append('stop'))

        def look(quality):
            looks.append(quality)
            threading.Timer(.3, lambda: other.shelf.add({'url': 'https://c.example/third.mkv', 'quality': '1080p', 'size': 5 * GB})).start()
            return other
        result, asked, _ = self.taps(self.refused, lambda lane: [], look=look)
        self.assertEqual((result.kind, result.url, asked, looks), (own_pipeline.PLAY, 'https://c.example/third.mkv', [], ['1080p', 'stop']))

    def test_only_when_no_site_has_it_the_card_asks_again_and_no_other_quality_is_taken(self):
        def outside(lane):
            return [{'url': 'https://b.example/small.mkv', 'quality': '720p', 'size': 2 * GB}]
        looks, other = [], types.SimpleNamespace(shelf=hosted_shelf.Shelf(20), found=None, busy=lambda: False, stop=lambda: None)
        result, asked, _ = self.taps(self.refused, outside, look=lambda quality: looks.append(quality) or other)
        self.assertEqual((result.kind, asked, looks), (own_pipeline.CANCELED, ['1080p'], ['1080p']))

    def test_back_ends_the_second_look(self):
        other = types.SimpleNamespace(shelf=hosted_shelf.Shelf(20), found=None, busy=lambda: True, stop=mock.Mock())
        shelf, began = hosted_shelf.Shelf(20), time.monotonic()
        self.assertFalse(h.second_look(types.SimpleNamespace(look=lambda quality: other), shelf, '1080p', lambda: time.monotonic() - began > .3))
        other.stop.assert_called_once_with()
        self.assertLess(time.monotonic() - began, 2)

    def test_the_tapped_qualitys_rows_are_opened_first(self):
        rows = [{'gate': 'g%d' % n, 'gb': 2.0, 'quality': quality, 'label': 'row'} for n, quality in enumerate(('2160p', '2160p', '720p', '1080p', '1080p'))]
        shelf, walked = hosted_shelf.Shelf(20), []
        shelf.lanes, shelf.tapped = 1, '1080p'

        def walk(row, *a, **k):
            walked.append((row['gate'], shelf.may('1080p')))
            time.sleep(.05)      # an answer before ROW_WAIT: one row after another
        with mock.patch.object(h, '_walk', lambda row, *a, **k: walk(row) or None):
            self.assertIsNone(h._open_rows(rows, '', None, None, time.monotonic() + 20, time.monotonic, lambda text: None, checking=hosted_shelf.Lane(shelf, 0)))
        self.assertEqual([gate for gate, _ in walked], ['g3', 'g4', 'g0', 'g1', 'g2'])
        self.assertEqual([may for _, may in walked], [True, True, False, False, False])      # a tap waits no longer than for the last of its rows

    def test_best_match_takes_the_next_one_by_itself(self):
        result, _ = self.play([self.SECOND], lambda rows: self.go.set())
        self.assertEqual((result.kind, result.quality, result.wanted), (own_pipeline.PLAY, '720p', ''))

    def test_nothing_left_ends_the_question(self):
        def ask(rows):
            drawn = []
            rows.later(lambda now: drawn.append((len(now), bool(now.pending()))), pause=0.02)
            self.go.set()
            self.assertTrue(until(lambda: (0, False) in drawn))      # own_play's card says nobody then
            return own_pipeline.NOBODY
        result, scan = self.play([], ask)
        self.assertEqual((result.kind, scan._stop.is_set()), (own_pipeline.NONE, True))
        result, _ = self.play([], lambda rows: self.go.set() or '1080p', again=lambda *a: self.fail('nothing to ask about'))
        self.assertEqual(result.kind, own_pipeline.NONE)

    def test_back_while_the_tapped_file_is_checked(self):
        gone = []
        result, scan = self.play([self.FIRST], lambda rows: gone.append(1) or '1080p', check=lambda: bool(gone))
        self.assertEqual((result.kind, scan._stop.is_set()), (own_pipeline.CANCELED, True))

    def test_111477_is_asked_for_one_file_at_a_time(self):
        """Laptop, 2026-12-30, 23:24: a second request 3 s after the first was answered with a 429, and the first file was given up for it."""
        import stremio_source as ss
        big, asked, busy = dict(self.SECOND, url='https://b.example/2.mkv'), [], []

        def resolve(url, *a, **k):
            busy.append(url)
            asked.append(len(busy))
            time.sleep(.6)
            busy.remove(url)
            if url == self.FIRST['url']:
                raise ss.Rejected('not media')
            return {'url': url, 'size': 2 * GB, 'type': 'video/x-matroska', 'kind': 'file'}
        for alone, most in ((True, 1), (False, 2)):
            del asked[:]
            with mock.patch.object(ss, 'resolve', resolve), mock.patch.object(ss, 'SLOW_SECONDS', .1):
                out = ss.verify([dict(self.FIRST), big], 'https://list.example', None, None, False, 0, 1, {}, workers=1, alone=alone)
            self.assertEqual((max(asked), [item['quality'] for item in out]), (most, ['720p']))

    def test_back_in_the_moment_the_play_finds_nothing_is_a_back(self):
        """Advisor's full run, 2026-12-31: "nothing found" in place of silence, once on a busy PC."""
        gone = []
        scan = types.SimpleNamespace(shelf=hosted_shelf.Shelf(5), stop=lambda: None, wait=lambda hold, **more: gone.append(1))      # Back arrives while the last answer comes in
        result = h.play_result(scan, own_pipeline.Result(own_pipeline.NONE), ask=lambda rows: self.fail('no card'), rank=RANK, check=lambda: bool(gone))
        self.assertEqual(result.kind, own_pipeline.CANCELED)
        result = h.play_result(scan, own_pipeline.Result(own_pipeline.NONE), ask=lambda rows: self.fail('no card'), rank=RANK, check=lambda: False)
        self.assertEqual(result.kind, own_pipeline.NONE)

    def test_back_a_moment_after_the_tap_leaves_at_once(self):
        import threading
        gone = []
        threading.Timer(0.3, lambda: gone.append(1)).start()
        result, _ = self.play([self.FIRST], lambda rows: '1080p', check=lambda: bool(gone), again=lambda *a: self.fail('asked again'))
        self.assertEqual(result.kind, own_pipeline.CANCELED)

    def test_without_a_card_the_play_waits_for_the_file(self):
        import threading
        threading.Timer(0.4, lambda: self.go.set()).start()
        result, _ = self.play([self.FIRST], None)
        self.assertEqual((result.kind, result.url.split('|')[0]), (own_pipeline.PLAY, self.FIRST['url'] + '?real'))

    def test_a_broken_card_waits_for_the_file_too(self):
        def ask(rows):
            self.go.set()
            raise RuntimeError('no window')
        result, _ = self.play([self.FIRST], ask)
        self.assertEqual((result.kind, result.url.split('|')[0]), (own_pipeline.PLAY, self.FIRST['url'] + '?real'))

    def test_the_last_check_is_waited_for_when_the_cards_time_is_up(self):
        """Nobody looks any more then, and the offer still stands: Best match must not run in circles, a tapped one is not asked again too early."""
        for tap in (None, '1080p'):
            looks, chosen = [], hosted_shelf.chosen

            def ask(rows):
                import threading
                rows.shelf.end = 0
                self.assertFalse(rows.shelf.looking())
                threading.Timer(0.4, self.go.set).start()
                return tap
            with mock.patch.object(hosted_shelf, 'chosen', lambda *a: looks.append(1) or chosen(*a)):
                result, _ = self.play([self.FIRST], ask, again=lambda *a: self.fail('asked again'))
            self.assertEqual((result.kind, result.quality), (own_pipeline.PLAY, '1080p'))
            self.assertLessEqual(len(looks), 2)

    def test_a_source_takes_its_offer_back_however_it_ends(self):
        def broken(notes):
            notes['checking'](self.FIRST)
            raise ValueError('broken')
        for work in (broken, lambda notes: notes['checking'](self.FIRST)):
            shelf = hosted_shelf.Shelf()
            h._side_by_side([('one', work, 0.0)], lambda: False, time.monotonic() + 5, time.monotonic, lambda text: None, {}, shelf=shelf)
            self.assertTrue(until(lambda: shelf.lanes == 0))
            self.assertEqual(shelf.offers, {})

    def test_the_log_says_when_the_wait_would_have_saved_a_request(self):
        now = [0.0]
        for own, word in ((None, False), (1.0, True), (9.0, False)):
            now[0] = 0.0
            times = h.Times(lambda: now[0])
            times.watch('addon', lambda url: {'status': 200})('https://a.example')
            now[0] = own or 0
            times.ours({'url': 'x'} if own else None)
            self.assertIn('outside servers asked at once, 1 requests', times.line(True))
            self.assertEqual('our own sites had a file' in times.line(True), word)

    def test_only_a_named_quality_and_size_get_a_box(self):
        shelf = hosted_shelf.Shelf()
        for listed in (dict(self.FIRST, quality=''), dict(self.FIRST, size=0), None):
            shelf.offer(1, listed)
            self.assertEqual(shelf.boxes(), {})

    def test_the_check_says_which_file_it_looks_at(self):
        import stremio_source as ss
        for workers in (1, 2):      # two at a time: both boxes are there at once (laptop, 2026-12-31: three were checked side by side, and none of them had a box for 6 to 14 s)
            seen, dropped = [], {}
            ss.verify([dict(self.FIRST), dict(self.SECOND)], 'https://list.example', lambda *a, **k: {'status': 404, 'headers': {}, 'body': '', 'location': '', 'error': ''}, None, False, 0, 1, dropped,
                      workers=workers, checking=lambda item, over=False: seen.append((item['quality'], over)))
            self.assertEqual((sorted(seen), sum(dropped.values())), ([(q, over) for q in ('1080p', '720p') for over in (False, True)], 2))
            if workers == 2:
                self.assertEqual(sorted(seen[:2]), [('1080p', False), ('720p', False)])

    def test_our_own_site_names_the_row_it_opens(self):
        rows = [{'gate': 'https://g.example/%d' % n, 'quality': q, 'gb': gb, 'label': 'Big Film ' + q} for n, (q, gb) in enumerate((('2160p', 20.0), ('1080p', 6.0), ('', 3.0), ('720p', 2.0)))]
        seen = []

        def walk(row, *a):
            seen.append(sorted((key, item['size'] / GB) for key, item in shelf.boxes().items()))
            return {'url': 'https://f.example/film.mkv', 'size': 2 * GB} if row['quality'] == '720p' else None
        shelf = hosted_shelf.Shelf()
        with mock.patch.object(h, '_walk', walk):
            found = h._open_rows(rows, 'https://p.example', None, None, 1e12, __import__('time').monotonic, lambda text: None, checking=lambda item, over=False: shelf.offer(0, item, over))
        self.assertEqual(seen, [[('4k', 20.0)], [('1080p', 6.0)], [], [('720p', 2.0)]])      # one that is no file takes its box away; a row without a quality gets none
        self.assertEqual(found['quality'], '720p')

    def test_a_second_check_beside_a_slow_first_one_takes_no_box_away(self):
        """Laptop, 2026-12-30, 23:36: the first check took over 3 s, the 4K was looked at beside it and took its place; the tapped 1080p was "no file after all", 4 s later it was verified."""
        import threading
        import stremio_source as ss
        shelf, first, seen = hosted_shelf.Shelf(), threading.Event(), []
        big = dict(self.FIRST, url='https://b.example/4k.mkv', quality='2160p', size=70.0)

        def resolve(url, *a, **k):
            if url == big['url']:
                seen.append(sorted(shelf.boxes()))
                first.set()
                raise ss.Rejected('not media')
            first.wait(10)
            until(lambda: '4k' not in shelf.boxes())
            seen.append(sorted(shelf.boxes()))
            return {'url': url, 'size': 6 * GB, 'type': 'video/x-matroska', 'kind': 'file'}
        with mock.patch.object(ss, 'resolve', resolve), mock.patch.object(ss, 'SLOW_SECONDS', .2):
            out = ss.verify([dict(self.FIRST), big], 'https://list.example', None, None, False, 0, 1, {}, workers=1, checking=lambda item, over=False: shelf.offer(2, item, over))
        self.assertEqual((seen, [item['quality'] for item in out]), ([['1080p', '4k'], ['1080p']], ['1080p']))
        self.assertEqual(sorted(shelf.boxes()), ['1080p'])      # until the file itself is handed over


class NotYet(unittest.TestCase):
    def test_a_box_whose_file_is_still_checked_does_not_say_best_fit(self):
        """Laptop, 2026-12-31, Nosferatu: BEST FIT stood on a listed file for 8 s, then "Searching" and "Not found"."""
        shelf = hosted_shelf.Shelf()
        listed = {'url': 'https://a.example/a.mkv', 'quality': '1080p', 'size': 2.4, 'name': 'A'}
        shelf.offer(0, listed)
        rows = hosted_shelf.Rows(shelf, RANK)
        self.assertEqual([rows.unmarked(row) for row in rows], [True])
        shelf.add({'url': 'https://a.example/a.mkv', 'quality': '1080p', 'size': 2 * GB, 'name': 'A'})
        rows.fill()
        self.assertEqual([rows.unmarked(row) for row in rows], [False])


class AddOn(Base):
    """The add-on's listing: one listed file is checked for each quality the card misses; 111477 is never asked for more."""
    def run_scan(self, endpoint_site, only_more=False):
        import stremio_source as ss
        listed = [{'url': 'https://a.example/%s.mkv' % q, 'quality': q, 'size': 2 * GB, 'name': 'Big Film %s' % q, 'headers': {}, 'subtitles': []} for q in ('1080p', '720p', '480p')]
        have, asked = set(), []

        def more(files=None):
            have.update(own_pipeline.bucket_of(f['quality']) for f in files or ())
            return set(own_pipeline.BUCKETS) - have

        def verify(candidates, *a, **k):
            asked.append([c['quality'] for c in candidates])
            self.alone = k.get('alone', False)
            return [dict(candidates[0], type='video/x-matroska', kind='file', web_ready=True, chain=[])]
        import free_http
        with mock.patch.object(free_http, 'fallback_check', return_value=(free_http.OK, '')), mock.patch.object(ss, 'ask', return_value=(listed, {})), \
                mock.patch.object(ss, 'verify', side_effect=verify):
            out = ss.scan(base.request(imdb='tt1'), endpoints=(('https://addon.example', '', {'site': endpoint_site}),), fetch=base.World({}), profile=self.folder,
                          more=more, only_more=only_more)
        return out, asked

    def test_each_missing_quality_is_checked_once(self):
        out, asked = self.run_scan('', only_more=True)
        self.assertEqual(asked, [['1080p'], ['720p'], ['480p']])
        self.assertEqual(len(out), 3)

    def test_it_says_which_qualities_it_may_still_give(self):
        import stremio_source as ss
        shelf = hosted_shelf.Shelf(20)
        shelf.lanes, shelf.tapped, seen = 1, '720p', []
        listed = [{'url': 'https://a.example/%s.mkv' % q, 'quality': q, 'size': 2 * GB, 'name': q, 'headers': {}, 'subtitles': []} for q in ('1080p', '720p', '480p')]
        import free_http
        with mock.patch.object(free_http, 'fallback_check', return_value=(free_http.OK, '')), mock.patch.object(ss, 'ask', return_value=(listed, {})), \
                mock.patch.object(ss, 'verify', side_effect=lambda some, *a, **k: seen.append((some[0]['quality'], shelf.may('720p'))) or []):
            ss.scan(base.request(imdb='tt1'), endpoints=(('https://addon.example', '', {}),), fetch=base.World({}), profile=self.folder, more=lambda files=None: set(own_pipeline.BUCKETS),
                    only_more=True, notes={'checking': hosted_shelf.Lane(shelf, 0)})
        self.assertEqual(seen, [('720p', True), ('1080p', False), ('480p', False)])

    def test_111477_is_never_asked_for_more(self):
        out, asked = self.run_scan('111477', only_more=True)
        self.assertEqual((out, asked), ([], []))

    def test_only_111477_is_asked_for_one_file_at_a_time(self):
        for site, alone in (('111477', True), ('', False)):
            self.run_scan(site)
            self.assertEqual(self.alone, alone)


class Card(unittest.TestCase):
    def test_a_box_still_being_looked_for_says_searching(self):
        cards = stream_quality.model([{'quality': '1080p', 'size': 2, 'cache': own_pipeline.CACHED, 'name': 'x'}])
        cards[0]['pending'] = True      # 4K
        out = stream_quality.props(cards, 'Film', '2023')
        self.assertEqual(out['q.1.size'], stream_quality.t('Searching…'))
        self.assertEqual(out['q.3.size'], stream_quality.t('Not found'))

    def test_a_tapped_debrid_quality_is_taken_and_a_missing_one_is_asked_again(self):
        import own_play
        calls = []
        sheet = type('Sheet', (), {'ask_again': lambda self: calls.append('again')})()
        state = {'sheet': sheet, 'picked': '1080p', 'how': 'picked'}
        card = own_play.hosted_card({}, state, {'choose': lambda rows: calls.append('asked') or '720p'}, base.request())
        self.assertEqual(card['ask']([{'quality': '1080p'}]), '1080p')
        self.assertEqual(calls, [])
        self.assertEqual(card['ask']([{'quality': '720p'}]), '720p')
        self.assertEqual(calls, ['again', 'asked'])

    def test_no_card_on_screen_means_no_question(self):
        import own_play
        self.assertEqual(own_play.hosted_card({}, {'sheet': None}, {'choose': lambda rows: None}, base.request()), {})


class FakeSheet(object):
    """The card's face only: it waits for every box to fill in, then taps `tap`."""
    def __init__(self, tap):
        self.tap, self.state, self.cards, self.events = tap, {'answer': None, 'tapped': None, 'closed': False}, [], []

    def open(self):
        self.events.append('open')

    def close(self):
        self.events.append('close')

    def fill(self, cards, art=None, meta=''):
        self.cards = cards

    def refresh(self, cards):
        self.cards = cards

    def wait(self):
        done = lambda: not any(card.get('pending') for card in self.cards)
        until(done)
        self.events.append('boxes %s' % ' '.join(sorted(card['key'] for card in self.cards if card['found'])))
        return self.tap

    def note_line(self, text):
        pass

    def pick(self, key):
        pass

    def cancelled(self):
        return False


class WholePlay(Base):
    """Nobody signed in, P2P off: the card opened for the hosted search gets the boxes (own_play, with a stand-in Kodi)."""
    def test_the_card_offers_the_boxes_and_the_tapped_one_plays(self):
        import free_http
        sheet, played = FakeSheet('720p'), []
        ops = type('Ops', (), {'sheet': lambda self, values: sheet.open() or sheet})()
        main = te.Main('run_main')
        deps = main.deps(pool=[], choose=None, last_ops=ops, linger=lambda how, close_sheet, *a: close_sheet(), fit=None,
                         open_hosted=lambda result, log, cancel=None: played.append((result.quality, result.url)) or result.url,
                         hosted=lambda request, cancel=None, log=None: self.scan(world()))
        with mock.patch.object(free_http, 'route', return_value='free'):
            result, calls, error = main.run_main(main.ARGV, deps)
        self.assertIsNone(error)
        self.assertIn('boxes 1080p 4k 720p', sheet.events)
        self.assertEqual([quality for quality, _ in played], ['720p'])
        self.assertIn('/seven', played[0][1])
        self.assertEqual(sheet.events[-1], 'close')


if __name__ == '__main__':
    unittest.main()

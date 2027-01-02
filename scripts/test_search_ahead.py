"""Windows: the sources of a title are looked for while its page is open (search_ahead.py, the last of the 24 jobs; Sir 2026-12-30: "finish one app all devices"). Kodi and the search are
made up; no site, no debrid service. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import test_shared_jobs as base  # noqa: E402
import shared_files  # noqa: E402
for place in (shared_files.LIB, shared_files.BOOT):
    if str(place) not in sys.path:
        sys.path.append(str(place))
import search_ahead as sa  # noqa: E402
import shared_jobs as sj  # noqa: E402
import hosted_open_page  # noqa: E402
import own_prefetch  # noqa: E402

PLAY = 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=%s&tmdb_id=%s%s'
FILM_PAGE, VIDEOS, VIDEO = 'Window.IsActive(movieinformation)', 'Window.IsActive(videos)', 'Player.HasVideo'
OWNER = [object()]      # a debrid service that is signed in


class Hand:
    """The made-up Kodi's clock and its monitor. Only one thread runs at a time; when it waits, the clock jumps to whoever wakes first. So a busy PC changes nothing."""
    REAL = 60      # s a thread may really be away: a test that hangs says so

    def __init__(self, seconds, at=None):
        self.now, self.end, self.changes = 0.0, seconds, sorted((at or {}).items())
        self.door, self.asleep, self.count, self.threads = threading.Condition(), [], 0, []

    def _next(self):
        """Held door: the one who wakes first goes on."""
        if self.asleep:
            when = min(self.asleep)[0]
            while self.changes and self.changes[0][0] <= when:
                self.now, change = self.changes.pop(0)
                change()
            self.now = max(self.now, when)
            self.asleep.remove(min(self.asleep))
            self.door.notify_all()

    def _line(self, when):
        self.count += 1
        self.asleep.append((when, self.count))
        return self.asleep[-1]

    def _turn(self, me):
        if not self.door.wait_for(lambda: me not in self.asleep, self.REAL):
            raise AssertionError('the made-up clock stands still')

    def wait(self, seconds):
        with self.door:
            me = self._line(self.now + max(seconds, .01))
            self._next()
            self._turn(me)

    def thread(self, target, args=(), daemon=None):
        def body(me):
            with self.door:
                self._turn(me)
            try:
                target(*args)
            finally:
                with self.door:
                    self._next()

        def start():
            with self.door:
                made = threading.Thread(target=body, args=(self._line(self.now),), daemon=True)
            self.threads.append(made)
            made.start()
        return types.SimpleNamespace(start=start)

    def main(self, work):
        try:
            work()
        finally:
            with self.door:
                self._next()
            for one in self.threads:
                one.join(self.REAL)

    def abortRequested(self):
        return self.now >= self.end

    def waitForAbort(self, count=0):
        self.wait(count)
        return self.abortRequested()


class Case(base.Jobs):
    """The jobs' made-up Kodi; none of the other file's tests runs here again."""
    def setUp(self):
        base.Jobs.setUp(self)
        self.pool, self.found, self.busy, self.most, self.hold, self.linger = OWNER, [], 0, 0, None, 0
        self.guard = threading.Lock()
        for what in (mock.patch.object(sa, 'services', lambda: ('key', self.pool)), mock.patch.object(sa, 'allowed', lambda pool: self.why), mock.patch.object(own_prefetch, 'prefetch', self.search)):
            what.start()
            self.addCleanup(what.stop)
        self.why = ''

    def search(self, values, store, request_for, search, pool, cancel, **more):
        with self.guard:
            self.busy += 1
            self.most = max(self.most, self.busy)
        self.found.append((own_prefetch.key_of(values), cancel))
        if self.hold is not None:
            while not cancel() and not self.hold.is_set():
                self.hand.wait(.1)
            self.hand.wait(self.linger)
        with self.guard:
            self.busy -= 1
        return True

    def film(self, tmdb='603', title='Example Film'):
        self.kodi.true.add(FILM_PAGE)
        self.kodi.labels.update({'ListItem.FileNameAndPath': PLAY % ('movie', tmdb, ''), 'ListItem.Title': title, 'ListItem.Year': '2020'})

    def run_for(self, seconds, at=None):
        """The job on a clock that is stepped by hand (Hand), with changes at given times."""
        clock = self.hand = Hand(seconds, at)
        with mock.patch.object(sa, 'clock', lambda: clock.now), mock.patch.object(sa, 'threading', types.SimpleNamespace(Event=threading.Event, Lock=threading.Lock, Thread=clock.thread)):
            clock.main(lambda: sa.run(self.kit(clock)))
        return [key.rstrip(':') for key, _ in self.found]


class Pages(Case):
    def test_an_open_film_page_is_searched_once(self):
        self.film()
        self.assertEqual(self.run_for(12), ['movie:603'])

    def test_a_film_page_that_gives_no_play_address_is_known_by_its_tmdb_number(self):
        self.film()
        ids = {'ListItem.FileNameAndPath': '', 'ListItem.Property(tmdb_id)': '961', 'ListItem.Property(tmdb_type)': 'movie'}
        self.kodi.labels.update(ids)
        self.assertEqual(self.run_for(12), ['movie:961'])
        self.kodi.labels['ListItem.Property(tmdb_type)'] = 'person'
        self.assertIsNone(sa.page_values(self.kit(self.hand)))

    def test_the_open_film_page_leaves_its_details_for_the_sheet(self):
        self.film()
        self.kodi.labels.update({'ListItem.Art(poster)': 'p.jpg', 'ListItem.IMDBNumber': 'tt5'})
        self.run_for(4, {2: lambda: self.kodi.true.discard(FILM_PAGE)})
        note = json.loads(self.kodi.home.getProperty(sa.PAGE_FILM))
        self.assertLess(abs(note.pop('at') - time.time()), 60)
        self.assertEqual(note, {'tmdb': '603', 'title': 'Example Film', 'year': '2020', 'imdb': 'tt5', 'poster': 'p.jpg'})
        self.kodi.home.clearProperty(sa.PAGE_FILM)
        self.kodi.true.add(VIDEOS)      # an episode, and a poster in a list: no note
        self.kodi.labels['ListItem.FileNameAndPath'] = PLAY % ('tv', '1396', '&season=1&episode=3')
        self.run_for(4)
        self.assertEqual(self.kodi.home.getProperty(sa.PAGE_FILM), '')

    def test_a_page_opened_soon_after_a_film_was_watched_is_searched(self):
        self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))      # its press still counts for 45 s

        def stopped():
            self.kodi.true.discard(VIDEO)
            self.film()
        self.assertEqual(self.run_for(20, {3: lambda: self.kodi.true.add(VIDEO), 8: stopped}), ['movie:603'])

    def test_a_focused_episode_of_a_show_page(self):
        self.kodi.true.add(VIDEOS)
        self.kodi.labels.update({'ListItem.FileNameAndPath': PLAY % ('tv', '1396', '&season=1&episode=3'), 'ListItem.TVShowTitle': 'Example Show'})
        self.assertEqual(self.run_for(12), ['episode:1396:1:3'])

    def test_a_poster_in_a_list_is_no_open_page(self):
        self.film()
        self.kodi.true.discard(FILM_PAGE)
        self.kodi.true.add(VIDEOS)
        self.assertEqual(self.run_for(12), [])

    def test_only_after_a_moment_and_a_passing_look_starts_nothing(self):
        self.film()
        self.assertEqual(self.run_for(30, {.4: lambda: self.kodi.true.discard(FILM_PAGE)}), [])

    def test_the_sheet_names_its_title_and_a_bare_tap_does_not_count(self):
        hint = {'type': 'movie', 'tmdb': '5', 'title': 'Example', 'time': time.time()}
        self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))      # the press that opened the sheet
        self.kodi.home.setProperty('KodiIOS.TitleHint', json.dumps(dict(hint, title='')))
        self.assertEqual(self.run_for(10), [])      # the play searches by itself already
        self.kodi.home.setProperty('KodiIOS.TitleHint', json.dumps(hint))
        self.assertEqual(self.run_for(10), ['movie:5'])


class Rules(Case):
    def test_with_a_debrid_service_no_hosted_site_is_asked(self):
        self.film()
        with mock.patch.object(sa, 'look_hosted', self.fail):
            self.assertEqual(self.run_for(12), ['movie:603'])

    def test_the_gates_of_the_phones_hold(self):
        self.film()
        self.why = 'P2P off or VPN not confirmed'
        self.assertEqual(self.run_for(12), [])

    def test_nothing_starts_while_a_video_plays(self):
        self.film()
        self.kodi.true.add(VIDEO)
        self.assertEqual(self.run_for(12), [])

    def test_leaving_the_page_a_video_and_the_end_of_kodi_stop_it(self):
        for change in (lambda: self.kodi.true.discard(FILM_PAGE), lambda: self.kodi.true.add(VIDEO), None):
            self.found, self.hold = [], threading.Event()
            self.kodi.true.clear()
            self.film()
            self.run_for(16, {10: change} if change else None)
            self.assertEqual(len(self.found), 1)
            self.assertTrue(self.found[0][1]())

    def test_play_does_not_stop_the_search_it_waits_for(self):
        self.film()
        self.hold, seen = threading.Event(), []

        def press():
            self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))
            self.kodi.labels.clear()      # the quality card is on top now: the page's item can't be read
        self.run_for(20, {8: press, 16: lambda: seen.append(self.found[0][1]())})
        self.assertEqual(seen, [False])

    def test_nothing_new_starts_after_play(self):
        self.film()
        self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))
        self.assertEqual(self.run_for(12), [])

    def test_one_search_at_a_time(self):
        self.film()
        self.hold, self.linger = threading.Event(), 5      # one that is stopped needs a while to let go of its sites
        self.run_for(30, {10: lambda: self.film('604'), 20: lambda: self.film('605')})
        self.assertEqual((self.most, [key for key, _ in self.found]), (1, ['movie:603::', 'movie:604::', 'movie:605::']))

    def test_a_touch_or_an_opening_page_goes_first(self):
        self.film()
        self.kodi.xbmc.getGlobalIdleTime = lambda: 0
        started = []
        with mock.patch.object(own_prefetch, 'prefetch', lambda *a, **k: started.append(1)):
            self.run_for(8)
        self.assertEqual(started, [])


class Hosted(Case):
    """Nobody is signed in: the hosted sites are asked from an open page (Sir, 2026-12-31), by exactly these rules."""
    def setUp(self):
        Case.setUp(self)
        self.pool, self.looks, self.eligible, self.scans = [], [], True, []
        import free_http
        import hosted_sources
        import own_pipeline
        import own_play
        import stream_quality

        def look(key, request, cancel, home, begin, **more):
            hosted_open_page.seen(home, key)
            self.looks.append((self.hand.now, key.rstrip(':'), cancel))
            begin(request, cancel)
            while self.hold is not None and not cancel():
                self.hand.wait(.1)
        for what in (mock.patch.object(hosted_open_page, 'look', look), mock.patch.object(free_http, 'eligible', lambda *a, **k: self.eligible), mock.patch.object(hosted_sources, 'enabled', lambda **k: True),
                     mock.patch.object(hosted_sources, 'start', lambda request, **more: self.scans.append(more)), mock.patch.object(own_pipeline, 'request_from_params', lambda values, **k: dict(values)),
                     mock.patch.object(own_play, 'kept_quality', lambda values: ''), mock.patch.object(own_play, 'profile_dir', lambda: ''), mock.patch.object(stream_quality, 'auto_on', lambda: False)):
            what.start()
            self.addCleanup(what.stop)

    def keys(self, *a):
        self.assertEqual(self.run_for(*a), [])      # never a torrent search
        return [key for _, key, _ in self.looks]

    def test_an_open_page_is_searched_once_without_111477_and_counted(self):
        self.film()
        self.assertEqual(self.keys(12), ['movie:603'])
        self.assertEqual((self.scans[0]['part'], self.scans[0]['note'], self.scans[0]['has_debrid']), ('ahead', False, False))
        self.assertEqual([line for line in self.lines if 'in the last hour' in line], ['Kodi Windows search ahead: hosted files, 1 such searches in the last hour'])

    def test_twenty_pages_an_hour_are_enough(self):
        """Sir, 2026-12-31: respect every limit. Play always searches."""
        import hosted_open_page
        now = [0]
        count = hosted_open_page.Count(lambda: now[0])
        for number in range(20):
            self.assertTrue(count.room())
            now[0] += 60
            count.one()
        self.assertFalse(count.room())
        now[0] += 3600 - 19 * 60
        self.assertTrue(count.room())
        self.film()
        with mock.patch.object(hosted_open_page, 'AN_HOUR', 0):
            self.assertEqual(self.keys(12), [])
        self.assertTrue([line for line in self.lines if 'Play searches as always' in line])

    def test_a_play_pressed_during_the_look_ups_is_the_only_search(self):
        import hosted_open_page
        self.film()
        with mock.patch.object(hosted_open_page, 'due', side_effect=[True, False]):
            self.assertEqual(self.keys(12), [])

    def test_the_same_film_is_not_searched_again_when_its_page_is_opened_again(self):
        self.film()
        self.assertEqual(self.keys(40, {10: lambda: self.kodi.true.discard(FILM_PAGE), 20: self.film}), ['movie:603'])
        self.assertEqual(len([line for line in self.lines if 'last ten minutes' in line]), 1)

    def test_only_a_page_that_stands_still(self):
        self.film()
        self.kodi.xbmc.getGlobalIdleTime = lambda: 0
        self.assertEqual(self.keys(30), [])      # debrid begins after HELD seconds all the same, this one does not
        self.kodi.xbmc.getGlobalIdleTime = lambda: 60
        self.assertEqual(self.keys(30), ['movie:603'])

    def test_not_when_the_hosted_files_are_not_the_route(self):
        self.film()
        self.eligible = False
        self.assertEqual(self.keys(12), [])

    def test_a_poster_a_sheet_and_a_pressed_play_start_nothing(self):
        self.film()
        self.kodi.true.discard(FILM_PAGE)
        self.kodi.true.add(VIDEOS)
        self.assertEqual(self.keys(12), [])
        self.kodi.true.clear()
        self.kodi.home.setProperty('KodiIOS.TitleHint', json.dumps({'type': 'movie', 'tmdb': '5', 'title': 'Example', 'time': time.time()}))
        self.assertEqual(self.keys(10), [])
        self.film()
        self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))
        self.assertEqual(self.keys(12), [])

    def test_leaving_the_page_ends_it_and_play_does_not(self):
        self.hold = threading.Event()
        for change, ended in ((lambda: self.kodi.true.discard(FILM_PAGE), True), (lambda: self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time())), False)):
            self.looks[:], seen = [], []
            self.kodi.home.clearProperty(hosted_open_page.SEEN)
            self.kodi.home.clearProperty('KodiIOS.OpenWanted')
            self.film()
            self.keys(16, {8: change, 9.5: lambda: seen.append(self.looks[0][2]())})
            self.assertEqual(seen, [ended])


    def test_play_closes_the_page_first_and_the_search_goes_on(self):
        """Tester, 2026-12-31: the page closed, our note of the press came 1 s later, and the search ended in between; the play began it anew."""
        busy, hint = 'Window.IsActive(busydialog)', {'type': 'movie', 'tmdb': '603', 'title': 'Example Film'}

        def closes():
            self.kodi.true.discard(FILM_PAGE)

        def sheet():
            self.kodi.home.setProperty('KodiIOS.TitleHint', json.dumps(dict(hint, time=time.time())))
            self.kodi.true.discard(busy)
        steps = {8: closes, 8.3: lambda: self.kodi.true.add(busy), 9.9: sheet, 12: lambda: self.kodi.home.setProperty('KodiIOS.OpenWanted', str(time.time()))}
        for left_out, ended in ((None, [False, False, False]), (9.9, [False, False, False]), (8.3, [True, True, True])):      # as it is; a slow sheet; just Back
            self.hold, self.looks[:], seen = threading.Event(), [], []
            for name in (hosted_open_page.SEEN, 'KodiIOS.OpenWanted', 'KodiIOS.TitleHint'):
                self.kodi.home.clearProperty(name)
            self.kodi.true.clear()
            self.film()
            at = {when: step for when, step in steps.items() if when != left_out and not (left_out == 8.3 and when > 8)}
            at.update({when: lambda: seen.append(self.looks[0][2]()) for when in (9.4, 11.5, 14)})
            self.keys(16, at)
            self.assertEqual((seen, len(self.looks)), (ended, 1), left_out)


class Scrolling(Case):
    """Laptop, 2026-12-30: with the search running a film page drew 31 pictures a second instead of 60."""
    def fetch(self, moving):
        """One request while the page scrolls for `moving` steps, twice. -> what happened, in order."""
        said, now, left = [], [0.0], [moving]

        def wait(seconds):
            said.append('wait')
            now[0] += seconds
            left[0] -= 1

        def site(url, timeout):
            said.append('asked')
            left[0] = moving
            return 'page'
        import independent_sites
        with mock.patch.object(sa, 'clock', lambda: now[0]):
            self.assertEqual(independent_sites._paced(site, lambda: sa.give_way_to_scrolling(lambda: left[0] > 0, wait))('https://a.example', 5), 'page')
        return said

    def test_no_request_and_no_reading_while_a_page_scrolls(self):
        self.assertEqual(self.fetch(0), ['asked'])
        self.assertEqual(self.fetch(3), ['wait'] * 3 + ['asked'] + ['wait'] * 3)

    def test_never_held_for_good(self):
        import give_way
        most = round(give_way.SCROLL_LIMIT / give_way.STEP) + 1
        said = self.fetch(10 ** 6)
        self.assertEqual(said.count('asked'), 1)
        self.assertLessEqual(said.index('asked'), most)

    def test_kodi_is_asked_seldom_and_not_while_a_page_scrolls(self):
        import give_way
        now, moves, asked = [0.0], [False], []
        kit = types.SimpleNamespace(see=lambda rule: asked.append(now[0]) or len(asked) > 2)
        with mock.patch.object(sa, 'clock', lambda: now[0]), mock.patch.object(give_way, 'scrolling', lambda: moves[0]):
            video = sa.seldom(kit, VIDEO)
            for step in range(20):      # one second of the search's own questions
                now[0] = step * .05
                self.assertFalse(video())
            self.assertEqual(asked, [0.0, .5])
            moves[0], now[0] = True, 5.0
            self.assertFalse(video())
            moves[0] = False
            self.assertTrue(video())
        self.assertEqual(asked, [0.0, .5, 5.0])

    def test_the_search_itself_goes_through_it(self):
        import independent_sites
        used = []
        with mock.patch.object(own_prefetch, 'prefetch', lambda values, store, request_for, search, *a, **k: search({}, cancel=None, timeout=1)), \
                mock.patch.object(independent_sites, 'search_all', lambda request, **k: used.append(k.get('pace'))):
            self.film()
            self.run_for(12)
        self.assertEqual(used, [sa.give_way_to_scrolling])

    def test_every_request_of_the_search_waits_at_the_gate_too(self):
        import independent_sites
        paced, asked = [], []
        with mock.patch.object(independent_sites.torrent_gate, 'needed', lambda profile=None: False):
            independent_sites.search_all({'media_type': 'movie', 'title': 'Example', 'year': 2020, 'imdb': 'tt1'}, fetch=lambda url, timeout: asked.append(url) or '', cancel=None, timeout=3,
                                         pace=lambda: paced.append(1))
        self.assertTrue(asked)
        self.assertGreaterEqual(len(paced), len(asked))


class Link(Case):
    """The debrid link is asked for only when the play would take it without a question."""
    def ask(self, kept, auto, quality='1080p'):
        asked = []
        with mock.patch.object(own_prefetch, 'unlock_best', lambda store, key, request, rows, *a, **k: asked.append((len(rows), k.get('keep') or a[2]))):
            sa.unlock(None, 'movie:1::', {}, [{'quality': quality}], {'type': 'movie'}, 'key', self.pool, lambda: False, print, kept=kept, auto=auto, fit={})
        return asked

    def test_link(self):
        self.assertEqual(self.ask('', False), [])
        self.assertEqual(self.ask('1080p', False), [(1, None)])      # and no start of the file: a play on a PC never reads one (own_play.cached)
        self.assertEqual(self.ask('', True), [(1, None)])


class Saved(unittest.TestCase):
    def test_the_log_says_what_it_saved(self):
        import tempfile
        lines, now = [], [1000.0]
        with tempfile.TemporaryDirectory() as folder:
            store = own_prefetch.Store(folder, clock=lambda: now[0], build='9')
            rows = [{'torrent_hash': 'a' * 40, 'quality': '1080p', 'cache': 'cached'}]
            store.save('movie:1::', rows, took=5.24)
            now[0] += 30
            own_prefetch.take({'type': 'movie', 'tmdb': '1'}, store, log=lines.append)
            self.assertIn('5.2 s saved', lines[-1])
            store.save('movie:1::', rows)      # from a play: how long it took is not known
            own_prefetch.take({'type': 'movie', 'tmdb': '1'}, store, log=lines.append)
            self.assertNotIn('s saved', lines[-1])

    def test_a_play_that_had_to_wait_says_the_rest(self):
        import tempfile
        lines, clock = [], [0.0]
        with tempfile.TemporaryDirectory() as folder:
            store = own_prefetch.Store(folder, build='9')
            store.begin('movie:1::')

            def sleep(seconds):
                clock[0] += seconds
                if clock[0] >= 2 and store.running('movie:1::'):
                    store.save('movie:1::', [{'torrent_hash': 'a' * 40, 'cache': 'cached'}], took=5.0)
            own_prefetch.take({'type': 'movie', 'tmdb': '1'}, store, sleep=sleep, log=lines.append, clock=lambda: clock[0])
        self.assertRegex(lines[-1], r'[23]\.\d s saved')


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(loader.loadTestsFromTestCase(case) for case in (PagesOnly, RulesOnly, HostedOnly, ScrollingOnly, LinkOnly, Saved))


def only(case):
    """The case without the tests it inherits from test_shared_jobs.Jobs."""
    return type(case.__name__ + 'Only', (case,), {name: None for name in dir(base.Jobs) if name.startswith('test')})


PagesOnly, RulesOnly, HostedOnly, ScrollingOnly, LinkOnly = only(Pages), only(Rules), only(Hosted), only(Scrolling), only(Link)

if __name__ == '__main__':
    unittest.main()

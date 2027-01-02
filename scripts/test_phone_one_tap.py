"""Sir's iPhone, 2026-12-31 (17:10, build 1388): three taps and 12.6 s, because the card asked again while two sources were still looking. The same evening on a phone, from Stream to the
file: the app's own play, its own card and its own search; only the sources, the clock's length and Kodi are made up. No network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import pathlib
import sys
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import test_hosted_quality as base  # noqa: E402  (puts the app's lib folder on the path)
import hosted_open_page  # noqa: E402
import hosted_page_phone  # noqa: E402
import hosted_sources as h  # noqa: E402
import stream_quality as q  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
from test_hosted_open_page import Home  # noqa: E402

GB = base.GB
FILM = {'type': 'movie', 'tmdb': '949', 'title': 'Heat', 'year': '1995', 'imdb': 'tt1'}
FULL_HD = q.ROW0 + 1
FIRST = {'url': 'https://a.example/1.mkv', 'quality': '1080p', 'size': 3.0, 'name': 'Big.Film.1080p'}
LATE = {'url': 'https://c.example/good.mkv', 'quality': '1080p', 'size': int(6.0 * GB), 'site': 'addon'}
STEP = float(os.environ.get('ONE_TAP_SECONDS') or 0.15)      # one made-up second; 1 = the real pace


import own_prefetch  # noqa: E402
KEY = own_prefetch.key_of(FILM)


class Phone(object):
    """The card on the phone's glass: what it shows and when, and a finger for it."""
    def __init__(self, finger):
        self.finger, self.seen, self.window, self.began = finger, [], None, time.monotonic()
        phone = self

        class WindowXMLDialog(object):
            def __init__(self, *args):
                self.now, self.over = {}, threading.Event()
                phone.window = self

            def setProperty(self, key, value):
                if self.now.get(key) != value:
                    self.now[key] = value
                    phone.seen.append((time.monotonic() - phone.began, key, value))

            def setFocusId(self, control):
                pass

            def doModal(self):
                self.onInit()
                threading.Thread(target=phone.finger, args=(phone,), daemon=True).start()
                if not self.over.wait(15 + 20 * STEP):      # still a question on the glass: a second tap would be needed
                    phone.back()

            def close(self):
                self.over.set()
        self.dialog = WindowXMLDialog

    def until(self, true, seconds=12 + 15 * STEP):
        return base.until(lambda: self.window.over.is_set() or true(self.window.now), seconds)

    def tap(self, control):
        self.window.onClick(control)

    def back(self):
        self.window.onAction(types.SimpleNamespace(getId=lambda: 92))


def box_there(now):
    return now.get('q.2.off') == '' and not now.get('busy')


class OneTap(base.Base):
    def play(self, finger, third=10, late=LATE, second_look=None, refuse=None, page=None):
        """-> (what was played, the phone, how the play ended, seconds). First source: a 1080p that its host refuses after a second. Second: nothing. Third: `late` after `third` seconds.
        refuse: an event the first host waits for instead of its second. page(home, search): the film's page, which searched before Play was pressed."""
        import archive_sources
        import free_http
        import stremio_source
        phone, played, results, looks = Phone(finger), [], [], []

        def wait(seconds, stopped):
            end = time.monotonic() + seconds * STEP
            while time.monotonic() < end and not stopped():
                time.sleep(0.01)

        def first(want, fetch, stopped, deadline, clock, say, tell=None, checking=None):
            if want.get('second'):
                return None
            checking(dict(FIRST))
            refuse.wait(15) if refuse else wait(1, stopped)
            checking(dict(FIRST), True)
            checking.left(set())
            return None

        def outside(request, notes=None, cancel=None, **more):
            if [e[2].get('site') for e in more.get('endpoints') or []] == ['111477']:
                return []
            looks.append(request.get('only') or '')
            wait(third if not request.get('only') else 2, cancel)
            found = second_look if request.get('only') else late
            return [dict(found)] if found and not cancel() else []
        mods, calls = te.fake_kodi()
        mods['xbmc'].getCondVisibility = lambda text: False
        mods['xbmc'].sleep = lambda ms: time.sleep(ms / 1000.0)
        mods['xbmcgui'].WindowXMLDialog = phone.dialog
        home = Home()
        mods['xbmcgui'].Window = lambda number: home
        import own_play

        def search(asked, cancel=None, part='', **more):
            scan = h.Scan(dict(base.base.request(), **{k: asked[k] for k in ('prefer', 'only', 'second') if k in asked}), fetch=base.base.World({}), has_debrid=False, profile=self.folder, cancel=cancel,
                          part=part, note=not page or not part)
            self.scans.append(scan)
            return scan

        def hosted(request, cancel=None, log=None):
            begin = lambda asked: search(asked, cancel)
            taken = hosted_open_page.take(KEY, home, lambda: begin(request), lambda part: search(request, cancel, part)) if page else None      # as own_play.prepared_hosted
            return own_play.with_length(taken or begin(request), request, begin)
        main = te.Main('run_main')
        deps = main.deps(pool=[], choose=None, last_ops=type('Ops', (), {'sheet': lambda me, values: None})(), fit=None, hosted=hosted,
                         linger=lambda how, close_sheet, *a: close_sheet(), open_hosted=lambda result, log, cancel=None: played.append((result.quality, result.url)) or result.url)
        import hosted_length
        phone_os = (mock.patch.object(os, 'name', 'posix'), mock.patch.object(pathlib, 'PosixPath', type(pathlib.Path())), mock.patch.object(hosted_length, 'Known', lambda request: None))
        del deps['choose']
        began = time.monotonic()
        with mock.patch.object(free_http, 'route', return_value='free'), mock.patch.object(h, 'scan_4khdhub', first), mock.patch.object(h, 'LAST_START_SECONDS', 0.0), \
                mock.patch.object(archive_sources, 'scan', lambda *a, **k: None), mock.patch.object(stremio_source, 'scan', outside), phone_os[0], phone_os[1], phone_os[2]:
            if page:
                page(home, search)
            result, calls, error = self.run_main(mods, calls, te.Main.ARGV, deps)
        self.assertIsNone(error)
        self.looks = looks
        return played, phone, calls, time.monotonic() - began

    def run_main(self, mods, calls, argv, deps):
        import own_play
        with mock.patch.dict(sys.modules, mods):
            try:
                return own_play.main(argv, deps), calls, None
            except Exception as error:      # noqa: BLE001
                return None, calls, error

    def one_tap(self, phone):
        self.taps = 0
        if phone.until(box_there) and not phone.window.over.is_set():
            self.taps += 1
            phone.tap(FULL_HD)

    def test_one_tap_waits_for_the_third_source(self):
        played, phone, calls, took = self.play(self.one_tap)
        self.assertEqual((played, self.taps), ([('1080p', LATE['url'])], 1))
        self.assertGreater(took, 9 * STEP)
        busy = [(at, value) for at, key, value in phone.seen if key == 'busy']
        self.assertEqual([value for _, value in busy], ['', '1'])      # never back to the question
        now = phone.window.now      # the page all that time: the ring on the tapped box, and words
        self.assertEqual((now['q.2.on'], now['busy_word'], now['hint']), ('1', 'Opening…', 'Opening 1080p…'))

    def test_back_ends_it_at_once_and_nothing_plays(self):
        gone = []

        def finger(phone):
            self.one_tap(phone)
            time.sleep(4 * STEP)
            gone.append(time.monotonic())
            phone.back()
        played, phone, calls, took = self.play(finger, third=100)
        self.assertEqual((played, calls['notes']), ([], []))
        self.assertLess(time.monotonic() - gone[0], 3)
        self.assertTrue(all(scan._stop.is_set() for scan in self.scans))

    def test_the_red_cancel_ends_it_too(self):
        def finger(phone):
            self.one_tap(phone)
            time.sleep(2 * STEP)
            phone.tap(q.CANCEL_BUSY)
        played, phone, calls, took = self.play(finger, third=100)
        self.assertEqual(played, [])
        self.assertLess(took, 60 * STEP)

    def test_when_all_three_have_none_every_source_is_asked_once_more_by_the_same_tap(self):
        played, phone, calls, took = self.play(self.one_tap, third=3, late=None, second_look=LATE)
        self.assertEqual((played, self.taps, self.looks), ([('1080p', LATE['url'])], 1, ['', '1080p']))
        self.assertEqual([value for _, key, value in phone.seen if key == 'busy'], ['', '1'])

    def test_a_box_that_is_empty_again_says_searching(self):
        """No tap before the first host refused: the box does not say Not found while the third source looks, and then it is there."""
        words, refuse = [], threading.Event()

        def finger(phone):
            phone.until(box_there)
            refuse.set()
            phone.until(lambda now: now.get('q.2.off') == '1')
            words.append(phone.window.now.get('q.2.size'))
            self.one_tap(phone)
        played, phone, calls, took = self.play(finger, refuse=refuse)
        self.assertEqual((played, words), ([('1080p', LATE['url'])], ['Searching…']))

    def opened(self, link, front=(True,)):
        """The film's page on Wi-Fi (hosted_page_phone): its search is running when Play is pressed."""
        def page(home, search):
            look = lambda: hosted_page_phone.look(FILM, home, lambda: False, lambda text: None, True, True, wifi=lambda: link[0] == 'wifi', front=lambda: front[0], start=search)
            threading.Thread(target=look, daemon=True).start()
            self.assertTrue(base.until(lambda: hosted_open_page._read(home).get(KEY)))
            home.setProperty('KodiIOS.OpenWanted', '%.3f' % time.time())
        return page

    def test_a_play_from_a_page_that_searches_needs_one_tap_too(self):
        played, phone, calls, took = self.play(self.one_tap, page=self.opened(['wifi']))
        self.assertEqual((played, self.taps, self.looks), ([('1080p', LATE['url'])], 1, ['']))      # no site was asked twice

    def test_a_phone_that_leaves_wifi_after_play_keeps_its_sources(self):
        """Wi-Fi only is the page's rule. Once Play is pressed the search is the play's own, and a play searches on mobile data too."""
        link, front = ['wifi'], [True]

        def finger(phone):
            self.one_tap(phone)
            link[0], front[0] = 'cellular', False      # and another app was in front for a moment
        with mock.patch.object(hosted_page_phone, 'LINK_EVERY', .05), mock.patch.object(hosted_page_phone, 'KODI_EVERY', .05):
            played, phone, calls, took = self.play(finger, page=self.opened(link, front))
        self.assertEqual((played, self.taps, self.looks), ([('1080p', LATE['url'])], 1, ['']))

    def test_a_play_pressed_before_the_page_opened_is_no_leave_for_mobile_data(self):
        home = Home()
        home.setProperty('KodiIOS.OpenWanted', '%.3f' % (time.time() - 20))      # another film's
        self.assertTrue(hosted_page_phone.Guard(lambda: False, home, wifi=lambda: False, front=lambda: True)())


if __name__ == '__main__':
    unittest.main()

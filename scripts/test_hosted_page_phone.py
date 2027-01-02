"""The phones look for the free hosted files of an open page, on Wi-Fi only (hosted_page_phone.py; Sir, 2026-12-31). The sites, the phone and the clock are made up. Python 3.8."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401
import ast
import sys
import threading
import time
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
if str(shared_files.LIB) not in sys.path:
    sys.path.insert(0, str(shared_files.LIB))
import cache_tune  # noqa: E402
import hosted_open_page  # noqa: E402
import hosted_page_phone as phone  # noqa: E402
import hosted_sources  # noqa: E402
import own_play  # noqa: E402
from test_hosted_open_page import Home, Scan, file  # noqa: E402

FILM = {'type': 'movie', 'tmdb': '603', 'title': 'Made up', 'year': '2001', 'imdb': 'tt1'}


class Page(unittest.TestCase):
    def setUp(self):
        self.home, self.lines, self.asked, self.scans, self.left = Home(), [], [], [], threading.Event()
        self.link, self.front, self.finds = ['wifi'], [True], [(0, file('1080p'))]
        for one in (mock.patch.object(phone, 'os', types.SimpleNamespace(name='posix')), mock.patch.object(hosted_sources, 'enabled', lambda *a, **k: True),
                    mock.patch('free_http.eligible', lambda profile=None, has_debrid=None: has_debrid is False), mock.patch.object(own_play, 'kept_quality', lambda values: ''),
                    mock.patch('stream_quality.auto_on', lambda *a: False), mock.patch.object(phone, 'COUNT', hosted_open_page.Count()),
                    mock.patch.object(phone, 'LINK_EVERY', .2), mock.patch.object(phone, 'KODI_EVERY', .05)):
            one.start()
            self.addCleanup(one.stop)

    def start(self, request, **told):
        self.asked.append(dict(told, request=request))
        self.scans.append(Scan(self.finds))
        return self.scans[-1]

    def look(self, values=FILM, still=True, film_page=True, **more):
        with mock.patch.object(cache_tune, 'link_kind', lambda *a: self.link[0]):
            return phone.look(values, self.home, self.left.is_set, self.lines.append, still, film_page, front=lambda: self.front[0], start=self.start, **more)

    def said(self, words):
        return any(words in line for line in self.lines)

    def test_on_wifi_it_searches_all_but_111477_and_leaves_no_trace_of_the_title(self):
        self.assertTrue(self.look())
        self.assertEqual([(a['part'], a['note'], a['has_debrid']) for a in self.asked], [('rest', False, False)])
        self.assertTrue(self.said('hosted files on Wi-Fi, 1 such searches in the last hour'))
        self.assertTrue(self.said('1 hosted file(s) ready'))
        self.assertNotIn('Made up', ''.join(self.lines))
        self.assertNotIn('example', ''.join(self.lines))

    def test_not_on_mobile_data_and_not_when_the_connection_is_not_known(self):
        for kind in ('cellular', 'other', ''):      # a VPN says "other"
            self.link[0] = kind
            self.assertTrue(self.look())
        with mock.patch.object(cache_tune, 'link_kind', side_effect=OSError):
            self.assertFalse(phone.on_wifi())
        self.assertEqual((self.asked, self.home.values), ([], {}))      # nor is it counted as looked for: on Wi-Fi it may still search
        self.assertTrue(self.said('not on Wi-Fi'))
        self.link[0] = 'wifi'
        self.look()
        self.assertEqual(len(self.asked), 1)

    def ends(self, change, words):
        self.finds = [(0, file('1080p')), (20, file('720p'))]
        threading.Timer(.4, change).start()
        began = time.monotonic()
        self.assertTrue(self.look())
        self.assertLess(time.monotonic() - began, 4)
        self.assertTrue(self.scans[0].stopped)
        self.assertTrue(self.said(words), self.lines)

    def test_it_ends_when_wifi_is_lost_in_the_middle(self):
        self.ends(lambda: self.link.__setitem__(0, 'cellular'), 'ended (not on Wi-Fi)')

    def test_it_ends_when_the_connection_is_not_known_any_more(self):
        self.ends(lambda: self.link.__setitem__(0, 'other'), 'ended (not on Wi-Fi)')

    def test_it_ends_when_the_page_is_left_or_a_film_plays(self):
        self.ends(self.left.set, 'the page was left')

    def test_it_ends_when_the_phone_is_locked_or_shows_another_app(self):
        self.ends(lambda: self.front.__setitem__(0, False), 'ended (not in front)')

    def test_it_ends_when_a_film_goes_to_a_tv(self):
        self.ends(lambda: self.home.setProperty('KodiIOS.TV.Starting', '1'), 'ended (on a TV)')

    def test_what_ended_it_once_ends_it_for_good_and_the_connection_is_not_asked_at_every_go_on(self):
        now, asked = [0.0], []

        def wifi():
            asked.append(now[0])
            return len(asked) != 3
        guard = phone.Guard(lambda: False, self.home, wifi, lambda: True, lambda: now[0])
        for _ in range(100):
            self.assertFalse(guard())
        self.assertEqual(len(asked), 1)
        for now[0] in (.21, .42):
            guard()
        self.assertEqual((guard(), len(asked)), (True, 3))
        now[0] = 9
        self.assertEqual((guard(), len(asked)), (True, 3))

    def test_it_does_not_begin_locked_behind_a_film_or_on_a_tv(self):
        self.front[0] = False
        self.look()
        self.front[0] = True
        self.home.setProperty('KodiIOS.AirPlay.Card', 'x')
        self.look()
        self.home.clearProperty('KodiIOS.AirPlay.Card')
        self.left.set()
        self.look()
        self.assertEqual(self.asked, [])

    def test_only_an_open_page_that_stood_still_and_not_once_play_was_pressed(self):
        self.look(still=False)
        self.look(film_page=False)      # a poster with the focus in a list
        self.look(dict(FILM, _hint=True))
        self.home.setProperty('KodiIOS.OpenWanted', str(time.time()))
        self.look()
        self.assertEqual(self.asked, [])
        self.home.clearProperty('KodiIOS.OpenWanted')
        with mock.patch.object(own_play, 'tv_details', lambda *a, **k: {}):
            self.look(dict(FILM, type='episode', season='1', episode='2'), film_page=False)      # an episode of a show page
        self.assertEqual(len(self.asked), 1)

    def test_not_twice_in_ten_minutes(self):
        self.look()
        self.look()
        self.assertEqual(len(self.asked), 1)
        self.assertTrue(self.said('looked for in the last ten minutes'))
        self.look(dict(FILM, tmdb='604'))
        self.assertEqual(len(self.asked), 2)

    def test_not_more_than_the_limit_an_hour_and_the_film_left_out_is_not_marked(self):
        now = [1000.0]
        with mock.patch.object(phone, 'COUNT', hosted_open_page.Count(clock=lambda: now[0])):
            while phone.COUNT.room():
                phone.COUNT.one()
            self.look()
            self.assertEqual((self.asked, self.home.values), ([], {}))
            self.assertEqual(sum('enough such searches in the last hour' in line for line in self.lines), 1)
            now[0] += 3601
            self.look()
        self.assertEqual(len(self.asked), 1)

    def test_not_where_the_hosted_files_are_not_the_route_and_not_on_a_pc(self):
        with mock.patch('free_http.eligible', lambda *a, **k: False):
            self.assertFalse(self.look())
        with mock.patch.object(hosted_sources, 'enabled', lambda *a, **k: False):
            self.assertFalse(self.look())
        with mock.patch.object(phone, 'os', types.SimpleNamespace(name='nt')):      # it has its own in search_ahead.py
            self.assertFalse(self.look())
        self.assertEqual((self.asked, self.home.values), ([], {}))

    def test_a_missing_title_is_asked_for(self):
        self.look(dict(FILM, title=''), title=lambda values: 'Found')
        self.assertEqual(self.asked[0]['request']['title'], 'Found')

    def test_play_takes_over_what_was_found_and_asks_111477_itself(self):
        self.look()
        parts = []

        def begin():
            parts.append('all')
            return Scan()
        begin.part = lambda part: parts.append(part) or Scan()
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda number: self.home)}), mock.patch('hosted_ahead.take', lambda *a, **k: None):
            taken = own_play.prepared_hosted(dict(FILM), begin)
        self.addCleanup(taken.stop)
        self.assertEqual(taken.wait(3)['quality'], '1080p')
        self.assertEqual(parts, ['111477'])

    def test_a_finger_on_the_page_holds_a_request_back_for_a_moment_but_never_a_play(self):
        now, idle, slept = [0.0], [0], []

        def sleep(seconds):
            slept.append(seconds)
            now[0] += seconds
        fetch = phone.gentle(lambda url, **options: (url, options), self.home, lambda: idle[0], lambda: False, sleep, lambda: now[0])
        self.assertEqual(fetch('a', timeout=3), ('a', {'timeout': 3}))
        self.assertAlmostEqual(now[0], phone.FINGER, delta=.15)
        for change in (lambda: idle.__setitem__(0, 5), lambda: (idle.__setitem__(0, 0), self.home.setProperty('KodiIOS.OpenWanted', str(time.time())))):
            slept[:] = []
            change()
            fetch('a')
            self.assertEqual(slept, [])


class Service(unittest.TestCase):
    """title_watch in the phones' service.py."""
    def test_only_without_a_service_and_before_the_torrent_search(self):
        source = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        watch = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == 'title_watch')
        text = ast.get_source_segment(source, watch)
        calls = [n for n in ast.walk(watch) if isinstance(n, ast.If) and ast.get_source_segment(source, n.test) == 'not pool' and 'hosted_page_phone.look(' in ast.get_source_segment(source, n)]
        self.assertEqual((len(calls), text.count('hosted_page_phone.look(')), (1, 1))      # with a service signed in it is never asked
        self.assertLess(text.index('hosted_page_phone.look('), text.index('may_search()'))
        self.assertLess(text.index('waited<10'), text.index('hosted_page_phone.look('))      # the page has had its quiet moment

    def test_the_pc_starts_no_second_one(self):
        folder = shared_files.ROOT / 'migration/windows/service.kodi.windows.bootstrap'
        for path in sorted(folder.glob('*.py')):
            self.assertNotIn('hosted_page_phone', path.read_text(encoding='utf-8'), path.name)


if __name__ == '__main__':
    unittest.main()

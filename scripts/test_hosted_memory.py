"""What a search for hosted files learned is there for the next one (hosted_memory), and a lost stream looks at files of its own quality only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import types
import unittest
from unittest import mock

import shared_files
sys.path.insert(0, str(shared_files.LIB))
import hosted_memory as m  # noqa: E402
import hosted_sources as h  # noqa: E402
import stremio_source as ss  # noqa: E402

GB = 1 << 30


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value


class Kodi(unittest.TestCase):
    def setUp(self):
        self.home = Home()
        patch = mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda number: self.home)})
        patch.start()
        self.addCleanup(patch.stop)


class Memory(Kodi):
    def test_a_file_that_was_none_comes_last_for_ten_minutes(self):
        now = [1000.0]
        clock = lambda: now[0]
        m.note('https://secret.example/a', self.home, clock)
        order = lambda: m.last(['https://secret.example/a', 'b', 'c'], lambda text: text, self.home, clock)
        self.assertEqual(order(), ['b', 'c', 'https://secret.example/a'])      # last, never left out
        self.assertNotIn('secret', self.home.values[m.NAME])      # no address is kept
        second = lambda: m.without(['https://secret.example/a', 'b'], lambda text: text, self.home, clock)
        self.assertEqual(second(), ['b'])      # a second look for the tapped quality leaves it out
        now[0] += m.LAST_FOR + 1
        self.assertEqual((order()[0], len(second())), ('https://secret.example/a', 2))

    def test_no_answer_at_all_says_nothing_about_the_file(self):
        """iPhone coder, 2026-12-31: the phone slept or changed its network, and every file was left out of the second look."""
        clock = lambda: 1000.0
        m.note('a', self.home, clock, silent=True)
        m.note('b', self.home, clock)
        for look, order in ((m.last, ['c', 'a', 'b']), (m.without, ['c', 'a'])):
            self.assertEqual(look(['a', 'b', 'c'], str, self.home, clock), order)

    def test_a_row_says_whether_anybody_answered(self):
        for answers, silent in (([{'status': 0}], True), ([{'status': 404}], False), ([{'status': 200}, {'status': 0, 'error': 'URLError'}], True), ([{'status': 200}, {'status': 404}], False),
                                ([{'status': 200}] * 2 + [{'status': 0}], True)):
            row, left = dict(ROWS[0]), list(answers)
            with mock.patch.multiple(h, _get=lambda *a, **k: left.pop(0), decode_gate=lambda body: 'https://f.example/1', public=lambda url: True, find_button_page=lambda body: 'https://f.example/2'):
                h._walk(row, 'https://p.example', lambda *a, **k: {}, None, time.monotonic() + 20, time.monotonic, lambda text: None)
            self.assertEqual(row['silent'], silent, answers)

    def test_a_file_kodi_could_not_open_is_no_file_for_a_row(self):
        file = lambda: {'url': 'https://dl.files.example/film.mkv?t=%s' % time.time(), 'size': GB}
        page, why = {'status': 200, 'body': ''}, []
        with mock.patch.multiple(h, _get=lambda *a, **k: page, decode_gate=lambda body: 'https://f.example/1', public=lambda url: True, find_button_page=lambda body: 'https://f.example/2',
                                 parse_buttons=lambda body: [('File', 'https://dl.files.example/x')], check_file=lambda *a, **k: file()):
            walk = lambda: h._walk(dict(ROWS[1]), 'https://p.example', lambda *a, **k: {}, None, time.monotonic() + 20, time.monotonic, why.append)
            self.assertTrue(walk())
            m.cannot_open({'file': file()}, self.home)
            self.assertIsNone(walk())
        self.assertIn('Kodi could not open it', why[-1])

    def test_it_stays_small_and_survives_nonsense(self):
        self.home.setProperty(m.NAME, 'not json')
        for number in range(m.MOST + 20):
            m.note(number, self.home, lambda number=number: 1000.0 + number)
        import json
        self.assertEqual(len(json.loads(self.home.values[m.NAME])), m.MOST)
        with mock.patch.dict(sys.modules, {'xbmcgui': None}):      # no Kodi: the order stays, nothing is raised
            m.note('x')
            self.assertEqual(m.last([2, 1], str), [2, 1])

    def test_the_one_quality(self):
        self.assertEqual([m.only(r) for r in (None, {}, {'lost': {}}, {'lost': {'only': '1080p'}}, {'only': '4k'})], ['', '', '', '1080p', '4k'])


ROWS = [{'gate': 'https://g.example/%d' % n, 'quality': q, 'gb': gb, 'label': 'Big Film ' + q} for n, (q, gb) in enumerate((('2160p', 20.0), ('1080p', 6.0), ('1080p', 4.0), ('720p', 2.0)))]


class OurSite(Kodi):
    def read(self, good, **want):
        """-> (the rows that were opened, the file)."""
        opened = []

        def walk(row, *a):
            opened.append(row['gate'][-1])
            return {'url': 'https://f.example/film.mkv', 'size': GB} if row['gate'][-1] in good else None
        page = {'status': 200, 'body': 'x'}
        want = dict({'titles': ['Big Film'], 'year': 2010, 'series': False, 'season': 0, 'episode': 0}, **want)
        with mock.patch.multiple(h, _walk=walk, _get=lambda *a, **k: page, parse_cards=lambda body: [1], pick_card=lambda *a: {'href': '/film'}, parse_rows=lambda *a: [dict(row) for row in ROWS]):
            found = h._read_site('https://site.example', want, None, None, time.monotonic() + 20, time.monotonic, lambda text: None)
        return ''.join(opened), found

    def test_the_next_search_begins_with_the_others(self):
        self.assertEqual(self.read('2')[0], '12')
        opened, found = self.read('2')
        self.assertEqual((opened, found['quality']), ('2', '1080p'))

    def test_a_lost_stream_opens_rows_of_its_quality_only(self):
        self.assertEqual(self.read('3', only='1080p'), ('12', None))
        self.assertEqual(self.read('2', only='1080p')[0], '12')      # both were none: their order stays

    def test_a_search_that_was_stopped_says_nothing(self):
        stop = threading.Event()

        def walk(row, *a):
            stop.set()
        with mock.patch.object(h, '_walk', walk):
            try:
                h._open_rows([dict(ROWS[0])], 'https://p.example', None, stop.is_set, time.monotonic() + 20, time.monotonic, lambda text: None)
            except h.Stop:
                pass
        self.assertEqual(self.home.values, {})


class OutsideServer(Kodi):
    def test_a_file_without_a_size_takes_no_other_file_of_its_host_with_it(self):
        m.cannot_open({'file': {'url': 'https://a.example/bad'}}, self.home)
        self.assertFalse(m.unopened({'file': {'url': 'https://a.example/good'}}, self.home))
        m.cannot_open({'id': 'bad'}, self.home)
        self.assertTrue(m.unopened({'id': 'bad'}, self.home))

    def test_a_file_kodi_could_not_open_is_passed_over(self):
        self.assertTrue(self.search('03', {'only': '1080p'})[2])
        m.cannot_open({'file': {'url': 'https://a.example/other', 'size': GB}}, self.home)      # here every file has this size and host
        self.assertEqual(self.search('03', {'only': '1080p'})[2], [])

    LISTED = [{'url': 'https://a.example/%d.mkv' % n, 'quality': q, 'size': gb, 'name': 'Big Film %d' % n} for n, (q, gb) in enumerate((('1080p', 6.0), ('2160p', 9.0), ('720p', 2.0), ('1080p', 5.0), ('1080p', 4.0)))]

    def search(self, good, request=None, word='not media', together=0):
        """-> (the files that were checked, how many at once, what was found). `together`: so many are waited for, however busy this computer is."""
        checked, state, lock = [], {'now': 0, 'most': 0}, threading.Lock()

        def resolve(url, *a, **k):
            with lock:
                checked.append(url[-5])
                state['now'] += 1
                state['most'] = max(state['most'], state['now'])
            end = time.monotonic() + 5
            while state['most'] < together and time.monotonic() < end:
                time.sleep(0.005)
            time.sleep(0.05)
            with lock:
                state['now'] -= 1
            if url[-5] in good:
                return {'url': url, 'size': GB, 'type': 'video/x-matroska', 'kind': 'file'}
            raise ss.Rejected(word)
        ss._rest.clear()
        ask = dict({'media_type': 'movie', 'title': 'Big Film', 'year': 2010, 'imdb': 'tt1'}, **(request or {}))
        endpoint = ('https://list.example', '', {'site': 'sootio'})
        import hosted_providers
        with mock.patch.multiple(ss, resolve=resolve, ask=lambda *a, **k: ([dict(item) for item in self.LISTED], '')), mock.patch.object(ss.sootio_http, 'account_free', lambda item: True), \
                mock.patch.object(hosted_providers, 'is_on', lambda *a: True), mock.patch('free_http.http_only_check', lambda *a: ('ok', '')), mock.patch('free_http.fallback_check', lambda *a: ('ok', '')):
            import free_http
            with mock.patch.object(free_http, 'OK', 'ok'):
                found = ss.scan(ask, endpoints=[endpoint], fetch=lambda *a, **k: None, min_bytes=0, has_debrid=False, want=1)
        return ''.join(checked), state['most'], [item['url'][-5] for item in found]

    def test_a_lost_stream_checks_all_files_of_its_quality_at_once_and_no_other(self):
        checked, most, found = self.search('4', {'lost': {'only': '1080p'}}, together=3)
        self.assertEqual((sorted(checked), most, found), (['0', '3', '4'], 3, ['4']))
        with mock.patch.object(OutsideServer, 'LISTED', [dict(self.LISTED[0], url='https://a.example/%d.mkv' % n, name=str(n)) for n in range(8)]):
            self.assertEqual(self.search('', {'only': '1080p'}, together=ss.ONLY_WORKERS)[1], ss.ONLY_WORKERS)
            self.assertEqual(self.search('', together=ss.VERIFY_WORKERS)[1], ss.VERIFY_WORKERS)      # every other search as before

    def test_a_second_look_asks_a_file_again_that_gave_no_answer(self):
        for word, again in (('not media (timed out; x)', 1), ('not media (404; x)', 0)):
            self.home.values.clear()
            self.search('', word=word)
            self.assertEqual(bool(self.search('', {'second': True}, word=word)[0]), bool(again), word)

    def test_what_was_no_file_comes_last_the_next_time(self):
        self.search('4', {'only': '1080p'})
        checked, _, found = self.search('4', {'only': '1080p'})
        self.assertEqual((checked[0], found), ('4', ['4']))

    def test_a_check_that_was_ended_says_nothing_about_the_file(self):
        for word in ('stopped', 'left out', 'limited 429'):
            self.search('', word=word)
            self.assertEqual(self.home.values, {})


if __name__ == '__main__':
    unittest.main()

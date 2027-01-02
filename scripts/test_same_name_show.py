"""A show whose name a better known show carries too (HOME PC, 2026-12-31: the series of 1984 played for the one of 1954, a "Best fit")."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import json
import sys
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as o  # noqa: E402
import provider_fallback  # noqa: E402
import source_match as m  # noqa: E402
import stream_quality as q  # noqa: E402

GB = 1 << 30
SEASONS = lambda *counts: [{'season_number': n, 'episode_count': c} for n, c in enumerate(counts, 1)]
SHOWS = {'1': {'id': 1, 'name': 'Harbour Lights', 'first_air_date': '1954-10-18', 'origin_country': ['US'], 'vote_count': 18, 'seasons': SEASONS(39),
               'alternative_titles': {'results': [{'title': 'The Adventures of Harbour Lights'}]}},
         '2': {'id': 2, 'name': 'Harbour Lights', 'first_air_date': '1984-04-24', 'origin_country': ['GB'], 'vote_count': 284, 'seasons': SEASONS(7, 6, 7),
               'alternative_titles': {'results': [{'title': 'The Adventures of Harbour Lights'}]}},
         '3': {'id': 3, 'name': 'Harbour Lights and the Sea', 'first_air_date': '1999-01-01', 'origin_country': ['US'], 'vote_count': 900}}


def answer(url):
    path, query = urlparse(url).path[2:], parse_qs(urlparse(url).query)
    if path == '/search/tv':
        assert query['query'] == ['Harbour Lights']
        return json.dumps({'results': [{k: v for k, v in s.items() if k not in ('seasons', 'alternative_titles')} for s in SHOWS.values()]})
    return json.dumps(SHOWS[path.rsplit('/', 1)[1]])


def show(tmdb, season=1, episode=1, get=answer):
    with mock.patch.object(m, '_cache', {}), mock.patch.object(m, '_cache_loaded', [1]), mock.patch.object(m, '_cache_file', lambda: ''):
        return m.enrich(m.expected('episode', ['Harbour Lights'], tmdb=tmdb, season=season, episode=episode), key='k', get=get)


OLD, KNOWN = show('1'), show('2')


def row(name, size=1.0, cache=o.CACHED, **more):
    item = provider_fallback.normalize(dict({'name': name, 'size': size * GB, 'torrent_hash': name, 'seeders': 5}, **more), 'local')
    item['cache'] = cache
    return item


def marked(*rows, exp=OLD):
    return o.singles_marked(list(rows), provider_fallback.request_from_expected(exp))


class Doubt(unittest.TestCase):
    def test_only_the_lesser_known_show_has_a_rival_and_only_of_the_very_same_name(self):
        self.assertEqual([(r['year'], r['countries'], r['seasons'], r['total']) for r in OLD['rivals']], [(1984, ['GB'], [1, 2, 3], 20)])
        self.assertEqual(KNOWN['rivals'], [])
        json.dumps(OLD)       # the identity is kept and handed on as JSON

    def test_a_name_that_says_nothing_is_kept_and_doubted(self):
        for name in ('The Adventures of Harbour Lights S01E01 720p BluRay', 'Harbour.Lights.S01E01.720p', 'Harbour Lights S01 Complete 720p', 'Harbour Lights Complete Series', '[Grp] Harbour Lights S01E01',
                     'Pack 7/Harbour.Lights.S01E01.mkv'):
            with self.subTest(name):
                self.assertEqual(m.check(name, OLD), (True, ''))
                self.assertTrue(m.doubtful(name, OLD))
                self.assertFalse(m.doubtful(name, KNOWN))      # the one everybody means

    def test_a_year_a_country_or_an_id_settles_it(self):
        for name in ('Harbour.Lights.1954.S01E01.480p', 'Harbour Lights S01E01 (1954) DVDRip', 'Harbour.Lights.US.S01E01', 'Harbour Lights (1954) S01/Harbour.Lights.S01E01.mkv'):
            with self.subTest(name):
                self.assertTrue(m.check(name, OLD)[0])
                self.assertFalse(m.doubtful(name, OLD))
        self.assertFalse(m.doubtful('Harbour.Lights.S01E01', OLD, {'tmdb': 1}))
        self.assertFalse(m.doubtful('Harbour Lights S01', OLD, {'file_name': 'harbour.lights.1954.s01e01.mkv'}))
        self.assertEqual(m.check('Harbour.Lights.1984.S01E01.720p', OLD), (False, 'wrong show year'))

    def test_what_the_other_show_never_had_is_no_doubt(self):
        late = show('1', 1, 30)
        self.assertFalse(m.doubtful('Harbour.Lights.S01E30.480p', late))          # 20 episodes in all, however they are numbered
        self.assertTrue(m.doubtful('Harbour.Lights.S01.480p', late))              # but its first season may be meant
        ninth = dict(OLD, season=9)
        self.assertFalse(m.doubtful('Harbour.Lights.S09E01.480p', ninth))

    def test_a_slow_tmdb_is_not_asked_further(self):
        asked = []
        with mock.patch.object(m, 'RIVAL_SECONDS', -1):
            exp = show('1', get=lambda url: asked.append(urlparse(url).path) or answer(url))
        self.assertEqual([path[2:] for path in asked], ['/tv/1', '/search/tv'])
        self.assertTrue(m.doubtful('Harbour.Lights.S01E01', exp))

    def test_without_tmdb_everything_is_as_before(self):
        def no_search(url):
            if '/search/tv' in url:
                raise OSError('away')
            return answer(url)
        exp = show('1', get=no_search)
        self.assertEqual((exp['rivals'], exp['show_year'], m.check('Harbour.Lights.S01E01', exp)[0]), ([], 1954, True))
        self.assertFalse(m.doubtful('Harbour.Lights.S01E01', exp))
        self.assertFalse(m.doubtful('Harbour.Lights.S01E01', None))


class Order(unittest.TestCase):
    big, sure, small = row('Harbour.Lights.S01E01.2160p', 9), row('Harbour.Lights.1954.S01E01.720p', 1, o.UNCACHED), row('Harbour.Lights.S01E01.720p', 2)

    def rows(self):
        return marked(*[dict(r) for r in (self.big, self.small, self.sure)])

    def test_the_sure_one_leads_and_nothing_is_lost(self):
        ranked = o.rank(self.rows(), True)
        self.assertEqual([r['name'] for r in ranked], [self.sure['name'], self.big['name'], self.small['name']])
        cards = {c['key']: c for c in q.model(ranked, episode=True, play=True)}
        self.assertEqual((cards['720p']['tag'], cards['720p']['file']), ('BEST FIT', o._key(self.sure)))
        self.assertEqual((cards['4k']['tag'], cards['4k']['kind'], cards['4k']['found']), ('UNKNOWN', 'warn', True))
        self.assertEqual(q.props(list(cards.values()), 'T', '')['hint'], '4K: maybe a different show')      # HOME PC, 2027-01-01: the line read as if it were about the sure one too

    def test_it_never_races_against_a_sure_one(self):
        self.assertEqual([r['name'] for r in o.race_group(o.rank(self.rows(), True))], [self.sure['name']])

    def test_only_doubtful_ones_no_best_fit(self):
        cards = q.model(o.rank(marked(dict(self.big), dict(self.small)), True), episode=True)
        self.assertEqual({c['tag'] for c in cards if c['found']}, {'UNKNOWN'})
        self.assertEqual(q.props(cards, 'T', '')['hint'], 'UNKNOWN: maybe a different show')

    def test_the_real_case_starts_the_sure_file_though_it_is_small(self):
        """The show of 1954: two files in doubt that the service holds, and a small one with the year that it would have to fetch."""
        rows = marked(row('The Adventures of Harbour Lights S01E01 720p BluRay', 4.9), row('Harbour Lights S01', 5.7, quality='sd'), row('Harbour.Lights.1954.S01E01.DVD.AV1', 0.3, o.UNCACHED, quality='sd'))
        ranked = o.rank(rows, True)
        cards = {c['key']: c for c in q.model(ranked, episode=True, play=True) if c['found']}
        self.assertEqual({k: (c['tag'], c['size']) for k, c in cards.items()}, {'720p': ('UNKNOWN', '4.9 GB'), 'sd': ('BEST FIT', '0.3 GB')})
        self.assertEqual(Automatic.ask(self, ranked)[1], ['open', 'pick sd'])

    def test_from_peers_too(self):
        import p2p_rules
        ranked = p2p_rules.rank([dict(r, seeders=900 if r.get('doubt') else 6) for r in self.rows()], '720p')
        self.assertEqual(ranked[0]['name'], self.sure['name'])

    def test_the_known_show_is_untouched(self):
        rows = [dict(self.big), dict(self.small)]
        self.assertEqual(o.rank(marked(*[dict(r) for r in rows], exp=KNOWN), True), o.rank(rows, True))


class Automatic(unittest.TestCase):
    def ask(self, rows):
        import own_play
        calls = []

        class Sheet:
            def __init__(self, cards, title, sub, art, meta='', **extra):
                self.cards, self.state = cards, {'auto': True}
            def open(self): calls.append('open')
            def fill(self, cards, *_): self.cards = cards
            def pick(self, key): calls.append('pick ' + key)
            def wait(self): calls.append('asked auto=%s' % self.state['auto']); return '720p'
            def ask(self): return self.wait()
        with mock.patch.object(own_play, 'page_art', lambda *a, **k: ({}, '')), mock.patch.object(own_play, 'profile_dir', lambda: ''), mock.patch.object(own_play, 'tv_failed', lambda v: set()):
            choose = own_play.make_chooser({'title': 'T', 'type': 'episode'}, None, {}, sheet_factory=Sheet, visible=lambda c: q.AUTO in c)[0]
            return choose(o.rank(rows, True)), calls

    def test_it_asks_when_nothing_is_surely_this_show(self):
        answer_, calls = self.ask(marked(row('Harbour.Lights.S01E01.720p')))
        self.assertEqual((answer_, calls), ('720p', ['open', 'asked auto=False']))

    def test_a_sure_one_starts_by_itself_as_before(self):
        self.assertEqual(self.ask(marked(row('Harbour.Lights.1954.S01E01.720p'), row('Harbour.Lights.S01E01.2160p')))[1], ['open', 'pick 720p'])


class Saved(unittest.TestCase):
    """HOME PC, 2027-01-01: a profile that had played the wrong show before started it again by itself: a saved search, its saved link, and the quality kept for the season."""
    VALUES = {'title': 'Harbour Lights', 'type': 'episode', 'tmdb': '1', 'imdb': 'tt1', 'season': '1', 'episode': '1'}
    WRONG, RIGHT = 'The Adventures of Harbour Lights S01E01 720p BluRay', 'Harbour.Lights.1954.S01E01.480p'

    def setUp(self):
        import tempfile
        import own_play
        import own_prefetch
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.play_, self.ahead = folder.name, own_play, own_prefetch
        self.asked, self.played, self.tap, self.bad = [], [], '720p', ()

    def request(self):
        return dict(provider_fallback.request_from_expected(OLD), imdb='tt1', hand=q.taken(self.folder, self.VALUES))

    def start(self, rows, auto=False, **values):
        """One play from a search an older version saved. -> the result; `asked`: what the card showed when it asked."""
        test, values = self, dict(self.VALUES, **values)
        store = self.ahead.Store(self.folder)
        for item in rows:
            self.assertNotIn('doubt', item)
        store.save(self.ahead.key_of(values), rows)
        store.merge(self.ahead.key_of(values), links={str(o._key(rows[0])): {'url': 'https://saved.example/1', 'time': store.clock()}})

        class Sheet:
            def __init__(self, cards, *_, **__):
                self.cards, self.state = cards, {'auto': True}
            def open(self): pass
            def close(self): pass
            def fill(self, cards, *_): self.cards = cards
            def pick(self, key): pass
            def ask_again(self, why): pass
            def refresh(self, cards): self.cards = cards
            def wait(self):
                test.asked.append({c['key']: c['tag'] for c in self.cards if c['found']})
                return test.tap
            def ask(self): return self.wait()

        def resolve(item, request, token, cancel=None, timeout=0):
            if item['name'] in self.bad:
                raise OSError('gone')
            return 'https://new.example/1'
        request = self.request()
        kept = store.fresh(self.ahead.key_of(values))
        self.assertIsNotNone(kept)
        saved = self.ahead.take(values, store, request=request)
        self.assertEqual(saved[0]['prelink'], 'https://saved.example/1')
        for item in saved:
            if item['name'] in self.bad:
                item.pop('prelink', None)
        with mock.patch.object(self.play_, 'page_art', lambda *a, **k: ({}, '')), mock.patch.object(self.play_, 'profile_dir', lambda: self.folder), \
                mock.patch.object(self.play_, 'tv_failed', lambda v: set()), mock.patch.object(self.play_, 'tell', lambda text: None):
            choose, _close, how = self.play_.make_chooser(values, None, {}, sheet_factory=Sheet, visible=lambda c: auto and q.AUTO in c)
            result = o.run(request, lambda *a, **k: self.fail('searched again'), ['service'], 'token', resolve, choose=choose, saved=saved)
            if result.kind == o.PLAY:
                self.played.append(result.item['name'])
                self.play_.announce(values, result, how)
        return result

    def test_the_quality_kept_for_the_season_does_not_start_a_saved_file_that_is_maybe_another_show(self):
        q.remember(self.folder, self.VALUES, '720p')
        self.tap = None
        self.assertEqual((self.start([row(self.WRONG)]).kind, self.asked), (o.CANCELED, [{'720p': 'UNKNOWN'}]))

    def test_nor_does_auto_select(self):
        self.tap = None
        self.assertEqual((self.start([row(self.WRONG)], auto=True).kind, self.asked), (o.CANCELED, [{'720p': 'UNKNOWN'}]))

    def test_nor_does_a_lost_stream(self):
        self.assertEqual((self.start([row(self.WRONG)], lost_step='1', wait_for='720p').kind, self.asked), (o.CANCELED, []))

    def test_what_a_person_taps_plays_and_is_theirs_from_then_on(self):
        for auto in (False, True):
            with self.subTest(auto=auto):
                self.setUp()
                first = self.start([row(self.WRONG)], auto=auto)
                self.assertEqual((first.url, self.played, len(self.asked)), ('https://saved.example/1', [self.WRONG], 1))
                self.assertEqual(self.start([row(self.WRONG)], auto=auto).kind, o.PLAY)      # Continue, the next day: no question
                self.assertEqual(len(self.asked), 1)
                self.assertEqual(self.start([row('Harbour Lights S01E01 720p WEB')], auto=auto).kind, o.PLAY)
                self.assertEqual(len(self.asked), 2)      # another file in doubt is a new question
        other = dict(self.VALUES, season='2')
        self.assertEqual(q.taken(self.folder, other), '')

    def test_a_sure_file_of_another_quality_plays_instead(self):
        q.remember(self.folder, self.VALUES, '720p')
        self.assertEqual((self.start([row(self.WRONG), row(self.RIGHT)]).kind, self.played, self.asked), (o.PLAY, [self.RIGHT], []))

    def test_when_the_sure_ones_do_not_start_the_card_asks_and_nothing_slips_in(self):
        for auto, kept in ((True, ''), (False, 'sd'), (False, '')):
            with self.subTest(auto=auto, kept=kept):
                self.setUp()
                if kept:
                    q.remember(self.folder, self.VALUES, kept)
                self.bad = (self.RIGHT,)
                taps = iter([None] if auto or kept else ['sd', None])      # the first question is answered with the sure one, the next with Back

                class Shown(list):
                    def append(inner, shown):
                        list.append(inner, shown)
                        self.tap = next(taps)
                self.asked = Shown()
                result = self.start([row(self.RIGHT), row(self.WRONG), row('Harbour.Lights.S01E01.480p.WEB')], auto=auto)
                self.assertEqual((result.kind, self.played), (o.CANCELED, []))
                self.assertEqual(self.asked[-1], {'720p': 'UNKNOWN', 'sd': 'UNKNOWN'})

    def test_a_card_whose_window_went_away_comes_back_and_asks(self):
        """HOME PC, 2027-01-01, e722d4bc: kept SD, both SD files not stored, the one stored file is in doubt. The card's window went away while the service fetched, and the question never showed."""
        import threading
        import time
        from types import SimpleNamespace as NS
        q.remember(self.folder, self.VALUES, 'sd')
        rows = [dict(row('Harbour.Lights.1954.S01E01.480p'), cache=o.UNCACHED), dict(row('Harbour.Lights.1954.S01E01.DVDRip.480p'), cache=o.UNCACHED, torrent_hash='b' * 40), row(self.WRONG)]
        for losses, kind, windows in ((1, o.PLAY, 2), (99, o.CANCELED, q.BACK + 1)):
            opened, up, lines = [], [None], []

            class Window:
                def __init__(self, *a): opened.append(self); self.at = time.monotonic(); self.props = {}
                def doModal(self): up[0] = self; self.onInit()
                def setProperty(self, k, v): self.props[k] = v
                def setFocusId(self, n): pass
                def getFocusId(self): return 0
                def close(self): up[0] = None if up[0] is self else up[0]

            def see(text):
                if 'IsVisible(%s)' % q.WINDOW not in text:
                    return False
                if up[0] is not None and len(opened) <= losses and time.monotonic() - up[0].at > 0.15:
                    up[0] = None                     # Kodi took it off the screen and told nobody
                return up[0] is not None

            def rest(ms):
                time.sleep(ms / 1000.0)
                if up[0] is not None and up[0].props.get('hint', '').startswith("Couldn't start"):
                    up[0].onClick(next(q.ROW0 + n for n, c in enumerate(q.arrange(sheets[-1].cards)) if c['key'] == '720p'))
            sheets, home = [], NS(getProperty=lambda k: '', setProperty=lambda k, v: None, clearProperty=lambda k: None)

            def factory(cards, *a, **k):
                sheets.append(q.Sheet(cards, *a, xbmcgui=NS(WindowXMLDialog=Window, Window=lambda i: home), xbmc=NS(getCondVisibility=see, getInfoLabel=lambda t: 'Videos', sleep=rest), **k))
                return sheets[-1]

            def resolve(item, request, token, cancel=None, timeout=0):
                if item['name'] == self.WRONG:
                    return 'https://new.example/720'
                while not cancel():
                    time.sleep(0.02)
                raise TimeoutError()

            def gone():
                sheets[-1].stay_up()
                return sheets[-1].cancelled()
            request = self.request()
            saved = o.doubts_marked([dict(r) for r in rows], request)
            with self.subTest(losses=losses), mock.patch.object(self.play_, 'page_art', lambda *a, **k: ({}, '')), mock.patch.object(self.play_, 'profile_dir', lambda: self.folder), \
                    mock.patch.object(self.play_, 'tv_failed', lambda v: set()), mock.patch.object(o, 'RACE_STORED_SECONDS', 1.2), mock.patch.object(q, 'LOOK', 0.03), \
                    mock.patch.object(o, 'line', lambda log, text: lines.append(text)):
                choose, close, how = self.play_.make_chooser(self.VALUES, None, {}, sheet_factory=factory, visible=lambda c: False)
                how['begin']()
                box = []
                one = threading.Thread(target=lambda: box.append(o.run(request, lambda *a, **k: [], ['service'], 'token', resolve, choose=choose, saved=saved, cancel=gone)), daemon=True)
                one.start()
                one.join(15)
                self.assertEqual([r.kind for r in box], [kind], lines)        # an end, always
                self.assertEqual(len(opened), windows)
                self.assertTrue(any('went away by itself' in text for text in lines))
                if kind == o.PLAY:
                    self.assertEqual(box[0].url, 'https://new.example/720')

    def test_back_or_a_film_that_plays_never_brings_the_card_back(self):
        from types import SimpleNamespace as NS
        for what in ('back', 'closed', 'plays', 'never seen'):
            opened = []
            sheet = q.Sheet([], 'T', '', xbmcgui=NS(), xbmc=NS(getCondVisibility=lambda text: what == 'plays' and text == 'Player.HasMedia', getInfoLabel=lambda t: '', sleep=lambda ms: None))
            sheet.open = lambda: opened.append(1)
            sheet.window = None if what == 'closed' else NS(close=lambda: None)
            sheet.state.update(up=what != 'never seen', seen=what != 'never seen', opened=0.0, closed=what == 'back')
            for moment in range(1, 60):
                sheet.stay_up(lambda: float(moment))
            self.assertEqual((opened, sheet.state['closed']), ([], what == 'back'), what)

    def test_a_kodi_that_never_names_the_card_changes_nothing(self):
        """Window.IsVisible says no for a card that is there (another file name, a slow device): a good card is never opened again or cancelled, and its tap is the answer."""
        import threading
        from types import SimpleNamespace as NS
        for asks in ('wait', 'message'):
            now, opened, closed, lines, there, over = [0.0], [], [], [], threading.Event(), threading.Event()
            self.addCleanup(over.set)

            class Window:
                def __init__(self, *a): opened.append(self)
                def doModal(self): self.onInit(); there.set(); over.wait(20)
                def setProperty(self, k, v): pass
                def setFocusId(self, n): pass
                def getFocusId(self): return 0
                def close(self): closed.append(1)

            def rest(ms):
                now[0] += ms / 1000.0
                if now[0] > 120 and not sheet.state.get('done'):
                    sheet.state['done'] = True
                    sheet.state.update(answer='sd', pressed=2)
            home = NS(getProperty=lambda k: '', setProperty=lambda k, v: None, clearProperty=lambda k: None)
            sheet = q.Sheet([], 'T', '', xbmcgui=NS(WindowXMLDialog=Window, Window=lambda i: home), xbmc=NS(getCondVisibility=lambda text: False, getInfoLabel=lambda t: '', sleep=rest))
            real = sheet.stay_up
            sheet.stay_up = lambda: real(lambda: now[0])
            with mock.patch.object(o, 'line', lambda log, text: lines.append(text)):
                sheet.open()
                self.assertTrue(there.wait(5))
                sheet.state['opened'] = 0.0
                got = sheet.wait() if asks == 'wait' else sheet.message('H', 'B', ['A', 'B'])
            self.assertEqual((got, len(opened), closed, sheet.state['closed']), ('sd' if asks == 'wait' else 2, 1, [], False))
            self.assertGreater(now[0], 120)
            self.assertEqual([text for text in lines if text.startswith('quality card')], ['quality card: not seen by Kodi, left as it is'])

    def test_a_card_that_went_before_the_first_look_comes_back_too(self):
        """Under load (2027-01-01): shown, gone 0.15 s later, and stay_up looked only then: it counted as never seen and the question waited for ever."""
        import threading
        from types import SimpleNamespace as NS
        shown, opened, over = [True], [], threading.Event()
        self.addCleanup(over.set)

        class Window:
            def __init__(self, *a): opened.append(self); shown[0] = True; self.there = threading.Event()
            def doModal(self): self.onInit(); self.there.set(); over.wait(20)
            def setProperty(self, k, v): pass
            def setFocusId(self, n): pass
            def getFocusId(self): return 0
            def close(self): pass
        home = NS(getProperty=lambda k: '', setProperty=lambda k, v: None, clearProperty=lambda k: None)
        sheet = q.Sheet([], 'T', '', xbmcgui=NS(WindowXMLDialog=Window, Window=lambda i: home),
                        xbmc=NS(getCondVisibility=lambda text: q.WINDOW in text and shown[0], getInfoLabel=lambda t: '', sleep=lambda ms: None))
        sheet.open()
        self.assertTrue(opened[0].there.wait(5))
        shown[0] = False                     # Kodi took it away before anybody asked
        for moment in (1000, 1001, 1002):
            sheet.stay_up(lambda: float(moment))
        self.assertEqual(len(opened), 2)

    def test_a_card_opened_again_that_never_comes_up_ends_the_question(self):
        from types import SimpleNamespace as NS
        now, opened = [0.0], []
        sheet = q.Sheet([], 'T', '', xbmcgui=NS(), xbmc=NS(getCondVisibility=lambda text: False, getInfoLabel=lambda t: '', sleep=lambda ms: now.__setitem__(0, now[0] + ms / 1000.0)))

        def again():
            opened.append(now[0])
            sheet.window, sheet.state['opened'] = NS(close=lambda: None), now[0]
        sheet.open, sheet.window, real = again, NS(close=lambda: None), sheet.stay_up
        sheet.stay_up = lambda: real(lambda: now[0])
        sheet.state.update(up=True, seen=True, opened=0.0)      # it was on the screen once
        self.assertIsNone(sheet.wait())
        self.assertEqual((len(opened), sheet.state['closed']), (q.BACK, True))
        self.assertTrue(all(b - a >= q.SLOW for a, b in zip(opened, opened[1:])), opened)

    def test_the_known_show_starts_from_its_saved_search_as_before(self):
        q.remember(self.folder, self.VALUES, '720p')
        with mock.patch.object(self, 'request', lambda: dict(provider_fallback.request_from_expected(KNOWN), imdb='tt2')):
            self.assertEqual((self.start([row(self.WRONG)]).kind, self.asked), (o.PLAY, []))


class KeptLink(unittest.TestCase):
    """The third way in: the watch step opens the link a title was last played from again, with no search at all."""
    def judged(self, link, tmdb='1'):
        return m.other_show(link, 'Harbour Lights', tmdb, '1', '1', look=lambda exp: show(exp['tmdb'], exp['season'], exp['episode']))

    def test_the_file_name_in_the_link_is_judged(self):
        self.assertTrue(self.judged('https://d.example/dl/abc/The%20Adventures%20of%20Harbour%20Lights%20S01E01%20720p.mkv'))
        self.assertTrue(self.judged('https://d.example/dl/abc/0001'))      # a name that says nothing
        self.assertFalse(self.judged('https://d.example/dl/abc/Harbour.Lights.1954.S01E01.mkv?x=1'))
        self.assertFalse(self.judged('https://d.example/dl/abc/Harbour.Lights.S01E01.mkv', '2'))
        self.assertFalse(self.judged('https://d.example/dl/abc/0001', '2'))

    def test_nothing_known_is_as_before_and_never_waited_for_long(self):
        import time
        self.assertFalse(m.other_show('https://d.example/Harbour.Lights.S01E01.mkv', 'Harbour Lights', '1', '1', '1', look=lambda exp: 1 / 0))
        began = time.monotonic()
        self.assertFalse(m.other_show('https://d.example/Harbour.Lights.S01E01.mkv', 'Harbour Lights', '1', '1', '1', seconds=0.1, look=lambda exp: time.sleep(1)))
        self.assertLess(time.monotonic() - began, 0.8)
        away = lambda exp: show(exp['tmdb'], get=lambda url: 1 / 0)
        self.assertIsNone(m.other_show('https://d.example/Harbour.Lights.S01E01.mkv', 'Harbour Lights', '1', '1', '1', look=away))      # not answered is told apart from no doubt
        self.assertIs(self.judged('https://d.example/dl/abc/Harbour.Lights.S01E01.mkv', '2'), False)

    def test_when_the_person_took_it_is_kept_with_the_choice(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            v = Saved.VALUES
            self.assertEqual(q.taken_since(folder, v), 0)
            q.remember(folder, v, '720p', now=50, file='abc')
            q.remember(folder, v, 'sd', now=90)
            self.assertEqual((q.recall(folder, v), q.taken(folder, v), q.taken_since(folder, v)), ('sd', 'abc', 50))


class Hosted(unittest.TestCase):
    """The same for hosted files: found now, on the title's page, or while the episode before it played."""
    WRONG = {'url': 'https://a.example/1.mkv', 'quality': '720p', 'size': 2 * GB, 'name': 'Harbour Lights S01E01 720p'}
    RIGHT = {'url': 'https://b.example/2.mkv', 'quality': '720p', 'size': 1 * GB, 'name': 'Harbour Lights 1954 S01E01 720p'}

    def play(self, files, ask=None, again=None):
        import hosted_ahead
        import hosted_sources
        request = provider_fallback.request_from_expected(OLD)
        judge = lambda item: bool(o.doubts_marked([dict(item)], request)[0].get('doubt'))
        ready = hosted_ahead.Ready(None, 'k', files=[dict(f) for f in files])
        return hosted_sources.play_result(ready, o.Result(o.NONE), ask=ask, rank=(lambda items: o.rank(items, True)) if ask else None, again=again, judge=judge)

    def setUp(self):
        import hosted_memory
        held = mock.patch.object(hosted_memory, 'unopened', lambda *a, **k: False)
        held.start()
        self.addCleanup(held.stop)

    def test_without_a_card_it_is_not_started(self):
        self.assertEqual(self.play([self.WRONG]).kind, o.NONE)
        self.assertEqual(self.play([self.WRONG, self.RIGHT]).url.split('|')[0], self.RIGHT['url'])

    def test_the_box_shows_the_sure_file_and_only_sure_ones_follow_it(self):
        seen = []
        result = self.play([self.WRONG, self.RIGHT], ask=lambda rows: seen.append([(r['name'], bool(r.get('doubt'))) for r in rows]) or '720p')
        self.assertEqual((seen, result.url.split('|')[0]), ([[(self.RIGHT['name'], False)]], self.RIGHT['url']))
        self.assertIsNone(result.item['next_file']())

    def test_a_tapped_one_plays_and_is_remembered_as_that(self):
        seen = []
        result = self.play([self.WRONG], ask=lambda rows: seen.append(rows[0].get('doubt')) or '720p')
        self.assertEqual((seen, result.kind, result.item['checked']['doubt']), ([True], o.PLAY, True))
        theirs = dict(provider_fallback.request_from_expected(OLD), hand=o.file_id(result.item['checked']))      # the next start: no doubt any more, as a listed file and as a checked one
        for size in (self.WRONG['size'], self.WRONG['size'] / GB):
            self.assertNotIn('doubt', o.doubts_marked([dict(self.WRONG, size=size)], theirs)[0])
        self.assertIn('doubt', o.doubts_marked([dict(self.WRONG, size=3 * GB)], theirs)[0])


if __name__ == '__main__':
    unittest.main()

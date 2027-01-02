"""stream_quality (DEC-096): the four cards, their tags and lines, the window properties, the switches, the season memory, the banner and the own_play chooser. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
import own_pipeline as p  # noqa: E402
import stream_quality as q  # noqa: E402

GB = 1 << 30


def row(h, quality, gb, cache=p.CACHED):
    return {'provider': 'local', 'torrent_hash': h * 40, 'quality': quality, 'size': gb * GB, 'seeders': 5, 'name': 'Movie.2020.%s' % quality, 'site': 'a', 'cache': cache}


def ranked(rows, fit=None):
    return p.rank(rows, fit=fit)


class Cards(unittest.TestCase):
    def test_four_cards_in_order_with_best_fit_on_what_best_match_plays(self):
        cards = q.model(ranked([row('a', '1080p', 4.4), row('b', '720p', 1.9), row('c', '4k', 21)]))
        self.assertEqual([c['label'] for c in cards], ['4K', '1080p', '720p', 'SD'])
        self.assertEqual([c['found'] for c in cards], [True, True, True, False])
        self.assertEqual([c['tag'] for c in cards], ['BEST FIT', '', '', ''])      # nothing known about the connection: the highest quality is what Best match plays
        self.assertEqual(cards[1]['size'], '4.4 GB')
        cards = q.model(ranked([row('a', '1080p', 4.4), row('b', '720p', 1.9)]))
        self.assertEqual(([c['tag'] for c in cards], cards[0]['found'], cards[1]['line']), (['', 'BEST FIT', '', ''], False, 'Good fit'))

    def test_a_season_pack_is_labelled_and_a_single_episode_wins_its_quality(self):
        pack = dict(row('a', 'sd', 77), name='Smallville S01 Complete 480p DVDRip')
        single = dict(row('b', 'sd', 0.4), name='Smallville S01E01 Pilot 480p')
        cards = q.model(ranked([single, pack]))
        self.assertEqual(next(c for c in cards if c['key'] == 'sd')['size'], '0.4 GB')
        cards = q.model(ranked([pack]))
        self.assertEqual(next(c for c in cards if c['key'] == 'sd')['size'], 'Season pack \u00b7 77.0 GB')
        self.assertTrue(q.is_pack({'name': 'Show.Season.1.Complete'}) and not q.is_pack({'name': 'Show.S01E02.720p'}))
        self.assertFalse(q.is_pack({'name': 'Charade 1963 1080p BluRay'}))

    def test_a_films_card_never_shows_a_collection_as_one_film(self):
        card = lambda cards, key: next(c for c in cards if c['key'] == key)
        night = dict(row('a', 'sd', 62.4), name='Night.of.the.Living.Dead.Collection.1968-1990.480p')
        moon = dict(row('b', 'sd', 55.2), name='Moon.2009.480p')                   # no marker in the name: too heavy for an SD film
        both = dict(row('c', 'sd', 14), name='Moon.2009.Duncan.Jones.Trilogy.2009.2011.2016.480p')
        single = dict(row('d', 'sd', 1.3), name='Moon.2009.480p.DVDRip')
        self.assertEqual(card(q.model(ranked([night])), 'sd')['size'], 'Collection \u00b7 62.4 GB')
        self.assertEqual(card(q.model(ranked([moon])), 'sd')['size'], 'Collection \u00b7 55.2 GB')
        self.assertEqual(card(q.model(ranked([moon, single])), 'sd')['size'], '1.3 GB')      # one film's file always beats it
        self.assertEqual(card(q.model(ranked([both, single])), 'sd')['size'], '1.3 GB')
        self.assertTrue(q.is_pack({'name': 'Alien.1979.2003.Directors.Cut', 'quality': '1080p'}) and q.is_pack(night) and q.is_pack(both))
        self.assertFalse(q.is_pack(dict(row('e', '4k', 70), name='Dune.2021.2160p.UHD.Remux')))      # 4K has no ceiling
        self.assertFalse(q.is_pack(dict(row('f', '1080p', 30), name='Charade.1963.1080p.Remux')))

    def test_a_year_in_the_films_own_title_is_not_a_second_film(self):
        for title, year, name in (('Blade Runner 2049', '2017', 'Blade.Runner.2049.2017.1080p.BluRay'), ('1917', '2019', '1917.2019.1080p.WEB-DL'),
                                  ('2001: A Space Odyssey', '1968', '2001.A.Space.Odyssey.1968.1080p'), ('2012', '2009', '2012.2009.1080p.BluRay')):
            film = {'title': title, 'year': year}
            item = dict(row('a', '1080p', 9), name=name)
            self.assertFalse(q.is_pack(item, False, film), name)
            self.assertEqual(next(c for c in q.model(ranked([item]), None, False, film) if c['key'] == '1080p')['size'], '9.0 GB')
        night = {'title': 'Night of the Living Dead', 'year': '1968'}
        self.assertTrue(q.is_pack({'name': 'Night.of.the.Living.Dead.1968.1990.1080p'}, False, night))      # another year than its own: two films
        self.assertTrue(q.is_pack({'name': 'Blade.Runner.1982.2049.2017.1080p'}, False, {'title': 'Blade Runner 2049', 'year': '2017'}))
        self.assertTrue(q.is_pack({'name': 'Alien.1979.2003.Directors.Cut'}))      # no request: two different years still read as a collection

    def test_an_episode_card_never_shows_a_torrent_that_names_no_episode_as_one_file(self):
        loose = dict(row('a', 'sd', 5), name='Breaking Bad 480p DVDRip')
        single = dict(row('b', '1080p', 1.1), name='Breaking.Bad.S01E01.1080p')
        card = lambda cards, key: next(c for c in cards if c['key'] == key)
        self.assertEqual(card(q.model(ranked([loose]), None, True), 'sd')['size'], 'Season pack \u00b7 5.0 GB')
        self.assertEqual(card(q.model(ranked([loose]), None, False), 'sd')['size'], '5.0 GB')      # a film or an unnamed source stays as it was
        self.assertEqual(card(q.model(ranked([single]), None, True), '1080p')['size'], '1.1 GB')

    def test_there_is_no_may_buffer_pill(self):
        fit = p.make_fit({'media_type': 'movie'}, limit=10.0)
        cards = q.model(ranked([row('a', '1080p', 4.4), row('c', '4k', 30)], fit), fit)
        self.assertNotIn('MAY BUFFER', [c['tag'] for c in cards])        # owner, DEC-102: not in the mockup
        self.assertEqual((cards[0]['tag'], cards[1]['tag']), ('', 'BEST FIT'))

    def test_lighter_and_smallest_lines(self):
        cards = q.model(ranked([row('a', '1080p', 4.4), row('b', '720p', 1.9), row('c', 'sd', .7)]))
        self.assertEqual((cards[2]['line'], cards[3]['line']), ('Lighter', 'Smallest'))

    def test_nothing_found_stays_in_place_and_says_so(self):
        out = q.props(q.model(ranked([row('a', '1080p', 4.4)])), 'Wolf Hall', 'Movie \u00b7 2015')
        # Fixed places (DEC-102): 4K, 1080p, 720p, SD, whatever fits best.
        self.assertEqual((out['q.1.label'], out['q.1.off'], out['q.1.size'], out['q.1.tag']), ('4K', '1', 'Not found', ''))
        self.assertEqual((out['q.2.label'], out['q.2.off'], out['q.2.tag'], out['q.2.kind']), ('1080p', '', 'BEST FIT', 'best'))

    def test_no_source_names_anywhere_in_the_properties(self):
        rows = [row('a', '1080p', 4.4)]
        rows[0]['site'] = 'apibay'
        rows[0]['name'] = 'Release.Group.Name.1080p'
        text = ' '.join(q.props(q.model(ranked(rows)), 'T', 'S').values()).lower()
        self.assertNotIn('apibay', text)
        self.assertNotIn('release', text)


class Props(unittest.TestCase):
    def test_a_tapped_box_shows_opening_and_the_others_dim(self):
        out = q.props(q.model(ranked([row('a', '1080p', 4.4), row('b', '720p', 1.4)])), 'The Bear', 'S02 \u00b7 E03', tapped='1080p')
        self.assertEqual((out['q.2.on'], out['busy'], out['hint'], out['note']), ('1', '1', 'Opening 1080p\u2026', ''))
        self.assertEqual((out['q.3.on'], out['q.2.tag']), ('', 'BEST FIT'))        # the tapped best fit keeps its pill
        self.assertEqual(q.props(q.model([]), 'T', 'S')['hint'], 'Best fit is highlighted')

    def test_the_places_never_move_and_every_best_fit_case_is_tagged(self):
        cards = q.model([row('a', '720p', 1.9), row('b', '1080p', 4.4), row('c', 'sd', .7)])   # as the pipeline ranked them: 720p leads
        self.assertEqual([c['label'] for c in q.arrange(cards)], ['4K', '1080p', '720p', 'SD'])
        for best, slot in (('4k', 1), ('1080p', 2), ('720p', 3), ('sd', 4)):
            rows = [row('a', best, 4)] + [row(str(n), b, 2) for n, b in enumerate(('4k', '1080p', '720p', 'sd')) if b != best]
            out = q.props(q.model(rows), 'T', 'Movie')
            self.assertEqual([out['q.%d.tag' % n] for n in range(1, 5)], ['BEST FIT' if n == slot else '' for n in range(1, 5)], best)

    def test_the_tags_and_sizes_are_never_longer_than_the_boxes_allow(self):
        out = q.props(q.model(ranked([row('a', '4k', 12.4)])), 'T', 'Movie')
        self.assertEqual(out['q.1.size'], '12.4 GB')
        self.assertEqual(q.BUSY_NOTE % '1080p', 'Opening 1080p\u2026')

    def test_the_line_under_the_logo(self):
        self.assertEqual(q.meta_line({'rating': 8.12, 'year': '2018', 'genres': ['Crime', 'Drama', 'Thriller']}), '\u2605 8.1 \u00b7 2018 \u00b7 Crime / Drama')
        self.assertEqual(q.meta_line({'year': '1995'}), '1995')
        self.assertEqual(q.meta_line({}), '')
        self.assertEqual(q.meta_line({'rating': 'x', 'year': ''}), '')

    def test_the_picture_arguments_are_still_accepted_and_ignored(self):
        out = q.props(q.model(ranked([row('a', '1080p', 4.4)])), 'Show', 'S01 \u00b7 E01', art={'fanart': 'f.jpg', 'clearlogo': 'l.png'}, meta='1995')
        self.assertEqual(out['poster'], '')
        self.assertEqual(q.props(q.model([]), 'T', 'S', art={'poster': 'p.jpg'})['poster'], 'p.jpg')

    def test_sub_lines(self):
        self.assertEqual(q.sub_line({'type': 'episode', 'season': '2', 'episode': '3'}), 'S02 · E03')
        self.assertEqual(q.sub_line({'type': 'movie', 'year': '1995'}), '1995')
        self.assertEqual(q.sub_line({'type': 'movie', 'year': '1995'}, runtime=170 * 60), '1995 · 2 h 50 min')


class Memory(unittest.TestCase):
    ep = {'type': 'episode', 'tmdb': '136315', 'season': '2', 'episode': '3'}

    def test_a_season_remembers_and_another_season_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(q.remember(d, self.ep, '1080p'))
            self.assertEqual(q.recall(d, dict(self.ep, episode='4')), '1080p')
            self.assertEqual(q.recall(d, dict(self.ep, season='3')), '')

    def test_a_film_is_never_remembered(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(q.remember(d, {'type': 'movie', 'tmdb': '949'}, '1080p'))
            self.assertEqual(q.recall(d, {'type': 'movie', 'tmdb': '949'}), '')

    def test_the_file_stays_small(self):
        with tempfile.TemporaryDirectory() as d:
            for n in range(q.KEEP_MAX + 30):
                q.remember(d, dict(self.ep, tmdb=str(n)), '720p', now=n)
            self.assertEqual(len(q._load(d)), q.KEEP_MAX)

    def test_switches(self):
        on = lambda cond: cond == 'Skin.HasSetting(%s)' % q.AUTO
        self.assertTrue(q.auto_on(on))
        self.assertTrue(q.keep_on(on))
        self.assertFalse(q.keep_on(lambda cond: cond == 'Skin.HasSetting(%s)' % q.NO_KEEP))
        self.assertFalse(q.auto_on(lambda cond: False))


class Banner(unittest.TestCase):
    def test_words(self):
        self.assertEqual(q.banner('1080p', '', 'auto'), 'Playing in 1080p')
        self.assertEqual(q.banner('1080p', '1080p', 'kept'), 'Playing in 1080p, like the last episode')
        self.assertEqual(q.banner('720p', '1080p', 'picked'), "Couldn't start 1080p. Playing in 720p")
        self.assertEqual(q.banner('1080p', '1080p', 'picked'), '')


class Chooser(unittest.TestCase):
    values = {'type': 'episode', 'tmdb': '1', 'season': '1', 'episode': '2', 'title': 'Show'}

    class FakeSheet(object):
        shown = []

        def __init__(self, cards, title, sub, art=None, meta=''):
            self.cards, self.title, self.sub, self.closed = cards, title, sub, False
            Chooser.FakeSheet.shown.append(self)

        def ask(self):
            return '720p'

        picked = None

        def open(self):
            self.opened = True

        def pick(self, key):
            self.picked = key

        def fill(self, cards, art=None, meta=''):
            self.cards = cards

        def wait(self):
            return '720p'

        def set_art(self, art, meta=''):
            self.art = art

        def close(self):
            self.closed = True

    def make(self, auto=False, no_keep=False, remembered='', keep=True):
        import own_play
        import unittest.mock as mock
        flags = {q.AUTO: auto, q.NO_KEEP: no_keep}
        visible = lambda cond: flags.get(cond[len('Skin.HasSetting('):-1], False)
        self.FakeSheet.shown = []
        with tempfile.TemporaryDirectory() as d:
            if remembered:
                q.remember(d, self.values, remembered)
            with mock.patch.object(own_play, 'profile_dir', lambda: d), mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
                return own_play.make_chooser(self.values, None, {}, sheet_factory=self.FakeSheet, visible=visible, keep=keep)

    def test_auto_select_asks_nothing_but_shows_the_card_picking(self):      # board 1 (2026-12-08): the card opens at once and says it is picking for you
        choose, closer, state = self.make(auto=True)
        state['begin']()
        self.assertEqual(len(self.FakeSheet.shown), 1)
        self.assertIsNone(choose(ranked([row('a', '1080p', 4), row('b', '720p', 1)])))      # Best match: no tap, no answer to wait for
        sheet = self.FakeSheet.shown[0]
        self.assertEqual((len(self.FakeSheet.shown), state['how'], sheet.picked), (1, 'auto', '1080p'))
        closer()
        self.assertTrue(sheet.closed)

    def test_a_download_with_auto_select_still_shows_no_card(self):
        import own_play
        import unittest.mock as mock
        flags = {q.AUTO: True}
        with mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
            choose, _, state = own_play.make_chooser(self.values, None, {}, sheet_factory=self.FakeSheet, visible=lambda cond: flags.get(cond[len('Skin.HasSetting('):-1], False), verb='download')
        self.assertIsNone(choose)

    def test_the_auto_card_says_picking_for_you(self):
        out = q.props(q.model([]), 'Show', 'S01', auto=True, searching=True)
        self.assertEqual((out['head'], out['hint'], out['note']), ('Picking for you', q.FINDING_HINT, ''))
        cards = q.model(ranked([row('a', '4k', 5), row('b', '1080p', 4)]))
        out = q.props(cards, 'Show', 'S01', auto=True, tapped='4k')
        self.assertEqual((out['head'], out['hint'], out['busy']), ('Picking for you', 'Opening the best fit, 4K\u2026', '1'))

    def test_the_sheet_opens_and_its_answer_is_the_quality(self):
        choose, closer, state = self.make()
        self.assertEqual(choose(ranked([row('a', '1080p', 4), row('b', '720p', 1)])), '720p')
        self.assertEqual((len(self.FakeSheet.shown), state['how']), (1, 'picked'))
        closer()
        self.assertTrue(self.FakeSheet.shown[0].closed)

    def test_a_season_download_ignores_the_quality_kept_from_streaming_an_episode(self):
        choose, _, state = self.make(remembered='1080p', keep=False)
        self.assertEqual(choose(ranked([row('a', '1080p', 4), row('b', '720p', 1)])), '720p')      # the sheet answered, not the memory
        self.assertEqual(state['how'], 'picked')

    def test_a_remembered_season_quality_plays_without_a_sheet(self):
        choose, _, state = self.make(remembered='1080p')
        self.assertEqual(choose(ranked([row('a', '1080p', 4), row('b', '720p', 1)])), '1080p')
        self.assertEqual((self.FakeSheet.shown, state['how']), ([], 'kept'))

    def test_a_remembered_quality_that_is_missing_plays_the_nearest_smaller_one_and_says_so(self):
        choose, _, state = self.make(remembered='4k')
        self.assertEqual(choose(ranked([row('b', '720p', 2), row('a', '1080p', 4)])), '1080p')
        self.assertEqual((state['instead'], self.FakeSheet.shown), ('4k', []))

    def test_a_remembered_quality_of_which_only_bigger_ones_exist_is_asked_about(self):
        choose, _, state = self.make(remembered='720p')
        asked = []
        self.FakeSheet.ask_again = lambda sheet, why='': asked.append(why)
        try:
            choose(ranked([row('a', '1080p', 4)]))
        finally:
            del self.FakeSheet.ask_again
        self.assertEqual((asked, state['how']), (["Couldn't start 720p. Choose another quality."], 'picked'))

    def test_the_card_says_why_it_asks_again(self):
        sheet = q.Sheet.__new__(q.Sheet)
        sheet.state, sheet.window = {'answer': '720p', 'tapped': '720p', 'auto': False, 'searching': False}, None
        import threading
        sheet.lock, sheet.cards, sheet.title, sheet.sub, sheet.art, sheet.meta, sheet.verb = threading.RLock(), q.model(ranked([row('a', '1080p', 4)])), 'T', '1995', {}, '', 'play'
        sheet.ask_again(q.not_started('720p'))
        self.assertEqual((sheet.state['answer'], sheet.props()['hint'], sheet.props()['sub']), (None, "Couldn't start 720p. Choose another quality.", '1995'))
        sheet.pick('1080p')
        self.assertIn('Opening', sheet.props()['hint'])

    def test_switching_the_season_memory_off_asks_every_episode(self):
        choose, _, state = self.make(no_keep=True, remembered='1080p')
        choose(ranked([row('a', '1080p', 4)]))
        self.assertEqual((len(self.FakeSheet.shown), state['how']), (1, 'picked'))


class EarlyCard(Chooser):
    """Build 1057 on the phone: Stream was answered about 8 s later. The card now opens first, greyed and saying Searching…, and the real boxes fill in."""

    def test_the_card_opens_before_anything_is_found_and_fills_in(self):
        choose, closer, state = self.make()
        state['begin']()
        sheet = state['sheet']
        self.assertTrue(sheet.opened)
        self.assertEqual(len(self.FakeSheet.shown), 1)
        self.assertEqual(choose(ranked([row('a', '1080p', 4), row('b', '720p', 1)])), '720p')
        self.assertEqual(len(self.FakeSheet.shown), 1)        # the same card, not a second one
        self.assertTrue(any(c['found'] for c in sheet.cards))
        closer()
        self.assertTrue(sheet.closed)

    def test_the_card_opens_early_for_a_kept_season_too(self):
        # owner, 2026-12-14: from Stream to the picture the quality sheet is the one screen, a kept quality included (its row turns when found)
        for kwargs in ({'remembered': '1080p'},):
            choose, _, state = self.make(**kwargs)
            state['begin']()
            self.assertEqual(len(self.FakeSheet.shown), 1)

    def test_the_greyed_boxes_say_searching(self):
        out = q.props(q.model([]), 'Show', 'S01 \u00b7 E02', searching=True)
        self.assertEqual((out['head'], out['q.2.size'], out['q.2.off']), (q.FINDING, 'Searching\u2026', '1'))
        self.assertEqual(q.props(q.model([]), 'Show', '')['q.2.size'], 'Not found')


class EndedCard(unittest.TestCase):
    def test_the_card_can_say_nothing_was_found(self):
        out = q.props(q.model([]), 'Show', 'S01 \u00b7 E01', ended='none')
        self.assertEqual(out['head'], 'No sources found')
        self.assertIn('Providers', out['hint'])
        self.assertEqual(q.props(q.model([]), 'Show', '', ended='failed')['head'], 'Could not start it')
        self.assertEqual(q.props(q.model([]), 'Show', '')['head'], q.HEAD)


class SavedPoster(unittest.TestCase):
    def test_the_poster_is_saved_once_and_then_found_without_the_network(self):
        import os
        import own_play
        calls = []
        with tempfile.TemporaryDirectory() as d:
            fetch = lambda url: calls.append(url) or b'x' * 5000
            first = own_play.local_poster('https://image.tmdb.org/t/p/w500/a.jpg', d, fetch)
            self.assertTrue(os.path.isfile(first) and first.startswith(d))
            self.assertEqual(own_play.local_poster('https://image.tmdb.org/t/p/w500/a.jpg', d, fetch), first)
            self.assertEqual(len(calls), 1)
            self.assertEqual(own_play.local_poster('https://image.tmdb.org/t/p/w500/b.jpg', d, download=False), 'https://image.tmdb.org/t/p/w500/b.jpg')

    def test_a_failed_download_keeps_the_address(self):
        import own_play

        def boom(url):
            raise OSError('timed out')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(own_play.local_poster('https://image.tmdb.org/t/p/w500/a.jpg', d, boom), 'https://image.tmdb.org/t/p/w500/a.jpg')
            self.assertEqual(own_play.local_poster('', d, boom), '')


class OneAtATime(unittest.TestCase):
    def test_a_second_tap_while_one_is_prepared_is_held_back(self):
        import sys
        import types
        import own_play
        props = {}
        window = types.SimpleNamespace(getProperty=lambda k: props.get(k, ''), setProperty=lambda k, v: props.__setitem__(k, v))
        fake = types.SimpleNamespace(Window=lambda _id: window)
        old = sys.modules.get('xbmcgui')
        sys.modules['xbmcgui'] = fake
        try:
            mine, release = own_play.hold(clock=lambda: 1000.0)
            self.assertTrue(mine)
            self.assertFalse(own_play.hold(clock=lambda: 1005.0)[0])
            self.assertTrue(own_play.hold(clock=lambda: 1000.0 + own_play.GUARD_SECONDS + 1)[0])     # a stale mark expires
            release()
            self.assertTrue(own_play.hold(clock=lambda: 1006.0)[0])
        finally:
            if old is None:
                sys.modules.pop('xbmcgui', None)
            else:
                sys.modules['xbmcgui'] = old


class Window(unittest.TestCase):
    def test_the_window_is_a_compact_card_with_four_boxes_cancel_and_the_footer(self):
        import pages
        import portrait
        import xml.dom.minidom
        xml_text = pages.stream_quality_sheet(portrait)
        xml.dom.minidom.parseString(xml_text.encode())
        for control in (9801, 9802, 9803, 9804, 9811, 9812):
            self.assertIn('id="%d"' % control, xml_text)
        self.assertNotIn('OTHER QUALITIES', xml_text)       # the full-screen page (DEC-099) is gone
        self.assertIn('Property(poster)', xml_text)       # the page behind the card shows the title's own poster
        for key in ('head', 'hint', 'note', 'q.1.label', 'q.4.size'):
            self.assertIn('Property(%s)' % key, xml_text)
        self.assertNotRegex(xml_text, r'(?i)apibay|torrentio|release')


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class RingAndEnter(unittest.TestCase):
    """The ring stands on 1080p while the card searches, and an Enter there never takes a bigger quality (Advisor, 2026-12-31)."""
    def sheet(self, cards=()):
        class Dialog(object):
            def __init__(self, *_args):
                self.focus, self.shown = q.ROW0, {}

            def setProperty(self, key, value):
                self.shown[key] = value

            def setFocusId(self, control):
                self.focus = control
                self.onFocus(control)

            def getFocusId(self):
                return self.focus

            def doModal(self):
                pass

            def close(self):
                pass
        home = types.SimpleNamespace(setProperty=lambda *a: None, getProperty=lambda k: '', clearProperty=lambda k: None)
        kodi = types.SimpleNamespace(getCondVisibility=lambda c: False, sleep=lambda ms: None, executebuiltin=lambda *a: None)
        sheet = q.Sheet(list(cards), 'A film', '2025', xbmcgui=types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda i: home), xbmc=kodi, home='.')
        sheet.look_at_vpn = lambda: None
        sheet.open()
        sheet.window.onInit()
        return sheet

    def cards(self, *found, pending=()):
        out = q.model(ranked([row(h, k, gb) for h, (k, gb) in zip('abcd', found)]))
        for card in out:
            if card['key'] in pending and not card['found']:
                card['pending'] = True
        return out

    BIG, HD, SMALL = ('4k', 21), ('1080p', 4.4), ('720p', 1.9)

    def test_the_ring_waits_on_1080p_and_stays_there_when_the_boxes_come(self):
        sheet = self.sheet()
        self.assertEqual(sheet.window.focus, 9802)
        sheet.fill(self.cards(self.BIG, pending=('1080p', '720p', 'sd')))
        self.assertEqual(sheet.window.focus, 9802)      # 4K came first, and has the mark
        sheet.refresh(self.cards(self.BIG, self.HD, self.SMALL))
        self.assertEqual((sheet.window.focus, sheet.state['answer']), (9802, None))

    def test_a_ring_the_person_moved_stays_too(self):
        sheet = self.sheet()
        sheet.window.setFocusId(q.CANCEL)
        sheet.fill(self.cards(self.BIG, self.HD))
        self.assertEqual(sheet.window.focus, q.CANCEL)

    def test_a_card_that_opens_with_its_boxes_starts_on_the_best_fit(self):
        self.assertEqual(self.sheet(self.cards(self.BIG, self.HD)).window.focus, 9801)

    def test_enter_while_searching_takes_1080p_and_not_the_best_fit(self):
        sheet = self.sheet()
        sheet.window.onClick(9802)
        self.assertEqual(sheet.window.shown['hint'], '1080p starts when it is found')
        sheet.fill(self.cards(self.BIG, self.HD))
        self.assertEqual((sheet.state['answer'], sheet.window.shown['hint']), ('1080p', 'Opening 1080p\u2026'))

    def test_enter_waits_for_1080p_while_only_4k_is_there(self):
        sheet = self.sheet()
        sheet.window.onClick(9802)
        sheet.fill(self.cards(self.BIG, self.SMALL, pending=('1080p', 'sd')))
        self.assertIsNone(sheet.state['answer'])
        self.assertEqual(sheet.window.shown['hint'], '1080p starts when it is found')
        sheet.refresh(self.cards(self.BIG, self.HD, self.SMALL))
        self.assertEqual(sheet.state['answer'], '1080p')

    def test_no_1080p_gives_the_next_smaller_one_and_the_card_says_which(self):
        sheet = self.sheet()
        sheet.window.onClick(9802)
        sheet.fill(self.cards(self.BIG, self.SMALL, pending=('1080p', 'sd')))
        sheet.refresh(self.cards(self.BIG, self.SMALL))
        self.assertEqual((sheet.state['answer'], sheet.window.shown['hint']), ('720p', 'Opening 720p\u2026'))

    def test_only_a_bigger_one_is_asked(self):
        sheet = self.sheet()
        sheet.window.onClick(9802)
        sheet.fill(self.cards(self.BIG))
        self.assertIsNone(sheet.state['answer'])
        self.assertNotIn('early', sheet.state)
        self.assertEqual(sheet.window.focus, 9801)      # the one box there is
        sheet.window.onClick(9801)      # pressed for the box before, in the moment the ring moved
        self.assertIsNone(sheet.state['answer'])
        sheet.state['moved'] -= 1
        sheet.window.onClick(9801)
        self.assertEqual(sheet.state['answer'], '4k')

    def test_enter_before_the_ring_has_moved_to_1080p_is_not_4k(self):
        sheet = self.sheet()
        sheet.window.onClick(9801)
        self.assertEqual(sheet.state['early'], '1080p')
        sheet.window.setFocusId(9801)      # the person goes to 4K
        sheet.window.onClick(9801)
        self.assertEqual(sheet.state['early'], '4k')

    def test_a_box_still_looked_for_keeps_the_enter_after_the_first_boxes(self):
        sheet = self.sheet()
        sheet.fill(self.cards(self.BIG, pending=('1080p', '720p', 'sd')))
        sheet.window.onClick(9802)
        self.assertEqual(sheet.state['early'], '1080p')
        sheet.refresh(self.cards(self.BIG, self.HD))
        self.assertEqual(sheet.state['answer'], '1080p')

    def test_cancel_drops_a_kept_enter(self):
        sheet = self.sheet()
        sheet.window.onClick(9802)
        sheet.window.onClick(q.CANCEL)
        sheet.fill(self.cards(self.HD))
        self.assertIsNone(sheet.state['answer'])

    def test_after_a_question_the_boxes_place_the_ring_anew(self):
        sheet = self.sheet()
        sheet.state['tapped'] = '1080p'
        sheet.ask_again('why')
        sheet.fill(self.cards(self.BIG))
        self.assertEqual(sheet.window.focus, 9801)


class TooHeavy(unittest.TestCase):
    """Nothing fits the connection: the lightest box has the mark (Advisor, 2026-12-31). The boxes and their order stay."""
    def cards(self, rows, mbit, **more):
        fit = p.make_fit({'media_type': 'movie'}, limit=mbit, runtime=7200)
        return q.model(ranked(rows, fit), fit, **more)

    def tags(self, cards):
        return [c['tag'] for c in cards]

    ROWS = [('a', '4k', 74), ('b', '1080p', 30), ('c', '720p', 12)]

    def test_all_too_heavy_marks_the_lightest(self):
        cards = self.cards([row(*r) for r in self.ROWS], 5)
        self.assertEqual(self.tags(cards), ['', '', 'BEST FIT', ''])
        self.assertEqual([c['size'] for c in cards], ['74.0 GB', '30.0 GB', '12.0 GB', ''])
        self.assertEqual([c['top'] for c in cards], [False, False, True, False])

    def test_one_that_fits_keeps_the_mark(self):
        self.assertEqual(self.tags(self.cards([row(*r) for r in self.ROWS], 20)), ['', '', 'BEST FIT', ''])
        self.assertEqual(self.tags(self.cards([row(*r) for r in self.ROWS], 40)), ['', 'BEST FIT', '', ''])

    def test_a_lighter_one_that_must_be_fetched_first_does_not_take_it(self):
        rows = [row('a', '4k', 74), row('b', '1080p', 30), row('c', '720p', 12, p.UNCACHED)]
        self.assertEqual(self.tags(self.cards(rows, 5)), ['', 'BEST FIT', '', ''])

    def test_nor_one_that_did_not_play_on_the_tv(self):
        self.assertEqual(self.tags(self.cards([row(*r) for r in self.ROWS], 5, failed=('720p',)))[1], 'BEST FIT')

    def test_best_match_plays_what_the_card_marks(self):
        import own_play
        fit = p.make_fit({'media_type': 'movie'}, limit=5, runtime=7200)
        picked = []
        sheet = lambda *a, **k: types.SimpleNamespace(open=lambda: None, fill=lambda *b: None, pick=picked.append)
        for rows, answer in ((self.ROWS, '720p'), (self.ROWS[:1], None)):
            choose = own_play.make_chooser({'title': 'T', 'type': 'movie'}, fit, None, sheet_factory=sheet, visible=lambda c: q.AUTO in c)[0]
            self.assertEqual(choose(ranked([row(*r) for r in rows], fit)), answer)
        self.assertEqual(picked, ['720p', '4k'])


class PageArt(unittest.TestCase):
    """Build 1051 (owner screenshot): the sheet showed a grey square, because it read a property only the Season sheet sets. The page now uses the title's own fanart and logo."""
    def test_the_art_and_the_line_come_from_the_titles_own_details(self):
        import own_play
        info = {'poster': 'p.jpg', 'fanart': 'f.jpg', 'clearlogo': 'l.png', 'rating': 8.1, 'year': '2018', 'genres': ['Crime', 'Drama']}
        art, meta = own_play.page_art({}, info)
        self.assertEqual(art, {'poster': 'p.jpg', 'fanart': 'f.jpg', 'clearlogo': 'l.png'})
        self.assertEqual(meta, '\u2605 8.1 \u00b7 2018 \u00b7 Crime / Drama')
        self.assertEqual(own_play.page_art({}, {}), ({'poster': '', 'fanart': '', 'clearlogo': ''}, ''))


class DownloadWords(unittest.TestCase):
    """DEC-103: the Download card is the same card with its own words: the heading, the line after a tap, and the word inside the tapped box."""
    def cards(self):
        return q.model(ranked([row('a', '1080p', 4.4), row('b', '720p', 1.9)]))

    def test_streaming_words_are_unchanged(self):
        out = q.props(self.cards(), 'T', 's', tapped='1080p')
        self.assertEqual((out['head'], out['hint'], out['busy_word']), ('Tap a quality to play', 'Opening 1080p\u2026', 'Opening\u2026'))

    def test_download_words(self):
        out = q.props(self.cards(), 'T', 's', verb='download')
        self.assertEqual((out['head'], out['hint']), ('Tap a quality to download', 'Best fit is highlighted'))
        out = q.props(self.cards(), 'T', 's', tapped='1080p', verb='download')
        self.assertEqual((out['hint'], out['busy_word'], out['note']), ('Adding 1080p to Drive\u2026', 'Adding\u2026', ''))

    def test_the_searching_card_keeps_its_words_and_an_unknown_verb_falls_back(self):
        self.assertEqual(q.props([], 'T', 's', searching=True, verb='download')['head'], q.FINDING)
        self.assertEqual(q.props(self.cards(), 'T', 's', verb='x')['head'], q.HEAD)

    def test_the_sheet_and_the_chooser_carry_the_verb(self):
        import own_play
        made = []

        class Sheet(object):
            def __init__(self, cards, title, sub, art=None, meta='', verb='play', kind=''):
                made.append(verb)

            def open(self):
                pass
        own_play.make_chooser({'title': 'T'}, None, None, sheet_factory=Sheet, visible=lambda c: False, verb='download')[2]['begin']()
        self.assertEqual(made, ['download'])
        made[:] = []
        own_play.make_chooser({'title': 'T'}, None, None, sheet_factory=Sheet, visible=lambda c: False)[2]['begin']()
        self.assertEqual(made, ['play'])


class DownloadPlaceLine(unittest.TestCase):
    """Version 1.1: the Download card says where it saves, with a Change link (the Where downloads go board)."""

    def test_the_foot_names_the_place_and_offers_change(self):
        out = q.props([], 'x', '', verb='download', save='Saves to Premiumize cloud')
        self.assertEqual((out['note'], out['save']), ('Saves to Premiumize cloud \u00b7 Change', '1'))

    def test_a_play_card_and_a_busy_card_keep_their_own_foot(self):
        self.assertEqual(q.props([], 'x', '', verb='play', save='Saves to This PC')['note'], q.NOTE)
        busy = q.props([], 'x', '', tapped='720p', verb='download', save='Saves to This PC')
        self.assertEqual((busy['note'], busy['save']), ('', ''))
        self.assertEqual(q.props([], 'x', '', auto=True, verb='download', save='Saves to This PC')['save'], '')

    def test_no_place_line_leaves_the_old_foot(self):
        out = q.props([], 'x', '', verb='download')
        self.assertEqual((out['note'], out['save']), (q.NOTE, ''))

    def test_the_card_has_a_change_button_the_cards_wire_to(self):
        import pages, portrait
        text = pages.stream_quality_sheet(portrait)
        self.assertIn('id="9814"', text)
        self.assertIn('<ondown>9814</ondown>', text)


class CancelPumpsKodi(unittest.TestCase):
    def test_cancel_check_calls_xbmc_sleep(self):
        """Kodi delivers a tap on the sheet only while the script thread is inside xbmc.sleep; the prepare wait polls cancel() with time.sleep (log 2361bd8d: Cancel did nothing)."""
        import os
        src = open(os.path.join(shared_files.LIB, 'own_play.py')).read()
        self.assertIn('xbmc.sleep(1)', src)


class HeldPage(unittest.TestCase):
    """Owner, build 1098: Stream -> quality page must not flash the show page, and a tapped quality stays on its page saying Opening until the picture is up."""
    values = {'title': 'Show', 'type': 'episode'}

    class Sheet:
        shown = []

        def __init__(self, cards, title, sub, art, meta=None, **kw):
            self.closed = False
            self.picked = None
            self.shown.append(self)

        def open(self): pass
        def fill(self, *a): pass
        def pick(self, key): self.picked = key
        def close(self): self.closed = True

    def chooser(self, held, auto):
        import sys
        import types
        import unittest.mock as mock
        import own_play
        window = types.SimpleNamespace(getProperty=lambda k: '1' if held and k == 'KodiIOS.WatchHold' else '')
        fake = types.SimpleNamespace(Window=lambda i: window)
        self.Sheet.shown = []
        with mock.patch.dict(sys.modules, {'xbmcgui': fake}), mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
            result = own_play.make_chooser(self.values, None, {}, sheet_factory=self.Sheet, visible=lambda c: auto and q.AUTO in c)
            result[2]['begin']()
            answer = result[0](ranked([row('a', '1080p', 4)])) if auto else None
        return result, answer

    def test_auto_on_the_held_page_opens_the_sheet_and_picks_the_best_row(self):
        # owner, 2026-12-14: Best match too keeps the quality sheet on screen (the chosen row turns), never the get-it page
        (choose, closer, state), answer = self.chooser(held=True, auto=True)
        self.assertEqual((len(self.Sheet.shown), answer), (1, None))
        self.assertEqual(self.Sheet.shown[0].picked, '1080p')

    def test_auto_without_the_held_page_still_shows_the_card(self):
        self.chooser(held=False, auto=True)
        self.assertEqual(len(self.Sheet.shown), 1)

    def test_the_card_waits_for_the_picture_then_closes(self):
        import own_play
        ticks = iter(range(100))
        events = []
        sheet = self.Sheet([], '', '', {})
        import sys
        import types
        import unittest.mock as mock
        with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace()}):
            own_play.linger({'sheet': sheet}, sheet.close, None, seconds=50, sleep=lambda ms: events.append('wait'), visible=lambda c: 'fullscreenvideo' in c and len(events) == 2, clock=lambda: next(ticks))
        self.assertEqual(events, ['wait', 'wait'])
        self.assertTrue(sheet.closed)

    def slow(self, picture=None, gone=None, back=None, box=None, every=0.5):
        """A film that opens slowly: seconds until its picture, until Kodi gives it up, until Back, until Kodi's message. -> (when the card closed, stops)."""
        import sys
        import types
        import unittest.mock as mock
        import own_play
        now, stops, sheet = [0.0], [], self.Sheet([], '', '', {})
        at = lambda when: when is not None and now[0] >= when
        sheet.cancelled = lambda: at(back)

        def visible(text):
            if 'HasMedia' in text:
                return not at(gone)
            if 'okdialog' in text:
                return at(box)
            return at(picture) if 'HasVideo' in text or 'fullscreenvideo' in text else False
        fake = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(stop=lambda: stops.append(now[0])), getCondVisibility=lambda text: False)
        with mock.patch.dict(sys.modules, {'xbmc': fake}):
            own_play.linger({'sheet': sheet}, sheet.close, None, sleep=lambda ms: now.__setitem__(0, now[0] + every), visible=visible, clock=lambda: now[0])
        self.assertTrue(sheet.closed)
        return now[0], stops

    def test_the_card_stays_while_kodi_still_opens_a_slow_film(self):
        # laptop, 2026-12-31: 28 s to the picture. The card went after 20 s, and Back did not stop the film any more
        self.assertEqual(self.slow(picture=28), (28.0, []))
        self.assertEqual(self.slow(picture=28, back=26), (26.0, [26.0]))

    def film(self, events, step=0.15):
        """A film as Kodi opens it. events: (from second, its clock or '' , buffering, full screen). -> when the card closed."""
        import types
        import unittest.mock as mock
        import own_play
        now, sheet = [0.0], self.Sheet([], '', '', {})
        sheet.cancelled = lambda: False

        def state():
            return [e for e in events if e[0] <= now[0] + 1e-9][-1] if now[0] >= events[0][0] else None

        def clock_text():
            e = state()
            return '' if e is None else e[1] if isinstance(e[1], str) else '%d' % (e[1] + now[0] - e[0])

        def visible(text):
            e = state()
            return bool(e) and (e[3] if 'fullscreenvideo' in text else not e[2] if 'HasVideo' in text else 'HasMedia' in text)
        fake = types.SimpleNamespace(getCondVisibility=lambda text: False, getInfoLabel=lambda text: clock_text())
        with mock.patch.dict(sys.modules, {'xbmc': fake}):
            own_play.linger({'sheet': sheet}, sheet.close, None, sleep=lambda ms: now.__setitem__(0, now[0] + step), visible=visible, clock=lambda: now[0])
        self.assertTrue(sheet.closed)
        return round(now[0], 2)

    def test_the_card_stays_until_full_screen_not_until_the_file_is_known(self):
        # laptop, 2027-01-01 0:07: the video known at 2.3 s, buffering from 2.9 s, full screen at 3.7 s; the card went at 2.3 s and Home stood there
        self.assertAlmostEqual(self.film([(2.3, '00:00', False, False), (2.9, '01:16', True, False), (3.6, '01:17', False, False), (3.7, '01:17', False, True)]), 3.75)
        self.assertAlmostEqual(self.film([(2.0, '00:00', False, False), (7.5, '00:00', False, True)]), 7.5)      # 5.5 s with nothing said: still the card

    def test_a_film_that_plays_without_full_screen_gets_the_card_out_of_its_way(self):
        closed = self.film([(2.0, '00:00', False, False), (2.5, '01:16', True, False), (3.0, 76, False, False)])
        self.assertTrue(5.0 <= closed <= 7.5, closed)

    def test_a_film_that_is_stopped_or_dies_before_its_picture_takes_the_card_with_it(self):
        # the video is known at 2 s and buffers; at 4 s it is gone: a Stop, or Kodi gave it up. Without this the card stood over the page until 20 s
        import types
        import unittest.mock as mock
        import own_play
        for gone, box, closes in ((4, None, 4), (None, 5, 5), (None, None, 90)):
            now, sheet = [0.0], self.Sheet([], '', '', {})
            sheet.cancelled = lambda: False

            def visible(text):
                there = now[0] >= 2 and not (gone and now[0] >= gone)
                if 'okdialog' in text:
                    return bool(box) and now[0] >= box
                return False if 'fullscreenvideo' in text or '!Player.Caching' in text or 'Paused' in text else there
            with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(getCondVisibility=lambda text: False, getInfoLabel=lambda text: '00:00')}):
                own_play.linger({'sheet': sheet}, sheet.close, None, sleep=lambda ms: now.__setitem__(0, now[0] + .5), visible=visible, clock=lambda: now[0])
            self.assertTrue(sheet.closed)
            self.assertEqual(now[0], closes)

    def test_a_film_that_goes_to_a_tv_does_not_keep_the_card(self):
        # AirPlay, Roku, Chromecast: the film is paused here while the TV plays it (tv/start/cast.py), maybe before this device ever was full screen
        import types
        import unittest.mock as mock
        import own_play
        for full, closes in ((False, 3), (True, 2.5)):
            now, sheet = [0.0], self.Sheet([], '', '', {})
            sheet.cancelled = lambda: False

            def visible(text):
                if 'fullscreenvideo' in text:
                    return full and now[0] >= 2.5
                if '+' in text or 'okdialog' in text:
                    return False
                return now[0] >= (3 if 'Paused' in text else 2)
            with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(getCondVisibility=lambda text: False, getInfoLabel=lambda text: '00:00')}):
                own_play.linger({'sheet': sheet}, sheet.close, None, sleep=lambda ms: now.__setitem__(0, now[0] + .5), visible=visible, clock=lambda: now[0])
            self.assertTrue(sheet.closed)
            self.assertEqual(now[0], closes)

    def test_the_card_does_not_stay_for_a_film_kodi_gave_up_nor_without_end(self):
        self.assertEqual(self.slow(gone=0), (20.0, []))      # never begun: as before
        self.assertEqual(self.slow(gone=33), (33.0, []))
        self.assertEqual(self.slow(box=24), (24.0, []))      # Kodi says something: the card is not in front of it
        self.assertEqual(self.slow(), (90.0, []))

    def test_back_on_the_card_stops_the_start(self):
        import sys
        import types
        import unittest.mock as mock
        import own_play
        stopped = []
        fake = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(stop=lambda: stopped.append(1)), sleep=lambda ms: None, getCondVisibility=lambda c: False)
        sheet = self.Sheet([], '', '', {})
        sheet.cancelled = lambda: True
        with mock.patch.dict(sys.modules, {'xbmc': fake}):
            own_play.linger({'sheet': sheet}, sheet.close, None, seconds=5)
        self.assertEqual(stopped, [1])
        self.assertTrue(sheet.closed)

    def test_the_card_has_no_fade_in(self):
        import pages
        import unittest.mock as mock
        src = open(shared_files.LIB / 'pages.py').read()
        block = src[src.index('def stream_quality_sheet'):src.index('def season_ready_sheet')]
        self.assertNotIn('WindowOpen', block.split("anim=")[1].split('\n')[0])


class SeedersKnown(unittest.TestCase):
    def test_a_mixed_list_gets_the_counts_a_scan_already_learned_and_nothing_more(self):
        import swarm_scan
        swarm_scan._REMEMBERED.clear()
        swarm_scan._REMEMBERED['b' * 40] = (100.0, (33, 2))
        stored, peer = row('a', '1080p', 4), row('b', '720p', 1, p.UNCACHED)
        self.assertEqual(swarm_scan.known([stored, peer], clock=lambda: 110.0), 1)
        self.assertEqual((peer['live'], 'live' in stored, peer.get('dead')), ((33, 2), False, None))
        self.assertEqual(swarm_scan.known([dict(peer)], clock=lambda: 9999.0), 0)      # an old answer is not used
        swarm_scan._REMEMBERED.clear()


class Seeders(unittest.TestCase):
    """Owner mockup 2026-12-08 (docs/design/quality-seeders-mockups.html): the live seeder count under the size, for sources that are not stored."""
    def setUp(self):
        import p2p_switch
        from unittest import mock
        pc = mock.patch.object(p2p_switch, 'windows', lambda: True)      # the numbers are the PC's, for peers: a phone has none (below)
        pc.start()
        self.addCleanup(pc.stop)

    def cards(self, *rows):
        return {c['key']: c for c in q.model(ranked(list(rows)))}

    def test_green_amber_red_by_count(self):
        a, b, c = row('a', '4k', 9, p.UNCACHED), row('b', '1080p', 4, p.UNCACHED), row('c', '720p', 1, p.UNCACHED)
        a['live'], b['live'], c['live'] = (350, 20), (24, 5), (4, 1)
        got = self.cards(a, b, c)
        self.assertEqual([(got[k]['seeders'], got[k]['tone']) for k in ('4k', '1080p', '720p')], [('350 seeders', 'hi'), ('24 seeders', 'mid'), ('4 seeders', 'lo')])
        self.assertEqual(q.seeders_text(dict(a, live=(1250, 0))), ('1,250 seeders', 'hi'))
        self.assertEqual(q.seeders_text(dict(a, live=(1, 0))), ('1 seeder', 'lo'))

    def test_a_phone_shows_no_numbers(self):
        import p2p_switch
        from unittest import mock
        with mock.patch.object(p2p_switch, 'windows', lambda: False):
            self.assertEqual(q.seeders_text(dict(row('a', '4k', 9, p.UNCACHED), live=(350, 20))), ('', ''))

    def test_a_zero_is_never_shown_and_dht_people_are_called_peers(self):
        # owner iPhone 16 log fb1bd16c: a red "0 seeders" on sources that played
        a = row('a', '1080p', 3, p.UNCACHED)
        self.assertEqual(q.seeders_text(dict(a, live=(0, 0))), ('', ''))
        self.assertEqual(q.seeders_text(dict(a, live=(0, 4))), ('', ''))
        self.assertEqual(q.seeders_text(dict(a, live=(0, 0), dht=12)), ('12 peers', 'mid'))
        self.assertEqual(q.seeders_text(dict(a, dht=1)), ('1 peer', 'lo'))
        self.assertEqual(q.seeders_text(dict(row('a', '1080p', 3), dht=12)), ('', ''))      # a stored source still shows nothing

    def test_a_stored_source_and_an_unanswered_one_show_nothing(self):
        stored, unknown = row('a', '1080p', 4), row('b', '720p', 1, p.UNCACHED)
        stored['live'] = (500, 0)
        unknown['seeders'] = 90      # the sites' own number is never shown
        got = self.cards(stored, unknown)
        self.assertEqual((got['1080p']['seeders'], got['720p']['seeders'], got['720p']['tone']), ('', '', ''))

    def test_the_window_gets_the_lines_and_the_skin_draws_them(self):
        a = row('a', '1080p', 4, p.UNCACHED)
        a['live'] = (24, 3)
        out = q.props(q.model(ranked([a])), 'T', 'S')
        self.assertEqual((out['q.2.seeders'], out['q.2.tone'], out['q.1.seeders']), ('24 seeders', 'mid', ''))
        import pages
        import portrait
        xml = pages.stream_quality_sheet(portrait)
        for needle in ('q.1.seeders', 'q.4.tone', 'FFFF9F0A', 'FFFF453A'):
            self.assertIn(needle, xml)
        import xml.etree.ElementTree as ET
        ET.fromstring(xml.split('\n', 2)[2])      # still well-formed


class SeedersLater(unittest.TestCase):
    """Owner log 0aebe8f1: a stored row meant no scan, so the other boxes had no seeders. They are asked in the background and the card is redrawn."""
    def setUp(self):
        import p2p_switch
        from unittest import mock
        pc = mock.patch.object(p2p_switch, 'windows', lambda: True)      # the numbers are the PC's, for peers: a phone has none (below)
        pc.start()
        self.addCleanup(pc.stop)

    class Sheet:
        def __init__(self, cards, *a, **k):
            self.refreshed = []

        def open(self): pass
        def fill(self, *a): pass
        def wait(self): return "cancel"
        def ask(self): return "cancel"
        def refresh(self, cards): self.refreshed.append(cards)
        def close(self): pass

    class Scan:
        def __init__(self): self.asked = []
        def known(self, items):
            return sum(1 for i in items if i.get('live'))

        def scan(self, items):
            self.asked.append(len(items))
            for i in items:
                i['live'] = (30, 2)
            return {}

    def test_the_unstored_boxes_get_their_counts_after_the_card_opened(self):
        import time
        import unittest.mock as mock
        import own_play
        stored, other = row('a', '1080p', 4), row('b', '720p', 1, p.UNCACHED)
        sheets = []
        factory = lambda *a, **k: sheets.append(self.Sheet(*a, **k)) or sheets[-1]
        scan = self.Scan()
        with mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
            choose, closer, state = own_play.make_chooser({'title': 'T'}, None, {}, sheet_factory=factory, visible=lambda c: False, seeds=scan)
            choose(ranked([stored, other]))
            for _ in range(50):
                if sheets and sheets[0].refreshed:
                    break
                time.sleep(0.02)
        self.assertEqual(scan.asked, [1])      # only the unstored row was asked
        cards = {c['key']: c for c in sheets[0].refreshed[0]}
        self.assertEqual((cards['720p']['seeders'], cards['720p']['tone'], cards['1080p']['seeders']), ('30 seeders', 'mid', ''))

    def test_when_the_trackers_know_nothing_the_dht_names_people(self):
        import time
        import unittest.mock as mock
        import own_play
        only = row('b', '720p', 1, p.UNCACHED)
        sheets = []
        factory = lambda *a, **k: sheets.append(self.Sheet(*a, **k)) or sheets[-1]

        class Silent(self.Scan):
            def scan(self, items):
                self.asked.append(len(items))      # nobody answered: no counts at all
                return {}
        asked = []

        def dht(hashes):
            asked.append(list(hashes))
            return {h: 12 for h in hashes}
        with mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
            choose, closer, state = own_play.make_chooser({'title': 'T'}, None, {}, sheet_factory=factory, visible=lambda c: False, seeds=Silent(), dht=dht)
            choose(ranked([only]))
            for _ in range(50):
                if sheets and sheets[0].refreshed:
                    break
                time.sleep(0.02)
        self.assertEqual(asked, [['b' * 40]])
        cards = {c['key']: c for c in sheets[0].refreshed[0]}
        self.assertEqual((cards['720p']['seeders'], cards['720p']['tone']), ('12 peers', 'mid'))

    def test_everything_stored_asks_nobody(self):
        import unittest.mock as mock
        import own_play
        scan = self.Scan()
        with mock.patch.object(own_play, 'page_art', lambda v, cached_only=False: ({}, '')):
            choose, closer, state = own_play.make_chooser({'title': 'T'}, None, {}, sheet_factory=lambda *a, **k: self.Sheet(*a, **k), visible=lambda c: False, seeds=scan)
            choose(ranked([row('a', '1080p', 4)]))
        self.assertEqual(scan.asked, [])


if __name__ == '__main__':
    unittest.main()

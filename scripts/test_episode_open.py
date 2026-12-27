"""Windows: a tap on an episode shows the loading sign at once, and the sign always goes (episode_open.py). Made-up names only."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
sys.path.insert(0, str(WATCH))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import own_pipeline
import own_play
import episode_open as tap
import ios_watch_dialog as dialog

PARAMS = {'info': 'play', 'tmdb_type': 'tv', 'tmdb_id': '4242', 'season': '1', 'episode': '2'}


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, key):
        return self.values.get(key, '')

    def setProperty(self, key, value):
        self.values[key] = value

    def clearProperty(self, key):
        self.values.pop(key, None)


class Box:
    def __init__(self):
        self.events, self.cancel = [], False

    def create(self, heading, message=''):
        self.events.append('open')

    def iscanceled(self):
        return self.cancel

    def close(self):
        self.events.append('close')


class Details:
    """TMDb Helper's PlayerDetails, as far as the player step reads it."""
    def __init__(self, tmdb_type, tmdb_id, season, episode, translation=False):
        self.tmdb_type, self.tmdb_id, self.season, self.episode, self.translation = tmdb_type, tmdb_id, season, episode, translation

    @property
    def details(self):
        return 'fetched again'


class Base(unittest.TestCase):
    def setUp(self):
        self.home, self.box = Home(), Box()
        self.labels = {}
        self.resolved = []
        self.on_sleep = lambda: None
        self.xbmc = SimpleNamespace(sleep=lambda ms: (self.on_sleep(), time.sleep(0.001)), log=lambda *a: None, LOGINFO=1,
                                    Monitor=lambda: SimpleNamespace(abortRequested=lambda: False),
                                    getInfoLabel=lambda name: self.labels.get(name, ''))
        self.mods = mock.patch.dict(sys.modules, {
            'xbmc': self.xbmc, 'xbmcgui': SimpleNamespace(Window=lambda i: self.home, ListItem=lambda: 'item'),
            'xbmcplugin': SimpleNamespace(setResolvedUrl=lambda h, ok, item: self.resolved.append((h, ok)))})
        self.mods.start()
        self.addCleanup(self.mods.stop)

    def run_tap(self, play=None, fetch=None, **kw):
        kw.setdefault('card', lambda: (self.box, 'Preparing', 'Getting this ready'))
        return tap.run(7, dict(PARAMS), play=play or (lambda h, p: None), fetch=fetch or (lambda p: 'details'), cls=Details, **kw)

    def gone(self):
        self.assertEqual(self.box.events, ['open', 'close'])
        self.assertNotIn(tap.OPENING, self.home.values)
        self.assertIsNone(tap._sign)


class SignTests(Base):
    def test_the_sign_is_up_before_the_details_are_asked_for(self):
        seen = []
        self.assertTrue(self.run_tap(fetch=lambda p: seen.append(list(self.box.events)) or 'details'))
        self.assertEqual(seen, [['open']])
        self.gone()

    def test_the_player_step_gets_what_was_fetched_and_the_class_is_put_back(self):
        got = []
        before = Details.__dict__['details']
        self.run_tap(play=lambda h, p: got.append((h, p['episode'], Details('tv', '4242', '1', '2').details, Details('tv', '4242', '1', '3').details,
                                                   Details('tv', '4242', '1', '2', translation=True).details)))
        self.assertEqual(got, [(7, '2', 'details', 'fetched again', 'fetched again')])
        self.assertIs(Details.__dict__['details'], before)

    def test_back_closes_it_and_stops_the_open(self):
        release, played = threading.Event(), []
        self.on_sleep = lambda: setattr(self.box, 'cancel', True)
        self.run_tap(fetch=lambda p: release.wait(5), play=lambda h, p: played.append(1))
        release.set()
        self.assertEqual((played, self.resolved), ([], [(7, False)]))
        self.assertTrue(self.home.values.get('kr.cancelled'))
        self.gone()

    def test_gone_after_an_error_from_the_details(self):
        def fail(p):
            raise ValueError('no network')
        got = []
        self.run_tap(fetch=fail, play=lambda h, p: got.append(Details('tv', '4242', '1', '2').details))
        self.assertEqual(got, ['fetched again'])
        self.gone()

    def test_gone_after_an_exception_in_the_player_step(self):
        before = Details.__dict__['details']

        def fail(h, p):
            raise RuntimeError('player')
        with self.assertRaises(RuntimeError):
            self.run_tap(play=fail)
        self.assertIs(Details.__dict__['details'], before)
        self.gone()

    def test_gone_after_a_timeout(self):
        release, played = threading.Event(), []
        now = [1000.0]
        self.on_sleep = lambda: now.__setitem__(0, now[0] + 10)
        self.run_tap(fetch=lambda p: release.wait(5), play=lambda h, p: played.append(1), clock=lambda: now[0], limit=45)
        release.set()
        self.assertEqual((played, self.resolved), ([], [(7, False)]))
        self.assertNotIn('kr.cancelled', self.home.values)      # a real failure: Kodi's box stays
        self.gone()

    def test_a_hang_further_on_is_ended_by_the_sign_itself(self):
        sign = tap.Sign(self.home, lambda: (self.box, 'a', 'b'), stale=0.05)
        sign.open()
        time.sleep(0.4)
        self.assertEqual(self.box.events, ['open', 'close'])
        self.assertNotIn(tap.OPENING, self.home.values)

    def test_a_window_that_is_already_gone_is_no_trouble(self):
        def broken():
            raise RuntimeError('window closed')
        self.box.close = broken
        self.box.iscanceled = broken
        self.assertTrue(self.run_tap())
        self.assertNotIn(tap.OPENING, self.home.values)

    def test_no_card_at_all_still_opens_the_episode(self):
        played = []

        def broken():
            raise RuntimeError('no window')
        self.run_tap(card=broken, play=lambda h, p: played.append(1))
        self.assertEqual(played, [1])
        self.assertNotIn(tap.OPENING, self.home.values)

    def test_a_second_tap_does_nothing_while_it_is_open(self):
        inner = []
        other = Box()

        def play(h, p):
            self.home.setProperty(tap.OPENING, '%.3f' % time.time())
            sign = tap._sign
            tap.run(8, dict(PARAMS), play=lambda *a: inner.append(1), fetch=lambda p: None, card=lambda: (other, 'a', 'b'), cls=Details)
            tap._sign = sign
        self.run_tap(play=play)
        self.assertEqual((inner, other.events, self.resolved), ([], [], [(8, False)]))

    def test_an_old_mark_does_not_block(self):
        self.home.setProperty(tap.OPENING, '%.3f' % (time.time() - tap.STALE - 1))
        played = []
        self.run_tap(play=lambda h, p: played.append(1))
        self.assertEqual(played, [1])

    def test_only_windows_episodes(self):
        self.assertTrue(tap.wanted(1, PARAMS, name='nt'))
        self.assertFalse(tap.wanted(1, PARAMS, name='posix'))
        self.assertFalse(tap.wanted(1, {'tmdb_type': 'movie', 'tmdb_id': '1'}, name='nt'))
        self.assertTrue(tap.wanted(1, dict(PARAMS, season='0'), name='nt'))

def tmdb_details(season, episode, show='Harbour, Lights', imdb='tt0000042', year=2031):
    """What TMDb Helper's detail step returns for an episode (made-up names), in its ListItem's shape."""
    return {'infolabels': {'title': 'The Quiet Tide', 'tvshowtitle': show, 'year': 2033, 'season': season, 'episode': episode, 'plot': 'A boat is late.', 'duration': 2700},
            'infoproperties': {'tvshow.year': year}, 'unique_ids': {'tmdb': '4242', 'tvshow.tmdb': '4242', 'tvshow.imdb': imdb},
            'art': {'tvshow.poster': 'https://image.tmdb.org/t/p/w780/a.jpg', 'poster': 'https://image.tmdb.org/t/p/w780/b.jpg', 'thumb': 'https://image.tmdb.org/t/p/original/c.jpg'}}


def row_labels(details, base='Container(60).ListItem'):
    """The same episode as Kodi names it on the list row showcache.py / TMDb Helper made (small pictures, everything as text)."""
    info, ids, art = details['infolabels'], details['unique_ids'], details['art']
    out = {'DBType': 'episode', 'Title': info['title'], 'TVShowTitle': info['tvshowtitle'], 'Year': str(info['year']), 'Season': str(info['season']), 'Episode': str(info['episode']),
           'Plot': info['plot'], 'Duration(secs)': str(info['duration']), 'Property(tvshow.tmdb_id)': ids['tvshow.tmdb'], 'UniqueID(tvshow.imdb)': ids['tvshow.imdb'],
           'Property(tvshow.year)': str(details['infoproperties']['tvshow.year'] or ''),
           'Art(tvshow.poster)': art['tvshow.poster'].replace('/w780/', '/w342/'), 'Art(poster)': art['poster'].replace('/w780/', '/w342/'), 'Art(thumb)': art['thumb'].replace('/original/', '/w300/')}
    return {'%s.%s' % (base, k): v for k, v in out.items() if v}


def request_of(details, season, episode):
    """The request a tap ends in: TMDb Helper fills ios.own.json from the details (its dictionary: commas dropped, then quoted), own_play reads the URL and builds the request."""
    template = json.loads((ROOT / 'migration/bundled-bootstrap/resources/players/ios.own.json').read_text(encoding='utf-8'))['play_episode']
    info, ids = details['infolabels'], details['unique_ids']
    clean = lambda value: str(value).replace(',', '')
    url = template.format(tmdb='4242', imdb=clean(ids.get('tvshow.imdb')), showname_url=quote(clean(info.get('tvshowtitle'))),
                          showyear=clean(details['infoproperties'].get('tvshow.year')), season=season, episode=episode)
    values = own_play.params(['', '1', '?' + url.split('?', 1)[1]])
    return values, own_pipeline.request_from_params(values)


class RowTests(Base):
    def compare(self, season, **kw):
        old = tmdb_details(season, 3, **kw)
        params = dict(PARAMS, season=str(season), episode='3')
        row, why = tap.row_details(params, lambda name: row_labels(old).get(name, ''))
        self.assertEqual(why, '')
        (old_values, old_request), (new_values, new_request) = request_of(old, str(season), '3'), request_of(row, str(season), '3')
        self.assertEqual(sorted(new_values), ['action', 'episode', 'imdb', 'season', 'title', 'tmdb', 'type', 'year'])
        for field in set(old_values) | set(new_values):
            self.assertEqual(new_values.get(field), old_values.get(field), field)
        self.assertEqual(new_request is None, old_request is None)
        for field in set(old_request or {}) | set(new_request or {}):
            self.assertEqual(new_request.get(field), old_request.get(field), field)
        for field in ('title', 'tvshowtitle', 'year', 'plot', 'season', 'episode', 'duration'):      # the card, the copy check and Continue Watching's record
            self.assertEqual(row['infolabels'][field], old['infolabels'][field], field)
        for field, url in old['art'].items():
            self.assertEqual(row['art'][field], url, field)
        return new_values, new_request

    def test_a_normal_episode_builds_the_same_request(self):
        values, request = self.compare(2)
        self.assertEqual(values['title'], 'Harbour Lights')
        self.assertIsNotNone(request)

    def test_a_special_builds_the_same_request(self):
        self.assertEqual(self.compare(0)[0]['season'], '0')

    def test_a_row_with_missing_data_is_not_used(self):
        for gone in ('TVShowTitle', 'Title', 'Property(tvshow.year)', 'UniqueID(tvshow.imdb)'):
            labels = row_labels(tmdb_details(1, 2))
            del labels['Container(60).ListItem.' + gone]
            self.assertIsNone(tap.row_details(PARAMS, lambda name: labels.get(name, ''))[0], gone)
        labels = {k: v for k, v in row_labels(tmdb_details(1, 2)).items() if 'poster' not in k}
        self.assertEqual(tap.row_details(PARAMS, lambda name: labels.get(name, ''))[1], 'the row has no show poster')

    def test_another_episodes_or_shows_row_is_not_used(self):
        for params in (dict(PARAMS, episode='9'), dict(PARAMS, season='3'), dict(PARAMS, tmdb_id='1')):
            labels = row_labels(tmdb_details(1, 2))
            self.assertIsNone(tap.row_details(params, lambda name: labels.get(name, ''))[0])

    def test_a_season_opened_as_its_own_page_is_read_too(self):
        labels = row_labels(tmdb_details(1, 2), 'Container(52).ListItem')
        self.assertEqual(tap.row_details(PARAMS, lambda name: labels.get(name, ''))[1], '')

    def test_a_full_row_is_used_and_nothing_is_fetched(self):
        self.labels = row_labels(tmdb_details(1, 2))
        fetched, got = [], []
        self.run_tap(fetch=lambda p: fetched.append(1), build=lambda row: 'from the row',
                     play=lambda h, p: got.append(Details('tv', '4242', '1', '2').details))
        self.assertEqual((fetched, got), ([], ['from the row']))
        self.gone()

    def test_a_short_row_is_fetched_as_before(self):
        self.labels = row_labels(tmdb_details(1, 2, imdb=''))
        got = []
        self.run_tap(build=lambda row: 'from the row', play=lambda h, p: got.append(Details('tv', '4242', '1', '2').details))
        self.assertEqual(got, ['details'])

    def test_back_still_stops_a_row_open(self):
        self.labels = row_labels(tmdb_details(1, 2))
        played = []
        self.on_sleep = lambda: setattr(self.box, 'cancel', True)
        self.run_tap(build=lambda row: 'from the row', play=lambda h, p: played.append(1))
        self.assertEqual((played, self.resolved), ([], [(7, False)]))
        self.gone()


class ShowcacheTests(unittest.TestCase):
    def test_a_directly_built_episode_row_names_the_shows_year(self):
        sys.path.insert(0, str(ROOT / 'migration/windows'))
        import showcache
        answers = {'/season/1': {'name': 'Season 1', 'episodes': [{'episode_number': 1, 'name': 'One'}]}}
        show = {'name': 'Harbour', 'first_air_date': '2031-04-05', 'external_ids': {'imdb_id': 'tt0000042'}}
        get = lambda url: next((v for k, v in answers.items() if k in url), show)
        data = showcache.build_direct('info=episodes&tmdb_type=tv&tmdb_id=4242&season=1', 'key', get, 'sig', 'en-US')
        self.assertEqual(data['items'][0]['infoproperties'], {'dbtype': 'episode', 'tvshow.year': '2031'})


class ChooserTests(Base):
    """ios_watch_dialog: the sign goes when a card shows, and Back on it opens nothing."""
    def test_fast_copy_hands_an_episode_to_the_sign_after_the_saved_copy_and_link(self):
        with mock.patch.object(dialog, '_fast_local', return_value=False), mock.patch.object(dialog, 'fast_stream', return_value=False), \
                mock.patch.object(tap, 'wanted', return_value=True), mock.patch.object(tap, 'run', return_value=True) as run:
            self.assertTrue(dialog.fast_copy(7, dict(PARAMS)))
        run.assert_called_once()

    def test_choose_player_closes_the_sign_and_obeys_back(self):
        sign = tap.Sign(self.home, lambda: (self.box, 'a', 'b'))
        sign.open()
        with mock.patch.object(tap, '_sign', sign), mock.patch.object(dialog, '_choose_player', return_value='player') as inner:
            self.assertEqual(dialog.choose_player(object()), 'player')
            self.assertEqual(self.box.events, ['open', 'close'])
            sign.stopped = True
            self.assertIsNone(dialog.choose_player(object()))
        self.assertEqual(inner.call_count, 1)
        self.assertTrue(self.home.values.get('kr.cancelled'))

    def test_the_stream_download_card_takes_the_sign_down_once_it_is_up(self):
        sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
        import watch_get
        shown = []

        class Page:
            def __init__(self, *a):
                pass

            def setProperty(self, *a):
                pass

            def doModal(self):
                shown.append('modal')
                self.onInit()
        gui = SimpleNamespace(WindowXMLDialog=Page, Window=lambda i: self.home)
        self.assertEqual(watch_get.choose({'labels': ['Stream'], 'shown': lambda: shown.append('sign off')}, gui, path='x'), -1)
        self.assertEqual(shown, ['modal', 'sign off'])


if __name__ == '__main__':
    unittest.main()

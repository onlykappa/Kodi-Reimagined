import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'windows'))
import showcache  # noqa: E402

SHOW = {'name': 'Demo', 'poster_path': '/p.jpg', 'backdrop_path': '/b.jpg', 'overview': 'about', 'status': 'Ended', 'genres': [{'name': 'Drama'}], 'networks': [{'name': 'Net'}],
        'episode_run_time': [45], 'external_ids': {'imdb_id': 'tt1', 'tvdb_id': 9, 'wikidata_id': None}, 'images': {'logos': [{'file_path': '/l.png'}]},
        'seasons': [{'season_number': 0, 'name': 'Specials', 'episode_count': 2}, {'season_number': 2, 'name': 'Season 2', 'episode_count': 3, 'air_date': '2020-01-02', 'poster_path': '/s2.jpg'},
                    {'season_number': 1, 'name': 'Season 1', 'episode_count': 4, 'air_date': '2019-05-06'}]}
SEASON = {'name': 'Season 1', 'poster_path': '/s1.jpg', 'episodes': [
    {'episode_number': 1, 'name': 'Pilot', 'overview': 'x', 'runtime': 50, 'air_date': '2019-05-06', 'still_path': '/e1.jpg', 'vote_average': 7.5, 'vote_count': 4},
    {'episode_number': 2, 'name': 'Two', 'air_date': ''}]}


def get(url):
    return SEASON if '/season/' in url else SHOW


class Direct(unittest.TestCase):
    def test_seasons_in_order_with_specials_last(self):
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', get)
        self.assertEqual([i['label'] for i in data['items']], ['Season 1', 'Season 2', 'Specials'])
        first = data['items'][0]
        self.assertEqual(first['url'], 'plugin://plugin.video.themoviedb.helper/?info=episodes&tmdb_type=tv&tmdb_id=5&season=1')
        self.assertTrue(first['is_folder'])
        self.assertEqual(first['infolabels']['episode'], 4)
        self.assertEqual(first['art']['tvshow.clearlogo'], 'https://image.tmdb.org/t/p/original/l.png')
        self.assertEqual(first['unique_ids']['tvshow.imdb'], 'tt1')
        self.assertNotIn('tvshow.wikidata', first['unique_ids'])
        self.assertEqual(data['props']['param.tmdb_id'], '5')

    def test_episodes_labelled_and_playable(self):
        data = showcache.build_direct('info=episodes&tmdb_type=tv&tmdb_id=5&season=1', 'k', get)
        self.assertEqual([i['label'] for i in data['items']], ['1x01. Pilot', '1x02. Two'])
        ep = data['items'][0]
        self.assertEqual(ep['url'], 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=tv&tmdb_id=5&season=1&episode=1')
        self.assertFalse(ep['is_folder'])
        self.assertEqual(ep['infolabels']['duration'], 3000)
        self.assertEqual(ep['art']['thumb'], 'https://image.tmdb.org/t/p/original/e1.jpg')
        self.assertEqual(data['category'], 'Season 1')
        self.assertEqual(data['props']['param.season'], '1')

    def test_seasons_also_bring_season_one(self):
        asked = []

        def counting(url):
            asked.append(url)
            return get(url)
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', counting)
        (params, episodes), = data['extra']
        self.assertEqual(params, 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1')
        self.assertEqual([i['label'] for i in episodes['items']], ['1x01. Pilot', '1x02. Two'])
        self.assertEqual(len(asked), 2)     # the show once, season 1 once

    def test_parameter_order_does_not_matter_for_the_saved_file(self):
        self.assertEqual(showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=1'), showcache._key('?info=episodes&season=1&tmdb_id=5&tmdb_type=tv'))
        self.assertNotEqual(showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=1'), showcache._key('info=episodes&tmdb_type=tv&tmdb_id=5&season=2'))

    def test_pictures_are_drawn_at_their_own_size(self):
        art = showcache.small_art({'thumb': 'https://image.tmdb.org/t/p/original/e.jpg', 'poster': 'https://image.tmdb.org/t/p/w780/p.jpg', 'fanart': 'https://image.tmdb.org/t/p/original/f.jpg',
                                   'icon': 'http://other/x/w780/y.jpg'})
        self.assertEqual(art['thumb'], 'https://image.tmdb.org/t/p/w300/e.jpg')
        self.assertEqual(art['poster'], 'https://image.tmdb.org/t/p/w342/p.jpg')
        self.assertEqual(art['fanart'], 'https://image.tmdb.org/t/p/original/f.jpg')
        self.assertEqual(art['icon'], 'http://other/x/w780/y.jpg')

    def test_no_key_or_bad_id_gives_none(self):
        self.assertIsNone(showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', '', get))
        self.assertIsNone(showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=x', 'k', get))
        self.assertIsNone(showcache.build_direct('info=episodes&tmdb_type=tv&tmdb_id=5', 'k', get))


class DeferredRefresh(unittest.TestCase):
    def test_cached_foreground_listing_queues_instead_of_reentering_the_provider(self):
        import json
        import tempfile
        import time
        from unittest.mock import Mock, patch
        params = 'info=seasons&tmdb_type=tv&tmdb_id=5'
        win = Mock()
        win.getProperty.return_value = ''
        xbmc = Mock()
        with tempfile.TemporaryDirectory() as folder:
            saved = Path(folder) / 'listing.json'
            saved.write_text(json.dumps({'t': time.time() - 700, 'sig': 'test', 'items': [{}]}))
            with patch.object(showcache, '_path', return_value=str(saved)), patch.object(showcache, '_sig', return_value='test'), patch.object(showcache, '_window', return_value=win), patch.object(showcache, 'replay') as replay, patch.dict(sys.modules, {'xbmc': xbmc}):
                self.assertTrue(showcache.serve(['plugin', '1', '?' + params]))
            replay.assert_called_once()
            win.setProperty.assert_called_once_with(showcache.PENDING, params)
            xbmc.executebuiltin.assert_not_called()

    def test_refresh_waits_for_idle_home_and_consumes_the_pending_listing_once(self):
        from unittest.mock import Mock, patch
        xbmc, win = Mock(), Mock()
        params = 'info=episodes&tmdb_type=tv&tmdb_id=5&season=1'
        win.getProperty.return_value = params
        with patch.object(showcache, '_window', return_value=win):
            xbmc.getCondVisibility.return_value = False
            self.assertFalse(showcache.refresh_pending(xbmc))
            xbmc.executebuiltin.assert_not_called()
            xbmc.getCondVisibility.return_value = True
            self.assertTrue(showcache.refresh_pending(xbmc))
        win.clearProperty.assert_called_once_with(showcache.PENDING)
        win.setProperty.assert_called_once_with(showcache.BYPASS, showcache._key(params))
        xbmc.executebuiltin.assert_called_once()


class ShowIds(unittest.TestCase):
    def test_a_direct_listing_gets_the_shows_tmdb_id_when_served(self):
        data = showcache.build_direct('info=seasons&tmdb_type=tv&tmdb_id=5', 'k', get)
        props = showcache.show_ids(data, data['items'][0]['infoproperties'])
        self.assertEqual(props['tvshow.tmdb_id'], '5')
        self.assertEqual(props['dbtype'], 'season')

    def test_a_helper_built_value_is_kept(self):
        data = {'props': {'param.tmdb_id': '5', 'param.tmdb_type': 'tv'}}
        self.assertEqual(showcache.show_ids(data, {'tvshow.tmdb_id': 9})['tvshow.tmdb_id'], 9)
        self.assertEqual(showcache.show_ids({'props': {}}, {'dbtype': 'season'}), {'dbtype': 'season'})


class ConnectionWarm(unittest.TestCase):
    def test_the_warm_up_ends_as_an_empty_listing_not_an_error(self):
        # succeeded=False made Kodi log "Error getting ...ios_tls_warm...tmdb_id=0" at every start
        from unittest import mock
        plugin, kodi = mock.Mock(), mock.Mock()
        with mock.patch.dict(sys.modules, {'xbmcplugin': plugin, 'xbmc': kodi}), mock.patch.object(showcache, '_get', return_value={}), \
                mock.patch.object(showcache, '_api_key', return_value='k'), mock.patch('socket.getaddrinfo'):
            showcache.warm_connection(7)
        plugin.endOfDirectory.assert_called_once()
        self.assertTrue(plugin.endOfDirectory.call_args.kwargs.get('succeeded'))


if __name__ == '__main__':
    unittest.main()

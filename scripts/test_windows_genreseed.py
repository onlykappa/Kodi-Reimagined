import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(shared_files.LIB))
import startup_loader as sl  # noqa: E402
import portrait  # noqa: E402


class GenreSeed(unittest.TestCase):
    def test_shipped_lists_give_distinct_pictures_for_the_genres_they_cover(self):
        seeds = json.loads((ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/seeds/listings.json').read_text(encoding='utf-8'))
        found = sl.seed_genre_photos(portrait, seeds)
        self.assertGreaterEqual(len(found), 6)
        self.assertEqual(len(set(found.values())), len(found))          # never the same picture on two tiles
        self.assertTrue(all(url.startswith(('image://', 'http')) for url in found.values()))

    def test_every_tile_has_a_picture_at_once_from_the_shipped_titles(self):
        """PC #139: Mystery, Documentary, Reality, Kids, War & Politics, Western, Romance and Thriller stayed plain gradients."""
        seeds = json.loads((ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/seeds/listings.json').read_text(encoding='utf-8'))
        found = sl.seed_genre_photos(portrait, seeds)
        wanted = {str(gid) for _, gid, _, _ in portrait.CATEGORIES} | {str(gid) for gid, _ in sl.EXTRA_TILES}
        self.assertEqual(set(found), wanted)
        self.assertEqual(len(set(found.values())), len(found))          # never the same picture on two tiles

    def test_a_genre_takes_its_own_titles_first_then_the_nearest(self):
        item = lambda url, *genres: {'info': {'genre': list(genres)}, 'art': {'fanart': url}}
        seeds = {'lists': {'a': [item('http://x/kids.jpg', 'Kids'), item('http://x/anim.jpg', 'Animation'), item('http://x/romcom.jpg', 'Comedy')]}}
        found = sl.seed_genre_photos(portrait, seeds)
        self.assertEqual(found['10762'], 'http://x/kids.jpg')          # Kids: its own title
        self.assertEqual(found['10749'], 'http://x/romcom.jpg')        # Romance: none of its own, Drama none, then Comedy

    def test_no_seeds_no_pictures(self):
        self.assertEqual(sl.seed_genre_photos(portrait, None), {})
        self.assertEqual(sl.seed_genre_photos(portrait, {'lists': {}}), {})

    def test_a_slow_lookup_is_saved_before_kodi_closes(self):
        """Kodi's waitForAbort(0) waits until Kodi closes: the twelve lookups ended there, nothing was saved, and every start asked again (laptop logs, 2026-12-31)."""
        import time

        def wait(seconds):
            self.assertGreater(seconds, 0, 'Kodi would wait for ever')
            return False

        def rpc(method, params):
            time.sleep(0.5)      # longer than one look at whether Kodi closes
            return {'files': [{'art': {'fanart': 'http://x/%s' % params['directory']}}]}
        saved = []
        sl.fast_genre_photos(portrait, rpc, lambda k, v: None, lambda: '', saved.append, lambda: 1000.0, workers=len(portrait.CATEGORIES), wait=wait)
        self.assertEqual(len(saved), 1)
        self.assertTrue(all(json.loads(saved[0])['photos'].values()))

    def test_a_tile_without_an_answer_keeps_its_picture_and_no_answers_at_all_are_not_saved(self):
        seeds = {'lists': {portrait.genre_photo_path(35): [{'art': {'fanart': 'http://seed/35.jpg'}}]}}
        saved, answer = [], [{'art': {'fanart': 'http://x/18.jpg'}}]
        only_drama = lambda method, params: {'files': answer if params['directory'] == portrait.genre_photo_path(18) else []}
        sl.fast_genre_photos(portrait, only_drama, lambda k, v: None, lambda: '', saved.append, lambda: 1000.0, seeds=seeds)
        photos = json.loads(saved.pop())['photos']
        self.assertEqual((photos['18'], photos['35']), ('http://x/18.jpg', 'http://seed/35.jpg'))
        sl.fast_genre_photos(portrait, lambda method, params: {'files': []}, lambda k, v: None, lambda: '', saved.append, lambda: 1000.0, seeds=seeds)
        self.assertEqual(saved, [])      # without internet the next start asks again, not next week

    def test_one_fetch_lasts_a_week_of_starts(self):
        """The whole way of a start (watch_search), with a Kodi whose waitForAbort(0) never comes back and lookups that take a moment."""
        import re
        import tempfile
        import threading
        import time
        from unittest import mock
        asked, closing = [], threading.Event()

        def answer(text):
            asked.append(json.loads(text)['params']['directory'])
            time.sleep(0.3)
            return json.dumps({'result': {'files': [{'art': {'fanart': 'http://x/%d.jpg' % len(asked)}}]}})
        xbmc = mock.Mock(LOGINFO=1)
        xbmc.executeJSONRPC.side_effect = answer
        xbmc.getCondVisibility.return_value = False
        monitor = mock.Mock()
        monitor.waitForAbort.side_effect = lambda seconds=0: closing.wait(seconds if seconds > 0 else None)

        def start(profile, day, lines):
            closing.clear()
            with mock.patch.object(sl, 'PHOTO_DELAY', 0.01), mock.patch.object(sl, 'localize_photos', lambda *a, **k: lambda key, url: None), \
                    mock.patch.object(time, 'time', lambda: 1e9 + day * 86400), mock.patch.object(sl.stream_wait, 'waiting', lambda xbmc: False):
                run = threading.Thread(target=sl.watch_search, args=(xbmc, mock.Mock(), monitor, profile, profile, lines.append), daemon=True)
                run.start()
                end = time.monotonic() + 20
                while time.monotonic() < end and not any('tiles have an address' in line for line in lines):
                    time.sleep(0.05)
                for worker in [t for t in threading.enumerate() if t.name == 'kodi-windows-genre-photos']:
                    worker.join(20)      # the extra tiles come after that line
                closing.set()
                run.join(5)
            self.assertTrue(any(re.search('tiles have an address', line) for line in lines), lines)
        with tempfile.TemporaryDirectory() as profile:
            start(profile, 0, [])
            first = len(asked)
            self.assertGreaterEqual(first, len(portrait.CATEGORIES))
            for day in (0.01, 3, 6.9):
                start(profile, day, [])
                self.assertEqual(len(asked), first, 'asked again on day %s' % day)
            start(profile, 7.1, [])
            self.assertGreater(len(asked), first)

    def test_the_live_lookup_still_runs_and_does_not_replace_a_saved_picture(self):
        shown = {}
        saved = json.dumps({'time': 0, 'photos': {'35': 'http://saved/35.jpg'}})
        seeds = {'lists': {portrait.genre_photo_path(35): [{'art': {'fanart': 'http://seed/35.jpg'}}], portrait.genre_photo_path(18): [{'art': {'fanart': 'http://seed/18.jpg'}}]}}
        sl.fast_genre_photos(portrait, lambda m, p: {'files': []}, lambda k, v: shown.__setitem__(k, v), lambda: saved, lambda t: None, lambda: 1e12, seeds=seeds)
        self.assertEqual(shown[portrait.GENRE_PHOTO + '35'], 'http://saved/35.jpg')
        self.assertEqual(shown[portrait.GENRE_PHOTO + '18'], 'http://seed/18.jpg')


if __name__ == '__main__':
    unittest.main()

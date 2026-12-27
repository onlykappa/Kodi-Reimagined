import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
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

    def test_the_live_lookup_still_runs_and_does_not_replace_a_saved_picture(self):
        shown = {}
        saved = json.dumps({'time': 0, 'photos': {'35': 'http://saved/35.jpg'}})
        seeds = {'lists': {portrait.genre_photo_path(35): [{'art': {'fanart': 'http://seed/35.jpg'}}], portrait.genre_photo_path(18): [{'art': {'fanart': 'http://seed/18.jpg'}}]}}
        sl.fast_genre_photos(portrait, lambda m, p: {'files': []}, lambda k, v: shown.__setitem__(k, v), lambda: saved, lambda t: None, lambda: 1e12, seeds=seeds)
        self.assertEqual(shown[portrait.GENRE_PHOTO + '35'], 'http://saved/35.jpg')
        self.assertEqual(shown[portrait.GENRE_PHOTO + '18'], 'http://seed/18.jpg')


if __name__ == '__main__':
    unittest.main()

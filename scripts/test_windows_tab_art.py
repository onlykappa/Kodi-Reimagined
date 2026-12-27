import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'migration/windows'
sys.path.insert(0, str(root / 'service.kodi.windows.bootstrap'))
import tab_art  # noqa: E402

HOME = ('<control type="list" id="14000"><itemlayout width="1" height="1" /><focusedlayout width="1" height="1" /></control>'
        '<control type="list" id="15001"><itemlayout><control type="image"><texture>$INFO[ListItem.Art(landscape)]</texture></control>'
        '<control type="image"><texture>$INFO[ListItem.Art(fanart)]</texture></control><control type="image"><texture>$INFO[ListItem.Art(poster)]</texture></control>'
        '</itemlayout><focusedlayout /></control>'
        '<control type="list" id="15002"><itemlayout><control type="image"><texture>$INFO[ListItem.Art(poster)]</texture></control></itemlayout><focusedlayout /></control>'
        '<control type="list" id="25001"><itemlayout><control type="image"><texture>$INFO[ListItem.Art(poster)]</texture></control></itemlayout><focusedlayout /></control>')


INCLUDES = ('<variable name="Portrait_Cache_Hero_movies"><value condition="x"></value><value condition="y">plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=hero.1102</value></variable>'
            '<variable name="Portrait_Cache_Row_movies_1"><value>plugin://plugin.video.kodi.ios.watch/?action=continue</value></variable>'
            '<variable name="Portrait_Cache_Row_movies_2"><value condition="a">plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=rmovies2</value></variable>'
            '<variable name="Portrait_Cache_Row_tv_1"><value>plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=rtv1</value></variable>'
            '<variable name="Portrait_Cache_Row_home_1"><value>plugin://plugin.video.kodi.ios.watch/?action=cached&amp;key=rhome</value></variable>')
LISTINGS = {
    'hero.1102': [{'art': {'fanart': 'image://https%3a%2f%2fimg%2fh' + str(i) + '.jpg/'}} for i in range(8)],
    'rmovies2': [{'art': {'poster': 'https://img/m%d.jpg' % i}} for i in range(14)],
    'rtv1': [{'art': {'poster': 'https://img/t1.jpg'}}, {'art': {'poster': 'special://skin/none.png'}}, {}],
    'rhome': [{'art': {'poster': 'https://img/home.jpg'}}],
}


class Fake:
    def __init__(self, home=True, video=False, dialog=False):
        self.home, self.video, self.dialog = home, video, dialog

    def getCondVisibility(self, name):
        if name == 'Window.IsActive(home) + !Player.HasVideo + !System.HasActiveModalDialog':
            return self.home and not self.video and not self.dialog
        return False


class Monitor:
    def __init__(self, fake, steps=60, during=None):
        self.fake, self.steps, self.during, self.waited = fake, steps, during, 0

    def abortRequested(self):
        return self.steps <= 0

    def waitForAbort(self, seconds):
        self.waited += seconds
        self.steps -= 1
        if self.during:self.during(self)
        return self.steps <= 0


class Opened:
    def __init__(self):
        self.paths = []

    def __call__(self, path):
        self.paths.append(path)
        return self

    def close(self):
        pass


class TabArt(unittest.TestCase):
    def setUp(self):
        import tempfile
        import json
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.skin = self.root / 'skin'
        self.skin.mkdir()
        (self.skin / 'Home.xml').write_text(HOME, encoding='utf-8')
        (self.skin / 'Includes_Portrait.xml').write_text(INCLUDES, encoding='utf-8')
        self.profile = self.root / 'profile'
        self.listings = self.profile / tab_art.LISTINGS
        self.listings.mkdir(parents=True)
        for key, items in LISTINGS.items():
            (self.listings / (key + '.json')).write_text(json.dumps({'format': 1, 'key': key, 'items': items}), encoding='utf-8')

    def test_rows_are_read_from_the_skin_wide_or_poster(self):
        self.assertEqual(tab_art.row_kinds(HOME), {15001: 'wide', 15002: 'poster', 25001: 'poster'})

    def test_each_movies_and_tv_list_is_matched_to_its_saved_listing(self):
        self.assertEqual(tab_art.row_keys(INCLUDES), {14000: 'hero.1102', 15002: 'rmovies2', 25001: 'rtv1'})   # Continue (not saved) and Home rows are left out

    def test_the_picture_each_row_draws(self):
        self.assertEqual(tab_art.pick({'landscape': 'L', 'fanart': 'F', 'poster': 'P'}, 'wide'), 'L')
        self.assertEqual(tab_art.pick({'fanart': 'F', 'poster': 'P'}, 'wide'), 'F')
        self.assertEqual(tab_art.pick({'poster': 'P'}, 'wide'), 'P')
        self.assertEqual(tab_art.pick({'fanart': 'F', 'poster': 'P'}, 'poster'), 'P')
        self.assertEqual(tab_art.pick({'fanart': 'F', 'poster': 'P'}, 'hero'), 'F')

    def test_the_image_address_is_kodis_cached_form(self):
        self.assertEqual(tab_art.cache_path('https://image.tmdb.org/t/p/w500/a b.jpg'), 'image://https%3A%2F%2Fimage.tmdb.org%2Ft%2Fp%2Fw500%2Fa%20b.jpg/')
        self.assertEqual(tab_art.cache_path('image://https%3a%2f%2fimg%2fx.jpg/'), 'image://https%3a%2f%2fimg%2fx.jpg/')   # the listings already hold this form

    def test_wanted_follows_the_page_order_with_limits_and_only_web_addresses(self):
        urls = [u for _, u in tab_art.wanted(tab_art.row_kinds(HOME), tab_art.row_keys(INCLUDES), str(self.listings))]
        self.assertEqual(urls[:5], ['image://https%3a%2f%2fimg%2fh' + str(i) + '.jpg/' for i in range(5)])   # the hero: its first five
        self.assertEqual(urls[5:15], ['https://img/m%d.jpg' % i for i in range(10)])                         # a row: its first ten
        self.assertEqual(urls[15:], ['https://img/t1.jpg'])                                                  # no special:// and no empty art

    def test_a_missing_or_broken_listing_is_skipped(self):
        (self.listings / 'rmovies2.json').write_text('not json', encoding='utf-8')
        (self.listings / 'rtv1.json').unlink()
        urls = [u for _, u in tab_art.wanted(tab_art.row_kinds(HOME), tab_art.row_keys(INCLUDES), str(self.listings))]
        self.assertEqual(len(urls), 5)

    def run_with(self, fake, steps=60, during=None):
        opened, logs, monitor = Opened(), [], Monitor(fake, steps, during)
        vfs = type('V', (), {'File': opened})
        tick = [0.0]

        def now():
            tick[0] += 1.0
            return tick[0]
        tab_art.run(fake, vfs, monitor, str(self.skin), str(self.profile), logs.append, clock=now)
        return opened.paths, logs

    def test_warms_every_picture_once_after_home_is_quiet_and_says_so(self):
        paths, logs = self.run_with(Fake())
        self.assertEqual(len(paths), 16)
        self.assertEqual(len(set(paths)), 16)
        self.assertTrue(all(p.startswith('image://http') for p in paths))
        self.assertEqual(sorted(l.split(',')[0] for l in logs), ['Kodi Windows tab pictures: movies', 'Kodi Windows tab pictures: tv'])

    def test_nothing_while_a_video_plays_or_a_dialog_is_open_or_home_is_not_on_top(self):
        for fake in (Fake(video=True), Fake(dialog=True), Fake(home=False)):
            paths, logs = self.run_with(fake)
            self.assertEqual(paths, [])

    def test_it_stops_at_once_when_a_video_starts(self):
        fake = Fake()
        seen = []
        original = Opened.__call__

        def record(self_, path):
            seen.append(path)
            if len(seen) >= 3:fake.video = True
            return original(self_, path)
        Opened.__call__ = record
        self.addCleanup(setattr, Opened, '__call__', original)
        paths, _ = self.run_with(fake)
        self.assertEqual(len(paths), 3)

    def test_a_session_stops_at_the_cap(self):
        import json
        (self.listings / 'rmovies2.json').write_text(json.dumps({'items': [{'art': {'poster': 'https://img/x%d.jpg' % i}} for i in range(400)]}), encoding='utf-8')
        self.addCleanup(setattr, tab_art, 'PER_ROW', tab_art.PER_ROW)
        tab_art.PER_ROW = 400
        wanted = tab_art.wanted
        tab_art.wanted = lambda kinds, keys, folder: wanted(kinds, keys, folder, per_row=400)
        self.addCleanup(setattr, tab_art, 'wanted', wanted)
        paths, logs = self.run_with(Fake(), steps=1000)
        self.assertEqual(len(paths), tab_art.CAP)
        self.assertIn('Kodi Windows tab pictures: stopped at %d pictures' % tab_art.CAP, logs)

    def test_missing_skin_files_warm_nothing_and_say_so(self):
        (self.skin / 'Includes_Portrait.xml').unlink()
        paths, logs = self.run_with(Fake())
        self.assertEqual(paths, [])
        self.assertIn('not readable', logs[0])

    @unittest.skipUnless((Path(__file__).resolve().parents[2] / 'Kodi Measure Build/addons/skin.arctic.fuse.3/1080i/Includes_Portrait.xml').is_file(), 'a built skin')
    def test_the_built_skin_names_a_saved_listing_for_most_rows(self):
        built = Path(__file__).resolve().parents[2] / 'Kodi Measure Build/addons/skin.arctic.fuse.3/1080i'
        keys = tab_art.row_keys((built / 'Includes_Portrait.xml').read_text(encoding='utf-8'))
        kinds = tab_art.row_kinds((built / 'Home.xml').read_text(encoding='utf-8'))
        self.assertIn(14000, keys)
        self.assertIn(24000, keys)
        self.assertGreaterEqual(len([k for k in keys if k in kinds]), 16)

    def test_the_service_starts_it_after_the_tab_rows(self):
        text = (root / 'service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('tab_art.run', text)
        self.assertLess(text.index('tab_rows.run'), text.index('tab_art.run'))


if __name__ == '__main__':
    unittest.main()

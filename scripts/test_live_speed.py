"""ISSUE-750: the Live page opened slowly (a guide read twice per opening, provider guides fetched before the first draw) and a Samsung channel name came out as '..." ,Name'."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import gzip, os, sys, tempfile, time, unittest
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import live_playlist as lp, live_tv as lt  # noqa: E402

NOW = 1_800_000_000.0


def stamp(t):
    return time.strftime('%Y%m%d%H%M%S +0000', time.gmtime(t))


def guide(ids):
    rows = ''.join('<programme channel="%s" start="%s" stop="%s"><title>%s</title></programme>' % (i, stamp(NOW - 600 + k * 1800), stamp(NOW + 1200 + k * 1800), 'Show %d' % k)
                   for i in ids for k in range(3))
    return gzip.compress(('<tv>%s</tv>' % rows).encode())


class Names(unittest.TestCase):
    def test_a_comma_inside_the_group_title_does_not_cut_the_name(self):
        text = '#EXTM3U\n#EXTINF:-1 tvg-id="x" group-title="Nature, History & Science",BBC Earth\nhttps://a/1.m3u8\n#EXTINF:-1 group-title="News",Plain, With Comma\nhttps://a/2.m3u8\n'
        got = lp.parse_m3u(text)
        self.assertEqual([c['name'] for c in got], ['BBC Earth', 'Plain, With Comma'])
        self.assertEqual(got[0]['group'], 'Nature, History & Science')


class Schedule(unittest.TestCase):
    def test_the_guide_is_read_once_and_then_answered_from_the_short_list(self):
        with tempfile.TemporaryDirectory() as profile:
            os.makedirs(os.path.join(profile, lt.CACHE))
            raw = guide(['a', 'b'])
            reads = []
            real = lp.upcoming
            lp.upcoming = lambda *a, **k: (reads.append(1), real(*a, **k))[1]
            try:
                first = lt._schedule(profile, 'g.xml', raw, ['a', 'b'], NOW)
                again = lt._schedule(profile, 'g.xml', raw, ['a'], NOW + 900)       # fewer channels, later: no second read
                self.assertEqual(len(reads), 1)
                self.assertEqual(first, again)
                lt._schedule(profile, 'g.xml', raw, ['a', 'c'], NOW)                 # a channel the list does not hold: read again
                self.assertEqual(len(reads), 2)
                lt._schedule(profile, 'g.xml', raw, ['a', 'c'], NOW + lt.SCHEDULE_LIFE + 1)    # too old
                self.assertEqual(len(reads), 3)
            finally:
                lp.upcoming = real

    def test_now_and_next_come_from_the_list_at_any_time(self):
        progs = lp.upcoming(guide(['a']), ['a'], NOW)['a']
        got = lp.pick(progs, NOW)
        self.assertEqual((got['now']['title'], got['next']['title']), ('Show 0', 'Show 1'))
        later = lp.pick(progs, NOW + 1500)
        self.assertEqual(later['now']['title'], 'Show 1')

    def test_same_answer_as_the_old_reader(self):
        raw = guide(['a'])
        old = lp.now_next(raw, ['a'], NOW)['a']
        new = lp.pick(lp.upcoming(raw, ['a'], NOW)['a'], NOW)
        self.assertEqual((old['now']['title'], old['next']['title']), (new['now']['title'], new['next']['title']))


class Fresh(unittest.TestCase):
    def test_guides_fresh_only_when_every_guide_is_saved_and_young(self):
        import hashlib
        with tempfile.TemporaryDirectory() as profile:
            lt.save(profile, {'providers_all_off': True, 'playlists': [{'name': 'P', 'url': 'https://p/x.m3u', 'guide': 'https://p/g.xml'}]})
            self.assertFalse(lt.guides_fresh(profile, NOW))
            os.makedirs(os.path.join(profile, lt.CACHE), exist_ok=True)
            name = hashlib.sha1(b'https://p/g.xml').hexdigest()[:16] + '.xml'
            path = os.path.join(profile, lt.CACHE, name)
            Path(path).write_bytes(b'x')
            os.utime(path, (NOW, NOW))
            self.assertFalse(lt.guides_fresh(profile, NOW + 60))              # the playlist itself is not saved yet
            plist = os.path.join(profile, lt.CACHE, hashlib.sha1(b'https://p/x.m3u').hexdigest()[:16] + '.m3u')
            Path(plist).write_bytes(b'#EXTM3U')
            os.utime(plist, (NOW, NOW))
            self.assertTrue(lt.guides_fresh(profile, NOW + 60))
            self.assertFalse(lt.guides_fresh(profile, NOW + lt.GUIDE_FRESH + 60))


class Area(unittest.TestCase):
    def test_a_city_with_a_state_still_matches(self):
        import live_view as lv
        ch = {'name': 'KREM 2 Spokane (CBS)', 'group': 'Local news'}
        for area in ('spokane', 'Spokane', 'Spokane, WA', ' Spokane ,Washington'):
            self.assertTrue(lv.local_match(ch, area), area)
        self.assertFalse(lv.local_match(ch, 'Seattle, WA'))


class FirstDraw(unittest.TestCase):
    M3U = '#EXTM3U\n#EXTINF:-1 tvg-id="k" group-title="Local news",KREM 2 Spokane (CBS)\nhttps://a/krem.m3u8\n#EXTINF:-1 tvg-id="c",CNN\nhttps://a/cnn.m3u8\n'

    def setup(self, profile):
        import hashlib
        lt.save(profile, {'providers_all_off': True, 'playlists': [{'name': 'P', 'url': 'https://p/x.m3u'}], 'chosen': ['c'], 'area': 'spokane'})
        os.makedirs(os.path.join(profile, lt.CACHE))
        path = os.path.join(profile, lt.CACHE, hashlib.sha1(b'https://p/x.m3u').hexdigest()[:16] + '.m3u')
        Path(path).write_text(self.M3U)
        os.utime(path, (NOW - 10 * 86400, NOW - 10 * 86400))     # ten days old: past PLAYLIST_FRESH

    def test_the_first_draw_uses_the_saved_playlist_and_downloads_nothing(self):
        import live_view as lv
        with tempfile.TemporaryDirectory() as profile:
            self.setup(profile)
            asked = []
            lv.build(profile, request=lambda url, *a: asked.append(url) or b'', now=NOW, network=False)
            self.assertEqual(asked, [])
            lv.build(profile, request=lambda url, *a: asked.append(url) or self.M3U.encode(), now=NOW, network=True)
            self.assertEqual(asked, ['https://p/x.m3u'])             # the second pass refreshes it

    def test_local_finds_stations_that_are_not_ticked_on_edit(self):
        import live_view as lv
        with tempfile.TemporaryDirectory() as profile:
            self.setup(profile)
            data = lv.build(profile, request=lambda *a: b'', now=NOW, network=False)
            self.assertEqual([k['label'] for k in data['local_news']], ['KREM 2 Spokane (CBS)'])
            self.assertEqual([k['label'] for k in data['cards']], ['CNN'])      # the page itself still shows only what is ticked


class OpeningMark(unittest.TestCase):
    """ISSUE-758: a channel took 7.5 s to open while a preparation and Drive uploads ran; a Live play now says a play is opening, like a movie play does."""
    def test_a_live_play_sets_the_opening_mark_the_background_work_reads(self):
        import importlib.util, json
        spec = importlib.util.spec_from_file_location('live_page_script', ROOT / 'migration/bundled-bootstrap/live.py')
        live = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(live)
        props = {}

        class Win:
            def setProperty(self, k, v): props[k] = v
        class Gui:
            @staticmethod
            def Window(_id): return Win()
        live.mark_opening(Gui, now=1234.5)
        self.assertEqual(json.loads(props['KodiIOS.Open']), {'t': 1234.5, 'via': 'live'})
        import slowdown
        self.assertEqual(slowdown.play_reason(False, False, False, props['KodiIOS.Open'], now=1236.0), 'buffering')     # background downloads wait while it opens


if __name__ == '__main__':
    unittest.main()

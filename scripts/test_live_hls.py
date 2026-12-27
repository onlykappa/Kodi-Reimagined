"""ISSUE-762: Live hands Kodi one quality of a master playlist, and falls back to the whole menu."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import live_hls as h  # noqa: E402

MASTER = ('#EXTM3U\n#EXT-X-VERSION:5\n#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="subs",NAME="English",URI="subs.m3u8"\n'
          '#EXT-X-STREAM-INF:BANDWIDTH=900000,AVERAGE-BANDWIDTH=800000,RESOLUTION=640x360\nlow/p.m3u8?t=1\n'
          '#EXT-X-STREAM-INF:BANDWIDTH=3321280,AVERAGE-BANDWIDTH=3000000\nmid/p.m3u8?t=1\n'
          '#EXT-X-STREAM-INF:BANDWIDTH=6500000\nhigh/p.m3u8?t=1\n')


class Pick(unittest.TestCase):
    def test_the_best_quality_under_the_limit_is_chosen_and_made_absolute(self):
        self.assertEqual(h.choose(MASTER, 'https://a.tv/x/master.m3u8?jwt=1'), 'https://a.tv/x/mid/p.m3u8?t=1')

    def test_when_every_quality_is_above_the_limit_the_lowest_is_chosen(self):
        text = '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=9000000\nb.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=7000000\na.m3u8\n'
        self.assertEqual(h.choose(text, 'https://a.tv/m.m3u8'), 'https://a.tv/a.m3u8')

    def test_streams_that_must_keep_their_menu_are_left_alone(self):
        self.assertEqual(h.choose('#EXTM3U\n#EXTINF:5,\nseg1.ts\n', 'https://a.tv/m.m3u8'), '')                       # already one quality
        self.assertEqual(h.choose('#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\na.m3u8\n', 'https://a.tv/m.m3u8'), '')     # nothing to choose between
        audio = MASTER.replace('TYPE=SUBTITLES', 'TYPE=AUDIO')
        self.assertEqual(h.choose(audio, 'https://a.tv/m.m3u8'), '')                                              # sound in its own playlist
        self.assertEqual(h.choose('<html>no</html>', 'https://a.tv/m.m3u8'), '')

    def test_a_failed_or_missing_read_leaves_the_address_alone(self):
        def boom(url):
            raise OSError('down')
        self.assertEqual(h.pick('https://a.tv/m.m3u8', reader=boom)[0], '')
        self.assertEqual(h.pick('https://a.tv/stream.ts', reader=boom)[2], 'not an HLS address')
        self.assertEqual(h.pick('https://a.tv/m.m3u8', reader=lambda u: (MASTER, 'https://b.tv/m.m3u8'))[0], 'https://b.tv/mid/p.m3u8?t=1')   # the address after redirects


class Wiring(unittest.TestCase):
    def test_play_hands_kodi_the_picked_quality_and_watch_retries_the_menu_before_another_source(self):
        s = (ROOT / 'migration/bundled-bootstrap/live.py').read_text()
        self.assertIn('live_hls.pick(card[\'url\'], seen=seen)', s)
        self.assertIn('xbmc.Player().play(picked or card[\'url\'], item)', s)
        self.assertIn("if card.get('picked'):\n        urls.insert(1, card['url'])", s)
        self.assertIn("if n == 0 and card.get('picked'):", s)


SEPARATE = ('#EXTM3U\n#EXT-X-VERSION:5\n#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="subs",NAME="English",URI="sub/p.m3u8?t=1"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",NAME="Description",URI="ad/a.m3u8?t=1"\n'
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",NAME="English",DEFAULT=YES,URI="en/a.m3u8?t=1"\n'
            '#EXT-X-STREAM-INF:BANDWIDTH=900000,SUBTITLES="subs",AUDIO="audio"\n900/p.m3u8?t=1\n'
            '#EXT-X-STREAM-INF:BANDWIDTH=3321280,SUBTITLES="subs",AUDIO="audio"\n3321/p.m3u8?t=1\n'
            '#EXT-X-STREAM-INF:BANDWIDTH=6500000,SUBTITLES="subs",AUDIO="audio"\n6500/p.m3u8?t=1\n')


class Trim(unittest.TestCase):
    def test_a_master_with_separate_sound_is_cut_to_one_quality_and_its_default_track(self):
        text = h.trim(SEPARATE, 'https://a.tv/x/master.m3u8?jwt=1')
        self.assertEqual(text.count('#EXT-X-STREAM-INF'), 1)
        self.assertEqual(text.count('#EXT-X-MEDIA'), 1)
        self.assertIn('https://a.tv/x/en/a.m3u8?t=1', text)
        self.assertIn('https://a.tv/x/3321/p.m3u8?t=1', text)
        self.assertNotIn('SUBTITLES', text)
        self.assertNotIn('Description', text)

    def test_what_cannot_be_cut_is_left_alone(self):
        self.assertEqual(h.trim('#EXTM3U\n#EXTINF:6,\nseg.ts\n', 'https://a.tv/m.m3u8'), '')
        text = SEPARATE.replace('URI="en/a.m3u8?t=1"', '').replace('URI="ad/a.m3u8?t=1"', '')
        self.assertEqual(h.trim(text, 'https://a.tv/m.m3u8'), '')

    def test_pick_hands_back_what_it_read(self):
        seen = []
        h.pick('https://a.tv/m.m3u8', reader=lambda u: (SEPARATE, u), seen=seen)
        self.assertEqual(seen, [(SEPARATE, 'https://a.tv/m.m3u8')])


if __name__ == '__main__':
    unittest.main()

"""binge (auto-play the next episode): what is remembered at the start, what starts at a natural end, and what never does. No Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
import binge  # noqa: E402

EP = {'type': 'episode', 'showtitle': 'The Bear', 'season': 2, 'episode': 3, 'uniqueid': {'tvshow.tmdb': '136315'}, 'file': 'x'}


def make(item=EP, size=0, position=0, off=False, clock=None):
    started = []

    def rpc(method, params):
        if method == 'Player.GetActivePlayers':
            return {'result': [{'playerid': 1, 'type': 'video'}]}
        if method == 'Player.GetItem':
            return {'result': {'item': item}}
        if method == 'Player.GetProperties':
            return {'result': {'playlistid': 1 if size else -1, 'position': position}}
        return {'result': {'size': size}}
    visible = lambda cond: off and cond == 'Skin.HasSetting(%s)' % binge.NO_AUTO
    now = [1000.0]
    b = binge.Binge(rpc, visible, started.append, clock=lambda: now[0])
    return b, started, now


class Binge(unittest.TestCase):
    def test_a_natural_end_asks_for_the_next_episode(self):
        b, started, _ = make()
        b.started()
        self.assertTrue(b.stopped('{"end": true}'))
        self.assertEqual(started, [EP])

    def test_a_stop_by_the_person_starts_nothing(self):
        b, started, _ = make()
        b.started()
        self.assertFalse(b.stopped('{"end": false}'))
        self.assertEqual(started, [])

    def test_a_film_starts_nothing(self):
        b, started, _ = make(item={'type': 'movie', 'title': 'Heat'})
        b.started()
        self.assertFalse(b.stopped('{"end": true}'))

    def test_the_switch_turns_it_off(self):
        b, started, _ = make(off=True)
        b.started()
        self.assertFalse(b.stopped('{"end": true}'))
        self.assertEqual(started, [])

    def test_a_playlist_with_more_items_plays_on_by_itself(self):
        b, started, _ = make(size=5, position=1)
        b.started()
        self.assertFalse(b.stopped('{"end": true}'))

    def test_the_end_of_a_playlist_still_asks(self):
        b, started, _ = make(size=5, position=4)
        b.started()
        self.assertTrue(b.stopped('{"end": true}'))

    def test_one_end_asks_once_and_a_second_stop_does_not(self):
        b, started, _ = make()
        b.started()
        b.stopped('{"end": true}')
        self.assertFalse(b.stopped('{"end": true}'))
        self.assertEqual(len(started), 1)

    def test_three_in_a_row_then_it_asks(self):
        b, started, now = make()
        paused = []
        b.pause = paused.append
        for n in range(3):
            b.started()
            now[0] += 3000
            b.stopped('{"end": true}')
        self.assertEqual((len(started), len(paused)), (2, 1))

    def test_a_start_by_the_person_begins_the_count_again(self):
        b, started, now = make()
        b.pause = lambda item: None
        for n in range(2):
            b.started()
            now[0] += 3000
            b.stopped('{"end": true}')
        b.chained = False           # the person started the next one themselves
        b.started()
        now[0] += 3000
        self.assertTrue(b.stopped('{"end": true}'))

    def test_bad_data_is_a_no(self):
        b, _, _ = make()
        b.started()
        self.assertFalse(b.stopped('not json'))

    def test_the_setting_is_a_switch_on_the_streaming_page(self):
        import settings_page
        ids = {sw['id']: sw for sw in settings_page.switches(settings_page.STREAM)}
        self.assertEqual((ids[9603]['setting'], ids[9603]['inverted']), (binge.NO_AUTO, True))


class FakeCard(object):
    def __init__(self):
        self.shown, self.hidden, self.tap = [], 0, None

    def show(self, item, seconds, slim):
        self.shown.append((seconds, slim))

    def hide(self):
        self.hidden += 1

    def take(self):
        tap, self.tap = self.tap, None
        return tap


def with_card(left, speed=1, total=2700):
    """A Binge whose player has `left` seconds to go."""
    started, card = [], FakeCard()
    clock = lambda: 1000.0

    def rpc(method, params):
        if method == 'Player.GetActivePlayers':
            return {'result': [{'playerid': 1, 'type': 'video'}]}
        if method == 'Player.GetItem':
            return {'result': {'item': EP}}
        if method == 'Player.GetProperties' and 'time' in params['properties']:
            at = total - left
            return {'result': {'speed': speed, 'time': {'hours': at // 3600, 'minutes': at % 3600 // 60, 'seconds': at % 60},
                               'totaltime': {'hours': total // 3600, 'minutes': total % 3600 // 60, 'seconds': total % 60}}}
        if method == 'Player.GetProperties':
            return {'result': {'playlistid': -1, 'position': 0}}
        return {'result': {'size': 0}}
    b = binge.Binge(rpc, lambda cond: False, started.append, clock=clock, card=card)
    b.started()
    return b, card, started


class UpNextCard(unittest.TestCase):
    def test_the_card_shows_over_the_last_five_seconds_only(self):
        b, card, _ = with_card(60)
        b.tick()
        self.assertEqual(card.shown, [])
        b, card, _ = with_card(4)
        b.tick(slim=True)
        self.assertEqual(card.shown, [(4, True)])

    def test_a_pause_hides_it(self):
        b, card, _ = with_card(3, speed=0)
        b.tick()
        self.assertEqual(card.shown, [])

    def test_cancel_means_no_next_episode(self):
        b, card, started = with_card(3)
        card.tap = 'cancel'
        b.tick()
        self.assertFalse(b.stopped('{"end": true}'))
        self.assertEqual(started, [])

    def test_play_now_starts_the_next_one_at_once(self):
        b, card, started = with_card(3)
        card.tap = 'play'
        b.tick()
        self.assertEqual(started, [EP])
        self.assertFalse(b.stopped('{"end": true}'))     # the item is spent: no second start

    def test_the_card_shows_a_picture_not_a_box(self):
        import pages
        import up_next
        self.assertEqual(up_next.thumb_of({'art': {'tvshow.fanart': 'f.jpg', 'poster': 'p.jpg'}}), 'f.jpg')
        self.assertEqual(up_next.thumb_of({'art': {'poster': 'p.jpg'}}), 'p.jpg')
        self.assertEqual(up_next.thumb_of({}), '')
        self.assertIn('Property(thumb)', pages.up_next_card())
        self.assertIn('art', binge.PROPS)

    def test_after_three_in_a_row_the_still_watching_card_replaces_it(self):
        b, card, _ = with_card(3)
        b.run = binge.IN_A_ROW
        b.tick()
        self.assertEqual(card.shown, [])

    def test_the_next_label(self):
        import up_next
        self.assertEqual(up_next.next_label(EP), 'S02 \u00b7 E04')

    def test_every_language_fits_the_buttons(self):
        """Phone rig, 2026-12-30: "Abbrechen" was cut off in the slim row. The skin's bold font at 40, the largest a phone has it."""
        import glob
        import re
        import pages
        fonts = [f for f in glob.glob(os.path.expanduser('~/Kodi-*/*/addons/skin.arctic.fuse.3/fonts/Inter-Bold.ttf')) if os.path.isfile(f)]
        if not fonts:
            self.skipTest('no built copy with the skin fonts')
        from PIL import ImageFont
        bold, seen = ImageFont.truetype(fonts[0], 40), 0
        said = {'Play Now': [], 'Cancel': [], 'Keep Watching': [], 'Stop': []}
        for path in glob.glob(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language/*/strings.po')):
            with open(path, encoding='utf-8') as handle:
                text = handle.read()
            for word in said:
                said[word] += [word] + re.findall(r'msgid "%s"\nmsgstr "(.+)"' % word, text)
        self.assertIn('Abbrechen', said['Cancel'])
        for xml_text in (pages.up_next_card(), pages.still_watching_card()):
            for width, word in re.findall(r'<control type="button" id="\d+"><left>\d+</left><top>\d+</top><width>(\d+)</width><height>\d+</height><label>([^<]+)</label>', xml_text):
                seen += 1
                for value in said[word]:
                    self.assertLessEqual(bold.getlength(value) + 20, int(width), value)
        self.assertEqual(seen, 6)

    def test_the_windows_build_and_are_registered_for_landscape(self):
        import pages
        import xml.dom.minidom
        for xml_text in (pages.up_next_card(), pages.still_watching_card()):
            xml.dom.minidom.parseString(xml_text.encode())
        self.assertIn('id="9901"', pages.up_next_card())
        self.assertIn('id="9911"', pages.still_watching_card())
        portrait = (shared_files.LIB / 'portrait.py').read_text()
        self.assertEqual(portrait.count("'IOSUpNext.xml'"), 2)
        self.assertIn("'1080i/'+UP_NEXT:up_next_card()", (shared_files.LIB / 'pages.py').read_text())


if __name__ == '__main__':
    unittest.main()

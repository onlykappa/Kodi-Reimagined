"""Skip intro (board v1.5/player-02, approved 2026-12-30, way A): when the button shows, where a press goes, and how the keys reach it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import json
import re
import sys
import tempfile
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/windows/ui', 'migration/windows/service.kodi.windows.bootstrap', 'migration/bundled-bootstrap/resources/lib'):
    sys.path.insert(0, str(shared_files.path(folder)))
import player  # noqa: E402
import skip_intro as s  # noqa: E402

ANSWER = {'intro': {'start_sec': 30, 'end_sec': 90}}


class Kodi(object):
    """A film at `at` of `total` seconds, with the skin settings and labels in `on` and `labels`."""
    def __init__(self):
        self.at, self.total, self.file, self.on, self.labels, self.ran, self.props = 40.0, 2400.0, 'one.mkv', {'Player.HasVideo'}, {}, [], {}
        self.last = False

    def getCondVisibility(self, text):
        if text.startswith('Integer.IsLess'):
            return not self.last
        return any(name in text for name in self.on)

    getInfoLabel = lambda self, name: self.labels.get(name, '')
    executebuiltin = lambda self, text: self.ran.append(text)
    Player = lambda self: types.SimpleNamespace(getPlayingFile=lambda: self.file, getTime=lambda: self.at, getTotalTime=lambda: self.total)
    setProperty = lambda self, name, value: self.props.__setitem__(name, value)
    clearProperty = lambda self, name: self.props.pop(name, None)


class When(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.kodi, self.asked, self.tv, self.answer, self.who = folder.name, Kodi(), [], False, ANSWER, ('1396', 1, 2)
        self.new()

    def new(self):
        def ask(imdb, season, episode):
            self.asked.append((imdb, season, episode))
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer
        self.skip = s.Skip(self.kodi, self.kodi, self.folder, lambda: self.who, lambda: self.tv, ask=ask, number=lambda tmdb: 'tt0903747')

    def tick(self, at=None):
        """What the skin sees after the watcher looked, the answer being in."""
        if at is not None:
            self.kodi.at = at
        self.skip.tick()
        time.sleep(.08)
        self.skip.tick()
        return self.kodi.props.get(s.PLACE)

    @classmethod
    def setUpClass(cls):
        cls.pause, s.PAUSE = s.PAUSE, .01

    @classmethod
    def tearDownClass(cls):
        s.PAUSE = cls.pause

    def test_only_while_the_opening_plays(self):
        self.assertEqual([self.tick(at) for at in (10, 30, 88, 89.5, 200)], [None, '3.7500', '3.7500', None, None])
        self.assertEqual(self.asked, [('tt0903747', 1, 2)])

    def test_the_answer_is_kept_and_asked_once(self):
        self.tick()
        self.new()
        self.assertEqual(self.tick(), '3.7500')
        self.assertEqual(len(self.asked), 1)

    def test_nobody_timed_it(self):
        self.answer = {'intro': None}
        self.assertIsNone(self.tick())
        self.new()
        self.assertIsNone(self.tick())
        self.assertEqual(len(self.asked), 1)
        path = Path(self.folder, s.STORE)
        data = json.loads(path.read_text())
        self.assertEqual(len(data), 1)
        path.write_text(json.dumps({k: [0, 0, v[2] - s.ASK_AGAIN - 5] for k, v in data.items()}))
        self.answer = ANSWER
        self.new()
        self.assertEqual(self.tick(), '3.7500')

    def test_a_service_that_fails_is_no_button_and_nothing_is_kept(self):
        self.answer = OSError()
        self.assertIsNone(self.tick())
        self.assertFalse(Path(self.folder, s.STORE).exists())

    def test_a_chapter_with_that_name_needs_no_answer(self):
        self.answer = {}
        self.kodi.labels['Player.ChapterName'] = 'Opening Credits'
        self.assertEqual(self.tick(), 'chapter')
        self.kodi.last = True      # no chapter after it: the end is not known
        self.assertIsNone(self.tick())
        for name, right in (('Intro', True), ('OP', True), ('intro ', True), ('Opening 2', True), ('Chapter 01', False), ('The opening night', False), ('', False), ('Introductions', False)):
            self.assertEqual(s.named(name), right, name)

    def test_after_a_named_chapter_the_other_times_are_not_used(self):
        """Else the button comes back for a moment after the jump, and a second press skips story."""
        self.kodi.labels['Player.ChapterName'] = 'Intro'
        self.assertEqual(self.tick(40), 'chapter')
        self.kodi.labels['Player.ChapterName'] = 'Chapter 2'
        self.assertIsNone(self.tick(60))
        self.kodi.file = 'two.mkv'      # another file starts from zero
        self.assertEqual(self.tick(60), '3.7500')

    def test_a_film_with_an_opening_chapter_gets_no_button(self):
        self.who, self.kodi.labels['Player.ChapterName'] = None, 'Opening'
        self.assertIsNone(self.tick())

    def test_the_episode_is_asked_beside_the_loop_and_again_when_it_is_not_known_yet(self):
        import threading
        from unittest import mock
        threads, answers = [], [None, OSError(), ('1396', 1, 2)]

        def episode():
            threads.append(threading.current_thread())
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        self.skip.episode, self.kodi.labels['Player.ChapterName'] = episode, 'Intro'
        with mock.patch.object(s, 'PAUSE', .01):
            self.skip.tick()
            self.assertNotIn(s.PLACE, self.kodi.props)      # not before the episode is known
            self.assertEqual(self.tick(), 'chapter')
        self.assertEqual(len(threads), 3)
        self.assertNotIn(threading.current_thread(), threads)

    def test_the_switch_a_tv_and_the_last_seconds(self):
        self.kodi.on.add(s.OFF)
        self.assertIsNone(self.tick())
        self.assertEqual(self.asked, [], 'off: nothing is asked')
        self.kodi.on.discard(s.OFF)
        self.tv = True
        self.assertIsNone(self.tick())
        self.tv = False
        self.assertEqual(self.tick(), '3.7500')
        self.kodi.total = 95.0      # the end lies behind this video's own: another cut
        self.assertIsNone(self.tick())

    def test_a_film_asks_nothing(self):
        self.who = None
        self.assertIsNone(self.tick())
        self.assertEqual(self.asked, [])

    def test_strange_times_are_no_opening(self):
        for intro in ({'start_sec': 5, 'end_sec': 6}, {'start_sec': 5, 'end_sec': 1200}, {'start_sec': None, 'end_sec': 60}, {'start_sec': -3, 'end_sec': 60}, [], None):
            self.assertIsNone(s.times_of({'intro': intro}), intro)

    def test_the_ring_does_not_leave_with_the_button(self):
        self.tick()
        self.kodi.on.add('Control.HasFocus(7161)')
        self.tick(300)
        self.assertEqual(self.kodi.ran, ['SetFocus(7112)'])

    def test_the_next_episode_is_asked_about_anew(self):
        self.tick()
        self.kodi.file, self.who = 'two.mkv', ('1396', 1, 3)
        self.tick()
        self.assertEqual([e for _, _, e in self.asked], [2, 3])


class Phones(unittest.TestCase):
    """The shared pieces wait for the phones' own button, player/skip_intro_phone.py."""
    def group(self, drawn, pc=False):
        import importlib.util
        from unittest import mock
        import p2p_switch
        spec = importlib.util.spec_from_file_location('settings_page_again', str(shared_files.LIB / 'settings_page.py'))
        page = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {'skip_intro_phone': types.ModuleType('skip_intro_phone') if drawn else None}), mock.patch.object(p2p_switch, 'windows', lambda: pc):
            spec.loader.exec_module(page)
        return next(g for g in page.STREAM if g[0] == 'Next episode')

    def test_the_switch_comes_with_the_button(self):
        self.assertNotIn('Skip intro', str(self.group(False)))
        _, rows, foot = self.group(True)
        self.assertIn('Skip intro button', str(rows[-1]))
        self.assertIn(s.OFF, str(rows[-1]))
        self.assertIn('Skip intro button: shows a button', foot)
        self.assertNotIn('Skip intro', self.group(True, pc=True)[2])      # two lines there, and its row has its own help (set_specs)
        self.assertIn(foot, Path(shared_files.path('migration/windows/service.kodi.windows.bootstrap'), 'resources/language/resource.language.en_gb/strings.po').read_text(encoding='utf-8'))

    def test_both_windows_of_the_phones_get_it_and_the_pc_keeps_its_own(self):
        import portrait
        import skip_intro_phone
        text = Path(portrait.__file__).read_text(encoding='utf-8')
        for call in ("skip_intro_phone.controls(player_osd.window())", "skip_intro_phone.video_window(inset) if name=='VideoFullScreen.xml' and not ON_PC", 'Path(skip_intro_phone.__file__)'):
            self.assertIn(call, text)
        osd = skip_intro_phone.controls(portrait.player_osd.window())
        film = skip_intro_phone.video_window('<window><controls><control type="group" id="98400" /></controls></window>')
        button = lambda xml, ident: next(c for c in ET.fromstring(xml).iter('control') if c.get('id') == ident)
        said = lambda control: [(n.get('condition') or '', n.text) for n in control.findall('onclick')]
        self.assertEqual([c for c in said(button(osd, '7161')) if c in s.clicks()], s.clicks())      # in the controls: the commands as they are
        # Over the film the button may be gone between the finger and the press: each command asks for it first, and without it the press is a tap on the film.
        alone = button(film, '7162')
        shown = alone.findtext('enable')
        self.assertTrue(shown)
        self.assertEqual(said(alone), [('![%s]' % shown, 'Action(leftclick)')] + [(shown + (' + [%s]' % when if when else ''), what) for when, what in s.clicks()])

    def test_a_press_is_kodis_own_commands(self):
        self.assertFalse([what for _, what in s.clicks() if 'RunScript' in what])
        self.assertEqual(s.clicks()[-1], ('', 'ClearProperty(KodiIOS.SkipIntro,home)'))


class Page(unittest.TestCase):
    def setUp(self):
        self.page = ET.fromstring(player.place().split('?>', 1)[1])
        self.button = next(c for c in self.page.iter('control') if c.get('id') == '7161')

    def test_opening_the_controls_puts_the_ring_on_it_and_nothing_is_pressed(self):
        loads = [(n.text, n.get('condition') or '') for n in self.page.findall('onload')]
        self.assertIn(('SetFocus(7161)', player.INTRO + ' + ' + player.SHUT), loads)
        self.assertFalse([t for t, _ in loads if 'Seek' in t or 'Chapter' in t])

    def test_the_keys_reach_and_leave_it(self):
        go = lambda ident, way: [n.text for c in self.page.iter('control') if c.get('id') == ident for n in c.findall('on' + way) if n.text.isdigit()]
        self.assertEqual((go('7161', 'up'), go('7161', 'down'), go('7161', 'left'), go('7161', 'right')), (['7112'], ['7133'], [], []))
        self.assertEqual((go('7112', 'down'), go('7133', 'up')), (['7161', '7133'], ['7161', '7112', '7201']))

    def test_a_press_goes_to_the_end_with_kodis_own_command(self):
        clicks = [(n.text, n.get('condition') or '') for n in self.button.findall('onclick')]
        self.assertEqual([t for t, c in clicks if c.startswith('String.IsEqual')], ['Action(ChapterOrBigStepForward)'])
        self.assertEqual([t for t, c in clicks if c.startswith('!String.IsEqual')], ['PlayerControl(SeekPercentage($INFO[Window(Home).Property(KodiIOS.SkipIntro)]))'])

    def test_the_film_alone_shows_it_in_the_same_place(self):
        film = player.film_alone('<window><controls><control type="group" id="98400" /></controls></window>')
        self.assertEqual(player.film_alone(film), film)
        self.assertEqual(player.film_alone(film.replace('Skipped the intro', 'an older version')), film)
        root = ET.fromstring(film)
        numbers = [c.get('id') for c in root.iter('control')]      # Kodi hides whatever has no number (0) in this window when a video starts (phone rig, 2026-12-30)
        self.assertEqual((len(set(numbers)), [n for n in numbers if int(n or 0) in (0, 1, 10, 11, 12)]), (len(numbers), []))
        before = re.sub(r' id="717\d\d"', '', film)      # as an earlier build wrote it, without numbers: replaced, not doubled
        self.assertNotEqual(before, film)
        self.assertEqual(player.film_alone(before), film)
        places = []
        for page in (root, self.page):
            up = {c: q for q in page.iter() for c in q}
            button = next(c for c in page.iter('control') if c.get('id') in ('7161', '7162') and c.find('onclick') is not None)
            places.append(tuple(up[button].findtext(t) for t in ('left', 'top', 'width', 'height')) + (up[up[button]].findtext('bottom'),))
        self.assertEqual(places[0], places[1])
        self.assertIn('Skipped the intro', film)
        self.assertNotIn('SetFocus', film)


if __name__ == '__main__':
    unittest.main()

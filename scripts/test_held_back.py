import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'migration' / 'windows'
sys.path[:0] = [str(ROOT / 'service.kodi.windows.bootstrap'), str(ROOT / 'ui')]
import held_back
import heldback

SHOW = 'plugin://plugin.video.themoviedb.helper/?info=seasons'


class Held(unittest.TestCase):
    def held(self, before=''):
        h = held_back.Held()
        for at in (-2.0, 0.0):
            self.assertIsNone(h.step(False, False, True, False, before, at))
        return h

    def test_held_until_the_list_is_there_then_left_and_the_cover_goes_with_the_page(self):
        h = self.held()
        self.assertIsNone(h.step(True, True, True, True, '', 1.0))
        self.assertIsNone(h.step(True, True, True, True, '', 3.0))                 # a second press changes nothing
        self.assertEqual(h.step(True, False, True, True, SHOW, 4.0), 'leave')
        self.assertIsNone(h.step(True, False, True, True, SHOW, 4.1))              # no flash: covered until the page changes
        self.assertEqual(h.step(True, False, True, True, 'plugin://x/?info=search', 4.2), 'clear')

    def test_a_list_that_never_comes_is_cancelled_after_eight_seconds(self):
        h = self.held()
        self.assertIsNone(h.step(True, True, True, True, '', 1.0))
        self.assertIsNone(h.step(True, True, True, True, '', 8.9))
        self.assertEqual(h.step(True, True, True, True, '', 9.0), 'cancel')

    def test_a_film_starting_or_another_window_is_cancelled_at_once(self):
        self.assertEqual(self.held(SHOW).step(True, True, True, False, SHOW, 1.0), 'cancel')
        self.assertEqual(self.held().step(True, True, False, True, '', 1.0), 'cancel')

    def test_a_failed_or_closed_list_only_takes_the_cover_away(self):
        for media, path in ((True, ''), (True, SHOW), (False, 'plugin://x/')):
            h = self.held(SHOW)
            h.step(True, True, True, True, SHOW, 1.0)
            if media:
                self.assertIsNone(h.step(True, False, media, True, path, 2.0))
            self.assertEqual(h.step(True, False, media, True, path, 3.1), 'clear', (media, path))

    def test_the_busy_box_closing_before_the_list_is_named_does_not_forget_the_press(self):
        h = self.held()
        h.step(True, True, True, True, '', 1.0)
        self.assertIsNone(h.step(True, False, True, True, '', 2.0))
        self.assertEqual(h.step(True, False, True, True, SHOW, 2.1), 'leave')

    def test_kodi_naming_the_new_list_before_it_is_there_does_not_hide_its_arrival(self):
        h = self.held()
        h.step(False, False, True, False, SHOW, 0.5, rows=False)                    # the target's address, before the busy box
        h.step(True, True, True, True, SHOW, 1.0, rows=False)
        self.assertEqual(h.step(True, False, True, True, SHOW, 2.0), 'leave')

    def test_the_next_list_is_never_left_by_an_old_press(self):
        h = self.held()
        h.step(True, True, True, True, '', 1.0)
        h.step(True, True, True, True, '', 9.5)                                     # cancelled
        self.assertIsNone(h.step(False, True, True, True, '', 10.0))
        self.assertIsNone(h.step(False, False, True, True, SHOW, 11.0))


class Keys(unittest.TestCase):
    def test_every_back_on_the_busy_box_only_sets_the_property(self):
        root = ET.parse(str(ROOT / 'keymaps' / 'desktop.xml')).getroot()
        self.assertIsNone(root.find('busydialognocancel'))          # Back did nothing there before, and still does
        for name in ('busydialog',):
            keys = {k.tag: k.text for k in root.find(name).iter() if k.text and k.text.strip()}
            self.assertEqual(set(keys), {'backspace', 'escape', 'browser_back', 'back', 'b'})
            self.assertEqual(set(keys.values()), {'SetProperty(%s,1,home)' % held_back.PROPERTY})


class Cover(unittest.TestCase):
    def test_under_the_spinner_and_over_the_page_once(self):
        page = '<window><controls><control type="image"/></controls></window>'
        for under, index in ((True, 0), (False, 1)):
            new = heldback.place(page, under)
            self.assertEqual(ET.fromstring(new).find('controls').findall('control')[index].get('type'), 'group')
            self.assertEqual(heldback.place(new, under), new)


class FailedBox(unittest.TestCase):
    class Kodi:
        def __init__(self, heading):
            self.heading, self.ran = heading, []

        def getCondVisibility(self, condition):
            return True

        def getInfoLabel(self, label):
            return self.heading

        def getLocalizedString(self, ident):
            return 'Playback failed'

        def executebuiltin(self, command):
            self.ran.append(command)

    def test_only_playback_failed_is_closed(self):
        other, failed = self.Kodi('Warning!'), self.Kodi('Playback failed')
        self.assertFalse(held_back.close_failed_box(other))
        self.assertTrue(held_back.close_failed_box(failed))
        self.assertEqual((other.ran, failed.ran), ([], ['Dialog.Close(okdialog,true)']))


class Later(unittest.TestCase):
    class Kodi:
        def __init__(self):
            self.ran = []

        def getInfoLabel(self, label):
            return 'plugin.video.a'

        def executebuiltin(self, command):
            self.ran.append(command)

    class Home:
        def __init__(self, waiting):
            self.waiting = waiting

        def getProperty(self, name):
            return 'true' if self.waiting and name == 'kr.restart.plugin.video.a' else ''

    def test_a_list_of_an_add_on_waiting_for_its_restart_is_left(self):
        kodi = self.Kodi()
        self.assertTrue(held_back.nameless(kodi, self.Home(True), True, False, True))
        self.assertEqual(kodi.ran, ['Action(Back)', 'RunScript(service.kodi.windows.bootstrap,restart_card,plugin.video.a)'])

    def test_nothing_while_loading_or_without_a_waiting_restart(self):
        for home, busy, rows in ((self.Home(True), True, True), (self.Home(True), False, False), (self.Home(False), False, True)):
            kodi = self.Kodi()
            self.assertFalse(held_back.nameless(kodi, home, True, busy, rows))
            self.assertEqual(kodi.ran, [])


if __name__ == '__main__':
    unittest.main()

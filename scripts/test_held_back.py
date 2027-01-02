import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'migration' / 'windows'
import shared_files
sys.path[:0] = [str(ROOT / 'service.kodi.windows.bootstrap'), str(ROOT / 'ui')]
sys.path.append(str(shared_files.LIB))
import held_back
import heldback
import let_go

SHOW = 'plugin://plugin.video.themoviedb.helper/?info=seasons'


class Trailer(unittest.TestCase):
    def run_once(self, props, up=(held_back.BUSY,)):
        said, ran = [], []

        class Window:
            def __init__(self, ident): pass
            def getProperty(self, name): return props.get(name, '')
            def setProperty(self, name, value): props[name] = value
            def clearProperty(self, name): props.pop(name, None)

        class Monitor:
            turns = 0
            def waitForAbort(self, seconds):
                Monitor.turns += 1
                if Monitor.turns == 1:
                    props[held_back.PROPERTY] = '1'            # the press, after run() has cleared what was left over
                return Monitor.turns > 1

        class Xbmc:
            getCondVisibility = staticmethod(lambda text: text in up)
            getInfoLabel = staticmethod(lambda text: '')
            executebuiltin = staticmethod(ran.append)

        held_back.run(Xbmc, type('Gui', (), {'Window': Window}), Monitor(), said.append)
        return ran, said

    def test_a_mark_left_by_a_stopped_script_does_not_swallow_back(self):
        for mark in (str(time.monotonic() - held_back.TRAILER_OLD - 1), 'junk'):
            props = {held_back.TRAILER: mark}
            ran, _ = self.run_once(props)
            self.assertEqual(ran, ['Action(Back)'])
            self.assertNotIn(held_back.TRAILER, props)

    def test_back_while_our_play_looks_for_a_film_is_answered_by_that_play(self):
        """A cancel by Kodi itself can stand still for good (let_go.py; laptop, 2026-12-31)."""
        class Props(dict):
            def __setitem__(self, name, value):
                dict.__setitem__(self, name, value)
                if name == let_go.END and self.get(let_go.RUNS) == value and self.listens:
                    self.pop(let_go.RUNS)      # what the play does
        for listens, asked in ((True, []), (False, ['Action(Back)'])):      # one that hangs: Kodi's own Back, as before
            props = Props({let_go.RUNS: 'mark'})
            props.listens = listens
            ran, said = self.run_once(props)
            self.assertEqual(ran, asked)
            self.assertTrue(props.get(held_back.ENDED))      # no window of that script opens any more (back_shield.py)
            self.assertNotIn(held_back.PROPERTY, props)
            self.assertEqual('Kodi Windows held Back: our Play answered' in said, listens)
        props = Props({let_go.RUNS: 'mark'})      # our card is open: Back is the card's, as before
        props.listens = True
        ran, said = self.run_once(props, up=(held_back.BUSY, held_back.CARDS))
        self.assertEqual((ran[-1], props.get(let_go.RUNS), said), ('Action(Back)', 'mark', ['Kodi Windows held Back: opening card']))

    def test_back_while_our_trailer_is_looked_up_cancels_nothing(self):
        props = {held_back.TRAILER: str(time.monotonic())}
        ran, said = self.run_once(props)
        self.assertEqual((ran, props.get(held_back.TRAILER_LEAVE), said), ([], '1', ['Kodi Windows held Back: trailer']))

    def test_a_start_that_back_ended_leaves_its_time(self):      # back_shield.py: the play script may not listen to Kodi yet. A loading list is no start
        for up, marked in (((held_back.BUSY,), True), ((held_back.BUSY, held_back.MEDIA), False)):
            props = {}
            self.run_once(props, up=up)
            self.assertEqual(held_back.ENDED in props, marked, up)
        shield = __import__('shared_files').LIB / 'back_shield.py'
        self.assertIn("\nENDED = '%s'" % held_back.ENDED, shield.read_text(encoding='utf-8'))

    def test_a_channel_or_a_game_that_opens_gets_the_back_itself(self):
        ran, said = self.run_once({}, up=(held_back.BUSY, held_back.CARDS))
        self.assertEqual(ran, ['Dialog.Close(busydialog,true)', 'Action(Back)'])      # in this order: the other way round only the busy box would hear it
        self.assertEqual(said, ['Kodi Windows held Back: opening card'])
        for name in ('IOSWinLiveOpening.xml', 'IOSSportsOpening.xml'):
            self.assertIn('Window.IsVisible(%s)' % name, held_back.CARDS)

    def test_without_a_trailer_back_is_what_it_was(self):
        props = {}
        ran, _ = self.run_once(props)
        self.assertEqual(ran, ['Action(Back)'])
        self.assertNotIn(held_back.TRAILER_LEAVE, props)

    def test_the_tap_on_the_spinner_is_off_only_while_a_trailer_is_looked_up(self):
        page = '<window><controls><control type="button" id="9851"><visible>x</visible></control></controls></window>'
        done = heldback.guard_tap(page)
        ET.fromstring(done)
        self.assertIn('<visible>%s</visible></control>' % heldback.TAP_GUARD, done)
        self.assertEqual(heldback.guard_tap(done), done)
        self.assertEqual(heldback.guard_tap('<window><controls/></window>'), '<window><controls/></window>')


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
            self.assertEqual(set(keys), {'backspace', 'escape', 'browser_back', 'back', 'b', 'rightclick'})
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

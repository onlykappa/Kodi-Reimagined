"""ISSUE-747: the Play on TV connecting card shows only once a TV was chosen, not while Apple's list is open."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, types, unittest
import xml.dom.minidom as minidom

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'migration', 'bundled-bootstrap')
sys.path[:0] = [ROOT, os.path.join(ROOT, 'resources', 'lib')]
import airplay_flow as flow  # noqa: E402


class Page(unittest.TestCase):
    def test_xml_parses_and_has_stop(self):
        xml = flow.card_page()
        minidom.parseString(xml.split('\n', 2)[2])
        self.assertIn('id="%d"' % flow.CARD_STOP, xml)

    def test_views(self):
        self.assertEqual(flow.card_view('connecting')['dot3'], '1')
        self.assertEqual(flow.card_view('opening')['dot2'], '')
        v = flow.card_view('ready', slow=True, elapsed=23.7)
        self.assertEqual(v['sub'], 'Getting the first seconds ready')   # ISSUE-769: the real step stays; slow words go to the note
        self.assertEqual(v['note'], 'Step 2 of 3 \u00b7 23 s \u00b7 slow to reach this iPhone')
        self.assertEqual(flow.card_view('opening', elapsed=4)['note'], 'Step 1 of 3 \u00b7 4 s')
        self.assertEqual(flow.card_view('opening', tv='Den')['title'], 'Connecting to Den')
        d = flow.card_done(1452)
        self.assertEqual((d['sub'], d['done'], d['stop']), ('From 24:12', '1', ''))
        self.assertEqual(flow.card_done(3725)['sub'], 'From 1:02:05')

    def test_registered_in_skin(self):
        src = open(os.path.join(ROOT, 'resources', 'lib', 'pages.py')).read()
        self.assertIn("'1080i/IOSTVCard.xml':_airplay_flow().card_page()", src)


class Timing(unittest.TestCase):
    def make(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('cast_root', os.path.join(ROOT, 'cast.py'))
        cast = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cast)
        opened = []

        class X:
            LOGINFO, LOGWARNING = 1, 2
            def log(self, *a): pass
            def sleep(self, ms): pass
            def getCondVisibility(self, c): return True
        card = cast.ConnectCard(X(), types.SimpleNamespace(Window=lambda i: types.SimpleNamespace(setProperty=lambda *a: None)))
        card._open = lambda: (opened.append(1), setattr(card, 'win', types.SimpleNamespace(props={}, apply=lambda p: None, finish=lambda: None)),
                              setattr(card, 'shown_at', 0.0))[0]
        return card, opened

    def test_card_waits_while_apples_list_is_open_and_shows_without_it(self):
        card, opened = self.make()
        card.stage('waiting_tv'); card.progress('waiting_tv', 3, 'ready')   # the list is open: nothing drawn
        self.assertEqual(opened, [])
        card.done(10)           # never shown: nothing to turn green
        card.stage('connecting')
        self.assertEqual(opened, [1])

    def test_a_start_with_the_tv_already_chosen_shows_the_card_after_two_seconds(self):
        """Owner log 29dc0855: opening for 13 s, then connecting; the card came 0.5 s before the TV played."""
        card, opened = self.make()
        card.progress('opening', 0.5, 'opening')
        self.assertEqual(opened, [])
        card.progress('opening', 2.0, 'opening')
        self.assertEqual(opened, [1])
        card.progress('opening', 5.0, 'ready'); card.stage('connecting')
        self.assertEqual(opened, [1])           # drawn once

    def test_the_card_opens_at_the_tap_before_any_progress_tick(self):
        card, opened = self.make()
        card.stage('opening')
        self.assertEqual(opened, [1])

    def test_the_card_steps_aside_for_apples_list_then_comes_back(self):
        card, opened = self.make()
        card.progress('opening', 2.5, 'opening')
        self.assertEqual(opened, [1])
        card.progress('waiting_tv', 1, 'ready')
        self.assertIsNone(card.win); self.assertIsNone(card.shown_at)
        card.stage('connecting')
        self.assertEqual(opened, [1, 1])

if __name__ == '__main__':
    unittest.main()

"""Only Stop (or Watch on this PC) on the Playing on TV page ends a film on the TV (Sir, 2026-12-23): Play, Play/Pause and other players on this PC do not (board airplay-01, screens 3, 5, 6)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/windows/ui', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap', 'scripts'):
    sys.path.insert(0, str(shared_files.path(folder)))
import exit_page
import playontv_ui as pt
import tv_busy
from test_tv_hide import Home


class NothingElseEndsIt(unittest.TestCase):
    def session(self, then):
        """A film on the TV, the page hidden, `then(pc)` on this PC, and Stop at the end. Returns (commands before Stop, the builtins, the PC)."""
        home, sent, builtins, opened = Home(), [], [], []

        class PC(object):
            film, paused, video, full, did = '/films/fall.mp4', False, True, False, []
        pc = PC()
        pc.did = []

        class Player(object):
            isPlayingVideo = staticmethod(lambda: pc.video)
            getPlayingFile = staticmethod(lambda: pc.film)
            getTime = staticmethod(lambda: 60.0)
            seekTime = staticmethod(lambda s: None)

            def pause(self):
                pc.paused = not pc.paused
                pc.did.append('pause' if pc.paused else 'play')

            def stop(self):
                pc.video = pc.full = False
                pc.did.append('stop')

        class Dialog(object):
            def __init__(self, *args):
                self.gone = threading.Event()

            def setProperty(self, key, value):
                pass

            def getControl(self, ident):
                return types.SimpleNamespace(setWidth=lambda value: None)

            def doModal(self):
                opened.append(self)
                time.sleep(.3)
                if len(opened) == 1:
                    self.onClick(pt.HIDE)

                    def later():
                        time.sleep(2.2)
                        then(pc)
                        time.sleep(1.6)
                        self.before = [c for c, _ in sent]
                        home.setProperty('kw.tv.open', '1')
                    threading.Thread(target=later).start()
                else:
                    self.onClick(pt.END)
                self.gone.wait(12)

            def close(self):
                self.gone.set()
        cond = lambda text: {'Player.Paused': pc.paused, 'Window.IsVisible(fullscreenvideo)': pc.full}.get(text, False)
        xbmc = types.SimpleNamespace(Player=Player, getCondVisibility=cond, getInfoLabel=lambda text: 'Interstellar' if text == 'VideoPlayer.Title' else '',
                                     executebuiltin=lambda text, *a: builtins.append(text), log=lambda *a: None,
                                     Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda s: time.sleep(s) or False))
        gui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda ident: home, ListItem=lambda name: None)

        class Helper(object):
            def call(self, request, wait=60):
                sent.append((request['cmd'], request.get('action')))
                return {'ok': True, 'position': 1200.0, 'total': 6420.0, 'device_state': 'playing', 'did': 'pause'}
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui}):
            pt.now_page(Helper(), {'name': 'Bedroom'}, 'Fall', '', '2022', '', '', lambda text: None, '/films/fall.mp4')
        self.assertEqual([c for c, _ in sent].count('end'), 1)          # Stop did
        self.assertFalse(home.getProperty('kw.tv.film'))
        return opened[0].before, builtins, pc, home

    def test_play_pause_on_any_page_goes_to_the_tv_and_the_pc_stays_paused(self):
        before, _, pc, _ = self.session(lambda pc: setattr(pc, 'paused', False))
        self.assertNotIn('end', before)
        self.assertEqual(before.count('remote'), 1)
        self.assertTrue(pc.paused)

    def test_another_film_on_this_pc_is_stopped_and_the_card_says_why(self):
        def other(pc):
            pc.film, pc.paused, pc.full = '/films/interstellar.mp4', False, True
        before, builtins, pc, home = self.session(other)
        self.assertNotIn('end', before)
        self.assertIn('stop', pc.did)
        self.assertIn('RunScript(service.kodi.windows.bootstrap,tvbusy)', builtins)
        self.assertEqual(home.getProperty('kw.tv.wanted'), 'Interstellar')

    def test_a_trailer_in_a_corner_of_a_page_is_left_alone(self):
        def trailer(pc):
            pc.film, pc.paused, pc.full = 'https://example.test/trailer.mp4', False, False
        before, builtins, pc, _ = self.session(trailer)
        self.assertNotIn('stop', pc.did)
        self.assertNotIn('end', before)
        self.assertFalse([b for b in builtins if 'tvbusy' in b])


class PlayPressedHere(unittest.TestCase):
    def ask(self, props, **kw):
        home, ran = Home(), []
        home.props.update(props)
        xbmc = types.SimpleNamespace(executebuiltin=ran.append, log=lambda *a: None, LOGINFO=1)
        return tv_busy.blocks('Interstellar', xbmc, types.SimpleNamespace(Window=lambda n: home), **kw), ran, home

    def test_held_back_only_while_a_film_is_on_the_tv(self):
        on = dict(pt.film_props('Fall', 'Bedroom'), **{'kw.tv.beat': '%d' % time.time()})
        held, ran, home = self.ask(on, windows=True)
        self.assertTrue(held)
        self.assertEqual(ran, ['RunScript(service.kodi.windows.bootstrap,tvbusy)'])
        self.assertEqual(home.getProperty('kw.tv.wanted'), 'Interstellar')
        for props in ({}, dict(on, **{'kw.tv.beat': '%d' % (time.time() - 60)}), dict(on, **pt.film_props('', '', False))):
            self.assertEqual(self.ask(props, windows=True)[:2], (False, []))
        self.assertEqual(self.ask(on, windows=False)[:2], (False, []))          # the phone

    def test_the_cards_words(self):
        self.assertEqual(pt.busy_words('Fall', 'Bedroom', 'Interstellar'),
                         ('Fall is playing on Bedroom', 'To play Interstellar here, first stop Fall on the TV. You do that on the Playing on TV page.'))
        self.assertEqual(pt.busy_words('Night at the Museum: Secret of the Tomb', 'Bedroom')[0], 'Playing on Bedroom')

    def test_every_way_in_asks_first(self):
        for name, before in (('migration/bundled-bootstrap/resources/lib/own_play.py', 'result = _main(argv, deps)\n'), ('migration/bundled-bootstrap/live.py', 'self.started = play('),
                             ('migration/bundled-bootstrap/sports_game.py', 'sports_opening.open_early('), ('migration/bundled-bootstrap/sports_live.py', 'provider.play(source, log'),
                             ('migration/import-overlays/plugin.video.kodi.ios.watch/default.py', 'ios_watch_dialog.fast_stream(handle')):
            text = (shared_files.path(name)).read_text(encoding='utf-8')
            self.assertLess(text.index('tv_busy.blocks('), text.index(before), name)


class TheKey(unittest.TestCase):
    def test_v_goes_to_the_button_and_back_only_while_a_film_is_on_the_tv(self):
        import tvpill
        self.assertEqual(pt.PILL_ID, tvpill.ID)
        for beat, focused, did in ((time.time(), False, ['SetFocus(9890)']), (time.time(), True, ['Action(Back)']), (0, False, [])):
            home, ran = Home(), []
            home.props['kw.tv.beat'] = '%d' % beat
            with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(executebuiltin=ran.append, getCondVisibility=lambda c: focused, getInfoLabel=lambda label: '55'),
                                               'xbmcgui': types.SimpleNamespace(Window=lambda n: home)}):
                pt.pill_key()
            self.assertEqual(ran, did)
            self.assertEqual(home.props.get('kw.tv.from'), '55' if did == ['SetFocus(9890)'] else None)
        self.assertIn('<v>RunScript(service.kodi.windows.bootstrap,pillkey)</v>', (ROOT / 'migration/windows/keymaps/desktop.xml').read_text(encoding='utf-8'))


class DownFromTheBottomRow(unittest.TestCase):
    def fake(self, ring, visible=True):
        ran = []

        def label(name):
            return {'System.CurrentWindow': 'Home', 'System.CurrentControlID': ring[0], 'System.CurrentControl': ring[1]}.get(name, ring[2])
        return types.SimpleNamespace(getInfoLabel=label, getCondVisibility=lambda c: visible, executebuiltin=ran.append), ran

    def test_a_down_that_moved_nothing_goes_to_the_button(self):
        ring = ['500', 'Fall', '3']
        xbmc, ran = self.fake(ring)
        home, before = Home(), pt.ring_at(xbmc)
        self.assertTrue(pt.down_at_edge(xbmc, home, before))
        self.assertEqual((ran, home.props['kw.tv.from']), (['SetFocus(9890)'], '500'))

    def test_a_down_that_moved_the_ring_or_a_list_is_left_alone(self):
        for moved in (['600', 'Fall', '3'], ['500', 'Heat', '4']):
            ring = ['500', 'Fall', '3']
            xbmc, ran = self.fake(ring)
            before = pt.ring_at(xbmc)
            ring[:] = moved
            self.assertFalse(pt.down_at_edge(xbmc, Home(), before))
            self.assertEqual(ran, [])

    def test_nothing_happens_where_the_button_is_not_drawn_or_is_already_chosen(self):
        xbmc, ran = self.fake(['500', 'Fall', '3'], visible=False)
        self.assertFalse(pt.down_at_edge(xbmc, Home(), pt.ring_at(xbmc)))
        xbmc, ran = self.fake(['9890', '', ''])
        self.assertFalse(pt.down_at_edge(xbmc, Home(), pt.ring_at(xbmc)))
        self.assertEqual(ran, [])


class ExitCard(unittest.TestCase):
    def test_one_note_and_one_question(self):
        film = ('Fall', 'Bedroom')
        self.assertEqual(exit_page.words(0, film, 'Quit'), ('Fall is playing on Bedroom. It stops if you quit Kodi. Close keeps it going.', 'Fall is playing on Bedroom. It stops if you quit Kodi.'))
        self.assertIn('restart', exit_page.words(0, film, 'Restart')[1])
        note, question = exit_page.words(2, film, 'Quit')
        for text in (note, question):
            self.assertIn('Fall is playing on Bedroom', text)
            self.assertIn('2 transfers will pause', text)
        self.assertEqual(exit_page.words(0, None), ('', ''))
        self.assertTrue(exit_page.words(1, None)[0].startswith('1 transfer is running'))
        self.assertEqual(exit_page.decide('quit', 'ask', '', 0 or film), ('confirm', '', 'Quit'))


if __name__ == '__main__':
    unittest.main()

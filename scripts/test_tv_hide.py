"""Play on TV: Hide keeps the film on the TV, the corner button brings the page back, only Stop ends it, and the TV starts where Kodi is (Sir, 2026-12-23)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/windows/ui', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(ROOT / folder))
import airplay_stream as st
import airplay_tvos26 as tv26
import playontv
import playontv_ui as pt
import tvpill


class Home(object):
    def __init__(self):
        self.props = {}

    def getProperty(self, key):
        return self.props.get(key, '')

    def setProperty(self, key, value):
        self.props[key] = value

    def clearProperty(self, key):
        self.props.pop(key, None)


class Session(unittest.TestCase):
    def run_session(self, presses, state=None, offset=0, at=0, playing_file='/films/fall.mp4', cond=None, builtin=None):
        """presses: one function per time the page opens (page, home). Returns (calls to the TV, PC player calls, home, log)."""
        home, sent, pc, log, opened = Home(), [], [], [], []

        class Dialog(object):
            def __init__(self, *args):
                self.props, self.gone = {}, threading.Event()

            def setProperty(self, key, value):
                self.props[key] = value

            def getControl(self, ident):
                return types.SimpleNamespace(setWidth=lambda value: None)

            def doModal(self):
                opened.append(self)
                time.sleep(0.3)
                presses[len(opened) - 1](self, home)
                self.gone.wait(8)

            def close(self):
                self.gone.set()

        player = types.SimpleNamespace(isPlayingVideo=lambda: True, pause=lambda: pc.append('pause'), seekTime=lambda s: pc.append(('seek', s)), getTime=lambda: 60.0,
                                       getPlayingFile=lambda: playing_file, play=lambda *a: pc.append('play'))
        paused = {'n': 0}

        other = cond

        def cond(text):
            if text == 'Player.Paused':
                paused['n'] += 1
                return paused['n'] > 1
            return other(text) if other else False
        xbmc = types.SimpleNamespace(Player=lambda: player, getCondVisibility=cond, getInfoLabel=lambda text: '', executebuiltin=builtin or (lambda *a: None), log=lambda *a: None, LOGINFO=1,
                                     Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda s: time.sleep(s) or False))
        gui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda ident: home, ListItem=lambda name: types.SimpleNamespace(setProperty=lambda k, v: None))
        answers = state or (lambda: {'ok': True, 'position': 1200.0, 'total': 6420.0, 'device_state': 'playing'})

        class Helper(object):
            def call(self, request, wait=60):
                sent.append((request['cmd'], request.get('position')))
                return answers() if request['cmd'] == 'state' else {'ok': True}
        old = {name: sys.modules.get(name) for name in ('xbmc', 'xbmcgui')}
        sys.modules['xbmc'], sys.modules['xbmcgui'] = xbmc, gui
        try:
            pt.now_page(Helper(), {'name': 'Bedroom'}, 'Fall', '', '2022', '', '', log.append, '/films/fall.mp4', offset=offset, at=at)
        finally:
            for name, module in old.items():
                sys.modules.pop(name, None) if module is None else sys.modules.__setitem__(name, module)
        return sent, pc, home, log, opened

    def hide_then(self, how, seen):
        def first(page, home):
            how(page)

            def back():
                time.sleep(2.2)
                seen.append(dict(home.props))
                home.setProperty('kw.tv.open', '1')
            threading.Thread(target=back).start()
        return first

    def test_hide_back_and_esc_leave_the_film_on_the_tv_and_the_corner_button_opens_the_page_again(self):
        for how in (lambda page: page.onClick(pt.HIDE), lambda page: page.onAction(types.SimpleNamespace(getId=lambda: 92))):
            seen = []
            sent, pc, home, log, opened = self.run_session([self.hide_then(how, seen), lambda page, home: page.onClick(pt.END)])
            self.assertEqual(len(opened), 2)
            self.assertEqual([c for c, _ in sent].count('end'), 1)                      # only Stop, on the second opening
            self.assertEqual(seen[0]['kw.tv.state'], 'playing')
            self.assertEqual((seen[0]['kw.tv.name'], seen[0]['kw.tv.line']), ('Fall', 'Playing on Bedroom'))
            self.assertTrue(seen[0]['kw.tv.ring'].endswith('ring_04.png'), seen[0]['kw.tv.ring'])
            self.assertTrue(pt.alive(types.SimpleNamespace(getProperty=seen[0].get)))
            self.assertEqual(opened[1].props['pt.tv'], 'Bedroom')                       # the page is whole again
            self.assertFalse(home.getProperty('kw.tv.state'))
            self.assertFalse(pt.alive(home))

    def test_hide_goes_straight_home_once_the_page_has_faded_out(self):
        """Sir's TV 2026-12-23: "ignoring action 18, because topmost modal dialog closing animation is running", and the paused film stayed on the screen."""
        looks = {'fading': 3, 'full': True}
        done = []

        def cond(text):
            if text == 'System.HasActiveModalDialog':
                looks['fading'] -= 1
                return looks['fading'] >= 0
            return looks['full'] if text == 'Window.IsVisible(fullscreenvideo)' else False

        def builtin(text, *wait):
            if text == 'ActivateWindow(home)':
                done.append(looks['fading'])
                looks['full'] = False
        seen = []
        self.run_session([self.hide_then(lambda page: page.onClick(pt.HIDE), seen), lambda page, home: page.onClick(pt.END)], cond=cond, builtin=builtin)
        self.assertEqual(done, [-1])

    def test_quit_tells_the_tv_to_stop(self):
        sent = self.run_session([lambda page, home: home.setProperty('KodiWindows.Quit', 'quit')])[0]
        self.assertEqual([c for c, _ in sent].count('end'), 1)

    def test_stop_keeps_the_tvs_place_on_this_pc(self):
        def press(page, home):
            time.sleep(1.2)
            page.onClick(pt.END)
        self.assertIn(('seek', 1200.0), self.run_session([press])[1])
        self.assertNotIn(('seek', 1200.0), self.run_session([press], playing_file='/films/other.mp4')[1])     # another film plays here by now: left alone

    def test_a_finished_film_shows_so_and_a_press_dismisses_it(self):
        over, seen = {'on': False}, []

        def press(page, home):
            page.onClick(pt.HIDE)

            def later():
                time.sleep(1.5)
                over['on'] = True
                time.sleep(2)
                seen.append(home.getProperty('kw.tv.state'))
                home.setProperty('kw.tv.open', '1')
            threading.Thread(target=later).start()
        answer = lambda: {'ok': True, 'ended': True} if over['on'] else {'ok': True, 'position': 5.0, 'total': 10.0, 'device_state': 'playing'}
        opened = self.run_session([press], state=answer)[4]
        self.assertEqual((seen, len(opened)), (['finished'], 1))

    def test_a_stream_that_begins_inside_the_film_shows_the_films_own_time(self):
        def press(page, home):
            time.sleep(1.2)
            page.onClick(pt.END)
        opened = self.run_session([press], state=lambda: {'ok': True, 'position': 60.0, 'total': 3000.0, 'device_state': 'playing'}, offset=3000)[4]
        self.assertEqual((opened[0].props['pt.at'], opened[0].props['pt.left']), ('51:00', '-49:00'))


class StartWhereKodiIs(unittest.TestCase):
    def test_the_place(self):
        self.assertEqual([pt.begin_at(*x) for x in ((3000, 6000), (2, 6000), (5990, 6000), (None, 0), (40, 0))], [3000.0, 0.0, 0.0, 0.0, 40.0])

    def test_the_tv_is_told(self):
        self.assertEqual(tv26.play_commands('u', 3000, 'i')[0]['item']['Start-Position-Seconds'], 3000)
        self.assertIn('#EXT-X-START:TIME-OFFSET=3000.000,PRECISE=YES', st.starting(st.exact_playlist(6000, 4, '.ts'), 3000))
        self.assertEqual(st.starting('#EXTM3U\n', 0), '#EXTM3U\n')
        tv26.BEGIN[0] = 3000.0
        try:
            active = {'state': 'loading', 'position': None, 'at': None}
            tv26.track(active, 'playing', 5.0)
            self.assertEqual(active['position'], 3000.0)
        finally:
            tv26.BEGIN[0] = 0.0

    def test_the_video_is_made_from_there(self):
        line = st.command('ffmpeg', 'src', ['-c:v', 'copy'], 'out', 'ts', 6, 0, 3000.0)
        self.assertLess(line.index('-ss'), line.index('-i'))
        self.assertEqual(line[line.index('-ss') + 1], '3000.000')
        self.assertNotIn('-output_ts_offset', line)
        self.assertNotIn('-ss', st.command('ffmpeg', 'src', [], 'out', 'ts', 6))

    def test_every_kind_of_send_gets_the_place(self):
        source = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/playontv_ui.py').read_text(encoding='utf-8')
        self.assertEqual(source.count('begin=place)'), 3)                               # converted, a file, a relayed link; a live link has none
        self.assertIn("'position': at", (ROOT / 'migration/windows/service.kodi.windows.bootstrap/airplay_helper.py').read_text(encoding='utf-8'))


class Drawing(unittest.TestCase):
    def test_hide_stands_first_in_the_row_and_the_row_fits(self):
        root = ET.fromstring(re.sub(r'^<\?xml[^>]*>', '', playontv.now_window()))
        row = [next(c for c in root.iter('control') if c.get('id') == str(i)) for i in (pt.HIDE, pt.WATCH, pt.END)]
        spans = [(int(c.findtext('left')), int(c.findtext('left')) + int(c.findtext('width'))) for c in row]
        self.assertTrue(playontv.RX <= spans[0][0] and spans[0][1] < spans[1][0] and spans[1][1] < spans[2][0] and spans[2][1] <= playontv.RX + playontv.RW, spans)
        self.assertEqual(row[1].findtext('onleft'), str(pt.HIDE))
        self.assertIn('Esc hide', playontv.now_window())

    def test_the_corner_button_is_on_pages_only_and_no_arrow_leads_to_it(self):
        with tempfile.TemporaryDirectory() as folder:
            pages = Path(folder) / '1080i'
            pages.mkdir()
            (Path(folder) / 'extras/portrait').mkdir(parents=True)
            page = '<window><defaultcontrol always="true">9097</defaultcontrol><controls></controls></window>'
            for name in ('Home.xml', 'IOSSetPage.xml', 'MyVideoNav.xml', 'VideoFullScreen.xml', 'IOSWinPlayOnTVNow.xml'):
                (pages / name).write_text(page, encoding='utf-8')
            (pages / 'IOSExit.xml').write_text(page.replace('<window>', '<window type="dialog">'), encoding='utf-8')
            tvpill.install(folder)
            self.assertEqual(tvpill.install(folder), [])
            has = {f.name for f in pages.glob('*.xml') if tvpill.MARK in f.read_text(encoding='utf-8')}
            self.assertEqual(has, {'Home.xml', 'IOSSetPage.xml', 'MyVideoNav.xml'})
            text = (pages / 'Home.xml').read_text(encoding='utf-8')
            ET.fromstring(text)
            self.assertIn('<onleft>SetFocus(9097)</onleft>', text)
            self.assertIn('>SetFocus($INFO[Window(Home).Property(kw.tv.from)])</onup>', text)        # Up goes back to where the ring was
            self.assertNotIn('>%d<' % tvpill.ID, text)


if __name__ == '__main__':
    unittest.main()

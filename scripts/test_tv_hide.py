"""Play on TV: Hide keeps the film on the TV, the corner button brings the page back, only Stop ends it, and the TV starts where Kodi is (Sir, 2026-12-23)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import re
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/windows/ui', 'migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import airplay_relay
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
    def run_session(self, presses, state=None, offset=0, at=0, playing_file='/films/fall.mp4', cond=None, builtin=None, live='', stats=None, unreached=None, lost=None):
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

        running = {'on': True}
        player = types.SimpleNamespace(stop=lambda: (pc.append('stop'), running.update(on=False)), isPlayingVideo=lambda: running['on'], pause=lambda: pc.append('pause'), seekTime=lambda s: pc.append(('seek', s)), getTime=lambda: 60.0,
                                       getPlayingFile=lambda: live or playing_file, play=lambda *a: pc.append('play'))
        paused = {'n': 0}

        other = cond

        def cond(text):
            if text == 'Player.Paused':
                paused['n'] += 1
                return not live and paused['n'] > 1      # Kodi cannot pause a live stream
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
            pt.now_page(Helper(), {'name': 'Bedroom'}, 'Fall', '', '2022', '', '', log.append, live or '/films/fall.mp4', offset=offset, at=at, kind='live' if live else 'relay' if stats else '', stats=stats, unreached=unreached, lost=lost)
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

    WALL = 'The TV could not reach this PC. Allow Kodi through Windows Firewall, then try again.'
    NO = 'This TV could not play the video. Press Stop to go back.'

    def test_a_tv_that_never_showed_a_picture_says_why_and_this_pc_goes_on(self):
        """Finding 3 (2026-12-31): the page closed with "Finished" and the film stayed paused here. The page now stays until Stop or Back."""
        for unreached, words in ((True, self.WALL), (False, self.NO)):
            for ended in ({'ok': True, 'ended': True}, {'ok': True, 'position': None, 'total': None, 'device_state': 'failed'}):
                for leave in (lambda page: page.onClick(pt.END), lambda page: page.onAction(types.SimpleNamespace(getId=lambda: 92))):
                    seen = []

                    def wait(page, home):
                        time.sleep(2.5)
                        seen.append((page.props.get('pt.status'), page.gone.is_set(), home.getProperty('kw.tv.state'), list(pcs)))
                        leave(page)
                    pcs = []
                    sent, pc, home, log, opened = self.run_session([wait], state=lambda: dict(ended), unreached=lambda: unreached)
                    self.assertEqual((seen[0][0], seen[0][1], len(opened)), (words, False, 1))
                    self.assertNotEqual(seen[0][2], 'finished')
                    self.assertEqual(pc, ['pause', 'pause'])      # paused for the TV, and going on after it
                    self.assertEqual(home.getProperty('kw.tv.state'), '')

    def test_a_tv_that_names_a_place_while_it_loads_has_shown_nothing(self):
        """Line 256: it said "loading, 0 s" (or the second it was asked to start at) before it gave up, and the page closed with "Finished"."""
        for place, at in ((0.0, 0), (754.0, 754)):
            seen, said = [], [{'ok': True, 'position': place, 'total': None, 'device_state': 'loading'}] * 2

            def wait(page, home):
                time.sleep(3.5)
                seen.append((page.props.get('pt.status'), page.gone.is_set(), home.getProperty('kw.tv.state')))
                page.onClick(pt.END)
            sent, pc, home, log, opened = self.run_session([wait], state=lambda: said.pop() if said else {'ok': True, 'ended': True}, at=at, unreached=lambda: False)
            self.assertEqual(seen[0][:2], (self.NO, False), log)
            self.assertNotEqual(seen[0][2], 'finished')
            self.assertFalse(any('the TV ended the video' in line for line in log))

    def test_a_film_that_failed_in_the_middle_keeps_its_sentence(self):
        """The TV says "failed" and ends a second later: the page closed over its own sentence."""
        said = [{'ok': True, 'position': 1200.0, 'total': 6420.0, 'device_state': s} for s in ('failed', 'playing')]
        seen = []

        def wait(page, home):
            time.sleep(4)
            seen.append((page.props.get('pt.status'), page.gone.is_set()))
            page.onClick(pt.END)
        sent, pc, home, log, opened = self.run_session([wait], state=lambda: dict(said.pop() if said else {'ok': True, 'ended': True}))
        self.assertEqual(seen[0], (self.NO, False), log)
        self.assertIn(('seek', 1200.0), pc)      # Stop keeps the place as ever

    def test_a_film_whose_source_was_lost_does_not_blame_the_tv(self):
        for lost, words in ((True, pt.ERRORS['source'][1]), (False, self.NO)):
            for before in ([], [{'ok': True, 'position': 1200.0, 'total': 6420.0, 'device_state': 'playing'}]):
                said, seen = list(before), []

                def wait(page, home):
                    time.sleep(3)
                    seen.append((page.props.get('pt.status'), page.gone.is_set()))
                    page.onClick(pt.END)
                failed = {'ok': True, 'position': 1200.0 if before else None, 'total': 6420.0, 'device_state': 'failed'}
                sent, pc, home, log, opened = self.run_session([wait], state=lambda: dict(said.pop() if said else failed), unreached=lambda: False, lost=lambda: lost)
                self.assertEqual(seen[0], (words, False), log)

    def test_a_film_that_played_still_ends_as_finished(self):
        said = [{'ok': True, 'position': 6400.0, 'total': 6420.0, 'device_state': 'playing'}] * 2

        def state():
            return said.pop() if said else {'ok': True, 'ended': True}
        sent, pc, home, log, opened = self.run_session([lambda page, home: None], state=state, unreached=lambda: True)
        self.assertTrue(any('the TV ended the video' in line for line in log))
        self.assertFalse(any('never asked' in line for line in log))
        self.assertEqual(pc.count('pause'), 1)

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

    def test_a_film_that_ends_on_the_tv_in_the_middle_keeps_its_place(self):
        """2026-12-31: the film was ended after four minutes and the PC stood where it had been before the send."""
        for position, kept in ((1200.0, [('seek', 1200.0)]), (6415.0, [])):      # and not at the end of the film
            turns = []

            def answer():
                turns.append(1)
                if len(turns) < 3:
                    return {'ok': True, 'position': position, 'total': 6420.0, 'device_state': 'playing'}
                return {'ok': True, 'ended': True, 'position': None, 'total': None, 'device_state': 'ended'}
            sent, pc, home, log, opened = self.run_session([lambda page, home: None], state=answer)
            self.assertEqual([c for c in pc if isinstance(c, tuple)], kept, log)

    def test_a_tv_that_says_loading_while_it_takes_the_film_keeps_its_place(self):
        """2026-12-31, web film: half an hour was watched and the PC kept 0:04."""
        began, turns = time.monotonic(), []
        taken = lambda: {'bytes': int(5000 + 1000 * (time.monotonic() - began)), 'requests': 1, 'last': 0, 'errors': 0, 'need': 100.0, 'length': 6800}

        def answer():
            turns.append(1)
            return {'ok': True, 'position': 0.0 if len(turns) == 1 else 0.8, 'total': None, 'device_state': 'playing' if len(turns) == 1 else 'loading'}
        shown = []

        def press(page, home):
            def later():
                time.sleep(8)
                shown.append(dict(page.props))
                page.onClick(pt.END)
            threading.Thread(target=later).start()
        with mock.patch.object(airplay_relay, 'PATIENT', 1):
            sent, pc, home, log, opened = self.run_session([press], state=answer, stats=taken)
        places = [c[1] for c in pc if isinstance(c, tuple) and c[0] == 'seek']
        self.assertEqual(len(places), 1, (pc, log))
        self.assertGreater(places[0], 4)
        self.assertLess(places[0], 10)
        self.assertEqual(len([line for line in log if 'takes the film' in line]), 1)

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

    def live_session(self, address, last=pt.END):
        def press(page, home):
            time.sleep(4.5)      # long enough for two of the old false presses
            page.onClick(last)
        return self.run_session([press], live=address, state=lambda: {'ok': True, 'position': 30.0, 'total': 25.0, 'device_state': 'playing'})

    def test_a_live_channel_that_cannot_be_paused_here_never_pauses_the_tv(self):
        """ABC News Live, 2026-12-31: Kodi cannot pause a live channel, the page took "it plays here" for Play/Pause and sent the TV 17 of them in 34 s; then the TV ended the channel."""
        sent, pc, home, log, _ = self.live_session('https://tv.example/live/index.m3u8')
        self.assertNotIn('remote', [c for c, _ in sent])
        self.assertEqual(pc, ['pause', 'stop'])                                         # one picture and one sound: the TV reads the web address by itself
        self.assertFalse([line for line in log if 'Play/Pause' in line])
        self.assertIn('this PC cannot pause a live stream: stopped here, the TV goes on', log)

    def test_a_live_channel_from_the_web_is_stopped_without_freezing_kodi(self):
        """Player.stop() keeps Python locked for as long as Kodi waits for the channel's server: the shared stop (p2p_leave) comes first, and Player.stop() only when that one has nothing to stop."""
        asked = []
        with mock.patch.object(pt, '_leave_p2p', lambda: asked.append(1) or True):
            pc = self.live_session('https://tv.example/live/index.m3u8')[1]
        self.assertEqual((len(asked), 'stop' in pc), (1, False))

    def test_a_live_stream_the_tv_reads_through_this_pc_is_not_stopped_here(self):
        sent, pc, home, log, _ = self.live_session('http://127.0.0.1:5000/game/0.m3u8')
        self.assertNotIn('remote', [c for c, _ in sent])
        self.assertEqual(pc, ['pause'])

    def test_watch_on_this_pc_opens_the_live_channel_again_at_now(self):
        pc = self.live_session('https://tv.example/live/index.m3u8', last=pt.WATCH)[1]
        self.assertEqual(pc, ['pause', 'stop', 'play'])                                 # no jump to the seconds it was on the TV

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
        self.assertEqual(source.count('begin=place'), 3)                               # converted, a file, a relayed link; a live link has none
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


class StartPlace(unittest.TestCase):
    """A Roku TV asked for 3:23 began at 0:00 (2026-12-31). A TV that does so is remembered, and from then on the stream itself begins where this PC is."""
    def send(self, front, answers=None, made=True, here=200.0, kind='file', web=False, during=None, model='DeviceModel.Gen4K', raw='', url=None):
        """One send through the card to the TV 'tv'. Returns (what the TV was told to start, what the page got, log, the maker)."""
        folder = tempfile.mkdtemp()
        if front:
            pt.remember_front(folder, 'tv')
        told, page, log = [], {}, []
        answers = list(answers or [])

        class Helper(object):
            ready = {}

            def __init__(self, *args, **more):
                pass

            def start(self):
                return True

            def stop(self):
                pass

            def call(self, request, wait=60):
                if request['cmd'] == 'scan':
                    return {'ok': True, 'devices': [{'id': 'tv', 'name': 'Bedroom', 'model': model, 'raw': raw}]}
                told.append((request['url'], request['position'], request['link'], request['length']))
                return answers.pop(0) if answers else {'ok': True}

        class Card(object):
            def __init__(self, *args):
                self.gone = threading.Event()

            def setProperty(self, key, value):
                if (key, value) == ('pt.state', 'choose'):
                    threading.Timer(0.1, lambda: self.onClick(pt.ROWS[0])).start()
                if (key, value) == ('pt.state', 'error'):
                    threading.Timer(0.1, lambda: self.onAction(types.SimpleNamespace(getId=lambda: 92))).start()

            def setFocusId(self, ident):
                pass

            def getFocusId(self):
                return 0

            def getControl(self, ident):
                return types.SimpleNamespace(setPosition=lambda *a: None, setHeight=lambda *a: None)

            def doModal(self):
                self.gone.wait(10)

            def close(self):
                self.gone.set()

        class Maker(object):
            offset, h264, stopped = 0.0, False, 0

            def __init__(self):
                self.cancelled = threading.Event()

            def start(self):
                self.offset = 196.0
                return 'http://pc/index.m3u8' if made else None

            def stop(self):
                self.stopped += 1
        maker, asked = Maker(), []
        addon = types.SimpleNamespace(getAddonInfo=lambda what: folder)
        modules = {'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, sleep=lambda ms: None), 'xbmcgui': types.SimpleNamespace(WindowXMLDialog=Card), 'xbmcaddon': types.SimpleNamespace(Addon=lambda name: addon),
                   'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: folder), 'airplay_client': types.SimpleNamespace(Helper=Helper)}

        def now_page(helper, device, name, poster, facts, tint, skin_path, log, local, stats, kind, stamp, game, offset, at, *more):
            page.update(kind=kind, stats=stats, offset=offset, at=at)
            if during:
                during(*more[1:7])
        with mock.patch.dict(sys.modules, modules), mock.patch.object(pt, 'now_page', now_page):
            pt.run(url or 'http://pc/film.mp4', 'Fall', log=log.append, length=6000, kind=kind, web=web, stats='old', begin=lambda: here, from_here=lambda: asked.append(1) or maker)
        return told, page, ' | '.join(log), maker, len(asked)

    def test_a_tv_that_takes_the_place_gets_the_film_itself(self):
        told, page, log, maker, asked = self.send(front=False)
        self.assertEqual((told, asked), ([('http://pc/film.mp4', 200.0, False, 6000)], 0))
        self.assertEqual((page['kind'], page['offset'], page['at']), ('file', 0.0, 200.0))

    def test_a_tv_that_starts_at_the_front_gets_a_stream_that_begins_there(self):
        for web in (False, True):
            told, page, log, maker, asked = self.send(front=True, web=web)
            self.assertEqual(told, [('http://pc/index.m3u8', 0.0, False, 5804.0)])      # never a web link: the stream lies on this PC
            self.assertEqual((page['kind'], page['stats'], page['offset'], page['at']), ('convert', None, 196.0, 0.0))

    def test_a_tv_nobody_knows_gets_the_stream_with_its_first_send(self):
        """Tester, 2026-12-31: the first send from 5:33 showed the beginning, "next time" it was right. A Roku TV's model is only "Unknown" here."""
        for model in ('DeviceModel.Unknown', '', 'x'):
            told, page, log, maker, asked = self.send(front=False, model=model)
            self.assertEqual(told, [('http://pc/index.m3u8', 0.0, False, 5804.0)])
            self.assertEqual((page['kind'], page['offset'], page['at']), ('convert', 196.0, 0.0))
        self.assertEqual(self.send(front=False, model='DeviceModel.Unknown', raw='AppleTV99,1')[0][0][0], 'http://pc/film.mp4')      # an Apple TV newer than this app
        self.assertEqual(self.send(front=False, model='', here=15.0)[0][0][:2], ('http://pc/film.mp4', 15.0))                        # so near the front that it does not matter
        told, page, log, maker, asked = self.send(front=False, model='', answers=[{'ok': False, 'error': 'PlaybackError'}])
        self.assertEqual(told[1][:2], ('http://pc/film.mp4', 200.0))      # it is told the place again: nobody knows that it does not go there

    def test_a_film_made_ahead_begins_at_the_place_on_a_tv_nobody_knows(self):
        """Tester's log, 2026-12-31 11:14:54: an MKV film is made for the TV while the TVs are searched. Its first send showed the beginning for two seconds and came 9 s late."""
        class Ahead(object):
            offset, h264, seekable = 0.0, False, True

            def __init__(self, seekable=True):
                self.seekable, self.cancelled = seekable, threading.Event()

            def early(self):
                return True

            def start(self):
                return 'http://pc/index.m3u8'

            def begin_there(self):
                self.offset = 196.0 if self.seekable else 0.0

            def asks_front(self, at):
                return False
        for model in ('DeviceModel.Unknown', ''):
            told, page, log, maker, asked = self.send(front=False, model=model, kind='convert', url=Ahead().start)
            self.assertEqual((told, asked), ([('http://pc/index.m3u8', 0.0, False, 5804.0)], 0))      # the stream that is there already, no second one
            self.assertEqual((page['kind'], page['offset'], page['at']), ('convert', 196.0, 0.0))
            self.assertIn('nobody knows yet where this TV starts a film', log)
        whole = ('http://pc/index.m3u8', 200.0, False, 6000)
        self.assertEqual(self.send(front=False, model='', raw='AppleTV99,1', kind='convert', url=Ahead().start)[0], [whole])      # starts where it is told to
        told, page, log, maker, asked = self.send(front=False, model='', kind='convert', url=Ahead(seekable=False).start)
        self.assertEqual(told, [whole])                                                                                          # this list cannot begin later: it is told the place
        self.assertNotIn('nobody knows yet', log)

    def test_the_page_can_have_a_stream_made_for_a_tv_that_got_the_film(self):
        got = []
        during = lambda whole_again, resend, settled, can_begin, asks_front, remade: got.append(remade())
        maker = self.send(front=False, during=during)[3]
        self.assertEqual((got[0], maker.link), (maker, 'http://pc/index.m3u8'))
        maker = self.send(front=False, during=during, made=False)[3]
        self.assertEqual((got[1], maker.stopped), (None, 1))
        self.assertEqual(self.send(front=False, model='', during=during, made=False)[4], 1)      # tried at the pick already: not again
        self.assertIsNone(got[2])

    def test_from_the_start_of_the_film_nothing_changes(self):
        told, page, log, maker, asked = self.send(front=True, here=2.0)
        self.assertEqual((told[0][0], asked), ('http://pc/film.mp4', 0))

    def test_the_page_sends_the_film_again_from_where_the_tv_is(self):
        """Subtitles (boards airplay-02): another stream of the film from the TV's second on, and back to the film itself."""
        got = []

        def during(whole_again, resend, settled, can_begin, asks_front, remade):
            self.assertFalse(can_begin() or asks_front(2000.0))      # the film itself was sent
            again = types.SimpleNamespace(link='http://pc/subs.m3u8', offset=0.0, begin_there=lambda: setattr(again, 'offset', 1996.0))
            got.append(whole_again(lambda: 2000.0))
            got.append(resend(again, lambda: 2000.0))
            got.append(resend(None, lambda: 2100.0))
        told = self.send(front=False, during=during)[0]
        self.assertEqual(told[1:], [('http://pc/subs.m3u8', 2000.0, False, 6000), ('http://pc/film.mp4', 2100.0, False, 6000)])
        self.assertEqual((got[0], [(x[0]['ok'], x[1], x[2]) for x in got[1:]]), (True, [(True, 0.0, 2000.0), (True, 0.0, 2100.0)]))
        del got[:]
        told, page, log, maker, asked = self.send(front=True, during=during)
        self.assertEqual(told[1], ('http://pc/subs.m3u8', 0.0, False, 4004.0))      # this TV starts at the front: the stream begins at the place, and the film itself cannot
        self.assertEqual((got[0], got[1][1:]), (False, (1996.0, 0.0)))

    def test_when_no_stream_comes_the_film_goes_as_before(self):
        told, page, log, maker, asked = self.send(front=True, made=False)
        self.assertEqual([x[0] for x in told], ['http://pc/film.mp4'])
        self.assertEqual((page['kind'], page['stats'], page['offset'], maker.stopped), ('file', 'old', 0.0, 1))
        self.assertIn('no stream from here: the film is sent as it is and starts at the front', log)

    def test_when_the_tv_does_not_start_the_stream_the_film_goes_as_before(self):
        told, page, log, maker, asked = self.send(front=True, answers=[{'ok': False, 'error': 'PlaybackError'}])
        self.assertEqual([x[0] for x in told], ['http://pc/index.m3u8', 'http://pc/film.mp4'])
        self.assertEqual((page['kind'], page['offset']), ('file', 0.0))
        self.assertIn('the stream from here did not start (PlaybackError): the film is sent as it is', log)

    def test_the_list_begins_with_the_piece_this_pc_is_at(self):
        text = st.exact_playlist(600, 4, '.ts', 75)
        self.assertEqual((st.listed(text)[0], len(st.listed(text)), '#EXT-X-MEDIA-SEQUENCE:75\n' in text), ('seg00075.ts', 75, True))
        self.assertEqual(st.listed(st.exact_playlist(600, 4, '.ts'))[0], 'seg00000.ts')
        folder = tempfile.mkdtemp()
        maker = st.StreamConverter('x.mkv', 'ffmpeg', folder=folder)
        self.addCleanup(maker.stop)
        maker.seekable, maker.segment, maker.run_from, maker.duration, maker.done = True, 4, 75, 600.0, {'seg%05d.ts' % n for n in range(75, 82)}
        for here, first in ((301.0, 75), (311.0, 77), (331.0, 79)):      # while TVs are searched this PC plays on; the list begins with a piece that has two more after it
            maker.place = lambda: here
            maker.begin_there()
            self.assertEqual((maker.first, maker.offset), (first, first * 4.0))
        maker.run_from, maker.place = 0, lambda: 311.0      # the TV asked for piece 0 first, so the stream was made from the front: what was made here before that is still there
        maker.begin_there()
        self.assertEqual((maker.first, maker.offset), (77, 308.0))
        copied = st.StreamConverter('x.mkv', 'ffmpeg', folder=folder)
        copied.offset = 300.0
        copied.begin_there()
        self.assertEqual(copied.offset, 300.0)                            # a copied picture begins there by itself

    def test_what_the_tv_asks_for_shows_that_it_loads_the_front(self):
        maker = st.StreamConverter('x.mkv', 'ffmpeg', folder=tempfile.mkdtemp())
        self.addCleanup(maker.stop)
        maker.seekable, maker.segment = True, 4
        self.assertFalse(maker.asks_front(154.0))                          # nothing asked yet
        for asked, front in (([0], False), ([0, 1], True), ([0, 38, 1], False), ([38, 39], False), ([0, 37, 1], False), (list(range(12)), True)):
            maker.activity = st.Activity()
            for name in ['index.m3u8'] + ['seg%05d.ts' % n for n in asked]:
                maker.activity.asked(name)
            self.assertEqual(maker.asks_front(154.0), front, asked)
        self.assertFalse(maker.asks_front(12.0))                           # so near the front that it does not matter
        maker.first = 38
        self.assertFalse(maker.asks_front(154.0))                          # its list begins at the place already

    def test_who_knows_whether_the_tv_asked(self):
        maker = st.StreamConverter('x.mkv', 'ffmpeg', folder=tempfile.mkdtemp())
        self.addCleanup(maker.stop)
        self.assertIsNone(pt.tv_asked(maker))                              # nothing served yet
        maker.server, maker.activity = types.SimpleNamespace(shutdown=lambda: None, server_close=lambda: None), st.Activity()
        self.assertEqual(pt.tv_asked(maker), 0)
        maker.activity.asked('index.m3u8')
        self.assertEqual(pt.tv_asked(maker), 1)
        self.assertEqual(pt.tv_asked(types.SimpleNamespace(server=1, requests=3)), 3)      # the relay
        self.assertIsNone(pt.tv_asked(None))                               # the TV reads the web itself
        import airplay_spike
        import urllib.request
        path = os.path.join(tempfile.mkdtemp(), 'a.mp4')
        with open(path, 'wb') as handle:
            handle.write(b'x' * 100)
        with mock.patch.object(airplay_spike, 'local_address', lambda: '127.0.0.1'):
            server, url = airplay_spike.serve_file(path)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertEqual(pt.tv_asked(None, server), 0)
        urllib.request.urlopen(url, timeout=5).read()
        self.assertTrue(pt.tv_asked(None, server))

    def test_a_tv_that_could_not_be_moved_is_remembered(self):
        for error, noted in (('SeekRefused', 1), ('NotPlaying', 0)):
            del pt.BEGAN_AT_FRONT[:]
            pt.note_front({'ok': False, 'error': error})
            self.assertEqual(len(pt.BEGAN_AT_FRONT), noted)
        folder = tempfile.mkdtemp()
        pt.remember_front(folder, 'a')
        pt.remember_front(folder, 'b')
        self.assertEqual(pt._h264_ids(folder, pt.PLACE_FILE), ['a', 'b'])
        self.assertEqual(pt._h264_ids(folder), [])


if __name__ == '__main__':
    unittest.main()

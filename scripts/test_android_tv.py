"""Play on TV on Android never fails without a word: made-up receivers on this PC (Roku, smart TV, Chromecast) that take the link and then play, fail, stand still or say nothing.
The app's own send code runs, with Android's text swaps, against real sockets on 127.0.0.1. No real TV is asked."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.server
import importlib.util
import json
import shutil
import socket
import struct
import sys
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(ROOT / 'scripts'))
import android_payload as payload  # noqa: E402

FILM = 'https://debrid.example/film.mkv'
TITLE = 'Tom & Jerry <ü>'
OLD = 'https://debrid.example/yesterday.mkv'


class Clock:
    """Time that only passes while the app waits."""
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


class Phone:
    """Kodi's player, dialogs and windows, as far as Play on TV uses them."""
    def __init__(self, clock, paused=False, answer=False, during=None):
        self.clock, self.paused, self.answer, self.during = clock, paused, answer, during
        self.file, self.said, self.asked, self.notes, self.log_lines = FILM, [], [], [], []
        phone = self
        self.xbmc = types.ModuleType('xbmc')
        self.xbmc.LOGINFO, self.xbmc.LOGWARNING = 1, 2
        self.xbmc.log = lambda text, level=1: phone.log_lines.append(text)
        self.xbmc.getCondVisibility = lambda text: text == 'Player.Paused' and phone.paused
        self.xbmc.Player = lambda: phone
        self.xbmc.Monitor = lambda: types.SimpleNamespace(waitForAbort=phone.wait)
        self.xbmcgui = types.ModuleType('xbmcgui')
        self.xbmcgui.Window = lambda number: types.SimpleNamespace(getProperty=lambda name: '', setProperty=lambda *a: None, clearProperty=lambda name: None)

    def wait(self, seconds):
        self.clock.now += seconds
        if self.during:
            self.during(self)
        return False

    def getTime(self):
        return 60.0

    def isPlayingVideo(self):
        return bool(self.file)

    def getPlayingFile(self):
        return self.file

    def pause(self):
        self.paused = not self.paused

    def stop(self):
        self.file = ''

    def notification(self, *args):
        self.notes.append(args[1])

    def ok(self, title, text):
        self.said.append((text, self.file, self.paused))         # what the phone did when the message came up

    def yesno(self, title, text):
        self.asked.append(text)
        return self.answer


class Box(http.server.BaseHTTPRequestHandler):
    """A Roku or smart TV: takes every link, then answers from the server's list, the last one again and again."""
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        self.send_response(code)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def state(self):
        self.server.reads += 1
        told = self.server.before if not self.server.got else self.server.states.pop(0) if len(self.server.states) > 1 else self.server.states[0]
        return self.reply(b'', 404) if told is None else self.reply(told.encode())

    def do_GET(self):
        return self.state() if self.path == '/query/media-player' else self.reply(b'', 404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
        if 'GetTransportInfo' in body:
            return self.state()
        self.server.got.append(self.path if not body else body)
        given = urllib.parse.parse_qs(self.path.partition('?')[2]).get('videoSubs')
        if given and self.server.reader:
            self.server.reader(given[0])
        self.reply(b'', getattr(self.server, 'code', 200))


def roku(state, error='false', app='782875', at=None):
    return '<player error="%s" state="%s"><plugin id="%s"/>%s</player>' % (error, state, app, '' if at is None else '<position>%d ms</position>' % at)


def dlna(state, status='OK'):
    return '<s:Envelope><CurrentTransportState>%s</CurrentTransportState><CurrentTransportStatus>%s</CurrentTransportStatus></s:Envelope>' % (state, status)


class PlayOnTV(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The two cast files with Android's own swaps, and nothing else of the app: the whole copy takes far longer to make."""
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        for name in ('cast.py', 'resources/lib/cast.py'):
            text = (BOOT / name).read_text(encoding='utf-8')
            for old, new in payload.WORDS + payload.AIRPLAY_WORDS:
                text = text.replace(old, new)
            for where, old, new in payload.TV + payload.LOCKS:
                if where == name:
                    assert text.count(old) == 1, (name, old)
                    text = text.replace(old, new)
            target = Path(temp.name) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8')
        for name in ('android_tv.py', 'android_subs.py'):
            shutil.copy2(ROOT / 'migration/android/bootstrap' / name, Path(temp.name) / 'resources/lib')
        for name in ('send_log.py', 'cast_ready.py', 'tv_subtitle.py', 'subtitle_match.py', 'subtitle_format.py', 'speech_check.py'):
            shutil.copy2(BOOT / 'resources/lib' / name, Path(temp.name) / 'resources/lib')
        cls.folder = Path(temp.name)

    def setUp(self):
        self.clock = Clock()
        noted = self.noted = []
        self.lines = []
        stubs = {'airplay': types.ModuleType('airplay'), 'airplay_flow': types.ModuleType('airplay_flow'), 'notices': types.SimpleNamespace(note=lambda kind, title, text='': noted.append((kind, title))),
                 'diagnostics': types.SimpleNamespace(log_exception=lambda *a, **k: None, event=lambda write, part, name, **k: self.lines.append(k) if (part, name) == ('tv', 'send') else None),
                 'p2p_leave': types.SimpleNamespace(first=lambda xbmc: False), 'reimagined_words': types.SimpleNamespace(t=lambda text: text)}
        kept = {name: sys.modules.get(name) for name in (*stubs, 'cast', 'android_tv', 'android_subs', 'subtitle_format', 'speech_check', 'send_log', 'cast_ready', 'tv_subtitle', 'subtitle_match', 'xbmc', 'xbmcgui', 'xbmcvfs', 'cast_page')}
        self.addCleanup(lambda: [sys.modules.pop(n, None) if m is None else sys.modules.__setitem__(n, m) for n, m in kept.items()])
        for name in kept:
            sys.modules.pop(name, None)
        sys.modules.update(stubs)
        path = list(sys.path)
        self.addCleanup(lambda: sys.path.__setitem__(slice(None), path))
        sys.path.insert(0, str(self.folder / 'resources/lib'))
        import cast
        import android_tv
        self.cast, self.tv = cast, android_tv
        android_tv.time = self.clock
        import android_subs
        self.subs = android_subs
        android_subs.time = self.clock
        self.addCleanup(android_subs.close)
        cast.phone_address, cast.home_address = lambda: '127.0.0.1', lambda address: address == '127.0.0.1'
        spec = importlib.util.spec_from_file_location('airplay_real', BOOT / 'resources/lib/airplay.py')
        real = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(real)
        stubs['airplay'].send_subtitles = real.send_subtitles          # the app's own choice of the subtitle, as for AirPlay
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        sys.modules['xbmcvfs'] = types.SimpleNamespace(translatePath=lambda path: str(Path(self.home.name) / path.split('://', 1)[1]))
        self.fetched = []
        self.page = types.ModuleType('cast_page')
        self.page.__file__ = str(self.folder / 'cast.py')
        exec(compile((self.folder / 'cast.py').read_text(encoding='utf-8'), self.page.__file__, 'exec'), self.page.__dict__)

    code = 200          # what a made-up Roku or smart TV answers when it gets the link
    playing = FILM      # what Kodi plays, with its headers
    ready = None        # a phone made beforehand
    reads = True        # whether a made-up TV fetches the subtitle it is told about

    def reader(self, link):
        if self.reads:
            with urllib.request.urlopen(link, timeout=5) as answer:
                self.fetched.append((link, answer.headers, answer.read().decode('utf-8')))

    def send(self, tv, phone):
        sys.modules['xbmc'], sys.modules['xbmcgui'] = phone.xbmc, phone.xbmcgui
        self.page.send(phone.xbmc, phone, phone, None, tv, self.playing.split('|')[0], TITLE, False, self.playing)
        return phone

    def box(self, kind, states, before, **phone):
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Box)
        server.states, server.before, server.got, server.reads = list(states), before, [], 0
        server.code, server.reader = self.code, self.reader
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.cast.PORT = server.server_port
        tv = {'kind': kind, 'host': '127.0.0.1', 'name': 'TV', 'control': 'http://127.0.0.1:%d/control' % server.server_port}
        self.clock.now = 0.0
        self.server = server
        return self.send(tv, self.ready or Phone(self.clock, **phone))

    def plays_on_tv(self, phone, asked=0):
        self.assertEqual((phone.file, phone.said, len(phone.asked)), ('', [], asked))
        self.assertEqual(self.noted[-1], ('info', 'Sent to TV'))

    def back_on_phone(self, phone, paused=False, asked=0):
        """One clear message, and the same video goes on here as it was."""
        self.assertEqual(phone.said, [('TV: ' + self.tv.NOT_STARTED, FILM, paused)])
        self.assertEqual((phone.file, phone.paused, len(phone.asked)), (FILM, paused, asked))
        self.assertEqual(self.noted[-1], ('problem', "Play on TV couldn't start"))

    def test_a_tv_that_plays(self):
        self.plays_on_tv(self.box('roku', [roku('close'), roku('startup'), roku('buffer'), roku('play')], roku('close')))
        self.plays_on_tv(self.box('dlna', [dlna('STOPPED'), dlna('TRANSITIONING'), dlna('PLAYING')], dlna('NO_MEDIA_PRESENT')))
        self.assertFalse([one for one in self.server.got if 'u:Stop' in one][1:])          # only the Stop before the link

    def cards(self, *press):
        """The app's own card in place of Kodi's box (Sir, 2027-01-01). -> the cards shown; each is answered with the next of `press`, then with 'watch'."""
        shown, press = [], list(press)

        class UI:
            def __init__(self, *args):
                pass

            def ask(self, props, monitor):
                shown.append((props['title'], props['sub'], props['text'], props['b1.action']))
                return press.pop(0) if press else 'watch'

            def close(self):
                pass
        spec = importlib.util.spec_from_file_location('airplay_flow', BOOT / 'resources/lib/airplay_flow.py')
        sys.modules['airplay_flow'] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules['airplay_flow'])
        self.page.FlowUI = UI
        return shown

    def test_a_tv_that_never_starts_shows_the_apps_own_card(self):
        shown = self.cards('retry')
        phone = self.box('roku', [roku('buffer'), roku('close', 'true')], roku('close'))
        card = ("Play on TV couldn't start", TITLE, self.tv.NOT_STARTED, 'retry')
        self.assertEqual((shown, phone.said, phone.file, phone.paused), ([card, card], [], FILM, False))
        self.assertEqual(len([one for one in self.server.got if one.startswith('/launch/')]), 2)      # Try again sent it once more

    def test_a_video_no_tv_can_open_shows_the_apps_own_card(self):
        """Said before a TV is chosen: the card has OK only, and the film plays on."""
        for playing, refused, words in (('http://127.0.0.1:5000/film.mkv', '', self.tv.PHONE_ONLY), (FILM, self.tv.SITE_ONLY, self.tv.SITE_ONLY)):
            with self.subTest(words=words):
                shown, phone = self.cards(), Phone(self.clock)
                phone.file = playing
                phone.xbmc.getInfoLabel = lambda label: TITLE if label == 'VideoPlayer.Title' else ''
                phone.xbmcgui.Dialog = lambda: phone
                self.tv.refused = lambda *a: refused
                with mock.patch.dict(sys.modules, {'xbmc': phone.xbmc, 'xbmcgui': phone.xbmcgui, 'xbmcaddon': types.SimpleNamespace(Addon=lambda name: None),
                                                   'remote_media': types.SimpleNamespace(original=lambda link, home: link)}):
                    self.page.run_owned()
                self.assertEqual((shown, phone.said, phone.file, phone.paused), ([('Play on TV', TITLE, words, 'watch')], [], playing, False))

    def test_a_roku_whose_channel_starts_too_late_for_the_launch(self):
        """Sir's phone, 2027-01-01: the launch ran out of time, the film came on, and the phone said "no player" and played on."""
        send = self.cast.http_post

        def late(link, timeout=5):
            send(link, timeout)
            raise TimeoutError('timed out')
        self.cast.http_post = late
        self.addCleanup(setattr, self.cast, 'http_post', send)
        phone = self.box('roku', [roku('startup'), roku('buffer'), roku('play')], roku('close'))
        self.plays_on_tv(phone)
        self.assertEqual(len(self.server.got), 1)
        self.line(way='roku', outcome='playing', reason='')
        self.assertIn('Kodi iOS Play on TV: Roku, asked: it plays (startup)', phone.log_lines)

    def test_a_tv_that_never_starts(self):
        for kind, never, before in (('roku', roku('close'), roku('close')), ('roku', roku('buffer'), roku('close')), ('roku', roku('play', app='12'), roku('play', app='12')),
                                    ('dlna', dlna('STOPPED'), dlna('STOPPED')), ('dlna', dlna('TRANSITIONING'), dlna('STOPPED'))):
            with self.subTest(kind=kind, never=never):
                self.back_on_phone(self.box(kind, [never], before))
                self.assertGreaterEqual(self.clock.now, 45)
        self.assertIn('u:Stop', self.server.got[-1])       # it must not start later by itself

    def test_a_roku_still_loading_is_closed_but_another_app_is_left_alone(self):
        self.box('roku', [roku('buffer')], roku('close'))
        self.assertEqual(self.server.got[-1], '/keypress/Home')
        self.box('roku', [roku('play', app='12')], roku('play', app='12'))
        self.assertNotIn('/keypress/Home', self.server.got)

    def test_a_tv_that_fails_is_told_at_once(self):
        for kind, states, before in (('roku', [roku('buffer'), roku('close', 'true')], roku('close')), ('roku', [roku('startup'), roku('close')], roku('close')),
                                     ('dlna', [dlna('TRANSITIONING'), dlna('STOPPED', 'ERROR_OCCURRED')], dlna('STOPPED')), ('dlna', [dlna('PLAYING'), dlna('STOPPED')], dlna('STOPPED'))):
            with self.subTest(states=states):
                self.back_on_phone(self.box(kind, states, before))
                self.assertLess(self.clock.now, 10)

    def test_a_video_the_person_had_paused_stays_paused(self):
        self.back_on_phone(self.box('roku', [roku('close', 'true')], roku('close'), paused=True), paused=True)

    def test_a_tv_that_says_nothing_is_asked_about(self):
        for kind in ('roku', 'dlna'):
            self.plays_on_tv(self.box(kind, [None], None, answer=True), asked=1)
            self.back_on_phone(self.box(kind, [None], None, answer=False), asked=1)
            self.assertLess(self.clock.now, 15)

    def test_what_was_on_the_tv_before_is_not_our_video(self):
        still = roku('play', at=900000)
        phone = self.box('roku', [still], still, answer=False)
        self.back_on_phone(phone, asked=1)                                                    # yesterday's film goes on: not taken for ours
        self.plays_on_tv(self.box('roku', [still, roku('play', at=1000)], still))             # ours began
        failed = roku('close', 'true')
        self.plays_on_tv(self.box('roku', [failed, roku('buffer'), roku('play')], failed))    # the last try's error still stood there

    def test_somebody_who_goes_on_by_themselves_is_left_alone(self):
        def other(phone):
            phone.file, phone.paused = 'https://debrid.example/other.mkv', False
        phone = self.box('roku', [roku('buffer')], roku('close'), during=other)
        self.assertEqual((phone.file, phone.said, phone.paused), ('https://debrid.example/other.mkv', [], False))

    def chromecast(self, messages, **phone):
        """A Chromecast with its own frames over a socket: opens its player, gets our LOAD, then says `messages`."""
        ours, theirs = socket.socketpair()
        ours.settimeout(5)
        theirs.settimeout(5)
        cast, got = self.cast, []

        def read():
            head = cast._recv(theirs, 4)
            return cast.cast_parse(cast._recv(theirs, struct.unpack('>I', head)[0]))[1]

        def tell(message):
            theirs.sendall(cast.cast_frame('receiver-0', 'sender-0', 'x', message))

        def run():
            try:
                while True:
                    asked = read()
                    got.append(asked)
                    if asked['type'] == 'LAUNCH':
                        tell({'type': 'RECEIVER_STATUS', 'status': {'applications': [{'appId': cast.MEDIA_RECEIVER, 'transportId': 't', 'sessionId': 's'}]}})
                    if asked['type'] == 'LOAD':
                        for track in asked['media'].get('tracks', []):
                            self.reader(track['trackContentId'])
                        for message in messages:
                            tell(message)
            except (OSError, ConnectionError):
                pass
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        cast._cast_socket = lambda host: ours
        phone = self.send({'kind': 'chromecast', 'host': '127.0.0.1', 'name': 'TV'}, self.ready or Phone(self.clock, **phone))
        thread.join(5)
        theirs.close()
        self.got = got
        return phone

    @staticmethod
    def media(state, reason=None, url=FILM, session=7, request=0):
        status = {'mediaSessionId': session, 'playerState': state, **({'idleReason': reason} if reason else {}), **({'media': {'contentId': url}} if url else {})}
        return {'type': 'MEDIA_STATUS', 'requestId': request, 'status': [status]}

    def test_a_chromecast_that_plays(self):
        media = self.media
        for messages in ([media('BUFFERING'), {'type': 'PING'}, media('PLAYING', url=None)], [media('IDLE'), media('PLAYING')],
                         [media('PLAYING', url=OLD, session=3), media('IDLE', 'INTERRUPTED', url=OLD, session=3), media('IDLE', 'ERROR', url=None, session=3), media('PLAYING')],
                         [media('PLAYING', url='https://cdn.example/moved.mkv', request=2)]):
            self.plays_on_tv(self.chromecast(messages))
            self.assertNotIn('STOP', [one['type'] for one in self.got])

    def test_a_chromecast_that_fails(self):
        media = self.media
        for messages in ([media('IDLE', 'ERROR')], [media('BUFFERING'), media('IDLE', 'ERROR', url=None)], [{'type': 'LOAD_FAILED', 'requestId': 2}], [{'type': 'LAUNCH_ERROR'}],
                         [media('IDLE', 'CANCELLED')]):
            with self.subTest(messages=messages):
                self.back_on_phone(self.chromecast(messages))
                self.assertEqual(self.got[-1], {'type': 'STOP', 'requestId': 3, 'sessionId': 's'})
        self.back_on_phone(self.chromecast([media('IDLE', 'ERROR')], paused=True), paused=True)

    def test_a_chromecast_that_never_gets_past_loading(self):
        cast, real = self.cast, self.cast.time
        ticks = iter(range(0, 10 ** 6, 5))
        cast.time = types.SimpleNamespace(monotonic=lambda: next(ticks))
        self.addCleanup(setattr, cast, 'time', real)
        self.back_on_phone(self.chromecast([self.media('BUFFERING')] * 30))


    # The one line in the log (send_log.py), the same fields for every kind of TV.
    FIELDS = {'way', 'source', 'format', 'headers', 'sub', 'sub_sent', 'sub_why', 'outcome', 'reason', 'first_s'}

    def line(self, **expected):
        """Exactly one line for the send just made, with these fields, and nothing private in it."""
        self.assertEqual(len(self.lines), 1, self.lines)
        found = self.lines.pop()
        self.assertEqual(set(found), self.FIELDS)
        self.assertEqual({name: found[name] for name in expected}, expected)
        self.assertEqual(found['first_s'] is not None, found['outcome'] == 'playing')
        for private in ('debrid.example', 'film.', 'Tom', '127.0.0.1', 'Referer', 'TV'):
            self.assertNotIn(private, json.dumps(found, ensure_ascii=False))

    def test_every_send_writes_one_line(self):
        media = self.media
        self.box('roku', [roku('buffer'), roku('play')], roku('close'))
        self.line(way='roku', outcome='playing', reason='', source='web', format='MKV', headers=False)
        self.box('dlna', [dlna('PLAYING')], dlna('STOPPED'))
        self.line(way='dlna', outcome='playing', reason='')
        self.chromecast([media('PLAYING')])
        self.line(way='chromecast', outcome='playing', reason='')
        self.box('roku', [roku('close')], roku('close'))
        self.line(way='roku', outcome='failed', reason='not_started')
        self.box('dlna', [dlna('STOPPED', 'ERROR_OCCURRED')], dlna('STOPPED'))
        self.line(way='dlna', outcome='failed', reason='not_started')
        self.chromecast([media('IDLE', 'ERROR')])
        self.line(way='chromecast', outcome='failed', reason='not_started')
        for answer in (True, False):                                      # the person's word is not the TV's: the line stays unknown
            self.box('roku', [None], None, answer=answer)
            self.line(way='roku', outcome='unknown', reason='')

        def other(phone):
            phone.file = 'https://debrid.example/other.mkv'
        self.box('roku', [roku('buffer')], roku('close'), during=other)
        self.line(way='roku', outcome='aborted', reason='')

    def test_a_tv_that_refuses_the_link(self):
        """The phone plays on, one message says why, and nobody is asked whether it plays."""
        for code, words in ((403, 'Network access: Permissive'), (404, 'Media Assistant')):
            self.code = code
            phone = self.box('roku', [roku('close')], roku('close'))
            self.assertEqual((phone.file, phone.paused, len(phone.said), phone.asked), (FILM, False, 1, []))
            self.assertIn(words, phone.said[0][0])
            self.assertEqual(len(self.server.got), 3)                     # Media Assistant, then both ways of the old player
            self.line(way='roku', outcome='failed', reason='refused')
        self.code = 500
        phone = self.box('dlna', [dlna('STOPPED')], dlna('STOPPED'))
        self.assertEqual((phone.file, phone.paused, len(phone.said), phone.asked), (FILM, False, 1, []))
        self.line(way='dlna', outcome='failed', reason='refused')

    def test_a_tv_that_is_off(self):
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        self.cast.PORT = port

        def closed(host):
            raise ConnectionRefusedError('off')
        self.cast._cast_socket = closed
        for kind in ('roku', 'dlna', 'chromecast'):
            with self.subTest(kind=kind):
                phone = self.send({'kind': kind, 'host': '127.0.0.1', 'name': 'TV', 'control': 'http://127.0.0.1:%d/control' % port}, Phone(self.clock))
                self.assertEqual((phone.file, phone.paused, len(phone.said), phone.asked), (FILM, False, 1, []))
                self.line(way=kind, outcome='failed', reason='no_answer')

    def test_a_chromecast_that_hangs_up(self):
        self.cast._cast_socket = lambda host: types.SimpleNamespace(sendall=lambda data: None, recv=lambda size: b'', close=lambda: None)
        phone = self.send({'kind': 'chromecast', 'host': '127.0.0.1', 'name': 'TV'}, Phone(self.clock))
        self.assertEqual((phone.file, phone.paused, len(phone.said)), (FILM, False, 1))
        self.line(way='chromecast', outcome='failed', reason='no_answer')

    def test_what_each_tv_is_given(self):
        """The bare address without Kodi's headers, the title whole whatever is in it."""
        import urllib.parse
        import xml.etree.ElementTree as ET
        self.playing = FILM + '|Referer=https://debrid.example/'
        self.box('roku', [roku('play')], roku('close'))
        path, _, query = self.server.got[0].partition('?')
        asked = urllib.parse.parse_qs(query)
        self.assertEqual((path, asked['u'], asked['videoName'], asked['videoFormat'], asked['t']), ('/launch/782875', [FILM], [TITLE], ['mkv'], ['v']))
        self.line(way='roku', headers=True)
        self.box('dlna', [dlna('PLAYING')], dlna('STOPPED'))
        given = next(ET.fromstring(one.encode('utf-8')) for one in self.server.got if 'u:SetAVTransportURI' in one)
        said = {one.tag: one.text for one in given.iter()}
        self.assertEqual(said['CurrentURI'], FILM)
        about = {one.tag.split('}')[-1]: one.text for one in ET.fromstring(said['CurrentURIMetaData']).iter()}
        self.assertEqual((about['title'], about['res']), (TITLE, FILM))
        self.line(way='dlna', headers=True)
        self.chromecast([self.media('PLAYING')])
        load = next(one for one in self.got if one['type'] == 'LOAD')
        self.assertEqual((load['media']['contentId'], load['media']['metadata']['title'], load['currentTime']), (FILM, TITLE, 60.0))
        self.line(way='chromecast', headers=True)

    @unittest.expectedFailure
    def test_a_roku_starts_where_the_phone_was(self):
        """Today it starts at the beginning: the link says nothing about the place, and the channel Media Assistant has no field for it (2026-12-30)."""
        self.box('roku', [roku('play')], roku('close'))
        self.assertIn('60', self.server.got[0].partition('?')[2].replace('%', ' '))

    @unittest.expectedFailure
    def test_a_smart_tv_starts_where_the_phone_was(self):
        self.box('dlna', [dlna('PLAYING')], dlna('STOPPED'))
        self.assertTrue([one for one in self.server.got if 'u:Seek' in one])

    def test_ten_sends_in_a_row(self):
        """Again and again to the same kind of TV, each right after the one before was stopped."""
        for turn in range(10):
            self.plays_on_tv(self.box('roku', [roku('startup'), roku('play')], roku('play', at=5000) if turn else roku('close')))
            self.line(way='roku', outcome='playing')
            self.plays_on_tv(self.box('dlna', [dlna('TRANSITIONING'), dlna('PLAYING')], dlna('PLAYING') if turn else dlna('STOPPED')))
            self.line(way='dlna', outcome='playing')
            self.plays_on_tv(self.chromecast([self.media('BUFFERING'), self.media('PLAYING')]))
            self.line(way='chromecast', outcome='playing')

    SRT = '\ufeff1\r\n00:00:01,000 --> 00:00:02,500\r\n{\\an8}<font color="#fff">Grüße</font>, <i>Tom</i>\r\n\r\n2\r\n01:02:03,4 --> 01:02:05,000\r\nZwei\r\nZeilen\r\n'

    def subtitled(self, enabled=True, name='film (External)', text=SRT, file='film.de.srt', delay='0.000 s'):
        """A phone on which Kodi shows a subtitle: a file when Kodi calls it "(External)", else the video's own track."""
        phone = Phone(self.clock)
        folder = Path(self.home.name) / 'temp'
        folder.mkdir(exist_ok=True)
        if text and file:
            (folder / file).write_bytes(text.encode('utf-8'))

        def answer(asked):
            now = {'index': 0, 'language': 'ger', 'name': name}
            result = [{'playerid': 1, 'type': 'video'}] if json.loads(asked)['method'] == 'Player.GetActivePlayers' else {
                'subtitleenabled': enabled, 'currentsubtitle': now, 'subtitles': [now]}
            return json.dumps({'result': result})
        phone.xbmc.executeJSONRPC = answer
        phone.xbmc.getInfoLabel = lambda name: delay
        return phone

    def loaded(self):
        return next(one for one in self.got if one['type'] == 'LOAD')

    def gone(self, link):
        with self.assertRaises(OSError):
            urllib.request.urlopen(link, timeout=2)

    def test_a_roku_gets_the_chosen_file(self):
        self.ready = self.subtitled()
        self.plays_on_tv(self.box('roku', [roku('play')], roku('close')))
        (link, headers, text), = self.fetched
        self.assertRegex(link, r'^http://127\.0\.0\.1:\d+/[0-9a-f]{32}/subtitle\.srt$')
        self.assertEqual(text, '1\n00:00:01,000 --> 00:00:02,500\nGrüße, <i>Tom</i>\n\n2\n01:02:03,400 --> 01:02:05,000\nZwei\nZeilen\n')
        self.line(way='roku', sub='download', sub_sent=True, outcome='playing')
        self.assertNotIn(self.tv.LEFT_HERE, self.ready.notes)
        self.gone(link)

    def test_the_shift_set_in_kodi_goes_along(self):
        self.ready = self.subtitled(delay='1.500 s')
        self.box('roku', [roku('play')], roku('close'))
        self.assertIn('00:00:02,500 --> 00:00:04,000', self.fetched[0][2])

    def test_a_chromecast_gets_webvtt_when_the_films_server_allows_it(self):
        self.ready, self.subs.film_allows = self.subtitled(), lambda url: url == FILM
        self.plays_on_tv(self.chromecast([self.media('PLAYING')]))
        (link, headers, text), = self.fetched
        self.assertTrue(text.startswith('WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.500\nGrüße, <i>Tom</i>\n'))
        self.assertEqual((headers['Content-Type'], headers['Access-Control-Allow-Origin']), ('text/vtt; charset=utf-8', '*'))
        track, = self.loaded()['media']['tracks']
        self.assertEqual((track['trackContentId'], track['type'], track['language'], self.loaded()['activeTrackIds']), (link, 'TEXT', 'de', [track['trackId']]))
        self.line(way='chromecast', sub='download', sub_sent=True, outcome='playing')
        self.gone(link)

    def test_a_chromecast_gets_the_film_alone_when_its_server_does_not_allow_it(self):
        self.ready, self.subs.film_allows = self.subtitled(), lambda url: False
        self.plays_on_tv(self.chromecast([self.media('PLAYING')]))
        self.assertFalse({'tracks', 'activeTrackIds'} & (set(self.loaded()) | set(self.loaded()['media'])))
        self.line(way='chromecast', sub='download', sub_sent=False, outcome='playing')
        self.assertIn(self.tv.LEFT_HERE, self.ready.notes)

    def test_what_cannot_go_stays_here_and_the_person_is_told(self):
        """The film plays all the same. Off is off: nothing is sent and nothing said."""
        cases = (('own', {'name': 'German'}, True), ('off', {'enabled': False}, False), ('download', {'file': ''}, True), ('download', {'text': 'no times in here'}, True))
        for shown, how, told in cases:
            with self.subTest(shown=shown, how=how):
                for one in Path(self.home.name).glob('temp/*.srt'):
                    one.unlink()
                self.ready = self.subtitled(**how)
                self.plays_on_tv(self.box('roku', [roku('play')], roku('close')))
                self.assertNotIn('videoSubs', self.server.got[0])
                self.line(way='roku', sub=shown, sub_sent=False, outcome='playing')
                self.assertEqual(self.tv.LEFT_HERE in self.ready.notes, told)
        self.ready = self.subtitled()
        self.plays_on_tv(self.box('dlna', [dlna('PLAYING')], dlna('STOPPED')))
        self.assertFalse([one for one in self.server.got if 'subtitle' in one.lower()])
        self.line(way='dlna', sub='download', sub_sent=False, outcome='playing')

    def test_a_fault_in_the_subtitle_never_stops_the_film(self):
        def broken(*args):
            raise RuntimeError('x')
        self.ready, self.subs.File = self.subtitled(), broken
        self.plays_on_tv(self.box('roku', [roku('play')], roku('close')))
        self.assertNotIn('videoSubs', self.server.got[0])

    def test_a_fault_in_the_notice_or_the_log_line_never_stops_the_film(self):
        """Both come after the subtitle itself was dealt with. The page calls this before its own try, so an error there would end the send."""
        said = self.tv.LEFT_HERE
        self.addCleanup(setattr, self.tv, 'LEFT_HERE', said)
        del self.tv.LEFT_HERE
        self.ready = self.subtitled()
        self.plays_on_tv(self.box('dlna', [dlna('PLAYING')], dlna('STOPPED')))
        self.assertTrue(any('subtitle left out (AttributeError)' in line for line in self.ready.log_lines))
        self.assertIsNone(self.subs._now[0])

    def test_a_tv_that_never_reads_it_does_not_keep_it_open(self):
        self.ready, self.reads = self.subtitled(), False
        self.plays_on_tv(self.box('roku', [roku('play')], roku('close')))
        self.assertLess(self.clock.now, 25)
        self.gone(urllib.parse.parse_qs(self.server.got[0].partition('?')[2])['videoSubs'][0])
        self.assertTrue(any('never asked for' in line for line in self.ready.log_lines))

    def test_a_send_that_fails_closes_it_too(self):
        self.ready = self.subtitled()
        self.box('roku', [roku('close', error='true')], roku('close'))
        self.gone(self.fetched[0][0])

    def test_only_that_tv_and_only_that_address(self):
        mine = self.subs.File(b'x', '.srt', '127.0.0.1', '127.0.0.1')
        other = self.subs.File(b'x', '.srt', '127.0.0.1', '192.168.1.77')
        for file, link in ((mine, mine.url[:-1]), (mine, mine.url.replace(mine.path, '/')), (other, other.url)):
            with self.assertRaises(urllib.error.HTTPError) as said:
                urllib.request.urlopen(link, timeout=5)
            self.assertEqual((said.exception.code, said.exception.read()), (404, b''))
            self.assertEqual(file.read, 0)
        mine.close()
        other.close()

    def test_the_films_server_is_asked_on_every_step(self):
        class Film(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(302 if '/go' in self.path else 206)
                if '/go' in self.path:
                    self.send_header('Location', '/open')
                if 'open' in self.path:
                    self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Content-Length', '0')
                self.end_headers()
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Film)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = 'http://127.0.0.1:%d' % server.server_port
        self.assertEqual([self.subs.film_allows(base + path) for path in ('/open', '/shut', '/go-open', '/go')], [True, False, True, False])

    def test_webvtt_becomes_subrip(self):
        text = b'WEBVTT\n\nNOTE not a line\n\nSTYLE\n::cue { color: red }\n\na name\n00:01.5 --> 00:02.000 line:10%\n<c.yellow>Hi</c> <b>you</b>\n'
        self.assertEqual(self.subs.converted(text, '.srt'), b'1\n00:00:01,500 --> 00:00:02,000\nHi <b>you</b>\n')
        self.assertIsNone(self.subs.converted(b'WEBVTT\n\nNOTE nothing\n', '.srt'))

    def test_a_video_no_tv_can_open_leaves_a_line_too(self):
        import send_log
        phone = Phone(self.clock)
        self.tv.not_sent(phone.xbmc, 'http://127.0.0.1:5000/x.mkv', 'phone_only')
        self.line(way='', source='phone', outcome='failed', reason='phone_only')
        for playing, source, form in (('https://a.download.real-debrid.com/d/x.mp4', 'debrid', 'MP4'), ('https://notreal-debrid.com/x.avi', 'web', 'AVI'),
                                      ('/storage/emulated/0/x.mkv', 'file', 'MKV'), ('https://x.example/live.m3u8?k=1', 'web', 'HLS'),
                                      ('plugin://plugin.googledrive/?item_id=1', 'drive', ''), ('https://x.example/Secret.Name', 'web', '')):
            self.assertEqual((send_log.source_of(playing), send_log.format_of(playing)), (source, form), playing)
        self.assertEqual(send_log.source_of(FILM, live=True), 'live')


if __name__ == '__main__':
    unittest.main()

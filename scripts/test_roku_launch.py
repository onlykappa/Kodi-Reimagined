"""Sir's phone and Roku, 2027-01-01: Media Assistant was still starting when its launch ran out of time, the film came on, and the phone said that the Roku has no player.
A made-up Roku on this PC (127.0.0.1, real sockets); nothing is sent to a real TV."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.server
import importlib.util
import socket
import sys
import threading
import types
import unittest
import urllib.error
from unittest.mock import patch
import shared_files

BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
import airplay_flow  # noqa: E402
import cast  # noqa: E402

spec = importlib.util.spec_from_file_location('cast_controller_roku', BOOT / 'cast.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)

FILM = 'https://files.example/film.mkv'
HOME = '<active-app><app>Roku</app></active-app>'
OPEN = '<active-app><app id="782875" type="appl">Media Assistant</app></active-app>'
OTHER = '<active-app><app id="12" type="appl">Another</app></active-app>'
WITH = '<apps><app id="12">Another</app><app id="782875">Media Assistant</app></apps>'
WITHOUT = '<apps><app id="12">Another</app></apps>'


def player(state, app='782875', error='false'):
    return '<player error="%s" state="%s"><plugin id="%s"/></player>' % (error, state, app)


class Roku(http.server.BaseHTTPRequestHandler):
    """launch: what Media Assistant's launch answers: a code, 'late' (nothing until the phone has given up) or 'cut' (the connection ends). old: the code of both ways of "Play on Roku"."""
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        self.send_response(code)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        told = getattr(self.server, self.path.rsplit('/', 1)[1].replace('-', '_'), None)
        if isinstance(told, list):
            told = told.pop(0) if len(told) > 1 else told[0]
        self.reply(told.encode() if told else b'', 200 if told else 404)

    def do_POST(self):
        self.server.sent.append(self.path.split('?')[0])
        answer = self.server.launch if '/launch/782875' in self.path else self.server.old
        if answer == 'late':
            self.server.over.wait(10)
        elif answer != 'cut':
            self.reply(b'', answer)


class Launch(unittest.TestCase):
    def setUp(self):
        self.said, self.waits = [], []
        quiet = patch.object(cast, '_told', lambda way, answer: self.said.append((way, str(answer))))
        quiet.start()
        self.addCleanup(quiet.stop)

    def roku(self, launch, old=404, active_app=HOME, media_player=None, apps=WITH):
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Roku)
        server.daemon_threads, server.handle_error = True, lambda *_: None
        server.launch, server.old, server.active_app, server.media_player, server.apps = launch, old, active_app, media_player, apps
        server.sent, server.over = [], threading.Event()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for end in (server.server_close, server.shutdown, server.over.set):
            self.addCleanup(end)
        port = patch.object(cast, 'PORT', server.server_port)
        port.start()
        self.addCleanup(port.stop)
        self.server = server

    def play(self, way=None):
        return (way or cast.roku_play)('127.0.0.1', FILM, 'Film', lambda link: cast.http_post(link, .4), wait=lambda s: self.waits.append(s))

    def refused(self, way=None):
        with self.assertRaises(cast.TVRefused) as told:
            self.play(way)
        return str(told.exception), told.exception.reason_word

    def test_a_channel_that_starts_late_is_a_success_and_no_other_way_is_tried(self):
        for launch in ('late', 'cut'):
            for shows in ({'active_app': [HOME, HOME, OPEN]}, {'media_player': [player('close', '12'), player('startup')]}, {'active_app': '', 'media_player': player('buffer')}):
                with self.subTest(launch=launch, shows=shows):
                    self.said.clear()
                    self.roku(launch, **shows)
                    self.assertEqual(self.play(), 'media-assistant')
                    self.assertEqual(self.server.sent, ['/launch/782875'])
                    self.assertEqual(self.said[0], ('media-assistant', 'no answer in time'))
                    self.assertIn(self.said[-1][1], ('the channel is open', 'it plays (startup)', 'it plays (buffer)'))

    def test_a_channel_that_never_opens_is_not_called_missing(self):
        for shows in ({'active_app': HOME}, {'active_app': OTHER, 'media_player': player('play', '12')}, {'media_player': player('close', error='true')}):
            with self.subTest(shows=shows):
                self.waits.clear()
                self.roku('late', **shows)
                text, word = self.refused()
                self.assertEqual((text, word), ('The TV connected, but the video did not start.', 'not_started'))
                self.assertEqual(self.server.sent, ['/launch/782875'])
                self.assertEqual(len(self.waits), cast.ROKU_ASK)

    def test_a_roku_that_says_nothing_more(self):
        self.roku('late', active_app='', apps='')
        text, word = self.refused()
        self.assertIn('did not answer', text)
        self.assertEqual(word, 'no_answer')
        self.assertEqual(self.server.sent, ['/launch/782875'])

    def test_not_installed_only_when_the_roku_says_so(self):
        for launch, old, apps, missing in (('late', 404, WITHOUT, True), (404, 404, WITH, True), (500, 404, WITHOUT, True), (500, 404, WITH, False), (500, 404, '', False), (403, 403, WITHOUT, False)):
            with self.subTest(launch=launch, old=old, apps=apps):
                self.roku(launch, old, apps=apps)
                text, word = self.refused()
                self.assertEqual('has no player' in text, missing, text)
                self.assertEqual(word, 'refused')
        self.assertIn('Permissive', text)      # 403 keeps its own advice

    def test_the_old_ways_only_after_a_no(self):
        self.roku(404, 200)
        self.assertEqual(self.play(), 'input')
        self.assertEqual(self.server.sent, ['/launch/782875', '/input/15985'])
        self.assertEqual(self.said, [('media-assistant', '404'), ('play-on-roku input', 'accepted')])
        self.roku(200)
        self.assertEqual(self.play(), 'media-assistant')
        self.assertEqual(self.server.sent, ['/launch/782875'])

    def test_a_roku_that_is_off_is_not_waited_for(self):
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0))
            port = free.getsockname()[1]
        with patch.object(cast, 'PORT', port), patch.object(cast, 'http_post', lambda link, timeout: (_ for _ in ()).throw(urllib.error.URLError(ConnectionRefusedError()))):
            text, word = self.refused()
        self.assertIn('did not answer (ConnectionRefusedError)', text)
        self.assertEqual((word, self.waits), ('no_answer', []))

    def test_the_4k_copy_is_handed_over_the_same_way(self):
        self.roku('late', active_app=OPEN)
        self.play(cast.assistant_play)
        self.roku(404)
        with self.assertRaises(urllib.error.HTTPError):
            self.play(cast.assistant_play)


class Log(unittest.TestCase):
    def test_a_line_holds_words_only(self):
        lines = []
        with patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(log=lambda text, level: lines.append(text), LOGINFO=1)}), \
                self.assertRaises(cast.TVRefused):
            cast.roku_play('192.0.2.7', FILM, 'Secret Film', lambda link: (_ for _ in ()).throw(urllib.error.HTTPError(link, 404, 'no', {}, None)), get=lambda *a: b'')
        self.assertEqual(lines, ['Kodi iOS Play on TV: Roku, %s: 404' % way for way in ('media-assistant', 'play-on-roku input', 'play-on-roku launch')])


class Card(unittest.TestCase):
    """A failed send shows the app's own card, and Try again sends once more."""
    def send(self, errors, press=('watch',), opens=True):
        cards, boxes, tries, phone = [], [], [], [False]
        press = list(press)

        class UI:
            def __init__(self, *args):
                if not opens:
                    raise RuntimeError('no window')

            def ask(self, props, monitor):
                cards.append(props)
                return press.pop(0)

            def close(self):
                pass

        def play(*args):
            tries.append(phone[0])
            error = errors.pop(0) if errors else None
            if error:
                raise error
            return 'media-assistant'
        player = types.SimpleNamespace(getTime=lambda: 0, pause=lambda: phone.__setitem__(0, not phone[0]), stop=lambda: phone.__setitem__(0, 'stopped'), getTotalTime=lambda: 90)
        xbmc = types.SimpleNamespace(getCondVisibility=lambda _: phone[0] is True, log=lambda *a: None, LOGINFO=1, LOGWARNING=2, LOGERROR=3, Monitor=lambda: None)
        window = types.SimpleNamespace(getProperty=lambda k: '', setProperty=lambda *a: None, clearProperty=lambda k: None)
        with patch.object(controller, 'FlowUI', UI), patch.object(cast, 'roku_play', play), patch.object(cast, 'roku_model', return_value={}), patch.object(controller.notices, 'note'), \
                patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Window=lambda _: window), 'p2p_leave': types.SimpleNamespace(first=lambda _: False), 'airplay_flow': airplay_flow}):
            controller.send(xbmc, types.SimpleNamespace(ok=lambda title, text: boxes.append(text)), player, None, {'kind': 'roku', 'host': 'tv', 'name': 'Bedroom'}, FILM, 'Film', False)
        return cards, boxes, tries, phone[0]

    def test_a_refusal_and_any_other_error(self):
        for error, words in ((cast.TVRefused('The Roku answered 500.'), 'The Roku answered 500.'), (RuntimeError('x'), 'Bedroom did not accept the video. Make sure the TV is on, then try again.')):
            cards, boxes, tries, phone = self.send([error])
            self.assertEqual(([(c['title'], c['sub'], c['text'], c['b1.action'], c['link.action']) for c in cards], boxes, len(tries)),
                             ([("Play on TV couldn't start", 'Film', words, 'retry', 'watch')], [], 1))
            self.assertIs(phone, False)

    def test_try_again_sends_once_more(self):
        cards, boxes, tries, phone = self.send([cast.TVRefused('no'), None], ['retry'])
        self.assertEqual((len(cards), boxes, len(tries), phone), (1, [], 2, 'stopped'))

    def test_kodis_box_only_when_the_card_cannot_open(self):
        cards, boxes, _, _ = self.send([cast.TVRefused('no')], opens=False)
        self.assertEqual((cards, boxes), ([], ['Bedroom: no']))

    def test_every_sentence_fits_the_card(self):
        for text in (cast.roku_reason([403]), cast.roku_reason(['ConnectionRefusedError']), 'The TV connected, but the video did not start.'):
            self.assertLessEqual(len(text), 4 * airplay_flow.CARD_CHARS, text)

    def test_no_box_of_kodi_is_left_in_the_send_itself(self):
        source = (BOOT / 'cast.py').read_text(encoding='utf-8')
        self.assertNotIn('dialog.ok', source[source.index('def _send_tv('):])


if __name__ == '__main__':
    unittest.main()

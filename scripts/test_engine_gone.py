"""An engine that dies during a try is noticed (only a refused connection, twice in a row, counts), the attempt ends at once and the swarm gets no rest period. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import types
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_p2p_rules import REQ, Home, c, cand, p2p, setup, sh  # noqa: E402
import p2p_engine_rest  # noqa: E402
import provider_fallback_hooks as hooks  # noqa: E402

REFUSED = urllib.error.URLError(ConnectionRefusedError(10061, 'refused'))
SLOW = TimeoutError('timed out')


class Answer:
    def read(self):
        return b'[]'

    def close(self):
        pass


def engine(*script):
    """An open_url that plays `script` (an error to raise, or None to answer); the last entry repeats."""
    left, asked = list(script), []

    def open_url(url, timeout=None):
        asked.append(url)
        step = left.pop(0) if len(left) > 1 else left[0]
        if step is not None:
            raise step
        return Answer()
    open_url.asked = asked
    return open_url


def watched(open_url):
    return p2p_engine_rest.Gone(open_url, every=0.01, apart=0.02)


def until(open_url, count):
    end = time.monotonic() + 3
    while len(open_url.asked) < count and time.monotonic() < end:
        time.sleep(0.01)


class Watch(unittest.TestCase):
    def look(self, *script):
        open_url = engine(*script)
        watch = watched(open_url)
        watch.gone()                 # the first look starts it
        until(open_url, 12)
        answer = watch.gone()
        watch.close()
        self.assertTrue(all(url.endswith('/torrents/list') for url in open_url.asked), open_url.asked[:3])
        return answer

    def test_after_an_answer_one_refusal_is_gone(self):
        self.assertTrue(self.look(None, REFUSED, None))

    def test_before_any_answer_it_takes_two_refusals_in_a_row(self):
        self.assertTrue(self.look(REFUSED))
        self.assertFalse(self.look(REFUSED, None))

    def test_a_slow_engine_is_not_gone(self):
        self.assertFalse(self.look(SLOW))
        self.assertFalse(self.look(REFUSED, SLOW, REFUSED, SLOW, None))

    def test_nothing_is_asked_before_the_try_waits(self):
        open_url = engine(REFUSED)
        watched(open_url)
        time.sleep(0.05)
        self.assertEqual(open_url.asked, [])

    def test_only_the_pc_watches(self):
        with patch.object(p2p_engine_rest.os, 'name', 'posix'):
            self.assertIsNone(p2p_engine_rest.gone_watch())
        with patch.object(p2p_engine_rest.os, 'name', 'nt'):
            self.assertIsInstance(p2p_engine_rest.gone_watch(), p2p_engine_rest.Gone)


class Listed(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'[]')

    def log_message(self, *args):
        pass


def serve(port=0):
    server = HTTPServer(('127.0.0.1', port), Listed)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    return server


class RealSockets(unittest.TestCase):
    """The watch's own timing against a closed local port: Windows takes about 2 s to say refused."""
    def restart(self, closed):
        server = serve()
        port = server.server_address[1]
        with patch.object(p2p_engine_rest, 'BASE', 'http://127.0.0.1:%d/torrents/' % port):
            watch = p2p_engine_rest.Gone()
            watch.gone()
            time.sleep(1.5)                      # it has answered
            self.assertFalse(watch.gone())
            server.shutdown()
            server.server_close()
            time.sleep(closed)
            server = serve(port)                 # restarted
            time.sleep(2.5)
            noticed = watch.gone()
            watch.close()
        server.shutdown()
        server.server_close()
        return noticed

    def test_a_restart_after_5_5_s_is_noticed(self):
        self.assertTrue(self.restart(5.5))

    def test_a_restart_after_3_5_s_is_noticed(self):
        self.assertTrue(self.restart(3.5))


class Message(unittest.TestCase):
    """What the person reads when the attempt ends because the engine is not there."""
    def shown(self, os_name, kind='offline'):
        said, stub = [], types.SimpleNamespace

        class Stopped(Exception):
            pass
        Stopped.kind = kind

        def stream_best(*a, **k):
            raise Stopped()
        dialog = stub(ok=lambda head, text: said.append(text), notification=lambda head, text, *a: said.append(text))
        props = {}
        home = stub(setProperty=props.__setitem__, getProperty=lambda k: props.get(k, ''), clearProperty=lambda k: props.pop(k, None))
        box = stub(update=lambda *a: None, close=lambda: None, iscanceled=lambda: False, another=lambda: False)
        addon = stub(getSetting=lambda k: '', setSetting=lambda *a: None, getLocalizedString=lambda i: '', getAddonInfo=lambda k: '')
        mods = {'xbmcgui': stub(Window=lambda i: home, Dialog=lambda: dialog, NOTIFICATION_WARNING='warning'),
                'xbmcaddon': stub(Addon=lambda *a: addon), 'peer_window': stub(progress=lambda: box, another=lambda: False),
                'swarm_scan': stub(scan=lambda c: {}, apply=lambda c, g: (0, 0, 0), rescue=lambda c: (0, 0), report=lambda: ''),
                'elementum_download': stub(_torrent_gate=lambda stream=False: None, ENGINE='http://engine.invalid'), 'backup_playback': stub(Playback=lambda p: 0, KodiPlayer=lambda: 0),
                'p2p_rules': stub(STATUS='s', stream_best=stream_best, rank=lambda c, health=None: c, explain=lambda c, h: {}, running=lambda request: 0, MAX_TRIES=3),
                'xbmc': stub(log=lambda *a: 0, LOGINFO=1, sleep=lambda ms: None, getInfoLabel=lambda k: ''),
                'p2p_engine_rest': stub(wake=lambda **k: True, rest_if_idle=lambda **k: True, rest=lambda **k: True, watch=lambda *a, **k: 0, call=lambda *a, **k: True, forget=lambda *a, **k: 0, gone_watch=None),
                'debrid_account': stub(shared_health=lambda: None), 'source_contract': stub(Outcome=Stopped, OFFLINE='offline', CANCELED='canceled', REFUSED='refused'),
                'win_dialogs': stub(wrap=lambda d: d)}
        with patch.dict(sys.modules, mods), patch.object(hooks.os, 'name', os_name), patch.object(hooks, 't', lambda text: text, create=True):
            hooks.direct({'candidates': [{'id': 1}], 'candidate': {'id': 1}}, {})
        return said

    def test_the_pc_says_the_engine_did_not_answer(self):
        self.assertEqual(self.shown('nt'), ['The download engine did not answer. Try again in a moment.'])

    def test_peers_that_never_answer_are_said(self):
        for os_name in ('nt', 'posix'):
            with self.subTest(os=os_name):
                self.assertIn('Peers did not answer.', ''.join(self.shown(os_name, 'timeout')))

    def test_the_phone_keeps_its_sleep_text(self):
        self.assertIn('went to sleep', ''.join(self.shown('posix')))


class Tries(unittest.TestCase):
    def run_two(self, open_url):
        clk, player, pb = setup([])
        health, notes = sh.Health(), []
        plain = pb.sleep

        def slower(seconds):          # the fake clock, but the watch's thread gets real time to ask
            plain(seconds)
            time.sleep(0.002)
        pb.sleep = slower
        with self.assertRaises(c.Outcome) as caught:
            p2p.stream_best([cand(1), cand(2)], REQ, pb, Home(), lambda: None, clock=clk, note=notes.append, health=health, engine_watch=lambda: watched(open_url))
        return caught.exception.kind, player, health, notes, clk.t

    def test_an_engine_that_stops_mid_try_ends_the_attempt_and_no_swarm_rests(self):
        kind, player, health, notes, seconds = self.run_two(engine(None, None, None, REFUSED))
        self.assertEqual((kind, len(player.calls)), (c.OFFLINE, 1))
        self.assertLess(seconds, 25, 'waited out the whole try')
        self.assertEqual(health.state(p2p.key(cand(1))), 'unknown')
        self.assertTrue(any('engine stopped' in line for line in notes), notes)

    def test_an_engine_that_answers_slowly_lets_the_try_go_on(self):
        kind, player, health, notes, seconds = self.run_two(engine(SLOW, SLOW, SLOW, SLOW, SLOW, None))
        self.assertEqual((kind, len(player.calls)), (c.TIMEOUT, 2))


if __name__ == '__main__':
    unittest.main()

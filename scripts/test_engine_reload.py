"""The engine is told at once when its settings change, and what it took is read from its own log (PC 2026-12-26: Elementum took our writes for a token refresh and never reloaded,
so a stream ran without the forwarded port and without DHT). Stand-ins only; the one server here is a local one of this test."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import http.server
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/bundled-bootstrap'), str(ROOT / 'migration/windows')]
import elementum_download as ed  # noqa: E402
import engine_hold  # noqa: E402
import engine_net  # noqa: E402
import engine_reload  # noqa: E402
import engine_want  # noqa: E402
import p2p_guard  # noqa: E402
import p2p_page  # noqa: E402
import p2p_stop  # noqa: E402
import peer_permit  # noqa: E402
import vpn_port  # noqa: E402

PORT = '23456'


def reloaded(dht='false', port=PORT, started=True, listening=True):
    return ('INFO  config  > Reload  Reloading configuration...\n  DisableDHT: %s,\n  ListenPortMin: %s,\n' % (dht, port) + ('INFO  func1  Starting DHT...\n' if started else '')
            + ('listen_succeeded_alert: successfully listening on [TCP] 10.2.0.2:%s\n' % port if listening else ''))


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, key):
        return self.values.get(key, '')

    def setProperty(self, key, value):
        self.values[key] = value

    def clearProperty(self, key):
        self.values.pop(key, None)


class Bench(unittest.TestCase):
    """A Kodi whose settings are a file, as in the real one, and an engine that answers /reload."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log, self.xml, nothing = Path(folder.name, 'kodi.log'), Path(folder.name, 'settings.xml'), str(Path(folder.name, 'none'))
        self.log.write_text('', encoding='utf-8')
        self.home, self.settings, self.asked, self.lines, self.waited = Home(), {}, [], [], []
        self.answer = reloaded()      # what the engine logs when told; None: it does not answer
        engine_net.lock(self.get, self.put)
        self.put('listen_interfaces', 'ProtonVPN')
        self.put('outgoing_interfaces', 'ProtonVPN')
        self.home.setProperty(engine_want.STATE, engine_want.UP)
        bench = self

        class Monitor:
            def waitForAbort(self, seconds=0):
                bench.waited.append(seconds)
                return False
        addon = types.SimpleNamespace(getSetting=self.get, setSetting=self.put)
        where = lambda p: str(self.log) if p.startswith('special://logpath') else str(self.xml) if p.endswith('settings.xml') else nothing
        modules = {'xbmc': types.SimpleNamespace(Monitor=Monitor, log=lambda text, *a: self.lines.append(text), LOGINFO=1), 'xbmcaddon': types.SimpleNamespace(Addon=lambda *a: addon),
                   'xbmcgui': types.SimpleNamespace(Window=lambda i: self.home), 'xbmcvfs': types.SimpleNamespace(translatePath=where)}
        self.lookups = []
        for item in (patch.dict(sys.modules, modules), patch('os.name', 'nt'), patch.object(peer_permit, 'look', lambda fresh=False: {'tunnel': True}),
                     patch.object(engine_reload, '_get', self.told), patch.object(vpn_port, 'choose', lambda binding: self.lookups.append(1) or (int(PORT), 'found'))):
            item.start()
            self.addCleanup(item.stop)

    def get(self, key):
        return self.settings.get(key, '')

    def put(self, key, value):
        self.settings[key] = value
        self.xml.write_text('<settings>%s</settings>' % ''.join('<setting id="%s">%s</setting>' % row for row in self.settings.items()), encoding='utf-8')

    def told(self, url):
        self.asked.append((url, dict(self.settings)))
        if self.answer is None:
            raise OSError('timed out')
        with self.log.open('a', encoding='utf-8') as handle:
            # a real reload logs what it read: the usual answer says DHT as it is written
            handle.write(reloaded(dht=self.settings['disable_dht']) if self.answer == reloaded() else self.answer)

    def ready(self):
        return [x for x in self.lines if 'engine ready' in x]


class Opening(Bench):
    def test_it_is_told_once_after_the_last_setting_and_the_proof_is_said(self):
        self.assertIsNot(ed._open_engine(), False)
        self.assertEqual(len(self.asked), 1)
        self.assertTrue(self.asked[0][0].endswith('/reload'))
        self.assertEqual((self.asked[0][1]['disable_dht'], self.asked[0][1]['listen_port_min']), ('false', PORT))
        self.assertEqual(self.waited, [])      # nothing is waited for once the proof is there
        self.assertIn('DHT on, forwarded port open', self.ready()[0])

    def test_what_is_missing_is_said_plainly_and_never_with_the_number(self):
        for answer, words in ((reloaded(listening=False), 'the forwarded port open'), (reloaded(started=False), 'DHT started'), (reloaded(port='6893'), 'the forwarded port set'),
                              (reloaded(dht='true'), 'DHT allowed'), ('', 'the reload'), (None, 'did not answer')):
            with self.subTest(words):
                engine_net.lock(self.get, self.put)
                del self.lines[:], self.waited[:]
                self.log.write_text('', encoding='utf-8')
                self.answer = answer
                self.assertIsNot(ed._open_engine(), False)      # playing goes on as before
                self.assertIn(words, self.ready()[0])
                self.assertNotIn('ready: DHT on,', self.ready()[0])
                self.assertLessEqual(sum(self.waited), 1.1 if words in ('DHT started', 'did not answer') else 2.4)      # old settings: told once more
                self.assertNotIn(PORT, ' '.join(self.lines))

    def test_a_line_from_an_earlier_reload_is_no_proof(self):
        self.log.write_text(reloaded(), encoding='utf-8')
        self.answer = ''
        ed._open_engine()
        self.assertIn('NOT proven', self.ready()[0])

    def test_the_second_gate_neither_waits_nor_looks_the_port_up_nor_reloads(self):
        ed._open_engine()
        del self.asked[:]
        ed._open_engine()
        self.assertEqual((self.asked, self.waited, len(self.lookups), len(self.ready())), ([], [], 1, 1))

    def test_a_reload_that_was_missed_is_made_up_for_at_the_next_gate(self):
        self.answer = None
        ed._open_engine()
        self.answer = reloaded()
        ed._open_engine()
        self.assertIn('ready: DHT on', self.ready()[-1])

    def test_without_the_vpn_nothing_is_told(self):
        with patch.object(peer_permit, 'look', lambda fresh=False: {'tunnel': False}):
            self.assertIs(ed._open_engine(), False)
        self.assertEqual(self.asked, [])


class Shutting(Bench):
    def test_every_shut_tells_the_running_engine_at_once(self):
        ways = {'page': p2p_page.lock_engine, 'stop': lambda: p2p_stop.shut((self.get, self.put), rows=lambda: [], call=lambda route: None), 'hold': engine_hold.shut_running,
                'watch': lambda: engine_net.Watch(self.get, self.put, lambda: [], lambda: 0, shut=engine_reload.shut).poll()}
        for name, way in ways.items():
            with self.subTest(name):
                ed._open_engine()
                del self.asked[:]
                way()
                self.assertTrue(engine_net.locked(self.get))
                self.assertEqual([row['disable_dht'] for _, row in self.asked], ['true'])

    def test_the_vpn_guard_shuts_the_same_way(self):
        with patch.object(p2p_guard, 'Guard', lambda *a, **k: a):
            shut = p2p_guard.build(sys.modules['xbmc'], sys.modules['xbmcgui'], self.get, self.put, lambda: [], lambda text: None)[4]
        ed._open_engine()
        del self.asked[:]
        shut()
        self.assertEqual(len(self.asked), 1)

    def test_an_engine_that_did_not_take_the_lock_is_told_again_by_the_watch(self):
        ed._open_engine()
        self.answer, said = None, []
        engine_reload.shut(self.get, self.put, said.append)
        self.assertTrue(engine_net.locked(self.get))
        self.assertIn('did not answer', said[0])
        self.answer = reloaded('true')
        watch = engine_net.Watch(self.get, self.put, lambda: [], lambda: 0, shut=engine_reload.shut, missed=lambda: not engine_reload.has())
        del self.asked[:]
        watch.poll()
        watch.poll()
        self.assertEqual(len(self.asked), 1)

    def test_an_engine_that_is_off_or_the_phone_is_told_nothing(self):
        self.home.setProperty(engine_want.STATE, engine_want.OFF)
        self.put('disable_dht', 'false')
        engine_reload.shut(self.get, self.put)
        self.home.setProperty(engine_want.STATE, engine_want.UP)
        self.put('disable_dht', 'false')
        with patch('os.name', 'posix'):
            engine_reload.shut(self.get, self.put)
        self.assertEqual(self.asked, [])


class LateReload(Bench):
    def changed(self):
        del self.asked[:]
        with patch('urllib.request.urlopen'):
            return engine_hold.settings_changed(still=0.05)

    def test_what_the_engine_was_just_given_is_not_loaded_again_under_the_film(self):
        ed._open_engine()
        self.assertTrue(self.changed())
        self.assertEqual(self.asked, [])

    def test_a_sign_in_token_is_no_change(self):
        ed._open_engine()
        self.put('trakt_token', 'x')
        self.assertTrue(self.changed())
        self.assertEqual(self.asked, [])

    def test_the_persons_own_change_is_loaded_even_with_a_token_in_the_same_moment(self):
        ed._open_engine()
        self.put('trakt_token', 'x')
        self.put('buffer_size', '40')
        self.assertTrue(self.changed())
        self.assertEqual([row['buffer_size'] for _, row in self.asked], ['40'])

    def test_it_waits_for_a_reload_under_way_in_another_add_on(self):
        ed._open_engine()
        self.put('buffer_size', '40')
        now = engine_reload.signature()
        self.home.clearProperty(engine_reload.APPLIED)
        self.home.setProperty(engine_reload.BUSY, '%.3f' % time.time())

        def end():
            self.home.setProperty(engine_reload.APPLIED, now)
            self.home.clearProperty(engine_reload.BUSY)
        threading.Timer(0.4, end).start()
        self.assertTrue(self.changed())
        self.assertEqual(self.asked, [])

    def test_two_add_ons_do_not_tell_it_at_the_same_time(self):
        self.home.setProperty(engine_reload.BUSY, '%.3f' % time.time())
        threading.Timer(0.3, lambda: self.home.clearProperty(engine_reload.BUSY)).start()
        began = time.monotonic()
        self.assertTrue(engine_reload.apply())
        self.assertGreater(time.monotonic() - began, 0.2)

    def test_when_the_engine_does_not_answer_elementum_does_it_its_own_way(self):
        self.answer = None
        self.assertFalse(self.changed())

    def test_the_property_holds_no_value_of_a_setting(self):
        ed._open_engine()
        self.assertNotIn(PORT, repr(self.home.values))


class Wire(unittest.TestCase):
    def test_the_real_request(self):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (server.shutdown(), server.server_close()))
        engine_reload._get('http://127.0.0.1:%d/reload' % server.server_port)
        self.assertEqual(seen, ['/reload'])


if __name__ == '__main__':
    unittest.main()

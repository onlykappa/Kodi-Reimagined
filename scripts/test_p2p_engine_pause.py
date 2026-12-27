"""The engine's pause (B1 of the 1.3 P2P review): a stream's end or failure must not hold a download, a download and the data test wake the engine first, and nothing undoes the
pause the VPN guard made. A pretend engine answers the same routes; no Kodi, no network, no real engine."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import threading
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/bundled-bootstrap')]
import p2p_engine_rest as er          # noqa: E402
import p2p_guard                      # noqa: E402
import p2p_test                       # noqa: E402
import peer_download as pd            # noqa: E402
import provider_fallback_hooks as hooks   # noqa: E402
import source_contract                # noqa: E402

DOWNLOAD, MINE, STREAM, NEW = 'a' * 40, 'b' * 40, 'c' * 40, 'd' * 40
REAL_ENGINE = pd.Engine


class Pretend:
    """Elementum's routes: a session pause, a pause per torrent, and the list with its status_code. A torrent moves only while neither pause holds it."""

    def __init__(self, *torrents):
        self.paused_session, self.paused, self.sent = False, {t: False for t in torrents}, []
        self.sizes = {}          # bytes; 0: the engine has no file list for it yet
        self.unanswered = 0      # this many asks for the list get no answer

    def moving(self, ident):
        return ident in self.paused and not self.paused_session and not self.paused[ident]

    def open_url(self, url, timeout=0):
        route = url.split('/torrents/', 1)[1]
        self.sent.append(route.split('?')[0])
        body = b''
        if route == 'pause':
            self.paused_session = True
        elif route == 'resume':
            self.paused_session = False
        elif route.startswith(('pause/', 'resume/')):
            name, ident = route.split('/')
            if ident in self.paused:
                self.paused[ident] = name == 'pause'
        elif route.startswith('delete/'):
            self.paused.pop(route[7:47], None)
        elif route.startswith('add'):
            self.paused.setdefault(re.search(r'btih%3A([0-9a-f]{40})', url).group(1), False)
        elif route == 'list' and self.unanswered:
            self.unanswered -= 1
            raise OSError('not answering yet')
        elif route == 'list':
            body = json.dumps([{'id': i, 'name': i[:4], 'size_bytes': self.sizes.get(i, 0), 'status': 'Pausiert' if not self.moving(i) else 'Lädt',
                                'status_code': 3 if self.moving(i) else 8, 'progress': 5 if self.moving(i) else 0,
                                'download_rate': 500 if self.moving(i) else 0} for i in self.paused]).encode()
        return types.SimpleNamespace(close=lambda: None, read=lambda: body)

    def get(self, url, timeout):
        return self.open_url(url, timeout).read()

    def rows(self):
        return pd.Engine('http://engine', get=self.get).torrents()

    def call(self, route, open_url=None, log=lambda text: None):
        self.open_url(er.BASE + route)
        return True


class Base(unittest.TestCase):
    def pretend(self, *torrents, vpn=True):
        engine = Pretend(*torrents)
        for target, name, value in ((er, 'call', engine.call), (er, 'vpn_confirmed', lambda: engine.vpn), (er, '_rows', lambda open_url: engine.rows()),
                                    (er, '_looking', lambda: False), (pd, 'Engine', lambda base, get=None, spawn=None: REAL_ENGINE(base, engine.get, lambda work: work()))):
            p = patch.object(target, name, value, create=True)
            p.start()
            self.addCleanup(p.stop)
        engine.vpn = vpn
        return engine


class Guard(Base):
    def guard(self, engine, answers, vpn):
        """p2p_guard.build as the service uses it: the card's buttons come from `answers`, the VPN readings from `vpn`."""
        xbmc = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(isPlaying=lambda: False), Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda s: False))
        gui = types.SimpleNamespace(Window=lambda i: types.SimpleNamespace(setProperty=lambda *a: None), Dialog=None)
        net = types.SimpleNamespace(locked=lambda get: False, lock=lambda get, put: [], open_after_gate=lambda get, put, yes: [], OPENED='x', idle=p2p_guard.engine_net.idle)
        mods = patch.dict(sys.modules, {'vpn_flow': types.SimpleNamespace(profile=lambda: '', reading=lambda profile: {'state': vpn.pop(0)})})
        mods.start()
        self.addCleanup(mods.stop)
        for target, name, value in ((p2p_guard, 'engine_net', net), (p2p_guard.p2p_cards, '_show', lambda *a: answers.pop(0)),
                                    (p2p_guard.p2p_cards, 'card', lambda *a, **k: {})):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        return p2p_guard.build(xbmc, gui, lambda k: '', lambda k, v: None, engine.rows, lambda text: None)

    def test_a_vpn_drop_is_never_undone_by_a_later_wake_or_a_stream_end(self):
        engine = self.pretend(DOWNLOAD, STREAM)
        guard = self.guard(engine, [2], [p2p_guard.vc.OFF])          # Close on the card
        self.assertTrue(guard.poll())
        self.assertFalse(engine.moving(DOWNLOAD))
        engine.vpn = False
        er.wake(log=lambda text: None)
        self.assertTrue(engine.paused_session)          # no VPN: nothing is resumed at all
        engine.vpn = True
        er.wake(log=lambda text: None)                  # the next stream or download, its question passed
        self.assertFalse(engine.moving(DOWNLOAD))       # what the drop stopped stays stopped
        engine.paused[NEW] = False
        self.assertTrue(engine.moving(NEW))             # and the new one runs

    def test_a_second_drop_holds_again_what_the_person_resumed_after_saying_no(self):
        engine = self.pretend(DOWNLOAD)
        guard = self.guard(engine, [2, 2], [p2p_guard.vc.OFF, p2p_guard.vc.OFF])      # Close both times
        self.assertTrue(guard.poll())
        engine.paused_session, engine.paused[DOWNLOAD] = False, False                 # the VPN is back and the person resumed it
        self.assertTrue(guard.poll())
        er.wake(log=lambda text: None)                                                # the next stream or download
        self.assertFalse(engine.moving(DOWNLOAD))

    def test_try_again_starts_what_the_guard_stopped_and_not_what_the_person_had_paused(self):
        engine = self.pretend(DOWNLOAD, MINE)
        engine.paused[MINE] = True
        guard = self.guard(engine, [1], [p2p_guard.vc.OFF, p2p_guard.vc.ON])
        self.assertTrue(guard.poll())
        self.assertTrue(engine.moving(DOWNLOAD))
        self.assertFalse(engine.moving(MINE))


class Stream(Base):
    """provider_fallback_hooks.direct as it runs, with a pretend stream loop, a pretend profile and pretend engine folders."""

    def folders(self):
        """The profile's state folder, Elementum's download folder and its torrents folder, all temporary."""
        if not hasattr(self, 'tmp'):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            self.tmp = Path(tmp.name)
            self.state, self.down, self.torrents = self.tmp / 'state', self.tmp / 'down', self.tmp / 'torrents'
            for folder in (self.state, self.down, self.torrents):
                folder.mkdir()
        return self.state, self.down, self.torrents

    def direct(self, engine, outcome, during=None, stops=None):
        """`during` runs while the stream is being tried; `stops` when the picture ends, before the app's own cleanup (the engine closing first)."""
        state, down, torrents = self.folders()

        def stream_best(candidates, request, playback, home, gate, **k):
            self.kw = k
            k['started'](candidates[0])
            engine.paused.setdefault(STREAM, False)
            if during:
                during()
            if outcome:
                k['dropped'](candidates[0])
                raise source_contract.Outcome(outcome)
            return (candidates[0], 'playing')

        def watch(xbmc, log=lambda text: None, done=None, stopped=None):
            states = iter([True, False])
            if stops:
                stops()
            kwargs = {'log': log, 'done': done, 'sleep': lambda s: False}
            if hasattr(er, 'rest_if_idle'):
                kwargs['idle'] = lambda: er.rest_if_idle(log=log)
            er.rest_when_done(lambda: next(states), lambda s: False, **kwargs)

        home = types.SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda *a: None, getProperty=lambda k: '')
        settings = {'download_path': str(down), 'torrents_path': str(torrents)}
        self.cards = []
        dialog = types.SimpleNamespace(create=lambda *a: self.cards.append(a), update=lambda *a: None, close=lambda: None, iscanceled=lambda: False)
        mods = {'peer_window': None, 'xbmcgui': types.SimpleNamespace(Window=lambda i: home, DialogProgress=lambda: dialog),
                'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda k: ''),
                'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: str(state) if p.startswith('special://profile') else p),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda key: settings.get(key, ''))),
                'elementum_download': types.SimpleNamespace(_torrent_gate=lambda stream=False: None, ENGINE='http://engine'),
                'backup_playback': types.SimpleNamespace(Playback=lambda p: None, KodiPlayer=lambda: None),
                'p2p_rules': types.SimpleNamespace(STATUS='s', MAX_TRIES=6, stream_best=stream_best, rank=lambda c, **k: c, explain=lambda c, s: {}),
                'debrid_account': types.SimpleNamespace(shared_health=lambda: None), 'swarm_scan': types.SimpleNamespace(), 'peer_card': None}
        with patch.dict(sys.modules, mods), patch.object(er, 'watch', watch), patch('time.sleep', lambda s: None):
            done = hooks.direct({'candidates': [{'torrent_hash': STREAM}], 'candidate': {'torrent_hash': STREAM}}, {})
            for thread in threading.enumerate():      # a version set aside is taken out beside the try (p2p_race.Aside)
                if thread.name == 'p2p-aside':
                    thread.join(5)
            return done



class StreamEnds(Stream):
    def test_a_streams_normal_end_leaves_a_download_running(self):
        engine = self.pretend(DOWNLOAD)
        self.assertTrue(self.direct(engine, None))
        self.assertNotIn(STREAM, engine.paused)
        self.assertTrue(engine.moving(DOWNLOAD))

    def test_a_streams_normal_end_with_nothing_else_leaves_the_engine_quiet(self):
        engine = self.pretend()
        self.assertTrue(self.direct(engine, None))
        self.assertTrue(engine.paused_session)

    def test_a_cancelled_or_failed_stream_leaves_a_download_running(self):
        for outcome in (source_contract.CANCELED, source_contract.EMPTY):
            engine = self.pretend(DOWNLOAD)
            self.assertFalse(self.direct(engine, outcome))
            self.assertTrue(engine.moving(DOWNLOAD), outcome)

    def test_a_failed_stream_with_nothing_else_still_quiets_the_engine(self):
        engine = self.pretend()
        self.assertFalse(self.direct(engine, source_contract.EMPTY))
        self.assertTrue(engine.paused_session)

    def test_without_a_vpn_the_end_of_a_stream_pauses_everything_and_resumes_nothing(self):
        engine = self.pretend(DOWNLOAD)
        engine.vpn = False
        engine.paused_session = True                    # as the guard leaves it
        self.direct(engine, source_contract.CANCELED)
        self.assertTrue(engine.paused_session)
        self.assertNotIn('resume', engine.sent)


class FreshLook(unittest.TestCase):
    def test_a_wake_never_goes_by_a_look_taken_before(self):
        import peer_permit
        engine = Pretend()
        engine.paused_session = True
        with patch.object(peer_permit, '_reader', [lambda: {'state': 'on', 'tunnel': True, 'address': ''}]):
            peer_permit.look(fresh=True)                                                  # seen a moment ago
        self.addCleanup(peer_permit.forget)
        with patch.object(peer_permit, '_reader', [lambda: {'state': 'off', 'tunnel': False, 'address': ''}]), patch.object(er.os, 'name', 'nt'):
            self.assertFalse(er.wake(engine.open_url))
        self.assertTrue(engine.paused_session)


class Downloads(Base):
    def download(self, engine, ident):
        with patch('elementum_engine.ensure_here', lambda **k: True), tempfile.TemporaryDirectory() as tmp:
            clock = [0.0]
            deps = {'gate': lambda: None, 'state': pd.State(Path(tmp) / pd.STATE_NAME), 'clock': lambda: clock[0], 'sleep': lambda s: clock.__setitem__(0, clock[0] + s)}
            return pd._download([{'torrent_hash': ident, 'quality': '1080p'}], {}, {'title': 'Film', 'type': 'movie'}, deps, lambda: False, None)[0]

    def test_a_new_download_wakes_a_paused_engine_first(self):
        engine = self.pretend()
        engine.paused_session = True
        self.assertEqual(self.download(engine, NEW), pd.STARTED)
        self.assertLess(engine.sent.index('resume'), engine.sent.index('add'))

    def test_asking_again_for_a_torrent_paused_on_its_own_starts_it(self):
        engine = self.pretend(DOWNLOAD, MINE)
        engine.paused.update({DOWNLOAD: True, MINE: True})
        self.assertEqual(self.download(engine, DOWNLOAD), pd.STARTED)
        self.assertFalse(engine.moving(MINE))           # only the one asked for

    def test_a_download_that_finds_nobody_leaves_the_engine_quiet(self):
        engine = self.pretend()
        engine.moving = lambda ident: False
        self.assertNotEqual(self.download(engine, NEW), pd.STARTED)
        self.assertTrue(engine.paused_session)

    def test_the_data_test_wakes_the_engine_first(self):
        engine = self.pretend()
        engine.paused_session = True
        shown = []
        real = p2p_test.measure

        def measure(eng, magnet, cancelled=lambda: False):
            clock = [0.0]
            return real(eng, magnet, cancelled, clock=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))

        with tempfile.TemporaryDirectory() as tmp, patch.object(p2p_test, 'measure', measure), patch.object(p2p_test, 'TEST_HASH', NEW), patch.dict(sys.modules, {
                'vpn_flow': types.SimpleNamespace(profile=lambda: tmp, reading=lambda profile: {'now': '203.0.113.9'}),
                'direct_stream': types.SimpleNamespace(magnet_with_trackers=lambda h, c: 'magnet:?xt=urn:btih:' + h),
                'p2p_cards': types.SimpleNamespace(card=lambda colour, *a, **k: colour),
                'peer_window': types.SimpleNamespace(busy=lambda card, work: work(lambda: False), info=lambda kind, card: shown.append(card) or (1 if card == 'green' else 0))}):
            self.assertTrue(p2p_test.check(lambda text: None))
        self.assertEqual(shown, ['green'])              # not "this VPN may block P2P"


if __name__ == '__main__':
    unittest.main()

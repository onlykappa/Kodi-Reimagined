"""The free providers are checked once by themselves after a new install or an update, gently (Sir, 2026-12-27)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import provider_autocheck as pa  # noqa: E402

KEYS = ('4khdhub', 'archive', 'sootio', '111477')


class Fake(object):
    def __init__(self):
        self.calm, self.vpn, self.sent = True, False, []
        self.signed, self.shut, self.rest, self.tried = 'signed_out', (), set(), []

    def keys(self):
        return KEYS

    def quiet(self):
        return self.calm

    def vpn_on(self):
        return self.vpn

    def account(self):
        return self.signed

    def resting(self, key):
        return key in self.rest

    def check(self, key):
        self.tried.append(key)
        if key in self.shut and self.signed == 'signed_in':
            return False
        self.sent.append(key)
        return True


class Round(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.at, self.ops = self.folder.name, Fake()

    def step(self, build='1-a'):
        return pa.step(self.ops, self.at, build)

    def all(self, build='1-a'):
        for _ in range(8):
            self.step(build)

    def test_one_provider_a_look_and_one_round_a_build(self):
        self.assertEqual(self.step(), '4khdhub')
        self.assertEqual(self.ops.sent, ['4khdhub'])        # never more than one request a look, and looks are a gap apart
        self.all()
        self.assertEqual(self.ops.sent, list(KEYS))
        self.assertEqual(self.step(), 'finished')
        self.all('2-b')                                     # an update: one new round
        self.assertEqual(self.ops.sent, list(KEYS) * 2)

    def test_nothing_is_sent_while_the_app_is_in_use(self):
        self.ops.calm = False
        self.all()
        self.assertEqual(self.ops.sent, [])

    def test_a_crash_during_a_check_does_not_ask_again(self):
        def crash(key):
            raise SystemExit
        self.ops.check = crash
        self.assertRaises(SystemExit, self.step)
        self.assertEqual(pa.asked(self.at, '1-a'), ['4khdhub'])

    def test_with_a_vpn_the_one_that_refuses_it_waits_for_later(self):
        self.ops.vpn = True
        self.all()
        self.assertEqual(self.ops.sent, ['4khdhub', 'archive', 'sootio'])
        self.assertNotIn('111477', pa.asked(self.at, '1-a'))
        self.ops.vpn = False
        self.all()
        self.assertEqual(self.ops.sent[-1], '111477')
        self.assertEqual(self.step(), 'finished')

    def test_one_that_was_not_asked_waits_for_another_sign_in_or_an_update(self):
        self.ops.signed, self.ops.shut = 'signed_in', ('sootio', '111477')
        self.all()
        self.assertEqual(self.ops.sent, ['4khdhub', 'archive'])
        self.assertEqual(pa.asked(self.at, '1-a'), ['4khdhub', 'archive'])      # the two are not written down as done
        self.assertEqual(self.ops.tried, list(KEYS))                            # and each was tried once, not every minute
        self.assertEqual(self.step(), '')
        self.ops.signed = 'signed_out'
        self.all()
        self.assertEqual(self.ops.sent, list(KEYS))
        self.assertEqual(self.step(), 'finished')

    def test_an_update_tries_the_ones_not_asked_again(self):
        self.ops.signed, self.ops.shut = 'signed_in', ('sootio',)
        self.all()
        self.all('2-b')
        self.assertEqual(self.ops.tried.count('sootio'), 2)

    def test_a_resting_one_is_asked_after_its_wait_and_holds_nobody_up(self):
        self.ops.rest = {'4khdhub'}
        self.all()
        self.assertEqual(self.ops.sent, ['archive', 'sootio', '111477'])
        self.ops.rest = set()
        self.all()
        self.assertEqual(self.ops.sent[-1], '4khdhub')
        self.assertEqual(self.step(), 'finished')

    def test_an_unreadable_build_means_no_check(self):
        self.assertEqual(pa.build_of(self.at), '')
        monitor = types.SimpleNamespace(waitForAbort=lambda s: self.fail('waited for a round that cannot start'))
        pa.run(None, None, monitor, self.at, self.at, lambda text: None)


class Quiet(unittest.TestCase):
    """The real `quiet`: each thing that must hold a round back does."""
    def quiet(self, shown=(), home=None, conditions=True):
        def cond(text):
            if 'Window.IsActive(home)' in text:
                self.assertIn('!Player.HasMedia', text)
                self.assertIn('System.IdleTime(120)', text)
                return conditions
            return bool(shown)                              # a video, a search card or a spinner (stream_wait.SHOWING)
        props = dict(home or {})
        window = types.SimpleNamespace(getProperty=lambda name: props.get(name, ''))
        with tempfile.TemporaryDirectory() as folder:
            ops = pa.Ops(types.SimpleNamespace(getCondVisibility=cond), types.SimpleNamespace(Window=lambda n: window),
                         str(Path(folder) / 'addon_data/service.kodi.ios.bootstrap'), lambda text: None)
            return ops.quiet()

    def test_quiet_only_when_nothing_goes_on(self):
        import time
        self.assertTrue(self.quiet())
        self.assertFalse(self.quiet(conditions=False))                                   # playing, in use, or not on Home
        self.assertFalse(self.quiet(shown=['card']))                                     # a search
        self.assertFalse(self.quiet(home={'KodiIOS.P2PBeat': str(time.time())}))         # a stream starting
        self.assertFalse(self.quiet(home={'Notices.Active': '1'}))                       # a download
        self.assertFalse(self.quiet(home={'KodiIOS.OnboardingOpen': '1'}))               # first-run set-up


class Wired(unittest.TestCase):
    def test_the_windows_service_starts_it_and_it_shows_nothing(self):
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertIn('provider_autocheck.run', service)
        own = Path(pa.__file__).read_text(encoding='utf-8')
        for word in ('xbmcgui.Dialog', 'WindowXML', 'doModal', 'executebuiltin', 'notification', 'ActivateWindow', 'notices.add', 'Thread'):
            self.assertNotIn(word, own)                     # no page, no message, and one thread: one request at a time


if __name__ == '__main__':
    unittest.main()

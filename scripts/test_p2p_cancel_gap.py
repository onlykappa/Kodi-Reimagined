"""The gap with nothing to cancel (1.3 P2P review): the P2P card is up, with its Cancel, before the app goes looking for people, and on Windows the quality card stays up, with
its own, until then. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/bundled-bootstrap')]
import p2p_engine_rest                    # noqa: E402
import provider_fallback_hooks as hooks   # noqa: E402
import source_contract                    # noqa: E402


class Gap(unittest.TestCase):
    def direct(self, press_cancel_during_the_scan=False, back=None, close=True, card=True, link=False):
        """`back`: when Back is pressed on the quality card ('before', 'question', 'wake'). `close`: what own_play passes as close_card (None: the phone, an exception: it
        fails). `card`: the P2P card can be shown."""
        seen, pressed, went_back = [], [], [1] if back == 'before' else []

        def at(step, result=None):
            seen.append(step)
            if back == step:
                went_back.append(1)
            return result

        def close_card():
            seen.append('quality card closed')
            if isinstance(close, Exception):
                raise close

        class Dialog:
            def update(self, *a):
                pass

            def iscanceled(self):
                return bool(pressed)

            def another(self):
                return link and 'scan' in seen

            def close(self):
                pass

        def scan(candidates):
            seen.append('scan')
            if press_cancel_during_the_scan:
                pressed.append(1)
            return {}

        def stream_best(candidates, request, playback, home, gate, **k):
            seen.append('stream')
            raise source_contract.Outcome(source_contract.CANCELED if k['cancel']() else source_contract.EMPTY)

        def progress():
            if not card:
                return None
            seen.append('card up')
            return Dialog()

        def no_dialog():
            raise RuntimeError('no box either')

        home = types.SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda *a: None, getProperty=lambda k: '')
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {
                'xbmcgui': types.SimpleNamespace(Window=lambda i: home, DialogProgress=no_dialog if not card else lambda: types.SimpleNamespace(create=lambda *a: None,
                                                 update=lambda *a: None, iscanceled=lambda: bool(pressed), close=lambda: None)),
                'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda k: '', sleep=lambda ms: None),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda k: '', setSetting=lambda k, v: None)),
                'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: tmp), 'win_dialogs': None, 'peer_window': types.SimpleNamespace(progress=progress), 'peer_card': None,
                'elementum_download': types.SimpleNamespace(_torrent_gate=lambda stream=False: at('question'), ENGINE='http://engine'),
                'backup_playback': types.SimpleNamespace(Playback=lambda p: None, KodiPlayer=lambda: None),
                'p2p_rules': types.SimpleNamespace(STATUS='s', MAX_TRIES=6, stream_best=stream_best, rank=lambda c, **k: c, explain=lambda c, s: {}),
                'swarm_scan': types.SimpleNamespace(scan=scan, apply=lambda c, got: (0, len(c), 0), rescue=lambda c: seen.append('dht') or (0, 0), report=lambda: ''),
                'debrid_account': types.SimpleNamespace(shared_health=lambda: None)}), patch.object(p2p_engine_rest, 'wake', lambda **k: at('wake', True)), \
                patch.object(p2p_engine_rest, 'rest_if_idle', lambda **k: at('rest', True)), patch('time.sleep', lambda s: None):
            selected = {'candidates': [{'torrent_hash': 'c' * 40}], 'candidate': {'torrent_hash': 'c' * 40}}
            if close is not None:
                selected['close_card'] = close_card
            self.answer = hooks.direct(selected, {}, lambda: bool(went_back))
            if not link:
                self.assertFalse(self.answer)
        return seen

    def test_the_card_is_up_before_the_looking_starts(self):
        seen = self.direct(False)
        self.assertLess(seen.index('card up'), seen.index('scan'))

    def test_cancel_during_the_looking_skips_the_long_one(self):
        seen = self.direct(True)
        self.assertNotIn('dht', seen)

    def test_the_quality_card_closes_once_the_p2p_card_is_up_and_not_before(self):
        seen = self.direct()
        self.assertEqual(seen[:5], ['card up', 'quality card closed', 'question', 'wake', 'scan'] if os.name == 'nt' else ['question', 'wake', 'card up', 'quality card closed', 'scan'])
        self.assertEqual(seen.count('quality card closed'), 1)

    def test_try_another_stream_on_a_slow_start_ends_this_one_and_opens_the_list(self):
        seen = self.direct(link=True)
        self.assertEqual(self.answer, 'another')
        self.assertNotIn('dht', seen)

    def test_nothing_is_closed_without_the_key(self):
        seen = self.direct(close=None)
        self.assertNotIn('quality card closed', seen)
        self.assertIn('stream', seen)

    def test_an_error_while_closing_never_stops_the_play(self):
        self.assertIn('stream', self.direct(close=RuntimeError('gone')))

    def test_the_quality_card_stays_when_no_p2p_card_can_be_shown(self):
        seen = self.direct(card=False)
        self.assertNotIn('quality card closed', seen)
        self.assertIn('stream', seen)

    def test_back_on_the_quality_card_before_the_question_asks_and_starts_nothing(self):
        self.assertEqual(self.direct(back='before'), [])

    def test_back_while_the_question_and_the_engine_opening_run_starts_nothing(self):
        self.assertEqual([x for x in self.direct(back='question') if 'card' not in x], ['question', 'rest'])      # the gate may have opened the engine: it is paused again

    def test_back_while_the_engine_wakes_looks_for_nobody(self):
        seen = self.direct(back='wake')
        self.assertNotIn('scan', seen)
        self.assertNotIn('stream', seen)


if __name__ == '__main__':
    unittest.main()

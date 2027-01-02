"""The quality card and the P2P card together, on the merged code: own_play.main -> the real provider_fallback_hooks.direct(). The quality card stays up (its Back and Cancel live) until
the P2P card is on screen, and Back on it before that starts nothing. Host only: fake cards, fake engine, question and people; no Kodi, no P2P, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
sys.path.insert(0, HERE)
import p2p_engine_rest  # noqa: E402
import provider_fallback_hooks as hooks  # noqa: E402
import source_contract  # noqa: E402
import test_stream_cards as cards  # noqa: E402


import p2p_ask  # noqa: E402
p2p_ask.asking = lambda profile=None: False      # these plays are past the P2P question (board p2p-ask-01); test_p2p_ask.py covers it


@unittest.skipUnless(os.name == 'nt', 'P2P is on the PC only: a phone answers no at once (test_phone_no_p2p.py)')
class Merged(unittest.TestCase):
    go, P2P_ON = cards.Cards.go, cards.Cards.P2P_ON      # the card tests' own way through own_play.main

    def play(self, back=None):
        """`back`: when Back is pressed on the quality card: 'before' the question, during the 'question', or during the engine 'wake'. -> the events, in order."""
        events_of = lambda: cards.Sheet.log
        seen = {}

        def press():
            for card in cards.Sheet.made:
                card._cancelled = True

        def at(step, result=None):
            events_of().append(step)
            if back == step:
                press()
            return result

        def peers(selected, request, cancel):
            def stream_best(candidates, request, playback, home, gate, **k):
                events_of().append('stream')
                raise source_contract.Outcome(source_contract.CANCELED if k['cancel']() else source_contract.EMPTY)

            def progress():
                events_of().append('p2p card up')
                return types.SimpleNamespace(create=lambda *a: None, update=lambda *a: None, iscanceled=lambda: False, close=lambda: None)

            home = types.SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda *a: None, getProperty=lambda k: '')
            with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(sys.modules, {
                    'p2p_switch': types.SimpleNamespace(windows=lambda: True), 'xbmcgui': types.SimpleNamespace(Window=lambda i: home),
                    'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda k: '', sleep=lambda ms: None),
                    'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda k: '', setSetting=lambda k, v: None)),
                    'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: tmp), 'win_dialogs': None, 'peer_window': types.SimpleNamespace(progress=progress), 'peer_card': None,
                    'elementum_download': types.SimpleNamespace(_torrent_gate=lambda stream=False: at('question'), ENGINE='http://engine'),
                    'backup_playback': types.SimpleNamespace(Playback=lambda p: None, KodiPlayer=lambda: None),
                    'p2p_rules': types.SimpleNamespace(STATUS='s', MAX_TRIES=6, stream_best=stream_best, rank=lambda c, **k: c, explain=lambda c, s: {}),
                    'swarm_scan': types.SimpleNamespace(scan=lambda c: events_of().append('people looked for') or {}, apply=lambda c, got: (0, len(c), 0),
                                                        rescue=lambda c: (0, 0), report=lambda: ''),
                    'debrid_account': types.SimpleNamespace(shared_health=lambda: None)}), \
                    mock.patch.object(p2p_engine_rest, 'wake', lambda **k: at('wake', True)), mock.patch.object(p2p_engine_rest, 'rest_if_idle', lambda **k: at('rest', True), create=True), \
                    mock.patch('time.sleep', lambda s: None):
                if back == 'before':
                    press()
                seen['answer'] = hooks.direct(selected, request, cancel)
            return seen['answer']

        events, calls, ops, scans = self.go(peers=peers, **self.P2P_ON)
        self.assertIs(seen.get('answer'), False, events)
        return events

    def test_the_quality_card_is_up_through_the_question_and_goes_once_the_p2p_card_shows(self):
        events = self.play()
        order = [e for e in events if e in ('open', 'question', 'wake', 'p2p card up', 'close', 'people looked for', 'stream')]
        self.assertEqual(order, ['open', 'question', 'wake', 'p2p card up', 'close', 'people looked for', 'stream'] if os.name != 'nt' else ['open', 'p2p card up', 'close', 'question', 'wake', 'people looked for', 'stream'])      # board p2p-loader-01: "Checking your VPN"

    def test_back_before_the_question_asks_and_starts_nothing(self):
        events = self.play('before')
        self.assertFalse(set(events) & {'question', 'wake', 'p2p card up', 'people looked for', 'stream'}, events)

    def test_back_during_the_question_starts_nothing(self):
        events = [e for e in self.play('question') if e != 'p2p card up' or os.name != 'nt']      # Windows: "Checking your VPN" is up by then
        self.assertIn('question', events)
        self.assertFalse(set(events) & {'wake', 'p2p card up', 'people looked for', 'stream'}, events)

    def test_back_while_the_engine_wakes_looks_for_nobody(self):
        events = self.play('wake')
        self.assertFalse(set(events) & {'people looked for', 'stream'}, events)



if __name__ == '__main__':
    unittest.main()

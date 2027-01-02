"""Simkl's worker on the PC and the phone (Sir, 2026-12-27): nothing runs until Simkl is signed in, signing in or out starts and stops it, Sync now and every 15 minutes."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import simkl_worker                                       # noqa: E402

BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'


class Worker(unittest.TestCase):
    def run_worker(self, script, answer='done', last=0.0, first=0, turns=12):
        """`script`: {turn: what changes then}. A turn is one wait of the worker's own loop. -> (what happened, the pretend state)."""
        state = {'signed': False, 'asked': False, 'now': 1000.0, 'last': last, 'turn': 0, 'log': [], 'watchers': [], 'said': []}
        happened = state['log']

        class Monitor:
            def waitForAbort(self, seconds):
                state['turn'] += 1
                state['now'] += seconds
                for change in script.get(state['turn'], ()):
                    state.update(change)
                return state['turn'] > turns

        class Base:
            def __init__(self):
                state['watchers'].append(self)

        def cycle(*args, **kwargs):
            happened.append('sync %d' % state['turn'])
            if answer == 'done':
                state['last'] = state['now']
            return answer

        class Thread:
            def __init__(self, target=None, args=(), daemon=None):
                pass

            def start(self):
                pass                                        # the 5 s ticks are not part of this

        api = types.SimpleNamespace(signed_in=lambda d: state['signed'])
        settings = types.SimpleNamespace(sync_requested=lambda d: state['asked'], clear_request=lambda d: state.update(asked=False), last_sync=lambda d: state['last'])
        sync = types.SimpleNamespace(run_cycle=cycle, library_marker=lambda rpc: None,
                                     Runtime=lambda *a: types.SimpleNamespace(item=None, store='s', event=lambda m: happened.append(m), tick=lambda: None))
        with patch.dict(sys.modules, {'simkl_api': api, 'simkl_settings': settings, 'simkl_sync': sync}), patch.object(simkl_worker, '_store', lambda *a: 's'), \
                patch.object(simkl_worker.threading, 'Thread', Thread):
            simkl_worker.run(types.SimpleNamespace(Monitor=Base, Player=None), None, None, Monitor(), 'state', state['said'].append, None, happened.append,
                             first=first, clock=lambda: state['now'])
        return happened, state

    def test_signed_out_nothing_runs_and_a_stray_sync_now_is_dropped(self):
        happened, state = self.run_worker({1: [{'asked': True}]})
        self.assertEqual((happened, state['watchers'], state['asked']), ([], [], False))

    def test_signing_in_starts_it_without_a_restart_and_signing_out_stops_it(self):
        happened, state = self.run_worker({3: [{'signed': True}], 7: [{'signed': False}], 9: [{'signed': True}]})
        self.assertEqual(happened, ['sync 4'])                                   # the second sign-in is inside the 15 minutes
        self.assertEqual(len(state['watchers']), 2)                              # one for each sign-in
        state['watchers'][0].onNotification('x', 'Player.OnPlay', '')           # the old one is deaf now
        self.assertNotIn('Player.OnPlay', happened)

    def test_every_fifteen_minutes_or_when_asked(self):
        happened, _state = self.run_worker({1: [{'signed': True}], 6: [{'asked': True}]}, last=1000.0)
        self.assertEqual(happened, ['sync 6'])                                   # synced a moment ago: only Sync now

    def test_the_first_timed_sync_waits_but_sync_now_does_not(self):
        happened, _state = self.run_worker({1: [{'signed': True}]}, first=45)
        self.assertEqual(happened, ['sync 9'])                                   # 45 s of 5 s turns
        happened, _state = self.run_worker({1: [{'signed': True}], 3: [{'asked': True}]}, first=45)
        self.assertEqual(happened[0], 'sync 3')

    def test_a_failed_sync_is_not_hammered(self):
        happened, _state = self.run_worker({1: [{'signed': True}]}, answer='retry')
        self.assertEqual(happened, ['sync 2'])

    def test_the_log_says_once_who_is_not_signed_in(self):
        """Sir's iPhone, 2026-12-31: Continue Watching showed nothing of the other devices, and the log had no word of Simkl."""
        _happened, state = self.run_worker({4: [{'signed': True}], 8: [{'signed': False}]})
        self.assertEqual(state['said'], ['Simkl: not signed in', 'Simkl: signed in', 'Simkl: not signed in'])

    def test_the_log_says_once_that_simkl_waits_for_trakt(self):
        _happened, state = self.run_worker({1: [{'signed': True}]}, answer='paused')
        self.assertEqual(state['said'], ['Simkl: signed in', 'Simkl: waits, it is not the one in use for Watch history'])

    def test_the_pc_and_the_phone_both_use_it(self):
        runtime = (BOOT / 'runtime.py').read_text(encoding='utf-8')
        self.assertIn("('simkl_sync',simkl_sync)", runtime)
        self.assertIn('simkl_worker.run(', runtime)
        self.assertIn('simkl_worker.run(', (shared_files.BOOT / 'service.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()

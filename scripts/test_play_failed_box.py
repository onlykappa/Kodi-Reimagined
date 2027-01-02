"""Kodi 21.3 shows its own "Playback failed" box when a start that ended with nothing took more than 20 s. A cancel ends a play quietly (Sir): after the person's own
Back or Cancel, or when a card of ours answers them, the play tells held_back.py, which closes that box. A failure with no card of ours still shows it. PC, build 1302: Back on
"Finding sources" showed it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import types
import unittest
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'windows', 'service.kodi.windows.bootstrap'))
sys.path.insert(0, HERE)
import held_back  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
import test_free_route as free  # noqa: E402

FLAG = 'kr.cancelled'


class Window(object):
    def __init__(self, store):
        self.store = store

    def getProperty(self, name):
        return self.store.get(name, '')

    def setProperty(self, name, value):
        self.store[name] = value

    def clearProperty(self, name):
        self.store.pop(name, None)


class Card(object):
    """What last_resort and nothing_found ask of the app and its quality card; `seen` notes whether held_back was already told when our words went up."""
    def __init__(self, state='off', broken=False):
        self.store, self.mode, self.broken, self.seen, self.ended = {}, state, broken, [], []

    def state(self):
        if self.mode is None:
            raise RuntimeError('last resort broke')
        return self.mode

    def open(self):
        pass

    def note_line(self, text):
        pass

    def end(self, kind):
        self.ended.append(kind)

    def wait_closed(self):
        pass

    def signed(self):
        return []

    def current(self):
        return ''

    def remember(self, values):
        pass

    def run(self, action):
        pass

    def sheet(self, values):
        if self.broken:
            raise RuntimeError('no card')
        return self

    def message(self, heading, body, labels, size='', ring=1):      # size: the P2P card is drawn wider (board p2p-ask-01), as on the real quality card
        self.seen.append(FLAG in self.store)
        return 0

    def cancelled(self):
        return False

    def close(self):
        pass


class ThePlay(unittest.TestCase):
    def run_app(self, found=None, cancel=None, card=None, store=None, peers=None, pc=True):
        real, store = te.fake_kodi, {} if store is None else store

        def kodi():
            mods, calls = real()
            mods['xbmcgui'].Window = lambda ident: Window(store)
            return mods, calls
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = switch.peers = lambda profile=None: False
        switch.ON = 'on'
        switch.windows = lambda: pc      # the PC's routes; a phone has no P2P
        switch.debrid_name = lambda: ''
        more = {'pool': [], 'hosted': lambda request, cancel=None, log=None: free.Scan(found), 'windows': card is not None}
        if card is not None:
            card.store = store
            more['last_ops'] = card
        if cancel is not None:
            more['cancel'] = cancel
        if peers is not None:
            more.update(peers=peers, hosted=lambda request, cancel=None, log=None: None)
            switch.on = switch.peers = lambda profile=None: True
        main = te.Main('run_main')
        with mock.patch.object(te, 'fake_kodi', kodi), mock.patch.dict(sys.modules, {'p2p_switch': switch}):
            result, calls, error = main.run_main(te.Main.ARGV, main.deps(**more))
        self.assertIsNone(error)
        return calls, store

    def test_back_during_the_search_is_told(self):
        calls, store = self.run_app(cancel=lambda: True)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertIn(FLAG, store)

    def test_nothing_found_is_not_a_cancel(self):
        calls, store = self.run_app()
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertNotIn(FLAG, store)

    def test_our_last_resort_card_is_told(self):
        card = Card()
        calls, store = self.run_app(card=card)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(card.seen, [True])

    def test_the_same_card_on_a_phone_is_told(self):
        card = Card()
        calls, store = self.run_app(card=card, pc=False)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(card.seen, [True])

    def test_our_no_sources_card_is_told(self):
        card = Card(state='on')
        calls, store = self.run_app(card=card)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertEqual(card.seen, [True])

    def test_our_older_no_sources_card_is_told(self):
        card = Card(state=None)      # the last-resort card failed: the open card says No sources found and stays until Close
        calls, store = self.run_app(card=card)
        self.assertEqual(card.ended, ['none'])
        self.assertIn(FLAG, store)

    def test_a_card_that_cannot_open_is_not_told(self):
        for state in ('off', 'on'):
            calls, store = self.run_app(card=Card(state=state, broken=True))
            self.assertEqual(calls['resolved'], [(7, False)])
            self.assertNotIn(FLAG, store)

    def test_two_failed_starts_in_a_row_are_both_told(self):
        store = {}
        for _ in range(2):
            card = Card()
            self.run_app(card=card, store=store)
            self.assertEqual(card.seen, [True])
            store.pop(FLAG)      # held_back.py takes it

    def test_a_cancel_on_the_p2p_card_is_told_again_when_kodi_is_answered(self):
        store = {}

        def peers(selected, request, cancel):      # Cancel pressed, then an engine cleanup longer than held_back.py waits
            sys.modules['own_play'].person_cancelled()
            store.pop(FLAG)
        calls, store = self.run_app(store=store, peers=peers)
        self.assertEqual(calls['resolved'], [(7, False)])
        self.assertIn(FLAG, store)

    def test_a_p2p_attempt_nobody_cancelled_tells_nothing(self):
        calls, store = self.run_app(peers=lambda selected, request, cancel: None)
        self.assertNotIn(FLAG, store)

    def test_a_play_that_starts_tells_nothing(self):
        calls, store = self.run_app(found=free.FOUND)
        self.assertNotIn(FLAG, store)


class TheP2PQuestion(unittest.TestCase):
    def direct(self, raises):
        store = {}

        def gate(stream=False):
            raise raises
        gui = types.SimpleNamespace(Window=lambda ident: Window(store))
        xbmc = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, sleep=lambda ms: None)
        stubs = {name: types.ModuleType(name) for name in ('elementum_download', 'backup_playback', 'p2p_rules', 'debrid_account', 'source_contract', 'flow_trace', 'p2p_engine_rest')}
        stubs['flow_trace'].begin = stubs['flow_trace'].mark = lambda *a, **k: None
        stubs['elementum_download']._torrent_gate = gate
        stubs.update(xbmcgui=gui, xbmc=xbmc, xbmcaddon=types.ModuleType('xbmcaddon'))
        with mock.patch.dict(sys.modules, stubs):
            import provider_fallback_hooks
            try:
                return provider_fallback_hooks.direct({'candidate': {}}, {}), store
            except ValueError:
                return 'raised', store

    @unittest.skipUnless(os.name == 'nt', 'a phone has no P2P and asks nothing')
    def test_cancel_on_the_torrent_question_is_told(self):
        Canceled = type('Canceled', (Exception,), {})
        answer, store = self.direct(Canceled())
        self.assertEqual(answer, False)
        self.assertIn(FLAG, store)

    def test_a_fault_at_the_question_is_not_a_cancel(self):
        answer, store = self.direct(ValueError())
        self.assertNotIn(FLAG, store)


class TheWatcher(unittest.TestCase):
    def run_watch(self, store, heading='Playback failed', ticks=5):
        done, left = [], [ticks]
        xbmc = types.SimpleNamespace(getCondVisibility=lambda text: text == 'Window.IsActive(okdialog)' and not done,
                                     getInfoLabel=lambda text: heading if text == 'Control.GetLabel(1)' else '',
                                     getLocalizedString=lambda n: 'Playback failed', executebuiltin=done.append)

        def wait(seconds):
            left[0] -= 1
            return left[0] < 0
        held_back.run(xbmc, types.SimpleNamespace(Window=lambda ident: Window(store)), types.SimpleNamespace(waitForAbort=wait), lambda text: None)
        return done

    def test_after_a_cancel_the_box_is_closed(self):
        store = {FLAG: '1'}
        self.assertEqual(self.run_watch(store), ['Dialog.Close(okdialog,true)'])
        self.assertNotIn(FLAG, store)

    def test_without_a_cancel_the_box_stays(self):
        self.assertEqual(self.run_watch({}), [])

    def test_another_ok_box_stays(self):
        self.assertEqual(self.run_watch({FLAG: '1'}, heading='Update failed'), [])


if __name__ == '__main__':
    unittest.main()

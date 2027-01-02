"""The stream cards on the approved order (Sir 2026-12-25): debrid first -> a hosted file (no question) -> another signed-in debrid service (the person picks on the last card) -> P2P
last, never by itself. What the card says while it looks, which route opens a card, and that nothing starts or shows after a cancel. Host only: a fake card, fake scan, no site, no Kodi."""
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
sys.path.insert(0, HERE)
import p2p_cards  # noqa: E402
import stream_quality  # noqa: E402
import test_own_pipeline_edges as te  # noqa: E402
from test_own_pipeline import Service, row  # noqa: E402
import hosted_sources as hs  # noqa: E402

FOUND = {'url': 'https://files.example/film.mp4', 'headers': {}, 'size': 3 << 30, 'type': 'video/mp4', 'quality': '720p', 'name': 'x', 'site': 'archive', 'subtitles': []}
import p2p_ask  # noqa: E402
p2p_ask.asking = lambda profile=None: False      # these plays are past the P2P question (board p2p-ask-01); test_p2p_ask.py covers it
assert p2p_cards.Last      # the real module is loaded here, before any test swaps p2p_switch for a fake
LINE = 'Looking for a hosted file · may take up to 30 seconds'


class Sheet(object):
    """A card that writes down what happens to it. `answers`: what message() returns, one per call (default: the last button). `cancel_at`: the event after which Back is pressed."""
    made = []

    def __init__(self, *args, **kwargs):
        self.events = Sheet.log
        self.answers = list(Sheet.answers)
        self._cancelled = False
        self.messages = []
        Sheet.made.append(self)
        self.events.append('card')

    def open(self):
        self.events.append('open')

    def close(self):
        self.events.append('close')      # the app closing its card is NOT a cancel: only Back / Cancel on it set the flag (as the real Sheet)

    def cancelled(self):
        return self._cancelled

    def note_line(self, text):
        self.events.append('line:' + text)

    def message(self, heading, body, buttons, **kwargs):
        self.events.append('message:' + heading)
        self.messages.append((heading, body, list(buttons)))
        if Sheet.press_back:
            self._cancelled = True
            return 0
        return self.answers.pop(0) if self.answers else len(buttons)

    def wait(self, *a, **k):      # the quality asked: the top box
        return '1080p'

    ask = wait

    def end(self, kind):
        self.events.append('end:' + kind)

    def wait_closed(self, *a, **k):
        return None

    def __getattr__(self, name):      # fill, pick, wait, ask, set_art, refresh, search_again...: nothing to show on a fake
        if name.startswith('__'):
            raise AttributeError(name)
        return lambda *a, **k: None


class Ops(object):
    """What p2p_cards.Last asks of the app, answered by the test."""
    def __init__(self, events, signed=(), current='', state='off', on_state=None):
        self.events, self._signed, self._current, self._state, self.ran, self.used = events, list(signed), current, state, [], []
        self.on_state = on_state

    def state(self):
        if self.on_state:
            self.on_state()      # the first thing the last-resort check asks: a cancel can come in right here
        return self._state

    def signed(self):
        return list(self._signed)

    def current(self):
        return self._current

    def use(self, service):
        self.used.append(service)
        return True

    def remember(self, values):
        pass

    def line(self, text):
        pass

    def run(self, action):
        self.ran.append(action)

    def sheet(self, values):
        self.events.append('own card')
        return Sheet()


class Scan(object):
    def __init__(self, found, events, on_wait=None, ignore_check=False):
        self.found, self.events, self.on_wait, self.ignore_check, self.stopped = found, events, on_wait, ignore_check, False

    def wait(self, hold, check=None):
        self.events.append('wait')
        if self.on_wait:
            self.on_wait()
        if check is not None and not self.ignore_check and check():
            self.stopped = True
            return None
        return self.found

    def stop(self):
        self.stopped = True


class Cards(unittest.TestCase):
    def go(self, rows=None, found=None, pool=None, p2p_on=False, extra='', windows=True, signed=(), current=None, answers=(), cancel=None, back_on=None, on_wait=None, ignore_check=False,
           back_on_message=False, peers=None, on_state=None):
        """-> (events, calls, ops, scans). pool: the services signed in and on (default: one). back_on: an event name; the card's Back is pressed right after it."""
        events = []
        Sheet.log, Sheet.answers, Sheet.press_back, Sheet.made = events, list(answers), back_on_message, []
        scans = []
        pool = [Service('torbox', cached={'a' * 40})] if pool is None else pool
        names = [getattr(s, 'name', '') for s in pool]
        ops = Ops(events, signed=signed or names, current=(names[0] if names else '') if current is None else current, state='on' if p2p_on else 'off', on_state=on_state)

        def search(request, cancel=None, timeout=0, on_early=None):
            events.append('search')
            return ('ok', rows, {}) if rows else ('ok', [], {})

        def hosted(request, cancel=None, log=None):
            events.append('hosted')

            def flip():
                if on_wait == 'back':
                    for card in Sheet.made:
                        card._cancelled = True
                elif on_wait:
                    on_wait()
            scan = Scan(found, events, on_wait=flip, ignore_check=ignore_check)
            scans.append(scan)
            return scan
        more = {'pool': pool, 'search': search, 'hosted': hosted, 'peers': peers or (lambda *a, **k: events.append('peers')), 'fallback': lambda v: events.append('fallback'),
                'last_ops': ops, 'windows': windows}
        if cancel is not None:
            more['cancel'] = cancel
        switch = types.ModuleType('p2p_switch')
        switch.path = lambda profile=None: ''
        switch.on = lambda profile=None: p2p_on
        switch.peers = lambda profile=None: False
        if not pool and not p2p_on:
            more['choose'] = None      # what own_play does itself with no account and P2P off (peers_only): no quality card, so a card of its own opens for the hosted search
        main = te.Main('run_main')
        argv = list(te.Main.ARGV)
        argv[2] = argv[2] + extra
        hs.forget_memory()
        with mock.patch.dict(sys.modules, {'p2p_switch': switch}), mock.patch.object(stream_quality, 'Sheet', Sheet), mock.patch.object(stream_quality, 'auto_on', lambda visible=None: False):
            result, calls, error = main.run_main(argv, main.deps(**more))
        self.assertIsNone(error)
        return events, calls, ops, scans

    def first_card(self, hosted, extra='', only=True):
        """Nobody signed in, P2P off, as in the app: own_play finds that out itself. -> events."""
        import own_play
        events = []
        Sheet.log, Sheet.answers, Sheet.press_back, Sheet.made = events, [], False, []
        main = te.Main('run_main')
        deps = main.deps(hosted=lambda request, cancel=None, log=None: events.append('hosted') or hosted(events), last_ops=Ops(events), windows=True, peers=lambda *a: None)
        for name in ('pool', 'token', 'resolve', 'search'):
            del deps[name]
        argv = list(te.Main.ARGV)
        argv[2] += extra
        import own_pipeline
        asked = own_pipeline.request_from_params
        none = types.SimpleNamespace(services=lambda **k: [], signed_in=lambda profile=None: False)
        switch = types.ModuleType('p2p_switch')
        switch.path, switch.on, switch.peers = (lambda profile=None: ''), (lambda profile=None: False), (lambda profile=None: False)
        hs.forget_memory()
        with mock.patch.dict(sys.modules, {'p2p_switch': switch, 'debrid_pick': none, 'debrid_token': types.SimpleNamespace(get=lambda: '')}), \
                mock.patch.object(stream_quality, 'Sheet', Sheet), mock.patch.object(stream_quality, 'auto_on', lambda visible=None: False), \
                mock.patch('importlib.reload', lambda module: module), mock.patch.object(own_play, 'peers_only', lambda: True), mock.patch.object(own_play, 'only_hosted', lambda: only), \
                mock.patch.object(own_play, 'load_ahead', lambda: events.append('loading')), \
                mock.patch.object(own_pipeline, 'request_from_params', lambda *a, **k: events.append('request') or asked(*a, **k)):
            result, calls, error = main.run_main(argv, deps)
        self.assertIsNone(error)
        return events, calls

    def test_the_card_opens_before_the_search_is_made_ready(self):
        """Laptop, 2026-12-31: 1.0 s from the closed sheet to this card, 0.3 of it getting the search ready first."""
        events, calls = self.first_card(lambda events: Scan(FOUND, events))
        self.assertEqual([e for e in events if e in ('loading', 'own card', 'request', 'hosted')], ['loading', 'own card', 'request', 'hosted'])
        self.assertEqual(events.count('open'), 1, 'one card, not a second one later')
        self.assertEqual(calls['resolved'][0], (7, True))
        self.assertIn('close', events)

    def test_it_opens_early_only_where_a_hosted_search_follows(self):
        for extra, only in (('&no_hosted=1', True), ('', False)):
            with self.subTest(extra=extra, only=only):
                events, _ = self.first_card(lambda events: Scan(FOUND, events), extra, only)
                self.assertNotIn('loading', events)
                if 'own card' in events:
                    self.assertLess(events.index('request'), events.index('own card'))

    def test_no_search_after_all_leaves_no_card_behind(self):
        events, calls = self.first_card(lambda events: None)
        self.assertEqual(events[events.index('own card'):][:3], ['own card', 'card', 'open'])
        self.assertIn('close', events[events.index('hosted'):])
        self.assertNotEqual(calls['resolved'][0], (7, True))

    def test_loading_ahead_never_says_a_word(self):
        import own_play
        seen = []

        def load(name):
            seen.append(name)
            raise ImportError(name)
        own_play.load_ahead(load).join(5)
        self.assertEqual(seen, ['hosted_sources'])

    def lines(self, events):
        return [e for e in events if e.startswith('line:')]

    # ---- debrid signed in --------------------------------------------------------------------------------------------------------------

    def test_r1_debrid_that_delivers_asks_no_hosted_site_and_shows_no_hosted_line(self):
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=FOUND)
        self.assertNotIn('hosted', events)
        self.assertEqual(self.lines(events), [])
        self.assertNotIn('message:Nothing was found', ' '.join(events))
        self.assertEqual(calls['resolved'][0], (7, True))

    def test_r2_debrid_has_nothing_so_the_hosted_file_is_looked_for_and_plays_without_a_question(self):
        events, calls, ops, scans = self.go(rows=None, found=FOUND)
        self.assertEqual([e for e in events if e in ('search', 'hosted', 'wait')], ['search', 'hosted', 'wait'], 'debrid first, then the hosted scan')
        self.assertEqual(self.lines(events)[0], 'line:' + LINE)
        self.assertLess(events.index('line:' + LINE), events.index('wait'), 'the card says it before the wait')
        self.assertEqual(self.lines(events).count('line:' + LINE), 1)
        self.assertFalse([e for e in events if e.startswith('message:')], 'no question')
        self.assertEqual(calls['resolved'][0], (7, True))
        self.assertEqual(ops.ran, [])

    def test_r3_debrid_and_hosted_both_end_with_nothing_the_last_card_offers_the_next_step_after_the_hosted_wait(self):
        events, calls, ops, scans = self.go(rows=None, found=None, signed=('torbox', 'realdebrid'), answers=[3])
        self.assertEqual(events.count('hosted'), 1)
        self.assertLess(events.index('wait'), [i for i, e in enumerate(events) if e.startswith('message:')][0])
        heading, body, buttons = Sheet.made[0].messages[0]
        self.assertIn('TorBox', body)
        self.assertIn('Real-Debrid', ' '.join(buttons), 'the other signed-in service is offered')
        self.assertNotIn('peers', events, 'P2P never by itself')
        self.assertEqual(ops.ran, [])

    def test_r4_the_retry_with_another_service_asks_no_hosted_site_again_and_carries_both_values(self):
        events, calls, ops, scans = self.go(rows=None, found=None, signed=('torbox', 'realdebrid'), answers=[1])
        self.assertEqual(events.count('hosted'), 1)
        self.assertEqual(len(ops.ran), 1)
        self.assertIn('tried=torbox', ops.ran[0])
        self.assertIn('no_hosted=1', ops.ran[0])
        # the retry itself: the service already tried is left out, nothing hosted is asked again
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[Service('torbox'), Service('realdebrid', cached={'a' * 40})], current='realdebrid',
                                            extra='&tried=torbox&no_hosted=1')
        self.assertNotIn('hosted', events)
        self.assertEqual(self.lines(events), [])
        self.assertEqual(calls['resolved'][0], (7, True))

    # ---- nobody signed in ---------------------------------------------------------------------------------------------------------------

    def test_r5_nobody_signed_in_and_p2p_off_a_card_of_its_own_says_the_line_and_the_hosted_file_plays(self):
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=False)
        self.assertEqual(events[:5], ['hosted', 'own card', 'card', 'open', 'line:' + LINE], 'the scan starts, the card opens at once and says what is being looked for')
        self.assertNotIn('search', events, 'no torrent search')
        self.assertNotIn('peers', events)
        self.assertEqual(calls['resolved'][0], (7, True))
        self.assertIn('close', events, 'the card this play opened is closed again')
        self.assertEqual(events.count('own card'), 1)

    def test_r5_nobody_signed_in_and_nothing_hosted_the_same_card_says_so_then_closes(self):
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=None, pool=[], current='', p2p_on=False)
        self.assertEqual(events.count('own card'), 1, 'one card for the search and the answer')
        self.assertTrue([e for e in events if e.startswith('message:')])
        self.assertNotIn('search', events)
        self.assertNotIn('peers', events)
        self.assertNotIn('fallback', events)
        self.assertIn('close', events[events.index([e for e in events if e.startswith('message:')][0]):])
        self.assertEqual(ops.ran, [])

    def test_r6_p2p_on_nobody_signed_in_hosted_first_on_the_quality_card_and_the_peers_follow_only_without_a_file(self):
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=True)
        self.assertEqual(events.count('own card'), 0, 'the quality card is the one that is open')
        self.assertIn('line:' + LINE, events)
        self.assertNotIn('peers', events)
        self.assertNotIn('search', events)
        events, calls, ops, scans = self.go(rows=[row('a', '1080p', 2, 5)], found=None, pool=[], current='', p2p_on=True)
        self.assertLess(events.index('wait'), events.index('search'), 'hosted before the peers route')
        self.assertIn('peers', events)

    # ---- not Windows ---------------------------------------------------------------------------------------------------------------------

    def test_r7_a_phone_shows_the_hosted_line_and_the_last_card_like_the_pc(self):      # Version 1.5, board mobile-02
        import own_play
        for kwargs in (dict(pool=[], current='', p2p_on=False), dict(rows=None, found=None, signed=('torbox', 'realdebrid'))):
            events, calls, ops, scans = self.go(windows=False, **dict(dict(rows=[row('a', '1080p', 2, 5)], found=None), **kwargs))
            self.assertEqual(self.lines(events), ['line:' + own_play.HOSTED_LINE], kwargs)
            self.assertEqual(len([e for e in events if e.startswith('message:')]), 1, kwargs)
            self.assertNotIn('peers', events, kwargs)

    # ---- cancel at each step ------------------------------------------------------------------------------------------------------------

    def test_c1_a_cancel_before_the_scan_shows_nothing_and_asks_nothing(self):
        for kwargs in (dict(rows=None, found=FOUND), dict(rows=None, found=FOUND, pool=[], current='', p2p_on=False), dict(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=True)):
            events, calls, ops, scans = self.go(cancel=lambda: True, **kwargs)
            self.assertEqual(self.lines(events), [], kwargs)
            self.assertNotIn('own card', events)
            self.assertFalse([e for e in events if e.startswith('message:')])
            self.assertNotIn('peers', events)
            self.assertNotIn('fallback', events)
            self.assertEqual(ops.ran, [])
            self.assertEqual(calls['notes'], [])

    def test_c2_back_on_the_card_while_the_hosted_scan_runs_stops_the_scan_and_nothing_follows(self):
        for kwargs in (dict(rows=None, found=FOUND), dict(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=False),
                       dict(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=True)):
            events, calls, ops, scans = self.go(on_wait='back', **kwargs)
            self.assertTrue(scans and scans[0].stopped, 'the scan is stopped from the card: %s' % (kwargs,))
            self.assertFalse(calls['resolved'] and calls['resolved'][0][1], 'no play: %s' % (kwargs,))
            self.assertFalse([e for e in events if e.startswith('message:')], 'no last card after a cancel: %s' % (kwargs,))
            self.assertNotIn('peers', events)
            self.assertNotIn('fallback', events)
            self.assertEqual(ops.ran, [])
            self.assertEqual(calls['notes'], [])

    def test_c3_back_in_the_moment_the_file_arrives_does_not_play_it(self):
        for kwargs in (dict(rows=None, found=FOUND), dict(rows=[row('a', '1080p', 2, 5)], found=FOUND, pool=[], current='', p2p_on=False)):
            events, calls, ops, scans = self.go(on_wait='back', ignore_check=True, **kwargs)
            self.assertFalse(calls['resolved'] and calls['resolved'][0][1], 'the file came back, the card was cancelled: not played: %s' % (kwargs,))
            self.assertFalse([e for e in events if e.startswith('message:')])
            self.assertEqual(ops.ran, [])

    def test_c4_back_on_the_last_card_starts_nothing(self):
        events, calls, ops, scans = self.go(rows=None, found=None, signed=('torbox', 'realdebrid'), back_on_message=True)
        self.assertEqual(ops.ran, [], 'no retry, no page')
        self.assertEqual(ops.used, [])
        self.assertEqual(len([e for e in events if e.startswith('message:')]), 1)
        self.assertNotIn('peers', events)

    def test_c5_a_cancel_after_the_scan_ended_with_nothing_shows_no_last_card(self):
        flag = {'back': False}
        events, calls, ops, scans = self.go(rows=None, found=None, signed=('torbox', 'realdebrid'), on_wait=lambda: flag.update(back=True), cancel=lambda: flag['back'])
        self.assertFalse([e for e in events if e.startswith('message:')])
        self.assertEqual(ops.ran, [])
        self.assertNotIn('peers', events)

    # ---- the card stays up for the peers route; a cancel just before the end ----------------------------------------------------------------

    P2P_ON = dict(rows=[row('a', '1080p', 2, 5)], found=None, pool=[], current='', p2p_on=True)

    def test_n1_the_card_stays_up_while_the_peers_route_runs_and_closes_on_every_exit(self):
        seen = {}

        def peers(selected, request, cancel):
            seen['closed_before'] = 'close' in Sheet.log
            seen['has_close_card'] = callable(selected.get('close_card'))
            Sheet.log.append('peers')
            return False
        events, calls, ops, scans = self.go(peers=peers, **self.P2P_ON)
        self.assertEqual(seen, {'closed_before': False, 'has_close_card': True}, 'the quality card is still open when the torrent question starts, and the P2P side can close it')
        self.assertIn('close', events[events.index('peers'):], 'closed when peers() returns, whatever it answered')

    def test_n2_the_app_closing_the_card_is_not_a_cancel_and_p2p_goes_on(self):
        seen = {}

        def peers(selected, request, cancel):
            Sheet.log.append('peers')
            selected['close_card']()
            Sheet.log.append('card closed by the app')
            seen['cancelled_after'] = bool(cancel())      # what the VPN check, the question and the engine wait read
            Sheet.log.append('p2p went on')
            return 'another'
        events, calls, ops, scans = self.go(peers=peers, **self.P2P_ON)
        self.assertFalse(seen['cancelled_after'], 'closing the card ourselves is not Back')
        self.assertIn('p2p went on', events)
        self.assertEqual(events.count('close'), 1, 'closed once, not again at the exit')
        self.assertIn('fallback', events, 'the answer after the app closed the card is still honoured')

    def test_n3_back_on_the_card_during_the_peers_route_is_seen_by_the_cancel_it_is_given(self):
        seen = {}

        def peers(selected, request, cancel):
            Sheet.log.append('peers')
            for card in Sheet.made:
                card._cancelled = True      # the person presses Back during the torrent question
            seen['cancelled'] = bool(cancel())
            return False
        events, calls, ops, scans = self.go(peers=peers, **self.P2P_ON)
        self.assertTrue(seen['cancelled'])

    def test_n5_the_p2p_question_that_cannot_be_shown_starts_no_peers_and_no_torrent_search(self):
        """The question comes before anything torrent. This sheet cannot show it (it has no question in it), and that is never a yes."""
        with mock.patch.object(p2p_ask, 'asking', lambda profile=None: True):
            events, calls, ops, scans = self.go(**self.P2P_ON)
        self.assertIn('wait', events, 'the hosted files were asked first')
        for never in ('search', 'peers', 'fallback'):
            self.assertNotIn(never, events)
        self.assertIn('close', events)

    def test_n4_a_cancel_in_the_last_resort_check_ends_the_play_no_peers_no_question(self):
        flip = lambda: [setattr(card, '_cancelled', True) for card in Sheet.made]
        events, calls, ops, scans = self.go(on_state=flip, **self.P2P_ON)
        self.assertNotIn('peers', events, 'nothing is offered after a cancel')
        self.assertNotIn('fallback', events)
        self.assertEqual(ops.ran, [])
        self.assertFalse([e for e in events if e.startswith('message:')])
        self.assertEqual(calls['notes'], [])
        self.assertIn('close', events)


if __name__ == '__main__':
    unittest.main()

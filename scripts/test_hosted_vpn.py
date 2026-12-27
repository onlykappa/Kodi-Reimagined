"""Board v1.2/popups-08-vpn-off-hosted: a free source refused the VPN and nothing else turned up. The refusal is a made-up answer; nothing is asked of any site."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/ui', 'scripts'):
    sys.path.insert(0, str(ROOT / folder))
import free_http
import hosted_sources
import hosted_transport
import hosted_vpn as hv
import p2p_ask
import reimagined_words as words
import stremio_111477 as site
import stremio_source as ss
import test_free_route as route
import test_stremio_source as fixtures
import win_dialogs

VALUES = {'type': 'movie', 'tmdb': '1', 'title': 'Old Film'}
NOTICE = fixtures.stream('https://st.111477.xyz/slowdown', title='\u26d4 Spammy IP \u2014 st.111477.xyz/slowdown')


class Ops(object):
    """The PC as the card sees it: `p2p` the switch, `engine` whether it is up, `going` the running downloads, `vpn` what the adapters show at each look."""
    def __init__(self, answers, p2p=False, engine=False, going=(), vpn=(False,), stops=True, holds=True):
        self.answers, self.p2p, self.engine, self.going, self.vpn = list(answers), p2p, engine, list(going), list(vpn)
        self.stops, self.holds, self.now = stops, holds, 0
        self.cards, self.retried, self.turned, self.held, self.said = [], [], 0, [], []

    log = lambda self, text: self.said.append(text)
    p2p_on = lambda self: self.p2p
    engine_up = lambda self: self.engine
    downloads = lambda self: list(self.going) if self.engine else []
    busy = lambda self, on: None
    clock = lambda self: self.now
    vpn_on = lambda self: self.vpn.pop(0) if len(self.vpn) > 1 else self.vpn[0]
    retry = lambda self, values: self.retried.append(values)

    def sleep(self, seconds):
        self.now += seconds

    def keep(self, idents):
        if self.holds:
            self.held += idents
        return self.holds

    def turn_off(self):
        self.turned += 1
        self.p2p = False
        if self.stops:
            self.engine = False

    def card(self, title, body, upper, lower, note='', status=''):
        self.cards.append({'title': title, 'body': body, 'pills': (upper, lower), 'note': note, 'status': status, 'p2p': self.p2p, 'engine': self.engine})
        return self.answers.pop(0) if self.answers else -1

    def titles(self):
        return [c['title'] for c in self.cards]


class Screens(unittest.TestCase):
    def test_screen_1_has_the_boards_words_and_close_does_nothing_else(self):
        for answer in (1, -1):
            ops = Ops([answer])
            hv.show(VALUES, ops)
            self.assertEqual(ops.titles(), [hv.OFF_TITLE])
            self.assertEqual(ops.cards[0]['pills'], ('Try again', 'Close'))
            self.assertEqual(ops.cards[0]['note'], hv.HOME_LINE + '\n' + hv.P2P_LINE)
            self.assertEqual((ops.cards[0]['status'], ops.retried, ops.turned), ('', [], 0))

    def test_try_again_with_the_vpn_still_on_keeps_the_card_and_asks_nothing(self):
        ops = Ops([0, 0, 0], vpn=(True, True, False))
        hv.show(VALUES, ops)
        self.assertEqual([c['status'] for c in ops.cards], ['', hv.STILL_ON, hv.STILL_ON])
        self.assertEqual(ops.retried, [VALUES])

    def test_p2p_on_comes_first_and_screen_1_only_once_it_is_really_off(self):
        ops = Ops([0, 1], p2p=True, engine=True)
        hv.show(VALUES, ops)
        self.assertEqual(ops.titles(), [hv.P2P_TITLE, hv.OFF_TITLE])
        self.assertEqual(ops.cards[0]['pills'], ('Turn P2P off', 'Close'))
        self.assertEqual((ops.cards[1]['p2p'], ops.cards[1]['engine']), (False, False))

    def test_close_on_screen_3_leaves_p2p_alone(self):
        for answer in (1, -1):
            ops = Ops([answer], p2p=True, engine=True)
            hv.show(VALUES, ops)
            self.assertEqual((ops.turned, ops.p2p, ops.titles()), (0, True, [hv.P2P_TITLE]))

    def test_an_engine_that_will_not_end_never_shows_the_vpn_off_words(self):
        ops = Ops([0, 0, 1], p2p=True, engine=True, stops=False)
        hv.show(VALUES, ops)
        self.assertNotIn(hv.OFF_TITLE, ops.titles())
        self.assertNotIn(hv.OFF_BODY, [c['body'] for c in ops.cards])
        self.assertGreaterEqual(ops.now, hv.STOP_WAIT)

    def test_an_engine_still_up_with_the_switch_off_is_screen_3_too(self):
        ops = Ops([1], p2p=False, engine=True)
        hv.show(VALUES, ops)
        self.assertEqual(ops.titles(), [hv.P2P_TITLE])

    def test_screen_4_keeps_downloading_on_the_upper_pill_and_on_back(self):
        for answer in (0, -1):
            ops = Ops([answer], p2p=True, engine=True, going=['a' * 40])
            hv.show(VALUES, ops)
            self.assertEqual(ops.titles(), [hv.STOP_TITLE])
            self.assertEqual((ops.cards[0]['pills'], ops.cards[0]['status']), (('Keep downloading', 'Stop it and turn P2P off'), hv.GOING))
            self.assertEqual((ops.turned, ops.held, ops.p2p), (0, [], True))

    def test_stopping_holds_the_download_first_and_then_shows_screen_1(self):
        ops = Ops([1, 1], p2p=True, engine=True, going=['a' * 40])
        hv.show(VALUES, ops)
        self.assertEqual((ops.held, ops.turned, ops.titles()), (['a' * 40], 1, [hv.STOP_TITLE, hv.OFF_TITLE]))
        self.assertFalse(ops.p2p, 'and it stays off: nothing in this card ever turns P2P on')

    def test_a_download_that_cannot_be_held_leaves_p2p_on(self):
        ops = Ops([1, 0], p2p=True, engine=True, going=['a' * 40], holds=False)
        hv.show(VALUES, ops)
        self.assertEqual((ops.turned, ops.titles()), (0, [hv.STOP_TITLE, hv.STOP_TITLE]))


class RunningDownloads(unittest.TestCase):
    def test_only_going_downloads_count(self):
        rows = [{'id': 'a' * 40, 'status': 'Downloading', 'progress': 12}, {'id': 'b' * 40, 'status': 'Paused', 'progress': 5},
                {'id': 'c' * 40, 'status': 'Seeding', 'progress': 100}, {'id': 'd' * 40, 'status': 'Downloading', 'progress': 40},
                {'id': 'e' * 40, 'status': 'Queued', 'status_code': 8, 'progress': 0}]
        fakes = {'engine_want': types.SimpleNamespace(off=lambda: False), 'notices': types.SimpleNamespace(torrent_list=lambda ttl=0: rows),
                 'p2p_streams': types.SimpleNamespace(hashes=lambda where: {'d' * 40}, theirs=lambda where, ident: False),
                 'p2p_test': types.SimpleNamespace(TEST_HASH='f' * 40)}
        ops = hv.Ops()
        ops._profile = lambda: 'nowhere'
        with mock.patch.dict(sys.modules, fakes):
            self.assertEqual(ops.downloads(), ['a' * 40])


class HeldForReal(unittest.TestCase):
    def test_every_going_download_is_written_down_by_the_real_holding_file(self):
        import engine_want
        import notices
        import p2p_held
        rows = [{'id': 'a' * 40, 'status': 'Downloading', 'progress': 12, 'name': 'x'}, {'id': 'b' * 40, 'status': 'Stalled', 'progress': 100, 'name': 'y'}]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(engine_want, 'off', return_value=False), \
                mock.patch.object(notices, 'torrent_list', lambda *a, **k: rows), mock.patch.object(p2p_held, 'folder', return_value=folder):
            ops = hv.Ops()
            ops._profile = lambda: folder
            going = ops.downloads()
            self.assertEqual(going, ['a' * 40, 'b' * 40])
            self.assertTrue(ops.keep(going))
            self.assertFalse(ops.keep(going + ['c' * 40]), 'one the engine does not list is not held')


class EngineGone(unittest.TestCase):
    def up(self, state, answers=False):
        fakes = {'engine_want': types.SimpleNamespace(state=lambda: state, OFF='off'), 'elementum_engine': types.SimpleNamespace(running=lambda: answers)}
        with mock.patch.dict(sys.modules, fakes):
            return hv.Ops().engine_up()

    def test_only_off_is_off_and_without_a_word_the_engine_is_asked(self):
        for state in ('up', 'starting', 'stopping', 'failed'):
            self.assertTrue(self.up(state), state)
        self.assertFalse(self.up('off', answers=True))
        self.assertEqual((self.up('', answers=True), self.up('', answers=False)), (True, False))


class Refusal(unittest.TestCase):
    def test_the_scan_says_the_vpn_was_refused(self):
        ss._rest.clear()
        ss._budgets.clear()
        world, notes = fixtures.World([fixtures.answer(NOTICE)], {}), {}
        with tempfile.TemporaryDirectory() as profile, mock.patch.object(free_http, 'fallback_check', return_value=(free_http.OK, '')), \
                mock.patch.object(hosted_transport, 'ready', return_value=True):
            self.assertEqual(ss.scan(fixtures.MOVIE, endpoints=[site.ENDPOINT], fetch=world.fetch, probe=world.probe, profile=profile, min_bytes=0, notes=notes), [])
        self.assertEqual(notes, {'vpn_refused': True})
        self.assertEqual(world.probes, [])

    def test_the_running_scan_hands_it_on_and_does_not_call_it_a_clean_nothing(self):
        outcome = {}

        def refused(request, fetch, cancel, log, clock, seconds, now, profile, has_debrid, last_resort, notes):
            notes['vpn_refused'] = True
        with mock.patch.object(hosted_sources, '_scan', refused):
            self.assertIsNone(hosted_sources.scan(VALUES, outcome=outcome))
            run = hosted_sources.Scan(VALUES)
            run._thread.join(5)
        self.assertEqual((outcome['vpn_refused'], outcome['clean_none']), (True, False))
        self.assertTrue(run.vpn_refused)


class Play(unittest.TestCase):
    """The free route through own_play.main, as test_free_route drives it."""
    def play(self, refused, found=None, p2p_on=False, values_extra=''):
        ops, seen = Ops([1]), {'nothing_found': []}

        class Scan(route.Scan):
            vpn_refused = refused
        real = route.Scan
        import p2p_cards
        import test_own_pipeline_edges as te

        def nothing_found(values, sheet, done, last, shown=lambda: None):
            seen['nothing_found'].append(values.get(hv.RETRY))
            done()
            return True
        deps_extra = {'vpn_card_ops': ops, 'windows': True}
        argv = list(te.Main.ARGV)
        argv[2] = argv[2] + values_extra
        original = te.Main.deps
        with mock.patch.object(route, 'Scan', Scan), mock.patch.object(p2p_cards, 'nothing_found', nothing_found), \
                mock.patch.object(te.Main, 'deps', lambda self, **more: original(self, **dict(more, **deps_extra))), mock.patch.object(te.Main, 'ARGV', argv):
            spy, calls, result = route.FreeRoute('run_app').run_app(found=found, p2p_on=p2p_on)
        self.assertIsNot(real, Scan)
        return ops, seen, calls

    def test_a_refusal_with_nothing_else_shows_the_card_and_no_other_notice(self):
        ops, seen, calls = self.play(refused=True)
        self.assertEqual(ops.titles(), [hv.OFF_TITLE])
        self.assertEqual((calls['resolved'], calls['notes'], seen['nothing_found']), ([(7, False)], [], []))

    def test_a_file_found_elsewhere_plays_and_no_card_shows(self):
        ops, seen, calls = self.play(refused=True, found=route.FOUND)
        self.assertEqual((ops.cards, calls['resolved'][0]), ([], (7, True)))

    def test_no_refusal_keeps_the_usual_answer(self):
        ops, seen, calls = self.play(refused=False)
        self.assertEqual((ops.cards, seen['nothing_found']), ([], []))

    def test_nothing_found_after_try_again_is_the_approved_no_sources_card(self):
        ops, seen, calls = self.play(refused=False, values_extra='&vpn_off=1')
        self.assertEqual((ops.cards, seen['nothing_found']), ([], ['1']))


class CardFile(unittest.TestCase):
    def test_every_language_has_every_word_and_a_layout_for_it(self):
        import confirmsheet
        import reimagined_wordsui as wordsui
        shown = [hv.OFF_TITLE, hv.OFF_BODY, hv.HOME_LINE, hv.P2P_LINE, hv.STILL_ON, hv.P2P_TITLE, hv.NEVER_BODY, hv.STOP_TITLE, hv.GOING,
                 'Try again', 'Close', 'Turn P2P off', 'Keep downloading', 'Stop it and turn P2P off']
        for code in words.NATIVE:
            if code == words.ENGLISH:
                table = {english: english for english in shown}
            else:
                table = {english: other for _, ctx, english, other in words.entries(str(wordsui.LANGUAGE_DIR / code / 'strings.po')) if not ctx}
            self.assertEqual([w for w in shown if not table.get(w)], [], code)
            note = table[hv.HOME_LINE] + '\n' + table[hv.P2P_LINE]
            for title, body, small, status in ((hv.OFF_TITLE, hv.OFF_BODY, note, ''), (hv.OFF_TITLE, hv.OFF_BODY, note, table[hv.STILL_ON]),
                                               (hv.P2P_TITLE, hv.NEVER_BODY, '', ''), (hv.STOP_TITLE, hv.NEVER_BODY, '', table[hv.GOING])):
                shape = win_dialogs.shape(table[title], table[body], small, status)
                self.assertIn(tuple(int(n) for n in shape.split('-')), confirmsheet.SHAPES, code)

    def test_the_card_is_drawn_and_the_other_cards_stay_away_from_it(self):
        import confirmsheet
        text = confirmsheet.window()
        tree = ET.fromstring(text)
        groups = [g for g in tree.iter('control') if g.get('type') == 'group' and g.find('visible') is not None]
        vpn = [g for g in groups if 'Confirm.shape' in g.find('visible').text]
        self.assertEqual(len(vpn), len(confirmsheet.SHAPES))
        for group in vpn:
            self.assertEqual([c.get('id') for c in group.iter('control') if c.get('type') == 'button'], ['9801', '9802'])
        for group in groups:      # every other card either needs a third button (the VPN card has none) or says it is not this kind
            rule = group.find('visible').text
            if group not in vpn and 'Confirm.size' in rule and not rule.startswith(confirmsheet.THREE):
                self.assertIn('!' + confirmsheet.VPN, rule)


if __name__ == '__main__':
    unittest.main()

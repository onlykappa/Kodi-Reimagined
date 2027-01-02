"""Repair system part 4 (1.4): two failed checks in a row and the site is repaired quietly; one at a time, only when quiet, at most once a day."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, types, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'migration', 'windows', 'service.kodi.windows.bootstrap'))
import test_repair_follow as follow
import check_verdict as v
import own_providers as op
import provider_autocheck as pa
import provider_checks
import provider_results as results
import self_repair as sr
import stream_providers as sp
import torrent_gate

NOW = 1_800_000_000


def failed(at, verdict=v.CHANGED, **more):
    return dict({'at': at, 'state': 'failed', 'verdict': verdict}, **more)


class Loop(follow.Folders):
    def setUp(self):
        super().setUp()
        self.done, self.calm, self.sends, self.answer = [], True, True, lambda at: failed(at)
        self.lines = []

    def do(self, profile, what, section, key, stop=None):
        self.done.append((what, key))
        if not self.sends:
            return False
        sp.save(self.root, dict(sp.load(self.root), **{key: self.answer(int(self.now))}))
        return True

    def look(self, now):
        self.now = now
        return sr.step(self.root, lambda: self.calm, self.lines.append, now=now, do=self.do)

    def one(self, record):
        sp.save(self.root, {'yts': record})

    def test_one_failure_is_checked_once_more_an_hour_later_and_two_are_repaired(self):
        self.one(failed(NOW))
        self.assertIsNone(self.look(NOW + 60))
        self.assertEqual(self.look(NOW + sr.CONFIRM), ('check', 'debrid', 'yts'))
        self.assertEqual(self.look(NOW + sr.CONFIRM + 60), ('repair', 'debrid', 'yts'))
        self.assertEqual(self.done, [('check', 'yts'), ('repair', 'yts')])
        self.assertIn('yts repaired by itself: failed', self.lines[-1])
        self.assertEqual(results.repairs(self.root, 'debrid', 'yts'), [])         # no address was tried by this fake
        self.assertEqual(results.last_run(self.root), {})                          # the page's own run line is left alone
        self.assertTrue(os.path.isfile(os.path.join(self.data, sr.FILE)))

    def test_two_checks_by_hand_are_two_checks_and_one_saved_check_counts_once(self):
        self.calm = False
        self.one(failed(NOW))
        self.look(NOW + 1)
        self.look(NOW + 2)
        self.assertEqual(sr._load(self.data)['debrid:yts']['fails'], 1)
        self.one(failed(NOW + 100))
        self.look(NOW + 101)
        self.calm = True
        self.assertEqual(self.look(NOW + 102), ('repair', 'debrid', 'yts'))

    def test_a_success_in_between_starts_again(self):
        self.calm = False
        for record in (failed(NOW), {'at': NOW + 1, 'state': 'working'}, failed(NOW + 2)):
            self.one(record)
            self.look(NOW + 3)
        self.assertEqual(sr._load(self.data)['debrid:yts']['fails'], 1)

    def test_a_dead_site_is_asked_at_most_once_a_day(self):
        self.one(failed(NOW))
        for minute in range(1, 24 * 60):
            self.look(NOW + minute * 60)
        self.assertEqual(self.done, [('check', 'yts'), ('repair', 'yts')])
        self.look(NOW + sr.EVERY + sr.CONFIRM + 120)
        self.assertEqual(self.done[-1], ('repair', 'yts'))
        self.assertEqual(len(self.done), 3)

    def test_nothing_while_the_app_is_in_use_or_for_what_cannot_be_mended(self):
        self.calm = False
        self.one(failed(NOW))
        self.look(NOW + sr.CONFIRM)
        self.assertEqual(self.done, [])
        self.calm = True
        for record in (failed(NOW, v.REFUSES), failed(NOW, v.NO_MATCH), failed(NOW, v.NO_ANSWER, alone=True), failed(NOW, v.NO_ANSWER), failed(NOW, off=True),
                       failed(NOW, wait_until=NOW + 10 ** 7), {'at': NOW, 'state': 'working'}):
            sr._save(self.data, {})
            self.one(record)
            for at in (NOW + 1, NOW + 2 * sr.CONFIRM):
                self.assertIsNone(self.look(at), record)
        self.one(failed(NOW, v.NO_ANSWER, alone=False))
        sr._save(self.data, {})
        self.assertTrue(self.look(NOW + sr.CONFIRM))

    def test_one_site_a_look_and_what_was_not_sent_is_not_counted(self):
        sp.save(self.root, {'yts': failed(NOW), 'eztv': failed(NOW)})
        self.sends = False
        self.assertIsNone(self.look(NOW + sr.CONFIRM))
        self.assertEqual(sorted(self.done), [('check', 'eztv'), ('check', 'yts')])      # each gets its turn
        self.sends = True
        self.look(NOW + sr.CONFIRM + 1)
        self.assertEqual(len(self.done), 3)

    def test_a_broken_file_of_its_own_is_nothing(self):
        for text in ('{', '[]', '{"debrid:yts": 3}', '{"debrid:yts": {"fails": "x"}}'):
            with open(os.path.join(self.data, sr.FILE), 'w') as handle:
                handle.write(text)
            self.one(failed(NOW))
            self.look(NOW + 1)


class Real(follow.Folders):
    def test_only_sites_with_another_way_are_in_it(self):
        keys = sr.sites()
        self.assertIn(('debrid', '1337x'), keys)
        self.assertIn(('sports', 'g'), keys)
        self.assertEqual([k for s, k in keys if s == 'hosted'], [k for k in sr.hp.KEYS if k not in ('archive', '111477')])

    def test_it_does_what_the_page_does_and_keeps_the_vpn_rule(self):
        with mock.patch.object(torrent_gate, 'may_search', return_value=False), mock.patch.object(provider_checks, 'check') as check:
            self.assertFalse(sr.act(self.root, 'repair', 'debrid', 'yts'))
            check.assert_not_called()
        with mock.patch.object(torrent_gate, 'may_search', return_value=True), mock.patch.object(provider_checks, 'check') as check:
            self.assertTrue(sr.act(self.root, 'repair', 'debrid', 'yts'))
            self.assertEqual((check.call_args[0][0], check.call_args[1]['repair']), (self.root, True))
        with mock.patch.object(sr.hp, 'check', return_value=('', {})) as check:
            sr.act(self.root, 'check', 'hosted', '4khdhub')
            self.assertEqual(check.call_args[0][0], self.data)
        with mock.patch.object(op, 'check', return_value={'at': NOW, 'state': 'listing', 'listed': 1}):
            self.assertTrue(sr.act(self.root, 'check', 'sports', 'g'))
        self.assertEqual(op.load(self.root)['g']['state'], 'listing')


class Stuck(follow.Folders):
    def test_one_that_cannot_be_sent_never_holds_up_the_others(self):
        """No debrid sign-in and the VPN off: the P2P site cannot be asked, the sports site behind it still is."""
        sp.save(self.root, {'1337x': failed(NOW)})
        op.save(self.root, {'g': failed(NOW)})
        with mock.patch.object(torrent_gate, 'may_search', return_value=False), mock.patch.object(provider_checks, 'check') as p2p, \
                mock.patch.object(op, 'check', return_value=failed(NOW + 10)):
            done = [sr.step(self.root, lambda: True, lambda text: None, now=NOW + sr.CONFIRM + n * 600) for n in range(8)]
        self.assertEqual(done[0], ('check', 'sports', 'g'))
        p2p.assert_not_called()
        self.assertNotIn('checked', sr._load(self.data)['debrid:1337x'])           # still its turn when the VPN is on

    def test_play_pressed_meanwhile_ends_it_and_the_saved_result_stays(self):
        import provider_addresses
        old = failed(NOW)
        sp.save(self.root, {'yts': dict(old)})
        sr._save(self.data, {'debrid:yts': {'seen': NOW, 'fails': 2}})
        calm = [True]

        def pressed(*a, **k):
            calm[0] = False                                                       # while the site is being asked
            return {'at': NOW + 99, 'state': 'working', 'found': 1, 'kind': 'canceled'}
        with mock.patch.object(torrent_gate, 'may_search', return_value=True), mock.patch.object(sp, 'check', side_effect=pressed), \
                mock.patch.object(provider_addresses, 'repair') as finder:
            sr.step(self.root, lambda: calm[0], lambda text: None, now=NOW + sr.CONFIRM)
        finder.assert_not_called()
        self.assertEqual(sp.load(self.root)['yts'], old)

    def test_the_stop_reaches_every_kind(self):
        stop = lambda: True
        sports = mock.Mock(return_value={'at': 1, 'state': 'failed', 'kind': 'canceled'})
        op.save(self.root, {'g': failed(NOW)})
        with mock.patch.object(op, 'check', sports):
            sr.act(self.root, 'check', 'sports', 'g', stop=stop)
        self.assertEqual((op.load(self.root)['g'], sports.call_args[1]['stop']), (failed(NOW), stop))
        with mock.patch.object(sr.hp, 'check', return_value=('', {})) as check:
            sr.act(self.root, 'check', 'hosted', '4khdhub', stop=stop)
        self.assertIs(check.call_args[1]['stop'], stop)


class Service(unittest.TestCase):
    def test_the_loop_stays_on_after_the_round_and_never_does_both_in_one_look(self):
        said = []

        class Ops:
            def __init__(self, *a):
                pass

            def mend(self):
                said.append('mend')
        results_of_step = ['yts', '', 'finished']
        looks = iter([False, False, False, False, True])      # the first wait, then one after each look
        monitor = types.SimpleNamespace(waitForAbort=lambda seconds: next(looks))
        with mock.patch.object(pa, 'Ops', Ops), mock.patch.object(pa, 'build_of', return_value='1-a'), \
                mock.patch.object(pa, 'step', side_effect=lambda *a: results_of_step.pop(0)) as step:
            pa.run(None, None, monitor, '.', '.', said.append)
        self.assertEqual(said, ['mend', 'mend', 'mend'])
        self.assertEqual(step.call_count, 3)


if __name__ == '__main__':
    unittest.main()

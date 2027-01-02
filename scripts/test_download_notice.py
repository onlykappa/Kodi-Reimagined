"""A finished download is told by the device itself, on every route (this PC or phone, Google Drive, Premiumize), a season once (download_notice.py). Made-up titles."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import sys
import tempfile
import unittest
from unittest import mock

import shared_files

sys.path.insert(0, str(shared_files.LIB))
import download_notice as dn  # noqa: E402
import pc_downloads  # noqa: E402
import pc_downloads_worker as worker  # noqa: E402

AWAY = lambda: False


class Notice(unittest.TestCase):
    def setUp(self):
        dn._HELD.clear()
        self.sent = []
        self.send = lambda head, text, when, ident: self.sent.append((head, text, ident)) or True

    def ended(self, route, text, group='', head='Saved to this PC', front=AWAY, failed=None):
        failed = head.startswith("Couldn't") if failed is None else failed
        return dn.ended(route, head, text, group, send=self.send, front=front, failed=failed)

    def test_a_film_is_told_at_once(self):
        self.assertEqual(self.ended('pc', 'Example Film · in Library'), 1)
        self.assertEqual(self.sent[0][:2], ('Saved to this PC', 'Example Film · in Library'))

    def test_a_season_is_told_once_when_its_last_one_ended(self):
        for number in (1, 2, 3):
            self.assertEqual(self.ended('pc', 'Example Show · S01 E0%d · in Library' % number, 'Example Show|1'), 0)
            if number < 3:
                self.assertEqual(dn.settle('pc', lambda: ['Example Show|1'], self.send, AWAY), 0)
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 1)
        self.assertEqual(self.sent[0][1], 'Example Show · 3 episodes · in Library')
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 0)

    def test_one_episode_keeps_its_own_words(self):
        self.ended('pc', 'Example Show · S01 E02 · in Library', 'Example Show|1')
        dn.settle('pc', lambda: [], self.send, AWAY)
        self.assertEqual(self.sent[0][1], 'Example Show · S01 E02 · in Library')

    def test_a_season_with_one_failure_is_told_once_and_the_failure_wins(self):
        self.ended('pc', 'Example Show · S01 E01 · in Library', 'Example Show|1')
        self.ended('pc', 'Example Show · S01 E02: No line', 'Example Show|1', head="Couldn't save to this PC")
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 1)
        self.assertEqual(self.sent[0][:2], ("Couldn't save to this PC", 'Example Show · S01 E02: No line'))

    def test_several_failures_of_one_season_keep_their_count_in_the_one_notice(self):
        self.ended('pc', 'Example Show · S01 E01 · in Library', 'Example Show|1')
        for number in (2, 3):
            self.ended('pc', 'Example Show · S01 E0%d: No line' % number, 'Example Show|1', head="Couldn't save to this PC")
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 1)
        self.assertEqual(self.sent[0][0], "Couldn't save to this PC")
        self.assertIn('2 episodes', self.sent[0][1])

    def test_the_caller_says_a_download_failed_whatever_language_the_head_is_in(self):
        self.ended('premiumize', 'Example Show · S01 E01 · in Premiumize cloud', 'Example Show|1', head='In der Premiumize-Cloud', failed=False)
        self.ended('premiumize', 'Example Show · S01 E02', 'Example Show|1', head='Premiumize konnte es nicht beenden', failed=True)
        self.assertEqual(dn.settle('premiumize', lambda: [], self.send, AWAY), 1)
        self.assertEqual(self.sent[0][:2], ('Premiumize konnte es nicht beenden', 'Example Show · S01 E02'))

    def test_a_head_that_only_looks_like_a_failure_is_not_one_without_the_flag(self):
        self.ended('pc', 'Example Show · S01 E01 · in Library', 'Example Show|1')
        self.ended('pc', 'Example Show · S01 E02', 'Example Show|1', head="Couldn't be more happy", failed=False)
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 2)

    def test_specials_season_zero_is_a_season_too(self):
        self.assertEqual(dn.season_of({'title': 'Example Show', 'season': 0, 'episode': 1}), 'Example Show|0')
        self.assertEqual(dn.season_of({'title': 'Example Show', 'season': '0', 'episode': '1'}), 'Example Show|0')
        self.assertEqual(dn.season_of({'title': 'Example Show', 'season': '', 'episode': 1}), '')
        self.assertEqual(dn.season_of({'title': 'Example Film', 'season': None, 'episode': None}), '')

    def test_one_route_never_tells_what_another_still_holds(self):
        self.ended('drive', 'Example Show · S1 E1', 'batch-1')
        self.assertEqual(dn.settle('pc', lambda: [], self.send, AWAY), 0)
        self.assertEqual(dn.settle('drive', lambda: [], self.send, AWAY), 1)

    def test_the_list_is_only_read_when_something_is_held(self):
        dn.settle('pc', mock.Mock(side_effect=AssertionError('read')), self.send, AWAY)

    def test_not_twice_while_kodi_is_in_front(self):
        self.assertEqual(self.ended('pc', 'Example Film · in Library', front=lambda: True), 0)
        self.assertEqual(self.sent, [])

    def test_a_broken_sender_never_disturbs_a_download(self):
        self.assertEqual(dn.ended('pc', 'a', 'b', send=mock.Mock(side_effect=OSError), front=AWAY), 0)


class ThisDevice(unittest.TestCase):
    """The real list and the real job, only the fetching is made up."""

    def play(self, episodes, outcome):
        dn._HELD.clear()
        sent = []
        with tempfile.TemporaryDirectory() as profile:
            for number in episodes:
                pc_downloads.add(profile, {'provider': 'made-up', 'name': 'Example %d' % number}, {}, 'episode', 'Example Show', '1', str(number))

            def run_one(folder, job, resolve, notify=None, cancel=None, **more):
                status, head = outcome(int(job['episode']))
                pc_downloads.update(folder, job['id'], status=status)
                if head:
                    notify(head, '%s · in Library' % pc_downloads.label(job))
                return status
            rounds = iter([False] * (len(episodes) + 2) + [True])
            faults = []
            import native_notify
            with mock.patch.object(pc_downloads, 'run_one', run_one), mock.patch.object(dn, 'in_front', AWAY), mock.patch.object(dn.ended, '__defaults__', ('', None, AWAY)), \
                    mock.patch.object(dn.settle, '__defaults__', (None, AWAY)), mock.patch.object(worker.notices, 'note', lambda *a, **k: None), \
                    mock.patch.object(native_notify, 'send', lambda *a: sent.append(a[:2]) or True):
                worker.run(profile, lambda seconds: next(rounds), lambda line: None, faults.append, AWAY)
        self.assertEqual(faults, [])
        return sent

    def test_a_season_gives_one_notice(self):
        self.assertEqual(self.play((1, 2, 3), lambda n: ('done', 'Saved to this PC')), [('Saved to this PC', 'Example Show · 3 episodes · in Library')])

    def test_the_last_one_cancelled_still_tells_the_others(self):
        self.assertEqual(self.play((1, 2, 3), lambda n: ('cancelled', '') if n == 3 else ('done', 'Saved to this PC')), [('Saved to this PC', 'Example Show · 2 episodes · in Library')])

    def test_the_next_try_is_no_news(self):
        self.assertEqual(self.play((1,), lambda n: ('paused', '')), [])


class EveryRoute(unittest.TestCase):
    def test_all_three_hold_and_settle(self):
        source = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        ast.parse(source)
        for route in ('drive', 'premiumize'):
            self.assertIn("download_notice.ended('%s'" % route, source)
            self.assertIn("download_notice.settle('%s'" % route, source)


if __name__ == '__main__':
    unittest.main()

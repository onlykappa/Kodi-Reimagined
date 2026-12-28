"""Repair system part 3 (1.4): what a run came to, in one line and per provider, from the verdicts."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import check_verdict as v
import hosted_providers as hp
import own_providers as op
import provider_addresses
import provider_checks
import provider_results as results
import providers_board as board
import providers_page as pp
import stream_providers as sp

NOW = 1_800_000_000


def rec(state, verdict='', at=NOW, **more):
    return dict({'at': at, 'state': state, 'verdict': verdict}, **more)


class Outcomes(follow.Folders):
    def test_each_ending_has_one_word(self):
        bad = rec('failed', v.NO_ANSWER)
        for before, after, word in ((bad, rec('working'), 'fixed'), (rec('blocked', v.REFUSES), rec('listing'), 'fixed'), ({}, rec('working'), 'works'), (rec('working'), rec('listing'), 'works'),
                                    (bad, rec('failed', v.NO_ANSWER, alone=False), 'down'), (bad, rec('failed', v.NO_ANSWER, alone=True), 'internet'), (bad, bad, 'internet'),
                                    ({}, rec('blocked', v.REFUSES), 'refuses'), ({}, rec('vpn', v.REFUSES), 'refuses'), ({}, rec('failed', v.CHANGED), 'changed'),
                                    ({}, rec('broken', v.NO_MATCH), 'look'), (rec('working'), rec('broken', v.NO_STREAM), 'look')):
            self.assertEqual(results.outcome(before, after), word, (before, after))

    def test_a_run_over_all_sections_is_one_line(self):
        silent = rec('failed', v.NO_ANSWER, alone=False)
        before = {('debrid', 'yts'): rec('failed', v.NO_ANSWER, at=1), ('hosted', 'archive'): rec('broken', v.NO_MATCH, at=1), ('debrid', 'eztv'): rec('failed', at=1), ('sports', 'e'): rec('working', at=7)}
        sp.save(self.root, {'yts': rec('working', repair='moved'), 'eztv': dict(silent, repair='none'), 'rutor': dict(silent), 'nyaa': dict(silent)})
        hp.save(self.data, {'archive': rec('working')})
        op.save(self.root, {'g': rec('blocked', v.REFUSES), 'e': rec('working', at=7)})
        asked = [('debrid', 'yts'), ('debrid', 'eztv'), ('debrid', 'rutor'), ('debrid', 'nyaa'), ('hosted', 'archive'), ('sports', 'g'), ('sports', 'e')]
        done = results.finish(self.root, before, asked, 'repair', now=NOW)
        self.assertNotIn(('sports', 'e'), done)             # nothing was sent to it: its saved check is the old one
        self.assertEqual(pp.run_line(results.last_run(self.root)), '2 fixed, 3 down, 1 refuses us')
        self.assertEqual(pp.run_line(results.last_run(self.root, 'debrid')), '1 fixed, 3 down')
        self.assertEqual(pp.run_line(results.last_run(self.root, 'hosted')), '1 fixed')
        self.assertEqual(results.repairs(self.root, 'debrid', 'yts'), [(NOW, 'moved', 'fixed')])
        self.assertEqual(results.repairs(self.root, 'debrid', 'rutor'), [])
        self.assertTrue(os.path.isfile(os.path.join(self.data, results.RUNS)))
        with open(os.path.join(self.data, results.RUNS)) as handle:
            self.assertNotIn('http', handle.read())
        ctx = board.context(self.root)
        self.assertEqual((pp.run_line(ctx['last']), pp.run_line(ctx['last_of']['sports'])), ('2 fixed, 3 down, 1 refuses us', '1 refuses us'))

    def test_the_last_repairs_are_kept_with_dates_up_to_a_limit(self):
        for n in range(8):
            sp.save(self.root, {'yts': rec('working' if n % 2 else 'failed', v.CHANGED, at=NOW + n, repair='again')})
            results.finish(self.root, {}, [('debrid', 'yts')], 'repair', now=NOW + n)
        kept = results.repairs(self.root, 'debrid', 'yts')
        self.assertEqual((len(kept), kept[0], kept[1][2]), (results.KEEP_REPAIRS, (NOW + 7, 'again', 'works'), 'changed'))

    def test_a_broken_file_or_no_run_says_nothing(self):
        self.assertEqual((results.last_run(self.root), pp.run_line({}), pp.run_line(None)), ({}, '', ''))
        for text in ('{', '[]', '{"last": 4, "log": {"debrid:yts": [[1, "x", "y"], 3]}}'):
            with open(os.path.join(self.data, results.RUNS), 'w') as handle:
                handle.write(text)
            self.assertEqual((results.last_run(self.root), results.repairs(self.root, 'debrid', 'yts')), ({}, []))


class Said(follow.Folders):
    def run_p2p(self, result, second=None, repair=True):
        records = [rec('failed', v.NO_ANSWER, kind='offline'), second or rec('working')]

        def check(profile, key, *a, **k):
            data = sp.load(profile)
            data[key] = dict(records.pop(0))
            sp.save(profile, data)
            return dict(data[key])
        with mock.patch.object(sp, 'run_check', side_effect=check), mock.patch.object(provider_addresses, 'repair', return_value=result):
            record, note = provider_checks.check(self.root, 'torlock', mock.Mock(), mock.Mock(), repair=repair, say=lambda *a: None)
        self.assertEqual(sp.load(self.root)['torlock'].get('repair'), record.get('repair'))      # saved with the check
        return record, note

    def test_what_a_p2p_repair_did_is_saved_and_said(self):
        for result, how in (({'status': 'new-address-found', 'applied': True, 'evidence': 'redirect'}, 'moved'), ({'status': 'new-address-found', 'applied': True, 'evidence': 'proven'}, 'back'),
                            ({'status': 'known-working', 'applied': True}, 'own'), ({'status': 'not-found'}, 'none'), ({'status': 'offline'}, 'offline')):
            record, _note = self.run_p2p(result)
            self.assertEqual(record['repair'], how)
            self.assertTrue(pp.repair_text(record))
        record, note = self.run_p2p({'status': 'known-working', 'applied': True})
        self.assertNotIn('new address', note)

    def test_the_page_says_the_verdict_and_what_was_tried(self):
        row = {'key': 'torlock', 'name': 'Torlock', 'off': False, 'state': 'failed', 'check': 'failed', 'record': rec('failed', v.NO_ANSWER, alone=False, repair='none'), 'wait': 0}
        self.assertEqual(pp.problem_text(row, NOW), 'Torlock did not answer, while other sites did. It may be down. Check again later, or turn it off. '
                                                   'Kodi looked for another address and found none that works.')
        said = board.hosted_what(dict(row, key='4khdhub', name='4KHDHub'), NOW)
        self.assertIn('found none that works', said[1])

    def test_every_word_is_in_the_six_languages(self):
        import reimagined_words as words
        folder = os.path.join(follow.ROOT, '..', 'windows', 'service.kodi.windows.bootstrap', 'resources', 'language')
        wanted = [w for row in pp.RUN_WORDS for w in row[1:]] + list(pp.REPAIR_WORDS.values()) + ['1 works', '%d work']
        for code in words.NATIVE:
            have = {english: said for _n, _c, english, said in words.entries(os.path.join(folder, code, 'strings.po'))}
            for word in wanted:
                self.assertTrue(word in have and (have[word] or code == words.ENGLISH), (code, word))


if __name__ == '__main__':
    unittest.main()

"""Repair system part 9 (1.4): the checked data that goes with a build. Nothing private can be in it, the app's own results win, the page says where it is from."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import make_provider_starter as maker
import hosted_providers as hp
import link_history
import own_providers as op
import provider_results as results
import provider_starter as starter
import providers_page as pp
import self_repair
import stream_providers as sp

NOW = 1_800_000_000
FULL = {'at': NOW, 'state': 'working', 'found': 12, 'first': 2.5, 'sample': 'movie', 'verdict': '', 'tried': 1, 'test_title': 'Heat', 'reason': 'x', 'http': 200,
        'origin_sites': ['some.example'], 'off': True, 'wait_until': 5, 'evidence': {'http': 200}}


class Build(follow.Folders):
    def profile(self):
        sp.save(self.root, {'eztv': dict(FULL), 'yts': dict(FULL, state='blocked', verdict='refuses'), 'nyaa': dict(FULL, state='failed', verdict='no-answer'),
                            'mine': dict(FULL), 'rutor': dict(FULL, off=False, at=0)})
        hp.save(self.data, {'archive': dict(FULL, type='movie', title='Charade')})
        op.save(self.root, {'g': {'at': NOW, 'state': 'listing', 'listed': 9, 'on': 0, 'leagues': ['NBA'], 'reason': 'x'}})
        link_history.add(self.data, [('eztv', 'a' * 24), ('somebody', 'b' * 24)], now=NOW)

    def test_only_results_numbers_and_fixed_words_travel(self):
        self.profile()
        data = starter.build(self.root, now=NOW)
        self.assertEqual(starter.problems(data), [])
        self.assertEqual((list(data['checks']['debrid']), list(data['checks']['hosted']), list(data['checks']['sports'])), (['eztv'], ['archive'], ['g']))
        text = json.dumps(data)
        for private in ('Heat', 'Charade', 'example', 'title', '"off"', 'reason', 'evidence', 'links', 'NBA'):
            self.assertNotIn(private, text)

    def test_links_go_only_when_asked_for_and_name_only_our_providers(self):
        self.profile()
        data = starter.build(self.root, with_links=True, now=NOW)
        self.assertEqual((data['links']['a' * 24][3], data['links']['b' * 24][3]), (['eztv'], []))
        self.assertEqual(starter.problems(data), [])

    def test_anything_else_is_refused(self):
        self.profile()
        good = starter.build(self.root, now=NOW)

        def bad(change):
            data = json.loads(json.dumps(good))
            change(data)
            return starter.problems(data)
        for change in (lambda d: d.update(user='x'), lambda d: d.update(made='C:\\Users\\me'), lambda d: d['checks']['debrid']['eztv'].update(title='Heat'),
                       lambda d: d['checks']['debrid']['eztv'].update(state='http://x'), lambda d: d['checks']['debrid']['eztv'].update(found='12'),
                       lambda d: d['checks']['debrid'].update({'my-site': {'at': 1, 'state': 'working'}}), lambda d: d['checks'].update(account={}),
                       lambda d: d.update(links={'https://x': [1, 1, 1, []]}), lambda d: d.update(links={'a' * 24: [1, 1, 1, ['me@x']]}), lambda d: d.update(format=2)):
            self.assertTrue(bad(change))

    def test_the_file_in_the_repository_passes_when_there_is_one(self):
        if maker.OUT.exists():
            self.assertEqual(starter.problems(json.loads(maker.OUT.read_text(encoding='utf-8'))), [])

    def test_the_build_step_writes_it_and_refuses_the_installed_app(self):
        self.profile()
        out = os.path.join(self.root, 'out.json')
        self.assertEqual(maker.make(self.root, out=out)[0], 3)
        self.assertIsNotNone(starter.read(out))
        for place in (r'C:\Users\x\AppData\Local\Programs\Kodi Reimagined\portable_data', r'C:\Users\x\AppData\Roaming\Kodi\userdata'):
            with self.assertRaises(SystemExit):
                maker.make(place, out=out)


class Taken(follow.Folders):
    def file(self):
        data = {'format': 1, 'made': '2027-01-05', 'checks': {'debrid': {'eztv': {'at': NOW, 'state': 'working', 'found': 12}, 'yts': {'at': NOW, 'state': 'failed', 'verdict': 'changed'}},
                                                            'hosted': {'archive': {'at': NOW, 'state': 'working'}}, 'sports': {}}, 'links': {'a' * 24: [1, 2, 3, ['eztv']]}}
        where = os.path.join(self.root, starter.FILE)
        with open(where, 'w') as handle:
            json.dump(data, handle)
        return where

    def test_own_results_and_switches_win(self):
        sp.save(self.root, {'eztv': {'at': 5, 'state': 'broken'}, 'yts': {'off': True}})
        self.assertEqual(starter.take(self.root, self.file()), 2)
        stored = sp.load(self.root)
        self.assertEqual(stored['eztv'], {'at': 5, 'state': 'broken'})
        self.assertEqual((stored['yts']['starter'], stored['yts']['off']), ('2027-01-05', True))
        self.assertEqual(hp.load(self.data)['archive']['starter'], '2027-01-05')
        self.assertEqual(starter.take(self.root, self.file()), 0)          # once taken, it is there
        self.assertEqual(link_history.total(self.data), 1)

    def test_the_page_says_it_and_no_repair_follows(self):
        starter.take(self.root, self.file())
        record = sp.load(self.root)['yts']
        self.assertEqual(pp.checked_when(record, NOW + 60), 'Checked before release, on 5 January 2027')
        self.assertEqual(pp.checked_when(record, NOW + 60, short=True), 'Before release, 5 Jan')      # the phone's facts
        data = {}
        self.assertFalse(self_repair.observe(self.root, data, [('debrid', 'yts')]))
        self.assertEqual(results.heard_lately(self.root, {}, now=NOW + 60), {})

    def test_a_check_of_this_device_takes_the_mark_away(self):
        """HOME PC, 2026-12-31: Rutor was checked that day, and its page said "Checked before release, on 28 December"."""
        starter.take(self.root, self.file())
        later = NOW + 86400
        with mock.patch.object(sp, 'check', lambda *a, **k: {'at': later, 'state': 'failed', 'found': 0}):
            sp.run_check(self.root, 'eztv', mock.Mock(), None, now=later)
        record = sp.load(self.root)['eztv']
        self.assertEqual((record['at'], record['state'], 'starter' in record), (later, 'failed', False))
        self.assertNotIn('before release', pp.checked_when(record, later + 60))
        hp._update(self.data, 'archive', lambda old: dict(old, off=True))
        self.assertIn('starter', hp.load(self.data)['archive'])                  # a switch is not a check
        hp._update(self.data, 'archive', lambda old: dict(old, at=later, state='working'))
        self.assertEqual((hp.load(self.data)['archive']['at'], 'starter' in hp.load(self.data)['archive']), (later, False))
        packed = {'at': NOW, 'state': 'working', 'starter': '2027-01-05'}
        hp._update(self.data, 'archive', lambda old: dict(packed))                # a repair stopped half way puts back what was there
        self.assertEqual(hp.load(self.data)['archive'], packed)
        starter.take(self.root, self.file())
        self.assertEqual(sp.load(self.root)['eztv'], record)                       # and the build's does not come back

    def test_a_mark_left_by_an_older_version_goes_at_the_next_start(self):
        where = self.file()
        sp.save(self.root, {'eztv': {'at': NOW + 50, 'state': 'working', 'starter': '2027-01-05', 'dl_off': True}, 'yts': {'at': NOW, 'state': 'failed', 'starter': '2027-01-05'},
                            'nyaa': {'at': 1798756200, 'state': 'working', 'starter': '2026-12-28'}, 'rutor': {'at': 1798491379, 'state': 'working', 'starter': '2026-12-28'}})
        starter.take(self.root, where)
        kept = sp.load(self.root)
        self.assertEqual(kept['eztv'], {'at': NOW + 50, 'state': 'working', 'dl_off': True})
        self.assertEqual([k for k in ('yts', 'nyaa', 'rutor') if 'starter' in kept[k]], ['yts', 'rutor'])

    def test_a_bad_or_missing_file_is_nothing(self):
        self.assertEqual(starter.take(self.root, os.path.join(self.root, 'none.json')), 0)
        with open(os.path.join(self.root, 'bad.json'), 'w') as handle:
            handle.write('{"format": 1}')
        self.assertEqual(starter.take(self.root, os.path.join(self.root, 'bad.json')), 0)
        self.assertEqual(sp.load(self.root), {})


if __name__ == '__main__':
    unittest.main()

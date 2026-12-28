"""Repair system part 6 (1.4): a provider that gave many files for a title and now gives none for the same one needs a look, also when it still answers."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_repair_follow as follow
import hosted_providers as hp
import providers_page as pp
import self_repair
import stream_providers as sp
import title_log

NOW = 1_800_000_000


class Log(follow.Folders):
    def note(self, found, ident='949', at=NOW, kind='movie'):
        return title_log.record(self.data, 'debrid:eztv', [(ident, kind, found)], at)

    def test_many_then_none_for_the_same_title_and_only_that(self):
        self.assertEqual(self.note(20), '')
        self.assertEqual(self.note(0, ident='603'), '')                  # another title is never compared
        self.assertEqual(self.note(0, kind='episode'), '')
        self.assertEqual(self.note(1), '')                               # fewer is not none
        self.assertEqual(self.note(0), title_log.HINT)
        self.assertEqual(self.note(0), title_log.HINT)                   # until it gives again
        self.assertEqual(self.note(3), '')

    def test_a_few_or_long_ago_says_nothing(self):
        self.note(title_log.MANY - 1)
        self.assertEqual(self.note(0), '')
        self.note(30, ident='1')
        self.assertEqual(self.note(0, ident='1', at=NOW + title_log.FRESH + 1), '')

    def test_the_file_is_bounded_and_a_bad_one_is_nothing(self):
        for n in range(title_log.LIMIT + 20):
            self.note(1, ident=str(n), at=NOW + n)
        self.assertEqual(len(title_log.load(self.data)['debrid:eztv']), title_log.LIMIT)
        for text in ('{', '[]', '{"debrid:eztv": [[1,2,3], "x"]}'):
            with open(title_log.path(self.data), 'w') as handle:
                handle.write(text)
            self.assertEqual(title_log.load(self.data), {})
            self.assertEqual(self.note(9), '')


class Shown(follow.Folders):
    def checked(self, counts, at):
        def check(adapter, fetch, titles=None, **k):
            titles.extend(('949' if n == 0 else '603', 'movie', found) for n, found in enumerate(counts))
            return {'at': at, 'state': 'working', 'found': counts[-1]}
        with mock.patch.object(sp, 'check', side_effect=check):
            return sp.run_check(self.root, 'eztv', mock.Mock(), mock.Mock(), now=at)

    def test_it_still_answers_and_the_page_says_it_needs_a_look(self):
        self.checked([12], NOW)
        self.assertNotIn('hint', self.checked([12], NOW + 1))
        record = self.checked([0, 4], NOW + 2)
        self.assertEqual((record['state'], record['hint']), ('working', title_log.HINT))      # what is stored stays true: nothing that plays sees another state
        row = next(r for r in sp.rows(self.root) if r['key'] == 'eztv')
        self.assertEqual(row['state'], 'failed')
        self.assertIn('used to find many', pp.problem_text(row, NOW + 3))
        self.assertIn('found many', pp.stream_line(row, NOW + 3))
        self.assertIs(self_repair.failing(record), True)

    def test_the_free_sites_too(self):
        hp.save(self.data, {})
        for found, at in ((9, NOW), (0, NOW + 1)):
            with mock.patch.object(hp, '_ask', return_value=(found, 'working' if found else 'broken', 0)), mock.patch.object(hp, 'not_asked_because', return_value=''):
                _why, record = hp.check(self.data, 'sootio', fetch=lambda *a, **k: {}, now=at)
        self.assertEqual(record['hint'], title_log.HINT)

    def test_nothing_that_searches_or_plays_reads_it(self):
        lib = os.path.join(follow.ROOT, 'resources', 'lib')
        readers = sorted(n for n in os.listdir(lib) if n.endswith('.py') and 'title_log' in open(os.path.join(lib, n), encoding='utf-8').read())
        self.assertEqual(readers, ['hosted_providers.py', 'self_repair.py', 'stream_providers.py', 'test_titles.py'])


if __name__ == '__main__':
    unittest.main()

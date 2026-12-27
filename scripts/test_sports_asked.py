import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, time, unittest
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import sports_asked, sports_hybrid, own_sources


def shared():
    text = {'v': ''}
    return (lambda: text['v'], lambda value: text.__setitem__('v', value))


class Ex:
    def __init__(self, key):
        self.key = key


class Fake:
    ttl = 8
    def game(self, gid):
        return {'id': gid, 'home': {}, 'away': {}}


class Remembered(unittest.TestCase):
    def test_a_game_nobody_asked_about_is_searched_in_full(self):
        a = sports_asked.Asked(*shared(), lambda: 1000.0)
        self.assertEqual(a.plan('g'), ('run', set()))

    def test_a_search_running_elsewhere_is_waited_for_not_repeated(self):
        read, write = shared(); now = [1000.0]
        one = sports_asked.Asked(read, write, lambda: now[0]); two = sports_asked.Asked(read, write, lambda: now[0])
        one.start('g'); one.checked('g', 'a')
        now[0] += 20
        self.assertEqual(two.plan('g'), ('wait', None))
        self.assertTrue(two.running('g'))

    def test_a_search_that_went_quiet_is_continued_from_where_it_stopped(self):
        read, write = shared(); now = [1000.0]
        one = sports_asked.Asked(read, write, lambda: now[0])
        one.start('g'); one.checked('g', 'a'); one.checked('g', 'b')
        now[0] += sports_asked.BEAT + 1                      # the page was left; nothing answers any more
        self.assertEqual(one.plan('g'), ('run', {'a', 'b'}))

    def test_a_finished_search_is_not_repeated_for_the_scrapers_that_answered(self):
        read, write = shared(); now = [1000.0]
        one = sports_asked.Asked(read, write, lambda: now[0])
        one.start('g'); one.checked('g', 'a'); one.finish('g')
        self.assertEqual(one.plan('g'), ('run', {'a'}))

    def test_after_half_an_hour_everything_is_asked_again(self):
        read, write = shared(); now = [1000.0]
        one = sports_asked.Asked(read, write, lambda: now[0])
        one.start('g'); one.checked('g', 'a'); one.finish('g')
        now[0] += sports_asked.TTL + 1
        self.assertEqual(one.plan('g'), ('run', set()))

    def test_only_the_newest_games_are_kept(self):
        read, write = shared(); now = [1000.0]
        one = sports_asked.Asked(read, write, lambda: now[0])
        for n in range(sports_asked.KEEP + 3):
            now[0] += 1; one.start('g%d' % n)
        self.assertEqual(one.plan('g0'), ('run', set()))
        self.assertEqual(one.plan('g%d' % (sports_asked.KEEP + 2))[0], 'wait')


class Search(unittest.TestCase):
    def test_find_skips_the_scrapers_already_asked_and_reports_each_answer(self):
        asked, answered = [], []
        def fetch(url, headers=None, timeout=None):
            raise ValueError('no network in a test')
        class Quiet(Ex):
            def streams(self, *a, **k): return []
        calls = []
        orig = own_sources.one_extractor
        own_sources.one_extractor = lambda e, *a, **k: calls.append(e.key) or []
        try:
            out = own_sources.find({'id': 'g'}, fetch, extractors=[Ex('a'), Ex('b'), Ex('c')], skip={'a', 'b'}, checked=answered.append)
        finally:
            own_sources.one_extractor = orig
        self.assertEqual(calls, ['c']); self.assertEqual(answered, ['c']); self.assertEqual(out, [])

    def test_everything_already_asked_means_no_threads_at_all(self):
        orig = own_sources.one_extractor
        own_sources.one_extractor = lambda *a, **k: self.fail('a scraper was asked again')
        try:
            self.assertEqual(own_sources.find({'id': 'g'}, None, extractors=[Ex('a')], skip={'a'}), [])
        finally:
            own_sources.one_extractor = orig

    def test_a_second_page_for_the_same_game_does_not_search_again_and_a_resume_adds_to_the_list(self):
        read, write = shared(); asked_store = shared(); runs = []
        def own(game, emit=None, skip=(), checked=None):
            runs.append(set(skip))
            for key in ('a', 'b'):
                if key not in skip:
                    checked and checked(key)
            found = [{'id': 'from-' + ('late' if skip else 'first'), 'play': 'x'}]
            emit and emit(found)
            return found
        one = sports_hybrid.HybridProvider(Fake(), clock=lambda: 1000.0, store=(read, write), own_sources=own, asked_store=asked_store)
        token = one.request_game('g1')
        for _ in range(200):
            if not one.searching_game('g1', token): break
            time.sleep(.01)
        two = sports_hybrid.HybridProvider(Fake(), clock=lambda: 1005.0, store=(read, write), own_sources=own, asked_store=asked_store)
        two.request_game('g1'); time.sleep(.1)
        self.assertEqual(runs[0], set())
        self.assertEqual(runs[1:], [{'a', 'b'}])             # the second page only continues: both scrapers were already asked
        ids = [x['id'] for x in two.game('g1')['sources']]
        self.assertIn('from-first', ids); self.assertIn('from-late', ids)


if __name__ == '__main__':
    unittest.main()

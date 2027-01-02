"""Fast start (Sir 2026-12-30): the card does not wait for a slow cache answer, no row is asked twice, and nothing is opened or fetched before the answer.
Every step of a play ends up in one line. Made-up services; no site, no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
import test_own_pipeline as base  # noqa: E402  (puts the app's lib folder on the path)
import open_trace  # noqa: E402
import own_pipeline as p  # noqa: E402
import own_play  # noqa: E402

row = base.row


class Held(object):
    """A debrid service that answers only when the test lets it, and counts what it was asked."""
    def __init__(self, cached=()):
        self.name, self.label, self.cached, self.asked = 'torbox', 'TorBox', {h * 40 for h in cached}, []
        self.answer = threading.Event()

    def make(self):
        outer = self

        class Client(object):
            def cached(self, hashes):
                outer.asked.extend(hashes)
                outer.answer.wait(10)
                return {h: True for h in hashes if h in outer.cached}
        return type('Api', (), {'client': Client()})()


def search(rows, early=True):
    def fn(request, cancel=None, timeout=0, on_early=None):
        if on_early:
            on_early(list(rows))
        return 'ok', list(rows), {}
    fn.takes_early = early
    return fn


class Card(unittest.TestCase):
    def setUp(self):
        self.opened, self.lines, self.marks, self.fetched = [], [], [], []
        patcher = patch.object(p, 'CARD_WAIT', 0.2)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_play(self, rows, service, choose, **kw):
        def resolve(item, request, token, cancel=None, timeout=0):
            self.assertTrue(service.answer.is_set(), 'opened before the service answered')
            self.opened.append(item['torrent_hash'][0])
            return 'https://link'
        kw.setdefault('kick', lambda item, request, token: self.fetched.append(item['torrent_hash'][0]))
        return p.run({'media_type': 'movie'}, search(rows), [service], 'tok', resolve, choose=choose, log=self.lines.append, mark=self.marks.append, **kw)

    def test_the_card_comes_without_marks_and_they_follow(self):
        service = Held(cached='b')
        drawn, seen = threading.Event(), {}

        def choose(rows):
            seen['unmarked'] = [rows.unmarked(r) for r in rows]
            seen['before'] = [r['torrent_hash'][0] for r in rows]
            self.assertEqual(self.fetched, [])      # nothing is fetched while the answer is missing
            rows.later(lambda now: (seen.update(after=[(r['torrent_hash'][0], r['cache'], now.unmarked(r)) for r in now]), drawn.set()))
            service.answer.set()
            self.assertTrue(drawn.wait(5))
            return '1080p'
        result = self.run_play([row('a', '1080p', 8, 9), row('b', '1080p', 2, 5)], service, choose)
        self.assertEqual(seen['unmarked'], [True, True])
        self.assertEqual(seen['after'], [('b', p.CACHED, False), ('a', p.UNCACHED, False)])      # the stored one first once it is known
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual(self.opened, ['b'])
        self.assertEqual(sorted(service.asked), ['a' * 40, 'b' * 40])      # each row asked once

    def test_a_tap_before_the_answer_waits_for_it(self):
        service = Held(cached='b')

        def choose(rows):
            threading.Timer(0.3, service.answer.set).start()
            return '1080p'
        result = self.run_play([row('a', '1080p', 8, 9), row('b', '1080p', 2, 5)], service, choose)
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual(self.opened, ['b'])
        self.assertEqual(self.marks, ['search', 'found', 'cache'])

    def quick(self, stored_gb, answer='1080p'):
        """Tapped before the service answered; the box said 8 GB, only the other file of that quality is stored."""
        service, asked = Held(cached='bc'), []

        def choose(rows):
            threading.Timer(0.3, service.answer.set).start()
            return '1080p'
        choose.again = lambda rows, wanted: asked.append(wanted) or answer
        self.opened = []
        return self.run_play([row('a', '1080p', 8, 9), row('b', '1080p', stored_gb, 5), row('c', '720p', 1, 5)], service, choose), asked

    def test_when_the_tapped_file_is_not_stored_the_stored_one_of_that_quality_plays(self):      # Sir, 2026-12-31: one tap, whatever its size
        for size in (2, 7.6):
            result, asked = self.quick(size)
            self.assertEqual((asked, self.opened, result.kind, result.quality), ([], ['b'], p.PLAY, '1080p'))

    def test_cancel_after_a_tap_does_not_wait_for_the_slow_answer(self):
        """The card's own thread is already waiting for the answer: Cancel ends the play at once all the same, and nothing is fetched afterwards."""
        import time
        service, stop = Held(cached='b'), threading.Event()
        self.addCleanup(service.answer.set)

        def choose(rows):
            rows.later(lambda now: None)
            time.sleep(0.2)
            threading.Timer(0.3, stop.set).start()
            return '1080p'
        began = time.monotonic()
        result = self.run_play([row('a', '1080p', 8, 9), row('b', '1080p', 2, 5)], service, choose, cancel=stop.is_set)
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual((result.kind, self.opened), (p.CANCELED, []))
        service.answer.set()
        time.sleep(0.4)
        self.assertEqual(self.fetched, [])

    def test_a_quick_answer_gives_the_card_its_marks_at_once(self):
        service = Held(cached='a')
        service.answer.set()
        got = {}

        def choose(rows):
            got.update(later=getattr(rows, 'later', None), states=[r['cache'] for r in rows])
            return '1080p'
        self.run_play([row('a', '1080p', 8, 9)], service, choose)
        self.assertEqual(got, {'later': None, 'states': [p.CACHED]})

    def test_a_pack_nobody_answered_for_is_never_started(self):
        service = Held()
        pack = row('a', '1080p', 30, 99, name='Show.S01.Complete.%s')

        def choose(rows):
            return '1080p'
        with patch.object(p, 'CHECK_CAP', 0.4), patch.object(p, 'PHONE_CHECK_SECONDS', 0.4), patch.object(service, 'answer', threading.Event()):
            service.answer.wait = lambda seconds=None: threading.Event().wait(2)
            opened = []
            result = p.run({'media_type': 'episode', 'season': 1, 'episode': 1}, search([pack, row('b', '1080p', 2, 5, name='Show.S01E01.%s')]), [service], 'tok',
                           lambda item, *a, **k: opened.append(item['torrent_hash'][0]) or 'https://link', choose=choose, log=self.lines.append,
                           kick=lambda item, *a: self.fetched.append(item['torrent_hash'][0]))
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual(opened, ['b'])
        self.assertNotIn('a', self.fetched)      # the pack; a phone fetches the single episode's file ahead
        import pack_rule
        said = 'not offered for streaming' if pack_rule.phone() else 'not started'      # a phone leaves a pack out before the service is asked at all
        self.assertTrue(any(said in text for text in self.lines), self.lines)

    def test_without_a_card_the_play_waits_for_the_answer_as_before(self):
        service = Held(cached='b')
        threading.Timer(0.5, service.answer.set).start()
        result = self.run_play([row('a', '1080p', 8, 9), row('b', '1080p', 2, 5)], service, None)
        self.assertEqual(result.kind, p.PLAY)
        self.assertEqual(self.opened, ['b'])


class Sheet(object):
    def __init__(self, cards, *a, **k):
        self.cards, self.state = cards, {}

    def ask(self):
        return None


class Boxes(unittest.TestCase):
    def test_a_box_without_an_answer_is_not_shown_as_ready(self):
        rows = [row('a', '1080p', 2, 5), row('b', '4k', 20, 5)]
        for item in rows:
            item['cache'] = p.UNCHECKED

        class Rows(list):
            def unmarked(self, item):
                return item['quality'] == '4k'
        made = []

        def factory(cards, *a, **k):
            made.append(cards)
            return Sheet(cards)
        with patch.object(own_play, 'page_art', return_value=({}, '')), patch.object(own_play, 'tv_failed', return_value=set()):
            choose, _, _ = own_play.make_chooser({'type': 'movie', 'title': 'x'}, {}, None, sheet_factory=factory)
            choose(Rows(rows))
        cards = {card['key']: card for card in made[0]}
        self.assertEqual((cards['4k']['tag'], cards['4k']['kind'], cards['4k']['line']), ('', '', ''))
        self.assertTrue(cards['1080p']['line'])
        self.assertTrue(cards['4k']['found'])


class Line(unittest.TestCase):
    def test_one_line_with_every_step_and_the_wait_without_the_choice(self):
        class Home:
            def __init__(self):
                self.p = {}

            def setProperty(self, k, v):
                self.p[k] = v

            def getProperty(self, k):
                return self.p.get(k, '')

            def clearProperty(self, k):
                self.p.pop(k, None)
        home = Home()
        open_trace.begin(home, lambda: 100.0)
        for name, at in (('card', 101.0), ('search', 101.5), ('found', 103.5), ('cache', 104.0), ('ready', 104.0), ('pick', 114.0), ('link', 115.0), ('handover', 115.5), ('card', 119.0)):
            open_trace.mark(home, name, lambda at=at: at)
        home.setProperty(open_trace.KIND, 'debrid 4k')
        line = open_trace.finish(home, {}, lambda text: None, lambda: 117.0)
        self.assertIn('steps card 1.0, search 1.5, found 3.5, cache 4.0, ready 4.0, pick 14.0, link 15.0, handover 15.5', line)
        self.assertIn('waited 7.0 s', line)
        self.assertIn('debrid 4k', line)
        self.assertNotIn('http', line)
        self.assertEqual(home.p, {})


if __name__ == '__main__':
    unittest.main()

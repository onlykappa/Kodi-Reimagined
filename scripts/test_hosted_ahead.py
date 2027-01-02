"""hosted_ahead: one hosted search for the next episode while this one plays, taken over once by its play. No Kodi, no site."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import threading
import time
import unittest
from unittest import mock

import shared_files

sys.dont_write_bytecode = True
for folder in (shared_files.LIB, shared_files.BOOT):
    sys.path.insert(0, str(folder))
import hosted_ahead  # noqa: E402
import hosted_shelf  # noqa: E402
import hosted_sources  # noqa: E402
import own_pipeline  # noqa: E402
import own_play  # noqa: E402

NEXT = {'action': 'own_play', 'type': 'episode', 'tmdb': '30984', 'title': 'A Show', 'season': '2', 'episode': '4'}
REAL_OPENS = getattr(hosted_ahead, 'opens', None)
NONE = own_pipeline.Result(own_pipeline.NONE, why='no_hosted')


def file_of(quality, n=1):
    return {'url': 'https://files.example/%s-%d' % (quality, n), 'headers': {'User-Agent': 'x'}, 'size': 900 * 1024 * 1024, 'quality': quality, 'name': 'A.Show.S02E04.%s' % quality,
            'site': '4khdhub', 'subtitles': []}


class Home(object):
    def __init__(self):
        self.values = {}

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value

    def clearProperty(self, name):
        self.values.pop(name, None)


class Scan(object):
    """A made-up search: the files come one after another, `later` only when somebody asks for the other qualities."""
    def __init__(self, first, later=(), clean=True):
        self.shelf, self.outcome, self.found = hosted_shelf.Shelf(5), {'clean_none': clean and not first}, first
        self.stopped, self.queue = False, list(later)
        self.shelf.lanes = 1 if later else 0
        if later:
            threading.Thread(target=self.go_on, daemon=True).start()

    def go_on(self):
        if self.shelf.go_on(lambda: False):
            for item in self.queue:
                if self.shelf.closed.is_set():
                    break
                self.shelf.add(item)
                time.sleep(.3)
        self.shelf.lanes = 0

    def wait(self, seconds=0, check=None, offers=False):
        self.offers = offers or getattr(self, 'offers', False)
        return self.found or (next(iter(self.shelf.boxes().values()), None) if offers else None)

    def stop(self):
        self.stopped = True
        self.shelf.closed.set()


class Ahead(unittest.TestCase):
    def setUp(self):
        self.home, self.now, self.lines, self.started = Home(), [1000.0], [], []
        self.stop, self.dead, self.looked = threading.Event(), set(), []
        patched = mock.patch.object(hosted_ahead, 'opens', lambda item, timeout=6: self.looked.append(item['url']) or item['url'] not in self.dead)
        patched.start()
        self.addCleanup(patched.stop)

    def prepare(self, scan, kept='', auto=False):
        self.scan = scan
        return hosted_ahead.prepare(NEXT, {'title': 'A Show'}, self.stop, self.home, lambda request, cancel=None, log=None: self.started.append(request) or scan, kept=kept, auto=auto,
                                    log=self.lines.append, clock=lambda: self.now[0])

    def take(self, values=NEXT, begin=None):
        return hosted_ahead.take(values, self.home, begin, clock=lambda: self.now[0])

    def play(self, ready, **more):
        return hosted_sources.play_result(ready, NONE, log=self.lines.append, **more)

    def test_the_play_takes_the_file_and_asks_no_site(self):
        self.assertTrue(self.prepare(Scan(file_of('1080p')), auto=True))
        self.assertTrue(self.scan.stopped)
        result = self.play(self.take())
        self.assertEqual((result.kind, result.quality), (own_pipeline.PLAY, '1080p'))
        self.assertIn('https://files.example/1080p-1', result.url)
        self.assertIsNone(self.take())      # once

    def test_a_file_kodi_could_not_open_is_not_taken_again(self):
        import hosted_memory
        bad, good = dict(file_of('1080p'), url='https://a.first.example/f'), dict(file_of('1080p'), url='https://b.second.example/f')
        for later in ([good], []):
            self.home.values.clear()
            self.prepare(Scan(bad, later))
            hosted_memory.cannot_open({'file': bad}, self.home)
            own = Scan(good)
            result = self.play(self.take(begin=lambda: self.started.append('own') or own))
            self.assertEqual((result.kind, 'second.example' in result.url, self.started[-1] == 'own'), (own_pipeline.PLAY, True, not later))

    def test_the_kept_quality_is_looked_for_and_nothing_after_it(self):
        self.prepare(Scan(file_of('4k'), [file_of('1080p'), file_of('720p')]), kept='1080p')
        self.assertEqual(self.started, [{'title': 'A Show', 'prefer': '1080p'}])
        ready = self.take()
        result = self.play(ready, ask=lambda rows: '1080p' if any(r['quality'] == '1080p' for r in rows) else None, rank=lambda items: items)
        self.assertEqual(result.quality, '1080p')
        self.assertNotIn('720p', ready.shelf.boxes())

    def test_where_the_quality_is_asked_every_box_is_there(self):
        self.prepare(Scan(file_of('4k'), [file_of('1080p'), file_of('720p')]))
        rows = []
        self.play(self.take(), ask=lambda found: rows.extend(r['quality'] for r in found), rank=lambda items: items)
        self.assertEqual(sorted(rows), ['1080p', '4k', '720p'])

    def test_an_own_search_after_it_opens_the_card_early_too(self):
        """The prepared address is dead: the play's own search names the file it is checking, and its shelf is the one the card reads."""
        self.prepare(Scan(file_of('1080p')))
        self.now[0] += 60
        self.dead.add('https://files.example/1080p-1')
        own, seen = Scan(None), []
        own.shelf.lanes = 1
        own.shelf.offer(0, {'url': 'https://files.example/720p-1', 'quality': '720p', 'size': 2.0})

        def ask(rows):
            seen.append([(row['quality'], bool(row['file'].get('checking'))) for row in rows])
            own.shelf.add(file_of('720p'))
            own.shelf.offer(0)
            return '720p'
        result = self.play(self.take(begin=lambda: own), ask=ask, rank=lambda items: items)
        self.assertEqual((seen, own.offers, result.quality), ([[('720p', True)]], True, '720p'))

    def test_back_while_that_file_is_checked(self):
        self.prepare(Scan(file_of('1080p')))
        self.now[0] += 60
        self.dead.add('https://files.example/1080p-1')
        own, gone = Scan(None), []
        own.shelf.lanes = 1
        own.shelf.offer(0, {'url': 'https://files.example/720p-1', 'quality': '720p', 'size': 2.0})
        result = self.play(self.take(begin=lambda: own), ask=lambda rows: gone.append(1) or '720p', rank=lambda items: items, check=lambda: bool(gone))
        self.assertEqual(result.kind, own_pipeline.CANCELED)

    def test_a_clean_nothing_is_an_answer_and_an_unclean_one_is_not(self):
        self.prepare(Scan(None))
        self.assertIs(self.play(self.take()), NONE)
        self.prepare(Scan(None, clean=False))
        self.assertIsNone(self.take())

    def test_a_prepared_nothing_still_asks_the_site_that_was_left_out(self):
        self.prepare(Scan(None))
        asked, own = [], Scan(file_of('720p'))
        begin = lambda: self.fail('every site asked twice')
        begin.part = lambda name: asked.append(name) or own
        self.assertEqual((self.play(self.take(begin=begin)).quality, asked), ('720p', ['111477']))
        self.prepare(Scan(file_of('1080p')))
        self.assertEqual((self.play(self.take(begin=begin)).quality, asked), ('1080p', ['111477']))

    def test_an_address_that_no_longer_opens_falls_to_the_next_file_then_to_an_own_search(self):
        self.prepare(Scan(dict(file_of('1080p'), alternatives=[file_of('1080p', 2)])), auto=True)
        self.now[0] += 60
        self.dead.add('https://files.example/1080p-1')
        self.assertIn('1080p-2', self.play(self.take()).url)
        self.prepare(Scan(file_of('1080p')), auto=True)
        self.now[0] += 60
        self.assertEqual(self.play(self.take(begin=lambda: Scan(file_of('720p')))).quality, '720p')

    def test_files_that_were_checked_a_moment_ago_are_not_looked_at_again(self):
        self.prepare(Scan(file_of('1080p')), auto=True)
        self.play(self.take())
        self.assertEqual(self.looked, [])

    def test_the_look_is_one_open_read_with_the_files_own_headers(self):
        asked = []
        answer = {'status': 206, 'headers': {'content-type': 'video/mp4'}}
        with mock.patch.object(hosted_sources, 'default_fetch', lambda url, headers=None, byte_range=None, timeout=0: asked.append((url, headers['User-Agent'], byte_range)) or answer):
            self.assertTrue(REAL_OPENS(file_of('1080p')))
            answer['headers'] = {'content-type': 'text/html'}
            self.assertFalse(REAL_OPENS(file_of('1080p')))
            answer.update(status=403, headers={})
            self.assertFalse(REAL_OPENS(file_of('1080p')))
        self.assertEqual(asked[0], ('https://files.example/1080p-1', 'x', 'bytes=0-'))

    def test_another_title_an_old_answer_and_a_stop_give_nothing(self):
        self.prepare(Scan(file_of('1080p')), auto=True)
        self.assertIsNone(self.take(dict(NEXT, episode='5')))
        self.now[0] += hosted_ahead.FRESH + 1
        self.assertIsNone(self.take())
        self.stop.set()
        self.now[0] = 1000.0
        self.assertFalse(self.prepare(Scan(file_of('1080p')), auto=True))
        self.assertEqual(self.home.values, {})

    def test_a_play_that_comes_too_early_waits_for_the_running_search(self):
        scan = Scan(file_of('1080p'))
        gate = threading.Event()
        scan.wait = lambda seconds=0, check=None: gate.wait(5) and scan.found
        worker = threading.Thread(target=self.prepare, args=(scan,), kwargs={'auto': True}, daemon=True)
        worker.start()
        while not self.home.values:
            time.sleep(.01)
        ready = self.take()
        self.assertIsNotNone(ready)
        threading.Timer(.3, gate.set).start()
        self.assertEqual(self.play(ready).kind, own_pipeline.PLAY)
        self.assertEqual(len(self.started), 1)
        worker.join(5)
        self.assertEqual(self.home.values, {})

    def test_a_running_search_that_ends_without_an_answer_is_followed_by_the_plays_own(self):
        own = Scan(file_of('720p'))
        self.home.setProperty(hosted_ahead.PROPERTY, '{"key": "episode:30984:2:4", "at": 1000.0, "running": true}')
        ready = hosted_ahead.take(NEXT, self.home, begin=lambda: own, clock=lambda: self.now[0])
        self.home.clearProperty(hosted_ahead.PROPERTY)
        self.assertEqual(self.play(ready).quality, '720p')

    def test_a_cancel_while_it_waits_ends_it(self):
        self.home.setProperty(hosted_ahead.PROPERTY, '{"key": "episode:30984:2:4", "at": 1000.0, "running": true}')
        self.assertEqual(self.play(self.take(), check=lambda: True).kind, 'canceled')      # a Back, not "nothing found"

    def test_the_play_uses_it_only_on_the_free_route_and_not_for_a_retry(self):
        deps = {'pool': [], 'hosted': lambda request, cancel=None, log=None: 'scan'}
        with mock.patch.dict(sys.modules, {'free_http': mock.Mock(eligible=lambda has_debrid=None: not has_debrid)}):
            self.assertEqual(own_play.start_hosted(deps, {}, ready=lambda begin: 'ready'), 'ready')
            self.assertEqual(own_play.start_hosted(deps, {}, ready=lambda begin: None), 'scan')
            self.assertEqual(own_play.start_hosted(deps, {}), 'scan')
            self.assertIsNone(own_play.start_hosted(dict(deps, pool=['x']), {}, ready=lambda begin: 'ready'))


if __name__ == '__main__':
    unittest.main()

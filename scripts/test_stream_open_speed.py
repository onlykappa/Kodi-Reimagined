"""Stream open speed (owner log 2026-12-14, two Black Clover Continue opens and a Punisher open): the cache hand-over decides by how long the first block took,
the blocks Kodi really read are kept for the next Continue, the opening card names the title after the quality is chosen, and a failed warm-up says why."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import busy_hold
import link_warm
import remote_media as rm
import resume_cache


class Home(dict):
    def setProperty(self, k, v): self[k] = str(v)
    def getProperty(self, k): return self.get(k, '')
    def clearProperty(self, k): self.pop(k, None)


LINK = 'https://abc123.alldebrid.com/dl/secrettoken/Show.S01E01.mkv'


class FirstBlockMemory(unittest.TestCase):
    def test_a_slow_first_block_is_remembered_per_server_family_for_a_while(self):
        home = Home()
        rm.note_first_block(home, LINK, 2.3, now=lambda: 1000)
        self.assertEqual(rm.first_block_recently(home, LINK, now=lambda: 1100), 2.3)
        self.assertIsNone(rm.first_block_recently(home, LINK, now=lambda: 1000 + rm.FIRST_BLOCK_KEEP + 1))
        self.assertIsNone(rm.first_block_recently(home, 'https://x.other-host.com/a.mkv', now=lambda: 1100))
        self.assertNotIn('secrettoken', home[rm.FIRST_BLOCK_PROPERTY])

    def test_only_a_first_block_between_the_two_limits_means_direct(self):
        for took, direct in ((0.7, False), (1.7, False), (1.8, True), (2.3, True), (4.0, True), (6.0, False)):
            home = Home()
            rm.note_first_block(home, LINK, took, now=lambda: 1000)
            self.assertEqual(rm.slow_first_block(home, LINK, now=lambda: 1001), direct, took)
        self.assertFalse(rm.slow_first_block(Home(), LINK))

    def test_for_kodi_plays_directly_at_once_after_a_slow_first_block(self):
        home = Home()
        rm.note_first_block(home, LINK, 2.3)
        asked = []
        with mock.patch.object(rm, 'KODI_PLAYBACK', True), mock.patch.object(rm, 'DIRECT_ONLY', False), mock.patch.object(rm, '_endpoint', lambda h: asked.append('endpoint') or 'http://127.0.0.1:9'), \
                mock.patch.object(rm, '_kept', lambda s: False), mock.patch.object(rm, '_direct', lambda s, h, proven=False: s + '#direct'):
            self.assertEqual(rm.for_kodi(LINK, home, bare=True), LINK + '#direct')
        self.assertEqual(asked, ['endpoint'])   # the cache service was looked up, then not asked to open the link

    def test_a_kept_opening_still_takes_the_cache_route(self):
        home = Home()
        rm.note_first_block(home, LINK, 2.3)
        with mock.patch.object(rm, 'KODI_PLAYBACK', True), mock.patch.object(rm, '_endpoint', lambda h: 'http://127.0.0.1:9'), \
                mock.patch.object(rm, '_kept', lambda s: True), mock.patch.object(rm, '_direct', lambda s, h, proven=False: s + '#direct'), \
                mock.patch.object(rm, '_call', side_effect=RuntimeError('cache asked')):
            self.assertEqual(rm.for_kodi(LINK, home, bare=True), LINK)   # asked the cache (it failed here), not the memory's direct route

    def test_umbrellas_own_path_ignores_the_memory(self):
        home = Home()
        rm.note_first_block(home, LINK, 2.3)
        self.assertTrue(rm.slow_first_block(home, LINK))
        with mock.patch.object(rm, 'KODI_PLAYBACK', True), mock.patch.object(rm, '_endpoint', lambda h: 'http://127.0.0.1:9'), \
                mock.patch.object(rm, '_kept', lambda s: False), mock.patch.object(rm, '_direct', lambda s, h, proven=False: s + '#direct'), \
                mock.patch.object(rm, '_call', side_effect=RuntimeError('cache asked')):
            self.assertEqual(rm.for_kodi(LINK, home), LINK)   # not bare: the cache is asked (and failed), never the memory's direct route


class FirstBlockTime(unittest.TestCase):
    def run_answered(self, states, **kw):
        now = [0.0]
        replies = iter(states)
        def call(endpoint, payload, timeout=5):
            return {'stats': next(replies, states[-1])}
        def wait(seconds): now[0] += seconds; return False
        marks = {}
        with mock.patch.object(rm, '_call', call):
            result = rm.answered('http://127.0.0.1:9', 'i', wait=wait, clock=lambda: now[0], limit=4.0, marks=marks, early=3.0, **kw)
        return result, marks, now[0]

    def stats(self, done, ready=False, blocks=3):
        return {'source_id': rm.fingerprint('i'), 'opening_ready': ready, 'opening_blocks': blocks, 'opening_complete': done, 'read_bytes': done * rm.BLOCK}

    def test_the_time_of_the_first_block_is_marked(self):
        states = [self.stats(0)] * 20 + [self.stats(1)] * 5 + [self.stats(3, True)] * 5
        result, marks, _ = self.run_answered(states, grace=rm.OWN_GRACE)
        self.assertTrue(result)
        self.assertAlmostEqual(marks['first_block'], 1.0, delta=0.1)   # 20 polls of 50 ms

    def test_a_first_block_too_slow_for_the_rest_to_arrive_in_time_gives_up_at_once(self):
        # first block at 1.0 s needs 2 rounds of 2 blocks: 2.0 s: fine. A first block at 3.4 s needs 6.8 s, more than the 4 s budget and its 2 s grace.
        states = [self.stats(0)] * 68 + [self.stats(1)] * 100
        result, marks, ended = self.run_answered(states, grace=rm.OWN_GRACE)
        self.assertFalse(result)
        self.assertLess(ended, 3.6)   # at the first block, not at the end of the budget

    def test_the_rule_is_for_the_apps_own_opens_only(self):
        states = [self.stats(0)] * 68 + [self.stats(1)] * 6 + [self.stats(3, True)] * 5
        result, _, _ = self.run_answered(states)   # grace=0: Umbrella's path
        self.assertFalse(result)               # the budget (4 s) still ends it, by the old rule
        # and a fast first block keeps waiting
        states = [self.stats(0)] * 10 + [self.stats(1)] * 20 + [self.stats(3, True)] * 5
        self.assertTrue(self.run_answered(states, grace=rm.OWN_GRACE)[0])


class OpeningBlocks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.mkdtemp()
        self.root = os.path.join(self.temp, 'umbrella-opening')

    def test_the_blocks_kodi_read_are_kept_in_order_beside_the_blocks_folder(self):
        reads = [0, 4, 5, 10, 14, 15, 16, 624, 426, 427]
        self.assertTrue(resume_cache.observe(LINK, reads, root=self.root))
        self.assertEqual(resume_cache.observed(LINK, root=self.root), reads)
        files = os.listdir(self.root + '-observed')
        self.assertEqual(len(files), 1)
        self.assertNotIn('secrettoken', files[0])
        self.assertFalse(os.path.exists(self.root))   # nothing inside the blocks' own folder, which _prune clears

    def test_old_or_unknown_lists_are_empty(self):
        self.assertEqual(resume_cache.observed(LINK, root=self.root), [])
        resume_cache.observe(LINK, [1, 2, 3], root=self.root, now=lambda: 1000)
        self.assertEqual(resume_cache.observed(LINK, root=self.root, now=lambda: 1000 + resume_cache.KEEP_SECONDS + 1), [])

    def test_the_list_is_capped(self):
        resume_cache.observe(LINK, list(range(40)), root=self.root)
        self.assertEqual(len(resume_cache.observed(LINK, root=self.root)), resume_cache.OBSERVED_MAX)

    def test_the_plan_keeps_what_kodi_read_before_a_guess_of_the_start(self):
        size = 2621445839   # the 2.6 GB file of the log
        seen = [4, 5, 10, 14, 15, 16, 426, 427]
        wanted = resume_cache.plan(size, 0.25, observed=seen)
        self.assertEqual(len(wanted), resume_cache.MAX_BLOCKS)
        for index in (0, (size - 1) // resume_cache.BLOCK) + tuple(seen[:6]):
            self.assertIn(index, wanted)
        self.assertEqual(resume_cache.plan(size, 0.25), resume_cache.plan(size, 0.25, observed=None))   # without a list: as before
        self.assertEqual(resume_cache.plan(size, 0.25, observed=[99999999]), resume_cache.plan(size, 0.25))   # a block past the end is ignored

    def test_foreground_names_the_blocks_of_its_first_reads_once_three_are_known(self):
        class Fake(rm.Foreground):
            def __init__(self):
                self.observed, self.remote_url, self.born, self.reads = [], LINK, time.monotonic(), []
                self._log = lambda text: None
        fake = Fake()
        with mock.patch.dict(os.environ, {'KODI_IOS_RESUME_CACHE': self.root}):
            for offset in (0, 20181127, 43456988):
                fake.on_read(offset, offset + 131071, None, 0.0, 0, [])
                self.assertEqual(resume_cache.observed(LINK) != [], len(fake.observed) >= 3)   # written once three blocks are known
            self.assertEqual(fake.observed[:3], [0, 4, 10])
            self.assertEqual(resume_cache.observed(LINK)[:3], [0, 4, 10])
            fake.born = time.monotonic() - 100   # a read 100 s after the open is not part of the opening
            fake.on_read(62396155, 62396155 + 100, None, 0.0, 0, [])
            self.assertNotIn(14, fake.observed)


class SheetStaysOnScreen(unittest.TestCase):
    """Owner, 2026-12-14: after a quality is chosen the quality sheet stays (its row turns and says Opening) until the picture; the get-it copy with "Finding sources..." never covers it."""
    def test_choosing_a_quality_removes_the_get_it_copy_and_silences_the_loading_dialog(self):
        home, closed = Home(), []
        busy_hold.hold(home)
        home.setProperty(busy_hold.WATCH, '1')
        busy_hold.sheet_holds(home, closed.append)
        self.assertEqual(home.getProperty(busy_hold.WATCH), '')
        self.assertEqual(home.getProperty(busy_hold.SHEET), '1')
        self.assertEqual(closed, ['busydialognocancel', 'busydialog'])
        self.assertTrue(busy_hold.held(home))   # the loading circle's own hold is left alone
        busy_hold.sheet_free(home)
        self.assertEqual(home.getProperty(busy_hold.SHEET), '')
        busy_hold.sheet_holds(home)
        busy_hold.release(home)
        for name in (busy_hold.SHEET, busy_hold.KEY, busy_hold.WATCH):
            self.assertEqual(home.getProperty(name), '')

    def test_a_new_stream_press_starts_clean(self):
        import watch_get
        home = Home()
        home.setProperty(busy_hold.SHEET, '1')
        watch_get.keep_page({'title': 'T', 'sub': '', 'poster': ''}, home)
        self.assertEqual(home.getProperty(busy_hold.SHEET), '')
        self.assertEqual(home.getProperty('KodiIOS.WatchHold'), '1')

    def test_the_loading_dialog_draws_and_swallows_nothing_while_the_sheet_holds(self):
        import pages
        xml = pages.busy_dialog('t', 'font13')
        self.assertIn('KodiIOS.SheetHolds', xml)
        # the get-it copy, the opening card, the ring and the tap-anywhere button (9851) all carry the condition
        for control in ('KodiIOS.WatchHold)) + !String.IsEmpty(Window(home).Property(KodiIOS.BusyHold)) + String.IsEmpty(Window(home).Property(KodiIOS.SheetHolds))',):
            self.assertIn(control, xml)
        self.assertIn('id="9851"', xml)
        tail = xml[xml.index('id="9851"'):]
        self.assertIn('KodiIOS.SheetHolds', tail[:tail.index('</control>')])

    def test_the_get_it_page_and_its_held_copy_are_static(self):
        """Owner, 2026-12-14: no loader on Stream, no "Finding sources..." line; both buttons ready at once."""
        import pages
        import portrait
        page = pages.watch_get_page(portrait) if hasattr(pages, 'watch_get_page') else None
        held = pages.busy_dialog('t', 'font13')
        self.assertNotIn('Finding sources', held)
        self.assertNotIn('KodiIOS.WatchHold.Foot', held)
        held_card = held[held.index('How would you like to get it?'):held.index('id="10"')]
        self.assertNotIn('qc_arc.png', held_card)      # no spinner in the Stream capsule or the foot
        self.assertNotIn('4DFFFFFF', held_card)        # Download is not greyed out
        if page:
            self.assertNotIn('Finding sources', page)
            self.assertNotIn('foot_state', page)

    def test_best_match_and_a_kept_quality_also_open_the_sheet(self):
        source = (ROOT / 'migration/bundled-bootstrap/resources/lib/own_play.py').read_text(encoding='utf-8')
        body = source[source.index('    def begin():'):source.index('    def choose(ranked):')]
        self.assertNotIn('held()', body)
        self.assertNotIn('if earlier or', body)

    def test_the_chooser_settles_the_state_at_every_way_a_quality_gets_chosen(self):
        source = (ROOT / 'migration/bundled-bootstrap/resources/lib/own_play.py').read_text(encoding='utf-8')
        body = source[source.index('def make_chooser'):source.index('def announce')]
        self.assertEqual(len(re.findall(r'^\s+opening\(\)', body, re.M)), 3)   # auto sheet, kept quality, the sheet's answer
        self.assertIn('sheet_holds', body)
        self.assertIn('sheet_free', body)   # the closer gives the screen back

    def test_linger_closes_a_loading_dialog_that_comes_back_over_the_sheet(self):
        import own_play
        calls, now = [], [0.0]
        class Sheet:
            def cancelled(self): return False
        fake = mock.MagicMock()
        fake.executebuiltin = lambda text: calls.append(text)
        fake.getCondVisibility = lambda condition: True
        fake.sleep = lambda ms: now.__setitem__(0, now[0] + ms / 1000.0)
        def visible(condition):
            if condition.startswith('Player.HasVideo'):
                return now[0] > 0.4
            if condition.startswith('Window.IsActive'):
                return False
            return True
        with mock.patch.dict(sys.modules, {'xbmc': fake}):
            own_play.linger({'sheet': Sheet()}, lambda: calls.append('closed'), sleep=lambda ms: now.__setitem__(0, now[0] + ms / 1000.0), visible=visible, clock=lambda: now[0])
        self.assertIn('Dialog.Close(busydialognocancel,true)', calls)
        self.assertEqual(calls[-1], 'closed')


class WarmFailure(unittest.TestCase):
    def test_a_failed_read_is_named_without_the_address(self):
        import urllib.error
        def refuse(request, timeout=0):
            raise urllib.error.HTTPError(request.full_url, 403, 'Forbidden', {}, None)
        self.assertEqual(link_warm.warm(LINK, 0, urlopen=refuse), 0)
        self.assertEqual(link_warm.FAILED[0], 'http 403')
        def reset(request, timeout=0):
            raise ConnectionResetError('secrettoken')
        link_warm.warm(LINK, 0, urlopen=reset)
        self.assertEqual(link_warm.FAILED[0], 'ConnectionResetError')

    def test_the_log_line_says_why_and_never_names_the_link(self):
        lines = []
        rows = [{'player': 'own', 'stream': {'url': LINK, 'at': 1000}, 'position': 60, 'total': 1400}]
        calls = []
        def failing(url, size, fraction=None, seconds=None):
            link_warm.FAILED[0] = 'http 410'
            return 0
        stop = [False]
        def wait(seconds):
            calls.append(seconds)
            return len(calls) > 1
        link_warm.watch(lambda: rows, lambda: False, wait, lines.append, now=lambda: 2000, warm_it=failing)
        said = [l for l in lines if l.startswith('link warm:')]
        self.assertTrue(said and said[0].endswith('(stopped: http 410)'), lines)
        self.assertFalse(any('secrettoken' in l for l in lines))


if __name__ == '__main__':
    unittest.main()

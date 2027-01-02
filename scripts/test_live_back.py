"""Windows Live: Back or Stop in the full screen picture ends the channel and draws the channel list again (it used to stop on Home)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files
sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.BOOT))
import live


class FakeXbmc:
    LOGINFO = 1

    def __init__(self, playing, full):
        self.playing, self.full, self.ran, self.logged = list(playing), list(full), [], []

    class _Player:
        def __init__(self, outer):
            self.outer = outer

        def isPlayingVideo(self):
            return self.outer.playing.pop(0) if len(self.outer.playing) > 1 else self.outer.playing[0]

        def stop(self):
            self.outer.ran.append('stop')

    def Player(self):
        return self._Player(self)

    def getCondVisibility(self, text):
        return self.full.pop(0) if len(self.full) > 1 else self.full[0]

    def executebuiltin(self, text):
        self.ran.append(text)

    def log(self, text, level=0):
        self.logged.append(text)


class Monitor:
    def waitForAbort(self, seconds):
        return False


class BackToList(unittest.TestCase):
    def test_the_list_is_drawn_again_when_the_channel_ends_after_full_screen(self):
        x = FakeXbmc([True, True, False], [True])
        with patch('os.name', 'nt'):
            self.assertTrue(live._back_to_list(x, Monitor()))
        self.assertEqual(x.ran, [])      # no new script: this one draws it

    def test_nothing_is_drawn_when_the_channel_never_reached_full_screen(self):
        x = FakeXbmc([True, False], [False])
        with patch('os.name', 'nt'):
            self.assertFalse(live._back_to_list(x, Monitor()))
        self.assertEqual(x.ran, [])

    def test_leaving_full_screen_while_it_plays_stops_it_and_draws_the_list(self):
        x = FakeXbmc([True], [True, False, False])
        with patch('os.name', 'nt'):
            self.assertTrue(live._back_to_list(x, Monitor()))
        self.assertEqual(x.ran, ['stop'])

    def test_the_list_waits_for_the_picture_to_go_and_the_rows_wait_for_the_list(self):
        x, props = FakeXbmc([False], [True, True, True, False]), {}
        window = type('Window', (), {'__init__': lambda self, n: None, 'setProperty': lambda self, k, v: props.__setitem__(k, float(v))})
        with patch.dict(sys.modules, {'xbmcgui': type('Gui', (), {'Window': window})}):
            self.assertTrue(live._list_next(x, Monitor()))
        self.assertEqual(x.full, [False])
        self.assertTrue(2 < props[live.FIRST] - time.time() <= 4)
        rows = (shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/default.py').read_text(encoding='utf-8')
        self.assertIn("getProperty('%s')" % live.FIRST, rows)

    def test_the_same_script_opens_the_list_until_no_channel_is_chosen(self):
        opened, watched, props = [], [], {}
        chosen = [{'label': 'One'}, {'label': 'Two'}, None]

        class Dialog:
            def __init__(self, *a): opened.append(self)
            def doModal(self):
                self.started, self.ring = chosen[len(opened) - 1], object()
        gui = type('Gui', (), {'WindowXMLDialog': Dialog})
        vfs = type('Vfs', (), {'translatePath': staticmethod(lambda p: '.')})
        with patch.dict(sys.modules, {'xbmc': FakeXbmc([False], [False]), 'xbmcgui': gui, 'xbmcvfs': vfs}), \
             patch.object(live.live_logos, 'use', lambda p: None), \
             patch.object(live, 'watch', lambda card, *a, **k: (watched.append((card['label'], k['reopen'])), True)[1]):
            live.run([])
        self.assertEqual((len(opened), watched), (3, [('One', True), ('Two', True)]))


class Lists(unittest.TestCase):
    """The page's lists as Kodi fills them (guilib/GUIBaseContainer.cpp): an emptied list loses the focus, and every addItems goes back to the first row."""
    def setUp(self):
        test = self
        self.said, self.made = [], []

        class Item:
            def __init__(self, label='', label2='', path='', offscreen=False):
                self.label, self.free, self.props, self.art = label, offscreen, {}, {}
                test.made.append(self)
            def setProperties(self, props): self.props.update(props)
            def getProperty(self, key): return self.props.get(key, '')
            def setArt(self, art):
                test.assertFalse(self.free and self.art, 'an item without the lock is changed while it is in a list')
                self.art.update(art)
            def getArt(self, key): return self.art.get(key, '')

        class List:
            def __init__(self, ident): self.ident, self.rows, self.at = ident, [], 0
            def reset(self):
                self.rows, self.at = [], 0
                if test.focus == self.ident:
                    test.focus = 'pill'
            def addItems(self, rows):
                self.rows, self.at = self.rows + list(rows), 0
                test.said.append(len(self.rows))
            def selectItem(self, n): self.at = n
            def getSelectedPosition(self): return self.at if self.rows else -1
            def getSelectedItem(self): return self.rows[self.at] if self.rows else None

        class Dialog:
            def __init__(self, *a): test.page = self
            def doModal(self): pass
            def getControl(self, ident): return test.lists.setdefault(ident, List(ident))
            def getFocusId(self):
                if test.focus is None:
                    raise RuntimeError('no focus')
                return test.focus
            def setFocusId(self, ident): test.focus = ident
            def getProperty(self, key): return test.props.get(key, '')
            def setProperty(self, key, value):
                test.props[key] = value
                test.said.append((key, value)) if key == 'state' else None
        self.lists, self.props, self.focus = {}, {}, None
        gui = type('Gui', (), {'WindowXMLDialog': Dialog, 'ListItem': Item})
        vfs = type('Vfs', (), {'translatePath': staticmethod(lambda p: '.')})
        with patch.dict(sys.modules, {'xbmc': FakeXbmc([False], [False]), 'xbmcgui': gui, 'xbmcvfs': vfs}), patch.object(live.live_logos, 'use', lambda p: None):
            live.run(['sports'])
        self.page.stop, self.page.filled, self.page.filling = live.threading.Event(), {}, live.threading.RLock()
        self.page.tab, self.page.cat = 'cat', 'news'
        self.all = live.lp.CAT_ALL

    @staticmethod
    def cards(numbers, **more):
        return [dict({'label': 'Channel %d' % n, 'key': 'k%d' % n, 'url': 'u'}, **more) for n in numbers]

    def chosen(self):
        return self.lists[self.all].getSelectedItem().getProperty('key')

    def test_the_page_says_loading_until_the_first_channels_are_there(self):
        self.page.draw({'state': 'ok', 'name': 'x', 'count': 300, 'cards': self.cards(range(300))})
        self.assertEqual(self.said, [live.STILL_MAX, ('state', 'ok'), 300])      # it was: ok, and 9 s later the list

    def test_only_the_first_rows_wait_for_kodi_s_drawing_lock(self):
        self.page.fill(self.all, self.cards(range(300)))
        self.assertEqual([item.free for item in self.made], [False] * live.STILL_MAX + [True] * (300 - live.STILL_MAX))
        self.assertTrue(all(item.props['key'] == 'k%d' % n and '' not in item.props.values() for n, item in enumerate(self.made)))

    def test_the_chosen_channel_stays_by_its_key_and_the_focus_with_it(self):
        self.page.fill(self.all, self.cards(range(300)))
        self.lists[self.all].at, self.focus = 100, self.all
        self.page.fill(self.all, self.cards(range(5, 300)))      # five channels before it are gone
        self.assertEqual((self.chosen(), self.focus, len(self.lists[self.all].rows)), ('k100', self.all, 295))
        self.page.fill(self.all, self.cards(n for n in range(5, 300) if n != 100))      # it is gone itself: the one in its place
        self.assertEqual((self.chosen(), self.focus), ('k101', self.all))

    def test_the_focus_is_not_taken_from_somewhere_else(self):
        for focus in ('pill', None):
            self.page.filled.clear()
            self.focus = focus
            self.page.fill(self.all, self.cards(range(3)))
            self.page.fill(self.all, self.cards(range(4)))
            self.assertEqual(self.focus, focus)

    def test_the_same_channels_are_not_drawn_again(self):
        self.page.fill(self.all, self.cards(range(3)))
        self.page.fill(self.all, self.cards(range(3)))
        self.assertEqual(self.said, [3])

    def test_another_group_starts_at_its_top(self):
        self.page.data = {'state': 'ok', 'name': 'x', 'cats': {'news': self.cards(range(30)), 'sports': self.cards(range(20, 50))}}
        with patch.object(live, 'read_ahead', lambda *a: None), patch.object(type(self.page), 'fill_tabs', lambda *a: None):
            self.page.paint()
            self.lists[self.all].at = 25
            self.page.go('cat', 'sports')
        self.assertEqual(self.chosen(), 'k20')

    def test_saved_logos_join_without_a_new_draw(self):
        self.page.fill(self.all, self.cards(range(40), logo='http://l.example/1.png'))
        self.lists[self.all].at, self.focus = 3, self.all
        said = list(self.said)
        with patch.object(live.live_logos, 'local', lambda url: '/saved.png' if url else ''):
            self.page.logos_saved()
        self.assertEqual((self.said, self.chosen(), self.focus), (said, 'k3', self.all))
        self.assertEqual([item.art['thumb'] for item in self.made], ['/saved.png'] * live.STILL_MAX + ['http://l.example/1.png'] * (40 - live.STILL_MAX))

    def test_a_long_list_that_was_replaced_meanwhile_adds_nothing(self):
        real = live.items

        def slow(cards, gui, begin=0):
            if begin:
                self.page.fill(self.all, self.cards(range(500, 503)))      # another answer came while the rest was being made
            return real(cards, gui, begin)
        with patch.object(live, 'items', slow):
            self.page.fill(self.all, self.cards(range(60)))
        self.assertEqual(len(self.lists[self.all].rows), 3)

    def watched(self, *idents):
        """Every call on these lists, with whether the page's `lists` and `filling` were held."""
        page, seen = self.page, []
        for ident in idents:
            control = page.getControl(ident)
            for name in ('reset', 'addItems', 'selectItem', 'getSelectedItem', 'getSelectedPosition'):
                def call(*a, real=getattr(control, name), name=name):
                    seen.append((name, page.lists._is_owned(), page.filling._is_owned()))
                    return real(*a)
                setattr(control, name, call)
        return seen

    def test_a_list_is_changed_and_a_tapped_row_read_only_under_the_list_lock(self):      # Kodi has no lock of its own here: a tap during a redraw ended it (run 51508788945)
        page, making, focused = self.page, [], []
        seen, real, focus = self.watched(self.all, live.lp.TABLIST), live.items, page.setFocusId
        page.setFocusId = lambda ident: (focused.append(page.lists._is_owned()), focus(ident))
        with patch.object(live, 'items', lambda *a: (making.append(page.lists._is_owned()), real(*a))[1]):
            page.fill(self.all, self.cards(range(300)))
            self.lists[self.all].at, self.focus = 100, self.all
            page.fill(self.all, self.cards(range(1, 300)))
        self.assertEqual((making, focused), ([False] * 4, [False]))      # a tap never waits for rows that are being made
        changes = [row for row in seen if row[0] in ('reset', 'addItems', 'selectItem')]
        self.assertEqual([row[0] for row in changes], ['reset', 'addItems', 'addItems', 'reset', 'addItems', 'selectItem', 'addItems', 'selectItem'])
        self.assertEqual({row[1:] for row in changes}, {(True, True)})
        self.assertEqual({row[1:] for row in seen if row not in changes}, {(False, True)})      # these wait for the drawing: not under the list lock

        row = type(self.made[0])
        row.getLabel, row.getLabel2, row.setProperty = lambda self: self.label, lambda self: '', lambda self, key, value: self.props.__setitem__(key, value)
        seen.clear()
        self.assertEqual(page.card_at(self.all)['key'], 'k100')
        self.assertEqual(seen, [('getSelectedItem', True, False)])
        seen.clear()
        with patch.object(live, 'os', type('Os', (), {'name': 'posix', 'path': live.os.path})), patch.object(page, 'go', lambda *a: seen.append(a)):
            page.fill_tabs({'more': []})      # the phones' tabs are a list too
            page.onClick(live.lp.TABLIST)
        self.assertEqual(seen, [('reset', True, False), ('addItems', True, False), ('selectItem', True, False), ('getSelectedItem', True, False), ('cat', 'news')])

    def test_the_two_locks_are_always_taken_in_the_same_order(self):
        page, wrong = self.page, []

        class Filling:
            def __init__(self): self.lock = live.threading.RLock()
            def __enter__(self):
                if page.lists._is_owned() and not self.lock._is_owned():
                    wrong.append('lists, then filling')
                self.lock.acquire()
            def __exit__(self, *a): self.lock.release()
            def _is_owned(self): return self.lock._is_owned()
        page.filling = Filling()
        self.made[:] = []
        page.data = {'state': 'ok', 'name': 'x', 'cats': {'news': self.cards(range(60)), 'sports': self.cards(range(20, 90))}}
        with patch.object(live, 'read_ahead', lambda *a: None), patch.object(type(page), 'fill_tabs', lambda *a: None):
            page.paint()
            page.go('cat', 'sports')
            page.logos_saved()
        self.assertEqual((self.chosen(), wrong), ('k20', []))

    def test_a_tap_during_a_redraw_gets_a_row_of_the_new_list(self):
        page = self.page
        page.fill(self.all, self.cards(range(3)))
        self.lists[self.all].at = 2
        row, control, got, changing = type(self.made[0]), page.getControl(self.all), [], live.threading.Event()
        row.getLabel, row.getLabel2 = lambda self: self.label, lambda self: ''
        real = control.addItems

        def slow(rows):
            changing.set()
            time.sleep(.2)      # the list is empty now: a tap that read it would find nothing
            real(rows)
        control.addItems = slow
        redraw = live.threading.Thread(target=page.fill, args=(self.all, self.cards(range(1, 4))))
        redraw.start()
        changing.wait(2)
        got.append(page.card_at(self.all))
        redraw.join()
        self.assertEqual(got[0]['key'], 'k2')      # the channel that was chosen, not the first row and not nothing


class PhoneOpening(unittest.TestCase):
    """A phone has no opening card: Home came up without a sign and Back ended nothing (Android's test Kodi, 2026-12-31). The list stays until the picture is there now."""
    def setUp(self):
        Lists.setUp(self)
        self.steps, self.closed, self.go_on = [], [], live.threading.Event()
        self.ends = lambda held: 'played'
        page = self.page
        page.close = lambda: self.closed.append(1)

        def play(card, *a, ring=None):
            self.steps.append(('open', card['label']))
            live._HEARD[:] = [object()]
            return card

        def walk(card, profile, xbmc, notify, xbmcgui=None, ring=None, again=False):
            self.go_on.wait(3)
            del live._HEARD[:]
            result = 'cancel' if ring.cancelled else self.ends(ring)
            self.steps.append((result, card['label']))
            if result == 'played':
                ring.close()
            return result
        monitor = type('Monitor', (), {'waitForAbort': lambda self, seconds: False})
        for what in (patch('os.name', 'posix'), patch.object(FakeXbmc, 'Monitor', lambda self: monitor(), create=True), patch.object(live, 'play', play), patch.object(live, '_walk', walk)):
            what.start()
            self.addCleanup(what.stop)

    def tap(self, name):
        self.page.watch_now({'label': name, 'url': 'http://a.example/%s.m3u8' % name, 'key': name})

    def wait(self, true):
        end = time.time() + 3
        while not true() and time.time() < end:
            time.sleep(.01)
        self.assertTrue(true(), self.steps)

    def test_the_list_closes_at_the_picture_and_not_before(self):
        self.tap('One')
        self.wait(lambda: self.steps)
        self.assertEqual((self.closed, self.page.stop.is_set()), ([], False))
        self.tap('One')      # tapped again because nothing moved: it goes on opening
        self.go_on.set()
        self.wait(lambda: self.closed)
        self.assertEqual((self.steps, self.page.stop.is_set()), ([('open', 'One'), ('played', 'One')], True))

    def test_back_ends_the_opening_and_the_next_back_leaves(self):
        self.tap('One')
        self.wait(lambda: self.steps)
        self.page.tab = 'foryou'
        self.page.back()
        self.assertEqual(self.closed, [])
        self.go_on.set()
        self.wait(lambda: self.page.opening is None)
        self.assertEqual((self.steps, self.closed), ([('open', 'One'), ('cancel', 'One')], []))
        self.page.back()
        self.assertEqual(self.closed, [1])

    def test_the_channel_tapped_last_is_the_one_that_opens(self):
        self.tap('One')
        self.wait(lambda: self.steps)
        self.tap('Two')
        self.tap('Three')
        self.go_on.set()
        self.wait(lambda: self.closed)
        self.assertEqual(self.steps, [('open', 'One'), ('cancel', 'One'), ('open', 'Three'), ('played', 'Three')])

    def test_back_after_a_second_tap_opens_neither(self):
        self.tap('One')
        self.wait(lambda: self.steps)
        self.tap('Two')
        self.page.back()
        self.go_on.set()
        self.wait(lambda: self.page.opening is None)
        self.assertEqual((self.steps, self.closed), ([('open', 'One'), ('cancel', 'One')], []))

    def test_leaving_the_page_ends_the_opening(self):
        self.tap('One')
        self.wait(lambda: self.steps)
        held = self.page.opening
        self.page.finish()
        self.assertEqual((held.cancelled, self.closed), (True, [1]))
        self.go_on.set()
        self.wait(lambda: self.page.opening is None)
        self.assertEqual(self.steps[-1], ('cancel', 'One'))

    def test_back_while_the_playlist_is_read_asks_kodi_nothing(self):      # a film behind the list is not stopped either
        def play(card, *a, ring=None):
            self.go_on.wait(3)
            return card
        with patch.object(live, 'play', play):
            self.tap('One')
            self.page.back()
            self.go_on.set()
            self.wait(lambda: self.page.opening is None)
        self.assertEqual((self.steps, self.closed), ([], []))


class Told(unittest.TestCase):
    """Kodi asks the server of an address what it is, on its main thread and where no Stop reaches it, unless it was told."""
    def test_a_playlist_is_told_and_nothing_else(self):
        for url, told in (('https://a.example/x.m3u8?t=1', True), ('http://a.example/x.m3u8|User-Agent=b', True), ('http://a.example/x.ts', False), ('C:/temp/live-x.m3u8', False)):
            said = []
            item = type('Item', (), {'setMimeType': lambda self, kind: said.append(kind), 'setContentLookup': lambda self, on: said.append(on)})()
            live._told(item, url)
            self.assertEqual(said, ['application/vnd.apple.mpegurl', False] if told else [], url)

    def test_every_channel_is_told_before_it_is_opened(self):
        text = Path(live.__file__).read_text(encoding='utf-8').splitlines()
        opened = [n for n, line in enumerate(text) if 'xbmc.Player().play(' in line]
        self.assertEqual((len(opened), [text[n - 1].strip()[:6] for n in opened]), (2, ['_told('] * 2))


class SearchIconWiring(unittest.TestCase):
    """The Windows search icon starts the channel chooser on All channels; Edit starts it on Quick picks."""
    def test_the_icon_asks_for_channels_and_the_chooser_reads_it(self):
        text = (Path(live.__file__)).read_text(encoding='utf-8')
        self.assertIn("self.edit('channels')", text)
        chooser = (Path(live.__file__).parent / 'live_edit.py').read_text(encoding='utf-8')
        self.assertIn("args[:1] == ['channels']", chooser)


class MenuWatchNow(unittest.TestCase):
    def test_windows_menu_starts_with_watch_now_and_keeps_the_other_rows(self):
        text = Path(live.__file__).read_text(encoding='utf-8')
        self.assertIn("'label': t('Watch now')", text)
        self.assertIn("if os.name == 'nt':        # Windows (design round 4): Watch now heads the menu", text)
        self.assertIn("elif choice == first + 1:", text)


if __name__ == '__main__':
    unittest.main()

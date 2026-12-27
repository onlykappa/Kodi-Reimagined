import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'))
import store_top as st  # noqa: E402

CATS = 'addons://repos/repository.xbmc.org/'
VIDEO = CATS + 'xbmc.addon.video/'


class Browser:
    """Kodi's add-on browser, as far as go_to(), visit() and the watcher look at it. Time only moves when somebody waits."""
    LOGINFO, LOGWARNING = 1, 2

    def __init__(self, ids, path=VIDEO, row=0, view=50, loads_after=0, page=True, folder_rows=False, props=True, on_wait=None):
        self.ids, self.path, self.row, self.view, self.loads_after, self.page = ids, path, row, view, loads_after, page
        self.folder_rows, self.props, self.on_wait = folder_rows, props, on_wait
        self.now, self.open, self.dialog, self.done, self.home, self.logged = 0.0, True, False, [], {}, []

    def clock(self):
        return self.now

    def waitForAbort(self, seconds):
        self.now += seconds
        if self.on_wait:
            self.on_wait(self)
        return False

    def sleep(self, ms):
        self.waitForAbort(ms / 1000.0)

    def Monitor(self):
        return self

    def abortRequested(self):
        return False

    def log(self, text, level=0):
        self.logged.append(text)

    setProperty = lambda self, key, value: self.home.__setitem__(key, value)
    clearProperty = lambda self, key: self.home.pop(key, None)

    def getCondVisibility(self, cond):
        return {st.BROWSER: self.open, 'Control.IsVisible(%d)' % self.view: True, 'Control.HasFocus(%d)' % self.view: not self.dialog,
                'Window.IsActive(addoninformation)': self.dialog}.get(cond, self.folder_rows if 'IsFolder' in cond else False)

    def getInfoLabel(self, label):
        loaded = self.now >= self.loads_after
        if label.startswith('Window(home)'):
            return self.home.get(st.HOLD, '')
        if label == 'Container.FolderPath':
            return self.path if loaded else ''
        if label == 'Container.NumItems':
            return str(len(self.ids)) if loaded else ''
        if label == 'Container.CurrentItem':
            return str(self.row + 1)
        item, _, what = label.partition(').') if 'Absolute' not in label else label.rpartition(').ListItemAbsolute(')
        n = int(what.split(')')[0]) if 'Absolute' in label else self.row
        if n >= len(self.ids):
            return ''
        if 'Addon.ID' in label:
            return self.ids[n] if self.props else ''
        return self.path + self.ids[n]

    def executebuiltin(self, text, wait=False):
        self.done.append(text)
        if text.startswith('SetFocus('):
            self.row = int(text.split(',')[1])
        elif text.startswith('Action(Select'):
            self.dialog = self.page
        elif text.startswith('ClearProperty'):
            self.home.pop(st.HOLD, None)


IDS = ['plugin.video.a%03d' % n for n in range(189)]
IDS[150] = 'plugin.video.youtube'


class GoTo(unittest.TestCase):
    def go(self, kodi, ident='plugin.video.youtube', folder=VIDEO):
        placed = []
        return st.go_to(kodi, kodi, folder, ident, lambda: placed.append(kodi.row), clock=kodi.clock), placed

    def test_the_row_then_the_page(self):
        kodi = Browser(IDS, row=132, loads_after=2)          # still loading for two seconds
        self.assertEqual(self.go(kodi), ('page', [150]))
        self.assertEqual(kodi.done, ['SetFocus(50,150,absolute)', 'Action(Select,addonbrowser)'])

    def test_a_row_without_the_id_property_is_known_by_its_path(self):
        self.assertEqual(self.go(Browser(IDS, props=False))[0], 'page')

    def test_the_view_on_screen_is_used(self):
        kodi = Browser(IDS, view=52)
        self.go(kodi)
        self.assertEqual(kodi.done[0], 'SetFocus(52,150,absolute)')

    def test_no_page_leaves_the_list_on_the_row(self):
        kodi = Browser(IDS, page=False)
        self.assertEqual(self.go(kodi), ('row', [150]))
        self.assertLess(kodi.now, st.PAGE + 1)

    def test_a_folder_row_is_not_pressed(self):
        kodi = Browser(IDS, folder_rows=True)
        self.assertEqual(self.go(kodi)[0], 'row')
        self.assertNotIn('Action(Select,addonbrowser)', kodi.done)

    def test_not_in_the_list_moves_nothing_and_soon_gives_up(self):
        kodi = Browser(IDS)
        self.assertEqual(self.go(kodi, 'plugin.video.none'), ('', []))
        self.assertEqual(kodi.done, [])
        self.assertLess(kodi.now, 1)

    def test_a_list_that_never_loads_or_is_another_folder_is_bounded(self):
        for kodi in (Browser(IDS, loads_after=999), Browser(IDS, path=CATS)):
            self.assertEqual(self.go(kodi), ('', []))
            self.assertEqual(kodi.done, [])
            self.assertLess(kodi.now, st.FIND + 1)

    def test_leaving_the_browser_or_no_id_stops_at_once(self):
        kodi = Browser(IDS)
        kodi.open = False
        self.assertEqual(self.go(kodi), ('', []))
        self.assertEqual(self.go(Browser(IDS), ''), ('', []))


class Visit(unittest.TestCase):
    """addons_list.visit() with the real watcher logic looking four times a second in between."""

    def visit(self, ident, **kw):
        import addons_list
        guard, seen = st.Guard(), {}

        def tick(kodi):
            path = kodi.getInfoLabel('Container.FolderPath')
            hold = st.held(kodi.home.get(st.HOLD), path)
            seen[hold] = True
            if guard.step(kodi.open, path, len(IDS), kodi.row + 1, not kodi.dialog, hold):
                kodi.executebuiltin('SetFocus(50,0,absolute)')
            if kodi.now > 8:
                kodi.dialog = False             # the page is closed
            if kodi.now > 12:
                kodi.open = False               # and then the list
        kodi = Browser(IDS, row=132, on_wait=tick, **kw)
        with mock.patch.object(st.time, 'monotonic', kodi.clock):
            addons_list.visit(kodi, kodi, VIDEO, ident)
        self.assertEqual(kodi.home, {})         # nothing left held
        self.assertEqual(kodi.done[0], 'ActivateWindow(addonbrowser,%s,return)' % VIDEO)
        return kodi, seen

    def test_the_watcher_leaves_the_found_row_alone(self):
        kodi, seen = self.visit('plugin.video.youtube', loads_after=1)
        self.assertEqual(kodi.row, 150)         # also after its page closed
        self.assertIn('placed', seen)
        self.assertNotIn('SetFocus(50,0,absolute)', kodi.done)

    def test_not_found_opens_at_the_top_as_before(self):
        kodi, _ = self.visit('plugin.video.none')
        self.assertEqual((kodi.row, kodi.done[1:]), (0, ['SetFocus(50,0,absolute)']))


class StoreTop(unittest.TestCase):
    def test_a_folder_walked_into_opens_at_the_top(self):
        g = st.Guard()
        self.assertFalse(g.step(True, CATS, 8, 1, True))
        self.assertFalse(g.step(True, VIDEO, 0, 0, True))        # still loading: wait for the rows
        self.assertTrue(g.step(True, VIDEO, 189, 133, True))     # Kodi put it on the row last used (Beta 2): back to row 1
        self.assertFalse(g.step(True, VIDEO, 189, 133, True))    # once only: the person can move

    def test_back_keeps_the_place_in_the_parent(self):
        g = st.Guard()
        g.step(True, CATS, 8, 3, True)
        g.step(True, VIDEO, 189, 1, True)
        self.assertFalse(g.step(True, CATS, 8, 3, True))

    def test_already_on_the_first_row_or_focus_elsewhere_changes_nothing(self):
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 1, True))
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 133, False))   # Back or Search has the focus: never take it

    def test_leaving_the_browser_forgets(self):
        g = st.Guard()
        g.step(True, VIDEO, 189, 1, True)
        self.assertFalse(g.step(False, '', 0, 0, False))
        self.assertTrue(g.step(True, VIDEO, 189, 20, True))      # coming back in later is entering again

    def test_a_held_folder_waits_and_a_placed_one_is_left_alone(self):
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 133, True, 'wait'))
        self.assertTrue(g.step(True, VIDEO, 189, 133, True))              # given up: the first row after all
        g = st.Guard()
        self.assertFalse(g.step(True, VIDEO, 189, 133, True, 'wait'))
        self.assertFalse(g.step(True, VIDEO, 189, 151, True, 'placed'))
        self.assertFalse(g.step(True, VIDEO, 189, 151, True))
        self.assertFalse(g.step(True, CATS, 8, 2, True))                  # Back to the categories keeps its place
        self.assertTrue(g.step(True, VIDEO, 189, 151, True))              # walked into by hand: the top again

    def test_a_hold_is_for_its_own_folder(self):
        self.assertEqual(st.held('wait|' + VIDEO, VIDEO.rstrip('/')), 'wait')
        self.assertEqual(st.held('placed|' + VIDEO, CATS), '')
        self.assertEqual(st.held('', ''), '')

    def test_a_moment_without_a_path_is_not_a_new_folder(self):
        g = st.Guard()
        g.step(True, VIDEO, 189, 1, True)
        self.assertFalse(g.step(True, '', 0, 0, False))
        self.assertFalse(g.step(True, VIDEO, 189, 40, True))

    def test_the_watcher_clears_a_placed_hold(self):
        kodi = Browser(IDS, row=150)
        kodi.home[st.HOLD] = 'placed|' + VIDEO
        ticks = iter([False, False, True])
        st.run(kodi, SimpleNamespace(waitForAbort=lambda s: next(ticks)), self.fail)
        self.assertEqual((kodi.row, kodi.home), (150, {}))


class Icons(unittest.TestCase):
    """Sir, 2026-12-23: the add-on pictures were slow. Installed ones come from this PC; the others start as the puzzle piece."""
    def setUp(self):
        import addon_icons
        import tempfile
        self.icons, self.temp = addon_icons, tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)

    def kodi(self, *addons):
        import json
        return SimpleNamespace(executeJSONRPC=lambda text: json.dumps({'result': {'addons': [{'addonid': i, 'thumbnail': t} for i, t in addons]}}))

    def test_installed_pictures_are_saved_once_and_again_when_they_change(self):
        import os
        import urllib.parse
        picture = self.home / 'an add-on/icon.png'
        picture.parent.mkdir()
        picture.write_bytes(b'one')
        kodi = self.kodi(('a', 'image://%s/' % urllib.parse.quote(str(picture), safe='')), ('gone', str(self.home / 'none.png')), ('web', 'image://https%3a%2f%2fx%2ficon.png/'), ('none', ''))
        kept = self.home / 'kept'
        self.assertEqual(self.icons.keep(kodi, str(kept)), ['a'])
        self.assertEqual(os.listdir(kept), ['a.png'])
        with mock.patch.object(self.icons.shutil, 'copy2', side_effect=AssertionError('copied again')):
            self.icons.keep(kodi, str(kept))
        picture.write_bytes(b'two, longer')
        self.icons.keep(kodi, str(kept))
        self.assertEqual((kept / 'a.png').read_bytes(), b'two, longer')

    def browser(self, count):
        """The add-ons browser with `count` offered add-ons; what it is told is in .home."""
        home = {}

        def told(text):
            name, value = text[len('SetProperty('):-len(',home)')].split(',', 1)
            home[name] = value

        def label(text):
            n = int(text.split('ListItemAbsolute(')[1].split(')')[0])
            return '' if n >= count else 'plugin.%d' % n if text.endswith('Property(Addon.ID)') else 'image://https%%3a%%2f%%2fweb%%2f%d.png/' % n
        kodi = self.kodi()
        kodi.getInfoLabel, kodi.executebuiltin, kodi.home = label, told, home
        kodi.getCondVisibility = lambda text: text == 'Control.IsVisible(50)'
        return kodi

    def wait_for(self, pictures, count):
        import time
        end = time.monotonic() + 5
        while time.monotonic() < end:
            pictures.publish()
            if len(pictures.ready) + len(pictures.failed) >= count and not pictures.workers:
                return
            time.sleep(.01)
        self.fail('no pictures')

    def test_offered_pictures_are_fetched_ahead_and_there_at_once_the_next_time(self):
        asked = []

        def load(address):
            asked.append(address)
            return b'' if address.endswith('/3.png') else b'\x89PNG'
        kodi = self.browser(100)
        pictures = self.icons.Pictures(kodi, str(self.home), lambda p: p, self.fail, load)
        pictures.step(True, 'addons://a/', 100, 1)
        self.wait_for(pictures, 1 + self.icons.AHEAD)
        self.assertEqual(sorted(asked), sorted('https://web/%d.png' % n for n in range(1 + self.icons.AHEAD)))
        self.assertIn('|plugin.0|', kodi.home[self.icons.HAVE])
        self.assertEqual(kodi.home[self.icons.FAIL], '|plugin.3|')
        pictures.step(True, 'addons://a/', 100, 1)
        self.assertEqual(len(asked), 1 + self.icons.AHEAD)                             # each one once
        again = self.icons.Pictures(kodi, str(self.home), lambda p: p, self.fail, lambda address: b'')
        kodi.home.clear()
        again.step(True, 'addons://a/', 100, 1)
        self.assertIn('|plugin.0|', kodi.home[self.icons.HAVE])                        # after the first look, nothing to wait for

    def test_a_kept_picture_is_not_fetched_again_until_it_is_old(self):
        import time
        asked = []
        load = lambda address: asked.append(address) or b'\xff\xd8\xff'
        folder = str(self.home)
        first = self.icons.get(folder, 'a', ['one', 'two'], load)
        self.assertEqual((first, self.icons.get(folder, 'a', ['one'], load), asked), (str(self.home / 'a.png'),) * 2 + (['one'],))
        def offline(address):
            raise OSError
        later = lambda: time.time() + self.icons.OLD + 9
        self.assertEqual(self.icons.get(folder, 'a', ['one'], offline, later), first)      # an old one is better than none
        self.assertEqual(self.icons.get(folder, 'b', ['one'], offline), '')
        self.assertEqual(self.icons.get(folder, '../b', ['one'], load), '')
        self.assertEqual([p.name for p in self.home.iterdir()], ['a.png'])

    def test_a_fault_never_stops_the_watcher(self):
        said = []
        def broken(*args):
            raise RuntimeError
        pictures = self.icons.Pictures(SimpleNamespace(getCondVisibility=broken, executeJSONRPC=broken, getInfoLabel=broken, executebuiltin=broken), str(self.home), lambda p: p, said.append)
        pictures.step(True, 'addons://a/', 9, 1)
        self.assertEqual(said, ['Kodi Windows add-on pictures: RuntimeError'] * 2)


class RepositorySearch(unittest.TestCase):
    """Sir's PC, 2026-12-23: after the search nothing came. addons://repos/<id>/ is only the list of repositories again; the page of one is addons://<id>/."""
    def search(self, typed, browser=True, again=()):
        import sys
        import types
        from unittest import mock
        ran, asked, typed, again = [], [], list(typed), list(again)
        boxes = types.SimpleNamespace(input=lambda *a: typed.pop(0), select=lambda *a: 0)
        gui = types.SimpleNamespace(Dialog=lambda: boxes)
        kodi = types.SimpleNamespace(executebuiltin=ran.append, sleep=lambda ms: None, getCondVisibility=lambda text: browser and 'addonbrowser' in text)
        repos = {'addons': [{'addonid': 'repository.one', 'name': 'First'}, {'addonid': 'repository.two', 'name': 'Second'}]}
        folder = str(Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap')
        ui = types.SimpleNamespace(ask=lambda title, text, *buttons: asked.append(title) or again.pop(0))
        with mock.patch.object(sys, 'path', [folder] + sys.path), mock.patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': gui, 'set_controls': ui}):
            sys.modules.pop('addons_store', None)
            import addons_store
            with mock.patch.object(addons_store.data, 'rpc', lambda *a: repos), mock.patch.object(addons_store, 'pick_list', lambda: None):
                addons_store.repo_search()
        return ran, asked

    def test_one_match_opens_that_repository(self):
        self.assertEqual(self.search(['sec']), (['Container.Update(addons://repository.two/)'], []))
        self.assertEqual(self.search(['sec'], browser=False)[0], ['ActivateWindow(addonbrowser,addons://repository.two/,return)'])

    def test_nothing_found_is_said_and_can_be_tried_again(self):
        self.assertEqual(self.search(['zzz', 'first'], again=[True]), (['Container.Update(addons://repository.one/)'], ['Nothing found']))
        self.assertEqual(self.search(['zzz'], again=[False]), ([], ['Nothing found']))
        self.assertEqual(self.search(['']), ([], []))


if __name__ == '__main__':
    unittest.main()

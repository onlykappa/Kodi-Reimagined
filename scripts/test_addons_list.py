"""Version 1.2 Set 1 board 2: My add-ons by category and add-on search on Windows (migration/windows/ui/addonslist.py, the Windows bootstrap's addons_list.py
and addons_data.py).

The owner's condition: every add-on shows its proper logo (its own icon). Rows: icon, name, "Version x", Update ready, On/Off, dimmed when off. Categories on the left
with counts, the list on the right, search results in one wide list saying each result's category. Only Kodi's own APIs are read. The arrows reach everything.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import sys
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(BOOT)]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


ui = load('win_addonslist', 'migration/windows/ui/addonslist.py')
data = load('win_addons_data', 'migration/windows/service.kodi.windows.bootstrap/addons_data.py')
script = load('win_addons_list', 'migration/windows/service.kodi.windows.bootstrap/addons_list.py')

# (id, name, type, content, enabled); "system" is installed but not listed under My add-ons
ADDONS = [('plugin.video.dailymotion_com', 'DailyMotion.com', 'xbmc.python.pluginsource', 'video', False),
          ('plugin.video.tmdb.mine', 'TMDb Helper', 'xbmc.python.pluginsource', 'video', True),
          ('plugin.audio.radio', 'Radio', 'xbmc.python.pluginsource', 'audio', True),
          ('script.tool', 'A tool', 'xbmc.python.script', 'executable', True),
          ('service.watch', 'Watcher', 'xbmc.service', None, True),
          ('skin.mine', 'Arctic Fuse 3', 'xbmc.gui.skin', None, True),
          ('service.subtitles.a4k', 'a4kSubtitles', 'xbmc.subtitle.module', None, True),
          ('metadata.tvshows.themoviedb.org.python', 'TMDb TV Shows', 'xbmc.metadata.scraper.tvshows', None, True),
          ('repository.mine', 'Kodi Add-on repository', 'xbmc.addon.repository', None, True),
          ('resource.language.en_gb', 'English', 'kodi.resource.language', None, True),
          ('script.module.requests', 'requests', 'xbmc.python.module', None, True)]
SYSTEM = [('xbmc.python', 'Python', 'xbmc.python', None, True)]
# what the repositories on this PC offer (installed: false); the first one is also installed, so a search must not list it twice
OFFERED = [('plugin.video.tmdb.mine', 'TMDb Helper', 'xbmc.python.pluginsource', 'video', True),
           ('plugin.video.viewtube', 'YouTube', 'xbmc.python.pluginsource', 'video', True),
           ('plugin.audio.3cat', '3Cat', 'xbmc.python.pluginsource', 'audio', True),
           ('script.module.six', 'six', 'xbmc.python.module', None, True)]
SYSTEM_IDS = {'xbmc.python'}     # what the package brought (addons_data.shipped)


class FakeKodi:
    def __init__(self, outdated=('plugin.video.tmdb.mine',)):
        self.outdated, self.calls, self.asked = outdated, [], []

    def executeJSONRPC(self, text):
        req = json.loads(text);params = req['params'];self.calls.append(req['method']);self.asked.append(params)
        if req['method'] == 'Files.GetDirectory':
            d = params['directory']
            if d == 'addons://user/':
                files = ['addons://user/all/', 'addons://user/xbmc.addon.video/', 'addons://user/other/']
            elif d == 'addons://user/all/':
                files = ['addons://user/all/%s/' % a[0] for a in ADDONS]
            elif d == 'addons://user/xbmc.addon.video/':
                files = ['plugin://%s/' % a[0] for a in ADDONS if a[3] == 'video']
            elif d == 'addons://user/other/':
                files = ['addons://user/other/%s/' % a[0] for a in ADDONS if a[3] != 'video']
            elif d == 'addons://outdated/':
                files = ['addons://outdated/%s/' % i for i in self.outdated]
            else:
                files = []
            return json.dumps({'result': {'files': [{'file': f, 'filetype': 'directory'} for f in files]}})
        if req['method'] == 'Addons.GetAddons':
            every = OFFERED if params.get('installed') is False else ADDONS + SYSTEM
            if 'content' in params:
                every = [a for a in every if a[3] == {'video': 'video', 'audio': 'audio', 'executable': 'executable'}[params['content']]]
            if 'type' in params:
                every = [a for a in every if a[2] == params['type']]
            return json.dumps({'result': {'addons': [{'addonid': a[0], 'name': a[1], 'type': a[2], 'version': '1.0.%d' % n, 'enabled': a[4], 'path': 'https://repo.invalid/omega/%s/%s-1.0.zip' % (a[0], a[0]),
                                                      'thumbnail': 'image://C%%3a%%5cKodi%%5caddons%%5c%s%%5cicon.png/' % a[0]} for n, a in enumerate(every)]}})
        return json.dumps({'error': {'code': -32601}})


class Data(unittest.TestCase):
    def setUp(self):
        self.kodi = FakeKodi()
        self.items = data.addons(self.kodi, SYSTEM_IDS)

    def test_my_addons_are_kodis_list_without_libraries(self):
        ids = [a['id'] for a in self.items]
        self.assertNotIn('xbmc.python', ids)               # not under My add-ons
        self.assertNotIn('script.module.requests', ids)    # a library
        self.assertEqual(len(ids), 10)
        self.assertEqual([a['name'] for a in self.items], sorted((a['name'] for a in self.items), key=str.lower))   # sorted by name

    def test_every_addon_has_its_own_icon(self):
        for a in self.items:
            self.assertIn(a['id'], a['icon'])               # the owner's condition: the add-on's own logo, from Kodi

    def test_categories(self):
        cat = {a['id']: a['category'] for a in self.items}
        self.assertEqual(cat['plugin.video.dailymotion_com'], 'video');self.assertEqual(cat['plugin.audio.radio'], 'music')
        self.assertEqual(cat['script.tool'], 'programs');self.assertEqual(cat['service.watch'], 'services')
        self.assertEqual(cat['skin.mine'], 'skins');self.assertEqual(cat['service.subtitles.a4k'], 'subtitles')
        self.assertEqual(cat['metadata.tvshows.themoviedb.org.python'], 'info');self.assertEqual(cat['repository.mine'], 'repos')
        self.assertEqual(cat['resource.language.en_gb'], 'other')
        counts = data.counts(self.items)
        self.assertEqual(counts['all'], 10);self.assertEqual(counts['video'], 2)
        self.assertEqual(sum(v for k, v in counts.items() if k != 'all'), 10)
        self.assertEqual([k for k, _ in data.CATEGORIES], ['all', 'video', 'music', 'programs', 'services', 'skins', 'subtitles', 'info', 'repos', 'other'])

    def test_on_off_and_update(self):
        by = {a['id']: a for a in self.items}
        self.assertFalse(by['plugin.video.dailymotion_com']['enabled']);self.assertTrue(by['plugin.video.tmdb.mine']['enabled'])
        # Kodi's JSON-RPC gives no per-add-on update flag and refuses addons://outdated/, so no row says Update ready yet (the count is System.AddonUpdateCount)
        self.assertFalse([a['id'] for a in self.items if a['update']])

    def test_only_the_persons_own(self):
        """Sir, 2026-12-23: a fresh start shows 0 add-ons. Everything the package brought is left out, and ours even without that list."""
        self.assertIn('metadata.tvshows.themoviedb.org.python', [a['id'] for a in data.addons(FakeKodi())])
        self.assertNotIn('metadata.tvshows.themoviedb.org.python', [a['id'] for a in data.addons(FakeKodi(), {'metadata.tvshows.themoviedb.org.python'})])
        self.assertEqual(data.addons(FakeKodi(), {a[0] for a in ADDONS + SYSTEM}), [])
        for ident in data.INTEGRATED + ('repository.xbmc.org', 'skin.arctic.fuse.3', 'script.module.anything'):
            self.assertTrue(data.is_part(ident), ident)
        self.assertEqual([a['id'] for a in data.addons(FakeKodi(), (), {'plugin.video.tmdb.mine'}) if a['update']], ['plugin.video.tmdb.mine'])

    def test_versions_as_people_know_them(self):
        self.assertEqual([data.plain_version(v) for v in ('1:1.6.8', '1:6.18.1+ios.1', '2.0', '', None)], ['1.6.8', '6.18.1', '2.0', '', ''])

    def test_search(self):
        self.assertEqual([a['name'] for a in data.search(self.items, 'tmdb')], ['TMDb Helper', 'TMDb TV Shows'])
        self.assertEqual([a['name'] for a in data.search(self.items, 'TMDB tv')], ['TMDb TV Shows'])
        self.assertEqual(data.search(self.items, '  '), [])
        self.assertEqual(data.search(self.items, 'nothing like this'), [])

    def test_search_also_finds_what_the_repositories_offer(self):
        # Beta 2 (Sir): "Find an add-on by name" found installed add-ons only ("Nothing found for youtube")
        offered = data.available(self.kodi, [a['id'] for a in self.items])
        self.assertEqual([a['id'] for a in offered], ['plugin.audio.3cat', 'plugin.video.viewtube'])   # not the installed one, not a library
        self.assertEqual(offered[1]['folder'], 'addons://all/xbmc.addon.video/')
        self.assertFalse(offered[1]['installed'])
        self.assertEqual([a['name'] for a in data.search(offered, 'youtube')], ['YouTube'])
        self.assertTrue(all(a['installed'] for a in self.items))
        row = script.rows(data.search(offered, '3cat'), True)[0]
        self.assertEqual((row[1]['state'], row[1]['line']), ('new', 'Music \u00b7 Version 1.0.2'))

    def test_kodi_apis_only(self):
        self.assertEqual(set(self.kodi.calls), {'Addons.GetAddons'})        # JSON-RPC refuses addons:// folders, so only Addons.GetAddons
        for path in ('addons_data.py', 'addons_list.py'):
            text = (BOOT / path).read_text(encoding='utf-8')
            for word in ('sqlite', 'Addons33', '.db'):
                self.assertNotIn(word, text)


class Rows(unittest.TestCase):
    def setUp(self):
        self.items = data.addons(FakeKodi(), SYSTEM_IDS)

    def test_list_rows(self):
        row = dict((r[1]['addonid'], r) for r in script.rows(self.items, False))
        label, props, icon = row['plugin.video.dailymotion_com']
        self.assertEqual((label, props['line'], props['state'], props['update']), ('DailyMotion.com', 'Version 1.0.0', 'off', ''))
        self.assertEqual(icon, 'C:\\Kodi\\addons\\plugin.video.dailymotion_com\\icon.png')      # the file on this PC, at once
        self.assertEqual([script.shown_picture(i) for i in ('', 'DefaultAddon.png', 'https://x/icon.png')], [script.PIECE, script.PIECE, 'https://x/icon.png'])
        self.assertEqual(row['plugin.video.tmdb.mine'][1]['update'], '')     # no per-add-on update flag from Kodi yet
        self.assertEqual(row['plugin.video.dailymotion_com'][1]['folder'], 'addons://user/xbmc.addon.video/')   # where Kodi lists it: pressing opens Kodi's list there (stopgap)

    def test_search_rows_say_their_category(self):
        row = dict((r[1]['addonid'], r) for r in script.rows(data.search(self.items, 'tmdb'), True))
        self.assertEqual(row['plugin.video.tmdb.mine'][1]['line'], 'Video \u00b7 Version 1.0.1')
        self.assertEqual(row['metadata.tvshows.themoviedb.org.python'][1]['line'], 'Film and show info \u00b7 Version 1.0.7')

    def test_results_line_and_card(self):
        self.assertEqual(script.results_line(2), '2 RESULTS');self.assertEqual(script.results_line(1), '1 RESULT')
        self.assertEqual(script.card_height(2), 252);self.assertEqual(script.card_height(40), 6 * 126);self.assertEqual(script.card_height(0), 126)


class Window(unittest.TestCase):
    def setUp(self):
        self.text = ui.page()
        self.root = ET.fromstring(self.text.split('\n', 2)[2])
        self.ids = {c.get('id'): c for c in self.root.iter('control') if c.get('id')}

    def test_controls(self):
        for ident in ('9001', '9002', '9100', '9200', '9300', '9201', '9301'):
            self.assertIn(ident, self.ids)
        self.assertEqual(self.ids['9100'].get('type'), 'list');self.assertEqual(self.ids['9200'].get('type'), 'list')
        self.assertEqual(ui.NAME, 'IOSAddonsList.xml')
        self.assertIn("'IOSAddonsList.xml'", (BOOT / 'addons_list.py').read_text(encoding='utf-8'))

    def test_row_shows_logo_version_state(self):
        layout = ET.tostring(self.ids['9200'].find('itemlayout'), encoding='unicode')
        self.assertIn('$INFO[ListItem.Art(icon)]', layout)                 # the add-on's own icon
        self.assertIn('tile_mask.png', layout)                             # rounded like the board
        self.assertIn('ListItem.Property(line)', layout)
        for word in ('[B]On[/B]', '[B]Off[/B]', '[B]Update ready[/B]', '66FFFFFF'):   # 66FFFFFF: the dimmed icon of an add-on that is off
            self.assertIn(word, layout)

    def test_titles(self):
        for word in ('[B]My add-ons[/B]', '[B]Search add-ons[/B]', 'Window().Property(al.results)', 'Window().Property(al.query)', '>Search<'):
            self.assertIn(word, self.text)

    def test_arrows(self):
        nav = lambda i, d: [t.text for t in self.ids[i].findall(d)]
        self.assertEqual(nav('9100', 'onup'), ['9001']);self.assertEqual(sorted(nav('9100', 'onright')), ['9200', '9210'])   # 9210: the empty list's one button (board 8 screen 5)
        self.assertEqual(nav('9200', 'onup'), ['9002']);self.assertEqual(nav('9200', 'onleft'), ['9100'])
        self.assertEqual(nav('9300', 'onup'), ['9002'])
        self.assertEqual(nav('9001', 'onright'), ['9002']);self.assertEqual(nav('9002', 'onleft'), ['9001'])
        self.assertEqual(sorted(nav('9002', 'ondown')), ['9200', '9300', '9310']);self.assertEqual(sorted(nav('9001', 'ondown')), ['9100', '9300'])

    def test_focus_ring_everywhere(self):
        for ident in (9001, 9002, 9100, 9200, 9300):
            self.assertIn('Control.HasFocus(%d)' % ident, self.text)


class Search(unittest.TestCase):
    """Sir, 2026-12-23, beta 3: Search add-ons was blank for minutes, with one white button without words."""

    def test_kodi_is_never_asked_for_pictures_of_add_ons_that_are_not_installed(self):
        kodi = FakeKodi()
        offered = data.available(kodi)
        self.assertTrue(any(p.get('installed') is False for p in kodi.asked))
        for params in kodi.asked:
            if params.get('installed') is not True:
                self.assertFalse({'thumbnail', 'fanart'} & set(params.get('properties') or ()), params)
        self.assertEqual({a['icon'] for a in offered}, {''})
        self.assertEqual(offered[1]['pictures'], ['https://repo.invalid/omega/plugin.video.tmdb.mine/icon.png', 'https://repo.invalid/omega/plugin.video.tmdb.mine/resources/icon.png'])
        self.assertEqual([data.pictures(p) for p in ('', None, 'special://home/x.zip', 'https://a.zip')], [[]] * 4)

    def open(self, query='youtube', read=None, mode='search'):
        """The page on a small model of Kodi's window. read: what reading the repositories does (it runs in the search's own thread)."""
        case = self

        class Item:
            def __init__(self, label='', label2='', offscreen=False):
                self.label, self.props, self.art = label, {}, {}
            setArt = lambda self, art: self.art.update(art)
            setProperty = lambda self, k, v: self.props.__setitem__(k, v)
            getProperty = lambda self, k: self.props.get(k, '')
            select = lambda self, on: None

        class List:
            def __init__(self):
                self.items, self.at = [], 0
            reset = lambda self: self.__init__()
            addItems = lambda self, more: self.items.extend(more)
            addItem = lambda self, item: self.items.append(item)
            size = lambda self: len(self.items)
            getListItem = lambda self, n: self.items[n]
            getSelectedPosition = lambda self: self.at
            getSelectedItem = lambda self: self.items[self.at]
            selectItem = lambda self, n: setattr(self, 'at', n)
            setHeight = lambda self, h: None

        class Base:
            def __init__(self, *args):
                self.controls, self.props, self.focused, self.closed = {}, {}, 0, False
                case.page = self
            getControl = lambda self, n: self.controls.setdefault(n, List())
            setProperty = lambda self, k, v: self.props.__setitem__(k, v)
            getProperty = lambda self, k: self.props.get(k, '')
            clearProperty = lambda self, k: self.props.pop(k, None)
            setFocusId = lambda self, n: setattr(self, 'focused', n)
            getFocusId = lambda self: self.focused
            close = lambda self: setattr(self, 'closed', True)

            def doModal(self):
                self.onInit()
                case.inside()

        class Monitor:
            waitForAbort = lambda self, seconds=0: threading.Event().wait(.01)
            abortRequested = lambda self: False
        self.kodi = FakeKodi()
        xbmc = types.SimpleNamespace(executeJSONRPC=self.kodi.executeJSONRPC, log=lambda *a: None, LOGWARNING=2, LOGINFO=1, Monitor=Monitor)
        gui = types.SimpleNamespace(WindowXML=Base, ListItem=Item, Dialog=lambda: types.SimpleNamespace(input=lambda *a: query), Window=lambda n: types.SimpleNamespace(getProperty=lambda k: ''))
        addon = types.SimpleNamespace(Addon=lambda i: types.SimpleNamespace(getAddonInfo=lambda k: ''))
        real = data.available
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui, 'xbmcaddon': addon, 'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: p)}), mock.patch.object(script.data, 'shipped', return_value=SYSTEM_IDS), \
                mock.patch.object(script.data, 'available', side_effect=lambda kodi, have: (read() if read else None, real(kodi, have))[1]), \
                mock.patch('addon_icons.get', side_effect=lambda *a: ''):
            script.show(mode)

    def names(self):
        return [i.label for i in self.page.getControl(9300).items]

    def until(self, test):
        end = time.time() + 5
        while not test():
            self.assertLess(time.time(), end)
            time.sleep(.005)

    def test_a_repository_that_takes_a_minute(self):
        go = threading.Event()

        def inside():
            page = self.page
            self.assertEqual(self.names(), ['TMDb Helper', 'TMDb TV Shows'])          # the installed ones are there at once
            self.assertEqual((page.focused, page.props.get('al.wait'), page.props['al.empty.button']), (9300, 'true', ''))
            go.set()
            self.until(lambda: 'al.wait' not in page.props)
            self.assertEqual(page.props['al.results'], '2 RESULTS')
        self.inside = inside
        self.open('tmdb', lambda: go.wait(60))

        go.clear()

        def waiting():
            page = self.page
            self.assertEqual((self.names(), page.props.get('al.wait'), page.props['al.empty'], page.props['al.empty.button']), ([], 'true', '', ''))      # the circle, not Nothing found
            go.set()
            self.until(self.names)
            self.until(lambda: page.focused == 9300)
            self.assertEqual((self.names(), page.props['al.empty.button']), (['YouTube'], ''))
        self.inside = waiting
        self.open('youtube', lambda: go.wait(60))

    def test_nothing_found_and_a_repository_that_fails(self):
        def inside():
            self.until(lambda: 'al.wait' not in self.page.props)
            self.said = [self.page.props[k] for k in ('al.empty', 'al.empty.line', 'al.empty.button')]
        self.inside = inside
        self.open('zzz')
        self.assertEqual(self.said, ['Nothing found for \u201czzz\u201d', 'Check the spelling or try a shorter word.', 'Search again'])

        def broken():
            raise OSError
        self.open('zzz', broken)
        self.assertEqual(self.said[1:], ['Your repositories could not be read. Try again.', 'Search again'])
        self.open('tmdb', broken)
        self.assertEqual((self.names(), self.said), (['TMDb Helper', 'TMDb TV Shows'], ['', '', '']))

    def test_back_during_the_wait_ends_the_search(self):
        go = threading.Event()

        def inside():
            self.page.onAction(types.SimpleNamespace(getId=lambda: 92))
            self.assertTrue(self.page.closed)
            go.set()
            self.until(lambda: not [t for t in threading.enumerate() if t.name == 'kodi-windows-addon-search'])
        self.inside = inside
        self.open('youtube', lambda: go.wait(60))
        self.assertEqual(self.names(), [])                              # what came after is not put on a page that is gone

    def finder(self, count, exists, near=lambda: 0, at_once=1):
        painted, finder = [], None
        offered = [{'id': 'a%d' % n, 'pictures': ['one%d' % n, 'two%d' % n]} for n in range(count)]

        def wait(seconds):
            finder.stop()                                               # nothing left on the screen: the test ends here
            return True
        finder = script.Finder(lambda: offered, lambda found, failed: None, lambda row, address: painted.append((row, address)), near, 2, {}, wait,
                               lambda ident, addresses: next((a for a in addresses if exists(a)), ''), at_once)
        finder.run()
        return painted

    def test_the_page_is_never_touched_after_the_search_was_stopped(self):
        """Back in the middle of a change waits until it is over; nothing comes after it."""
        for kind in ('done', 'near', 'paint'):
            alive, late, started = [True], [], threading.Event()

            def touch(name, answer=None):
                if name == kind:
                    started.set()
                    time.sleep(.05)
                if not alive[0]:
                    late.append(name)
                return answer
            finder = script.Finder(lambda: [{'id': 'a%d' % n, 'pictures': ['p']} for n in range(4)], lambda found, failed: touch('done'),
                                   lambda row, address: touch('paint'), lambda: touch('near', 0), 0, {}, lambda s: True, lambda ident, addresses: 'p').start()
            self.assertTrue(started.wait(5))
            finder.stop()
            alive[0] = False                                            # the page closes now
            time.sleep(.15)
            self.assertEqual((kind, late), (kind, []))

    def test_pictures_only_for_the_rows_on_the_screen(self):
        asked = []
        painted = self.finder(100, lambda a: asked.append(a) or a.startswith('two'), lambda: 42)
        self.assertEqual({row for row, _ in painted}, set(range(42 - script.NEAR, 42 + script.NEAR + 1)))
        self.assertEqual(painted[0], (42, 'two40'))
        self.assertEqual(len(asked), 2 * len(painted))

        def offline(address):
            raise OSError
        self.assertEqual(self.finder(3, offline), [])                   # the puzzle piece stays

    def test_several_pictures_are_fetched_at_once_and_each_only_once(self):
        busy, most, asked, lock = [0], [0], [], threading.Lock()

        def slow(ident, addresses):
            with lock:
                busy[0] += 1
                asked.append(ident)
                most[0] = max(most[0], busy[0])
            time.sleep(.03)
            with lock:
                busy[0] -= 1
            return 'kept/' + ident
        painted, offered = [], [{'id': 'a%d' % n, 'pictures': ['p']} for n in range(9)]
        finder = script.Finder(lambda: offered, lambda found, failed: None, lambda row, address: painted.append(row), lambda: 0, 0, {}, lambda s: False, slow).start()
        end = time.monotonic() + 5
        while len(painted) < 9 and time.monotonic() < end:
            time.sleep(.01)
        finder.stop()
        self.assertEqual((sorted(painted), sorted(asked)), (list(range(9)), ['a%d' % n for n in range(9)]))
        self.assertGreater(most[0], 1)

    def test_the_page_never_shows_an_empty_button(self):
        for ident in ('9210', '9310'):
            group = next(g for g in ET.fromstring(ui.page().split('\n', 2)[2]).iter('control') if g.get('type') == 'group' and any(c.get('id') == ident for c in g.findall('control')))
            self.assertIn('!String.IsEmpty(Window().Property(al.empty.button))', group.findtext('visible'))
        self.assertEqual(ui.page().count('ring.png'), 2)


class Wiring(unittest.TestCase):
    def test_entry_and_build(self):
        service = (BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn("argv[1] == 'addons_list':\n        import addons_list\n        addons_list.show('search' if argv[2:3] == ['search'] else 'list')", service)
        self.assertIn('migration/windows/ui/addonslist.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))

    def test_home_count_is_all(self):
        home = load('win_addons_home_s', 'migration/windows/service.kodi.windows.bootstrap/addons_home.py')
        kodi = FakeKodi()
        self.assertEqual(home.counts(kodi, SYSTEM_IDS)[0], data.counts(data.addons(kodi, SYSTEM_IDS))['all'])


class InstallRow(unittest.TestCase):
    def test_the_search_row_follows_an_install_that_ends_after_the_page_closed(self):
        class Row(dict):
            def getProperty(self, key):
                return self.get(key, '')

            def setProperty(self, key, value):
                self[key] = value
        rows = [Row(addonid='plugin.a', state='new'), Row(addonid='plugin.b', state='new')]
        control = type('C', (), {'size': lambda s: 2, 'getListItem': lambda s, n: rows[n]})()
        answers = iter([False, True])
        xbmc = type('X', (), {'getCondVisibility': lambda s, text: next(answers)})()
        script.await_install(xbmc, control, 'plugin.b', type('E', (), {'wait': lambda s, t: False})())
        self.assertEqual([r['state'] for r in rows], ['new', 'on'])


if __name__ == '__main__':
    unittest.main()

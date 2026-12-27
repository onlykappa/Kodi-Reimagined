"""Inside an outside add-on (board addon-windows-01): ui/addonbrowse.py on the page the real steps build, and the bootstrap's addon_browse watcher. A model of Kodi, not Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib'), str(ROOT / 'migration/windows/service.kodi.windows.bootstrap')]


def load(name):
    spec = importlib.util.spec_from_file_location('v13b_' + name, str(ROOT / ('migration/windows/ui/%s.py' % name)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


import portrait  # noqa: E402
import addon_browse as watch  # noqa: E402
import addon_meta as meta  # noqa: E402
column, show, grid, wheel, dpad, ui = (load(n) for n in ('column', 'show', 'grid', 'wheel', 'dpad', 'addonbrowse'))


def before():
    """MyVideoNav.xml as column, show, grid and wheel leave it (the order of scripts/windows_apply_ui.py)."""
    page = column.wrap(portrait.video_nav('<window><defaultcontrol always="true">50</defaultcontrol><controls/></window>'), **column.PAGES['MyVideoNav.xml'])
    return wheel.place(grid.place(show.place(page)), 'MyVideoNav.xml')


BEFORE = before()
PLACED = ui.place(BEFORE)
BEFORE_CONDITIONS = {c for n in ET.fromstring(BEFORE).iter() for c in (n.get('condition'), n.text) if c}
ATOM = re.compile(r'\s*(\[|\]|\+|\||!|[A-Za-z][\w.]*(?:\((?:[^()]|\([^()]*\))*\))?(?:\.\w+(?:\([^()]*\))?)*)')


def truth(condition, facts):
    """Kodi's reading of a condition: '!' takes one term, '+' before '|'. facts: {label or bool name: value}; unknown names are empty / false."""
    tokens, at = [], 0
    while at < len(condition.rstrip()):
        m = ATOM.match(condition, at)
        if not m:
            raise ValueError('cannot read %r' % condition[at:at + 40])
        tokens.append(m.group(1))
        at = m.end()

    def atom(a):
        if a in facts and isinstance(facts[a], bool):
            return facts[a]
        m = re.match(r'(String|Integer)\.(\w+)\((.*)\)$', a)
        if not m:
            return False
        args = m.group(3).rsplit(',', 1) if m.group(2) != 'IsEmpty' else [m.group(3)]
        left = str(facts.get(args[0], '')).lower()
        if m.group(2) == 'IsEmpty':
            return not left
        right = str(facts.get(args[1], '' if args[1].startswith('Window(') else args[1])).lower()
        return {'IsEqual': left == right, 'Contains': right in left, 'StartsWith': left.startswith(right), 'EndsWith': left.endswith(right),
                'IsGreater': m.group(1) == 'Integer' and int(left or 0) > int(right or 0) if right.isdigit() else False}[m.group(2)]

    def term():
        t = tokens.pop(0)
        if t == '!':
            return not term()
        if t == '[':
            v = either()
            if tokens.pop(0) != ']':
                raise ValueError('bracket')
            return v
        return atom(t)

    def both():
        v = term()
        while tokens and tokens[0] == '+':
            tokens.pop(0)
            v = term() and v
        return v

    def either():
        v = both()
        while tokens and tokens[0] == '|':
            tokens.pop(0)
            v = both() or v
        return v
    out = either()
    if tokens:
        raise ValueError('left over: %s' % tokens)
    return out


def folder(name='', path=None, content='', root='', **more):
    facts = {'Container.PluginName': name, 'Container.FolderPath': path if path is not None else ('plugin://%s/' % name if name else 'videodb://movies/'),
             'Window(videos).Property(AB.Root)': root, 'Container.NumItems': 5}
    if content:
        facts['Container.Content(%s)' % content] = True
    facts.update(more)
    return facts


def node(root, ident):
    return next(n for n in root.iter('control') if n.get('id') == str(ident))


def chosen(facts, root=None):
    """The view CGUIViewControl picks in a folder without a saved one: the first visible of type list, else the first visible."""
    root = root if root is not None else ET.fromstring(PLACED)
    views = [node(root, i) for i in root.findtext('views').split(',')]
    seen = [v for v in views if all(truth(c.text, facts) for c in v.findall('visible'))]
    return int(next((v for v in seen if v.findtext('viewtype') == 'list'), seen[0] if seen else None).get('id')) if seen else None


class OurOwnAddons(unittest.TestCase):
    def test_every_bundled_add_on_that_can_list_folders_is_named(self):
        ids = set()
        plan = json.loads((ROOT / 'migration/ios/addon-plan.json').read_text(encoding='utf-8'))
        ids.update(a['id'] for a in plan['addons'] if a['id'].startswith('plugin.'))
        for lock in ('migration/ipa-addons/build-679.json', 'migration/loop-addons/source-lock.json', 'migration/addon-preserve/manifest.json'):
            text = (ROOT / lock).read_text(encoding='utf-8')
            ids.update(i for i in re.findall(r'"(plugin\.[a-z]+(?:\.[a-z][a-z_\-]*)*)"', text))
        for folder_ in ('migration/import-overlays', 'migration/provider-fallback/preserved'):
            for path in (ROOT / folder_).glob('*/addon.xml'):
                if 'pluginsource' in path.read_text(encoding='utf-8'):
                    ids.add(path.parent.name)
        self.assertGreater(len(ids), 12)
        self.assertEqual(sorted(ids - set(watch.OWN)), [])

    def test_the_skin_and_the_watcher_agree_on_who_is_outside(self):
        for name in watch.OWN:
            self.assertFalse(truth(ui.OUT, folder(name)), name)
            self.assertFalse(watch.outside(name))
        for name in ('plugin.video.example', 'plugin.video.youtube', 'plugin.video.umbrella2'):
            self.assertTrue(truth(ui.OUT, folder(name)), name)
            self.assertTrue(watch.outside(name))
        self.assertFalse(truth(ui.OUT, folder('')))

    def test_our_pages_and_the_library_keep_the_view_they_had(self):
        old, new = ET.fromstring(BEFORE), ET.fromstring(PLACED)
        for name in ('',) + watch.OWN:
            for content in ('', 'movies', 'tvshows', 'seasons', 'episodes', 'files', 'videos'):
                for items in (0, 5):
                    facts = folder(name, content=content, **{'Container.NumItems': items})
                    self.assertEqual(chosen(facts, new), chosen(facts, old), (name, content))
                    for part in new.find('controls').findall('control')[-1:]:
                        self.assertFalse(truth(part.findtext('visible'), facts))
                    for ident in ('9001', '51', '53'):
                        asked = lambda root: all(truth(c.text, facts) for c in node(root, ident).findall('visible'))
                        self.assertEqual(asked(old), asked(new), (name, content, ident))

    def test_nothing_else_on_the_page_changed(self):
        new = ET.fromstring(PLACED)
        controls = new.find('controls')
        cover, body = controls.findall('control')[-1], controls.findall('control')[-2]
        self.assertEqual(ET.tostring(cover), ET.tostring(ET.fromstring(ui.root_cover())))     # black over Kodi's video root (Sir, 2026-12-24)
        controls.remove(cover)
        controls.remove(body)
        parents = {c: q for q in new.iter() for c in q}
        for n in list(new.iter('control')):
            if any('KodiIOS' not in (v.text or '') and ui.SHOW_PAGE in (v.text or '') and ui.NONE in (v.text or '') for v in n.findall('visible')):
                parents[n].remove(n)
        for tag in ('onload', 'onunload'):
            new.remove([n for n in new.findall(tag) if 'AB.Panel' in n.text][0])
        new.find('views').text = ET.fromstring(BEFORE).findtext('views')
        for n in new.iter('control'):
            for v in list(n.findall('visible')):
                tail = '] + ![%s]' % ui.MINE
                if (v.text or '').endswith(tail):
                    v.text = v.text[1:-len(tail)]
                elif v.text == '![%s]' % ui.MINE:
                    n.remove(v)
            for tag in ('onup', 'ondown'):
                for e in list(n.findall(tag)):
                    if (e.get('condition') or '').startswith(ui.OUT):
                        n.remove(e)
        self.assertEqual(ET.tostring(new, encoding='unicode'), ET.tostring(ET.fromstring(BEFORE), encoding='unicode'))


class OutsidePages(unittest.TestCase):
    NAME = 'plugin.video.example'
    ROOT = 'plugin://plugin.video.example/'

    def setUp(self):
        self.page = ET.fromstring(PLACED)

    def view(self, path, content='', root='', **more):
        return chosen(folder(self.NAME, path, content, root, **more), self.page)

    def test_each_kind_of_folder_opens_in_its_view(self):
        self.assertEqual(self.view(self.ROOT), ui.CARDS)
        self.assertEqual(self.view(self.ROOT, root=self.ROOT), ui.CARDS)
        self.assertEqual(self.view(self.ROOT + '?content_type=video', root=self.ROOT), ui.CARDS)
        self.assertEqual(self.view(self.ROOT, root='plugin://another/'), ui.CARDS)
        self.assertEqual(self.view(self.ROOT + '?action=menu'), ui.LIST)
        self.assertEqual(self.view(self.ROOT + 'films/new'), ui.LIST)
        self.assertEqual(self.view(self.ROOT + 'films/', root=self.ROOT), ui.LIST)       # YouTube's kind of address
        self.assertEqual(self.view(self.ROOT + '?a=1', content='videos'), ui.LIST)
        for content in ('movies', 'tvshows', 'sets'):
            self.assertEqual(self.view(self.ROOT + '?a=1', content=content), ui.POSTERS)
            self.assertEqual(self.view(self.ROOT, content=content), ui.POSTERS)
        self.assertEqual(self.view(self.ROOT + '?a=1', content='seasons'), 50)           # the approved show page
        self.assertEqual(self.view(self.ROOT + '?a=1', content='episodes'), 52)

    def test_a_folder_always_has_a_view(self):
        for path in (self.ROOT, self.ROOT + 'a/', self.ROOT + '?x', self.ROOT + 'a'):
            for content in ('', 'movies', 'tvshows', 'episodes', 'seasons', 'files', 'videos', 'artists'):
                for root in ('', self.ROOT):
                    for items in (0, 1, 900):
                        self.assertIsNotNone(self.view(path, content, root, **{'Container.NumItems': items}))

    def test_conditions_are_well_formed_and_ids_are_single(self):
        for n in self.page.iter():
            for c in [n.get('condition')] + ([n.text] if n.tag == 'visible' else []):
                if c and c.strip() not in ('true', 'false'):
                    truth(c, folder(self.NAME))
                    if c not in BEFORE_CONDITIONS:
                        self.assertNotIn('!!', c.replace(' ', ''))
                    self.assertNotIn('$', c)
        for n in ET.fromstring(ui.variables()).iter('value'):
            truth(n.get('condition') or 'true', folder(self.NAME))
        ids = [n.get('id') for n in self.page.iter('control') if n.get('id')]
        for i in ui.IDS:
            self.assertEqual(ids.count(str(i)), 1, i)

    def test_arrows_reach_everything_and_the_panel_leaves_by_back_left_and_close(self):
        default, ids, edges = dpad.graph(PLACED)
        for view in ui.VIEWS:
            seen = dpad.reach(str(view), edges)
            self.assertIn(str(ui.BACK_F if view == ui.CARDS else ui.BACK), seen)
            self.assertIn(str(ui.SORT_F if view == ui.CARDS else ui.SORT), seen)
        for back in (ui.BACK_F, ui.BACK):
            self.assertTrue({str(v) for v in ui.VIEWS} <= dpad.reach(str(back), edges))
        rows = [ui.ROW_VIEW, ui.ROW_TILES, ui.ROW_LIST, ui.SORT_BY, ui.SORT_ORDER, ui.CLOSE]
        for i in rows + [ui.SCRIM, ui.HOLD]:
            self.assertTrue({str(r) for r in rows} <= dpad.reach(str(i), edges), i)
            control = node(self.page, i)
            for tag in ('onback', 'onleft'):
                done = [a.text for a in control.findall(tag)]
                self.assertEqual(done[0], 'ClearProperty(AB.Panel,videos)')
                self.assertEqual(len(done), 1 + len(ui.VIEWS))

    def test_sort_rows_are_kodis_own_and_the_views_use_its_builtin(self):
        for i in (3, 4):
            self.assertEqual(node(self.page, i).findall('onclick'), [])
        for i in (ui.ROW_VIEW, ui.ROW_TILES, ui.ROW_LIST):
            for click in node(self.page, i).findall('onclick'):
                self.assertRegex(click.text, r'^Container\.SetViewMode\(5[4-8]\)$')
        for view in ui.VIEWS:
            for tag in ('onclick', 'content', 'oninfo'):       # Kodi opens, plays and shows information by itself
                self.assertIsNone(node(self.page, view).find(tag))

    def test_an_empty_folder_draws_kodis_own_row_as_go_back(self):
        for view in ui.VIEWS:
            for tag in ('itemlayout', 'focusedlayout'):
                empty, full = node(self.page, view).findall(tag)
                self.assertTrue(truth(empty.get('condition'), {'Container.NumItems': 0}))
                self.assertFalse(truth(full.get('condition'), {'Container.NumItems': 0}))
                self.assertFalse(truth(empty.get('condition'), {'Container.NumItems': 1}))
                self.assertIn('Go back', ET.tostring(empty, encoding='unicode'))

    def test_the_ring_shows_only_with_the_focus(self):
        for view in ui.VIEWS:
            for lay in node(self.page, view).findall('focusedlayout'):
                text = ET.tostring(lay, encoding='unicode')
                self.assertIn('Control.HasFocus(%d)' % view, text)
            for lay in node(self.page, view).findall('itemlayout'):
                self.assertNotRegex(ET.tostring(lay, encoding='unicode'), r'ab_\w+_ring\.png')

    def test_words_pick_the_icon(self):
        icon = ET.fromstring(ui.variables()).find("variable[@name='Windows_AB_Icon']")

        def pick(label, plays=False):
            facts = {'ListItem.Label': label, 'ListItem.Property(IsPlayable)': 'true' if plays else ''}
            return next(v.text for v in icon if v.get('condition') is None or truth(v.get('condition'), facts)).split('ab_i_')[1][:-4]
        for label, want in (('Films', 'films'), ('Series', 'series'), ('Anime', 'anime'), ('Sports', 'sports'), ('Search', 'search'), ('My list', 'mylist'),
                            ('Recently watched', 'recent'), ('Settings', 'settings'), ('Etwas', 'folder'), ('..', 'back'), ('Next page', 'next'), ('Search films', 'search')):
            self.assertEqual(pick(label), want)
        self.assertEqual(pick('The Search', True), 'play')

    def test_placing_twice_changes_nothing_and_a_changed_page_is_refused(self):
        self.assertEqual(ui.place(PLACED), PLACED)
        with self.assertRaises(ValueError):
            ui.place('<window><views>50</views><controls/></window>')

    def test_install_writes_the_page_the_words_the_font_and_every_picture(self):
        with tempfile.TemporaryDirectory() as box:
            folder_ = Path(box) / '1080i'
            folder_.mkdir()
            (folder_ / 'MyVideoNav.xml').write_text(BEFORE, encoding='utf-8')
            (folder_ / 'Includes.xml').write_text('<includes/>', encoding='utf-8')
            (folder_ / 'Font.xml').write_text('<fonts><fontset id="Default"/></fonts>', encoding='utf-8')
            self.assertIn('MyVideoNav.xml', ui.install(box))
            self.assertEqual(ui.install(box), [])
            self.assertIn(ui.INCLUDE, (folder_ / 'Includes.xml').read_text(encoding='utf-8'))
            self.assertIn('wd_ab_name', (folder_ / 'Font.xml').read_text(encoding='utf-8'))
            asked = set(re.findall(r'portrait/(ab_\w+\.png)', PLACED + ui.variables()))
            self.assertEqual({q for q in asked if not (Path(box) / 'extras/portrait' / q).is_file()}, set())


class FakeXbmc:
    def __init__(self, name, path, true=(), obeys=True):
        self.name, self.path, self.true, self.obeys, self.ran = name, path, set(true) | {'Window.IsActive(videos)'}, obeys, []

    def getCondVisibility(self, condition):
        return condition in self.true

    def getInfoLabel(self, label):
        return {'Container.PluginName': self.name, 'Container.FolderPath': self.path}.get(label, '')

    def executebuiltin(self, line):
        self.ran.append(line)
        if self.obeys:
            self.true.discard('Control.IsVisible(54)')


class FakeWindow(dict):
    def setProperty(self, key, value):
        self[key] = value

    def clearProperty(self, key):
        self.pop(key, None)

    def getProperty(self, key):
        return self.get(key, '')


class Watching(unittest.TestCase):
    FACTS = staticmethod(lambda name: ('[B]Films[/B][CR] and more', '/art/fanart.jpg'))

    def test_the_front_page_gets_its_line_and_is_left_as_it_is(self):
        kodi, window = FakeXbmc('plugin.video.example', 'plugin://plugin.video.example/', ['Control.IsVisible(54)']), FakeWindow()
        watcher = watch.Watcher(kodi, self.FACTS)
        self.assertEqual(watcher.step(window), 'facts')
        self.assertEqual(window, {'AB.Id': 'plugin.video.example', 'AB.Root': 'plugin://plugin.video.example/', 'AB.Line': 'Films and more', 'AB.Fanart': '/art/fanart.jpg'})
        self.assertIsNone(watcher.step(window))
        self.assertEqual(kodi.ran, [])

    def test_a_deeper_folder_shown_as_cards_becomes_the_list_before_the_cards_are_hidden(self):
        kodi, window = FakeXbmc('plugin.video.example', 'plugin://plugin.video.example/new/', ['Control.IsVisible(54)'], obeys=False), FakeWindow()
        watcher = watch.Watcher(kodi, self.FACTS)
        self.assertEqual(watcher.step(window), 'list')
        self.assertEqual((kodi.ran, window), (['Container.SetViewMode(57)'], {}))
        kodi.obeys = True
        self.assertEqual(watcher.step(window), 'list')
        self.assertEqual(window['AB.Root'], 'plugin://plugin.video.example/')

    def test_our_own_add_ons_and_other_windows_are_never_touched(self):
        for name in watch.OWN + ('',):
            kodi, window = FakeXbmc(name, 'plugin://%s/a/' % name, ['Control.IsVisible(54)']), FakeWindow()
            self.assertIsNone(watch.Watcher(kodi, self.FACTS).step(window))
            self.assertEqual((kodi.ran, window), ([], {}))
        kodi = FakeXbmc('plugin.video.example', 'plugin://plugin.video.example/')
        kodi.true.clear()
        self.assertIsNone(watch.Watcher(kodi, self.FACTS).step(FakeWindow()))


class FromTmdb(unittest.TestCase):
    """Sir, 2026-12-23, on add-on pages without posters: "we need meta data from tmdb at all times"."""
    DUNE = {'id': 438631, 'title': 'Dune', 'release_date': '2021-09-15', 'poster_path': '/new.jpg', 'backdrop_path': '/wide.jpg', 'overview': 'Sand.', 'vote_average': 7.84}
    OLD = {'id': 841, 'title': 'Dune', 'release_date': '1984-12-14', 'poster_path': '/old.jpg'}

    def test_what_a_row_names(self):
        self.assertEqual(meta.hint('movie', '[B]Dune[/B] (2021) [COLOR red][HD][/COLOR]'), ('movie', 'Dune', '2021', '', ''))
        self.assertEqual(meta.hint('movie', '3. Dune', '2021', '438631', 'tt1160419'), ('movie', 'Dune', '2021', '438631', 'tt1160419'))
        self.assertEqual(meta.hint('movie', '12 Monkeys')[1], '12 Monkeys')
        self.assertIsNone(meta.hint('', 'Clip 1'))
        self.assertIsNone(meta.hint('movie', '[HD]'))

    def test_only_the_same_name_and_year(self):
        both = [self.OLD, self.DUNE]
        self.assertEqual(meta.pick(both, 'movie', 'dune', '2021')['id'], 438631)
        self.assertEqual(meta.pick(both, 'movie', 'Dune', '2020')['id'], 438631)
        self.assertIsNone(meta.pick(both, 'movie', 'Dune', '2010'))
        self.assertIsNone(meta.pick(both, 'movie', 'Dune Part Two', '2021'))
        self.assertEqual(meta.pick([{'name': 'Pok\u00e9mon', 'first_air_date': '1997-04-01'}], 'tv', 'Pokemon', '')['name'], 'Pok\u00e9mon')
        self.assertIsNone(meta.pick([{'name': '\u6771\u4eac'}], 'tv', '\u5927\u962a', ''))

    def test_asking(self):
        asked = []

        def get(path, query):
            asked.append(path)
            if path == '/search/movie':
                return {'results': [self.OLD, self.DUNE]}
            return dict(self.DUNE, runtime=155, genres=[{'name': 'Science Fiction'}])
        found = meta.look_up(('movie', 'Dune', '2021', '', ''), False, get)
        self.assertEqual((found['Poster'], found['Year'], found['Rating'], asked), ('https://image.tmdb.org/t/p/w500/new.jpg', '2021', '7.8', ['/search/movie']))
        found = meta.look_up(('movie', 'Whatever', '', '438631', ''), True, get)
        self.assertEqual((found['Length'], found['Genre'], asked[1:]), ('155', 'Science Fiction', ['/movie/438631']))

    def store(self, get, folder):
        return meta.Store(str(Path(folder) / 'x' / 'titles.json'), get, lambda: self.now)

    def test_the_store_keeps_answers_and_asks_again_after_a_failure(self):
        what, self.now, calls = ('movie', 'Dune', '2021', '', ''), 1000, []

        def get(path, query):
            calls.append(path)
            if len(calls) == 1:
                raise OSError
            return {'results': [self.DUNE]}
        with tempfile.TemporaryDirectory() as folder:
            store = self.store(get, folder)
            store.want([(what, False)])
            self.assertTrue(store.one())
            self.assertIsNone(store.find(what))                                  # no internet is not "not found"
            store.want([(what, False)])
            self.assertFalse(store.one())                                        # not hammered
            self.now += 31
            store.want([(what, False)])
            store.one()
            self.assertEqual(store.find(what)['id'], '438631')
            nothing = ('movie', 'Nothing', '', '', '')
            store.want([(nothing, False)])
            store.one()
            self.assertEqual(store.find(nothing), {})
            store.save()
            again = self.store(get, folder)
            self.assertEqual((again.find(what)['id'], again.find(nothing)), ('438631', {}))
            self.now += meta.WEEK + 1
            self.assertIsNone(again.find(nothing))

    def test_a_folder_without_posters_and_the_page_of_one(self):
        outer, self.now = self, 1

        class Kodi:
            true = {'Window.IsActive(videos)', 'Control.IsVisible(55)', 'Container.Content(movies)'}
            name, rows, item = 'plugin.video.other', [('Dune', '2021', ''), ('Own poster', '2020', 'http://x/p.jpg'), ('Unknown', '', '')], {}

            def getCondVisibility(self, condition):
                return condition in self.true

            def getInfoLabel(self, label):
                return {'Container.PluginName': self.name, 'Container.NumItems': str(len(self.rows))}.get(label, '')

            def executeJSONRPC(self, text):
                out = {}
                for label in json.loads(text)['params']['labels']:
                    m = re.match(r'Container\(55\)\.ListItemNoWrap\((-?\d+)\)\.(.+)', label)
                    if m:
                        row = self.rows[int(m.group(1))] if 0 <= int(m.group(1)) < len(self.rows) else ('', '', '')
                        out[label] = {'Label': row[0], 'Year': row[1], 'Art(poster)': row[2], 'DBType': 'movie' if row[0] else ''}.get(m.group(2), '')
                    else:
                        out[label] = self.item.get(label, '')
                return json.dumps({'result': out})

        def get(path, query):
            return outer.DUNE if path.startswith('/movie/') else {'results': [outer.DUNE] if query['query'] == 'Dune' else []}
        kodi, window, home = Kodi(), FakeWindow(), FakeWindow()
        with tempfile.TemporaryDirectory() as folder:
            store = self.store(get, folder)
            watcher = meta.Watcher(kodi, store)
            watcher.step(window, home)
            self.assertEqual([w[0][1] for w in store.wanted], ['Dune', 'Unknown'])          # the one with its own poster is not asked
            while store.one():
                pass
            watcher.step(window, home)
            self.assertEqual({k: v for k, v in window.items()}, {'AB.N0': 'Dune', 'AB.L0': '2021', 'AB.Y0': '2021', 'AB.F0': 'https://image.tmdb.org/t/p/w1280/wide.jpg',
                                                                   'AB.P0': 'https://image.tmdb.org/t/p/w500/new.jpg'})
            kodi.item = {'ListItem.Label': 'Dune', 'ListItem.Year': '2021', 'ListItem.DBType': 'movie', 'ListItem.FolderPath': 'plugin://plugin.video.other/?id=1'}
            kodi.true = kodi.true | {'Window.IsVisible(movieinformation)'}
            watcher.step(window, home)
            store.one()
            watcher.step(window, home)
            self.assertEqual((home['AB.T.Plot'], home['AB.T.Rating']), ('Sand.', '7.8'))
            kodi.true = kodi.true - {'Window.IsVisible(movieinformation)'}
            watcher.step(window, home)
            self.assertEqual(dict(home), {})
            kodi.item['ListItem.FolderPath'], kodi.name = 'plugin://plugin.video.umbrella/?id=1', 'plugin.video.umbrella'
            kodi.true = kodi.true | {'Window.IsVisible(movieinformation)'}
            watcher.step(window, home)
            self.assertEqual((dict(home), store.wanted), ({}, []))                          # our own add-ons have their own facts

    def test_places_are_reused_and_the_skin_reads_them(self):
        window, places = FakeWindow(), meta.Folder()
        for n in range(meta.SLOTS + 5):
            places.place(window, ('Film %d' % n, ''), {'Poster': 'p%d' % n})
        self.assertEqual(len(places.slots), meta.SLOTS)
        self.assertEqual(sorted(places.slots.values()), list(range(meta.SLOTS)))
        for (label, _), n in places.slots.items():
            self.assertEqual((window['AB.N%d' % n], window['AB.P%d' % n]), (label, label.replace('Film ', 'p')))
        self.assertEqual(ui.SLOTS, meta.SLOTS)
        self.assertEqual(ui.variables().count('$INFO[Window(videos).Property(AB.P'), meta.SLOTS)


class NoGreySquares(unittest.TestCase):
    """Sir, 2026-12-23: "all the grey boxes ensure those are gone forever for all addon pages": nothing stands behind an add-on's picture, loaded, loading or missing."""

    @staticmethod
    def images(xml):
        out = []
        for c in ET.fromstring('<all>%s</all>' % re.sub(r'<\?xml.*?\?>', '', xml)).iter('control'):
            if c.get('type') == 'image':
                box = tuple(c.findtext(k) for k in ('left', 'top', 'width', 'height'))
                out.append((box, c.findtext('texture') or '', c.find('texture').get('colordiffuse') if c.find('texture') is not None else '', ' + '.join('[%s]' % v.text for v in c.findall('visible'))))
        return out

    def check(self, xml, art):
        images = self.images(xml)
        boxes = {box for box, texture, _, _ in images if art in texture}
        self.assertTrue(boxes, art)
        for box, texture, colour, when in images:
            if box in boxes and not (texture.endswith('puzzle-piece.png') and '[String.IsEmpty(' in when):    # the piece itself, and only without a picture
                self.assertIn(art, texture, (box, texture, colour))        # only the picture itself in the picture's own place
        return images

    def test_store_updates_list_and_add_on_page(self):
        for name, arts in (('addonstore', ('$VAR[Windows_Addon_Row_Picture]', '$VAR[Windows_Addon_Picture]')), ('addonslist', ('$INFO[ListItem.Art(icon)]',)),
                           ('addondetail', ('$VAR[Windows_Addon_Picture]',))):
            page = load(name).page()
            for art in arts:
                images = self.check(page, art)
                self.assertFalse([1 for _, texture, _, _ in images if texture.endswith('puzzle-piece.png')], name)       # one control: the piece never lies under a picture
            for c in ET.fromstring(page.split('\n', 2)[2]).iter('control'):
                if c.findtext('texture') in arts:
                    self.assertTrue(c.find('texture').get('fallback').endswith('puzzle-piece.png'), name)
                    self.assertGreater(int(c.findtext('fadetime')), 0)        # Kodi keeps the old picture until the new one is loaded only with a fade

    def test_which_picture_an_add_on_gets(self):
        parts = load('addonparts')
        kinds = {v.get('name'): v for v in ET.fromstring(parts.variables().split('\n', 1)[1])}

        def shown(name, have='', fail='', icon='https://web/icon.png', ident='plugin.video.a'):
            known = {'Window(Home).Property(kw.icons.have)': have, 'Window(Home).Property(kw.icons.fail)': fail, 'ListItem.Property(Addon.ID)': ident, 'ListItem.Icon': icon}

            def true(text):
                def one(m):
                    kind, args = m.group(1), m.group(2)
                    left, _, right = args.rpartition(',') if kind != 'IsEmpty' else (args, '', '')
                    left, right = known[left], known.get(right, right)
                    return str({'IsEmpty': lambda: not left, 'IsEqual': lambda: left == right, 'Contains': lambda: right in left, 'IsGreater': lambda: left > right}[kind]())
                text = re.sub(r'(?:String|Integer)\.(\w+)\(((?:[^()]|\([^()]*\))*)\)', one, text)
                return eval(text.replace('!', ' not ').replace('[', '(').replace(']', ')').replace('+', ' and ').replace('|', ' or '))
            return next(v.text for v in kinds[name] if not v.get('condition') or true(v.get('condition')))
        mine = '$INFO[ListItem.Property(Addon.ID),%s,.png]' % parts.KEPT
        for name in ('Windows_Addon_Picture', 'Windows_Addon_Row_Picture'):
            self.assertEqual(shown(name, have='|plugin.video.a|'), mine)                              # on this PC: never the repository's picture
            self.assertEqual(shown(name, icon='DefaultAddon.png'), parts.PIECE)
            self.assertEqual(shown(name, fail='|plugin.video.a|'), '$INFO[ListItem.Icon]')            # Kodi's own try is still left
            self.assertEqual(shown(name, have='|plugin.video.a|', ident='', icon=''), parts.PIECE)
        self.assertEqual(shown('Windows_Addon_Row_Picture'), parts.PIECE)                             # on its way

    def test_lists_of_outside_add_ons(self):
        for focused in (False, True):
            for xml, art, ring in ((ui.poster(ui.POSTERS, focused), '$VAR[Windows_AB_Poster]', 'ab_poster_ring.png'), (ui.tile(focused), '$VAR[Windows_AB_Thumb]', 'ab_poster_ring.png')):
                tmdb = '$VAR[Windows_AB_Tmdb]' if 'Poster' in art else '$VAR[Windows_AB_TmdbWide]'
                filled = [when for _, texture, _, when in self.images(xml) if texture == tmdb]
                self.assertEqual(len(filled), 1)
                self.assertTrue(filled[0].startswith('[!['), filled)                                # only where the add-on gave none
                images = self.check(xml.replace(tmdb, art), art)
                self.assertEqual(any(ring in texture for _, texture, _, _ in images), focused)      # the ring alone shows a focused tile without a picture
                symbol = [when for _, texture, _, when in images if texture == ui.GLYPH]
                self.assertEqual(len(symbol), 1)
                self.assertIn('!', symbol[0])
        self.check(ui.front(), '$INFO[System.AddonIcon(Container.PluginName)]')


if __name__ == '__main__':
    unittest.main()

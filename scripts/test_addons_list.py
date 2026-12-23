"""Version 1.2 Set 1 board 2: My add-ons by category and add-on search on Windows (migration/windows/ui/addonslist.py, the Windows bootstrap's addons_list.py
and addons_data.py).

The owner's condition: every add-on shows its proper logo (its own icon). Rows: icon, name, "Version x", Update ready, On/Off, dimmed when off. Categories on the left
with counts, the list on the right, search results in one wide list saying each result's category. Only Kodi's own APIs are read. The arrows reach everything.
"""
import importlib.util
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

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
          ('plugin.video.themoviedb.helper', 'TMDb Helper', 'xbmc.python.pluginsource', 'video', True),
          ('plugin.audio.radio', 'Radio', 'xbmc.python.pluginsource', 'audio', True),
          ('script.tool', 'A tool', 'xbmc.python.script', 'executable', True),
          ('service.watch', 'Watcher', 'xbmc.service', None, True),
          ('skin.arctic.fuse.3', 'Arctic Fuse 3', 'xbmc.gui.skin', None, True),
          ('service.subtitles.a4k', 'a4kSubtitles', 'xbmc.subtitle.module', None, True),
          ('metadata.tvshows.themoviedb.org.python', 'TMDb TV Shows', 'xbmc.metadata.scraper.tvshows', None, True),
          ('repository.xbmc.org', 'Kodi Add-on repository', 'xbmc.addon.repository', None, True),
          ('resource.language.en_gb', 'English', 'kodi.resource.language', None, True),
          ('script.module.requests', 'requests', 'xbmc.python.module', None, True)]
SYSTEM = [('xbmc.python', 'Python', 'xbmc.python', None, True)]
# what the repositories on this PC offer (installed: false); the first one is also installed, so a search must not list it twice
OFFERED = [('plugin.video.themoviedb.helper', 'TMDb Helper', 'xbmc.python.pluginsource', 'video', True),
           ('plugin.video.youtube', 'YouTube', 'xbmc.python.pluginsource', 'video', True),
           ('plugin.audio.3cat', '3Cat', 'xbmc.python.pluginsource', 'audio', True),
           ('script.module.six', 'six', 'xbmc.python.module', None, True)]
SYSTEM_IDS = {'xbmc.python'}     # what Kodi's system/addon-manifest.xml names (addons_data.system_from_kodi)


class FakeKodi:
    def __init__(self, outdated=('plugin.video.themoviedb.helper',)):
        self.outdated, self.calls = outdated, []

    def executeJSONRPC(self, text):
        req = json.loads(text);params = req['params'];self.calls.append(req['method'])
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
            return json.dumps({'result': {'addons': [{'addonid': a[0], 'name': a[1], 'type': a[2], 'version': '1.0.%d' % n, 'enabled': a[4],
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
        self.assertEqual(cat['skin.arctic.fuse.3'], 'skins');self.assertEqual(cat['service.subtitles.a4k'], 'subtitles')
        self.assertEqual(cat['metadata.tvshows.themoviedb.org.python'], 'info');self.assertEqual(cat['repository.xbmc.org'], 'repos')
        self.assertEqual(cat['resource.language.en_gb'], 'other')
        counts = data.counts(self.items)
        self.assertEqual(counts['all'], 10);self.assertEqual(counts['video'], 2)
        self.assertEqual(sum(v for k, v in counts.items() if k != 'all'), 10)
        self.assertEqual([k for k, _ in data.CATEGORIES], ['all', 'video', 'music', 'programs', 'services', 'skins', 'subtitles', 'info', 'repos', 'other'])

    def test_on_off_and_update(self):
        by = {a['id']: a for a in self.items}
        self.assertFalse(by['plugin.video.dailymotion_com']['enabled']);self.assertTrue(by['plugin.video.themoviedb.helper']['enabled'])
        # Kodi's JSON-RPC gives no per-add-on update flag and refuses addons://outdated/, so no row says Update ready yet (the count is System.AddonUpdateCount)
        self.assertFalse([a['id'] for a in self.items if a['update']])

    def test_system_addons_come_from_kodis_manifest(self):
        self.assertEqual(data.system_ids('<addons>\n  <addon>xbmc.python</addon>\n  <addon optional="true">peripheral.joystick</addon>\n</addons>'), {'xbmc.python', 'peripheral.joystick'})
        self.assertIn('xbmc.python', [a['id'] for a in data.addons(FakeKodi())])     # without the manifest it would be listed

    def test_search(self):
        self.assertEqual([a['name'] for a in data.search(self.items, 'tmdb')], ['TMDb Helper', 'TMDb TV Shows'])
        self.assertEqual([a['name'] for a in data.search(self.items, 'TMDB tv')], ['TMDb TV Shows'])
        self.assertEqual(data.search(self.items, '  '), [])
        self.assertEqual(data.search(self.items, 'nothing like this'), [])

    def test_search_also_finds_what_the_repositories_offer(self):
        # Beta 2 (Sir): "Find an add-on by name" found installed add-ons only ("Nothing found for youtube")
        offered = data.available(self.kodi, [a['id'] for a in self.items])
        self.assertEqual([a['id'] for a in offered], ['plugin.audio.3cat', 'plugin.video.youtube'])   # not the installed one, not a library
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
        self.assertTrue(icon.startswith('image://'))
        self.assertEqual(row['plugin.video.themoviedb.helper'][1]['update'], '')     # no per-add-on update flag from Kodi yet
        self.assertEqual(row['plugin.video.dailymotion_com'][1]['folder'], 'addons://user/xbmc.addon.video/')   # where Kodi lists it: pressing opens Kodi's list there (stopgap)

    def test_search_rows_say_their_category(self):
        row = dict((r[1]['addonid'], r) for r in script.rows(data.search(self.items, 'tmdb'), True))
        self.assertEqual(row['plugin.video.themoviedb.helper'][1]['line'], 'Video \u00b7 Version 1.0.1')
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


class Wiring(unittest.TestCase):
    def test_entry_and_build(self):
        service = (BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn("argv[1] == 'addons_list':\n        import addons_list\n        addons_list.show('search' if argv[2:3] == ['search'] else 'list')", service)
        self.assertIn('migration/windows/ui/addonslist.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))

    def test_home_count_is_all(self):
        home = load('win_addons_home_s', 'migration/windows/service.kodi.windows.bootstrap/addons_home.py')
        kodi = FakeKodi()
        self.assertEqual(home.counts(kodi, SYSTEM_IDS)[0], data.counts(data.addons(kodi, SYSTEM_IDS))['all'])


if __name__ == '__main__':
    unittest.main()

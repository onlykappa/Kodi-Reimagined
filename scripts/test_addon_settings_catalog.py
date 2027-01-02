"""An add-on's settings.xml as our own settings pages (docs/design/settings-redesign-mockups.html board G): both file formats, labels, conditions, values."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import io
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import addon_settings_catalog as cat  # noqa: E402

V2 = """<settings version="1"><section id="x"><category id="general" label="128"><group id="1" label="248">
<setting id="prefix" type="string" label="32004"><level>0</level><default></default><constraints><allowempty>true</allowempty></constraints><control type="edit" format="string"/></setting>
<setting id="language" type="integer" label="32005"><level>0</level><default>1</default><constraints><options><option label="30000">0</option><option label="30001">1</option></options></constraints><control type="spinner" format="string"/></setting>
<setting id="auto" type="boolean" label="32006"><level>0</level><default>false</default><control type="toggle"/></setting>
<setting id="every" type="integer" label="32007"><level>0</level><default>4</default><constraints><minimum>1</minimum><maximum>24</maximum><step>1</step></constraints><control type="slider" format="integer"/><dependencies><dependency type="enable"><condition operator="is" setting="auto">True</condition></dependency></dependencies></setting>
<setting id="secret" type="string" label="32008"><level>4</level><control type="edit" format="string"/></setting>
<setting id="gone" type="string" label="32009"><level>0</level><visible>false</visible><control type="edit" format="string"/></setting>
<setting id="login" type="action" label="32010"><level>0</level><control type="button" format="action"><data>RunScript(x,login)</data></control></setting>
</group></category><category id="empty" label="129"><group id="1"><setting id="hid" type="string" label="1"><level>4</level><control type="edit" format="string"/></setting></group></category></section></settings>"""

V1 = """<settings><category label="30000">
<setting label="30603" type="lsep"/>
<setting id="greeting" label="30587" type="bool" default="true"/>
<setting id="size" label="30318" type="number" default="100" enable="eq(-1,true)" range="0,500"/>
<setting id="mode" type="enum" label="30378" lvalues="30380|30381" default="1" visible="eq(-2,true)"/>
<setting id="platform" type="select" label="30611" values="Auto|arm64|x86" default="Auto"/>
<setting id="delay" type="slider" label="30669" option="int" range="0,5,180" default="0"/>
<setting type="action" label="30620" option="close" action="RunPlugin(plugin://x/restart/)"/>
</category></settings>"""

LABELS = {'128': 'General', '248': 'Basics', '32004': 'Prefix', '32005': 'Language', '32006': 'Auto update', '32007': 'Every', '32010': 'Sign in', '30000': 'Settings', '30603': 'Startup',
          '30587': 'Greeting', '30318': 'Memory', '30378': 'Strategy', '30380': 'Small', '30381': 'Large', '30611': 'Platform', '30669': 'Delay', '30620': 'Restart'}
loc = lambda x: LABELS.get(str(x), str(x))


class Parse(unittest.TestCase):
    def test_the_newer_format(self):
        cats = cat.parse(V2)
        self.assertEqual([c['id'] for c in cats], ['general', 'empty'])
        kinds = {s['id']: s['kind'] for s in cats[0]['groups'][0]['settings']}
        self.assertEqual(kinds, {'prefix': 'text', 'language': 'choice', 'auto': 'switch', 'every': 'number', 'secret': 'text', 'gone': 'text', 'login': 'action'})
        self.assertEqual(cats[0]['groups'][0]['settings'][1]['options'], [('30000', '0'), ('30001', '1')])
        self.assertEqual(cats[0]['groups'][0]['settings'][3]['range'], (1, 24, 1))
        self.assertEqual(cats[0]['groups'][0]['settings'][6]['action'], 'RunScript(x,login)')

    def test_the_older_flat_format(self):
        cats = cat.parse(V1)
        self.assertEqual(len(cats), 1)
        kinds = [(s['id'], s['kind']) for g in cats[0]['groups'] for s in g['settings']]
        self.assertEqual(kinds, [('', 'header'), ('greeting', 'switch'), ('size', 'number'), ('mode', 'choice'), ('platform', 'choice'), ('delay', 'number'), ('', 'action')])
        slider = [s for g in cats[0]['groups'] for s in g['settings'] if s['id'] == 'delay'][0]
        self.assertEqual(slider['range'], (0, 180, 5))     # range="min,step,max"

    def test_unreadable_xml_gives_nothing(self):
        self.assertEqual(cat.parse('<settings'), [])


class Rows(unittest.TestCase):
    def rows(self, xml, values, n=0):
        return cat.category_rows(cat.parse(xml)[n], loc, lambda sid: values.get(sid, ''))

    def test_hidden_and_internal_settings_are_left_out_and_groups_get_titles(self):
        rows = self.rows(V2, {'auto': 'true'})
        self.assertEqual([(r['type'], r['label']) for r in rows], [('title', 'Basics'), ('row', 'Prefix'), ('row', 'Language'), ('row', 'Auto update'), ('row', 'Every'), ('row', 'Sign in')])
        self.assertEqual(self.rows(V2, {}, 1), [])      # a category that is all internal settings is not offered

    def test_values_read_as_words(self):
        rows = {r['id']: r for r in self.rows(V2, {'language': '1', 'auto': 'true', 'prefix': 'PG', 'every': '6'}) if r['type'] == 'row'}
        self.assertEqual((rows['language']['value'], rows['auto']['on'], rows['prefix']['value'], rows['every']['value']), ('30001', True, 'PG', '6'))
        # the choice shows the option's words (localized)
        rows = {r['id']: r for r in cat.category_rows(cat.parse(V1)[0], loc, lambda sid: {'mode': '1', 'greeting': 'true'}.get(sid, '')) if r['type'] == 'row'}
        self.assertEqual(rows['mode']['value'], 'Large')

    def test_enable_conditions_both_formats(self):
        off = {r['id']: r['enabled'] for r in self.rows(V2, {'auto': 'false'}) if r['type'] == 'row'}
        on = {r['id']: r['enabled'] for r in self.rows(V2, {'auto': 'true'}) if r['type'] == 'row'}
        self.assertEqual((off['every'], on['every']), (False, True))
        v1 = lambda g: {r['id']: r for r in cat.category_rows(cat.parse(V1)[0], loc, lambda sid: g.get(sid, '')) if r['type'] == 'row'}
        self.assertTrue(v1({'greeting': 'true'})['size']['enabled'])
        self.assertFalse(v1({'greeting': 'false'})['size']['enabled'])
        self.assertIn('mode', v1({'greeting': 'true'}))     # visible="eq(-2,true)": the third setting above (counting the heading) is greeting
        self.assertNotIn('mode', v1({'greeting': 'false'}))

    def test_secret_values_are_dots(self):
        xml = V2.replace('<level>4</level><control type="edit" format="string"/></setting>\n<setting id="gone"', '<level>0</level><control type="edit" hidden="true" format="string"/></setting>\n<setting id="gone"')
        rows = {r['id']: r for r in cat.category_rows(cat.parse(xml)[0], loc, lambda sid: 'abcdef' if sid == 'secret' else '') if r['type'] == 'row'}
        self.assertEqual(rows['secret']['value'], '•' * 6)

    def test_conditions(self):
        flat = [{'id': 'a'}, {'id': 'b'}]
        get = {'a': 'true', 'b': '2'}.get
        self.assertTrue(cat.holds(('v1', 'eq(-1,true)'), 1, flat, get))
        self.assertTrue(cat.holds(('v1', '!eq(-1,false)'), 1, flat, get))
        self.assertTrue(cat.holds(('v1', 'eq(-1,false)|eq(-1,true)'), 1, flat, get))
        self.assertFalse(cat.holds(('v1', 'eq(-1,true)+eq(b,3)'), 1, flat, get))
        self.assertTrue(cat.holds(('v2', [('b', 'gt', '1')]), 0, flat, get))
        self.assertTrue(cat.holds(None, 0, flat, get))


class Categories(unittest.TestCase):
    def test_icons_follow_the_words_in_the_name(self):
        self.assertEqual(cat.category_icon('API Keys')[0], 'key.png')
        self.assertEqual(cat.category_icon('Widgets')[0], 'table-cells.png')
        self.assertEqual(cat.category_icon('Expert')[0], 'screwdriver-wrench.png')
        self.assertEqual(cat.category_icon('Zzz')[0], 'sliders.png')

    def test_the_grey_line_names_what_is_inside_and_never_ends_in_dots(self):
        c = cat.parse(V2)[0]
        line = cat.category_sub(c, loc, lambda sid: '')
        self.assertEqual(line, 'Prefix, Language, Auto update')
        self.assertNotIn('...', line)
        self.assertLessEqual(len(line), 34)


class Wiring(unittest.TestCase):
    BOOT = shared_files.BOOT

    def test_the_page_is_registered_and_the_account_rows_open_it(self):
        self.assertIn("'addon_settings'", (self.BOOT / 'default.py').read_text())
        accounts = (self.BOOT / 'resources/lib/accounts.py').read_text()
        import accounts as page_rows   # Trakt's row opens our own Trakt page (board trakt-page), the other add-ons' rows our settings pages
        trakt = next(s for s in page_rows.SERVICES if s['key'] == 'trakt')
        self.assertEqual(trakt['manage'], 'RunScript(service.kodi.ios.bootstrap,trakt_page)')
        self.assertIn("'trakt_page'", (self.BOOT / 'default.py').read_text())
        self.assertNotIn('Addon.OpenSettings(script.trakt)', accounts)

    def test_one_press_of_the_arrow_is_one_step_back(self):
        """The arrow's own Close comes as an action and its click comes too: both went back, so one press in a category closed the whole page (a real click on the PC, 2026-12-31)."""
        spec = importlib.util.spec_from_file_location('addon_settings_arrow', self.BOOT / 'addon_settings.py')
        page = importlib.util.module_from_spec(spec)
        seen = []

        class Any:
            def __init__(self, *a): pass
            def __getattr__(self, name): return lambda *a: ''

        class Dialog(Any):
            closed = 0
            def close(self): self.closed += 1
            def getControl(self, _): return Any()
            def doModal(self):
                self.onInit()
                for first in ('action', 'click'):
                    self.where, self.closed = 1, 0      # inside a category
                    for _ in range(2):
                        for part in (first, 'click' if first == 'action' else 'action'):
                            self.onClick(9001) if part == 'click' else self.onAction(types.SimpleNamespace(getId=lambda: 92))
                        seen.append((self.where, self.closed))

        xml = '<settings>' + ''.join('<category label="%s"><setting id="%s" label="%s" type="bool" default="true"/></category>' % (n, n, n) for n in ('One', 'Two')) + '</settings>'
        mods = dict(xbmc=Any(), xbmcaddon=types.SimpleNamespace(Addon=Any), xbmcgui=types.SimpleNamespace(WindowXMLDialog=Dialog, Dialog=Any, ListItem=Any),
                    xbmcvfs=types.SimpleNamespace(File=lambda path: io.StringIO(xml)), choice_sheet=Any(), win_dialogs=types.SimpleNamespace(wrap=lambda d: d))
        with mock.patch.dict(sys.modules, mods), mock.patch.object(sys, 'path', [str(self.BOOT)] + sys.path):
            spec.loader.exec_module(page)
            page.run('an.addon')
        self.assertEqual(seen, [(None, 0), (None, 1)] * 2)      # to the list of categories, then out
        self.assertIn("[('', 'Close')]", (self.BOOT / 'resources/lib/settings_category_page.py').read_text(encoding='utf-8'))      # the page's arrow, which the script leaves the press to

    def test_changes_save_as_they_are_made_with_no_cancel_or_done(self):
        source = (self.BOOT / 'addon_settings.py').read_text()
        self.assertIn('addon.setSetting(', source)
        self.assertNotIn('pending', source)                          # no held changes (owner, 2026-11-29)
        self.assertNotIn('Leave without saving', source)
        import portrait
        import settings_category_page as page
        xml = page.page(portrait)
        self.assertNotIn('Cancel', xml)
        self.assertNotIn('Done', xml)
        self.assertIn('ListItem.Property(kind),category', xml)       # the icon row
        self.assertIn('Window().Property(heroicon)', xml)             # the add-on's icon, name and version

if __name__ == '__main__':
    unittest.main()

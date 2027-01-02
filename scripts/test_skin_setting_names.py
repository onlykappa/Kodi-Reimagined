"""The start page names every skin setting before a script can ask for one (setting_names.py), and the packer finds them all (skin_setting_names.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
sys.dont_write_bytecode = True
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import portrait
import setting_names
import skin_setting_names as names_of

PAGE = '<?xml version="1.0" encoding="UTF-8"?>\n<window><onload condition="Skin.HasSetting(Done)">ReplaceWindow(Home)</onload><controls /></window>\n'


class Package(unittest.TestCase):
    """A small package: a skin, an app add-on and somebody's add-on."""
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.addons = Path(holder.name) / 'addons'
        self.skin = self.addons / names_of.SKIN
        self.lib = self.addons / names_of.LIB
        self.file(self.skin / 'portrait/Startup.xml', PAGE)
        self.file(self.lib / 'app.py', "import xbmc\nxbmc.getCondVisibility('Skin.HasSetting(App.One)')\n")

    def file(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def found(self):
        said = names_of.read(self.addons)
        return set(said['bools']), set(said['texts'])

    def test_an_include_is_read_with_what_its_calls_hand_over(self):
        self.file(self.skin / '1080i/Includes.xml', '''<includes>
            <include name="Row"><param name="window">Home</param><definition><visible>!Skin.HasSetting(Hub.$PARAM[window].Hide) + Skin.String(Hub.$PARAM[window].Name,x)</visible>
              <include content="Dot"><param name="of" value="$PARAM[window].Dot" /></include></definition></include>
            <include name="Dot"><onclick>Skin.ToggleSetting($PARAM[of])</onclick></include>
            <include content="Row"><param name="window" value="1101" /></include>
            <include content="Other"><param name="window" value="never" /></include>
            <onclick>Skin.SetBool(Hub.$INFO[ListItem.Label].Hide)</onclick></includes>''')
        bools, texts = self.found()
        self.assertEqual(bools, {'App.One', 'Done', 'Hub.Home.Hide', 'Hub.1101.Hide', 'Home.Dot', '1101.Dot'})
        self.assertEqual(texts, {'Hub.Home.Name', 'Hub.1101.Name'})

    def test_lists_and_the_settings_the_app_brings_are_read(self):
        self.file(self.skin / 'shortcuts/first.json', '["Skin.SetString(Wide.$PARAM[x],1)", "Skin.SetBool(Init)"]')
        self.file(self.addons / 'service.kodi.ios.bootstrap' / names_of.SEED, '<settings><setting id="Seed.On" type="bool">true</setting><setting id="Seed.Text" type="string" /></settings>')
        bools, texts = self.found()
        self.assertEqual((bools, texts), ({'App.One', 'Done', 'Init', 'Seed.On'}, {'Seed.Text'}))

    def test_names_a_script_puts_together(self):
        self.file(self.lib / 'tabs.py', "OFF = 'Tab.'\nALL = ('tv', 'sports')\nLATE = OFF + 'late'\n")
        self.file(self.lib / 'asks.py', '''"""Skin.HasSetting(only words about it)"""
import tabs
SWITCH = 'Own.Switch'
class Many:
    prefix = 'Pre'
    names = ('A', 'B')
    def label(self):
        return ''.join(f'$INFO[Skin.HasSetting({self.prefix}.{name}),x]' for name in self.names)
def on(setting):
    return see('Skin.HasSetting(%s)' % setting)
def all_of_it():
    on(SWITCH), on(tabs.LATE)
    off = {key for key in tabs.ALL if see('Skin.HasSetting(%s%s)' % (tabs.OFF, key))}
    for name, value in (('Loop.One', True), ('Loop.Two', False)):
        see('!Skin.HasSetting(' + name + ')')
''')
        self.assertEqual(self.found()[0], {'App.One', 'Done', 'Pre.A', 'Pre.B', 'Own.Switch', 'Tab.late', 'Tab.tv', 'Tab.sports', 'Loop.One', 'Loop.Two'})

    def test_a_name_nobody_can_read_stops_the_package(self):
        self.file(self.lib / 'asks.py', "def ask(where):\n    return see('Skin.HasSetting(%s)' % where.text)\n")
        with self.assertRaisesRegex(ValueError, r'asks\.py line 2: Skin\.HasSetting\(\*\)'):
            names_of.prepare(self.addons)
        with mock.patch.dict(names_of.BY_HAND, {('asks.py', 'HasSetting(*)'): ('By.Hand',)}):
            self.assertIn('By.Hand', self.found()[0])
        self.file(self.lib / 'table.py', "ROWS = [row(1, 'Table.One'), row(2, 'Table.Two')]\ndef tab(key):\n    return row(3, 'Tab.' + key)\ntab('a'), tab('b')\n")
        with mock.patch.dict(names_of.BY_HAND, {('asks.py', 'HasSetting(*)'): names_of.Calls('row', 1)}):
            self.assertTrue({'Table.One', 'Table.Two', 'Tab.a', 'Tab.b'} <= self.found()[0])

    def test_the_start_page_names_them_before_it_does_anything(self):
        names_of.prepare(self.addons)
        page = (self.skin / 'portrait/Startup.xml').read_text(encoding='utf-8')
        first = ET.fromstring(page.encode()).findall('onload')
        self.assertEqual([(one.get('condition'), one.text) for one in first],
                         [('false + [Skin.HasSetting(App.One) | Skin.HasSetting(Done)]', 'noop'), ('Skin.HasSetting(Done)', 'ReplaceWindow(Home)')])
        names_of.prepare(self.addons)                   # a second time changes nothing
        self.assertEqual((self.skin / 'portrait/Startup.xml').read_text(encoding='utf-8'), page)
        self.assertEqual(names_of.complete(self.addons), {'bools': 2, 'texts': 0})

    def test_a_missing_name_stops_the_finished_package(self):
        names_of.prepare(self.addons)
        self.file(self.addons / 'script.somebody/default.py', "see('Skin.HasSetting(Came.Later)')\n")
        with self.assertRaisesRegex(ValueError, 'portrait does not name these skin settings: Came.Later'):
            names_of.complete(self.addons)
        self.file(self.skin / 'tablet/Startup.xml', PAGE)      # the sideways pages come last
        names_of.again(self.addons)
        self.assertEqual(names_of.complete(self.addons), {'bools': 3, 'texts': 0})

    def test_a_package_without_the_list_stays_as_it_is(self):
        names_of.again(self.addons)
        self.assertEqual((self.skin / 'portrait/Startup.xml').read_text(encoding='utf-8'), PAGE)
        self.assertFalse((self.lib / setting_names.FILE).exists())


class App(unittest.TestCase):
    def test_the_phone_makes_the_packers_page(self):
        names = {'bools': ['Name.%d' % at for at in range(90)], 'texts': ['Text']}
        plain = portrait.startup_xml().decode()
        self.assertNotIn('noop', plain)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / setting_names.FILE).write_text(json.dumps(names), encoding='utf-8')
            with mock.patch.object(setting_names, '__file__', str(Path(folder) / 'setting_names.py')):
                made = portrait.startup_xml().decode()
        self.assertEqual(made, setting_names.put(plain, names))
        self.assertEqual(made.count('>noop</onload>'), 3)
        self.assertEqual(ET.fromstring(made.encode()).find('onload').text, 'noop')
        self.assertEqual(setting_names.OLD.sub('', made), plain)

    def test_a_damaged_list_is_no_list(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(setting_names.load(folder))
            for text in ('{', '[]', '{"bools": []}', '{"bools": [], "texts": []}'):
                (Path(folder) / setting_names.FILE).write_text(text, encoding='utf-8')
                self.assertIsNone(setting_names.load(folder))

    def test_our_own_scripts_can_all_be_read(self):
        """Before a build: a new way to ask for a setting turns this red, not the packer."""
        for folder in (shared_files.LIB.parent.parent, shared_files.ROOT / 'migration/windows/service.kodi.windows.bootstrap'):
            found = names_of.Names()
            names_of.Scripts(folder).read(found)
            self.assertEqual(found.unread, [], folder.name)
            self.assertIn('Stream.NoSkipIntro' if 'ios' in (folder / 'addon.xml').read_text(encoding='utf-8')[:400] else 'VideoInfo.Widgets.DisableCrew', found.bools.values())      # from a table


if __name__ == '__main__':
    unittest.main()

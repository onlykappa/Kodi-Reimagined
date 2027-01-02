"""The commands behind a tablet's sideways pages: each one a page calls is known, opens the phone's own page where there is one, and brings nothing of Windows along."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import re
import runpy
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import shared_files
import tablet_addon

ROOT = tablet_addon.ROOT
CALL = re.compile(r'RunScript\(service\.kodi\.windows\.bootstrap,([a-z_]+)')
NOTHING_HERE = {'exit', 'vpn_flip', 'vpn_gate', 'pillkey', 'airplayspike'}      # left out with their pages, or never reached on a tablet


class Commands(unittest.TestCase):
    def setUp(self):
        self.table = tablet_addon.commands()
        self.said, self.did = [], []
        self.xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda text, level: self.said.append(text), executebuiltin=self.did.append)

    def ask(self, command, *words):
        calls = []

        def load(name):
            module = types.SimpleNamespace(PAGES={'streaming': 1}, name=name)
            for function in {row[1] for row in (*self.table.RUNS.values(), *self.table.WITH_KODI.values())}:
                setattr(module, function, lambda *given, function=function: calls.append((name, function, given)))
            return module
        return self.table.run(command, list(words), self.xbmc, load), calls

    def test_every_command_of_the_windows_pages_is_known(self):
        called = {name for folder in ('migration/windows/ui', 'migration/bundled-bootstrap') for path in (ROOT / folder).rglob('*.py') for name in CALL.findall(path.read_text(encoding='utf-8'))}
        called -= {'watch_'}            # watch_install and watch_update, put together in the page's maker
        self.assertGreater(len(called), 25)
        self.assertEqual(called - set(self.table.ON_PHONE) - set(self.table.RUNS) - set(self.table.WITH_KODI), NOTHING_HERE & called)

    def test_every_script_and_function_is_there(self):
        files = tablet_addon.scripts()
        for script, function, *_ in (*self.table.RUNS.values(), *self.table.WITH_KODI.values()):
            self.assertRegex(files[script + '.py'].read_text(encoding='utf-8'), r'(?m)^def %s\(' % function)

    def test_a_sentence_from_a_script_names_the_tablet_and_keeps_its_translation(self):
        room = {}
        exec(tablet_addon.own_words((tablet_addon.WINDOWS / 'shared.py').read_text(encoding='utf-8')), room)
        asked = []
        room['words'] = lambda: types.SimpleNamespace(t=lambda english, ctx='': asked.append(english) or {'Delete': 'Löschen'}.get(english, english))
        self.assertEqual(room['t']('It goes from this PC and cannot be undone.'), 'It goes from this tablet and cannot be undone.')
        self.assertEqual(room['t']('Delete'), 'Löschen')
        self.assertEqual(asked, ['It goes from this PC and cannot be undone.', 'Delete'])      # looked up as it stands in the list
        room['words'] = lambda: None
        self.assertEqual(room['t']('This PC'), 'This tablet')

    def test_the_phones_own_pages(self):
        pages = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        for command, line in self.table.ON_PHONE.items():
            self.assertEqual(self.ask(command, 'x'), (True, []))
            self.assertEqual(self.did.pop(), line)
            self.assertIn("'%s'" % re.match(r'RunScript\(service\.kodi\.ios\.bootstrap,(\w+)\)$', line)[1], pages)

    def test_what_a_script_is_given(self):
        self.assertEqual(self.ask('setpage', 'player'), (True, [('set_page', 'show', ('player',))]))
        self.assertEqual(self.ask('addons_list', 'search')[1], [('addons_list', 'show', ('search',))])
        self.assertEqual(self.ask('favourite', 'a', 'b')[1], [('favourite', 'run', (['a', 'b'],))])
        (name, function, given), = self.ask('watch_update', 'plugin.x')[1]
        self.assertEqual((name, function, [getattr(g, 'name', g) for g in given]), ('install_watch', 'main', ['xbmc', 'xbmcgui', 'xbmcvfs', 'xbmcaddon', ['update', 'plugin.x']]))

    def test_an_unknown_one_does_nothing_and_says_so(self):
        for words in (('exit',), ('setpage',), ('vpn_flip', 'x')):
            self.said.clear()
            self.assertEqual(self.ask(*words), (False, []))
            self.assertEqual(len(self.said), 1)
        self.assertEqual(self.ask('custom', 'nothing'), (False, []))
        self.assertEqual(self.did, [])


class Packing(unittest.TestCase):
    def test_no_service_and_nothing_that_stays_out(self):
        with tempfile.TemporaryDirectory() as folder:
            files = tablet_addon.make(folder)
            text = (Path(folder) / tablet_addon.NAME / 'addon.xml').read_text(encoding='utf-8')
            self.assertNotIn('xbmc.service', text)
            self.assertEqual(sum(name.endswith('strings.po') for name in files), 6)
            stand_ins = {path.stem for path in tablet_addon.STAND_INS.glob('*.py')}
            scripts = {name[:-3] for name in files if name.endswith('.py')}
            self.assertEqual(scripts & tablet_addon.STAY_OUT, scripts & stand_ins)
            self.assertLessEqual(stand_ins, scripts)            # one that nobody asks for any more goes
            words = (Path(folder) / tablet_addon.NAME / 'resources/language/resource.language.en_gb/strings.po').read_text(encoding='utf-8')
            self.assertNotRegex(words, '(?i)this PC')
            self.assertEqual(words.count('msgctxt'), (tablet_addon.WINDOWS / 'resources/language/resource.language.en_gb/strings.po').read_text(encoding='utf-8').count('msgctxt'))
            self.assertNotIn('build.json', files)               # provider_autocheck.py takes it for a PC's
            for name in files:
                if name.endswith('.py'):
                    compile((Path(folder) / tablet_addon.NAME / name).read_text(encoding='utf-8'), name, 'exec')
            with self.assertRaises(ValueError):
                tablet_addon.make(folder)

    def test_a_script_that_stays_out_stops_the_build(self):
        with mock.patch.object(tablet_addon, 'STAND_INS', Path('nowhere')), self.assertRaisesRegex(ValueError, 'playontv_ui'):
            tablet_addon.scripts()

    def test_the_stand_ins_answer_what_is_asked(self):
        for path in tablet_addon.STAND_INS.glob('*.py'):
            with mock.patch.dict(sys.modules, picture=types.ModuleType('picture')):
                stand_in = runpy.run_path(str(path))
            for name, user in tablet_addon.scripts().items():
                for node in ast.walk(ast.parse(user.read_text(encoding='utf-8'))):
                    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == path.stem:
                        self.assertIn(node.attr, stand_in, '%s asks %s' % (name, path.stem))


if __name__ == '__main__':
    unittest.main()

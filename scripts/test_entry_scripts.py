"""Scripts Kodi starts itself get no help with their imports: only their own folder is on the path. Each one's imports are run that way here,
in a clean interpreter, so an import placed before its sys.path line fails (1.4: long press > Choose source)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast, re, subprocess, sys, unittest
from pathlib import Path
import shared_files

HERE = shared_files.BOOT      # the add-on; this test stays out of it
ADDON = 'service.kodi.ios.bootstrap'

# Runs only the script's top-level imports and sys.path lines, in the order written: nothing the script does is started.
RUNNER = r'''
import ast, sys, types
from unittest import mock
for name in ('xbmc', 'xbmcgui', 'xbmcaddon', 'xbmcvfs', 'xbmcplugin'):
    fake = mock.MagicMock(); fake.__name__ = name; sys.modules[name] = fake
script = sys.argv[1]
sys.argv = [script]
sys.path.insert(0, sys.argv[0].rsplit('/', 1)[0])
tree = ast.parse(open(script, encoding='utf-8').read(), script)
keep = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
        or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and ast.unparse(n.value.func).startswith('sys.path.'))]
exec(compile(ast.Module(body=keep, type_ignores=[]), script, 'exec'), {'__name__': 'probe', '__file__': script})
'''


def entry_scripts():
    """Named in addon.xml (service, program, context menu) or started by RunScript with their own file name."""
    found = set(re.findall(r'library="([\w.]+\.py)"', (HERE / 'addon.xml').read_text(encoding='utf-8')))
    for folder in (HERE, HERE / 'resources', HERE.parent / 'windows'):
        for path in folder.rglob('*'):
            if path.suffix in ('.py', '.xml') and not path.name.startswith('test_'):
                found.update(re.findall(r'addons/%s/(\w+\.py)' % re.escape(ADDON), path.read_text(encoding='utf-8', errors='replace')))
    return sorted(found)


class EntryScripts(unittest.TestCase):
    def test_the_list_is_read(self):
        scripts = entry_scripts()
        for name in ('default.py', 'service.py', 'choose_source.py', 'download.py'):
            self.assertIn(name, scripts)

    def test_every_script_imports_from_a_clean_path(self):
        for name in entry_scripts():
            with self.subTest(script=name):
                done = subprocess.run([sys.executable, '-I', '-B', '-c', RUNNER, (HERE / name).as_posix()], capture_output=True, text=True, timeout=60, cwd=str(HERE.parent))
                self.assertEqual(done.returncode, 0, done.stderr.strip().splitlines()[-1:] or 'no message')


if __name__ == '__main__':
    unittest.main()

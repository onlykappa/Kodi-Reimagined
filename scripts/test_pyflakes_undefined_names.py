"""Fails on any name a function uses that nothing defines (pyflakes' UndefinedName) anywhere under migration/.

Beta 3 shipped `housekeeping.add(...)` inside a function where `housekeeping` did not exist: a NameError that only showed in a log on a PC.
This catches that class before a beta. Skipped when pyflakes is not installed (pip install pyflakes).

ALLOWED are confirmed safe: pyflakes cannot see a closure that uses a window variable which the same function later `del`s
(`del page` / `del card` / `del sheet` run after the closures have finished), and one preserved upstream call that sits in a bare try/except.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import pathlib
import unittest

try:
    from pyflakes import checker, messages
except ImportError:        # pragma: no cover
    checker = None

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOWED = {
    ('migration/bundled-bootstrap/library_status.py', 'page'),                           # play() runs from the page's own loop, before `del page`
    ('migration/bundled-bootstrap/resources/lib/season_sheet.py', 'sheet'),              # show() is called by check() inside the try; `del sheet` is in finally
    ('migration/windows/service.kodi.windows.bootstrap/playontv_ui.py', 'card'),         # closures of the Card window; `del card` at the end
    ('migration/windows/service.kodi.windows.bootstrap/playontv_ui.py', 'page'),         # closures of the Now window; `del page` at the end
    ('migration/provider-fallback/preserved/plugin.video.pov/resources/lib/modules/downloader.py', 'progressDialog'),   # upstream, inside try/except: pass
}


class UndefinedNames(unittest.TestCase):
    @unittest.skipIf(checker is None, 'pyflakes is not installed')
    def test_no_new_undefined_names(self):
        found = []
        for path in sorted((ROOT / 'migration').rglob('*.py')):
            try:
                tree = ast.parse(path.read_text(encoding='utf-8'), str(path))
            except (SyntaxError, UnicodeDecodeError, ValueError):
                continue
            for message in checker.Checker(tree, filename=str(path)).messages:
                if isinstance(message, messages.UndefinedName):
                    name = message.message_args[0]
                    rel = path.relative_to(ROOT).as_posix()
                    if name != '__file__' and (rel, name) not in ALLOWED:
                        found.append('%s:%d undefined name %r' % (rel, message.lineno, name))
        self.assertEqual(found, [], 'names used but never defined (a NameError at run time):\n' + '\n'.join(found))


if __name__ == '__main__':
    unittest.main()
